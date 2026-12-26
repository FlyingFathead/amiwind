/* SPDX-License-Identifier: GPL-2.0-or-later
 * The console-font list box (v0.0.57, TP-PICKER-57): a box on top of the game with a title, a search field that
 * filters the rows as you type, Up/Down/PgUp/PgDn/Home/End, Enter and the mouse. One component for every debug
 * picker: dbg tp (the settlements, aw_tpplaces.c) first, dbg weapon and dbg gear next (WEAPONS-57).
 *
 * The rules (aw_listbox_rules.c) have no engine dependencies and are host-tested (tests/aga_listbox_test.c);
 * aw_listbox.c shows the box on the world windows' modal (aw_worldui.c AW_WorldUIOpenPanel: the pause, Escape,
 * F10 and the close on a scene change come with it). The rows stay with the caller: the box asks for a row's
 * label when it draws or filters, and keeps only the list of shown row numbers while it is open.
 */
#ifndef AW_LISTBOX_H
#define AW_LISTBOX_H
#include <stdio.h>

#define AW_LISTBOX_SEARCH 24

/* abstract keys (aw_listbox.c maps the engine's) */
enum {AW_LBKEY_UP=1,AW_LBKEY_DOWN,AW_LBKEY_PAGEUP,AW_LBKEY_PAGEDOWN,AW_LBKEY_HOME,AW_LBKEY_END,
      AW_LBKEY_BACKSPACE,AW_LBKEY_CHOOSE,AW_LBKEY_CLOSE,AW_LBKEY_LEFT,AW_LBKEY_RIGHT,
      AW_LBKEY_FILTER_PREV,AW_LBKEY_FILTER_NEXT};   /* the filter row (GYM-MENU-SPAR-PICKER-75): Shift+Left/Right */
/* what a key did */
enum {AW_LB_NONE=0,AW_LB_CHOSEN=1,AW_LB_CLOSED=2};

typedef const char *(*aw_listbox_label_t)(void *ctx,int row);

/* TP-MENU-CATEGORY-FILTER-66: a row's category (1..categories-1; category 0 is "All", every row) */
typedef int (*aw_listbox_category_t)(void *ctx,int row);
#define AW_LISTBOX_CATEGORIES 6

typedef struct {
    int count;                      /* the caller's rows */
    aw_listbox_label_t label;
    void *ctx;
    int *shown,shown_count;         /* the rows the search keeps, in the caller's order (caller's buffer, count ints) */
    int selection,top,visible;      /* selection and top index into shown; visible rows on screen */
    char search[AW_LISTBOX_SEARCH+1];
    aw_listbox_category_t category; /* NULL: no category row */
    int categories,chosen;          /* buttons (All included) and the chosen one (0 = All) */
    aw_listbox_category_t filter;   /* GYM-MENU-SPAR-PICKER-75, NULL: no filter row; a row's filter value (1..filters) */
    int filters,filtered;           /* the filter buttons (no "All" among them) and the one on (0 = none: every row) */
} aw_listbox_t;
#define AW_LISTBOX_FILTERS 4

void AW_ListBoxReset(aw_listbox_t *b,int count,aw_listbox_label_t label,void *ctx,int *shown,int visible);
/* The category buttons (TP-MENU-CATEGORY-FILTER-66): COUNT buttons (All first), CATEGORY gives each row's; the
 * search filters within the chosen one. AW_ListBoxChoose picks button N (0 = All) and filters again. A row whose
 * category is COUNT or more belongs to no button and is never shown (DBG-TP-ALL-NAMED-PLACES-68). */
void AW_ListBoxCategories(aw_listbox_t *b,aw_listbox_category_t category,int count);
void AW_ListBoxChoose(aw_listbox_t *b,int n);
/* The filter row (GYM-MENU-SPAR-PICKER-75: dbg spawn's Hostile / Not hostile): COUNT buttons, none on at first; FILTER
 * gives each row's value (1..COUNT; anything else, as 0 "not known", is in no button). It combines with the category and
 * the search: a row is shown when all three keep it, so NPCs + Hostile shows the hostile people. FILTER is asked only
 * while a button is on. AW_ListBoxFilterChoose turns button N (1..COUNT) on, or off when it is the one on (0: off). */
