/* SPDX-License-Identifier: GPL-2.0-or-later
 * BARTER-UI-ICONS-62: the Barter window (docs/BARTER_WINDOW.md), the trade window of the original game as OpenMW 0.53
 * recreates it (mwgui/tradewindow.cpp, files/data/mygui/openmw_trade_window.layout, sortfilteritemmodel.cpp; read, not
 * copied), laid out for the 320 x 200 screen in the inventory window's frame, skin and title bar. Its own screen over the
 * conversation, opened by the conversation's Barter entry; Cancel or Esc goes back to the conversation's topics, an
 * accepted offer too (OpenMW removes GM_Barter and the dialogue stays):
 *   the title bar  "Barter: <the merchant's name>" (the game's sBarter word), in the game's font in the plaque
 *   the tabs       All, Weapons, Apparel, Magic, Misc along the top (sAllTab ... sMiscTab), one filter for both grids
 *   two grids      the merchant's things on the left, the player's on the right (the original shows the trade window
 *                  and the inventory side by side), 4 x 3 cells of the things' 32 x 32 pictures, the count in a cell's
 *                  corner, a scroll bar when there are more; sorted as OpenMW's SortFilterItemModel: by kind
 *                  (AW_BW_KIND_*), then by name, then an enchanted one first, then the dearer first
 *   the offer      a thing chosen (Enter or a click) goes into the offer, marked in its cell with how many; chosen
 *                  again it comes out; a thing of the player's the merchant does not take (summoned, a kind his Barter
 *                  flags leave out, a key, gold) is listed all the same and refused when chosen (AW_BW_REFUSE).
 *                  Under the grids, as openmw_trade_window.layout: the total's word (sTotalCost
 *                  while the player pays, sTotalSold while he is paid), the offer itself (the balance, OpenMW
 *                  mCurrentBalance), Your Gold (sYourGold) and Seller Gold (sSellerGold); the buttons Offer
 *                  (sBarterDialog8) and Cancel
 *   the info box   the thing under the pointer (or, after a key, the keys' cell) described as the original's tooltip
 *                  and the inventory's information box describe it, with the merchant's price for one, beside the
 *                  thing in its own grid, under the cell or above it, never over it (AW_BW_INFO_LINES)
 * Only the drawing and the input are here: what the window shows is the caller's view (aw_dialwin.c fills it from the
 * barter logic, which stays there: the prices, the haggle, the trade) and what the player does comes back as an action
 * the caller carries out. Every place comes from the same table the click test and the screen report use (places());
 * the drawing goes through aw_ui.c and the console font, the pictures through the caller's function. No engine state:
 * host tested (tests/aga_barterwin_test.c). Budget: the window's state (about 2.2 KB) and the caller's view are heap
 * while it is open, nothing resident; a frame draws the screen fill, at most 24 pictures and about 40 short texts. */
#ifndef AW_BARTERWIN_H
#define AW_BARTERWIN_H

#define AW_BW_ROWS 256           /* a side's things at most (the barter pages' WARE_ROWS, aw_dialwin.c) */
#define AW_BW_NAME 48            /* a thing's name (aw_dial.h aw_dial_ware_t) */
#define AW_BW_ID 40
#define AW_BW_COLUMNS 4          /* a grid's cells across */
#define AW_BW_ROWS_SHOWN 3       /* and down */
#define AW_BW_CELLS (AW_BW_COLUMNS*AW_BW_ROWS_SHOWN)
#define AW_BW_PICTURE 32         /* a cell's picture (the original's 32 x 32 icon) */
#define AW_BW_STATUS 160
#define AW_BW_SECONDS 3.0        /* a line for the player stays this long, or until the next key */

