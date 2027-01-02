/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_CSTRIP_H
#define AW_CSTRIP_H
/* CONTAINER-WINDOW-59: the container strip, a box along the bottom of the screen up to the view that lists an opened
 * container's items (picture, name, count) and, on its second row, the player's own items to put in. Everything is
 * allocated when it opens and freed when it closes: nothing is resident while it is closed. Takes and puts go through
 * the container deltas of the world change list (aw_inventory.h AW_ContainerTake / AW_ContainerPut), so they are kept
 * across maps and saves; a take from an owned container is stolen (the change list's stolen mark).
 * The pure rules (aw_cstrip_rules.c, native-tested): selection, scrolling, the mouse's cell and the sides. */
#define AW_CSTRIP_ROWS 64          /* the container side's entries (AW_CONTAINER_ITEMS) */
#define AW_CSTRIP_NAME 40
enum {AW_CSTRIP_CONTAINER,AW_CSTRIP_INVENTORY};
typedef struct {char id[33];char name[AW_CSTRIP_NAME];int count;} aw_cstrip_entry_t;
/* INVENTORY-ORIGINAL-LIMITS-61: each side's entries are an array of CAP (heap, sized when the strip fills: the
 * container side AW_CSTRIP_ROWS, the inventory side every kind carried, no fixed limit) */
typedef struct {
    aw_cstrip_entry_t *row[2];int cap[2];
    int count[2],selected[2],first[2];
    int side,columns;              /* the side shown (CONTAINER / INVENTORY); cells in view */
} aw_cstrip_list_t;
/* Keep each side's selection inside its entries and in view (after a fill, a take or a put). */
void AW_CStripClamp(aw_cstrip_list_t *list);
/* Move the selection by DELTA on the side shown, scrolling the view to keep it there. */
void AW_CStripMove(aw_cstrip_list_t *list,int delta);
/* Show SIDE (0 / 1, else the other one). */
void AW_CStripSide(aw_cstrip_list_t *list,int side);
/* The selected entry of the side shown, NULL when that side is empty. */
const aw_cstrip_entry_t *AW_CStripSelected(const aw_cstrip_list_t *list);
/* LOOT-WINDOW-LAYOUT-60: the strip's layout on a WIDTH x HEIGHT screen whose view ends at VIEW_BOTTOM, its text lines
 * (the name, the properties, the key help) in the console font of CHAR_W x CHAR_H: rows from the bottom up, each with
 * AW_CSTRIP_GAP pixels around it inside the AW_CSTRIP_FRAME frame; the strip rises above the view when they need it. */
#define AW_CSTRIP_FRAME 4          /* the box's frame (aw_ui.c AW_UIBox) */
#define AW_CSTRIP_GAP 4            /* room above and below each row */
/* the buttons' row: as high as the original's buttons (OpenMW openmw_button.skin.xml MW_Button: 24 rows, edges of 4,
 * the label centred in the 16 rows inside; the house button, aw_ui.c AW_UIButton, has the same 4-row frame). Up to
 * v0.0.76 it was 14 rows: inside the frame of 4 (aw_ui_button_frame 1, the default since v0.0.67) that left 6 rows for a
 * label of 11 to 13, so Take All and Close lay on their frame's bottom edge (LOOT-WINDOW-LAYOUT-60). */
#define AW_CSTRIP_TITLE 24
#define AW_CSTRIP_NAMES 14         /* the side names' row when the buttons have a row of their own (the small font's line) */
#define AW_CSTRIP_CELL 36          /* a cell: the 32 x 32 picture, its frame and a gap */
#define AW_CSTRIP_COLUMNS 16       /* cells in view at most (a 640-wide screen) */
#define AW_CSTRIP_BUTTON_W 56      /* a button's least width */
#define AW_CSTRIP_BUTTON_PAD 8     /* the room either side of a label wider than that */
#define AW_CSTRIP_INVENTORY_X 124  /* the Inventory side's name, from the strip's left, behind a title that ends at least
                                    * AW_CSTRIP_NAME_GAP before it; behind a wider one it stands that gap after the title */
