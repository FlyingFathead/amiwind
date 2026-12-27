/* aw_routenet.h: the validated stretches table and the walk's recovery over it (GOTO-VALIDATED-ROUTE-RECOVERY-77;
 * docs/WAYPOINT_PATHS.md "The validated stretches"). The build writes the table from the route walks that a run
 * validated: where each validated walk's player stood on each leg it walked, kept per exterior cell. A waypoint walk
 * reads it only after it stalls, only the cells round the player, into one block freed when the recovery ends. A
 * missing, older, newer or damaged table is no table: the walk goes on as it does without one.
 *
 * ---- the table id1/route-stretches.lut (big-endian, the Amiga's order; every number unsigned unless it says i16) ----
 * header, AW_VS_HEADER (32) bytes:
 *    0 "AWVS"
 *    4 u16 version AW_VS_VERSION (1)
 *    6 u16 spacing: the least distance on the level between two samples of a stretch, the original's units (64; the
 *      last sample, where the walk's check counted the point reached, may be nearer to the one before it)
 *    8 u32 cells, 12 u32 routes, 16 u32 stretches, 20 u32 pieces, 24 u32 samples (the counts of what follows)
 *   28 u32 FNV-1a (32 bit) of the cell rows and the route rows, as stored
 * cell rows, cells x AW_VS_CELL (16), sorted by cell x, then cell y, no cell twice:
 *    0 i16 cell x, 2 i16 cell y (the original's exterior cell: x from cell x * 8192)
 *    4 u32 at: the cell's first piece, in bytes from the file's start
 *    8 u32 bytes: the cell's pieces with their samples (at least one piece)
 *   12 u32 FNV-1a of those bytes
 *   the cells' pieces follow each other in the rows' order: the first cell's at the end of the route rows, the next
 *   cell's at the end of the one before, the last ending at the file's end
 * route rows, routes x AW_VS_ROUTE (52):
 *    0 name[40]: the route file's stem (tests/macros/waypoints/STEM.awpoint), NUL-padded, 1 to 39 bytes (a waypoint
 *      name: aw_route_rules.h AW_WAYPOINT_NAME, tools/awpoint.py NAME_MAX)
 *   40 u32 the route's points hash: FNV-1a (32 bit) of its canonical point lines, each point's three whole numbers
 *      printed "x y z\n" (decimal, a minus sign when negative, one blank apart: printf "%ld %ld %ld\n" of the values
 *      read, so a file's "+5" or "007" counts as "5" or "7") in the file's order, nothing else (no schema, place,
 *      title, notes, USE or FIND lines); 44 u32 that text's bytes. A walk is the route's when the file it loads hashes
 *      its points to the same two numbers (AW_VSPointLine): a proofread title or note keeps its walks, a moved,
 *      added or dropped point does not
 *   48 u16 its points (at least 2), 50 u16 0
 * pieces, cell by cell: one stretch's samples inside one cell, the piece's head AW_VS_PIECE (16), then its samples:
 *    0 u16 route: its route row
 *    2 u16 from: the point the validated walk left (1 = the route file's first point), 4 u16 to: the point it reached
 *      next (from + 1, or from - 1 when the walk ran the route reversed: AW_VS_REVERSE)
 *    6 u16 stretch: the stretch's number (0 to stretches - 1); its pieces in other cells carry the same number
 *    8 u16 first: the index of the piece's first sample along the stretch (0 = where the walk's own check counted
 *      FROM reached, the same place as the leg before's last sample; on a walk's first leg its first trail place,
 *      past where the session placed the player, which was setup, not walking)
 *   10 u16 count: the piece's samples (at least 1)
 *   12 u16 total: the stretch's samples in all its pieces (first + count at most total)
 *   14 u8 flags: AW_VS_REVERSE (to is from - 1), AW_VS_SWIM (the walk swam a sample of this piece); others 0
 *   15 u8 0
 *   samples, count x AW_VS_SAMPLE (6): i16 x, i16 y from the cell's corner (0 to 8191, the original's units, as the
 *   path grids store theirs), i16 z (the original's units): the walk's trail, in the order he walked it. Z is the
 *   player's origin as the trail holds it (about 76 above the ground he stood on), never a floor's height: it is
 *   compared with the player's origin
 * The file's size is exactly AW_VS_HEADER + cells x AW_VS_CELL + routes x AW_VS_ROUTE + pieces x AW_VS_PIECE +
 * samples x AW_VS_SAMPLE; a stretch's pieces together hold samples 0 to total - 1, each once.
 * ---- */
