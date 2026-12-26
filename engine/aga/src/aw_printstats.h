/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg printstats and dbg printinventory (DBG-PRINT-INVENTORY-STATS-77; docs/AMIWIND_CONSOLE_COMMANDS.md): the whole
 * character and the whole inventory, printed in sections, and the same facts as key lines (KEY=VALUE, one fact each, the
 * section as the key's prefix: stats.skills.alchemy.base=5) into the log, so a save and its load can be compared line
 * by line (SAVE-STATE-PARITY-73: tests/macros/mechanics/saves/print_round_trip.awdbg).
 *
 * The words of both: alone the print (the readable lines on the console, the key lines into DEBUG.TXT); keys (the key
 * lines on the console too, for a remote console's log); mark (the print, and its key lines kept in memory); compare
 * (the key lines taken again and compared with the mark: each difference, then one verdict line); clear (the mark
 * given back). Nothing is kept between commands but a mark, which is a debug snapshot, not game state: a load and a
 * New Game keep it, so a compare after a load is against the game before it.
 *
 * The rules here are pure (aw_printstats_rules.c, host-tested: tests/aga_printstats_test.c); aw_printstats.c reads the
 * game and is the engine glue. */
#ifndef AW_PRINTSTATS_H
#define AW_PRINTSTATS_H

#define AW_PRINT_KEY 96              /* a key's part (section, record, field), its end included */
#define AW_PRINT_LINE 256            /* one key line, its end included */
#define AW_PRINT_MARK_BYTES 262144L  /* the key lines one print may collect (a mark, a compare) */
#define AW_PRINT_LEFT_OUT (-1.0f)    /* AW_PrintTolerance: the key is not compared (a save and a load change it) */

/* TEXT as a key word into OUT (SIZE bytes): its letters in lower case and its digits, every other run of characters
 * one '_', none at either end; "none" when nothing is left. */
void AW_PrintKeyWord(const char *text,char *out,int size);
/* A rule line of WIDTH characters (at least 8, at most SIZE - 1) into OUT: '=' when HEAVY (the print's opening and
 * closing lines, and the header's end), else '-'; HEADING (NULL: none) after two of them, a space either side:
 * "-- KNOWN SPELLS ---------". The console's own characters only (the console fonts draw printable ASCII). */
void AW_PrintRule(char *out,int size,int width,int heavy,const char *heading);
/* How KEY (a key line's key, its section prefix included) is compared after a save and its load: 0 exactly,
 * AW_PRINT_LEFT_OUT not at all, else the numbers may differ by up to the value returned. The table is the one the save
 * equivalence check allows (tests/macros/save-equivalence.json): the game hour and the save's name left out, the
 * place within 4 units (16 of the original's) and the view within 2 degrees, fatigue within 5, an active effect's
 * time within 5 seconds, a spell's chance within 2 (it follows fatigue), a power's wait within a quarter of an hour,
 * the breath within 5 s, a lit light's time within 10 s; dbg levitate's own effect (never saved) left out. */
float AW_PrintTolerance(const char *key);
/* 1 when a key line of KEY may be on one side of a compare only: an active effect that ran out between the two
 * prints (LEFT, its time left on the side that has it, at most 5 seconds and not constant). */
int AW_PrintMayEnd(const char *key,float left);

/* The key lines of BUF (BYTES bytes, lines ending in '\n') split in place (each '\n' made the end of its line) into
 * LINES (at most MAX) and sorted by key; how many, -1 when there are more than MAX. */
int AW_PrintIndex(char *buf,long bytes,const char **lines,int max);
/* The value of KEY among the sorted LINES (N of them), NULL when it is not there. */
const char *AW_PrintFind(const char **lines,int n,const char *key);
/* WAS against NOW (both sorted, AW_PrintIndex): every key on both sides is compared by its tolerance; FN is told each
 * difference (KEY, WAS NULL when it is new, NOW NULL when it is gone; the values as printed) and the counts are written
 * into OUT. The number of differences. */
typedef struct {int was,now,same,tolerated,left_out,ended,differ;} aw_print_compare_t;
typedef void (*aw_print_diff_fn)(void *ctx,const char *key,int key_bytes,const char *was,const char *now);
int AW_PrintCompare(const char **was,int nw,const char **now,int nn,aw_print_diff_fn fn,void *ctx,
                    aw_print_compare_t *out);

/* ---- engine glue (aw_printstats.c) ---- */
void AW_PrintStatsInit(void);

#endif