void AW_ListBoxFilters(aw_listbox_t *b,aw_listbox_category_t filter,int count);
void AW_ListBoxFilterChoose(aw_listbox_t *b,int n);
/* 1 when LABEL holds SEARCH, letters and digits only, case ignored ("aldruhn" finds "Ald-ruhn"); "" holds all. */
int AW_ListBoxMatches(const char *label,const char *search);
/* 1 when LABEL names TEXT (DBG-TP-EXPANSION-ARRIVALS-66): the label without its trailing " (...)" parts (" (interior)",
 * " (Tribunal)") has exactly TEXT's letters and digits, case ignored; TEXT without a letter or digit names nothing. */
int AW_ListBoxNames(const char *label,const char *text);
/* 1 when LABEL's name after its land names TEXT (DBG-TP-ALL-NAMED-PLACES-68): the part after the label's first comma,
 * as AW_ListBoxNames names it ("Solstheim, Castle Karstaag (Bloodmoon)" and "castle karstaag"); 0 without a comma. */
int AW_ListBoxNamesAfterLand(const char *label,const char *text);
void AW_ListBoxFilter(aw_listbox_t *b);
/* A printable character (32..126) into the search field; 1 when used. */
int AW_ListBoxType(aw_listbox_t *b,int c);
/* An AW_LBKEY_* key; AW_LB_CHOSEN only with a row selected. */
int AW_ListBoxKey(aw_listbox_t *b,int key);
/* A click on visible line LINE (0 = the top row on screen): selects it; AW_LB_CHOSEN when it is a row. */
int AW_ListBoxClick(aw_listbox_t *b,int line);
void AW_ListBoxScroll(aw_listbox_t *b,int top);
void AW_ListBoxSetVisible(aw_listbox_t *b,int visible);
/* The caller's row under the selection; -1 when nothing is shown. */
int AW_ListBoxSelected(const aw_listbox_t *b);
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76 (the script browser, aw_scriptmenu.c): the search field set to TEXT as if typed (NULL
 * or "": empty) and the rows filtered again; the caller's ROW selected and scrolled into view when it is shown (1) */
void AW_ListBoxSearch(aw_listbox_t *b,const char *text);
int AW_ListBoxSelectRow(aw_listbox_t *b,int row);
/* the box's place across the screen (aw_listbox.c draws it there): every box at x 24, 272 wide, as since v0.0.57; a
 * WIDE box (the script browser's titles and their rung numbers: 34 characters a row in the console font) at x 4, 312
 * wide */
#define AW_LISTBOX_X 24
#define AW_LISTBOX_W 272
#define AW_LISTBOX_WIDE_X 4
#define AW_LISTBOX_WIDE_W 312
void AW_ListBoxFrame(int wide,int *x,int *w);

/* The game (aw_listbox.c): open the one box (0 when another is open, the world windows are not allowed now, or
 * there is no memory); CHOSEN runs with the caller's row before the box closes, CLOSED on every close. */