enum {AW_BW_MERCHANT,AW_BW_PLAYER,AW_BW_SIDES};
/* the tabs (OpenMW SortFilterItemModel Category_All ... Category_Misc) */
enum {AW_BW_ALL,AW_BW_WEAPONS,AW_BW_APPAREL,AW_BW_MAGIC,AW_BW_MISC,AW_BW_TABS};
/* the kinds in the sort's order (sortfilteritemmodel.cpp getTypeOrder: weapon, armour, clothing, potion, ingredient,
 * apparatus, book, light, misc, lockpick, repair, probe) */
enum {AW_BW_KIND_WEAPON,AW_BW_KIND_ARMOR,AW_BW_KIND_CLOTHING,AW_BW_KIND_POTION,AW_BW_KIND_INGREDIENT,
      AW_BW_KIND_APPARATUS,AW_BW_KIND_BOOK,AW_BW_KIND_LIGHT,AW_BW_KIND_MISC,AW_BW_KIND_LOCKPICK,AW_BW_KIND_REPAIR,
      AW_BW_KIND_PROBE,AW_BW_KINDS};

/* the words: the caller gives the game's where it has them (NULL or "": these defaults) */
enum {AW_BW_W_ALL,AW_BW_W_WEAPONS,AW_BW_W_APPAREL,AW_BW_W_MAGIC,AW_BW_W_MISC,AW_BW_W_TOTAL_COST,AW_BW_W_TOTAL_SOLD,
      AW_BW_W_YOUR_GOLD,AW_BW_W_SELLER_GOLD,AW_BW_W_OFFER,AW_BW_W_CANCEL,AW_BW_W_MAX_SALE,AW_BW_W_PRICE,
      AW_BW_W_NOTHING,AW_BW_W_HINT,AW_BW_WORDS};

/* one thing of a side: its record, how many the side has, the merchant's price for one (what he asks for his own,
 * what he gives for the player's: the barter pages' price, aw_dial.c AW_DialTradePrice) and how many of it are in the
 * offer */
typedef struct {
    char id[AW_BW_ID],name[AW_BW_NAME];
    int kind;                    /* AW_BW_KIND_* */
    int enchanted;               /* 1: in Magic too (sortfilteritemmodel.cpp: Flag_Enchanted), before its plain namesakes */
    int value;                   /* the record's value: the sort's last key, the dearer first */
    int count,price,offered;
    int worn;                    /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's copies worn as the window opened,
                                    a cell of their own, sorted first (sortfilteritemmodel.cpp Compare: Type_Equipped
                                    before the others); above 0 drawn with the inventory's worn picture (item_icon
                                    WORN), below 0 all of them taken off as offered (the plain picture, the place kept) */
    int refused;                 /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a thing of the player's the merchant does
                                    not take (AW_BW_REFUSE_*): listed in his grid as any other, chosen it gives
                                    AW_BW_REFUSE and never goes into the offer; 0 for every other thing */
} aw_bw_item_t;
/* why the merchant does not take a thing of the player's, in the order the original asks (OpenMW 0.53
 * mwgui/inventorywindow.cpp onItemSelectedFromSourceModel 304-322, before any count box): a summoned thing (the
 * game's sBarterDialog9), then a thing his Barter flags do not buy (AW_BarterWinBuys: sBarterDialog4) */
enum {AW_BW_REFUSE_NONE,AW_BW_REFUSE_SUMMONED,AW_BW_REFUSE_NOT_BOUGHT};
/* THE MERCHANT'S BARTER FLAGS (the NPC or creature record's services; OpenMW components/esm3/loadnpc.hpp) and what
 * they buy, by the thing's kind: OpenMW 0.53 Class::canSell of each mwclass (weapon.cpp, armor.cpp, clothing.cpp and
 * book.cpp: its own flag, or Magic Items when it is enchanted; ingredient, potion, apparatus, light, lockpick, probe and
 * repair: their own flag only; misc.cpp: Misc, never a key, never gold). NEVER: the thing is a key or gold. The same
 * rule fills both grids: the merchant's shows only what he buys (tradeitemmodel.cpp update 168-219), the player's shows
 * everything and refuses the rest when chosen. 1 when he buys it. */
