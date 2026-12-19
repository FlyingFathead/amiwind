/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_barter.h: dbg barter (DBG-BARTER-BUY-BY-SCRIPT-75; docs/FS-UAE-DEVELOPMENT.md "Buying by script"): a purchase from a
 * merchant made by a script as a player makes it, through the conversation's own Barter page:
 *   dbg barter [status]          the open conversation's Barter: the page, its wares with their prices, both purses
 *   dbg barter buy ITEM [COUNT]  the conversation's Barter row chosen (when its topics show), the ware's row chosen COUNT
 *                                times (1 to AW_BARTER_COUNT_MAX), then the page's Back row: its topics again
 *   dbg barter close             the page's Back row
 * Every choice is made with the window's own keys, pressed as the keyboard gives them (aw_dialwin.c: Key_Event, the way
 * a real key goes): Tab to the list when the conversation text has the keys, Home, the Down arrow to the row (each
 * press checked: the selection moves on and never past the row), Enter. The window does the rest with its own code:
 * the speaker's Service Refusal before the page opens; on the page the ware's trade (aw_dialwin.c trade: the player's
 * gold against the price, the haggle at the price Enter offers, the item from the merchant's stock, the price into the
 * merchant's gold, the disposition, the Mercantile use). So the price paid is the page's own, the haggled offer of the
 * original (OpenMW 0.53 mwgui/tradewindow.cpp updateOffer, haggle and onOfferButtonClicked), and the word never adds an
 * item or takes gold itself: it reads what each press did (the player's gold, the count of the item carried and the
 * merchant's gold, before and after) and says so in fixed lines a script waits for:
 *   barter: buy: K of N: ID "NAME" for P gold (the page asks A), gold G -> G', carried C -> C'
 *   barter: buy: done: N ID ("NAME") from SPEAKER (reference R) for T gold (P + P ...), gold G -> G', carried C -> C',
 *     the merchant's gold M -> M'; the Barter page closed
 *   barter: buy: REFUSED: KIND: ...  the game's own refusal, KIND one of: no barter (the speaker offers no Barter row),
 *     service refusal (its Service Refusal answered: the INFO entry), not sold here (no row of ITEM on the page; after
 *     one or more bought: none left), not enough gold (the page's own refusal, sBarterDialog1), offer refused (the
 *     haggle's own refusal, sNotifyMessage9: only when an offer under the asked price stands on the row). The page is
 *     closed after a refusal on it, as a player closes it.
 *   barter: buy: FAILED: ...  the window could not be worked (no conversation, a Choice open, the console or a box over
 *     it, another page open, a key that did not move the selection, a press that did something else); nothing closed.
 * The merchant's gold limits a sale only (the original asks it when the merchant pays: tradewindow.cpp 421-424), so a
 * purchase has no such refusal. ID is the ware's record id in lower case (the game's ids ignore case); ITEM is matched
 * against it without case, else against the ware's name.
 *
 * DBG-BARTER-SELL-BY-SCRIPT-75 (docs/FS-UAE-DEVELOPMENT.md "Selling by script"): the sale, the same page's other side:
 *   dbg barter sell ITEM [COUNT] the Barter row chosen (when the topics show), the Buy page's Sell row, the row of the
 *                                player's thing chosen COUNT times, then the page's Back row
 * The page does the rest with its own code (aw_dialwin.c trade, page 5): the merchant's gold against the price
 * (sBarterDialog2), a thing stolen from the merchant or its faction taken back with sNotifyMessage49 and the theft
 * reported (the conversation then ends), the haggle at the price Enter offers, the thing into the merchant's stock and
 * the price out of its gold into the player's, the disposition, the Mercantile use, the sound Item Gold Up (OpenMW 0.53
 * mwgui/tradewindow.cpp onOfferButtonClicked 388-481: no message on an accepted offer). The word reads each press:
 *   barter: sell: K of N: ID "NAME" for P gold (the page offers A), gold G -> G', carried C -> C', the merchant's gold
 *     M -> M'
 *   barter: sell: done: N ID ("NAME") to SPEAKER (reference R) for T gold (each P), gold G -> G', carried C -> C', the
 *     merchant's gold M -> M'; the Barter page closed
 *   barter: sell: REFUSED: KIND: ...  KIND one of: no barter, service refusal (as a purchase); not carried (the player
 *     carries none of ITEM, or fewer than COUNT: asked before any sale); summoned (sBarterDialog9), not bought here (the
 *     speaker's Barter flags leave its kind out: sBarterDialog4), equipped (the Sell page offers no thing of which a
 *     copy is worn: the original takes it off as it is offered, BARTER-SELL-PAGE-HIDES-WORN-KIND-75), not offered (the
 *     page leaves it out for another reason): these four read from the window when the page lists no ITEM, the page
 *     closed after; merchant cannot pay (sBarterDialog2), offer refused (sNotifyMessage9: an offer above the page's
 *     price stands on the row): the page's own refusal at a press, the page closed after; stolen goods (sNotifyMessage49:
 *     the thing taken back, the theft reported, the conversation ended: nothing to close)
 *   barter: sell: FAILED: ...  as a purchase's
 *
 * COST: nothing a frame and nothing allocated: the word runs only when it is typed, inside its one console command, its
 * few hundred bytes of state on the stack. The rules here have no engine dependencies and are host-tested
 * (tests/aga_barter_test.c over a stand-in window); aw_dialwin.c gives them the real window. */
#ifndef AW_BARTER_H
#define AW_BARTER_H

