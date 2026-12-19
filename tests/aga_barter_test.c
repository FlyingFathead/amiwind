/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_barter_rules.c alone (DBG-BARTER-BUY-BY-SCRIPT-75): dbg barter over a stand-in for the conversation's window that
 * keeps the window's own rules (aw_dialwin.c: the Barter row with its Service Refusal, the Buy page's rows, the
 * trade at the price Enter offers, refused when the gold is short or the haggle refuses, the Back row). The word works
 * it only by its keys: every change below comes from a key the stand-in was given. Checked: a purchase at the page's
 * price takes the gold and gives the item, COUNT times; the refusals by kind (not enough gold, not sold here, no
 * Barter, the Service Refusal, an offer refused) with nothing moved; the page closed after; a window that does not do
 * what its keys ask fails the word, and a trade that takes another sum fails it too.
 * The sale (DBG-BARTER-SELL-BY-SCRIPT-75), the same page's Sell side with the player's things: from the topics through
 * the Barter row and the Buy page's Sell row; a sale at the price the page offers moves the thing, the gold to the
 * player and out of the merchant's gold, COUNT times; the refusals by kind (not carried, more than carried, summoned,
 * not bought here, worn, the merchant's gold short, an offer refused) with nothing moved and the page closed after; a
 * thing stolen from the merchant taken back and the conversation ended; a sale that pays another sum fails the word. */
#include <stdio.h>
#include <string.h>
#include "aw_barter.h"

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

#define WARES 4
#define TOPICS 3
typedef struct {const char *id,*name;int count,price,offer,restocks;} fake_ware_t;
typedef struct {
    int page,text_keys,has_barter,refuse,selection,lazy_down,cheat;
    const char *blocked;
    long gold,merchant,carried[WARES];
    fake_ware_t ware[WARES];int wares;
    fake_ware_t mine[WARES];int mines,out[WARES],stolen[WARES],full;   /* the player's things: COUNT is what is carried;
                                                    OUT why the Sell page leaves one out (0: listed); FULL: no sale moves */
    unsigned long served;int served_refused;long served_entry;
    int keys[512],nkeys;
    char said[32][AW_BARTER_LINE];int nsaid;
} fake_t;

/* the rows of the page the stand-in shows: topics: Persuasion, Barter (when offered), the divider, three topics; Buy:
 * the switch row, the wares on offer (count above 0), Back; Sell: the switch row, the player's things it lists (carried
 * and not left out), Back */