#define AW_BW_BUYS_WEAPON 0x1UL
#define AW_BW_BUYS_ARMOR 0x2UL
#define AW_BW_BUYS_CLOTHING 0x4UL
#define AW_BW_BUYS_BOOKS 0x8UL
#define AW_BW_BUYS_INGREDIENTS 0x10UL
#define AW_BW_BUYS_PICKS 0x20UL
#define AW_BW_BUYS_PROBES 0x40UL
#define AW_BW_BUYS_LIGHTS 0x80UL
#define AW_BW_BUYS_APPARATUS 0x100UL
#define AW_BW_BUYS_REPAIR 0x200UL
#define AW_BW_BUYS_MISC 0x400UL
#define AW_BW_BUYS_MAGIC_ITEMS 0x1000UL
#define AW_BW_BUYS_POTIONS 0x2000UL
int AW_BarterWinBuys(unsigned long services,int kind,int enchanted,int never);

/* the caller's view of the trade */
typedef struct {
    char title[96];                          /* "Barter: Arrille" */
    char side_name[AW_BW_SIDES][48];         /* the grids' names: the merchant's, the player's */
    aw_bw_item_t *item[AW_BW_SIDES];int count[AW_BW_SIDES];   /* the caller's arrays, at most AW_BW_ROWS each */
    int merchant_offer;          /* the merchant's offer for what is in the offer: below 0 the player pays it (OpenMW
                                    mCurrentMerchantOffer: the bought things' prices taken off, the sold ones' added) */
    int balance;                 /* the offer itself, the same sign (OpenMW mCurrentBalance) */
    int player_gold,merchant_gold;
    const char *word[AW_BW_WORDS];
} aw_bw_view_t;

/* the caller's pictures: TITLE the title bar with its plaque (0: not drawn, the title is drawn centred instead);
 * ITEM_ICON the 32 x 32 picture of ID at X Y (CELL: a place of the caller's cache, 0 .. 2 x AW_BW_CELLS - 1, the same
 * cell of the same side every frame while its thing stays there): READ 0 asks it to draw only what its cache holds
 * (an empty frame else); it returns 1 when it read a picture from the disk for this call, -1 when it would have had to
 * and READ was 0 (the empty frame drawn: the cell waits for a later frame), 0 else. The window lets at most
 * AW_BW_READS_PER_FRAME reads happen in one frame: an open, a tab or a scroll that shows 24 new things spreads their
 * reads over the next frames instead of one long frame (each read is a table lookup and a file read). WORN: the thing is
 * the player's worn copies (aw_bw_item_t worn), its picture the inventory's worn one (the equipped backdrop: OpenMW 0.53
 * mwgui/itemwidget.cpp setItem, the Equip state), a picture of its own in the cache. */
#define AW_BW_READS_PER_FRAME 4
/* THE INFO BOX (the original's tooltip of a thing): for the thing under the pointer, or after a key for the keys'
 * cell, drawn beside that cell as the original's tooltip sits by the pointer, inside the cell's own grid (centred on it,
 * under it, else above it, else under it to the frame's edge), so it never hides the thing pointed at nor the other
 * grid; only a box taller than that goes over the other grid's column (BARTER-TABS-HIDE-PLAYER-ITEMS-75: over the
 * other grid's top rows it hid the things of a tab that all sat there). As wide as its widest row.
 * The caller's lines are the inventory's own
 * information box's (aw_iteminfo.c AW_ItemInfoCompose: weight, value, condition or uses, damage or armour rating, the
 * enchantment with its effects and charge, a potion's or ingredient's effects, a soul gem's souls) and the merchant's
 * price for one; an enchantment's effect lines are left-aligned with their effect's 12 x 12 icon, the rest centred. */
