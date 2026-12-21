/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_repairall.h: dbg inventory repair (REPAIR-ALL-WORD-75; docs/FS-UAE-DEVELOPMENT.md "Repairing by script"): every
 * damaged weapon and armour piece the player carries repaired with the repair tools the player carries, as a player
 * does it, through the game's own windows and keys, until each piece is full or no tool has a use left.
 *
 * The original's way, which the word keeps (OpenMW 0.53 apps/openmw/mwgui/repair.cpp, mwmechanics/repair.cpp 20-113; the
 * engine's side: aw_security.c repair_open, repair_chosen): a repair tool used from the inventory opens its repair list
 * (the player's weapons and armour below full); each choice of a row is one try: a use of the tool is spent first, win or
 * lose; the roll 0..99 at or below (0.1 Strength + 0.1 Luck + Armorer) x the fatigue term repairs the larger of 1 and
 * fRepairAmountMult x the tool's quality x the roll points, up to full, and trains Armorer (one use of Armorer_Repair);
 * a failure changes nothing else. A copy used up goes, and the next copy of the same tool goes on in the same list; with
 * none left the list closes. Neither the original nor OpenMW chooses a tool or a row for the player: the word's order is
 * its own, and says so:
 *   the rows: the weapon in hand first, then the other worn pieces (the shield, the armour), then the carried ones, each
 *     in the list's own order; what is fought with is mended before what is carried.
 *   the tools: the lowest quality first, then the one with the fewest uses left (a started copy finished first). The
 *     chance does not depend on the tool; the quality only sets the points of a success, so a low-quality tool restores
 *     fewer points per use, overshoots the full condition less, makes more successful tries out of the same wear (each
 *     one an Armorer use) and keeps the better tools for later.
 * Every key is the player's: the inventory window opened with its own key, the tool's row and its use key
 * (AW_WinKeysRun, AW_WINKEYS_REPAIR: aw_winkeys.h), then in the repair list Home, the Down arrow to the row (each press
 * checked against the list's selection) and Enter; Esc closes the list when the tool is not used up. The word reads,
 * before and after every try, the piece's condition, the tool's copies and uses, the window's try and success counts,
 * the try's roll and chance and Armorer's value and progress, and checks the try against the rule: no box over the list
 * before a key; one try per Enter; the use spent (the copy gone at its last use, the next one full); success exactly
 * when the roll is at or below the chance; a failure changes neither the piece nor Armorer; a success adds the rule's
 * points up to full (the piece's condition read from the inventory, and the list agreeing with it) and Armorer progress
 * (below 100); the list shut once the tool's last copy is used up. Its lines:
 *   inventory: repair: start: N damaged (A in hand, B worn, C carried); tools ID CxU q Q, ...; Armorer S+P
 *   inventory: repair: tool: ID ("NAME") used with the inventory window's own keys (row R of M, All; E); its repair list
 *     took the keys                                                     (aw_winkeys_rules.c, the tool's opening)
 *   inventory: repair: try T: ID WHERE NOW -> NOW'/MAX, TOOL (quality Q) roll R at chance C: repaired (+P of the rule's
 *     X) | failed; uses CxU -> C'xU'[ (a copy used up)]; Armorer S+P -> S'+P'
 *   inventory: repair: done: all full | out of tools: ...; T tries, S repaired, F failed; tools ID CxU -> C'xU', ...;
 *     Armorer S+P -> S'+P'
 *   inventory: repair: REFUSED: ...  not now (no game, a window open, the console or a menu has the keys), or the
 *     inventory window's own refusal of the tool (its line said above). A fight is no reason: OpenMW 0.53's repair window
 *     and rule (mwgui/repair.cpp, mwmechanics/repair.cpp) check for none, and the inventory opens in one
 *   inventory: repair: FAILED: ...   a key that did not do what it should, a try that broke the rule
 * WHERE is "in hand", "worn" or "carried"; P a whole number of points; Armorer's progress the share of the next point.
 *
 * COST: nothing a frame and nothing resident; the word runs only when typed, inside its one console command, its state
 * about 2 KB on the stack, the list of damaged pieces on the heap while it runs (aw_repairall.c: at most 64 rows of
 * about 130 bytes, freed at its end). The rules here have no engine dependencies and are host-tested
 * (tests/aga_repairall_test.c over a stand-in of the inventory and the repair list); aw_repairall.c gives them the game:
 * the inventory window's keys (aw_winkeys.c AW_WinKeysRun, AW_WINKEYS_REPAIR), the repair list (aw_security.c
 * AW_SecurityRepairList*, aw_listbox.c AW_ListBoxActiveSelected) and the keyboard (Key_Event). */
#ifndef AW_REPAIRALL_H
#define AW_REPAIRALL_H

#include "aw_winkeys.h"

#define AW_REPAIRALL_TRIES 2000     /* the most tries of one word (80 sets of prongs; a run past them is the word's fault) */
#define AW_REPAIRALL_KINDS 8        /* the tool kinds one word follows in its end line */
#define AW_REPAIRALL_NAMED 6        /* the pieces named in the end line, the rest counted */

/* where a piece is: the weapon in the right hand, another worn piece, a carried one (the word's order) */
enum {AW_REPAIRALL_IN_HAND=0,AW_REPAIRALL_WORN=1,AW_REPAIRALL_CARRIED=2};

/* a repair tool kind carried: its record id and name, its quality, the copies carried, the uses left of the copy in use
 * and of a full copy */
typedef struct {char id[AW_WINKEYS_ID],name[AW_WINKEYS_NAME];float quality;long copies;int left,uses;} aw_repairall_tool_t;
/* a weapon or armour piece below full, as the repair list lists it: its record id and name, its slot (-1 the kind's
 * plain copies), where it is (AW_REPAIRALL_*), its condition now and full in whole points */
typedef struct {char id[AW_WINKEYS_ID],name[AW_WINKEYS_NAME];int slot,where,now,max;} aw_repairall_piece_t;

/* The game as the word sees it (aw_repairall.c fills it). */
typedef struct {
    void *ctx;
    const char *(*not_now)(void *ctx);             /* why nothing can be repaired now (no game, a window open, the keys
                                                      elsewhere); NULL: it can */
    int (*tool)(void *ctx,int i,aw_repairall_tool_t *out);      /* the I-th repair tool kind carried; 0 past the last
                                                                   (I 0 reads them again) */
    int (*piece)(void *ctx,int i,aw_repairall_piece_t *out);    /* the I-th piece below full, in the list's order; 0 past
                                                                   the last (I 0 reads them again) */
    int (*open)(void *ctx,const char *tool);       /* the tool used from the inventory window with its keys: AW_WINKEYS_*
                                                      (its lines said) */
    int (*list)(void *ctx,char *tool,int size);    /* the open repair list's rows and its tool's id; -1 when none is open */
    int (*row)(void *ctx,int r,aw_repairall_piece_t *out);      /* row R of the open list; 0 for the row that says there
                                                                   is nothing to repair */
    int (*selected)(void *ctx);                    /* the list's selected row, -1 none */
    const char *(*box)(void *ctx);                 /* a box over the list that takes the keys first, NULL none */
    int (*condition)(void *ctx,const char *id,int slot,int max);   /* the piece's condition in whole points of MAX, read
                                                      from the inventory (SLOT -1: the kind's plain copies); -1 when it is
                                                      not carried any more */
    void (*press)(void *ctx,int key);              /* AW_WINKEYS_KEY_HOME, _DOWN, _ENTER, _CLOSE: pressed and let go */
    void (*counts)(void *ctx,unsigned long *tries,unsigned long *repaired);   /* the repair list's tries and successes */
    int (*last)(void *ctx,int *roll,float *chance);/* the last try's roll and chance; 0 none */
    void (*armorer)(void *ctx,int *skill,float *progress);      /* Armorer now and its progress to the next point (0..1);
                                                                   a skill below 0: no character, nothing trains */
    int (*amount)(void *ctx,float quality,int roll);            /* a success's points by the rule (repair.cpp 57-58) */
    void (*say)(void *ctx,const char *line);       /* one line of the word, its line end included */
} aw_repairall_t;

/* dbg inventory repair: AW_WINKEYS_DONE (every piece full, or no tool use left: the end line says which), REFUSED or
 * FAILED, its lines said */
int AW_RepairAll(const aw_repairall_t *r);
/* the word's run in the engine (aw_repairall.c; aw_winkeys.c calls it for aw_winkeys repair) */
int AW_RepairAllRun(void);

#endif
