/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_barter.h: dbg barter (DBG-BARTER-BUY-BY-SCRIPT-75; docs/FS-UAE-DEVELOPMENT.md "Buying by script"): a purchase from a
 * merchant made by a script as a player makes it, through the conversation's Barter entry and the Barter window
 * (BARTER-UI-ICONS-62, aw_barterwin.c: the merchant's things and the player's in two grids, the offer under them):
 *   dbg barter [status]          the open Barter window: the grid the keys are in, its things with their prices (a
 *                                thing of the player's the merchant does not take: "summoned (sBarterDialog9)" or "not
 *                                bought here (sBarterDialog4)" in place of its price), both purses, the offer
 *   dbg barter buy ITEM [COUNT]  the conversation's Barter row chosen (when its topics show), the thing's cell chosen on
 *                                the merchant's grid, COUNT of it put into the offer (the count box answered when he has
 *                                more than one), then the window's Offer
 *   dbg barter buy ITEM COUNT offer N   the same, the amount N typed into the window's offer before its Offer (the
 *                                haggle decides: an offer under the window's price may be refused)
 *   dbg barter close             the window's Cancel (Esc): the conversation's topics again
 * Every choice is made with the window's own keys, pressed as the keyboard gives them (aw_dialwin.c: Key_Event, the way
 * a real key goes): Tab to the topic list when the conversation text has the keys, Home, the Down arrow to the row (each
 * press checked: the selection moves on and never past the row), Enter; in the window Tab until its All tab shows, Home,
 * the Down arrow a row and the Right arrow a cell (each press checked against the grid's columns), Enter, the count's
 * digits and Enter in the count box, O for Offer, End and Right to the player's grid, Home and Left back, Esc to close.
 * The window does the rest with its own code: the speaker's Service Refusal before it opens; the offer's checks, its
 * haggle (aw_dial.c AW_DialHaggleBalance: AW_DialHaggle's rule over the whole offer), the things and the gold moved,
 * the merchant's gold, the disposition, the Mercantile use, and the window closed on an accepted offer, as OpenMW 0.53
 * mwgui/tradewindow.cpp onOfferButtonClicked does. So the price paid is the window's own, the merchant's offer for the
 * COUNT things together (updateOffer), and the word never adds an item or takes gold itself: it reads what the presses
 * did (the player's gold, the count of the item carried and the merchant's gold, before and after) and says so in fixed
 * lines a script waits for:
 *   barter: buy: offer: N ID "NAME" for T gold (the window asks A), gold G -> G', carried C -> C'
 *   barter: buy: done: N ID ("NAME") from SPEAKER (reference R) for T gold (each P | T for N), gold G -> G', carried
 *     C -> C', the merchant's gold M -> M'; the Barter page closed
 *   barter: buy: REFUSED: KIND: ...  the game's own refusal, KIND one of: no barter (the speaker offers no Barter row),
 *     service refusal (its Service Refusal answered: the INFO entry), not sold here (no cell of ITEM on the merchant's
 *     grid, or fewer than COUNT there), not enough gold (the window's own refusal, sBarterDialog1), offer refused (the
 *     haggle's own refusal, sNotifyMessage9: only when an offer under the asked price stands). The window is closed
 *     after a refusal in it, as a player closes it.
 *   barter: buy: FAILED: ...  the window could not be worked (no conversation, a Choice open, the console or a box over
 *     it, another page open, a key that did not move the selection, a press that did something else); nothing closed.
 * The merchant's gold limits a sale only (the original asks it when the merchant pays: tradewindow.cpp 421-424), so a
 * purchase has no such refusal. ID is the thing's record id in lower case (the game's ids ignore case); ITEM is matched
 * against it without case, else against the thing's name.
 *
 * DBG-BARTER-SELL-BY-SCRIPT-75 (docs/FS-UAE-DEVELOPMENT.md "Selling by script"): the sale, the window's other grid:
 *   dbg barter sell ITEM [COUNT] the Barter row chosen (when the topics show), the player's grid (End, Right), the cell
 *                                of the player's thing, COUNT of it into the offer, then Offer. A kind with copies worn
 *                                has two cells, the worn ones first as the grid sorts them (BARTER-SELL-PAGE-HIDES-WORN-
 *                                KIND-75): the word takes the first, and a worn copy is taken off as it is offered
 *   dbg barter sell ITEM COUNT offer N | max   the amount N typed into the offer, or the window's Max Sale (the
 *                                merchant's gold asked: a merchant who holds less than the things' price can still pay
 *                                it), before Offer; the haggle decides (asking more than the window's price may be
 *                                refused)
 * With an offer the done line names it: (offered T, the window asked A) in place of (each P).
 * The window does the rest with its own code: the merchant's gold against the offer (sBarterDialog2), a thing stolen
 * from the merchant or its faction taken back with sNotifyMessage49 and the theft reported (the conversation then ends),
 * the haggle, the things into the merchant's stock and the gold out of his gold into the player's, the disposition, the
 * Mercantile use, the sound Item Gold Up (OpenMW 0.53 mwgui/tradewindow.cpp onOfferButtonClicked 388-481: no message on
 * an accepted offer). The word reads each press:
 *   barter: sell: offer: N ID "NAME" for T gold (the window offers A), gold G -> G', carried C -> C', the merchant's
 *     gold M -> M'
 *   barter: sell: done: N ID ("NAME") to SPEAKER (reference R) for T gold (each P | T for N), gold G -> G', carried
 *     C -> C', the merchant's gold M -> M'; the Barter page closed
 *   barter: sell: REFUSED: KIND: ...  KIND one of: no barter, service refusal (as a purchase); summoned (sBarterDialog9),
 *     not bought here (the speaker's Barter flags leave its kind out, a key, gold: sBarterDialog4): the window's own
 *     refusal when the thing's cell is chosen with Enter (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the player's grid
 *     lists every thing he carries, as the original's; asked first, before the count), the window closed after; not
 *     carried (the player carries none of ITEM, or fewer than COUNT: asked before any sale), not offered (the grid
 *     leaves it out for another reason: the werewolf robe, a full grid): read from the window when its grid shows no
 *     ITEM, the window closed after (a worn copy is offered since BARTER-SELL-PAGE-HIDES-WORN-KIND-75; its "equipped"
 *     refusal went with it); merchant cannot pay (sBarterDialog2), offer refused (sNotifyMessage9): the window's own
 *     refusal at the Offer, the window closed after; stolen goods (sNotifyMessage49: the thing taken back, the theft
 *     reported, the conversation ended: nothing to close)
 *   barter: sell: FAILED: ...  as a purchase's
 *
 * COST: nothing a frame and nothing allocated: the word runs only when it is typed, inside its one console command, its
 * few hundred bytes of state on the stack. The rules here have no engine dependencies and are host-tested
 * (tests/aga_barter_test.c over a stand-in window); aw_dialwin.c gives them the real window. */
#ifndef AW_BARTER_H
#define AW_BARTER_H

#define AW_BARTER_ID 40            /* a ware's record id (aw_dial.h aw_dial_ware_t) */
#define AW_BARTER_NAME 48          /* its name */
#define AW_BARTER_COUNT_MAX 100    /* things of one word */
#define AW_BARTER_LINE 400         /* one line of the word */
#define AW_BARTER_OFFER_MAX 9999999   /* the most gold an offer types (seven digits) */

/* what the conversation's window shows: no conversation, its topics, the Barter window with the keys on the merchant's
 * grid (BUY) or the player's (SELL), another page */
enum {AW_BARTER_PAGE_NONE,AW_BARTER_PAGE_TOPICS,AW_BARTER_PAGE_BUY,AW_BARTER_PAGE_SELL,AW_BARTER_PAGE_OTHER};
/* what a row is: a topic list's row (the Barter service row among them) or a cell of the Barter window's grid */
enum {AW_BARTER_ROW_OTHER,AW_BARTER_ROW_SERVICE,AW_BARTER_ROW_WARE};
/* the keys the word presses (AW_BARTER_KEY_DIGIT + d: the digit d) */
enum {AW_BARTER_KEY_HOME=1,AW_BARTER_KEY_DOWN,AW_BARTER_KEY_ENTER,AW_BARTER_KEY_TAB,AW_BARTER_KEY_RIGHT,
      AW_BARTER_KEY_LEFT,AW_BARTER_KEY_END,AW_BARTER_KEY_ESCAPE,AW_BARTER_KEY_OFFER,AW_BARTER_KEY_MAX,AW_BARTER_KEY_DIGIT,
      AW_BARTER_KEY_LAST=AW_BARTER_KEY_DIGIT+9};
/* how the word ended */
enum {AW_BARTER_DONE=0,AW_BARTER_REFUSED=1,AW_BARTER_FAILED=2};
/* the forms */
enum {AW_BARTER_STATUS=1,AW_BARTER_BUY,AW_BARTER_CLOSE,AW_BARTER_SELL};
/* why a thing of the player's is not sold: not carried and another reason, when the player's grid leaves it out (the
 * window's left_out); summoned (sBarterDialog9) and not bought by the speaker (sBarterDialog4), in the order the
 * original asks, for a cell the grid lists and refuses when chosen (the ware's REFUSED) */
enum {AW_BARTER_OUT_NOT_CARRIED=1,AW_BARTER_OUT_SUMMONED,AW_BARTER_OUT_NOT_BOUGHT,AW_BARTER_OUT_OTHER};

/* a thing of the grid: its record id and name, the count its side has, the merchant's price for one (asked) and how
 * many of it are in the offer; WORN (BARTER-SELL-PAGE-HIDES-WORN-KIND-75): the player's worn copies' cell (above 0 worn,
 * below 0 taken off as offered, aw_barterwin.h aw_bw_item_t worn); REFUSED (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75):
 * a cell of the player's the window refuses when chosen, AW_BARTER_OUT_SUMMONED or AW_BARTER_OUT_NOT_BOUGHT, 0 none */
typedef struct {char id[AW_BARTER_ID],name[AW_BARTER_NAME];int count,asked,in_offer,worn,refused;} aw_barter_ware_t;

/* The conversation's window as the word sees it (aw_dialwin.c fills it). Rows: the topic list's rows while the topics
 * show; the cells of the grid the keys are in (in their order, row by row) while the Barter window is open. */
typedef struct {
    void *ctx;
    int (*page)(void *ctx);                           /* AW_BARTER_PAGE_* */
    const char *(*blocked)(void *ctx);                /* why it takes no key now (a Choice open, the console or a box
                                                         over it, the talk ended), NULL when it takes them */
    int (*rows)(void *ctx);                           /* the rows */
    int (*row)(void *ctx,int r,int *ware);            /* AW_BARTER_ROW_* of row R (ROW_SERVICE: the Barter row);
                                                         *WARE its thing for a cell */
    int (*place)(void *ctx,int r);                    /* row R's place among the rows shown (a topic search kept), -1 not
                                                         shown */
    int (*selected)(void *ctx);                       /* the row under the selection, -1 none */
    int (*columns)(void *ctx);                        /* the rows across: 1 in the topic list, the grid's columns */
    int (*text_keys)(void *ctx);                      /* 1 while the keys work in the conversation's text */
    int (*tab)(void *ctx);                            /* the Barter window's tab (0: All), -1 no window */
    int (*count_box)(void *ctx);                      /* 1 while the count box asks how many */
    int (*ware)(void *ctx,int k,aw_barter_ware_t *w); /* thing K of the grid; 0 none */
    int (*in_offer)(void *ctx);                       /* the things in the window's offer, both grids */
    long (*balance)(void *ctx);                       /* the offer: below 0 the player pays it, above 0 he is paid */
    long (*gold)(void *ctx);                          /* the player's gold */
    long (*carried)(void *ctx,const char *id);        /* the count of ID the player carries */
    long (*merchant_gold)(void *ctx);                 /* the speaker's gold to pay the player with */
    unsigned long (*served)(void *ctx,int *refused,long *entry);   /* the service rows chosen so far; the last one kept
                                                                      shut by the Service Refusal, and its INFO entry */
    const char *(*speaker)(void *ctx,unsigned long *reference);   /* the speaker's name and placed reference */
    void (*press)(void *ctx,int key);                 /* AW_BARTER_KEY_*: pressed and let go, as the keyboard gives it */
    void (*say)(void *ctx,const char *line);          /* one line of the word, its line end included */
    /* DBG-BARTER-SELL-BY-SCRIPT-75, both only read: */
    int (*left_out)(void *ctx,const char *item,aw_barter_ware_t *w);   /* why the player's grid leaves ITEM (a record
                                                         id without case, else a name) out: AW_BARTER_OUT_*; *W its id,
                                                         name and the count carried */
    int (*stolen)(void *ctx,const char *id);          /* 1: ID offered to the speaker is stolen from it or its faction */
    /* BARTER-UI-ICONS-62, only read: the conversation's derived disposition, the one the prices and the haggle use
     * (-1: none, the speaker is no person) */
    int (*disposition)(void *ctx);
} aw_barter_window_t;

/* OFFER: the amount typed into the window's offer before its Offer (-1: none, the window's own price); MAX: the
 * window's Max Sale instead (a sale only) */
typedef struct {int what;char item[AW_BARTER_ID];int count,offer,max;} aw_barter_args_t;
/* the command's words after "dbg barter": 1, or 0 with the reason in WHY */
int AW_BarterArgs(int argc,char **argv,aw_barter_args_t *a,char *why,int capacity);
/* the grid's thing ITEM (its id without case, else its name): its index, *ROW its row and *W the thing; -1 none */
int AW_BarterFind(const aw_barter_window_t *w,const char *item,int *row,aw_barter_ware_t *ware);
/* dbg barter buy ITEM COUNT [offer N]: AW_BARTER_DONE, REFUSED or FAILED, its lines said (OFFER -1: none) */
int AW_BarterBuy(const aw_barter_window_t *w,const char *item,int count,int offer);
/* dbg barter sell ITEM COUNT [offer N | max]: AW_BARTER_DONE, REFUSED or FAILED, its lines said
 * (DBG-BARTER-SELL-BY-SCRIPT-75; OFFER -1: none; MAX 1: the window's Max Sale) */
int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count,int offer,int max);
/* dbg barter close: the window's Cancel; AW_BARTER_DONE or FAILED, its line said */
int AW_BarterClose(const aw_barter_window_t *w);
/* dbg barter status: the window and its things, or what the conversation shows instead */
void AW_BarterStatus(const aw_barter_window_t *w);

#endif