#ifndef AW_ROUTENET_H
#define AW_ROUTENET_H

#include <stdio.h>

#define AW_VS_MAGIC "AWVS"
#define AW_VS_VERSION 1
#define AW_VS_HEADER 32
#define AW_VS_CELL 16
#define AW_VS_ROUTE 52
#define AW_VS_PIECE 16
#define AW_VS_SAMPLE 6
#define AW_VS_NAME 40                 /* aw_route_rules.h AW_WAYPOINT_NAME */
#define AW_VS_CELL_SIDE 8192          /* an exterior cell's side, the original's units (aw_pathfind.h AW_PG_CELL) */
#define AW_VS_REVERSE 0x01
#define AW_VS_SWIM 0x02
#define AW_VS_FLAGS (AW_VS_REVERSE|AW_VS_SWIM)
/* what the reader takes as sane: more is a damaged table */
#define AW_VS_MAX_CELLS 0x4000ul
#define AW_VS_MAX_ROUTES 0x4000ul
#define AW_VS_MAX_STRETCHES 0x10000ul
#define AW_VS_MAX_SAMPLES 0x100000ul

/* the table as opened: its counts and where each part starts (bytes from the file's start) */
typedef struct {
    long cells,routes,stretches,pieces,samples,spacing;
    long cells_at,routes_at,pieces_at,size;
    unsigned long index_hash;
} aw_vs_file_t;
typedef struct {int cx,cy;long at,bytes;unsigned long hash;} aw_vs_cell_t;
typedef struct {char name[AW_VS_NAME];unsigned long hash;long bytes;int points;} aw_vs_route_t;
/* one piece as read: its samples in global units of the original (cell corner + x, y; z as stored) */
typedef struct {
    int route,from,to,stretch,first,count,total,flags;
    const unsigned char *samples;   /* count x AW_VS_SAMPLE bytes inside the cell's block */
    int cx,cy;
} aw_vs_piece_t;

/* why a table is no table, for the one line the walk prints (AW_VS_OK when it is one) */
enum {AW_VS_OK,AW_VS_MISSING,AW_VS_SHORT,AW_VS_NOT_A_TABLE,AW_VS_OLD,AW_VS_NEWER,AW_VS_COUNTS,AW_VS_SIZE,AW_VS_INDEX,
      AW_VS_ORDER,AW_VS_CELL_BAD,AW_VS_PIECE_BAD,AW_VS_READ};
const char *AW_VSWhy(int why);
#define AW_VS_HASH0 2166136261UL
unsigned long AW_VSHash(unsigned long h,const unsigned char *p,long n);   /* FNV-1a 32, h = AW_VS_HASH0 to start */
/* the points hash of a route row: point AT's canonical line "x y z\n" added to H (AW_VS_HASH0 before the first
 * point), its length to *BYTES (0 before the first); the hash so far */
unsigned long AW_VSPointLine(unsigned long h,const long at[3],long *bytes);
/* the header H (AW_VS_HEADER bytes) of a file of SIZE bytes: AW_VS_OK and *T, or why not (no read) */
int AW_VSHeader(const unsigned char *h,long size,aw_vs_file_t *t);
/* the whole check of the opening: the header, then the cell rows and the route rows read through their hash and
 * their order (read in pieces of a small buffer, nothing kept); BASE: where the table starts in F */
int AW_VSOpen(FILE *f,long base,long size,aw_vs_file_t *t);
/* row K of the cells / of the routes; 0 when it cannot be read or is out of the table */
int AW_VSCellRow(FILE *f,long base,const aw_vs_file_t *t,long k,aw_vs_cell_t *c);
int AW_VSRouteRow(FILE *f,long base,const aw_vs_file_t *t,long k,aw_vs_route_t *r);
/* the row of cell CX,CY by a binary search of the rows: its index, -1 none (or unreadable) */
long AW_VSFindCell(FILE *f,long base,const aw_vs_file_t *t,int cx,int cy,aw_vs_cell_t *c);
/* the cell C's block read into OUT (at least C->bytes): AW_VS_OK when its hash and every piece in it hold */
int AW_VSCellRead(FILE *f,long base,const aw_vs_file_t *t,const aw_vs_cell_t *c,unsigned char *out);
/* the pieces of a block read by AW_VSCellRead, one after another from *AT (0 to start): 1 and *P, 0 at its end */
int AW_VSPieceNext(const unsigned char *block,long bytes,long *at,const aw_vs_file_t *t,int cx,int cy,aw_vs_piece_t *p);
/* 1 when P's two points are points of its route R (read with AW_VSRouteRow): a piece that names a point its route
 * does not have is not a stretch's */