#define AW_CSTRIP_NAME_GAP 8       /* the room between the two side names */
/* the buttons, from the right: Close, Take All (a share's load bar stands in its place), a body's Dispose of Corpse */
enum {AW_CSTRIP_CLOSE,AW_CSTRIP_TAKE_ALL,AW_CSTRIP_DISPOSE,AW_CSTRIP_BUTTONS};
typedef struct {
    int top,bottom,left,columns;   /* the strip from TOP to BOTTOM; cells from LEFT, COLUMNS of them */
    int title_y,cells_y,name_y,props_y,keys_y;
    int char_w,char_h,line_h,text_columns;
    int names_y,names_h;           /* the side names' row */
    int button[AW_CSTRIP_BUTTONS][4];   /* each button's x, y, w, h; w 0: not shown */
    int button_row;                /* 1: the buttons have the top row to themselves, the side names under it */
    int second_x;                  /* where the second side name starts: drawn there, clicked from there (AW_CSTRIP_SIDE_X) */
} aw_cstrip_layout_t;
/* the names' row: left of it a click is the container's side, from it on the inventory's (half way into the gap) */
#define AW_CSTRIP_SIDE_X(o) ((o)->second_x-AW_CSTRIP_NAME_GAP/2)
void AW_CStripLayout(int width,int height,int view_bottom,int char_w,int char_h,aw_cstrip_layout_t *layout);
/* LOOT-WINDOW-LAYOUT-60 / CORPSE-DISPOSE-MISSING-65: the same with the buttons laid out together, as the original's
 * container window lays out Dispose of Corpse, Take All and Close (openmw_container_window.layout: one row, right to
 * left): LABEL_W[b] is button b's label width in the UI's small font, 0 for a button not shown; each is the label and
 * AW_CSTRIP_BUTTON_PAD either side wide, at least AW_CSTRIP_BUTTON_W, AW_CSTRIP_TITLE high, AW_CSTRIP_GAP apart, the row
 * ending at the frame's right. NAMES_RIGHT is where the side names end: buttons that would reach it (a body's three on a
 * 320-wide screen) take the top row to themselves and the names stand in a row under it (the strip rises by it).
 * AW_CStripLayout is this with Close and Take All at their least width and no names given. */
void AW_CStripLayoutButtons(int width,int height,int view_bottom,int char_w,int char_h,int names_right,
                            const int label_w[AW_CSTRIP_BUTTONS],aw_cstrip_layout_t *layout);
/* LOOT-WINDOW-LAYOUT-60: the same from the two side names' widths in the UI's small font, TITLE_W the container's (or
 * the body's, the companion's) and SECOND_W the inventory's: the one place that says where the second name stands
 * (layout->second_x, read by the drawing, the click and the screen report). It stands at AW_CSTRIP_INVENTORY_X from the
 * left while the title leaves AW_CSTRIP_NAME_GAP before it, else that gap behind the title, and the buttons then see where
 * the names really end. Up to v0.0.78 it stood at AW_CSTRIP_INVENTORY_X whatever the title's width, so a name wider than
 * that (Mages' Guild Supply Chest, 131 pixels) ran into it.
 * AW_CStripTitleRoom: the widest title whose second name still ends inside the frame of a WIDTH-wide screen on a row of
 * their own; a wider one is shortened to it (aw_cstrip.c title_fit). */
void AW_CStripLayoutNames(int width,int height,int view_bottom,int char_w,int char_h,int title_w,int second_w,
                          const int label_w[AW_CSTRIP_BUTTONS],aw_cstrip_layout_t *layout);
int AW_CStripTitleRoom(int width,int second_w);
/* The button under (X,Y): AW_CSTRIP_CLOSE .. AW_CSTRIP_DISPOSE, -1 none. */
int AW_CStripButtonAt(const aw_cstrip_layout_t *layout,int x,int y);
/* The entry under (X,Y) for cells of W x H from (LEFT,TOP), COLUMNS of them: its index on the side shown, -1 none. */
int AW_CStripCell(const aw_cstrip_list_t *list,int x,int y,int left,int top,int w,int h);
/* The confirmation line of a take (CONTAINER-TAKE-CONFIRM-62): "Took Iron Sparksword", "Took Gold x 8", with " (stolen)"
 * of an owned container; FROM non-NULL: a Take All, "Took 5 items from Tarhiel". Shown only in the AmiWind name-label
 * style; the original and OpenMW 0.51 show no text for a take from a container (the item's own sound is all). */
int AW_CStripTakeLine(char *out,int size,const char *name,int count,int stolen,const char *from,int total);
/* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: the window belongs to the place it opened in. 1 (close it) when the map is
 * another (WORLD_NOW is not WORLD_OPEN) or the player stands more than AW_CSTRIP_PLACE_MOVE map units from AT_OPEN,
 * where it opened (a teleport: the window holds the player's keys, so only the game moves him that far). OpenMW closes
 * its container window when the container is no longer available (apps/openmw/mwgui/container.cpp
 * ContainerWindow::onReferenceUnavailable); the original pauses the world under it. */
#define AW_CSTRIP_PLACE_MOVE 64.0f
int AW_CStripPlaceChanged(const void *world_open,const void *world_now,const float at_open[3],const float at_now[3]);
/* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): Companion Share, the strip over a companion's things (the original's
 * share window, OpenMW 0.53 mwgui/companionwindow.cpp with companionitemmodel.cpp; our own code). Its first side is the
 * companion's things as its actor record holds them (the store its scripts' AddItem, RemoveItem and GetItemCount use),
 * the second the player's; a thing moves either way with no theft (the companion's own things are the player's to share,
 * mechanicsmanagerimp.cpp isAllowedToUse of a living person). The title row shows the companion's load on the
 * inventory's burden bar in place of Take All (companionwindow.cpp 171-185: ceil of the encumbrance over the capacity);
 * while its script declares minimumprofit the name line shows "Profit Value N". The rules:
 *   ProfitAfter: the profit after COUNT of a thing worth VALUE went into the companion (PUT 1) or out of it (0):
 *     companionitemmodel.cpp modifyProfit, value x count added or taken off, the whole number the script reads;
 *   ShareAsks: closing asks the game's question (sCompanionWarningMessage, buttons sCompanionWarningButtonOne "Let the
 *     mercenary quit." and Two "Return to Companion Share display.") when the script has minimumprofit (HAS_PROFIT) and
 *     it is below 0 (companionwindow.cpp 193-206); button one closes the share, two goes back to it (208-216). */