#define AW_BARTER_ID 40            /* a ware's record id (aw_dial.h aw_dial_ware_t) */
#define AW_BARTER_NAME 48          /* its name */
#define AW_BARTER_COUNT_MAX 100    /* purchases of one word */
#define AW_BARTER_LINE 400         /* one line of the word */

/* the page the conversation's window shows */
enum {AW_BARTER_PAGE_NONE,AW_BARTER_PAGE_TOPICS,AW_BARTER_PAGE_BUY,AW_BARTER_PAGE_SELL,AW_BARTER_PAGE_OTHER};
/* what a row of its list is */
enum {AW_BARTER_ROW_OTHER,AW_BARTER_ROW_SERVICE,AW_BARTER_ROW_SWITCH,AW_BARTER_ROW_WARE,AW_BARTER_ROW_BACK};
/* the keys the word presses */
enum {AW_BARTER_KEY_HOME=1,AW_BARTER_KEY_DOWN,AW_BARTER_KEY_ENTER,AW_BARTER_KEY_TAB};
/* how the word ended */
enum {AW_BARTER_DONE=0,AW_BARTER_REFUSED=1,AW_BARTER_FAILED=2};
/* the forms */
enum {AW_BARTER_STATUS=1,AW_BARTER_BUY,AW_BARTER_CLOSE,AW_BARTER_SELL};
/* why the Sell page leaves one of the player's things out (the window's left_out), in the order the original asks:
 * summoned (sBarterDialog9), not bought by the speaker (sBarterDialog4), then the page's own: worn, another reason */
enum {AW_BARTER_OUT_NOT_CARRIED=1,AW_BARTER_OUT_SUMMONED,AW_BARTER_OUT_NOT_BOUGHT,AW_BARTER_OUT_EQUIPPED,
      AW_BARTER_OUT_OTHER};

/* a ware of the page: its record id and name as the page has them, the count it offers, the price it asks, and the
 * price Enter offers (an offer the player set on its row, else the asked one) */
typedef struct {char id[AW_BARTER_ID],name[AW_BARTER_NAME];int count,asked,offered;} aw_barter_ware_t;

/* The conversation's window as the word sees it (aw_dialwin.c fills it). */
typedef struct {
    void *ctx;
    int (*page)(void *ctx);                           /* AW_BARTER_PAGE_* */
    const char *(*blocked)(void *ctx);                /* why it takes no key now (a Choice open, the console or a box
                                                         over it, the talk ended), NULL when it takes them */
    int (*rows)(void *ctx);                           /* the rows of its list */
    int (*row)(void *ctx,int r,int *ware);            /* AW_BARTER_ROW_* of row R (ROW_SERVICE: the Barter row);
                                                         *WARE its ware for a ware row */
    int (*place)(void *ctx,int r);                    /* row R's place among the rows the list shows, -1 not shown */
    int (*selected)(void *ctx);                       /* the row under the selection, -1 none */
    int (*text_keys)(void *ctx);                      /* 1 while the keys work in the conversation's text */
    int (*ware)(void *ctx,int k,aw_barter_ware_t *w); /* ware K of the page; 0 none */
    long (*gold)(void *ctx);                          /* the player's gold */
    long (*carried)(void *ctx,const char *id);        /* the count of ID the player carries */
    long (*merchant_gold)(void *ctx);                 /* the speaker's gold to pay the player with */
    unsigned long (*served)(void *ctx,int *refused,long *entry);   /* the service rows chosen so far; the last one kept
                                                                      shut by the Service Refusal, and its INFO entry */
    const char *(*speaker)(void *ctx,unsigned long *reference);   /* the speaker's name and placed reference */
    void (*press)(void *ctx,int key);                 /* AW_BARTER_KEY_*: pressed and let go, as the keyboard gives it */
    void (*say)(void *ctx,const char *line);          /* one line of the word, its line end included */
    /* DBG-BARTER-SELL-BY-SCRIPT-75, both only read: */
    int (*left_out)(void *ctx,const char *item,aw_barter_ware_t *w);   /* why the Sell page leaves ITEM (a record id
                                                         without case, else a name) of the player's things out:
                                                         AW_BARTER_OUT_*; *W its id, name and the count carried */
    int (*stolen)(void *ctx,const char *id);          /* 1: ID offered to the speaker is stolen from it or its faction */
} aw_barter_window_t;

typedef struct {int what;char item[AW_BARTER_ID];int count;} aw_barter_args_t;
/* the command's words after "dbg barter": 1, or 0 with the reason in WHY */
int AW_BarterArgs(int argc,char **argv,aw_barter_args_t *a,char *why,int capacity);
/* the shown Barter page's (Buy or Sell) ware ITEM (its id without case, else its name): its index, *ROW its list row
 * and *W the ware; -1 none */
int AW_BarterFind(const aw_barter_window_t *w,const char *item,int *row,aw_barter_ware_t *ware);
/* dbg barter buy ITEM COUNT: AW_BARTER_DONE, REFUSED or FAILED, its lines said */
int AW_BarterBuy(const aw_barter_window_t *w,const char *item,int count);
/* dbg barter sell ITEM COUNT: AW_BARTER_DONE, REFUSED or FAILED, its lines said (DBG-BARTER-SELL-BY-SCRIPT-75) */
int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count);
/* dbg barter close: the page's Back row; AW_BARTER_DONE or FAILED, its line said */
int AW_BarterClose(const aw_barter_window_t *w);
/* dbg barter status: the page and its wares, or what the window shows instead */
void AW_BarterStatus(const aw_barter_window_t *w);

#endif