int AW_VSPieceFits(const aw_vs_piece_t *p,const aw_vs_route_t *r);
/* sample I (0 to count - 1) of P in the original's global units */
void AW_VSSample(const aw_vs_piece_t *p,int i,float out[3]);
/* every check of one block's pieces (AW_VSCellRead's): AW_VS_OK or AW_VS_PIECE_BAD */
int AW_VSBlockCheck(const unsigned char *block,long bytes,const aw_vs_file_t *t,int cx,int cy);

/* ---- the recovery's rules (aw_interact.c drives them; tests/aga_routenet_test.c) ----
 * A waypoint walk that would end blocked consults the table round the player. CONSULT: the cells round him are read
 * (AW_VS_READ_MAX bytes at most, his own cell first, then the nearest), and every stretch in them is weighed: its
 * samples on his floor within the radius are its entries, and an entry leads on when a later sample of the same stretch
 * (its exit) lies within AW_VS_EXIT_NEAR of the point owed, or nearer to it than he is. The cost of an entry is the way
 * to it, along the stretch to its exit and from the exit to the point owed (the original's units, the trail's heights);
 * each stretch gives its cheapest entry, and the AW_VS_RANKED cheapest stretches are ranked, ties by stretch then
 * sample. The radius is the ladder's rung (AW_VSRung): 256, 512, 1024, 2048, then 8192; the next rung only when no
 * entry of this one is usable. A stretch tried for this point owed, or an entry near a fighter that still counts after
 * a fight's hold, is not used; why each nearer one lost is kept for the walk's lines. The walk then approaches the
 * entry, joins it (AW_VSJoin), follows the stretch to its exit and hands the point owed back to its own walk and check:
 * the recovery never counts a point. AW_VS_TRIES tries a point owed at most. */
#define AW_VS_TRIES 3
#define AW_VS_RUNGS 5
#define AW_VS_RANKED 8
#define AW_VS_LOST_KEPT 4          /* the nearer entries that lost, kept with their reason for the Consult's lines */
#define AW_VS_FLOOR_DZ 64.0f       /* an entry on the player's floor: its height within this of his origin's ... */
#define AW_VS_FLOOR_SLOPE 0.7f     /* ... and this much more for each unit away on the level (a slope between) */
#define AW_VS_EXIT_NEAR 128.0f     /* an exit this near the point owed leads on, however near he stands to it */
#define AW_VS_READ_MAX 12288L      /* the cells read for one Consult, bytes at most */
#define AW_VS_FOLLOW_MAX 256       /* the samples of one stretch weighed and followed, at most */
#define AW_VS_FIGHT_WAIT 60.0      /* seconds of play a fight holds the recovery at most */
#define AW_VS_FIGHT_CLEAR 1024.0f  /* after the hold: every fighter at least this far (the original's units) ... */
#define AW_VS_FIGHT_NEAR 512.0f    /* ... and no entry or exit used within this of one */
float AW_VSRung(int k);            /* the radius of rung K (0 to AW_VS_RUNGS - 1), the original's units */
/* why an entry was not used (AW_VS_LOST_NONE: it was ranked) */
enum {AW_VS_LOST_NONE,AW_VS_LOST_FLOOR,AW_VS_LOST_NO_EXIT,AW_VS_LOST_TRIED,AW_VS_LOST_FIGHT,AW_VS_LOST_RANK,
      AW_VS_LOST_LONG,AW_VS_LOSTS};
const char *AW_VSLostWords(int lost);
/* one block read for a Consult (AW_VSCellRead's), its cell */
typedef struct {const unsigned char *block;long bytes;int cx,cy;} aw_vs_loaded_t;
/* one sample of a stretch gathered for the weighing (the scratch the caller gives: AW_VS_FOLLOW_MAX of them) */
typedef struct {float at[3];int on;} aw_vs_gather_t;
typedef struct {
    int stretch,route,from,to,flags;   /* the stretch: its number, route row, points and flags */
    int entry,exit,total;              /* the entry's and the exit's samples by index along it, and its samples */
    float at[3],out[3];                /* the entry's and the exit's places: the original's global units */
    float to_entry,along,from_exit,cost;
    int lost;                          /* AW_VS_LOST_* */
} aw_vs_entry_t;
typedef struct {
    float player[3],owed[3],radius;    /* the original's global units: his origin, the point owed */
    const int *tried;int ntried;       /* the stretches tried for this point owed */
    const float (*fighters)[3];int nfighters;   /* fighters that still count after a fight's hold (AW_VS_FIGHT_NEAR) */
} aw_vs_ask_t;
/* the Consult at one rung: the ranked entries into OUT (AW_VS_RANKED at most, the cheapest first), their count; the
 * nearest that lost into LOST (AW_VS_LOST_KEPT at most, *NLOST). SCRATCH: AW_VS_FOLLOW_MAX gathered samples */
