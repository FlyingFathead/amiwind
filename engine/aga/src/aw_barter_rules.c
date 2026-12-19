/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of dbg barter (aw_barter.h, DBG-BARTER-BUY-BY-SCRIPT-75): no engine dependencies, host-tested
 * (tests/aga_barter_test.c over a stand-in window). The window is worked only by pressing its keys (W->press); what each
 * press did is read back from it (the page, the selection, the gold, the count carried, the merchant's gold), never set.
 * Rules from OpenMW 0.53 apps/openmw/mwgui/tradewindow.cpp (read, not copied): a purchase is refused when the player
 * cannot pay the offer (412-418, sBarterDialog1), an offer under the merchant's is haggled and may be refused (446-457,
 * sNotifyMessage9), the merchant's gold is asked only when it pays (421-424); the page's price is the offer Enter makes.
 * dialogue.cpp: the Barter entry asks the speaker's Service Refusal first (DialogueManager::checkServiceRefused).
 * The sale (DBG-BARTER-SELL-BY-SCRIPT-75): a thing offered is refused when summoned (inventorywindow.cpp 306-312,
 * sBarterDialog9) or of a kind the merchant does not buy (314-321, sBarterDialog4, Class::canSell by its services);
 * on the offer the merchant must pay it (tradewindow.cpp 421-426, sBarterDialog2), a thing stolen from it is taken back
 * and the trade ends (428-444, sNotifyMessage49), an offer above the merchant's is haggled (446-463); a sale moves the
 * thing, the gold to the player and out of the merchant's gold (465-475) and sounds Item Gold Up (479). */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "aw_barter.h"