typedef struct {
    const char *title;
    int count;
    aw_listbox_label_t label;
    void *ctx;
    void (*chosen)(void *ctx,int row);
    void (*closed)(void *ctx);
    /* optional category buttons (zero: none): their labels, All first, and each row's category */
    const char *const *category_names;
    int categories;
    aw_listbox_category_t category;
    /* optional, DBG-SPAWN-MENU-67 (NULL: none): DETAIL a line about the selected row, over the footer; a switch row
     * under it, CHECK its words and *CHECKED its state, turned by Space or a click on it (a filter typed in the search
     * holds letters and digits only, so Space is free) */
    aw_listbox_label_t detail;
    const char *check;
    int *checked;
    /* optional, GEAR-DURABILITY-REPAIR-PLAY-73 (0: the box closes after a choice): STAYS 1 keeps it open after a choice,
     * one choice per click or Enter (the original's repair window stays open between tries); CHOSEN may change the
     * caller's rows and tells the box their count with AW_ListBoxRows; the title and the detail line are read anew at
     * every draw */
    int stays;
    /* optional, DBG-SET-ATTRIBUTES-73 (NULL: none): STEP changes a row's value by DELTA (-1 or +1) in place, the box
     * staying open: Left and Right on the selected row, or a click on the triangle drawn at either end of every row (a
     * box with STEP has no category buttons: Left and Right are the row's) */
    void (*step)(void *ctx,int row,int delta);
    /* optional, DBG-FACETRACK-73 (NULL: none): a setting row under the switch row, SETTING its words now, stepped by
     * SETTING_STEP (-1 or +1). A box with it has a bottom row the keys can reach: Tab (list, switch row, setting row,
     * list) or Down past the last row; there Left/Right step the setting (the category buttons keep them in the list),
     * Up goes back; Space turns the switch anywhere; Enter chooses the selected row. HELP: the footer while the keys are
     * on the bottom rows (NULL: the default footer). */
    const char *(*setting)(void *ctx);
    void (*setting_step)(void *ctx,int delta);
    const char *help;
    /* optional, GYM-MENU-SPAR-PICKER-75 (zero: none): a second row of buttons under the category buttons, FILTERS of
     * them named FILTER_NAMES, none on at first; a click on one or Shift+Left/Right turns one on, a click on the one on
     * turns it off (AW_ListBoxFilters above) */
    const char *const *filter_names;
    int filters;
    aw_listbox_category_t filter;
    /* optional, DBG-SCRIPT-MENU-PLAYTHROUGH-76 (zero / NULL: none; every box before it sets none, so it opens and draws
     * as it did): WIDE the wide box (AW_LISTBOX_WIDE_X); ANYWHERE also at the title, with no game in play (the
     * world windows' title panel, aw_worldui.c AW_WorldUIOpenTitlePanel: drawn over the title's background, the keys
     * given back to the console or the title menu on close); NO_SEARCH no search field (a box of a few choices: typed
     * letters do nothing); USABLE a row it says no to is drawn dim and Enter or a click on it does nothing; SEARCH the
     * search the box opens with, START_CATEGORY its category button (0 All), START_ROW the caller's row it opens on,
     * plus one (0: the first shown) */
    int wide,anywhere,no_search;
    int (*usable)(void *ctx,int row);
    const char *search;
    int start_category,start_row;
} aw_listbox_spec_t;
int AW_ListBoxOpen(const aw_listbox_spec_t *spec);
int AW_ListBoxActive(void);
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76: the open box's search into SEARCH (SIZE bytes) and its category button (0 All); -1
 * when no box is open (the script browser opens again as it was, after its confirmation's Back) */
int AW_ListBoxActiveSearch(char *search,int size);
/* REPAIR-ALL-WORD-75: the open box's selected row (the caller's row), -1 when no box is open or no row is shown; read by
 * dbg inventory repair (aw_repairall.c), which presses the box's own keys and checks each press here */
int AW_ListBoxActiveSelected(void);
/* the open box's rows are now COUNT (at most the count it opened with; 0: the box closes after the choice that said so);
 * the search kept, the same row selected while it is still shown */
void AW_ListBoxRows(int count);

/* The settlements table (tools/tp_places_lut.py, id1/tp-places.lut), big-endian: header 16 bytes "AWTP",
 * u16 version, u16 row bytes, u32 rows, u32 0. Version 2 (TP-MENU-INTERIORS-63), rows x 96: name[64] (Latin-1,
 * NUL-padded), i32 x, y, z (original global units: the arrival point), u8 flags (AW_TP_*), u8 named cells, u16 0,
 * map[16] (a room row's map name). Version 1 (an older disk), rows x 48: name[32], the same 16 bytes, no map.
 * Sorted by name. */
#define AW_TP_HEADER 16
#define AW_TP_ROW 48         /* version 1 */
#define AW_TP_ROW2 96        /* version 2 */
#define AW_TP_NAME1 32
#define AW_TP_NAME 64
#define AW_TP_MAP 16
#define AW_TP_HAS_Z 1        /* z is the arrival height (else: the floor at or below the point) */
#define AW_TP_DOOR 2         /* the arrival of a door into the place (on the street) */
#define AW_TP_COC 4          /* the game's own CocMarkerHeading */
#define AW_TP_ROOM 8         /* a converted room: map is its room map, entered through dbg tp <map> */
/* Version 3 (DBG-TP-TO-NPC-66), rows x 128: the version 2 row, then id[32] (a being's record id). */
#define AW_TP_ROW3 128
#define AW_TP_ID 32
#define AW_TP_BEING 16       /* a person or creature: id is its record; map its room map ("" outdoors: x y z global) */
#define AW_TP_NEAREST 32     /* a common kind: map names its placements file tpk/<map>.tpk; the nearest one */
#define AW_TP_MAPROW 256     /* no row of the id table: the loaded map's own placement (AW_TpMapRow); the engine's
                              * own row flag, never in a table file (whose u8 flags hold the bits up to 128) */
/* DBG-TP-ALL-NAMED-PLACES-68: every named place of the selected masters is a row. */
#define AW_TP_ABSENT 64      /* the image holds none of the place's cells: not shown in the box; typed, it is refused
                              * as not in this build yet and nothing moves */
#define AW_TP_REGION 128     /* a region by its own name: the arrival of its main named place */
/* the list's categories (the buttons All / Exteriors / Interiors / Beings); a row of AW_TP_CAT_UNBUILT (an
 * AW_TP_ABSENT row) is of no button and never shown (AW_ListBoxFilter) */
enum {AW_TP_CAT_ALL=0,AW_TP_CAT_EXTERIOR,AW_TP_CAT_INTERIOR,AW_TP_CAT_BEING,AW_TP_CATS};
#define AW_TP_CAT_UNBUILT AW_TP_CATS
int AW_TpPlacesCategory(int flags);
/* reference, kind, layer: a row of the id table (AWTI below; 0 for the other tables' rows) */
typedef struct {char name[AW_TP_NAME];char map[AW_TP_MAP];char id[AW_TP_ID];long x,y,z;int flags,cells;
                unsigned long reference;int kind,layer;} aw_tp_place_t;
/* A common kind's placements file (tools/tp_places_lut.py, id1/tpk/<name>.tpk), big-endian: "AWTK", u16 1, u16 64,
 * u32 rows, u32 0; rows x 64: id[32], map[16] (a room map, "" outdoors), i32 x, y, z, u32 0. */
#define AW_TPK_HEADER 16
#define AW_TPK_ROW 64
/* The names list (tools/tp_places_lut.py, id1/tp-names.lut): what the box holds while open, row for row the same as
 * tp-places.lut. Big-endian: "AWTN", u16 1, u16 0, u32 rows, u32 name bytes; then per row u8 category (AW_TP_CAT_*),
 * u8 length (at most 63), the label (Latin-1, no NUL). Held as ONE block allocated at open and freed at close: the
 * labels and a u32 offset per row, or (low memory, WHOLE 0) only the offsets, the labels read from FILE in 4 KB
 * chunks into the struct's own buffer. A row's details (position, map, id) are read from tp-places.lut on choose. */
#define AW_TPN_HEADER 16
#define AW_TPN_CHUNK 4096
typedef struct {
    unsigned char *block;          /* the one allocation */
    const unsigned char *names;    /* the labels, whole; NULL when paged */
    unsigned long *at;             /* offset of each row from the first row, rows entries */
    long rows,bytes,base;
    FILE *file;                    /* paged: the open names file (the caller's; never closed here) */
    unsigned char chunk[AW_TPN_CHUNK];
    long chunk_at,chunk_len;
} aw_tp_names_t;
/* Rows, or -1 (a bad file, no memory); BASE is the file position of the header in F (read from there). */
long AW_TpNamesOpen(aw_tp_names_t *n,FILE *f,long base,long size,int whole);
/* Row I's label into LABEL (NUL-ended) and its category; 0 when it cannot be read. */
int AW_TpNamesGet(aw_tp_names_t *n,long i,char *label,int size,int *category);
void AW_TpNamesClose(aw_tp_names_t *n);
/* The bytes the open list holds (the block). */
long AW_TpNamesHeld(const aw_tp_names_t *n);
/* A typed name (dbg tp TEXT, DBG-TP-EXPANSION-ARRIVALS-66): the row of the names list (F at BASE, SIZE bytes) the box
 * would take for TEXT: the first row that names it (AW_ListBoxNames), else the one outdoor row whose name after its
 * land names it ("Castle Karstaag" for "Solstheim, Castle Karstaag", AW_ListBoxNamesAfterLand; several such rows:
 * none of them), else the only row that holds it (AW_ListBoxMatches). -1 when no row holds it (or the file is bad); -2
 * when several hold it and none names it: *MATCHES gets how many, LIST the first labels with "; " between them, as
 * many as fit. Read row by row, nothing allocated. */
long AW_TpNamesFind(FILE *f,long base,long size,const char *text,long *matches,char *list,int list_size);
long AW_TpKindRows(const unsigned char *data,long size);
void AW_TpKindRow(const unsigned char *data,long i,aw_tp_place_t *p);
/* rows of a table of SIZE bytes (header checked, size exact); -1 when it is no AWTP1/AWTP2/AWTP3 table */
long AW_TpPlacesRows(const unsigned char *data,long size);
/* row I of a checked table into P (the name and the map always end in a NUL) */
void AW_TpPlacesRow(const unsigned char *data,long i,aw_tp_place_t *p);
/* the console line that takes you there: "aw_teleport X Y [Z]\n" (the coordinate path), for a room row
 * "dbg tp <map>\n" (the room path, at its door's arrival); length or -1 */
int AW_TpPlacesCommand(const aw_tp_place_t *p,char *out,int size);
/* DBG-TP-LORDVIVEC-69: the being row of record id ID (case ignored) in the settlements table (F at BASE, SIZE bytes,
 * version 3): flag AW_TP_BEING and never a common kind's row (AW_TP_NEAREST). Read row by row into one row's bytes,
 * nothing allocated; the first such row (the builder lets a named place point only at an id one row holds). The row
 * number with P filled, or -1 when no row is that being (or the table is bad or older than version 3). */
long AW_TpPlacesBeingRow(FILE *f,long base,long size,const char *id,aw_tp_place_t *p);

/* dbg tp with no argument (aw_tpplaces.c): the settlements box from id1/tp-places.lut, read when it opens and
 * freed when it closes; 0 when the table is not on this disk (the caller then opens the scene picker, as before). */
int AW_TpPlacesOpen(void);
/* dbg tp TEXT for a name no other form takes (aw_tpplaces.c, DBG-TP-EXPANSION-ARRIVALS-66): the row of the list TEXT
 * names, chosen as in the box (AW_TpNamesFind); several rows: their count and first names, nothing moved. 1 when the
 * list took TEXT, 0 when no row holds it or the list is not on this disk. */
int AW_TpPlacesFind(const char *text);

/* A free spot beside a being (aw_listbox_rules.c, host-tested): candidate I (0..AW_TP_SPOTS-1) around CENTRE at
 * rings of RADIUS, RADIUS+24, RADIUS+48, 16 directions, the direction from FROM first; OUT gets the point. */
#define AW_TP_SPOTS 48
void AW_TpSpotCandidate(const float *centre,const float *from,float radius,int i,float *out);
/* The first candidate FREE_AT accepts (it tests the player's hull there and gives the standing point in OUT):
 * its number + 1, or 0 when none is free. */
int AW_TpPickSpot(const float *centre,const float *from,float radius,
                  int (*free_at)(void *ctx,const float *point,float *out),void *ctx,float *out);
/* The yaw (degrees, 0..360) from FROM looking at TO */
float AW_TpFacingYaw(const float *from,const float *to);
/* TP-BEING-TRIBUNAL-FALLS-THROUGH-67: a being row's point is where the being stands (its feet: the original's placed
 * position, in the room's units); a room arrival is the player's origin, the standing box's bottom (BOX_BOTTOM, the
 * player's mins z) a quarter unit above that floor, as every door's arrival into a room (tools/town_interiors.py FEET
 * 16.875 = 16.625 + .25). OUT gets that arrival. */
void AW_TpBeingArrival(const float *feet,float box_bottom,float *out);
/* dbg tp's being arrival (aw_tpplaces.c): a chosen Beings row; on arrival in its scene the player is put on a free
 * spot beside the being, facing it (called from aw_scene.c AW_SceneSpawn and by aw_tp_being_arrive); a being that has
 * not joined the scene yet is looked for each frame for a few seconds (aw_tp_being_tick, DBG-TP-BEING-RESIDENT-NOT-FOUND-69). */
void AW_TpBeingGo(const aw_tp_place_t *p);
/* dbg tp NAME for a named place that is a being (teleport-names.txt map "being", its label the record id;
 * DBG-TP-LORDVIVEC-69): that being's row of this disk's table taken as the list's Beings row is (AW_TpBeingGo).
 * 1 when the row was found and taken; 0 when the table holds no such row (nothing moved, nothing said). */
int AW_TpBeingByIdGo(const char *id);
void AW_TpBeingArrive(void);
void AW_TpPlacesInit(void);

/* dbg tp id (DBG-TP-TARGET-SCRIPT-73). The id table (tools/tp_places_lut.py id_table, id1/tp-ids.lut), big-endian:
 * header 24 bytes "AWTI", u16 1, u16 0, u32 ids, u32 placements, u32 maps, u32 0; the ids x 40, sorted by the record
 * id with A-Z folded: id[32] (NUL-padded), u32 its first placement, u32 its placements; the maps x 16 (map 0 is "":
 * outdoors); the placements x 20: u16 map, u8 kind (AW_TPI_*), u8 layer (0 base game, 1 Tribunal, 2 Bloodmoon, 3
 * another), i32 x, y, z (a room's units in a room, the original's global units outdoors), u32 the reference's stable id
 * (tools/ref_identity.py: the key of the change list, the focus table and the debug HUD's source ref). */
#define AW_TPI_HEADER 24
#define AW_TPI_ID_ROW 40
#define AW_TPI_MAP_ROW 16
#define AW_TPI_PLACE_ROW 20
enum {AW_TPI_NONE,AW_TPI_PERSON,AW_TPI_CREATURE,AW_TPI_CONTAINER,AW_TPI_DOOR,AW_TPI_ACTIVATOR,AW_TPI_LIGHT,AW_TPI_ITEM,
      AW_TPI_LEVELLED,AW_TPI_KINDS};
/* the table's ids, placements and maps (*IDS, *PLACES, *MAPS; any may be NULL), 0 when F at BASE (SIZE bytes) is no
 * AWTI table or its sizes do not add up */
int AW_TpIdsOpen(FILE *f,long base,long size,long *ids,long *places,long *maps);
/* the id row of record id ID (A-Z folded, every other byte as it is): its first placement and its count, by a
 * binary search reading one id row a step, and the id as the table writes it into FOUND (AW_TP_ID bytes; NULL: not
 * asked); -1 when no row holds it (or the file is bad) */
long AW_TpIdsFind(FILE *f,long base,long size,const char *id,long *count,char *found);
/* placement N of the table into P: name and id ID (the id as the table writes it), map, x y z, reference, kind, layer; flags
 * AW_TP_HAS_Z, AW_TP_ROOM with a map, AW_TP_BEING for a person or creature. 0 when it cannot be read. */
int AW_TpIdsPlace(FILE *f,long base,long size,long n,const char *id,aw_tp_place_t *p);
/* DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74 (aw_mwhost.c AW_MwscriptSpawn's refusal): where record ID stands by the table:
 * the kind of its first placement (AW_TPI_*), its placements, how many of the first AW_TPI_WHERE_ROWS are in rooms and
 * the first room's map (MAP, AW_TP_MAP bytes, "" none). 0 when the table does not hold it or cannot be read. The id
 * row's binary search and one placement row read each, read only. */
#define AW_TPI_WHERE_ROWS 64
int AW_TpIdsWhere(FILE *f,long base,long size,const char *id,int *kind,long *places,long *rooms,char *map);
/* dbg tp id's words (the ones after the command): the id (its words up to the first copy number or option word,
 * one space between them; a quoted word is one word), the copy N (0 none) and the options (AW_TPID_*). 0 when there is
 * no id, a second number, or a word after them that is no option. */
#define AW_TPID_GOD 1
#define AW_TPID_VANISH 2
#define AW_TPID_PHOTO 4
#define AW_TPID_USE 8
int AW_TpIdArgs(int argc,char **argv,char *id,int size,long *copy,int *options);
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: dbg tp id ref <reference> [god] [vanish] [photo] [use]: the word ref, the
 * reference (its stable id or the merged master's number, as dbg goto ref takes it: 1 to 2^24 - 1, at most 8 digits)
 * and the options (AW_TPID_*). 0 when the first word is not ref, the reference is no such number, or a word after it is
 * no option. */
int AW_TpIdRefArgs(int argc,char **argv,unsigned long *reference,int *options);
/* the label of a model the map places, from its CHIM index name ("f/flora_tree_bm_07@s1", "f/flora_tree_ac_01@s1
 * #collision_only"): its last path part up to its first '@', '#' or '.', into OUT (SIZE bytes; "" when none) */
void AW_TpModelStem(const char *name,char *out,int size);
/* the layer of a reference as the id table writes it (0 base game, 1 Tribunal, 2 Bloodmoon, 3 another), by its stable
 * id (master index x 2^20 + number; the merged master's number, x 2^22, taken to it) */
int AW_TpRefLayer(unsigned long reference);
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76 (aw_tpplaces.c): REFERENCE (either numbering) among the loaded map's own
 * placements, for the reference the id table has no row of: a live person or creature of the scene with it, else the
 * map's CHIM placement of it (aw_inspect.h aw_chim_place_find: a static, a tree, a rock, a wall, which the table leaves
 * out). ROW as the id table writes one (AW_TpIdsPlace): its record id (an actor's) or its model's name (AW_TpModelStem)
 * as id and name, its room map and the room's units, or "" and the original's global units outdoors, its kind (a
 * placement's: none), its layer by the reference, flag AW_TP_MAPROW. WORDS (SIZE bytes) say what was found and read,
 * or, when nothing is (0), what was looked through ("nor of the map in play ..."). Read only when a command asks. */
int AW_TpMapRow(unsigned long reference,aw_tp_place_t *row,char *words,int size);
/* the drawn box of the loaded map's own CHIM placement of REFERENCE, in the running map's units (a room's: every piece of
 * it): LO, HI; 0 none */
int AW_TpMapBox(unsigned long reference,float *lo,float *hi);
/* The view pitch (degrees, positive looks down, as Quake's view angles; within the player's look range, -89..89,
 * aw_look.h) from EYE to AT. */
float AW_TpPitch(const float *eye,const float *at);
/* How far EYE is from a thing at CENTRE (its point plus half its height) whose sides stand HALF_WIDTH from its centre
 * line: the flat distance less the half width (never below 0) with the height between them. */
float AW_TpReach(const float *eye,const float *centre,float half_width);
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74 (dbg tp id, dbg interact): an object's box, CENTRE and its three half axes
 * AXIS[k] (each a direction times its half extent: an oriented box as the use key's focus holds one, aw_inventory.c
 * focus_board_axis, or an upright measured one, AW_BoxFromBounds), seen from EYE. *AIM is the point the view is put on:
 * the point of the box nearest the eye, kept AW_BOX_AIM_DEPTH in from each face; on an axis no deeper than that it
 * stays at the middle, so a small object is aimed at its middle as before. The return is where the line from the eye to
 * that point enters the box (0: the eye inside it): the distance the use key's focus measures against the reach, as
 * placed_target meets a box. A tall stone is so aimed at the eye's height on its near face, and a stump whose placed
 * point lies under the ground near its rim, not at its buried middle. */
#define AW_BOX_AIM_DEPTH 12.0f
float AW_BoxAim(const float *eye,const float *centre,const float axis[3][3],float *aim);
/* the box's upright extent: the half width on the level (the larger of x and y) and the half height (either NULL) */
void AW_BoxExtent(const float axis[3][3],float *half_width,float *half_height);
/* an upright box from its corners LO and HI: CENTRE and the half axes */
void AW_BoxFromBounds(const float *lo,const float *hi,float *centre,float axis[3][3]);
/* the upright box round an oriented one: LO and HI */
void AW_BoxBounds(const float *centre,const float axis[3][3],float *lo,float *hi);
/* `dbg tp id <id> [N] [god|vanish|photo|use]` (aw_tpplaces.c, the command aw_tp_id) */

#endif