int AW_VSConsult(const aw_vs_loaded_t *cells,int ncells,const aw_vs_file_t *t,const aw_vs_ask_t *ask,
                 aw_vs_gather_t *scratch,aw_vs_entry_t *out,aw_vs_entry_t *lost,int *nlost);
/* the stretch E follows from its entry to its exit, its samples in order into OUT (AW_VS_FOLLOW_MAX at most, global):
 * their count, 0 when a sample between is not in the cells read. OUT may be SCRATCH's own storage (aw_vs_work_t's
 * union): each sample is moved down in place, never over one not read yet (a gathered sample is larger than a place) */
int AW_VSFollowSamples(const aw_vs_loaded_t *cells,int ncells,const aw_vs_file_t *t,const aw_vs_entry_t *e,
                       aw_vs_gather_t *scratch,float (*out)[3]);
/* the cells a Consult reads round the player at P (global, the original's units): his own cell first, then the eight
 * round it by their nearness to him on the level (ties by x, then y), into CX and CY (9 each); their count (9) */
#define AW_VS_ROUND 9
int AW_VSCellsRound(const float p[3],int *cx,int *cy);
/* THE RECOVERY'S BLOCK (aw_interact.c allocates one at a stalled walk's first Consult and frees it when the recovery
 * ends or hands the point back): the cells read for a Consult (AW_VS_READ_MAX bytes at most), then, once it chose, the
 * stretch followed in the engine's local units in the same storage; the Consult's scratch, then the stretch followed
 * in the original's global units in the same storage (AW_VSFollowSamples writes it in place; a map border converts it
 * again); the ranked and the lost entries; the cells read. The whole recovery, the engine's own state with it and the
 * file's 1 KB buffer while it is open, stays within AW_VS_WORK_MOST (the design's "under 20 KB"; the native test
 * checks it) */
typedef struct {
    union {unsigned char cells[AW_VS_READ_MAX];float follow[AW_VS_FOLLOW_MAX][3];} u;
    union {aw_vs_gather_t g[AW_VS_FOLLOW_MAX];float global[AW_VS_FOLLOW_MAX][3];} s;
    aw_vs_entry_t out[AW_VS_RANKED],lost[AW_VS_LOST_KEPT];
    aw_vs_loaded_t loaded[AW_VS_ROUND];
    int ncells,nout,nlost;
    long read;                         /* the cells' bytes read */
} aw_vs_work_t;
#define AW_VS_WORK_MOST 20480L
#define AW_VS_FILE_BUFFER 1024         /* the table's stdio buffer while a Consult reads it (common.c com_fopen_buffer) */
/* JOIN: the arrival at an entry, in the engine's units: within REACH of it on the level, its height within DZ of his
 * origin's, standing on the ground (wading counts), in the water only on a stretch swum there, and the first step on
 * along it open (NEXT_OPEN: a box trace's). AW_VS_JOIN_OK, or why not */
enum {AW_VS_JOIN_OK,AW_VS_JOIN_FAR,AW_VS_JOIN_FLOOR,AW_VS_JOIN_NOT_STANDING,AW_VS_JOIN_SWIMMING,AW_VS_JOIN_SHUT};
int AW_VSJoin(float flat,float dz,float reach,float dz_most,int standing,int swimming,int swim_ok,int next_open);
const char *AW_VSJoinWords(int why);
/* A FIGHT (the player in combat, or down): no Consult and no leg walked. While it lasts the recovery holds, its keys
 * let go and its clocks stopped; HELD seconds of play into it: AW_VS_HOLD_WAIT. Over: AW_VS_HOLD_GO. Still counted
 * after AW_VS_FIGHT_WAIT: AW_VS_HOLD_GO with the fighters kept away from (AW_VS_HOLD_AVOID) when every one is at least
 * AW_VS_FIGHT_CLEAR from him (NEAREST, the original's units; a negative one: none), else AW_VS_HOLD_STOP */
enum {AW_VS_HOLD_WAIT,AW_VS_HOLD_GO,AW_VS_HOLD_AVOID,AW_VS_HOLD_STOP};
int AW_VSFightHold(int fighting,int down,double held,float nearest);

#endif