static int lower(int c){return c>='A' && c<='Z'?c+32:c;}
static int same(const char *a,const char *b){
    if(!a || !b)return 0;
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
/* ID in lower case into OUT (the game's ids ignore case; the word's lines give them one way) */
static void lowered(const char *id,char *out,int size){
    int i;
    for(i=0;i<size-1 && id && id[i];i++)out[i]=(char)lower((unsigned char)id[i]);
    out[i]=0;
}
/* one line of the word, its line end added, said through the window */
static void say(const aw_barter_window_t *w,const char *fmt,...){
    char line[AW_BARTER_LINE];va_list ap;size_t n;
    va_start(ap,fmt);vsnprintf(line,sizeof(line)-1,fmt,ap);va_end(ap);
    n=strlen(line);line[n]='\n';line[n+1]=0;
    if(w->say)w->say(w->ctx,line);
}
static int count_word(const char *s,int *out){
    long n=0;
    if(!s || !*s)return 0;
    for(;*s;s++){
        if(*s<'0' || *s>'9')return 0;
        n=n*10+(*s-'0');
        if(n>AW_BARTER_COUNT_MAX)return 0;
    }
    *out=(int)n;
    return n>0;
}
int AW_BarterArgs(int argc,char **argv,aw_barter_args_t *a,char *why,int capacity){
    memset(a,0,sizeof(*a));
    if(argc<1 || same(argv[0],"status")){
        if(argc>1){snprintf(why,(size_t)capacity,"status takes no other words");return 0;}
        a->what=AW_BARTER_STATUS;return 1;
    }
    if(same(argv[0],"close")){
        if(argc>1){snprintf(why,(size_t)capacity,"close takes no other words");return 0;}
        a->what=AW_BARTER_CLOSE;return 1;
    }
    {   /* buy ITEM [COUNT], or sell ITEM [COUNT] (DBG-BARTER-SELL-BY-SCRIPT-75): the same words, the page's two sides */
        int selling=same(argv[0],"sell");const char *verb=selling?"sell":"buy";
        if(!selling && !same(argv[0],"buy")){
            snprintf(why,(size_t)capacity,"%.40s: expected buy ITEM [COUNT], sell ITEM [COUNT], status or close",argv[0]);
            return 0;
        }
        if(argc<2 || !argv[1][0]){
            snprintf(why,(size_t)capacity,"%s: expected the %s record id (or its name) and a count, 1 by default",verb,
                     selling?"carried thing's":"ware's");
            return 0;
        }
        if(argc>3){snprintf(why,(size_t)capacity,"%s: expected ITEM [COUNT] (a name of several words in quotes)",verb);return 0;}
        if(strlen(argv[1])>=sizeof(a->item)){
            snprintf(why,(size_t)capacity,"%s: %.40s...: no %s has so long an id or name",verb,argv[1],selling?"thing":"ware");
            return 0;
        }
        strcpy(a->item,argv[1]);
        a->count=1;
        if(argc==3 && !count_word(argv[2],&a->count)){
            snprintf(why,(size_t)capacity,"%s %.40s: the count is 1 to %d, not %.20s",verb,argv[1],AW_BARTER_COUNT_MAX,argv[2]);
            return 0;
        }
        a->what=selling?AW_BARTER_SELL:AW_BARTER_BUY;
    }
    return 1;
}
int AW_BarterFind(const aw_barter_window_t *w,const char *item,int *row,aw_barter_ware_t *ware){
    int r,k,n,pass,page=w->page(w->ctx);aw_barter_ware_t x;
    if(!item || !*item || (page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL))return -1;
    n=w->rows(w->ctx);
    for(pass=0;pass<2;pass++)   /* its record id first, then its name */
        for(r=0;r<n;r++){
            k=-1;
            if(w->row(w->ctx,r,&k)!=AW_BARTER_ROW_WARE || k<0 || !w->ware(w->ctx,k,&x))continue;
            if(pass?!same(x.name,item):!same(x.id,item))continue;
            if(row)*row=r;
            if(ware)*ware=x;
            return k;
        }
    return -1;
}
/* the list's row R selected with the keys a player has: the keys to the list (Tab) when the text has them, Home, then
 * the Down arrow until R is selected, each press checked (the selection moves on, never past R). 1, or 0 with WHY. */
static int select_row(const aw_barter_window_t *w,int r,char *why,int capacity){
    int want=w->place(w->ctx,r),at,was,presses=0,n=w->rows(w->ctx);
    if(want<0){snprintf(why,(size_t)capacity,"the list does not show the row (its search hides it)");return 0;}
    if(w->text_keys(w->ctx)){
        w->press(w->ctx,AW_BARTER_KEY_TAB);
        if(w->text_keys(w->ctx)){snprintf(why,(size_t)capacity,"Tab did not give the keys to the list");return 0;}
    }
    w->press(w->ctx,AW_BARTER_KEY_HOME);
    if((at=w->place(w->ctx,w->selected(w->ctx)))!=0){
        snprintf(why,(size_t)capacity,"Home did not select the list's first row");return 0;}
    while(at<want){
        if(++presses>n){snprintf(why,(size_t)capacity,"the Down arrow did not reach the row in %d presses",n);return 0;}
        was=at;
        w->press(w->ctx,AW_BARTER_KEY_DOWN);
        at=w->place(w->ctx,w->selected(w->ctx));
        if(at<=was){
            snprintf(why,(size_t)capacity,"the Down arrow did not move the selection (row %d of the list)",was+1);return 0;}
    }
    if(at!=want || w->selected(w->ctx)!=r){
        snprintf(why,(size_t)capacity,"the Down arrow went past the row (row %d of the list, not %d)",at+1,want+1);return 0;}
    return 1;
}
/* the first row of kind KIND, -1 none */
static int row_of(const aw_barter_window_t *w,int kind){
    int r,k,n=w->rows(w->ctx);
    for(r=0;r<n;r++){k=-1;if(w->row(w->ctx,r,&k)==kind)return r;}
    return -1;
}
/* the page's Back row chosen: the conversation's topics again. 1, or 0 with WHY */
static int close_page(const aw_barter_window_t *w,char *why,int capacity){
    int r=row_of(w,AW_BARTER_ROW_BACK);
    if(r<0){snprintf(why,(size_t)capacity,"the page has no Back row");return 0;}
    if(!select_row(w,r,why,capacity))return 0;
    w->press(w->ctx,AW_BARTER_KEY_ENTER);
    if(w->page(w->ctx)!=AW_BARTER_PAGE_TOPICS){snprintf(why,(size_t)capacity,"Enter on Back left the page open");return 0;}
    return 1;
}
int AW_BarterClose(const aw_barter_window_t *w){
    char why[200];const char *b;int page=w->page(w->ctx);
    if(page==AW_BARTER_PAGE_NONE){say(w,"barter: close: FAILED: no conversation open");return AW_BARTER_FAILED;}
    if(page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL){
        say(w,"barter: close: FAILED: the conversation shows no Barter page");return AW_BARTER_FAILED;}
    if((b=w->blocked(w->ctx))!=NULL){say(w,"barter: close: FAILED: %s",b);return AW_BARTER_FAILED;}
    if(!close_page(w,why,sizeof(why))){say(w,"barter: close: FAILED: %s",why);return AW_BARTER_FAILED;}
    say(w,"barter: close: done: the conversation's topics again");
    return AW_BARTER_DONE;
}
/* the other page's switch row chosen: from the Buy page to the Sell page or back. AW_BARTER_DONE or FAILED (its line
 * said); VERB the word's */
static int switch_page(const aw_barter_window_t *w,const char *verb){
    char why[200];int page=w->page(w->ctx),r,want=page==AW_BARTER_PAGE_BUY?AW_BARTER_PAGE_SELL:AW_BARTER_PAGE_BUY;
    const char *here=page==AW_BARTER_PAGE_BUY?"Buy":"Sell",*there=page==AW_BARTER_PAGE_BUY?"Sell":"Buy";
    if((r=row_of(w,AW_BARTER_ROW_SWITCH))<0){say(w,"barter: %s: FAILED: the %s page has no %s row",verb,here,there);return AW_BARTER_FAILED;}
    if(!select_row(w,r,why,sizeof(why))){say(w,"barter: %s: FAILED: the %s page's %s row: %s",verb,here,there,why);return AW_BARTER_FAILED;}
    w->press(w->ctx,AW_BARTER_KEY_ENTER);
    if(w->page(w->ctx)!=want){
        say(w,"barter: %s: FAILED: Enter on the %s page's %s row did not show the %s page",verb,here,there,there);
        return AW_BARTER_FAILED;
    }
    return AW_BARTER_DONE;
}
/* the page WANT (AW_BARTER_PAGE_BUY or SELL) opened from where the window is: the Barter row of the topics (the
 * speaker's Service Refusal answers first; it shows the Buy page), or the other page's switch row. AW_BARTER_DONE,
 * REFUSED or FAILED (its line said); VERB the word's (DBG-BARTER-SELL-BY-SCRIPT-75: buy or sell) */
static int open_page(const aw_barter_window_t *w,int want,const char *verb,const char *who,unsigned long ref){
    char why[200];int page=w->page(w->ctx),r,refused=0;long entry=-1;unsigned long served;
    if(page==want)return AW_BARTER_DONE;
    if(page==AW_BARTER_PAGE_BUY || page==AW_BARTER_PAGE_SELL)return switch_page(w,verb);
    if(page!=AW_BARTER_PAGE_TOPICS){
        say(w,"barter: %s: FAILED: the conversation shows another page than its topics or Barter (go back to its topics "
              "first)",verb);
        return AW_BARTER_FAILED;
    }
    if((r=row_of(w,AW_BARTER_ROW_SERVICE))<0){
        say(w,"barter: %s: REFUSED: no barter: %s (reference %lu) offers no Barter",verb,who,ref);return AW_BARTER_REFUSED;}
    served=w->served(w->ctx,NULL,NULL);
    if(!select_row(w,r,why,sizeof(why))){say(w,"barter: %s: FAILED: the Barter row: %s",verb,why);return AW_BARTER_FAILED;}
    w->press(w->ctx,AW_BARTER_KEY_ENTER);
    if(w->served(w->ctx,&refused,&entry)!=served+1){
        say(w,"barter: %s: FAILED: Enter on the Barter row chose no service",verb);return AW_BARTER_FAILED;}
    if(refused){
        say(w,"barter: %s: REFUSED: service refusal: %s (reference %lu) refused its Barter with its Service Refusal "
              "(INFO entry %ld)",verb,who,ref,entry);
        return AW_BARTER_REFUSED;
    }
    if(w->page(w->ctx)!=AW_BARTER_PAGE_BUY){
        say(w,"barter: %s: FAILED: the Barter row was chosen, but its Buy page did not open",verb);return AW_BARTER_FAILED;}
    return want==AW_BARTER_PAGE_BUY?AW_BARTER_DONE:switch_page(w,verb);
}
int AW_BarterBuy(const aw_barter_window_t *w,const char *item,int count){
    char why[200],id[AW_BARTER_ID],refusal[AW_BARTER_LINE];const char *who,*b;unsigned long ref=0;
    int page,r=-1,n,bought=0,result,first_price=0,last_price=0;
    long g0,c0,m0,g,c,g2,c2,paid=0;aw_barter_ware_t ware,first;
    page=w->page(w->ctx);
    if(page==AW_BARTER_PAGE_NONE){
        say(w,"barter: buy: FAILED: no conversation open (talk to the merchant first: dbg interact ID walk)");
        return AW_BARTER_FAILED;
    }
    if((b=w->blocked(w->ctx))!=NULL){say(w,"barter: buy: FAILED: %s",b);return AW_BARTER_FAILED;}
    if(count<1 || count>AW_BARTER_COUNT_MAX){
        say(w,"barter: buy: FAILED: the count is 1 to %d",AW_BARTER_COUNT_MAX);return AW_BARTER_FAILED;}
    who=w->speaker(w->ctx,&ref);
    if(!who)who="";
    if((result=open_page(w,AW_BARTER_PAGE_BUY,"buy",who,ref))!=AW_BARTER_DONE)return result;
    if(AW_BarterFind(w,item,&r,&first)<0){
        if(!close_page(w,why,sizeof(why))){
            say(w,"barter: buy: FAILED: %s offers no %s on its Barter page; then its Back row: %s",who,item,why);
            return AW_BARTER_FAILED;
        }
        say(w,"barter: buy: REFUSED: not sold here: %s (reference %lu) offers no %s on its Barter page; the Barter page "
              "closed",who,ref,item);
        return AW_BARTER_REFUSED;
    }
    lowered(first.id,id,sizeof(id));
    g0=w->gold(w->ctx);c0=w->carried(w->ctx,first.id);m0=w->merchant_gold(w->ctx);
    refusal[0]=0;
    for(n=1;n<=count;n++){
        if(AW_BarterFind(w,item,&r,&ware)<0){   /* none left on the page */
            snprintf(refusal,sizeof(refusal),"not sold here: %s (reference %lu) offers no more %s",who,ref,id);
            break;
        }
        if(!select_row(w,r,why,sizeof(why))){say(w,"barter: buy: FAILED: %s's row: %s",id,why);return AW_BARTER_FAILED;}
        g=w->gold(w->ctx);c=w->carried(w->ctx,ware.id);
        w->press(w->ctx,AW_BARTER_KEY_ENTER);
        if(w->page(w->ctx)!=AW_BARTER_PAGE_BUY){
            say(w,"barter: buy: FAILED: Enter on %s's row closed the Buy page",id);return AW_BARTER_FAILED;}
        g2=w->gold(w->ctx);c2=w->carried(w->ctx,ware.id);
        if(c2==c+1 && g-g2==(long)ware.offered){
            bought++;paid+=ware.offered;last_price=ware.offered;
            if(bought==1)first_price=ware.offered;
            say(w,"barter: buy: %d of %d: %s \"%s\" for %d gold (the page asks %d), gold %ld -> %ld, carried %ld -> %ld",n,
                count,id,ware.name,ware.offered,ware.asked,g,g2,c,c2);
            continue;
        }
        if(c2==c && g2==g && g<(long)ware.offered){
            snprintf(refusal,sizeof(refusal),"not enough gold: %s \"%s\" costs %d gold, the player has %ld (the page's own "
                     "refusal)",id,ware.name,ware.offered,g);
            break;
        }
        if(c2==c && g2==g && ware.offered<ware.asked){
            snprintf(refusal,sizeof(refusal),"offer refused: %d gold offered for %s \"%s\", the page asks %d (the haggle's "
                     "own refusal)",ware.offered,id,ware.name,ware.asked);
            break;
        }
        say(w,"barter: buy: FAILED: Enter on %s's row moved the gold %ld -> %ld and the count carried %ld -> %ld (one for "
              "%d gold was asked for)",id,g,g2,c,c2,ware.offered);
        return AW_BARTER_FAILED;
    }
    if(!close_page(w,why,sizeof(why))){
        say(w,"barter: buy: FAILED: %d of %d %s bought; then the Back row: %s",bought,count,id,why);return AW_BARTER_FAILED;}
    if(refusal[0]){
        say(w,"barter: buy: REFUSED: %s; %d of %d bought for %ld gold, gold %ld -> %ld, carried %ld -> %ld; the Barter page "
              "closed",refusal,bought,count,paid,g0,w->gold(w->ctx),c0,w->carried(w->ctx,first.id));
        return AW_BARTER_REFUSED;
    }
    {   char each[64];
        if(first_price==last_price)snprintf(each,sizeof(each),"each %d",first_price);
        else snprintf(each,sizeof(each),"the first %d, the last %d",first_price,last_price);
        say(w,"barter: buy: done: %d %s (\"%s\") from %s (reference %lu) for %ld gold (%s), gold %ld -> %ld, carried %ld -> "
              "%ld, the merchant's gold %ld -> %ld; the Barter page closed",bought,id,first.name,who,ref,paid,each,g0,
            w->gold(w->ctx),c0,w->carried(w->ctx,first.id),m0,w->merchant_gold(w->ctx));
    }
    return AW_BARTER_DONE;
}
/* DBG-BARTER-SELL-BY-SCRIPT-75: the Sell page lists no ITEM: why, read from the window (left_out), the page closed and
 * the refusal said. AW_BARTER_REFUSED, or FAILED when the Back row could not be chosen */
static int left_out_refusal(const aw_barter_window_t *w,const char *item,const char *who,unsigned long ref){
    char why[200],id[AW_BARTER_ID],line[AW_BARTER_LINE];aw_barter_ware_t x;int kind;
    memset(&x,0,sizeof(x));
    kind=w->left_out?w->left_out(w->ctx,item,&x):AW_BARTER_OUT_OTHER;
    lowered(x.id[0]?x.id:item,id,sizeof(id));
    switch(kind){
    case AW_BARTER_OUT_NOT_CARRIED:snprintf(line,sizeof(line),"not carried: the player carries no %s",id);break;
    case AW_BARTER_OUT_SUMMONED:
        snprintf(line,sizeof(line),"summoned: %s \"%s\" is a summoned thing, never sold (the original's sBarterDialog9)",
                 id,x.name);
        break;
    case AW_BARTER_OUT_NOT_BOUGHT:
        snprintf(line,sizeof(line),"not bought here: %s (reference %lu) does not buy %s \"%s\": its Barter flags leave "
                 "that kind out (the original's sBarterDialog4)",who,ref,id,x.name);
        break;
    case AW_BARTER_OUT_EQUIPPED:
        snprintf(line,sizeof(line),"equipped: %s \"%s\" is worn (%d carried), and the Sell page offers no thing of which a "
                 "copy is worn: take it off first",id,x.name,x.count);
        break;
    default:snprintf(line,sizeof(line),"not offered: the Sell page shows no %s (%d carried)",id,x.count);break;
    }
    if(!close_page(w,why,sizeof(why))){
        say(w,"barter: sell: FAILED: the Sell page shows no %s; then its Back row: %s",id,why);return AW_BARTER_FAILED;}
    say(w,"barter: sell: REFUSED: %s; the Barter page closed",line);
    return AW_BARTER_REFUSED;
}
int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count){
    char why[200],id[AW_BARTER_ID],refusal[AW_BARTER_LINE];const char *who,*b;unsigned long ref=0;
    int page,r=-1,n,sold=0,result,first_price=0,last_price=0,stolen;
    long g0,c0,m0,g,c,m,g2,c2,m2,got=0;aw_barter_ware_t ware,first;
    page=w->page(w->ctx);
    if(page==AW_BARTER_PAGE_NONE){
        say(w,"barter: sell: FAILED: no conversation open (talk to the merchant first: dbg interact ID walk)");
        return AW_BARTER_FAILED;
    }
    if((b=w->blocked(w->ctx))!=NULL){say(w,"barter: sell: FAILED: %s",b);return AW_BARTER_FAILED;}
    if(count<1 || count>AW_BARTER_COUNT_MAX){
        say(w,"barter: sell: FAILED: the count is 1 to %d",AW_BARTER_COUNT_MAX);return AW_BARTER_FAILED;}
    who=w->speaker(w->ctx,&ref);
    if(!who)who="";
    if((result=open_page(w,AW_BARTER_PAGE_SELL,"sell",who,ref))!=AW_BARTER_DONE)return result;
    if(AW_BarterFind(w,item,&r,&first)<0)return left_out_refusal(w,item,who,ref);
    lowered(first.id,id,sizeof(id));
    if(first.count<count){   /* more than the page lists carried: refused before any sale */
        if(!close_page(w,why,sizeof(why))){
            say(w,"barter: sell: FAILED: %d %s asked, %d carried; then the Back row: %s",count,id,first.count,why);
            return AW_BARTER_FAILED;
        }
        say(w,"barter: sell: REFUSED: not carried: %d %s \"%s\" asked, the player carries %d; the Barter page closed",count,
            id,first.name,first.count);
        return AW_BARTER_REFUSED;
    }
    g0=w->gold(w->ctx);c0=w->carried(w->ctx,first.id);m0=w->merchant_gold(w->ctx);
    refusal[0]=0;
    for(n=1;n<=count;n++){
        if(AW_BarterFind(w,item,&r,&ware)<0){   /* none left on the page */
            snprintf(refusal,sizeof(refusal),"not carried: the Sell page shows no more %s",id);
            break;
        }
        if(!select_row(w,r,why,sizeof(why))){say(w,"barter: sell: FAILED: %s's row: %s",id,why);return AW_BARTER_FAILED;}
        g=w->gold(w->ctx);c=w->carried(w->ctx,ware.id);m=w->merchant_gold(w->ctx);
        stolen=w->stolen?w->stolen(w->ctx,ware.id):0;   /* read before the offer: the page takes such a thing back */
        w->press(w->ctx,AW_BARTER_KEY_ENTER);
        page=w->page(w->ctx);
        g2=w->gold(w->ctx);c2=w->carried(w->ctx,ware.id);m2=w->merchant_gold(w->ctx);
        if(page==AW_BARTER_PAGE_SELL && c2==c-1 && g2-g==(long)ware.offered && m-m2==(long)ware.offered){
            sold++;got+=ware.offered;last_price=ware.offered;
            if(sold==1)first_price=ware.offered;
            say(w,"barter: sell: %d of %d: %s \"%s\" for %d gold (the page offers %d), gold %ld -> %ld, carried %ld -> %ld, "
                  "the merchant's gold %ld -> %ld",n,count,id,ware.name,ware.offered,ware.asked,g,g2,c,c2,m,m2);
            continue;
        }
        if(stolen && page!=AW_BARTER_PAGE_SELL && g2==g && c2<=c){   /* taken back, the conversation over */
            say(w,"barter: sell: REFUSED: stolen goods: %s \"%s\" offered to %s (reference %lu), from whom or whose "
                  "faction it was stolen: %ld taken back (the original's sNotifyMessage49 and the theft), the conversation "
                  "ended; %d of %d sold for %ld gold, gold %ld -> %ld, carried %ld -> %ld",id,ware.name,who,ref,c-c2,sold,
                count,got,g0,g2,c0,c2);
            return AW_BARTER_REFUSED;
        }
        if(page!=AW_BARTER_PAGE_SELL){say(w,"barter: sell: FAILED: Enter on %s's row closed the Sell page",id);return AW_BARTER_FAILED;}
        if(c2==c && g2==g && m2==m && m<(long)ware.offered){
            snprintf(refusal,sizeof(refusal),"merchant cannot pay: %s \"%s\" sells for %d gold, %s (reference %lu) has %ld "
                     "(the page's own refusal, sBarterDialog2)",id,ware.name,ware.offered,who,ref,m);
            break;
        }
        if(c2==c && g2==g && m2==m && ware.offered>ware.asked){
            snprintf(refusal,sizeof(refusal),"offer refused: %d gold asked for %s \"%s\", the page offers %d (the haggle's "
                     "own refusal)",ware.offered,id,ware.name,ware.asked);
            break;
        }
        if(c2==c && g2==g && m2==m){
            say(w,"barter: sell: FAILED: Enter on %s's row sold nothing for %d gold (the merchant has %ld gold, the page "
                  "offers %d): the conversation's own line says why",id,ware.offered,m,ware.asked);
            return AW_BARTER_FAILED;
        }
        say(w,"barter: sell: FAILED: Enter on %s's row moved the gold %ld -> %ld, the count carried %ld -> %ld and the "
              "merchant's gold %ld -> %ld (one for %d gold was offered)",id,g,g2,c,c2,m,m2,ware.offered);
        return AW_BARTER_FAILED;
    }
    if(!close_page(w,why,sizeof(why))){
        say(w,"barter: sell: FAILED: %d of %d %s sold; then the Back row: %s",sold,count,id,why);return AW_BARTER_FAILED;}
    if(refusal[0]){
        say(w,"barter: sell: REFUSED: %s; %d of %d sold for %ld gold, gold %ld -> %ld, carried %ld -> %ld, the merchant's "
              "gold %ld -> %ld; the Barter page closed",refusal,sold,count,got,g0,w->gold(w->ctx),c0,
            w->carried(w->ctx,first.id),m0,w->merchant_gold(w->ctx));
        return AW_BARTER_REFUSED;
    }
    {   char each[64];
        if(first_price==last_price)snprintf(each,sizeof(each),"each %d",first_price);
        else snprintf(each,sizeof(each),"the first %d, the last %d",first_price,last_price);
        say(w,"barter: sell: done: %d %s (\"%s\") to %s (reference %lu) for %ld gold (%s), gold %ld -> %ld, carried %ld -> "
              "%ld, the merchant's gold %ld -> %ld; the Barter page closed",sold,id,first.name,who,ref,got,each,g0,
            w->gold(w->ctx),c0,w->carried(w->ctx,first.id),m0,w->merchant_gold(w->ctx));
    }
    return AW_BARTER_DONE;
}
void AW_BarterStatus(const aw_barter_window_t *w){
    const char *who;unsigned long ref=0;int page=w->page(w->ctx),r,k,n,wares=0,sel;aw_barter_ware_t x;char id[AW_BARTER_ID];
    if(page==AW_BARTER_PAGE_NONE){say(w,"barter: closed: no conversation open");return;}
    who=w->speaker(w->ctx,&ref);
    if(!who)who="";
    if(page==AW_BARTER_PAGE_TOPICS){
        say(w,"barter: closed: the conversation with %s (reference %lu) shows its topics; %s",who,ref,
            row_of(w,AW_BARTER_ROW_SERVICE)>=0?"it offers Barter":"it offers no Barter");
        return;
    }
    if(page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL){
        say(w,"barter: closed: the conversation with %s (reference %lu) shows another page",who,ref);return;}
    n=w->rows(w->ctx);
    for(r=0;r<n;r++){k=-1;if(w->row(w->ctx,r,&k)==AW_BARTER_ROW_WARE)wares++;}
    sel=w->selected(w->ctx);
    say(w,"barter: open: %s: %s (reference %lu), %d ware%s, gold %ld, the merchant's gold %ld%s",
        page==AW_BARTER_PAGE_BUY?"Buy":"Sell",who,ref,wares,wares==1?"":"s",w->gold(w->ctx),w->merchant_gold(w->ctx),
        sel>=0?"":", no row selected");
    for(r=0;r<n;r++){
        k=-1;
        if(w->row(w->ctx,r,&k)!=AW_BARTER_ROW_WARE || k<0 || !w->ware(w->ctx,k,&x))continue;
        lowered(x.id,id,sizeof(id));
        if(x.offered!=x.asked)
            say(w,"barter: ware %d: %s \"%s\" (%d), %d gold, the offer on it %d%s",r,id,x.name,x.count,x.asked,x.offered,
                r==sel?", selected":"");
        else say(w,"barter: ware %d: %s \"%s\" (%d), %d gold%s",r,id,x.name,x.count,x.asked,r==sel?", selected":"");
    }
}
