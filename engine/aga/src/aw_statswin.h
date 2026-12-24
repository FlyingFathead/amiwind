/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_STATSWIN_H
#define AW_STATSWIN_H
/* The Stats window (P, aw_stats) and the Magic window placeholder (O, aw_magicmenu):
 * full-screen windows on the inventory's modal (aw_worldui.c AW_WorldUIOpenPanel).
 * docs/INVENTORY.md "Stats and Magic windows", docs/KEYMAPS.md. */
#define AW_STATS_FACTIONS 8
#define AW_STATS_FACTION_LINES 6   /* name and rank; next rank; its two attributes; the skills; the reputation */
#define AW_STATS_ROWS (32+1+AW_STATS_FACTIONS*AW_STATS_FACTION_LINES+2)
/* FACTION-STATS-PAGE-64: one faction the player belongs to, as the stats page lists it (OpenMW statswindow.cpp:
 * the rank's name or Expelled, and the next rank's needs). need[]: the next rank's attribute 1, attribute 2, one
 * favoured skill, a second favoured skill, the faction reputation; attribute[]: the faction's two attributes (0..7). */
typedef struct {
    char name[32],rank[32],next[32];
    short need[5],reputation;
    unsigned char attribute[2],expelled,has_next;
} aw_stats_faction_t;
typedef struct {
    char name[48],race[48],clas[48],birth[48];
    int level,classed;                  /* classed: major/minor from the class */
    int level_progress,level_total;     /* LEVEL-UP-58: raises toward the next level, of iLevelupTotal (0 = no bar) */
    float current[3],maximum[3];        /* health, magicka, fatigue */
    short attributes[8],base[8];        /* current (base + modifiers - damage) and base */
    short skills[27],skill_base[27];    /* modified and base (aw_character.h AW_CHARACTER_SKILL_BASE) */
    unsigned char major[5],minor[5];
    /* FACTION-STATS-PAGE-64: filled by aw_stats_standing when the window opens (standing 0: no rows) */
    int standing,reputation,bounty,factions;
    aw_stats_faction_t faction[AW_STATS_FACTIONS];
} aw_stats_sheet_t;
/* Set by the dialogue window (aw_dialwin.c, which has the factions' rank table): fills the standing fields of S
 * from the player's standing, reading the rank names and needs from disk; called once per opening, never per frame. */
extern int (*aw_stats_standing)(aw_stats_sheet_t *s);
/* The live character sheet; 0 when no character exists (the sheet is then empty). */
int AW_StatsSheet(aw_stats_sheet_t *out);
/* The skill list rows: header (-1 major, -2 minor, -3 misc) or a skill index. */
int AW_StatsRows(const aw_stats_sheet_t *s,int *rows);
void AW_StatsDrawSheet(const aw_stats_sheet_t *s,int top);
/* The Magic window: names under Powers / Spells / Magic Items. Without casting (the hooks below NULL) the
 * race's and birthsign's spells by name, Magic Items empty; with casting (PLAYER-CASTING-59, aw_cast.c fills the
 * hooks) the spells and powers the player knows and (SCROLL-CAST-64) the Cast Once and Cast When Used items carried
 * (power 2, kind 2, index: the item's row in the player's item table): Up/Down (or W/S) move the cursor, Enter or a
 * click selects the spell or item to cast, and the footer names the selection. KIND/INDEX: as aw_cast.c selects it. */
typedef struct {int count;char name[32][48];unsigned char power[32];
                int castable,cursor,selected,kind[32],index[32];} aw_magic_list_t;