#define AW_BW_INFO_LINES 20
#define AW_BW_INFO_TEXT 80
typedef struct {
    char caption[AW_BW_NAME+16];             /* the name, " (N)" when more than one */
    int lines;char line[AW_BW_INFO_LINES][AW_BW_INFO_TEXT];
    signed char icon[AW_BW_INFO_LINES];      /* an effect line's icon (the caller's place, 0..7), -1 none */
    signed char left[AW_BW_INFO_LINES];      /* 1: left-aligned (an enchantment's effect line), 0 centred */
} aw_bw_info_t;
typedef struct {
    int (*title)(int x,int y,int w,const char *text);
    int (*item_icon)(void *ctx,int cell,const char *id,int worn,int x,int y,int read);
    /* the info box's lines of thing INDEX of SIDE (NULL: no box); the caller reads its record only when the thing
     * changes, never per frame */
    const aw_bw_info_t *(*info)(void *ctx,int side,int index);
    void (*effect_icon)(void *ctx,int icon,int x,int y);   /* an effect line's 12 x 12 icon (an empty frame when none) */
    void *ctx;
} aw_bw_draw_t;

/* the window's own state (zeroed by AW_BarterWinOpen) */
typedef struct {
    aw_bw_view_t *v;
    int tab;                             /* AW_BW_ALL ... AW_BW_MISC */
    int side;                            /* the grid the keys are in */
    int sel[AW_BW_SIDES],top[AW_BW_SIDES];   /* the selected cell (a place in SHOWN) and the first row in view */
    short shown[AW_BW_SIDES][AW_BW_ROWS];int shown_count[AW_BW_SIDES];   /* the side's things the tab keeps, sorted */
    int px,py;                           /* the pointer */
    int keys;                            /* the last input was a key (the selection is what is shown as chosen) */
    int drag;                            /* a held scroll bar: 1 + the side; 0 none */
    char status[AW_BW_STATUS];double status_until,now;
    int cut;                             /* texts of the last drawing that did not fit whole (the test asks 0) */
    int typing,sign;                     /* the offer is being typed (the next digit adds to it; 0: replaces it), in sign */
    int reads,waiting;                   /* the last drawing: pictures read, cells left for a later frame */
    int info_side,info_index;            /* the last drawing's info box: its thing (-1 none) */
    int info_rect[4];                    /* and its place */
    const aw_bw_info_t *info_shown;      /* its lines (the caller's, valid until the caller's next change) */
} aw_barterwin_t;
/* the thing the info box describes now: the one under the pointer while the pointer was the last input, else the keys'
 * cell; 1 with its SIDE and INDEX (of v->item[SIDE]), 0 none */
int AW_BarterWinInfoThing(const aw_barterwin_t *w,int *side,int *index);

/* what the player did: the caller carries it out and fills the view again */
enum {AW_BW_NONE,          /* nothing for the caller (the window may have changed itself: a move, a scroll, a tab) */
      AW_BW_CLOSE,         /* Cancel or Esc: back to the conversation, the offer dropped (OpenMW TradeWindow::exit) */
      AW_BW_TAKE,          /* SIDE INDEX (of v->item[SIDE]): into the offer (the caller asks how many of a stack) */
      AW_BW_RETURN,        /* SIDE INDEX: out of the offer again */
      AW_BW_OFFER,         /* the Offer button */
      AW_BW_TAB,           /* VALUE: the tab shown now (the caller sounds the click) */
      AW_BW_BALANCE,       /* VALUE: the offer as the window set it in v->balance (+ or -, a digit typed, Backspace,
                              Max Sale: OpenMW onIncreaseButtonTriggered, onDecreaseButtonTriggered,
                              onBalanceValueChanged, onMaxSaleButtonClicked) */
      AW_BW_REFUSE};       /* SIDE INDEX, VALUE its AW_BW_REFUSE_*: a thing the merchant does not take was chosen;
                              the caller plays the thing's Down sound and shows the game's line (OpenMW 0.53
                              inventorywindow.cpp 304-322: playSound(getDownSoundId), messageBox sBarterDialog9 or
                              sBarterDialog4); nothing goes into the offer, no count box asks */
