/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_winkeys.h: dbg inventory use, dbg inventory equip and dbg magic select (DBG-WINDOW-KEYS-75; docs/FS-UAE-DEVELOPMENT.md
 * "Using, equipping and selecting by script"): a carried thing used or put on, and a magic item or a spell selected to
 * cast, by a script as a player does it, through the game's own windows (CONSUME-SHORTCUT-INCONSISTENT-75: dbg consume
 * and aw_inventory use call the window's Use without the window and stay the consume shortcut; these are the played way):
 *   dbg inventory use ITEM [COUNT]  the inventory window opened with its own key (the key the player bound to
 *                                   aw_inventory, I by default), its All list (Tab), ITEM's row (Home, the Down arrow, each
 *                                   press checked), the window's use key (E by default) COUNT times (1 to
 *                                   AW_WINKEYS_COUNT_MAX): a potion drunk, an ingredient eaten; then Esc. A scroll
 *                                   (DBG-INVENTORY-USE-SCROLL-75), once: its use closes the window and casts it, as the
 *                                   player's does (aw_worldui.c inventory_action, aw_cast.c inventory_cast). A book, a
 *                                   note or a scroll to read (BOOK-PICTURE-MARKER-SHOWN-67), once: its use closes the
 *                                   window and the reader opens it, as the player's does (aw_worldui.c inventory_action,
 *                                   aw_reader.c)
 *   dbg inventory equip ITEM        the same with the use key once on a thing that is put on (a weapon, armour, clothing,
 *                                   a ring, a light, a lockpick or probe)
 *   dbg magic select ITEM           the Magic window opened with its own key (the key bound to aw_magicmenu, O by
 *                                   default), ITEM's row (the Up and Down arrows, each press checked), Enter; then Esc.
 *                                   A scroll or another magic item under Magic Items, or a spell or power by its name;
 *                                   dbg ready magic and the player's attack cast it
 * The key that opens a window is pressed as the keyboard gives it (aw_winkeys.c: Key_Event), so whatever takes that key
 * first (a message box, the death prompt, the travel or wait screen) takes it here too, and the command its binding puts
 * in the command buffer is run at once, so the window opens inside the word (a script's step runs the word and ends
 * after it: a window opened after the step's end would answer the next step). The opening asks everything it asks of a
 * player's key (aw_worldui.c AW_InventoryOpen: in play, the story allowing the inventory, the player's controls, alive,
 * not a werewolf; the Magic window: a character, the story allowing it, not a werewolf); a window that stays shut is
 * the word's REFUSED, naming the check that kept it shut (AW_InventoryShutReason, AW_WorldUIMenuShutReason). Inside the
 * window every choice is a key of the window, and the window does the rest with its own code: the item's own action
 * (aw_worldui.c inventory_action: a potion's or ingredient's Use, an equip with its refusal line, its sound, its script),
 * the Magic window's selection (aw_statswin.c magic_choose). The word never uses, equips or selects anything itself: it
 * reads what each press did (the count carried, worn or not, the window's notice; the Magic window's selection and its
 * footer) and says so in fixed lines a script waits for:
 *   inventory: use: done: N ID ("NAME") with the inventory window's own keys (row R of M, All; E), carried C -> C';
 *     the window said "LINE"; the inventory window closed
 *     (a scroll: carried 1 -> 0; the scroll was cast; the inventory window closed)
 *     (a book: carried 1 -> 1; the reader opened it; the inventory window closed)
 *   inventory: equip: done: 1 ID ("NAME") with the inventory window's own keys (row R of M, All; E), worn 0 -> 1;
 *     the window said "LINE"; the inventory window closed
 *   magic: select: done: ID ("NAME"), KIND, with the Magic window's own keys (row R of M; Enter); the window says
 *     "FOOTER"; the Magic window closed
 *   ... REFUSED: KIND: ...  the game's own refusal, KIND one of: window shut (the window's key opened nothing: the check
 *     that kept it shut), not carried (no row of ITEM in the window's All list), not usable (its action is not a drink,
 *     a meal, a scroll's cast or a read: its action named; a scroll or a book with a COUNT over 1), not cast (the cast's own refusal:
 *     magic off, the player paralysed, a cast still under way), not equippable, already worn, the window refused (the item's action said no: the
 *     window's own line), not listed (no row of ITEM in the Magic window), no casting (the window lists names only).
 *     The window is closed after a refusal in it, as a player closes it.
 *   ... FAILED: ...  the window could not be worked (another window or the console has the keys, no key bound to it, a
 *     box over the list, a key that did not move the selection, a window that did not close).
 * ID is the record id in lower case (a spell or power: -), ITEM is matched against it without case, else the row's name.
 *
 * COST: nothing a frame and nothing allocated: the words run only when typed, inside their one console command, a few
 * hundred bytes of state on the stack. The rules here have no engine dependencies and are host-tested
 * (tests/aga_winkeys_test.c over stand-in windows; tests/aga_inventory_ui_test.c and tests/aga_statswin_test.c over the
 * real windows' code); aw_winkeys.c gives them the real windows and the keyboard. */
#ifndef AW_WINKEYS_H
#define AW_WINKEYS_H

#define AW_WINKEYS_ID 40           /* a record id */
#define AW_WINKEYS_NAME 64         /* a row's name */
#define AW_WINKEYS_COUNT_MAX 20    /* uses of one word */
#define AW_WINKEYS_LINE 400        /* one line of the word */

/* the forms. REPAIR-ALL-WORD-75: AW_WINKEYS_REPAIR is dbg inventory repair's (aw_repairall.h): the console's
 * "aw_winkeys repair" takes no item and runs AW_RepairAllRun; inside it each repair tool is used from the inventory
 * window by AW_WinKeysRun(AW_WINKEYS_REPAIR, the tool's id, 1): its row selected, the use key, which closes the window
 * and opens the tool's repair list (aw_worldui.c inventory_action: the use's 2, aw_security.c repair_open); its line
 *   inventory: repair: tool: ID ("NAME") used with the inventory window's own keys (row R of M, All; E), carried C; the
 *     inventory window closed
 * and its refusals as the others' (not carried; not usable: its action is not a Use that opens a window; the window
 * refused: it stayed open) */
enum {AW_WINKEYS_USE=1,AW_WINKEYS_EQUIP,AW_WINKEYS_SELECT,AW_WINKEYS_REPAIR};
/* how the word ended */
enum {AW_WINKEYS_DONE=0,AW_WINKEYS_REFUSED=1,AW_WINKEYS_FAILED=2};
/* the keys the words press: the list's, the window's use key (aw_key_inv_use's first), Esc */
enum {AW_WINKEYS_KEY_HOME=1,AW_WINKEYS_KEY_UP,AW_WINKEYS_KEY_DOWN,AW_WINKEYS_KEY_ENTER,AW_WINKEYS_KEY_TAB,
      AW_WINKEYS_KEY_USE,AW_WINKEYS_KEY_CLOSE};
/* the selected row's action in the inventory window (aw_worldui.c inventory_primary): a drink or a meal (a potion, an
 * ingredient), another Use (an apparatus, a repair tool, a soul gem: each opens a window of its own), put on, worn (its
 * action is Unequip), Read, a scroll's cast, none */
enum {AW_WINKEYS_KIND_NONE=0,AW_WINKEYS_KIND_CONSUME,AW_WINKEYS_KIND_USE,AW_WINKEYS_KIND_EQUIP,AW_WINKEYS_KIND_WORN,
      AW_WINKEYS_KIND_READ,AW_WINKEYS_KIND_CAST};
/* a Magic window row's kind (aw_statswin.h aw_magic_list_t power) */
enum {AW_WINKEYS_MAGIC_SPELL=0,AW_WINKEYS_MAGIC_POWER=1,AW_WINKEYS_MAGIC_ITEM=2};

/* The open inventory window as the words see it (aw_winkeys.c fills it from aw_worldui.c). */
typedef struct {
    void *ctx;
    int (*rows)(void *ctx);                           /* the rows of its list, -1 when the window is shut */
    int (*row)(void *ctx,int r,char *id,int idsize,char *name,int namesize);   /* row R's record id and name; 0 none */
    int (*selected)(void *ctx);                       /* the selected row */
    int (*category)(void *ctx);                       /* the list's category tab, 0 All */
    int (*kind)(void *ctx);                           /* AW_WINKEYS_KIND_* of the selected row */
    const char *(*box)(void *ctx);                    /* a box over the list that takes the keys first, NULL none */
    long (*carried)(void *ctx,const char *id);        /* the count of ID the player carries */
    int (*worn)(void *ctx,const char *id);            /* 1 while ID is worn */
    const char *(*notice)(void *ctx);                 /* the window's result line now ("Drank ..."), "" none */
    const char *(*cast_answer)(void *ctx);            /* a scroll's use since the last ask: "" cast, else its refusal in
                                                         words; NULL none was used */
    const char *(*use_key)(void *ctx);                /* the use key's name as the window's footer gives it ("E") */
    const char *(*reading)(void *ctx);                /* the record id of the book or scroll the reader shows, NULL none
                                                         (a book's use opens it there) */
    void (*press)(void *ctx,int key);                 /* AW_WINKEYS_KEY_*: pressed and let go, as the keyboard gives it */
    void (*say)(void *ctx,const char *line);          /* one line of the word, its line end included */
} aw_winkeys_inventory_t;

/* The open Magic window as the word sees it (aw_winkeys.c fills it from aw_statswin.c). */
typedef struct {
    void *ctx;
    int (*rows)(void *ctx);                           /* its rows, -1 when the window is shut */
    int (*row)(void *ctx,int r,char *id,int idsize,char *name,int namesize);   /* row R's AW_WINKEYS_MAGIC_* kind, its
                                                         name and, for a magic item, its record id ("" else); -1 none */
    int (*cursor)(void *ctx);                         /* the row under the cursor */
    int (*selected)(void *ctx);                       /* the row selected to cast, -1 none */
    int (*castable)(void *ctx);                       /* 0 when the window lists names only (no casting in the build) */
    int (*status)(void *ctx,char *out,int size);      /* its footer: the selection's words; 0 none */
    void (*press)(void *ctx,int key);                 /* AW_WINKEYS_KEY_*: pressed and let go, as the keyboard gives it */
    void (*say)(void *ctx,const char *line);
} aw_winkeys_magic_t;

typedef struct {int what;char item[AW_WINKEYS_NAME];int count;} aw_winkeys_args_t;
/* the words after "aw_winkeys": use ITEM [COUNT], equip ITEM, select ITEM, repair (no item); 1, or 0 with the reason in
 * WHY (WHAT still names the form when the first word was one, 0 else) */
int AW_WinKeysArgs(int argc,char **argv,aw_winkeys_args_t *a,char *why,int capacity);
/* the word's name in its lines: "inventory: use", "inventory: equip", "magic: select", "inventory: repair" */
const char *AW_WinKeysWord(int what);
/* the inventory window's row of ITEM (its record id without case, else its name): the row, -1 none; ID and NAME its own,
 * as the window gives them (the lines give the id in lower case) */
int AW_WinKeysFind(const aw_winkeys_inventory_t *w,const char *item,char *id,char *name);
/* dbg inventory use ITEM COUNT and dbg inventory equip ITEM (WHAT), the window open: AW_WINKEYS_DONE, REFUSED or FAILED,
 * its lines said; the window closed with Esc at the end, after a refusal in it too. AW_WINKEYS_REPAIR: the repair tool
 * ITEM used once (COUNT 1), the window closed by its use (a refusal closes it with Esc) */
int AW_WinKeysInventory(const aw_winkeys_inventory_t *w,int what,const char *item,int count);
/* dbg magic select ITEM, the window open: the same */
int AW_WinKeysMagic(const aw_winkeys_magic_t *m,const char *item);

/* The windows' side (DBG-WINDOW-KEYS-75), read by aw_winkeys.c and the host tests.
 * aw_worldui.c: the open inventory window (rows -1 when shut) */
int AW_InventoryWindowRows(void);
int AW_InventoryWindowRow(int r,char *id,int idsize,char *name,int namesize);
int AW_InventoryWindowSelected(void);
int AW_InventoryWindowCategory(void);
int AW_InventoryWindowKind(void);
const char *AW_InventoryWindowBox(void);
const char *AW_InventoryWindowNotice(void);
int AW_InventoryWindowUseKey(char *name,int size);   /* the use key (aw_key_inv_use's first key) and its name; 0 none */
/* the asks of the inventory's opening (the key's binding ran it) and why the last one kept it shut; NULL when it opened */
unsigned long AW_InventoryOpenAsks(void);
const char *AW_InventoryShutReason(void);
/* the same for the windows a script can switch on in the opening (stats, magic: AW_WorldUIOpenMenuPanel) */
unsigned long AW_WorldUIMenuAsks(void);
const char *AW_WorldUIMenuShutReason(void);
/* aw_statswin.c: the open Magic window (rows -1 when shut): row R's power (0 spell, 1 power, 2 magic item), the index
 * casting selects it by (a magic item: its row in the player's item table) and its name */
int AW_MagicWindowRows(void);
int AW_MagicWindowRow(int r,int *power,int *index,char *name,int size);
int AW_MagicWindowCursor(void);
int AW_MagicWindowSelected(void);
int AW_MagicWindowCastable(void);
/* aw_cast.c: what the last scroll used from the inventory met, "" when it was cast, else the refusal in words; NULL when
 * none was used since the last ask (the answer is taken) */
const char *AW_CastScrollAnswer(void);
/* aw_reader.c: the record id of the book, note or scroll open in the reader, NULL when none is open */
const char *AW_ReaderOpenId(void);
/* aw_winkeys.c, the engine only. The words' run once their words are read (WHAT, ITEM and COUNT as AW_WinKeysArgs gives
 * them): the window opened with its own key and worked with its own keys, every line said through SAY_LINE (NULL: the
 * console's, as the word's reply). AW_WINKEYS_DONE; AW_WINKEYS_REFUSED, the game's own refusal (the window kept shut by
 * its opening's checks, or the window or the item said no); AW_WINKEYS_FAILED, the window could not be worked now
 * (another window or the console has the keys, no key bound, a key that took nothing). dbg autoheal drinks its potion
 * through it (aw_fight.c drink; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75), as the player does. */
int AW_WinKeysRun(int what,const char *item,int count,void (*say_line)(void *ctx,const char *line));
/* the console command aw_winkeys (aw_debug.c calls it) */
void AW_WinKeysInit(void);

#endif
