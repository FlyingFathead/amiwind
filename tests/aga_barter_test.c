/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_barter_rules.c alone (DBG-BARTER-BUY-BY-SCRIPT-75, DBG-BARTER-SELL-BY-SCRIPT-75, BARTER-UI-ICONS-62): dbg barter
 * over a stand-in for the conversation and its Barter window that keeps the window's own rules (aw_dialwin.c and
 * aw_barterwin.c: the Barter row with its Service Refusal, the window's two grids of four columns with their tabs, the
 * arrows across them, Enter into the offer with the count box for a stack, Offer with its checks and the haggle, the
 * window closed on an accepted offer, Esc back to the topics). The word works it only by its keys: every change below
 * comes from a key the stand-in was given. Checked: a purchase of COUNT at the window's price takes the gold and gives
 * the things in one offer; the refusals by kind (not enough gold, not sold here, fewer there than asked, no Barter, the
 * Service Refusal) with nothing moved and the window closed after; a sale of the player's things moves them, the gold to
 * the player and out of the merchant's gold; its refusals (not carried, summoned, not bought here, worn, the merchant's
 * gold short) and a thing stolen from the merchant taken back with the conversation ended; a window opened on another
 * tab is brought to All; an offer already holding things is not touched; a window that does not do what its keys ask
 * fails the word, and an offer that takes another sum fails it too. */
#include <stdio.h>
#include <string.h>
#include "aw_barter.h"

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

#define WARES 6
#define TOPICS 3
#define COLS 4
enum {PAGE_NONE,PAGE_TOPICS,PAGE_WINDOW};
typedef struct {const char *id,*name;int count,price,tab,in_offer,worn;} fake_ware_t;
typedef struct {
    int page,side,text_keys,has_barter,refuse,lazy_down,lazy_count,cheat,haggle_refuses,tab,count_box,typed,fresh;
    int bal_set,bal_typing,lazy_offer,dead_offer;long bal;   /* the offer as typed or Max Sale set it (bal_set) */
    int box_side,box_k;
    const char *blocked;
    int topic_sel,sel[2];
    long gold,merchant,carried[WARES];
    fake_ware_t ware[2][WARES];int wares[2];int stolen[WARES];   /* [1]: the player's things (COUNT carried) */
    /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: OUT a cell of the player's the window lists and refuses when chosen
     * (AW_BARTER_OUT_SUMMONED or NOT_BOUGHT), counted in REFUSALS (its line and the Down sound in the window); HIDDEN
     * one the grid leaves out for another reason (the werewolf robe); LAZY_REFUSE a broken window that puts a refused
     * thing into the offer anyway, COUNT_REFUSED one that asks its count first */
    int out[WARES],hidden[WARES],refusals,lazy_refuse,count_refused;
    unsigned long served;int served_refused;long served_entry;
    int keys[512],nkeys;
    char said[32][AW_BARTER_LINE];int nsaid;
} fake_t;