typedef struct {int kind,side,index,value,click;} aw_bw_action_t;   /* click: a button or a tab was pressed */

void AW_BarterWinOpen(aw_barterwin_t *w,aw_bw_view_t *v);
/* after the caller changed the things (their counts, what is in the offer): the tab's things again, the selections
 * kept inside them, the offer's next digit typed over it */
void AW_BarterWinRefresh(aw_barterwin_t *w);
/* THE OFFER'S CONTROLS (OpenMW 0.53 tradewindow.cpp): + one gold more of what is paid or asked (below 0 down, else up),
 * - one less; digits type the amount (the first over the shown one), its sign kept (while the offer is 0: the
 * merchant's offer's); Backspace takes the last digit off; Max Sale asks the merchant's gold (a positive balance). Keys:
 * = or + for +, - for -, the digits, Backspace, M for Max Sale; the buttons. Each gives AW_BW_BALANCE. */
/* OpenMW updateOffer and updateLabels: the merchant's offer is now MERCHANT_OFFER; the offer moves by as much as his
 * (the player's haggling kept), and is 0 when nothing is in it (ANY 0) */
void AW_BarterWinOfferChanged(aw_bw_view_t *v,int merchant_offer,int any);
const char *AW_BarterWinWord(const aw_barterwin_t *w,int word);
/* the tab of a thing of KIND (enchanted: Magic too): 1 when it shows under TAB */
int AW_BarterWinInTab(int tab,int kind,int enchanted);
/* a line for the player (sBarterDialog1 ...), shown over the grids until UNTIL (the caller's clock) or the next key */
void AW_BarterWinStatus(aw_barterwin_t *w,const char *text,double until);
void AW_BarterWinDraw(aw_barterwin_t *w,const aw_bw_draw_t *d,double now);
void AW_BarterWinPointer(aw_barterwin_t *w,int px,int py);
/* a key (keys.h numbers; K_MOUSE1 a click at PX PY, the wheel too) */
aw_bw_action_t AW_BarterWinKey(aw_barterwin_t *w,int key,int px,int py);
/* the left button held and moved: a scroll bar follows the pointer */
void AW_BarterWinDrag(aw_barterwin_t *w,int px,int py);
/* the thing selected on SIDE: its index in v->item[SIDE], -1 none */
int AW_BarterWinSelected(const aw_barterwin_t *w,int side);
/* the cell of SIDE's shown thing at place PLACE (x, y, w, h), 0 when it is not in view */
int AW_BarterWinCell(const aw_barterwin_t *w,int side,int place,int r[4]);

/* the screen report (dbg rows in aw_dialwin.c; docs/BARTER_WINDOW.md "The screen report"): the window's name
 * ("barter") and its targets, from the same rectangles the clicks are tested against: KIND, the logical ID
 * ("tab:weapons", "merchant:iron dagger", "player:common shirt", "button:offer", lower case), the label, the record
 * (REC "" none), ON (it acts), HOVER (the pointer is on it, by the click test), SEL (the keyboard is on it), KEY (the
 * key that does the same, "" none). */
typedef struct {char kind[12],id[AW_BW_NAME+16],label[AW_BW_NAME+16],rec[AW_BW_ID],key[8];int rect[4],on,hover,sel;} aw_bw_target_t;
int AW_BarterWinTargets(const aw_barterwin_t *w,aw_bw_target_t *out,int max);
/* and its texts as the last drawing placed them: KIND "title", "label" (a grid's name, the total's word), "value"
 * (the offer, Your Gold, Seller Gold, a line for the player) or "info" (the info box's caption and lines), the rectangle
 * its ink takes, the text */
#define AW_BW_TEXTS (10+1+AW_BW_INFO_LINES)
typedef struct {char kind[8];int rect[4];char text[AW_BW_STATUS];} aw_bw_text_t;
int AW_BarterWinTexts(const aw_barterwin_t *w,aw_bw_text_t *out,int max);
#endif