static int rows_of(const fake_t *f,int *kind,int *ware){
    int n=0,k;
    if(f->page==AW_BARTER_PAGE_TOPICS){
        kind[n]=AW_BARTER_ROW_OTHER;ware[n++]=-1;
        if(f->has_barter){kind[n]=AW_BARTER_ROW_SERVICE;ware[n++]=-1;}
        kind[n]=-2;ware[n++]=-1;   /* the divider: the Down arrow steps over it */
        for(k=0;k<TOPICS;k++){kind[n]=AW_BARTER_ROW_OTHER;ware[n++]=-1;}
        return n;
    }
    if(f->page!=AW_BARTER_PAGE_BUY && f->page!=AW_BARTER_PAGE_SELL)return 0;
    kind[n]=AW_BARTER_ROW_SWITCH;ware[n++]=-1;
    if(f->page==AW_BARTER_PAGE_SELL){
        for(k=0;k<f->mines;k++)if(f->mine[k].count>0 && !f->out[k]){kind[n]=AW_BARTER_ROW_WARE;ware[n++]=k;}
    }
    else for(k=0;k<f->wares;k++)if(f->ware[k].count>0){kind[n]=AW_BARTER_ROW_WARE;ware[n++]=k;}
    kind[n]=AW_BARTER_ROW_BACK;ware[n++]=-1;
    return n;
}
static int f_page(void *ctx){return ((fake_t *)ctx)->page;}
static const char *f_blocked(void *ctx){return ((fake_t *)ctx)->blocked;}
static int f_rows(void *ctx){int kind[16],ware[16];return rows_of((fake_t *)ctx,kind,ware);}
static int f_row(void *ctx,int r,int *ware){
    int kind[16],wr[16],n=rows_of((fake_t *)ctx,kind,wr);
    if(r<0 || r>=n)return AW_BARTER_ROW_OTHER;
    if(kind[r]==AW_BARTER_ROW_WARE && ware)*ware=wr[r];
    return kind[r]<0?AW_BARTER_ROW_OTHER:kind[r];
}
static int f_place(void *ctx,int r){return r>=0 && r<f_rows(ctx)?r:-1;}
static int f_selected(void *ctx){return ((fake_t *)ctx)->selection;}
static int f_text_keys(void *ctx){return ((fake_t *)ctx)->text_keys;}
static int f_ware(void *ctx,int k,aw_barter_ware_t *w){
    fake_t *f=(fake_t *)ctx;const fake_ware_t *x;
    if(k<0 || k>=(f->page==AW_BARTER_PAGE_SELL?f->mines:f->wares))return 0;
    x=f->page==AW_BARTER_PAGE_SELL?&f->mine[k]:&f->ware[k];
    memset(w,0,sizeof(*w));
    strcpy(w->id,x->id);strcpy(w->name,x->name);
    w->count=x->count;w->asked=x->price;w->offered=x->offer>0?x->offer:x->price;
    return 1;
}
static long f_gold(void *ctx){return ((fake_t *)ctx)->gold;}
static long f_carried(void *ctx,const char *id){
    fake_t *f=(fake_t *)ctx;int k;
    for(k=0;k<f->wares;k++)if(!strcmp(f->ware[k].id,id))return f->carried[k];
    for(k=0;k<f->mines;k++)if(!strcmp(f->mine[k].id,id))return f->mine[k].count;
    return 0;
}
static int same_text(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        char x=*a>='A' && *a<='Z'?(char)(*a+32):*a,y=*b>='A' && *b<='Z'?(char)(*b+32):*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
/* the player's thing ITEM (its id without case, else its name): its index, -1 not carried */
static int f_mine(const fake_t *f,const char *item){
    int k;
    for(k=0;k<f->mines;k++)if(f->mine[k].count>0 && same_text(f->mine[k].id,item))return k;
    for(k=0;k<f->mines;k++)if(f->mine[k].count>0 && same_text(f->mine[k].name,item))return k;
    return -1;
}
static int f_left_out(void *ctx,const char *item,aw_barter_ware_t *w){
    fake_t *f=(fake_t *)ctx;int k=f_mine(f,item);
    if(k<0)return AW_BARTER_OUT_NOT_CARRIED;
    strcpy(w->id,f->mine[k].id);strcpy(w->name,f->mine[k].name);w->count=f->mine[k].count;
    return f->out[k]?f->out[k]:AW_BARTER_OUT_OTHER;
}
static int f_stolen(void *ctx,const char *id){
    fake_t *f=(fake_t *)ctx;int k;
    for(k=0;k<f->mines;k++)if(!strcmp(f->mine[k].id,id))return f->stolen[k]>0;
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
/* the window's own answer to a key (aw_dialwin.c key, ask, barter_open, trade) */
static void f_press(void *ctx,int key){
    fake_t *f=(fake_t *)ctx;int kind[16],ware[16],n=rows_of(f,kind,ware),k,price;
    if(f->nkeys<512)f->keys[f->nkeys++]=key;
    if(key==AW_BARTER_KEY_TAB){f->text_keys=0;return;}
    if(f->text_keys)return;   /* the arrows and Enter work in the text */
    if(key==AW_BARTER_KEY_HOME){f->selection=n?0:-1;return;}
    if(key==AW_BARTER_KEY_DOWN){
        if(f->lazy_down)return;
        if(f->selection<n-1)f->selection++;
        if(f->selection>=0 && kind[f->selection]==-2 && f->selection<n-1)f->selection++;   /* step_over */
        return;
    }
    if(key!=AW_BARTER_KEY_ENTER || f->selection<0 || f->selection>=n)return;
    switch(kind[f->selection]){
    case AW_BARTER_ROW_SERVICE:
        f->served++;f->served_refused=f->refuse;f->served_entry=f->refuse?42:-1;
        if(!f->refuse){f->page=AW_BARTER_PAGE_BUY;f->selection=-1;}
        return;
    case AW_BARTER_ROW_SWITCH:f->page=f->page==AW_BARTER_PAGE_BUY?AW_BARTER_PAGE_SELL:AW_BARTER_PAGE_BUY;f->selection=-1;return;
    case AW_BARTER_ROW_BACK:f->page=AW_BARTER_PAGE_TOPICS;f->selection=-1;return;
    case AW_BARTER_ROW_WARE:
        if(f->page==AW_BARTER_PAGE_SELL){   /* trade, page 5 */
            k=ware[f->selection];
            price=f->mine[k].offer>0?f->mine[k].offer:f->mine[k].price;
            if(f->merchant<price)return;              /* sBarterDialog2, nothing moved */
            if(f->stolen[k]){                         /* sNotifyMessage49: taken back, the conversation over */
                f->mine[k].count-=f->stolen[k]<f->mine[k].count?f->stolen[k]:f->mine[k].count;
                f->page=AW_BARTER_PAGE_NONE;f->selection=-1;
                return;
            }
            if(price>f->mine[k].price)return;         /* the haggle refuses it here (sNotifyMessage9) */
            if(f->full)return;                        /* the merchant's stock full: nothing moved */
            f->merchant-=price;f->gold+=price+(f->cheat?1:0);f->mine[k].count--;
            f->mine[k].price+=1;                      /* the disposition up by one: the next offer one gold more */
            return;
        }
        if(f->page!=AW_BARTER_PAGE_BUY)return;
        k=ware[f->selection];
        price=f->ware[k].offer>0?f->ware[k].offer:f->ware[k].price;
        if(f->gold<price)return;                       /* sBarterDialog1, nothing moved */
        if(price<f->ware[k].price)return;              /* the haggle refuses it here (sNotifyMessage9) */
        f->gold-=price+(f->cheat?1:0);f->merchant+=price;f->carried[k]+=1;
        if(!f->ware[k].restocks)f->ware[k].count--;
        f->ware[k].price-=f->ware[k].price>30?1:0;      /* the disposition up by one: the next offer one gold less */
        return;
    default:return;
    }
}
static void f_say(void *ctx,const char *line){
    fake_t *f=(fake_t *)ctx;
    if(f->nsaid<32){strncpy(f->said[f->nsaid],line,AW_BARTER_LINE-1);f->said[f->nsaid][AW_BARTER_LINE-1]=0;f->nsaid++;}
}
static aw_barter_window_t window(fake_t *f){
    aw_barter_window_t w;
    memset(&w,0,sizeof(w));
    w.ctx=f;w.page=f_page;w.blocked=f_blocked;w.rows=f_rows;w.row=f_row;w.place=f_place;w.selected=f_selected;
    w.text_keys=f_text_keys;w.ware=f_ware;w.gold=f_gold;w.carried=f_carried;w.merchant_gold=f_merchant;
    w.served=f_served;w.speaker=f_speaker;w.press=f_press;w.say=f_say;w.left_out=f_left_out;w.stolen=f_stolen;
    return w;
}
/* the player's things: two guides to Balmora (25 gold each on the page), two iron daggers (one worn: the page lists
 * none), a diamond (Jobasha buys no ingredient), a bound dagger (summoned) */
static void things(fake_t *f){
    f->mine[0].id="bk_guide_to_balmora";f->mine[0].name="Guide to Balmora";f->mine[0].count=2;f->mine[0].price=25;
    f->mine[1].id="iron dagger";f->mine[1].name="Iron Dagger";f->mine[1].count=2;f->mine[1].price=6;
    f->out[1]=AW_BARTER_OUT_EQUIPPED;
    f->mine[2].id="ingred_diamond_01";f->mine[2].name="Diamond";f->mine[2].count=1;f->mine[2].price=187;
    f->out[2]=AW_BARTER_OUT_NOT_BOUGHT;
    f->mine[3].id="bound_dagger";f->mine[3].name="Bound Dagger";f->mine[3].count=1;f->mine[3].price=0;
    f->out[3]=AW_BARTER_OUT_SUMMONED;
    f->mines=4;
}
/* Jobasha's topics with Barter offered, 300 gold carried; on his page the Progress of Truth (one copy, 60 gold) and a
 * restocking scroll paper (5 gold) */
static void setup(fake_t *f){
    memset(f,0,sizeof(*f));
    f->page=AW_BARTER_PAGE_TOPICS;f->has_barter=1;f->selection=-1;f->gold=300;f->merchant=1000;
    f->ware[0].id="BK_ProgressOfTruth";f->ware[0].name="Progress of Truth";f->ware[0].count=1;f->ware[0].price=60;
    f->ware[1].id="sc_paper plain";f->ware[1].name="Paper";f->ware[1].count=5;f->ware[1].price=5;f->ware[1].restocks=1;
    f->ware[2].id="bk_words_of_the_wind";f->ware[2].name="Words of the Wind";f->ware[2].count=3;f->ware[2].price=40;
    f->wares=3;
}
static const char *last(const fake_t *f){return f->nsaid?f->said[f->nsaid-1]:"";}
static int pressed_only_keys(const fake_t *f){
    int i;
    for(i=0;i<f->nkeys;i++)if(f->keys[i]<AW_BARTER_KEY_HOME || f->keys[i]>AW_BARTER_KEY_TAB)return 0;
    return 1;
}

int main(void){
    fake_t f;aw_barter_window_t w;aw_barter_args_t a;char why[200];int r;
    char *buy2[]={"buy","bk_progressoftruth","2"},*buy0[]={"buy","x","0"},*buy101[]={"buy","x","101"},*bare[]={"buy"};
    char *status[]={"status"},*closew[]={"close"},*other[]={"trade","x"},*one[]={"BUY","Progress of Truth"};
    char *sell2[]={"sell","iron dagger","2"},*sell1[]={"SELL","Guide to Balmora"},*sellbare[]={"sell"};
    char *sell0[]={"sell","x","0"};

    /* the words */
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
    /* DBG-BARTER-SELL-BY-SCRIPT-75: sell ITEM [COUNT] */
    CHECK(AW_BarterArgs(3,sell2,&a,why,sizeof why) && a.what==AW_BARTER_SELL && !strcmp(a.item,"iron dagger") &&
          a.count==2);
    CHECK(AW_BarterArgs(2,sell1,&a,why,sizeof why) && a.what==AW_BARTER_SELL && a.count==1);
    CHECK(!AW_BarterArgs(1,sellbare,&a,why,sizeof why) && strstr(why,"sell: expected the carried thing's record id"));
    CHECK(!AW_BarterArgs(3,sell0,&a,why,sizeof why) && strstr(why,"sell x: the count is 1 to 100"));

    /* a purchase from the topics: the Barter row by its keys, the ware's row, Enter at the page's price, then Back */
    setup(&f);w=window(&f);
    r=AW_BarterBuy(&w,"bk_progressoftruth",1);
    CHECK(r==AW_BARTER_DONE);
    CHECK(f.gold==240 && f.carried[0]==1 && f.merchant==1060 && f.ware[0].count==0 && f.served==1);
    CHECK(f.page==AW_BARTER_PAGE_TOPICS);   /* the page closed after: the conversation's topics again */
    CHECK(pressed_only_keys(&f));
    CHECK(!strcmp(f.said[0],"barter: buy: 1 of 1: bk_progressoftruth \"Progress of Truth\" for 60 gold (the page asks 60), "
                  "gold 300 -> 240, carried 0 -> 1\n"));
    CHECK(!strcmp(last(&f),"barter: buy: done: 1 bk_progressoftruth (\"Progress of Truth\") from Jobasha (reference 12345) "
                  "for 60 gold (each 60), gold 300 -> 240, carried 0 -> 1, the merchant's gold 1000 -> 1060; the Barter "
                  "page closed\n"));

    /* COUNT: three, each at the page's price as it is offered then (the disposition moves it), the gold taken */
    setup(&f);w=window(&f);
    r=AW_BarterBuy(&w,"bk_words_of_the_wind",3);
    CHECK(r==AW_BARTER_DONE && f.carried[2]==3 && f.gold==300-40-39-38 && f.merchant==1000+40+39+38 && f.ware[2].count==0);
    CHECK(strstr(last(&f),"barter: buy: done: 3 bk_words_of_the_wind (\"Words of the Wind\") from Jobasha (reference 12345) "
                 "for 117 gold (the first 40, the last 38), gold 300 -> 183, carried 0 -> 3") == last(&f));
    CHECK(f.nsaid==4 && strstr(f.said[2],"barter: buy: 3 of 3: bk_words_of_the_wind") == f.said[2]);

    /* by the ware's name; a restocking ware is never used up */
    setup(&f);w=window(&f);
    CHECK(AW_BarterBuy(&w,"paper",4)==AW_BARTER_DONE && f.carried[1]==4 && f.gold==280 && f.ware[1].count==5);

    /* the gold short: the page's own refusal, nothing moved, the page closed */
    setup(&f);f.gold=50;w=window(&f);
    r=AW_BarterBuy(&w,"bk_progressoftruth",1);
    CHECK(r==AW_BARTER_REFUSED && f.gold==50 && f.carried[0]==0 && f.merchant==1000 && f.page==AW_BARTER_PAGE_TOPICS);
    CHECK(!strcmp(last(&f),"barter: buy: REFUSED: not enough gold: bk_progressoftruth \"Progress of Truth\" costs 60 gold, "
                  "the player has 50 (the page's own refusal); 0 of 1 bought for 0 gold, gold 50 -> 50, carried 0 -> 0; the "
                  "Barter page closed\n"));
    /* short after two: the two kept, the third refused */
    setup(&f);f.gold=100;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_words_of_the_wind",3)==AW_BARTER_REFUSED && f.carried[2]==2 && f.gold==21);
    CHECK(strstr(last(&f),"REFUSED: not enough gold: bk_words_of_the_wind \"Words of the Wind\" costs 38 gold, the player "
                 "has 21") && strstr(last(&f),"; 2 of 3 bought for 79 gold, gold 100 -> 21, carried 0 -> 2;"));

    /* not on his page; sold out after the one copy */
    setup(&f);w=window(&f);
    CHECK(AW_BarterBuy(&w,"misc_skooma",1)==AW_BARTER_REFUSED && f.page==AW_BARTER_PAGE_TOPICS && f.gold==300);
    CHECK(!strcmp(last(&f),"barter: buy: REFUSED: not sold here: Jobasha (reference 12345) offers no misc_skooma on its "
                  "Barter page; the Barter page closed\n"));
    setup(&f);w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",2)==AW_BARTER_REFUSED && f.carried[0]==1 && f.gold==240);
    CHECK(strstr(last(&f),"REFUSED: not sold here: Jobasha (reference 12345) offers no more bk_progressoftruth; 1 of 2 "
                 "bought for 60 gold"));

    /* no Barter row; the speaker's Service Refusal (its INFO entry), the page never open */
    setup(&f);f.has_barter=0;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_REFUSED && f.nkeys==0);
    CHECK(!strcmp(last(&f),"barter: buy: REFUSED: no barter: Jobasha (reference 12345) offers no Barter\n"));
    setup(&f);f.refuse=1;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_REFUSED && f.page==AW_BARTER_PAGE_TOPICS && f.gold==300);
    CHECK(strstr(last(&f),"REFUSED: service refusal: Jobasha (reference 12345) refused its Barter with its Service Refusal "
                 "(INFO entry 42)"));

    /* an offer under the page's price standing on the row: the haggle's refusal */
    setup(&f);f.ware[0].offer=30;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_REFUSED && f.carried[0]==0 && f.gold==300);
    CHECK(strstr(last(&f),"REFUSED: offer refused: 30 gold offered for bk_progressoftruth \"Progress of Truth\", the page "
                 "asks 60 (the haggle's own refusal)"));

    /* already on the Buy page (dbg autodialogue guided service:barter before it), or on the Sell page */
    setup(&f);f.page=AW_BARTER_PAGE_BUY;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_DONE && f.served==0 && f.carried[0]==1);
    setup(&f);f.page=AW_BARTER_PAGE_SELL;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_DONE && f.carried[0]==1 && f.page==AW_BARTER_PAGE_TOPICS);

    /* the keys in the conversation's text: Tab first, then the list's keys */
    setup(&f);f.text_keys=1;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_DONE && f.keys[0]==AW_BARTER_KEY_TAB);

    /* the window does not do what its keys ask: the word fails and says why; nothing is bought around it */
    setup(&f);f.lazy_down=1;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_FAILED && f.carried[0]==0 && f.gold==300);
    CHECK(strstr(last(&f),"barter: buy: FAILED: the Barter row: the Down arrow did not move the selection"));
    setup(&f);f.cheat=1;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_FAILED);
    CHECK(strstr(last(&f),"FAILED: Enter on bk_progressoftruth's row moved the gold 300 -> 239 and the count carried 0 -> 1 "
                 "(one for 60 gold was asked for)"));
    setup(&f);f.blocked="a Choice is open in the conversation";w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_FAILED && f.nkeys==0);
    CHECK(!strcmp(last(&f),"barter: buy: FAILED: a Choice is open in the conversation\n"));
    setup(&f);f.page=AW_BARTER_PAGE_NONE;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_FAILED && strstr(last(&f),"no conversation open"));
    setup(&f);f.page=AW_BARTER_PAGE_OTHER;w=window(&f);
    CHECK(AW_BarterBuy(&w,"bk_progressoftruth",1)==AW_BARTER_FAILED && f.nkeys==0);

    /* status and close */
    setup(&f);w=window(&f);
    AW_BarterStatus(&w);
    CHECK(!strcmp(last(&f),"barter: closed: the conversation with Jobasha (reference 12345) shows its topics; it offers "
                  "Barter\n"));
    setup(&f);f.page=AW_BARTER_PAGE_BUY;w=window(&f);
    AW_BarterStatus(&w);
    CHECK(f.nsaid==4 && !strcmp(f.said[0],"barter: open: Buy: Jobasha (reference 12345), 3 wares, gold 300, the merchant's "
                                "gold 1000, no row selected\n"));
    CHECK(!strcmp(f.said[1],"barter: ware 1: bk_progressoftruth \"Progress of Truth\" (1), 60 gold\n"));
    CHECK(AW_BarterClose(&w)==AW_BARTER_DONE && f.page==AW_BARTER_PAGE_TOPICS);
    CHECK(!strcmp(last(&f),"barter: close: done: the conversation's topics again\n"));
    CHECK(AW_BarterClose(&w)==AW_BARTER_FAILED && strstr(last(&f),"shows no Barter page"));

    /* DBG-BARTER-SELL-BY-SCRIPT-75: a sale from the topics: the Barter row, the Buy page's Sell row, the thing's row,
     * Enter at the price the page offers, then Back */
    setup(&f);things(&f);w=window(&f);
    r=AW_BarterSell(&w,"bk_guide_to_balmora",1);
    CHECK(r==AW_BARTER_DONE);
    CHECK(f.gold==325 && f.mine[0].count==1 && f.merchant==975 && f.served==1 && f.page==AW_BARTER_PAGE_TOPICS);
    CHECK(pressed_only_keys(&f));
    CHECK(f.nsaid==2 && !strcmp(f.said[0],"barter: sell: 1 of 1: bk_guide_to_balmora \"Guide to Balmora\" for 25 gold (the "
                                "page offers 25), gold 300 -> 325, carried 2 -> 1, the merchant's gold 1000 -> 975\n"));
    CHECK(!strcmp(last(&f),"barter: sell: done: 1 bk_guide_to_balmora (\"Guide to Balmora\") to Jobasha (reference 12345) "
                  "for 25 gold (each 25), gold 300 -> 325, carried 2 -> 1, the merchant's gold 1000 -> 975; the Barter page "
                  "closed\n"));
    /* COUNT: both, each at the price offered then (the disposition moves it); by the thing's name */
    setup(&f);things(&f);w=window(&f);
    CHECK(AW_BarterSell(&w,"guide to balmora",2)==AW_BARTER_DONE && f.mine[0].count==0 && f.gold==351 && f.merchant==949);
    CHECK(!strcmp(last(&f),"barter: sell: done: 2 bk_guide_to_balmora (\"Guide to Balmora\") to Jobasha (reference 12345) "
                  "for 51 gold (the first 25, the last 26), gold 300 -> 351, carried 2 -> 0, the merchant's gold 1000 -> "
                  "949; the Barter page closed\n"));
    /* from the Buy page (its Sell row) or the Sell page itself: no Barter row asked again */
    setup(&f);things(&f);f.page=AW_BARTER_PAGE_BUY;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_DONE && f.served==0 && f.mine[0].count==1);
    setup(&f);things(&f);f.page=AW_BARTER_PAGE_SELL;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_DONE && f.served==0 && f.page==AW_BARTER_PAGE_TOPICS);

    /* more than carried: refused before any sale, nothing moved, the page closed */
    setup(&f);things(&f);w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",3)==AW_BARTER_REFUSED && f.mine[0].count==2 && f.gold==300 &&
          f.merchant==1000 && f.page==AW_BARTER_PAGE_TOPICS);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: not carried: 3 bk_guide_to_balmora \"Guide to Balmora\" asked, the "
                  "player carries 2; the Barter page closed\n"));
    /* the page lists no such thing: why, by kind, the page closed */
    setup(&f);things(&f);w=window(&f);
    CHECK(AW_BarterSell(&w,"misc_skooma",1)==AW_BARTER_REFUSED && f.page==AW_BARTER_PAGE_TOPICS);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: not carried: the player carries no misc_skooma; the Barter page "
                  "closed\n"));
    setup(&f);things(&f);w=window(&f);
    CHECK(AW_BarterSell(&w,"iron dagger",1)==AW_BARTER_REFUSED && f.mine[1].count==2 && f.gold==300);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: equipped: iron dagger \"Iron Dagger\" is worn (2 carried), and the Sell "
                  "page offers no thing of which a copy is worn: take it off first; the Barter page closed\n"));
    setup(&f);things(&f);w=window(&f);
    CHECK(AW_BarterSell(&w,"Diamond",1)==AW_BARTER_REFUSED && f.mine[2].count==1);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: not bought here: Jobasha (reference 12345) does not buy "
                  "ingred_diamond_01 \"Diamond\": its Barter flags leave that kind out (the original's sBarterDialog4); the "
                  "Barter page closed\n"));
    setup(&f);things(&f);w=window(&f);
    CHECK(AW_BarterSell(&w,"bound_dagger",1)==AW_BARTER_REFUSED && f.mine[3].count==1);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: summoned: bound_dagger \"Bound Dagger\" is a summoned thing, never sold "
                  "(the original's sBarterDialog9); the Barter page closed\n"));
    setup(&f);things(&f);f.out[0]=AW_BARTER_OUT_OTHER;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_REFUSED &&
          !strcmp(last(&f),"barter: sell: REFUSED: not offered: the Sell page shows no bk_guide_to_balmora (2 carried); the "
                  "Barter page closed\n"));

    /* the merchant's gold short: the page's own refusal, nothing moved; short after one: the one kept */
    setup(&f);things(&f);f.merchant=10;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_REFUSED && f.mine[0].count==2 && f.gold==300 &&
          f.merchant==10 && f.page==AW_BARTER_PAGE_TOPICS);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: merchant cannot pay: bk_guide_to_balmora \"Guide to Balmora\" sells for "
                  "25 gold, Jobasha (reference 12345) has 10 (the page's own refusal, sBarterDialog2); 0 of 1 sold for 0 "
                  "gold, gold 300 -> 300, carried 2 -> 2, the merchant's gold 10 -> 10; the Barter page closed\n"));
    setup(&f);things(&f);f.merchant=30;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",2)==AW_BARTER_REFUSED && f.mine[0].count==1 && f.gold==325 &&
          f.merchant==5);
    CHECK(strstr(last(&f),"REFUSED: merchant cannot pay: bk_guide_to_balmora \"Guide to Balmora\" sells for 26 gold, "
                 "Jobasha (reference 12345) has 5") &&
          strstr(last(&f),"; 1 of 2 sold for 25 gold, gold 300 -> 325, carried 2 -> 1, the merchant's gold 30 -> 5;"));
    /* an offer above the page's price standing on the row: the haggle's refusal */
    setup(&f);things(&f);f.mine[0].offer=40;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_REFUSED && f.mine[0].count==2 && f.gold==300);
    CHECK(strstr(last(&f),"REFUSED: offer refused: 40 gold asked for bk_guide_to_balmora \"Guide to Balmora\", the page "
                 "offers 25 (the haggle's own refusal); 0 of 1 sold"));
    /* stolen from the merchant: taken back, the conversation ended (nothing left to close) */
    setup(&f);things(&f);f.stolen[0]=2;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_REFUSED && f.mine[0].count==0 && f.gold==300 &&
          f.merchant==1000 && f.page==AW_BARTER_PAGE_NONE);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: stolen goods: bk_guide_to_balmora \"Guide to Balmora\" offered to "
                  "Jobasha (reference 12345), from whom or whose faction it was stolen: 2 taken back (the original's "
                  "sNotifyMessage49 and the theft), the conversation ended; 0 of 1 sold for 0 gold, gold 300 -> 300, "
                  "carried 2 -> 0\n"));

    /* no Barter row; the Service Refusal */
    setup(&f);things(&f);f.has_barter=0;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_REFUSED && f.nkeys==0);
    CHECK(!strcmp(last(&f),"barter: sell: REFUSED: no barter: Jobasha (reference 12345) offers no Barter\n"));
    setup(&f);things(&f);f.refuse=1;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_REFUSED && f.mine[0].count==2);
    CHECK(strstr(last(&f),"barter: sell: REFUSED: service refusal: Jobasha (reference 12345) refused its Barter"));

    /* the window does not do what its keys ask, or a sale pays another sum: the word fails */
    setup(&f);things(&f);f.cheat=1;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_FAILED);
    CHECK(!strcmp(last(&f),"barter: sell: FAILED: Enter on bk_guide_to_balmora's row moved the gold 300 -> 326, the count "
                  "carried 2 -> 1 and the merchant's gold 1000 -> 975 (one for 25 gold was offered)\n"));
    setup(&f);things(&f);f.full=1;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_FAILED && f.mine[0].count==2);
    CHECK(!strcmp(last(&f),"barter: sell: FAILED: Enter on bk_guide_to_balmora's row sold nothing for 25 gold (the merchant "
                  "has 1000 gold, the page offers 25): the conversation's own line says why\n"));
    setup(&f);things(&f);f.lazy_down=1;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_FAILED && f.mine[0].count==2);
    CHECK(strstr(last(&f),"barter: sell: FAILED: the Barter row: the Down arrow did not move the selection"));
    setup(&f);things(&f);f.blocked="a Choice is open in the conversation";w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_FAILED && f.nkeys==0);
    setup(&f);things(&f);f.page=AW_BARTER_PAGE_NONE;w=window(&f);
    CHECK(AW_BarterSell(&w,"bk_guide_to_balmora",1)==AW_BARTER_FAILED && strstr(last(&f),"barter: sell: FAILED: no "
                                                                               "conversation open"));
    /* the status of the Sell page: only what it lists */
    setup(&f);things(&f);f.page=AW_BARTER_PAGE_SELL;w=window(&f);
    AW_BarterStatus(&w);
    CHECK(f.nsaid==2 && !strcmp(f.said[0],"barter: open: Sell: Jobasha (reference 12345), 1 ware, gold 300, the merchant's "
                                "gold 1000, no row selected\n"));
    CHECK(!strcmp(f.said[1],"barter: ware 1: bk_guide_to_balmora \"Guide to Balmora\" (2), 25 gold\n"));

    if(failures)return 1;
    printf("barter rules: ok\n");
    return 0;
}