/* the topic list: Persuasion, Barter (when offered), the divider, three topics */
static int topic_rows(const fake_t *f,int *kind){
    int n=0,k;
    kind[n++]=AW_BARTER_ROW_OTHER;
    if(f->has_barter)kind[n++]=AW_BARTER_ROW_SERVICE;
    kind[n++]=-2;
    for(k=0;k<TOPICS;k++)kind[n++]=AW_BARTER_ROW_OTHER;
    return n;
}
/* a grid's things in view: the tab's, with a count above 0 (the player's: not left out; a refused one is listed) */
static int shown(const fake_t *f,int side,int *k){
    int n=0,i;
    for(i=0;i<f->wares[side];i++){
        const fake_ware_t *x=&f->ware[side][i];
        if(x->count<1 || (side==1 && f->hidden[i]) || (f->tab && x->tab!=f->tab))continue;
        k[n++]=i;
    }
    return n;
}
static int f_page(void *ctx){
    fake_t *f=(fake_t *)ctx;
    return f->page==PAGE_NONE?AW_BARTER_PAGE_NONE:f->page==PAGE_TOPICS?AW_BARTER_PAGE_TOPICS:
           f->side?AW_BARTER_PAGE_SELL:AW_BARTER_PAGE_BUY;
}
static const char *f_blocked(void *ctx){return ((fake_t *)ctx)->blocked;}
static int f_rows(void *ctx){
    fake_t *f=(fake_t *)ctx;int kind[16],k[WARES];
    return f->page==PAGE_WINDOW?shown(f,f->side,k):f->page==PAGE_TOPICS?topic_rows(f,kind):0;
}
static int f_row(void *ctx,int r,int *ware){
    fake_t *f=(fake_t *)ctx;int kind[16],n;
    if(f->page==PAGE_WINDOW){if(r<0 || r>=f_rows(ctx))return AW_BARTER_ROW_OTHER;if(ware)*ware=r;return AW_BARTER_ROW_WARE;}
    n=topic_rows(f,kind);
    if(r<0 || r>=n)return AW_BARTER_ROW_OTHER;
    return kind[r]<0?AW_BARTER_ROW_OTHER:kind[r];
}
static int f_place(void *ctx,int r){return r>=0 && r<f_rows(ctx)?r:-1;}
static int f_selected(void *ctx){fake_t *f=(fake_t *)ctx;return f->page==PAGE_WINDOW?f->sel[f->side]:f->topic_sel;}
static int f_columns(void *ctx){return ((fake_t *)ctx)->page==PAGE_WINDOW?COLS:1;}
static int f_text_keys(void *ctx){fake_t *f=(fake_t *)ctx;return f->page==PAGE_TOPICS && f->text_keys;}
static int f_tab(void *ctx){fake_t *f=(fake_t *)ctx;return f->page==PAGE_WINDOW?f->tab:-1;}
static int f_count_box(void *ctx){return ((fake_t *)ctx)->count_box;}
static fake_ware_t *at(fake_t *f,int side,int place){
    int k[WARES],n=shown(f,side,k);
    return place>=0 && place<n?&f->ware[side][k[place]]:NULL;
}
static int f_ware(void *ctx,int place,aw_barter_ware_t *w){
    fake_t *f=(fake_t *)ctx;const fake_ware_t *x;
    if(f->page!=PAGE_WINDOW || !(x=at(f,f->side,place)))return 0;
    memset(w,0,sizeof(*w));strcpy(w->id,x->id);strcpy(w->name,x->name);
    w->count=x->count;w->asked=x->price;w->in_offer=x->in_offer;w->worn=x->worn;
    if(f->side==1)w->refused=f->out[x-f->ware[1]];
    return 1;
}
static int f_in_offer(void *ctx){
    fake_t *f=(fake_t *)ctx;int s,i,n=0;
    for(s=0;s<2;s++)for(i=0;i<f->wares[s];i++)n+=f->ware[s][i].in_offer;
    return n;
}
static long merchant_offer(const fake_t *f){   /* below 0 the player pays it */
    int i;long b=0;
    for(i=0;i<f->wares[0];i++)b-=(long)f->ware[0][i].in_offer*f->ware[0][i].price;
    for(i=0;i<f->wares[1];i++)b+=(long)f->ware[1][i].in_offer*f->ware[1][i].price;
    return b;
}
static long f_balance(void *ctx){   /* the offer: the merchant's own, or as typed or Max Sale set it */
    fake_t *f=(fake_t *)ctx;
    return f->bal_set?f->bal:merchant_offer(f);
}
static long f_gold(void *ctx){return ((fake_t *)ctx)->gold;}
static long f_carried(void *ctx,const char *id){   /* the player's own and what he bought of the merchant's */
    fake_t *f=(fake_t *)ctx;int k;long n=0;
    for(k=0;k<f->wares[0];k++)if(!strcmp(f->ware[0][k].id,id))n+=f->carried[k];
    for(k=0;k<f->wares[1];k++)if(!strcmp(f->ware[1][k].id,id))n+=f->ware[1][k].count;
    return n;
}
static int same_text(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        char x=*a>='A' && *a<='Z'?(char)(*a+32):*a,y=*b>='A' && *b<='Z'?(char)(*b+32):*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
static int f_left_out(void *ctx,const char *item,aw_barter_ware_t *w){
    fake_t *f=(fake_t *)ctx;int k;
    for(k=0;k<f->wares[1];k++)
        if(f->ware[1][k].count>0 && (same_text(f->ware[1][k].id,item) || same_text(f->ware[1][k].name,item))){
            strcpy(w->id,f->ware[1][k].id);strcpy(w->name,f->ware[1][k].name);w->count=f->ware[1][k].count;
            return AW_BARTER_OUT_OTHER;   /* carried, and not in the grid: its own reason (a refused one is a cell) */
        }
    return AW_BARTER_OUT_NOT_CARRIED;
}
static int f_stolen(void *ctx,const char *id){
    fake_t *f=(fake_t *)ctx;int k;
    for(k=0;k<f->wares[1];k++)if(!strcmp(f->ware[1][k].id,id))return f->stolen[k]>0;
    return 0;
}
static long f_merchant(void *ctx){return ((fake_t *)ctx)->merchant;}
static unsigned long f_served(void *ctx,int *refused,long *entry){
    fake_t *f=(fake_t *)ctx;
    if(refused)*refused=f->served_refused;
    if(entry)*entry=f->served_entry;
    return f->served;
}
static const char *f_speaker(void *ctx,unsigned long *reference){(void)ctx;*reference=12345;return "Jobasha";}
static int f_disposition(void *ctx){(void)ctx;return 40;}
static void drop_offer(fake_t *f){int s,i;for(s=0;s<2;s++)for(i=0;i<f->wares[s];i++)f->ware[s][i].in_offer=0;}
/* the window's Offer (aw_dialwin.c bw_offer): its checks, the haggle, everything moved, the window closed */
static void offer(fake_t *f){
    long b=f_balance(f);int s,i;
    if(!f_in_offer(f) || f->dead_offer)return;
    if(b<0 && f->gold<-b)return;                     /* sBarterDialog1 */
    if(b>0 && f->merchant<b)return;                  /* sBarterDialog2 */
    for(i=0;i<f->wares[1];i++)if(f->ware[1][i].in_offer && f->stolen[i]){   /* sNotifyMessage49: back to its owner */
        f->ware[1][i].count-=f->ware[1][i].in_offer;drop_offer(f);f->page=PAGE_NONE;return;}
    /* the haggle: an offer no worse for the merchant than his own is taken; another as the stand-in's roll says */
    if(b>merchant_offer(f) && f->haggle_refuses)return;   /* sNotifyMessage9 */
    f->bal_set=0;
    for(s=0;s<2;s++)for(i=0;i<f->wares[s];i++){
        fake_ware_t *x=&f->ware[s][i];
        if(!x->in_offer)continue;
        if(s==0){f->carried[i]+=x->in_offer;x->count-=x->in_offer;}
        else x->count-=x->in_offer;
    }
    f->gold+=b+(f->cheat?-1:0);f->merchant-=b;
    drop_offer(f);f->page=PAGE_TOPICS;f->topic_sel=-1;
}
static void put(fake_t *f,int side,fake_ware_t *x,int n){
    int left=x->count-x->in_offer;
    (void)side;
    if(n>left)n=left;
    if(n>0)x->in_offer+=n;
    f->bal_set=f->bal_typing=0;   /* the offer is the merchant's again, the next digit types over it */
}
/* the window's own answer to a key (aw_dialwin.c key and ask, aw_barterwin.c AW_BarterWinKey, the count box) */
static void f_press(void *ctx,int key){
    fake_t *f=(fake_t *)ctx;int kind[16],k[WARES],n,s;fake_ware_t *x;
    if(f->nkeys<512)f->keys[f->nkeys++]=key;
    if(f->count_box){   /* the count box holds the keys: digits (the first replaces), Enter its OK, Esc its Cancel */
        if(key>=AW_BARTER_KEY_DIGIT && key<=AW_BARTER_KEY_LAST){
            if(f->lazy_count)return;
            f->typed=f->fresh?key-AW_BARTER_KEY_DIGIT:f->typed*10+key-AW_BARTER_KEY_DIGIT;f->fresh=0;return;}
        if(key==AW_BARTER_KEY_ENTER){f->count_box=0;put(f,f->box_side,&f->ware[f->box_side][f->box_k],f->typed<1?1:f->typed);}
        if(key==AW_BARTER_KEY_ESCAPE)f->count_box=0;
        return;
    }
    if(f->page==PAGE_TOPICS){
        n=topic_rows(f,kind);
        if(key==AW_BARTER_KEY_TAB){f->text_keys=0;return;}
        if(f->text_keys)return;
        if(key==AW_BARTER_KEY_HOME){f->topic_sel=0;return;}
        if(key==AW_BARTER_KEY_DOWN){
            if(f->lazy_down)return;
            if(f->topic_sel<n-1)f->topic_sel++;
            if(kind[f->topic_sel]==-2 && f->topic_sel<n-1)f->topic_sel++;
            return;
        }
        if(key==AW_BARTER_KEY_ENTER && f->topic_sel>=0 && f->topic_sel<n && kind[f->topic_sel]==AW_BARTER_ROW_SERVICE){
            f->served++;f->served_refused=f->refuse;f->served_entry=f->refuse?42:-1;
            if(!f->refuse){f->page=PAGE_WINDOW;f->side=0;f->sel[0]=f->sel[1]=0;f->tab=0;}
        }
        return;
    }
    if(f->page!=PAGE_WINDOW)return;
    s=f->side;n=shown(f,s,k);
    if(key>=AW_BARTER_KEY_DIGIT && key<=AW_BARTER_KEY_LAST){   /* the offer typed: the first digit over the shown amount */
        long sign=f_balance(f)<0 || (f_balance(f)==0 && merchant_offer(f)<0)?-1:1,amount=f_balance(f);
        if(f->lazy_offer)return;
        if(amount<0)amount=-amount;
        amount=f->bal_typing?amount*10+(key-AW_BARTER_KEY_DIGIT):key-AW_BARTER_KEY_DIGIT;
        f->bal=sign*amount;f->bal_set=1;f->bal_typing=1;
        return;
    }
    switch(key){
    case AW_BARTER_KEY_MAX:f->bal=f->merchant;f->bal_set=1;f->bal_typing=0;return;
    case AW_BARTER_KEY_ESCAPE:drop_offer(f);f->bal_set=f->bal_typing=0;f->page=PAGE_TOPICS;f->topic_sel=-1;return;
    case AW_BARTER_KEY_TAB:f->tab=(f->tab+1)%5;f->sel[0]=f->sel[1]=0;return;
    case AW_BARTER_KEY_HOME:f->sel[s]=0;return;
    case AW_BARTER_KEY_END:f->sel[s]=n?n-1:0;return;
    case AW_BARTER_KEY_DOWN:
        if(f->lazy_down)return;
        if((n+COLS-1)/COLS>f->sel[s]/COLS+1)f->sel[s]=f->sel[s]+COLS<n?f->sel[s]+COLS:n-1;
        return;
    case AW_BARTER_KEY_RIGHT:
        if(s==0 && (!n || f->sel[0]%COLS==COLS-1 || f->sel[0]>=n-1)){f->side=1;f->sel[1]=0;return;}
        if(f->sel[s]<n-1 && f->sel[s]%COLS<COLS-1)f->sel[s]++;
        return;
    case AW_BARTER_KEY_LEFT:
        if(n && f->sel[s]%COLS>0)f->sel[s]--;
        else if(s==1){f->side=0;f->sel[0]=0;}
        return;
    case AW_BARTER_KEY_ENTER:
        if(!(x=at(f,s,f->sel[s])))return;
        if(x->in_offer){x->in_offer=0;f->bal_set=f->bal_typing=0;return;}
        /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the window refuses a thing the merchant does not take before any
         * count (aw_barterwin.c choose: AW_BW_REFUSE; aw_dialwin.c bw_refuse) */
        if(s==1 && f->out[x-f->ware[1]] && !f->lazy_refuse && !f->count_refused){f->refusals++;return;}
        if(s==1 && f->out[x-f->ware[1]] && f->count_refused && x->count>1){
            f->count_box=1;f->typed=1;f->fresh=1;f->box_side=s;f->box_k=(int)(x-f->ware[s]);return;}
        if(x->count>1){f->count_box=1;f->typed=1;f->fresh=1;f->box_side=s;f->box_k=(int)(x-f->ware[s]);return;}
        put(f,s,x,1);return;
    case AW_BARTER_KEY_OFFER:offer(f);return;
    }
}
static void f_say(void *ctx,const char *line){
    fake_t *f=(fake_t *)ctx;
    if(f->nsaid<32){strncpy(f->said[f->nsaid],line,AW_BARTER_LINE-1);f->said[f->nsaid][AW_BARTER_LINE-1]=0;f->nsaid++;}
}
static int said(const fake_t *f,const char *text){
    int i;
    for(i=0;i<f->nsaid;i++)if(strstr(f->said[i],text))return 1;
    return 0;
}
static void setup(fake_t *f,aw_barter_window_t *w){
    memset(f,0,sizeof(*f));
    f->page=PAGE_TOPICS;f->text_keys=1;f->has_barter=1;f->topic_sel=-1;f->gold=100;f->merchant=500;
    f->ware[0][0]=(fake_ware_t){"bk_progressoftruth","The Progress of Truth",1,25,4,0};
    f->ware[0][1]=(fake_ware_t){"ingred_scrib_jerky_01","Scrib Jerky",5,5,3,0};
    f->ware[0][2]=(fake_ware_t){"p_restore_health_s","Potion of Restore Health",9,12,3,0};
    f->ware[0][3]=(fake_ware_t){"iron dagger","Iron Dagger",1,15,1,0};
    f->ware[0][4]=(fake_ware_t){"common_shirt_01","Common Shirt",2,4,2,0};
    f->ware[0][5]=(fake_ware_t){"misc_com_bucket_01","Bucket",1,1,4,0};
    f->wares[0]=6;
    f->ware[1][0]=(fake_ware_t){"iron dagger","Iron Dagger",2,8,1,0};
    f->ware[1][1]=(fake_ware_t){"common_shoes_01","Common Shoes",1,3,2,0};
    f->ware[1][2]=(fake_ware_t){"silver_ring","Silver Ring",1,30,2,0};
    f->wares[1]=3;
    memset(w,0,sizeof(*w));
    w->ctx=f;w->page=f_page;w->blocked=f_blocked;w->rows=f_rows;w->row=f_row;w->place=f_place;w->selected=f_selected;
    w->columns=f_columns;w->text_keys=f_text_keys;w->tab=f_tab;w->count_box=f_count_box;w->ware=f_ware;
    w->in_offer=f_in_offer;w->balance=f_balance;w->gold=f_gold;w->carried=f_carried;w->merchant_gold=f_merchant;
    w->served=f_served;w->speaker=f_speaker;w->press=f_press;w->say=f_say;w->left_out=f_left_out;w->stolen=f_stolen;
    w->disposition=f_disposition;
}
static int pressed(const fake_t *f,int key){int i,n=0;for(i=0;i<f->nkeys;i++)n+=f->keys[i]==key;return n;}

int main(void){
    fake_t f;aw_barter_window_t w;aw_barter_args_t a;char why[200];int r;
    {   /* the words */
        char *buy2[]={"buy","bk_progressoftruth","2"},*one[]={"buy","x"},*buy0[]={"buy","x","0"},*buy101[]={"buy","x","101"};
        char *bare[]={"buy"},*status[]={"status"},*closew[]={"close"},*other[]={"trade","x"},*sell2[]={"sell","iron dagger","2"};
        char *sell1[]={"sell","x"},*sellbare[]={"sell"},*sell0[]={"sell","x","0"};
        CHECK(AW_BarterArgs(3,buy2,&a,why,sizeof why) && a.what==AW_BARTER_BUY && !strcmp(a.item,"bk_progressoftruth") &&
              a.count==2);
        CHECK(AW_BarterArgs(2,one,&a,why,sizeof why) && a.what==AW_BARTER_BUY && a.count==1);
        CHECK(!AW_BarterArgs(3,buy0,&a,why,sizeof why) && strstr(why,"the count is 1 to 100"));
        CHECK(!AW_BarterArgs(3,buy101,&a,why,sizeof why));
        CHECK(!AW_BarterArgs(1,bare,&a,why,sizeof why) && strstr(why,"expected the ware's record id"));
        CHECK(AW_BarterArgs(1,status,&a,why,sizeof why) && a.what==AW_BARTER_STATUS);
        CHECK(AW_BarterArgs(0,status,&a,why,sizeof why) && a.what==AW_BARTER_STATUS);
        CHECK(AW_BarterArgs(1,closew,&a,why,sizeof why) && a.what==AW_BARTER_CLOSE);
        CHECK(!AW_BarterArgs(2,other,&a,why,sizeof why) &&
              strstr(why,"trade: expected buy ITEM [COUNT], sell ITEM [COUNT], status or close"));
        CHECK(AW_BarterArgs(3,sell2,&a,why,sizeof why) && a.what==AW_BARTER_SELL && !strcmp(a.item,"iron dagger") &&
              a.count==2);
        CHECK(AW_BarterArgs(2,sell1,&a,why,sizeof why) && a.what==AW_BARTER_SELL && a.count==1);
        CHECK(!AW_BarterArgs(1,sellbare,&a,why,sizeof why) && strstr(why,"sell: expected the carried thing's record id"));
        CHECK(!AW_BarterArgs(3,sell0,&a,why,sizeof why) && strstr(why,"sell x: the count is 1 to 100"));
    }
    /* a purchase of three: the Barter row, the cell (a row down, a cell right: the fifth thing is row 1 of the grid),
     * the count box's 3 and its Enter, Offer; the window closes itself on the accepted offer */
    setup(&f,&w);f.ware[0][4].count=4;
    r=AW_BarterBuy(&w,"Common Shirt",3,-1);
    CHECK(r==AW_BARTER_DONE);
    CHECK(said(&f,"barter: buy: offer: 3 common_shirt_01 \"Common Shirt\" for 12 gold (the window asks 12), gold 100 -> 88, "
               "carried 0 -> 3\n"));
    CHECK(said(&f,"barter: buy: done: 3 common_shirt_01 (\"Common Shirt\") from Jobasha (reference 12345) for 12 gold (each "
               "4), gold 100 -> 88, carried 0 -> 3, the merchant's gold 500 -> 512; the Barter page closed\n"));
    CHECK(f.page==PAGE_TOPICS && pressed(&f,AW_BARTER_KEY_TAB)==1 && pressed(&f,AW_BARTER_KEY_OFFER)==1);
    CHECK(pressed(&f,AW_BARTER_KEY_DOWN)>=1 && pressed(&f,AW_BARTER_KEY_DIGIT+3)==1 && !pressed(&f,AW_BARTER_KEY_ESCAPE));
    /* one of one: no count box, Enter puts it in */
    setup(&f,&w);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_DONE && f.carried[0]==1 && f.gold==75);
    CHECK(said(&f,"barter: buy: done: 1 bk_progressoftruth (\"The Progress of Truth\") from Jobasha (reference 12345) for 25 "
               "gold (each 25), gold 100 -> 75, carried 0 -> 1, the merchant's gold 500 -> 525; the Barter page closed\n"));
    CHECK(!pressed(&f,AW_BARTER_KEY_DIGIT+1));
    /* the refusals of a purchase, nothing moved, the window closed by its Cancel */
    setup(&f,&w);f.gold=20;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_REFUSED && f.gold==20 && f.carried[0]==0);
    CHECK(said(&f,"barter: buy: REFUSED: not enough gold: 1 bk_progressoftruth \"The Progress of Truth\" cost 25 gold, the "
               "player has 20 (the window's own refusal); 0 of 1 bought"));
    CHECK(f.page==PAGE_TOPICS && pressed(&f,AW_BARTER_KEY_ESCAPE)==1 && !f_in_offer(&f));
    setup(&f,&w);
    CHECK(AW_BarterBuy(&w,"silt strider",1,-1)==AW_BARTER_REFUSED && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: buy: REFUSED: not sold here: Jobasha (reference 12345) offers no silt strider in the Barter window; "
               "the Barter page closed\n"));
    setup(&f,&w);
    CHECK(AW_BarterBuy(&w,"ingred_scrib_jerky_01",9,-1)==AW_BARTER_REFUSED && f.carried[1]==0 && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: buy: REFUSED: not sold here: 9 ingred_scrib_jerky_01 \"Scrib Jerky\" asked, Jobasha (reference "
               "12345) offers 5; the Barter page closed\n"));
    setup(&f,&w);f.has_barter=0;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_REFUSED);
    CHECK(said(&f,"barter: buy: REFUSED: no barter: Jobasha (reference 12345) offers no Barter\n"));
    setup(&f,&w);f.refuse=1;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_REFUSED && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: buy: REFUSED: service refusal: Jobasha (reference 12345) refused its Barter with its Service "
               "Refusal (INFO entry 42)\n"));
    /* a window on another tab is brought round to All first; a window already open stays the word's */
    setup(&f,&w);f.page=PAGE_WINDOW;f.tab=3;
    CHECK(AW_BarterBuy(&w,"Iron Dagger",1,-1)==AW_BARTER_DONE && f.carried[3]==1 && pressed(&f,AW_BARTER_KEY_TAB)==2);
    /* the window does not do what its keys ask: the word fails and says why; nothing is bought around it */
    setup(&f,&w);f.lazy_down=1;
    CHECK(AW_BarterBuy(&w,"Common Shirt",1,-1)==AW_BARTER_FAILED && f.carried[4]==0);
    CHECK(said(&f,"barter: buy: FAILED: the Barter row: the Down arrow did not move the selection"));
    setup(&f,&w);f.page=PAGE_WINDOW;f.lazy_down=1;f.ware[0][4].count=2;
    CHECK(AW_BarterBuy(&w,"Common Shirt",1,-1)==AW_BARTER_FAILED);
    CHECK(said(&f,"barter: buy: FAILED: common_shirt_01's cell: the Down arrow did not move the selection"));
    setup(&f,&w);f.lazy_count=1;
    CHECK(AW_BarterBuy(&w,"ingred_scrib_jerky_01",2,-1)==AW_BARTER_FAILED && f.carried[1]==0);
    CHECK(said(&f,"barter: buy: FAILED: ingred_scrib_jerky_01's cell: Enter put 1 of it into the offer, not 2\n"));
    setup(&f,&w);f.cheat=1;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_FAILED);
    CHECK(said(&f,"barter: buy: FAILED: Offer closed the Barter window and moved the gold 100 -> 74"));
    setup(&f,&w);f.dead_offer=1;   /* an Offer that does nothing at all and says nothing the purses explain */
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_FAILED && f.page==PAGE_WINDOW);
    CHECK(said(&f,"barter: buy: FAILED: Offer traded nothing for 25 gold"));
    /* BARTER-UI-ICONS-62 slice 3: the offer typed into the window (its digits), Max Sale; the haggle decides */
    setup(&f,&w);f.haggle_refuses=1;   /* an offer under his price, refused by the haggle: nothing moves */
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,20)==AW_BARTER_REFUSED && f.gold==100 && f.carried[0]==0 &&
          f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: buy: REFUSED: offer refused: 20 gold offered for 1 bk_progressoftruth \"The Progress of Truth\", "
               "the window asks 25 (the haggle's own refusal, sNotifyMessage9); 0 of 1 bought for 0 gold, gold 100 -> 100, "
               "carried 0 -> 0; the Barter page closed\n"));
    CHECK(pressed(&f,AW_BARTER_KEY_DIGIT+2)==1 && pressed(&f,AW_BARTER_KEY_DIGIT+0)==1);
    setup(&f,&w);   /* the same offer accepted: the done line names it */
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,20)==AW_BARTER_DONE && f.gold==80 && f.carried[0]==1 && f.merchant==520);
    CHECK(said(&f,"barter: buy: offer: 1 bk_progressoftruth \"The Progress of Truth\" for 20 gold (the window asks 25), gold "
               "100 -> 80, carried 0 -> 1\n"));
    CHECK(said(&f,"barter: buy: done: 1 bk_progressoftruth (\"The Progress of Truth\") from Jobasha (reference 12345) for 20 "
               "gold (offered 20, the window asked 25), gold 100 -> 80, carried 0 -> 1, the merchant's gold 500 -> 520; the "
               "Barter page closed\n"));
    setup(&f,&w);f.lazy_offer=1;   /* the offer did not take the digits: the word fails, nothing offered */
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,20)==AW_BARTER_FAILED && f.carried[0]==0 && !pressed(&f,AW_BARTER_KEY_OFFER));
    CHECK(said(&f,"barter: buy: FAILED: the window's offer: typing 20 into the offer left it at 25\n"));
    /* a sale to a merchant who holds less than the thing's price: Max Sale asks his gold, no worse for him, taken
     * (rung 55: Maren Uvaren holding 750 against an offer of 765) */
    setup(&f,&w);f.merchant=20;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,1)==AW_BARTER_DONE && f.ware[1][2].count==0 && f.gold==120 && f.merchant==0);
    CHECK(said(&f,"barter: sell: done: 1 silver_ring (\"Silver Ring\") to Jobasha (reference 12345) for 20 gold (offered 20, "
               "the window asked 30), gold 100 -> 120, carried 1 -> 0, the merchant's gold 20 -> 0; the Barter page closed\n"));
    CHECK(pressed(&f,AW_BARTER_KEY_MAX)==1);
    setup(&f,&w);f.merchant=20;   /* the same sale at his price: he cannot pay */
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_REFUSED && f.ware[1][2].count==1);
    setup(&f,&w);f.haggle_refuses=1;   /* asking more than he offers, refused */
    CHECK(AW_BarterSell(&w,"silver_ring",1,40,0)==AW_BARTER_REFUSED && f.ware[1][2].count==1 && f.gold==100);
    CHECK(said(&f,"barter: sell: REFUSED: offer refused: 40 gold offered for 1 silver_ring \"Silver Ring\", the window offers "
               "30 (the haggle's own refusal, sNotifyMessage9); 0 of 1 sold for 0 gold"));
    setup(&f,&w);   /* asking more, taken by the haggle: the gold the player asked */
    CHECK(AW_BarterSell(&w,"silver_ring",1,40,0)==AW_BARTER_DONE && f.gold==140 && f.merchant==460);
    {   /* the words */
        char *o1[]={"buy","x","2","offer","15"},*o2[]={"sell","x","max"},*o3[]={"sell","x","3","max"},*o4[]={"buy","x","max"};
        char *o5[]={"sell","x","offer"},*o6[]={"buy","x","offer","12a"},*o7[]={"buy","x","offer","0"};
        char *o8[]={"buy","x","2","offer","1","more"};
        CHECK(AW_BarterArgs(5,o1,&a,why,sizeof why) && a.count==2 && a.offer==15 && !a.max);
        CHECK(AW_BarterArgs(3,o2,&a,why,sizeof why) && a.what==AW_BARTER_SELL && a.count==1 && a.max && a.offer==-1);
        CHECK(AW_BarterArgs(4,o3,&a,why,sizeof why) && a.count==3 && a.max);
        CHECK(!AW_BarterArgs(3,o4,&a,why,sizeof why) && strstr(why,"buy: expected ITEM [COUNT] [offer N]"));
        CHECK(!AW_BarterArgs(3,o5,&a,why,sizeof why) && strstr(why,"sell: expected ITEM [COUNT] [offer N | max]"));
        CHECK(!AW_BarterArgs(4,o6,&a,why,sizeof why) && strstr(why,"the offer is 0 to 9999999 gold, not 12a"));
        CHECK(AW_BarterArgs(4,o7,&a,why,sizeof why) && a.offer==0);
        CHECK(!AW_BarterArgs(6,o8,&a,why,sizeof why));
        CHECK(AW_BarterArgs(2,o1,&a,why,sizeof why) && a.offer==-1 && !a.max);
    }
    setup(&f,&w);f.page=PAGE_WINDOW;f.ware[0][5].in_offer=1;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_FAILED && f.ware[0][5].in_offer==1);
    CHECK(said(&f,"barter: buy: FAILED: the window's offer already holds things"));
    setup(&f,&w);f.blocked="a Choice is open";
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_FAILED && said(&f,"barter: buy: FAILED: a Choice is open\n"));
    setup(&f,&w);f.page=PAGE_NONE;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_FAILED && said(&f,"barter: buy: FAILED: no conversation open"));
    /* a sale: the Barter row, the player's grid (End, Right), the thing's cell, the count, Offer */
    setup(&f,&w);
    CHECK(AW_BarterSell(&w,"iron dagger",2,-1,0)==AW_BARTER_DONE && f.ware[1][0].count==0 && f.gold==116 && f.merchant==484);
    CHECK(said(&f,"barter: sell: offer: 2 iron dagger \"Iron Dagger\" for 16 gold (the window offers 16), gold 100 -> 116, "
               "carried 2 -> 0, the merchant's gold 500 -> 484\n"));
    CHECK(said(&f,"barter: sell: done: 2 iron dagger (\"Iron Dagger\") to Jobasha (reference 12345) for 16 gold (each 8), gold "
               "100 -> 116, carried 2 -> 0, the merchant's gold 500 -> 484; the Barter page closed\n"));
    CHECK(pressed(&f,AW_BARTER_KEY_END)==1 && pressed(&f,AW_BARTER_KEY_RIGHT)>=1);
    /* back from the player's grid to the merchant's: Home and Left */
    setup(&f,&w);f.page=PAGE_WINDOW;f.side=1;
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1,-1)==AW_BARTER_DONE && pressed(&f,AW_BARTER_KEY_LEFT)==1);
    /* the sale's refusals */
    setup(&f,&w);
    CHECK(AW_BarterSell(&w,"glass armor",1,-1,0)==AW_BARTER_REFUSED && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: sell: REFUSED: not carried: the player carries no glass armor; the Barter page closed\n"));
    setup(&f,&w);
    CHECK(AW_BarterSell(&w,"common_shoes_01",2,-1,0)==AW_BARTER_REFUSED);
    CHECK(said(&f,"barter: sell: REFUSED: not carried: 2 common_shoes_01 \"Common Shoes\" asked, the player carries 1; the "
               "Barter page closed\n"));
    /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: a worn thing is no refusal any more: its cell is sold as any other (the window
     * takes it off as it is offered, aw_dialwin.c bw_put), and the status names a worn cell */
    setup(&f,&w);f.ware[1][2].worn=1;
    CHECK(AW_BarterSell(&w,"Silver Ring",1,-1,0)==AW_BARTER_DONE && said(&f,"barter: sell: done: 1 silver_ring"));
    setup(&f,&w);f.page=PAGE_WINDOW;f.side=1;f.ware[1][2].worn=1;f.ware[1][0].worn=-1;
    AW_BarterStatus(&w);
    CHECK(said(&f,"\"Silver Ring\" (1), ") && said(&f," gold, worn\n") && said(&f," gold, taken off"));
    /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a summoned thing and a thing the merchant does not buy are cells of the
     * player's grid (OpenMW 0.53: the player's side lists his whole inventory); the word chooses the cell and presses
     * Enter as a player does, the window refuses it (its line, nothing into the offer, no count box), then the word
     * closes the window and says why. Before, the grid left them out and the word read the reason beside the window */
    setup(&f,&w);f.out[2]=AW_BARTER_OUT_SUMMONED;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_REFUSED && f.refusals==1 && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: sell: REFUSED: summoned: silver_ring \"Silver Ring\" is a summoned thing, never sold (the "
               "original's sBarterDialog9); the Barter page closed\n"));
    CHECK(f.ware[1][2].count==1 && f.gold==100 && f.merchant==500 && !pressed(&f,AW_BARTER_KEY_OFFER));
    setup(&f,&w);f.out[2]=AW_BARTER_OUT_NOT_BOUGHT;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_REFUSED && f.refusals==1 && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: sell: REFUSED: not bought here: Jobasha (reference 12345) does not buy silver_ring \"Silver "
               "Ring\": its Barter flags leave that kind out (the original's sBarterDialog4); the Barter page closed\n"));
    CHECK(f.ware[1][2].count==1 && f.gold==100 && !pressed(&f,AW_BARTER_KEY_OFFER));
    /* the refusal comes first, before the count (inventorywindow.cpp 304-322 precede the count dialog): two of a thing
     * carried once, not bought here, is "not bought here", the cell pressed */
    setup(&f,&w);f.out[1]=AW_BARTER_OUT_NOT_BOUGHT;
    CHECK(AW_BarterSell(&w,"common_shoes_01",2,-1,0)==AW_BARTER_REFUSED && f.refusals==1);
    CHECK(said(&f,"barter: sell: REFUSED: not bought here: Jobasha (reference 12345) does not buy common_shoes_01"));
    /* gold: a stack of the player's grid the merchant never buys (misc.cpp canSell), refused by its cell, no count box */
    setup(&f,&w);f.ware[1][3]=(fake_ware_t){"gold_001","Gold",100,1,4,0};f.wares[1]=4;f.out[3]=AW_BARTER_OUT_NOT_BOUGHT;
    CHECK(AW_BarterSell(&w,"gold_001",5,-1,0)==AW_BARTER_REFUSED && f.refusals==1 && !pressed(&f,AW_BARTER_KEY_DIGIT+5));
    CHECK(said(&f,"barter: sell: REFUSED: not bought here: Jobasha (reference 12345) does not buy gold_001 \"Gold\""));
    /* a window that does not refuse it fails the word: it went into the offer, or the count box asked how many */
    setup(&f,&w);f.out[2]=AW_BARTER_OUT_NOT_BOUGHT;f.lazy_refuse=1;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_FAILED && !pressed(&f,AW_BARTER_KEY_OFFER));
    CHECK(said(&f,"barter: sell: FAILED: silver_ring's cell: Enter put a thing the merchant does not take into the offer\n"));
    setup(&f,&w);f.out[0]=AW_BARTER_OUT_NOT_BOUGHT;f.count_refused=1;
    CHECK(AW_BarterSell(&w,"iron dagger",1,-1,0)==AW_BARTER_FAILED);
    CHECK(said(&f,"barter: sell: FAILED: iron dagger's cell: Enter asked how many of a thing the merchant does not take"));
    /* the status lists a refused cell with its reason in place of a price */
    setup(&f,&w);f.page=PAGE_WINDOW;f.side=1;f.out[2]=AW_BARTER_OUT_NOT_BOUGHT;f.out[1]=AW_BARTER_OUT_SUMMONED;
    AW_BarterStatus(&w);
    CHECK(said(&f,"barter: open: Sell: Jobasha (reference 12345), 3 wares,"));
    CHECK(said(&f,"barter: ware 2: silver_ring \"Silver Ring\" (1), not bought here (sBarterDialog4)\n"));
    CHECK(said(&f,"barter: ware 1: common_shoes_01 \"Common Shoes\" (1), summoned (sBarterDialog9)\n"));
    CHECK(said(&f,"barter: ware 0: iron dagger \"Iron Dagger\" (2), 8 gold, selected\n"));
    /* a thing the grid leaves out for its own reason (the werewolf robe): not offered, read beside the window */
    setup(&f,&w);f.hidden[2]=1;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_REFUSED && !f.refusals);
    CHECK(said(&f,"barter: sell: REFUSED: not offered: the player's grid shows no silver_ring (1 carried); the Barter page "
               "closed\n"));
    setup(&f,&w);f.merchant=20;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_REFUSED && f.ware[1][2].count==1 && f.page==PAGE_TOPICS);
    CHECK(said(&f,"barter: sell: REFUSED: merchant cannot pay: 1 silver_ring \"Silver Ring\" sell for 30 gold, Jobasha "
               "(reference 12345) has 20 (the window's own refusal, sBarterDialog2); 0 of 1 sold"));
    setup(&f,&w);f.stolen[2]=1;
    CHECK(AW_BarterSell(&w,"silver_ring",1,-1,0)==AW_BARTER_REFUSED && f.page==PAGE_NONE && f.gold==100);
    CHECK(said(&f,"barter: sell: REFUSED: stolen goods: silver_ring \"Silver Ring\" offered to Jobasha (reference 12345), "
               "from whom or whose faction it was stolen: 1 taken back"));
    /* close and status */
    setup(&f,&w);
    CHECK(AW_BarterClose(&w)==AW_BARTER_FAILED && said(&f,"barter: close: FAILED: the conversation shows no Barter window"));
    setup(&f,&w);f.page=PAGE_WINDOW;f.ware[0][1].in_offer=2;
    AW_BarterStatus(&w);
    CHECK(said(&f,"barter: open: Buy: Jobasha (reference 12345), 6 wares, gold 100, the merchant's gold 500, the offer -10 (2 "
               "in it), disposition 40, the All tab\n"));
    CHECK(said(&f,"barter: ware 1: ingred_scrib_jerky_01 \"Scrib Jerky\" (5), 5 gold, 2 in the offer, \n") ||
          said(&f,"barter: ware 1: ingred_scrib_jerky_01 \"Scrib Jerky\" (5), 5 gold, 2 in the offer\n"));
    CHECK(said(&f,"barter: ware 0: bk_progressoftruth \"The Progress of Truth\" (1), 25 gold, selected\n"));
    {   /* the status names the window's tab, and lists that tab's wares only (a macro reads a Tab press off it) */
        fake_t g;aw_barter_window_t v;
        setup(&g,&v);g.page=PAGE_WINDOW;g.tab=2;
        AW_BarterStatus(&v);
        CHECK(said(&g,"barter: open: Buy: Jobasha (reference 12345), 1 ware, gold 100, the merchant's gold 500, the offer 0 (0 "
                   "in it), disposition 40, the Apparel tab\n"));
        CHECK(said(&g,"barter: ware 0: common_shirt_01 \"Common Shirt\" (2), 4 gold, selected\n"));
        v.tab=NULL;g.nsaid=0;AW_BarterStatus(&v);   /* a window that gives no tab: none named */
        CHECK(said(&g,"the offer 0 (0 in it), disposition 40\n"));
    }
    CHECK(AW_BarterClose(&w)==AW_BARTER_DONE && f.page==PAGE_TOPICS && !f_in_offer(&f));
    CHECK(said(&f,"barter: close: done: the conversation's topics again\n"));
    setup(&f,&w);AW_BarterStatus(&w);
    CHECK(said(&f,"barter: closed: the conversation with Jobasha (reference 12345) shows its topics; it offers Barter; "
               "disposition 40\n"));
    w.disposition=NULL;AW_BarterStatus(&w);   /* a window that gives none */
    CHECK(said(&f,"it offers Barter; disposition -1\n"));
    if(failures){printf("aga_barter_test: %d failure(s)\n",failures);return 1;}
    printf("aga_barter_test: ok\n");
    return 0;
}
