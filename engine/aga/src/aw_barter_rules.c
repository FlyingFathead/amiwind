/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of dbg barter (aw_barter.h, DBG-BARTER-BUY-BY-SCRIPT-75): no engine dependencies, host-tested
 * (tests/aga_barter_test.c over a stand-in window). The window is worked only by pressing its keys (W->press); what each
 * press did is read back from it (the page, the selection, the offer, the gold, the count carried, the merchant's gold),
 * never set. Rules from OpenMW 0.53 apps/openmw/mwgui/tradewindow.cpp (read, not copied): a thing chosen goes into the
 * offer (onItemSelected: the count dialog for more than one), Offer refuses when the player cannot pay (412-418,
 * sBarterDialog1) or the merchant cannot (421-426, sBarterDialog2), takes back a thing stolen from the merchant (428-444,
 * sNotifyMessage49), haggles an offer better for the player (446-463, sNotifyMessage9), and on an accepted offer moves the
 * things and the gold and closes the window (465-480, Item Gold Up). dialogue.cpp: the Barter entry asks the speaker's
 * Service Refusal first (DialogueManager::checkServiceRefused). The sale: a thing chosen is refused when summoned
 * (inventorywindow.cpp 306-312, sBarterDialog9) or of a kind the merchant does not buy (314-321, sBarterDialog4,
 * Class::canSell by its services), at its press, before any count (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the
 * player's grid lists such a thing, the window refuses it when chosen). BARTER-UI-ICONS-62: the window is the Barter window of two grids (aw_barterwin.c);
 * before it, a page of rows in the conversation's topic column with one thing an offer at Enter. */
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
    {   /* buy ITEM [COUNT] [offer N], or sell ITEM [COUNT] [offer N | max] (DBG-BARTER-SELL-BY-SCRIPT-75): the same
         * words, the window's two grids; offer N and max (BARTER-UI-ICONS-62) go through the window's own offer */
        int selling=same(argv[0],"sell"),at=2;const char *verb=selling?"sell":"buy",*form=selling?
            "ITEM [COUNT] [offer N | max]":"ITEM [COUNT] [offer N]";
        a->offer=-1;
        if(!selling && !same(argv[0],"buy")){
            snprintf(why,(size_t)capacity,"%.40s: expected buy ITEM [COUNT], sell ITEM [COUNT], status or close",argv[0]);
            return 0;
        }
        if(argc<2 || !argv[1][0]){
            snprintf(why,(size_t)capacity,"%s: expected the %s record id (or its name) and a count, 1 by default",verb,
                     selling?"carried thing's":"ware's");
            return 0;
        }
        if(argc>5){snprintf(why,(size_t)capacity,"%s: expected %s (a name of several words in quotes)",verb,form);return 0;}
        if(strlen(argv[1])>=sizeof(a->item)){
            snprintf(why,(size_t)capacity,"%s: %.40s...: no %s has so long an id or name",verb,argv[1],selling?"thing":"ware");
            return 0;
        }
        strcpy(a->item,argv[1]);
        a->count=1;
        if(argc>2 && !same(argv[2],"offer") && !same(argv[2],"max")){
            if(!count_word(argv[2],&a->count)){
                snprintf(why,(size_t)capacity,"%s %.40s: the count is 1 to %d, not %.20s",verb,argv[1],AW_BARTER_COUNT_MAX,
                         argv[2]);
                return 0;
            }
            at=3;
        }
        if(argc>at){
            if(same(argv[at],"max") && selling && argc==at+1)a->max=1;
            else if(same(argv[at],"offer") && argc==at+2){
                const char *s=argv[at+1];long n=0;
                for(;*s && *s>='0' && *s<='9' && n<=AW_BARTER_OFFER_MAX;s++)n=n*10+(*s-'0');
                if(*s || !argv[at+1][0] || n>AW_BARTER_OFFER_MAX){
                    snprintf(why,(size_t)capacity,"%s %.40s: the offer is 0 to %d gold, not %.20s",verb,argv[1],
                             AW_BARTER_OFFER_MAX,argv[at+1]);
                    return 0;
                }
                a->offer=(int)n;
            }else{snprintf(why,(size_t)capacity,"%s: expected %s",verb,form);return 0;}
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
/* the row R selected with the keys a player has: the keys to the list (Tab) when the conversation's text has them,
 * Home, then the Down arrow a row at a time (the list: one row; the grid: its columns) and the Right arrow a cell at a
 * time, each press checked (the selection moves on by exactly that, never past R). 1, or 0 with WHY. */
static int select_row(const aw_barter_window_t *w,int r,char *why,int capacity){
    int want=w->place(w->ctx,r),at,was,presses=0,n=w->rows(w->ctx),cols=w->columns?w->columns(w->ctx):1,step;
    if(cols<1)cols=1;
    if(want<0){snprintf(why,(size_t)capacity,"the list does not show the row (its search hides it)");return 0;}
    if(w->text_keys(w->ctx)){
        w->press(w->ctx,AW_BARTER_KEY_TAB);
        if(w->text_keys(w->ctx)){snprintf(why,(size_t)capacity,"Tab did not give the keys to the list");return 0;}
    }
    w->press(w->ctx,AW_BARTER_KEY_HOME);
    if((at=w->place(w->ctx,w->selected(w->ctx)))!=0){
        snprintf(why,(size_t)capacity,"Home did not select the first row");return 0;}
    while(at<want){
        if(++presses>n){snprintf(why,(size_t)capacity,"the arrows did not reach the row in %d presses",n);return 0;}
        was=at;
        /* a whole row down while the row wanted is further; in the list (one column) every step is one */
        step=cols>1 && want-at>=cols?cols:1;
        w->press(w->ctx,step==cols?AW_BARTER_KEY_DOWN:AW_BARTER_KEY_RIGHT);
        at=w->place(w->ctx,w->selected(w->ctx));
        if(at<=was){
            snprintf(why,(size_t)capacity,"the %s arrow did not move the selection (row %d)",step==cols?"Down":"Right",was+1);
            return 0;
        }
        if(cols>1 && at!=was+step){
            snprintf(why,(size_t)capacity,"the %s arrow moved the selection from %d to %d, not by %d",
                     step==cols?"Down":"Right",was+1,at+1,step);
            return 0;
        }
    }
    if(at!=want || w->selected(w->ctx)!=r){
        snprintf(why,(size_t)capacity,"the arrows went past the row (row %d, not %d)",at+1,want+1);return 0;}
    return 1;
}
/* the first row of kind KIND, -1 none */
static int row_of(const aw_barter_window_t *w,int kind){
    int r,k,n=w->rows(w->ctx);
    for(r=0;r<n;r++){k=-1;if(w->row(w->ctx,r,&k)==kind)return r;}
    return -1;
}
/* the window's Cancel (Esc): the conversation's topics again. 1, or 0 with WHY */
static int close_page(const aw_barter_window_t *w,char *why,int capacity){
    w->press(w->ctx,AW_BARTER_KEY_ESCAPE);
    if(w->page(w->ctx)!=AW_BARTER_PAGE_TOPICS){snprintf(why,(size_t)capacity,"Esc left the Barter window open");return 0;}
    return 1;
}
int AW_BarterClose(const aw_barter_window_t *w){
    char why[200];const char *b;int page=w->page(w->ctx);
    if(page==AW_BARTER_PAGE_NONE){say(w,"barter: close: FAILED: no conversation open");return AW_BARTER_FAILED;}
    if(page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL){
        say(w,"barter: close: FAILED: the conversation shows no Barter window");return AW_BARTER_FAILED;}
    if((b=w->blocked(w->ctx))!=NULL){say(w,"barter: close: FAILED: %s",b);return AW_BARTER_FAILED;}
    if(!close_page(w,why,sizeof(why))){say(w,"barter: close: FAILED: %s",why);return AW_BARTER_FAILED;}
    say(w,"barter: close: done: the conversation's topics again");
    return AW_BARTER_DONE;
}
/* the keys to the other grid: from the merchant's, End and Right (Right off his last thing); from the player's, Home and
 * Left. AW_BARTER_DONE or FAILED (its line said); VERB the word's */
static int switch_page(const aw_barter_window_t *w,const char *verb){
    int page=w->page(w->ctx),want=page==AW_BARTER_PAGE_BUY?AW_BARTER_PAGE_SELL:AW_BARTER_PAGE_BUY;
    const char *here=page==AW_BARTER_PAGE_BUY?"merchant's":"player's",*there=page==AW_BARTER_PAGE_BUY?"player's":"merchant's";
    w->press(w->ctx,page==AW_BARTER_PAGE_BUY?AW_BARTER_KEY_END:AW_BARTER_KEY_HOME);
    w->press(w->ctx,page==AW_BARTER_PAGE_BUY?AW_BARTER_KEY_RIGHT:AW_BARTER_KEY_LEFT);
    if(w->page(w->ctx)!=want){
        say(w,"barter: %s: FAILED: %s did not take the keys from the %s grid to the %s",verb,
            page==AW_BARTER_PAGE_BUY?"End and Right":"Home and Left",here,there);
        return AW_BARTER_FAILED;
    }
    return AW_BARTER_DONE;
}
/* the window's All tab: Tab until it shows (each press checked). 1, or 0 with WHY */
static int all_tab(const aw_barter_window_t *w,char *why,int capacity){
    int presses=0,was;
    if(!w->tab)return 1;
    while(w->tab(w->ctx)>0){
        if(++presses>8){snprintf(why,(size_t)capacity,"Tab did not come round to the All tab");return 0;}
        was=w->tab(w->ctx);
        w->press(w->ctx,AW_BARTER_KEY_TAB);
        if(w->tab(w->ctx)==was){snprintf(why,(size_t)capacity,"Tab did not change the window's tab");return 0;}
    }
    return 1;
}
/* the grid WANT (AW_BARTER_PAGE_BUY or SELL) of the Barter window from where the conversation is: the Barter row of
 * the topics (the speaker's Service Refusal answers first; the window opens on the merchant's grid), or the other
 * grid's keys; then its All tab. AW_BARTER_DONE, REFUSED or FAILED (its line said); VERB the word's */
static int open_page(const aw_barter_window_t *w,int want,const char *verb,const char *who,unsigned long ref){
    char why[200];int page=w->page(w->ctx),r,refused=0,result;long entry=-1;unsigned long served;
    if(page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL){
        if(page!=AW_BARTER_PAGE_TOPICS){
            say(w,"barter: %s: FAILED: the conversation shows another page than its topics or the Barter window (go back "
                  "to its topics first)",verb);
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
            say(w,"barter: %s: FAILED: the Barter row was chosen, but the Barter window did not open on the merchant's "
                  "grid",verb);
            return AW_BARTER_FAILED;
        }
    }
    if(!all_tab(w,why,sizeof(why))){say(w,"barter: %s: FAILED: %s",verb,why);return AW_BARTER_FAILED;}
    if(w->page(w->ctx)!=want && (result=switch_page(w,verb))!=AW_BARTER_DONE)return result;
    return AW_BARTER_DONE;
}
/* the words of a refusal of KIND (AW_BARTER_OUT_*) of the player's thing ID ("NAME", COUNT carried) into LINE */
static void refusal_words(int kind,const char *id,const char *name,int count,const char *who,unsigned long ref,char *line,
                          int capacity){
    switch(kind){
    case AW_BARTER_OUT_NOT_CARRIED:snprintf(line,(size_t)capacity,"not carried: the player carries no %s",id);break;
    case AW_BARTER_OUT_SUMMONED:
        snprintf(line,(size_t)capacity,"summoned: %s \"%s\" is a summoned thing, never sold (the original's sBarterDialog9)",
                 id,name);
        break;
    case AW_BARTER_OUT_NOT_BOUGHT:
        snprintf(line,(size_t)capacity,"not bought here: %s (reference %lu) does not buy %s \"%s\": its Barter flags leave "
                 "that kind out (the original's sBarterDialog4)",who,ref,id,name);
        break;
    default:snprintf(line,(size_t)capacity,"not offered: the player's grid shows no %s (%d carried)",id,count);break;
    }
}
/* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the player's thing X at row R (thing K) is a cell the window refuses: it is
 * chosen and Enter pressed as a player does (the window's own refusal: the thing's Down sound and the game's line, no
 * count box, nothing into the offer; OpenMW 0.53 inventorywindow.cpp 304-322), then the window closed and the refusal
 * said. AW_BARTER_REFUSED, or FAILED when the window did not refuse it or could not be closed */
static int refused_cell(const aw_barter_window_t *w,int r,int k,const aw_barter_ware_t *x,const char *who,
                        unsigned long ref){
    char why[200],id[AW_BARTER_ID],line[AW_BARTER_LINE];aw_barter_ware_t y;
    lowered(x->id,id,sizeof(id));
    if(!select_row(w,r,why,sizeof(why))){say(w,"barter: sell: FAILED: %s's cell: %s",id,why);return AW_BARTER_FAILED;}
    w->press(w->ctx,AW_BARTER_KEY_ENTER);
    if(w->count_box && w->count_box(w->ctx)){
        say(w,"barter: sell: FAILED: %s's cell: Enter asked how many of a thing the merchant does not take (the original "
              "refuses it before any count)",id);
        return AW_BARTER_FAILED;
    }
    if(!w->ware(w->ctx,k,&y) || y.in_offer>0 || (w->in_offer && w->in_offer(w->ctx)>0)){
        say(w,"barter: sell: FAILED: %s's cell: Enter put a thing the merchant does not take into the offer",id);
        return AW_BARTER_FAILED;
    }
    refusal_words(x->refused,id,x->name,x->count,who,ref,line,(int)sizeof(line));
    if(!close_page(w,why,sizeof(why))){
        say(w,"barter: sell: FAILED: %s; then the window's Cancel: %s",line,why);return AW_BARTER_FAILED;}
    say(w,"barter: sell: REFUSED: %s; the Barter page closed",line);
    return AW_BARTER_REFUSED;
}
/* DBG-BARTER-SELL-BY-SCRIPT-75: the player's grid shows no ITEM: why, read from the window (left_out), the window closed
 * and the refusal said. AW_BARTER_REFUSED, or FAILED when it could not be closed */
static int left_out_refusal(const aw_barter_window_t *w,const char *item,const char *who,unsigned long ref){
    char why[200],id[AW_BARTER_ID],line[AW_BARTER_LINE];aw_barter_ware_t x;int kind;
    memset(&x,0,sizeof(x));
    kind=w->left_out?w->left_out(w->ctx,item,&x):AW_BARTER_OUT_OTHER;
    lowered(x.id[0]?x.id:item,id,sizeof(id));
    refusal_words(kind,id,x.name,x.count,who,ref,line,(int)sizeof(line));
    if(!close_page(w,why,sizeof(why))){
        say(w,"barter: sell: FAILED: the player's grid shows no %s; then the window's Cancel: %s",id,why);
        return AW_BARTER_FAILED;
    }
    say(w,"barter: sell: REFUSED: %s; the Barter page closed",line);
    return AW_BARTER_REFUSED;
}
/* COUNT of the grid's thing at row R (thing K) into the window's offer: its cell chosen, Enter, and the count box's
 * digits and Enter when it asks how many. 1, or 0 with WHY */
static int put_in_offer(const aw_barter_window_t *w,int r,int k,int count,char *why,int capacity){
    aw_barter_ware_t x;char digits[12];int i;
    if(!select_row(w,r,why,capacity))return 0;
    w->press(w->ctx,AW_BARTER_KEY_ENTER);
    if(w->count_box && w->count_box(w->ctx)){   /* how many: typed over its 1, then its OK (Enter) */
        snprintf(digits,sizeof(digits),"%d",count);
        for(i=0;digits[i];i++)w->press(w->ctx,AW_BARTER_KEY_DIGIT+(digits[i]-'0'));
        w->press(w->ctx,AW_BARTER_KEY_ENTER);
        if(w->count_box(w->ctx)){snprintf(why,(size_t)capacity,"Enter did not answer the count box");return 0;}
    }
    if(!w->ware(w->ctx,k,&x)){snprintf(why,(size_t)capacity,"the thing left the grid");return 0;}
    if(x.in_offer!=count){
        snprintf(why,(size_t)capacity,"Enter put %d of it into the offer, not %d",x.in_offer,count);return 0;}
    return 1;
}
/* BARTER-UI-ICONS-62: the window's offer set by its own keys: OFFER typed (its digits, the first over the shown
 * amount), or MAX the window's Max Sale. 1, or 0 with WHY */
static int set_offer(const aw_barter_window_t *w,int offer,int max,char *why,int capacity){
    char digits[12];int i;long b,m;
    if(max){
        w->press(w->ctx,AW_BARTER_KEY_MAX);
        b=w->balance(w->ctx);m=w->merchant_gold(w->ctx);
        if(b!=m){snprintf(why,(size_t)capacity,"Max Sale left the offer at %ld, not the merchant's %ld gold",b,m);return 0;}
        return 1;
    }
    snprintf(digits,sizeof(digits),"%d",offer);
    for(i=0;digits[i];i++)w->press(w->ctx,AW_BARTER_KEY_DIGIT+(digits[i]-'0'));
    b=w->balance(w->ctx);if(b<0)b=-b;
    if(b!=offer){snprintf(why,(size_t)capacity,"typing %d into the offer left it at %ld",offer,b);return 0;}
    return 1;
}
/* dbg barter buy / sell: COUNT of ITEM into the offer from the merchant's grid (BUY) or the player's (SELL), the offer
 * typed (OFFER, -1 none) or the window's Max Sale (MAX), then the window's Offer */
static int trade_word(const aw_barter_window_t *w,int selling,const char *item,int count,int offer,int max){
    const char *verb=selling?"sell":"buy",*who,*b;char why[200],id[AW_BARTER_ID];unsigned long ref=0;
    int page,r=-1,k,result,stolen=0;long g0,c0,m0,g2,c2,m2,total,asked;aw_barter_ware_t first;
    page=w->page(w->ctx);
    if(page==AW_BARTER_PAGE_NONE){
        say(w,"barter: %s: FAILED: no conversation open (talk to the merchant first: dbg interact ID walk)",verb);
        return AW_BARTER_FAILED;
    }
    if((b=w->blocked(w->ctx))!=NULL){say(w,"barter: %s: FAILED: %s",verb,b);return AW_BARTER_FAILED;}
    if(count<1 || count>AW_BARTER_COUNT_MAX){
        say(w,"barter: %s: FAILED: the count is 1 to %d",verb,AW_BARTER_COUNT_MAX);return AW_BARTER_FAILED;}
    who=w->speaker(w->ctx,&ref);
    if(!who)who="";
    if((result=open_page(w,selling?AW_BARTER_PAGE_SELL:AW_BARTER_PAGE_BUY,verb,who,ref))!=AW_BARTER_DONE)return result;
    if(w->in_offer && w->in_offer(w->ctx)>0){
        say(w,"barter: %s: FAILED: the window's offer already holds things (dbg barter close drops them first)",verb);
        return AW_BARTER_FAILED;
    }
    if((k=AW_BarterFind(w,item,&r,&first))<0){
        if(selling)return left_out_refusal(w,item,who,ref);
        if(!close_page(w,why,sizeof(why))){
            say(w,"barter: buy: FAILED: %s offers no %s in the Barter window; then its Cancel: %s",who,item,why);
            return AW_BARTER_FAILED;
        }
        say(w,"barter: buy: REFUSED: not sold here: %s (reference %lu) offers no %s in the Barter window; the Barter page "
              "closed",who,ref,item);
        return AW_BARTER_REFUSED;
    }
    lowered(first.id,id,sizeof(id));
    /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a cell the window refuses, asked first, as its press refuses it */
    if(selling && first.refused)return refused_cell(w,r,k,&first,who,ref);
    if(first.count<count){   /* more than the grid holds: refused before anything moves */
        if(!close_page(w,why,sizeof(why))){
            say(w,"barter: %s: FAILED: %d %s asked, %d there; then the window's Cancel: %s",verb,count,id,first.count,why);
            return AW_BARTER_FAILED;
        }
        if(selling && (c0=w->carried(w->ctx,first.id))>first.count)   /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the */
            say(w,"barter: sell: REFUSED: not carried: %d %s \"%s\" asked, the player carries %ld, its first cell holds %d "   /* worn ones apart */
                  "(worn copies are a cell of their own); the Barter page closed",count,id,first.name,c0,first.count);
        else if(selling)
            say(w,"barter: sell: REFUSED: not carried: %d %s \"%s\" asked, the player carries %d; the Barter page closed",
                count,id,first.name,first.count);
        else say(w,"barter: buy: REFUSED: not sold here: %d %s \"%s\" asked, %s (reference %lu) offers %d; the Barter page "
                   "closed",count,id,first.name,who,ref,first.count);
        return AW_BARTER_REFUSED;
    }
    g0=w->gold(w->ctx);c0=w->carried(w->ctx,first.id);m0=w->merchant_gold(w->ctx);
    if(!put_in_offer(w,r,k,count,why,sizeof(why))){say(w,"barter: %s: FAILED: %s's cell: %s",verb,id,why);return AW_BARTER_FAILED;}
    asked=w->balance(w->ctx);if(asked<0)asked=-asked;   /* the merchant's offer for the COUNT together */
    if((offer>=0 || max) && !set_offer(w,offer,max,why,sizeof(why))){
        say(w,"barter: %s: FAILED: the window's offer: %s",verb,why);return AW_BARTER_FAILED;}
    total=w->balance(w->ctx);if(total<0)total=-total;   /* what the Offer offers: the asked price, or the one set */
    if(selling)stolen=w->stolen?w->stolen(w->ctx,first.id):0;   /* read before the offer: the window takes such a thing back */
    w->press(w->ctx,AW_BARTER_KEY_OFFER);
    page=w->page(w->ctx);
    g2=w->gold(w->ctx);c2=w->carried(w->ctx,first.id);m2=w->merchant_gold(w->ctx);
    if(page==AW_BARTER_PAGE_TOPICS && (selling?c2==c0-count && g2-g0==total && m0-m2==total:c2==c0+count && g0-g2==total)){
        char each[80];   /* two longs of any width: no cut on a 64-bit host */
        if(total!=asked)snprintf(each,sizeof(each),"offered %ld, the window asked %ld",total,asked);   /* the offer made */
        else if(total%count==0)snprintf(each,sizeof(each),"each %ld",total/count);
        else snprintf(each,sizeof(each),"%ld for %d",total,count);
        if(selling){
            say(w,"barter: sell: offer: %d %s \"%s\" for %ld gold (the window offers %ld), gold %ld -> %ld, carried %ld -> "
                  "%ld, the merchant's gold %ld -> %ld",count,id,first.name,total,asked,g0,g2,c0,c2,m0,m2);
            say(w,"barter: sell: done: %d %s (\"%s\") to %s (reference %lu) for %ld gold (%s), gold %ld -> %ld, carried %ld "
                  "-> %ld, the merchant's gold %ld -> %ld; the Barter page closed",count,id,first.name,who,ref,total,each,
                g0,g2,c0,c2,m0,m2);
        }else{
            say(w,"barter: buy: offer: %d %s \"%s\" for %ld gold (the window asks %ld), gold %ld -> %ld, carried %ld -> %ld",
                count,id,first.name,total,asked,g0,g2,c0,c2);
            say(w,"barter: buy: done: %d %s (\"%s\") from %s (reference %lu) for %ld gold (%s), gold %ld -> %ld, carried %ld "
                  "-> %ld, the merchant's gold %ld -> %ld; the Barter page closed",count,id,first.name,who,ref,total,each,
                g0,g2,c0,c2,m0,m2);
        }
        return AW_BARTER_DONE;
    }
    if(selling && stolen && page!=AW_BARTER_PAGE_SELL && page!=AW_BARTER_PAGE_BUY && g2==g0 && c2<=c0){
        say(w,"barter: sell: REFUSED: stolen goods: %s \"%s\" offered to %s (reference %lu), from whom or whose faction it "
              "was stolen: %ld taken back (the original's sNotifyMessage49 and the theft), the conversation ended; %d of %d "
              "sold for %ld gold, gold %ld -> %ld, carried %ld -> %ld",id,first.name,who,ref,c0-c2,0,count,0L,g0,g2,c0,c2);
        return AW_BARTER_REFUSED;
    }
    if(page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL){
        say(w,"barter: %s: FAILED: Offer closed the Barter window and moved the gold %ld -> %ld and the count carried %ld -> "
              "%ld (%d for %ld gold was offered)",verb,g0,g2,c0,c2,count,total);
        return AW_BARTER_FAILED;
    }
    if(c2!=c0 || g2!=g0 || m2!=m0){
        say(w,"barter: %s: FAILED: Offer left the window open but moved the gold %ld -> %ld, the count carried %ld -> %ld "
              "and the merchant's gold %ld -> %ld",verb,g0,g2,c0,c2,m0,m2);
        return AW_BARTER_FAILED;
    }
    {   /* the window's own refusal: why, from the purses, then the haggle (it refuses only an offer better for the
         * player than the merchant's: under his asked price, or above what he offers) */
        char refusal[AW_BARTER_LINE];
        if(!selling && g0<total)
            snprintf(refusal,sizeof(refusal),"not enough gold: %d %s \"%s\" cost %ld gold, the player has %ld (the window's "
                     "own refusal)",count,id,first.name,total,g0);
        else if(selling && m0<total)
            snprintf(refusal,sizeof(refusal),"merchant cannot pay: %d %s \"%s\" sell for %ld gold, %s (reference %lu) has %ld "
                     "(the window's own refusal, sBarterDialog2)",count,id,first.name,total,who,ref,m0);
        else if(selling?total>asked:total<asked)
            snprintf(refusal,sizeof(refusal),"offer refused: %ld gold offered for %d %s \"%s\", the window %s %ld (the "
                     "haggle's own refusal, sNotifyMessage9)",total,count,id,first.name,selling?"offers":"asks",asked);
        else{
            say(w,"barter: %s: FAILED: Offer traded nothing for %ld gold (gold %ld, the merchant's %ld): the conversation's own "
                  "line says why",verb,total,g0,m0);
            return AW_BARTER_FAILED;
        }
        if(!close_page(w,why,sizeof(why))){say(w,"barter: %s: FAILED: %s; then the window's Cancel: %s",verb,refusal,why);
            return AW_BARTER_FAILED;}
        if(selling)
            say(w,"barter: sell: REFUSED: %s; %d of %d sold for %ld gold, gold %ld -> %ld, carried %ld -> %ld, the merchant's "
                  "gold %ld -> %ld; the Barter page closed",refusal,0,count,0L,g0,w->gold(w->ctx),c0,
                w->carried(w->ctx,first.id),m0,w->merchant_gold(w->ctx));
        else say(w,"barter: buy: REFUSED: %s; %d of %d bought for %ld gold, gold %ld -> %ld, carried %ld -> %ld; the Barter "
                   "page closed",refusal,0,count,0L,g0,w->gold(w->ctx),c0,w->carried(w->ctx,first.id));
        return AW_BARTER_REFUSED;
    }
}
int AW_BarterBuy(const aw_barter_window_t *w,const char *item,int count,int offer){
    return trade_word(w,0,item,count,offer,0);}
int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count,int offer,int max){
    return trade_word(w,1,item,count,offer,max);}
void AW_BarterStatus(const aw_barter_window_t *w){
    const char *who;unsigned long ref=0;int page=w->page(w->ctx),r,k,n,wares=0,sel;aw_barter_ware_t x;char id[AW_BARTER_ID];
    if(page==AW_BARTER_PAGE_NONE){say(w,"barter: closed: no conversation open");return;}
    who=w->speaker(w->ctx,&ref);
    if(!who)who="";
    if(page==AW_BARTER_PAGE_TOPICS){
        say(w,"barter: closed: the conversation with %s (reference %lu) shows its topics; %s; disposition %d",who,ref,
            row_of(w,AW_BARTER_ROW_SERVICE)>=0?"it offers Barter":"it offers no Barter",
            w->disposition?w->disposition(w->ctx):-1);
        return;
    }
    if(page!=AW_BARTER_PAGE_BUY && page!=AW_BARTER_PAGE_SELL){
        say(w,"barter: closed: the conversation with %s (reference %lu) shows another page",who,ref);return;}
    n=w->rows(w->ctx);
    for(r=0;r<n;r++){k=-1;if(w->row(w->ctx,r,&k)==AW_BARTER_ROW_WARE)wares++;}
    sel=w->selected(w->ctx);
    {   /* the window's tab, by its default word (the original's order; the wares listed are that tab's) */
        static const char *const tab_word[]={"All","Weapons","Apparel","Magic","Misc"};
        int t=w->tab?w->tab(w->ctx):-1;char tab[24];
        if(t>=0 && t<(int)(sizeof(tab_word)/sizeof(tab_word[0])))snprintf(tab,sizeof(tab),", the %s tab",tab_word[t]);
        else tab[0]=0;
        say(w,"barter: open: %s: %s (reference %lu), %d ware%s, gold %ld, the merchant's gold %ld, the offer %ld (%d in "
              "it), disposition %d%s%s",page==AW_BARTER_PAGE_BUY?"Buy":"Sell",who,ref,wares,wares==1?"":"s",
            w->gold(w->ctx),w->merchant_gold(w->ctx),w->balance?w->balance(w->ctx):0L,w->in_offer?w->in_offer(w->ctx):0,
            w->disposition?w->disposition(w->ctx):-1,tab,sel>=0?"":", no row selected");
    }
    for(r=0;r<n;r++){
        k=-1;
        if(w->row(w->ctx,r,&k)!=AW_BARTER_ROW_WARE || k<0 || !w->ware(w->ctx,k,&x))continue;
        lowered(x.id,id,sizeof(id));
        {   /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's worn copies' cell says so */
            const char *worn=x.worn>0?", worn":x.worn<0?", taken off":"";
            if(x.refused)   /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a cell the window refuses, no price */
                say(w,"barter: ware %d: %s \"%s\" (%d), %s%s%s",r,id,x.name,x.count,
                    x.refused==AW_BARTER_OUT_SUMMONED?"summoned (sBarterDialog9)":"not bought here (sBarterDialog4)",worn,
                    r==sel?", selected":"");
            else if(x.in_offer>0)
                say(w,"barter: ware %d: %s \"%s\" (%d), %d gold, %d in the offer%s%s",r,id,x.name,x.count,x.asked,
                    x.in_offer,worn,r==sel?", selected":"");
            else say(w,"barter: ware %d: %s \"%s\" (%d), %d gold%s%s",r,id,x.name,x.count,x.asked,worn,
                     r==sel?", selected":"");
        }
    }
}
