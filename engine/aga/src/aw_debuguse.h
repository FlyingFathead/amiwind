/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_debuguse.h: the debug-use mark (SAVE-ANCESTRY-75, the second witness): one bit per kind of debug command that
 * stood in for play, set where such a command takes effect, kept by every later save, never cleared by the game.
 *
 * THE SESSION'S WORD: AW_DebugUse(KIND) sets KIND's bit (one OR, no work per frame); New Game empties it
 * (AW_DebugUseReset, from aw_save.c AW_SaveReset and the reset registry); a load makes it the loaded save's
 * (AW_DebugUseLoaded): a marked save stays marked, a save of a build that keeps no mark gives AW_DEBUG_USE_UNKNOWN, never
 * a clean word. The gym's snapshot and its restore leave it as it is (it lives here, not in the save record).
 *
 * IN THE SAVE (aw_save_codec.c, docs/SAVEGAME_PLAN.md "The debug-use mark"): the two last bytes of the 32-byte label
 * (file bytes 98 and 99, u16 little-endian), which no reader of any build reads (a label is at most 29 characters and
 * its end; every reader stops at the end). Every save of this build has AW_DEBUG_USE_KEPT there; a set kind bit also
 * sets AWS4 feature bit 65536 (AW_SAVE_FEATURE_DEBUG_USE), which every older build refuses by name ("the save's
 * feature bits N is out of its range 0..65535", N the whole word) instead of loading the game without its mark.
 *
 * The rules have no engine dependencies (host-tested: tests/aga_debuguse_test.c). Costs one 4-byte word. */
#ifndef AW_DEBUGUSE_H
#define AW_DEBUGUSE_H

/* the kinds, bit numbers of the word (tools/save_ancestry.py DEBUG_USE_BITS names the same) */
#define AW_DEBUG_USE_GYM       0   /* a gym visit: dbg gym and its stations */
#define AW_DEBUG_USE_TELEPORT  1   /* a teleport: dbg tp, tp id, scene, recall, view, the galleries, coc, coe, Position on the player */
#define AW_DEBUG_USE_ITEMS     2   /* items given, taken or used by a command: dbg give, additem, consume, gear */
#define AW_DEBUG_USE_GOD       3   /* god mode: dbg god, tgm, god */
#define AW_DEBUG_USE_NOCLIP    4   /* no-clip or flying: dbg noclip, tcl, fly */
#define AW_DEBUG_USE_STATS     5   /* stats, skills, level or character set: dbg setattr, levelup, quickchar, SetStrength */
#define AW_DEBUG_USE_QUEST     6   /* a quest stage or journal entry set: dbg quest, Journal, SetJournalIndex */
#define AW_DEBUG_USE_WORLD     7   /* the world changed by a command: kill, spawn, unlock, enable, place, weather, cast */
#define AW_DEBUG_USE_TIME      8   /* the time of day set: dbg time, set time, daynight */
#define AW_DEBUG_USE_VANISH    9   /* unseen by everyone: dbg vanish */
#define AW_DEBUG_USE_NAMED     10  /* kinds 0..9 have names; 10..13 are kept and carried, shown as "kind N" */
#define AW_DEBUG_USE_KINDS     0x3fffU   /* bits 0..13: the kinds */
#define AW_DEBUG_USE_UNKNOWN   0x4000U   /* bit 14: the game was loaded from a save that kept no mark: before, unknown */
#define AW_DEBUG_USE_KEPT      0x8000U   /* bit 15: written by a build that keeps the mark (every save of this build) */

/* KIND's bit set in the session's word (a KIND out of 0..13: nothing) */
void AW_DebugUse(int kind);
/* the session's word: its kinds and AW_DEBUG_USE_UNKNOWN (no AW_DEBUG_USE_KEPT: a save adds it) */
unsigned AW_DebugUseWord(void);
/* New Game: the word empty */
void AW_DebugUseReset(void);
/* a load: SAVED is the loaded save's mark as it is in the file (aw_save_codec.c AW_SaveDebugMarks: 0 for a save of a
 * build that keeps none): its kinds and its unknown bit; without AW_DEBUG_USE_KEPT the word is AW_DEBUG_USE_UNKNOWN */
void AW_DebugUseLoaded(unsigned saved);
/* bit BIT's name ("teleport", "unknown history", "kept"; "kind 12" for a kind without a name), and the command family
 * that sets it ("" for bits 10 to 15); "" past bit 15 */
const char *AW_DebugUseName(int bit);
const char *AW_DebugUseFamily(int bit);
/* the mark MARKS (a save's, or the session's word with AW_DEBUG_USE_KEPT) in words into OUT: "unknown (...)" without
 * AW_DEBUG_USE_KEPT, "clean" with no kind and no unknown bit, else the kinds by name, comma separated, and the unknown
 * history after them; the count of kinds set (-1: no mark kept) */
int AW_DebugUseText(unsigned marks,char *out,int capacity);

#endif