extern int (*aw_magic_castables)(aw_magic_list_t *out);   /* fills OUT (castable, selected); the count */
extern void (*aw_magic_select)(int kind,int index);
extern int (*aw_magic_status)(char *out,int size);         /* the footer text; 0 none */
int AW_MagicList(aw_magic_list_t *out);
void AW_MagicDrawList(const aw_magic_list_t *list);
/* Opens a full-screen panel on the inventory's modal (aw_worldui.c); 0 when it cannot open. */
int AW_WorldUIOpenPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void));
/* RC2-SELLUS-NO-TALK-65: the dialogue window's own opener: in play only, never shut by the opening's menu rule */
int AW_WorldUIOpenDialoguePanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void));
/* MAP-MENU-BLOCKED-COURTYARD-65: the same for a window the opening's scripts can switch on (MENU: aw_story.h AW_MENU_*):
 * it opens while the opening restricts the rest once a script enabled it */
int AW_WorldUIOpenMenuPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void),int menu);
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76: a panel at the title, with no game in play (the script browser typed in the title's
 * console): the world windows' keys, pointer and Escape, nothing to pause and no scene to close on; it closes when a
 * game starts, and its close gives the keys to RETURN_TO (key_console or key_menu, the title menu). 0 when a window is
 * open or a game is in play. */
int AW_WorldUIOpenTitlePanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void),
                             int return_to);
/* set after AW_WorldUIOpenPanel: called with the pointer while the left button is held (a scroll bar's drag);
 * cleared on every close */
extern void (*aw_worldui_panel_drag)(int mouse_x,int mouse_y);
void AW_WorldUIClose(void);   /* the open window closed, as Esc does (ALCHEMY-61: aw_inventory alchemy close) */
/* ALCHEMY-NAME-AND-REPEAT-74: the inventory's count box (how many, 1 to MAX: QUESTION, the number, the slider, OK and
 * Cancel) over the open panel; it holds the panel's keys until OK (OK is called with the count) or Cancel / Esc. 0, and
 * nothing opens, without a panel or a callback or when MAX is below 2. AW_WorldUICountBoxOpen: 1 while one is open. */
int AW_WorldUICountBox(const char *question,int max,void (*ok)(int count));
/* BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the same box as the original's count dialog lays it out: LABEL (the game's
 * question, sQuanityMenuMessage02 buying, 01 selling) centred on the first line, ITEM (the thing's name) under it in
 * place of "How many? 1 to N"; 0 as AW_WorldUICountBox, and for an empty LABEL */
int AW_WorldUICountBoxAsk(const char *label,const char *item,int max,void (*ok)(int count));
int AW_WorldUICountBoxOpen(void);
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the same box (laid out as AW_WorldUICountBoxAsk) over the loot window (aw_cstrip.c),
 * opened only while no window of the world UI is: LABEL the game's question (sTake), ITEM the thing's name, 1 to MAX,
 * starting at MAX (the original's count dialog starts at the whole stack); 0 and nothing opens with a window open, no
 * callback, no name or MAX below 2. The strip gives it every key and click while it is open (OverKey: 1 taken, 0 not
 * open; X, Y the strip's pointer; Esc is Cancel), the pointer with the left button's state (OverPointer: the slider
 * follows a hold), and draws it last (OverDraw: 1 drawn); OverCount: its number now, 0 closed; OverClose: it goes with
 * the strip. OK closes it and calls OK with the count. */
int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count));
int AW_WorldUICountBoxOverKey(int key,int x,int y);
void AW_WorldUICountBoxOverPointer(int x,int y,int held);
int AW_WorldUICountBoxOverDraw(void);
int AW_WorldUICountBoxOverCount(void);
void AW_WorldUICountBoxOverClose(void);
/* A list row's picture, 16 x 16 at X, Y, as the inventory's rows draw theirs (the picture table's, a made item's base
 * item's; the inventory's row slot SLOT, 0 to 5, shared: the inventory is shut while another window draws them); the
 * empty frame when the table has none. 1 when a picture was drawn. */
int AW_WorldUIRowPicture(int slot,const char *id,int x,int y);
void AW_StatsOpen(void);
void AW_MagicMenuOpen(void);
void AW_StatsWindowInit(void);
const char *AW_StatsAttributeName(int i);
const char *AW_StatsSkillName(int i);
#endif