int AW_CStripProfitAfter(int profit,int value,int count,int put);
int AW_CStripShareAsks(int has_profit,int profit);
/* The companion's side (aw_mwhost.c sets them in AW_MwscriptInit; NULL in the fixtures: no share opens). ITEMS: its
 * things (id and count; the strip names them from the item table) into OUT, at most MAX, -1 when REFERENCE is no
 * companion here; MOVE: COUNT of ID out of it into the player's inventory (PUT 0) or from the player into it (PUT 1),
 * the profit kept as ProfitAfter says, what moved (0 refused, *WHY a word: "capacity", "carry", "none", "item",
 * "kept"); PROFIT: 1 with *VALUE while its script has minimumprofit; LOAD: its encumbrance with the capacity in
 * *CAPACITY; HERE: 1 while it is loaded and alive (OpenMW closes the window when its reference goes,
 * companionwindow.cpp 218-221).
 * BODY-SEARCH-NOT-ACTOR-RECORD-70 (v0.0.71): a dead actor's body is searched through ITEMS and MOVE too (aw_inventory.h
 * aw_body_open, from aw_corpse.c): its things are what its actor record holds at its death, the store its scripts'
 * AddItem and RemoveItem, the barter and the share change (OpenMW 0.51 mwclass/npc.cpp 846-855 getContainerStore, the
 * store mwscript/containerextensions.cpp 158 and 271 change and mwgui/container.cpp 163-175 shows a dead actor's from),
 * never a copy of its game-data list. A body's move is never theft and keeps no profit (the script host's MOVE changes
 * the profit only while HERE); the first ITEMS of a dead actor also moves onto its record what a save of v0.0.70 or
 * before kept of its body on the world change list (aw_actorstate.h AW_ActorBodyMerge). A dead actor ITEMS has no
 * record for (-1) shows its data's list as a container does.
 * CORPSE-DISPOSE-MISSING-65 (v0.0.76): DISPOSABLE: 1 when the dead actor REFERENCE's body may be disposed of, 0 when it
 * must stay (its record is Persistent: the original shows no Dispose of Corpse there) or is no dead actor here;
 * DISPOSE: its body goes for good, as OpenMW 0.51 mwworld/worldimp.cpp deleteObject (its row dead and cleared, saved;
 * its death, death count and OnDeath untouched): 1 gone, -1 refused (Persistent: the game's sDisposeCorpseFail), 0 no
 * dead actor here. NULL in the fixtures: no Dispose of Corpse is offered. */
typedef struct {
    int (*items)(unsigned reference,aw_cstrip_entry_t *out,int max);
    int (*move)(unsigned reference,const char *id,int count,int put,const char **why);
    int (*profit)(unsigned reference,int *value);
    float (*load)(unsigned reference,float *capacity);
    int (*here)(unsigned reference);
    int (*disposable)(unsigned reference);
    int (*dispose)(unsigned reference);
} aw_cstrip_share_t;
extern aw_cstrip_share_t aw_cstrip_share;
/* Open the share on companion REFERENCE, NAME its title: now (1 opened; the talk of a companion with no greeting,
 * dialogue.cpp 495-503), or once the talk window has gone (its Companion Share entry: the strip opens on the next frame
 * in play, the conversation having ended; the original goes back to the conversation when the share closes). */
int AW_CStripShareOpen(unsigned reference,const char *name);
void AW_CStripShareLater(unsigned reference,const char *name);
/* 1 while the open strip is a share (the native test) */
int AW_CStripShareActive(void);
/* aw_cstrip.c: the strip in the game (keys before the bindings, drawn over the view, the mouse while open), reached
 * through the hooks AW_CStripInit sets (quakedef.h). */
int AW_CStripActive(void);
/* The open strip's two lists (NULL while closed): the native tests read the names and counts */
const aw_cstrip_list_t *AW_CStripList(void);
/* CORPSE-DISPOSE-MISSING-65: a body's Dispose of Corpse key (X; the key line names it through the controls' names, and
 * dbg npcloot ... dispose presses it) */
#define AW_CSTRIP_DISPOSE_KEY 'x'
int AW_CStripKey(int key);
void AW_CStripDraw(void);
int AW_CStripMouse(int dx,int dy);
/* CONTAINER-STRIP-REDRAW-COST-59: frames left that copy the whole screen out (a change sets a few; 0 = only the view) */
int AW_CStripDirty(void);
#endif
