/* aw_roadplan.h: the roads between the validated stretches (WALK-STUCK-NEAREST-ROAD-77; docs/WAYPOINT_PATHS.md "The
 * roads"). The stretches table (aw_routenet.h) holds where every validated walk stood, cell by cell; this one holds which
 * stretch leads to which and how long each is, so a debug walk can plan over the roads that passed in play. The build
 * makes it from the stretches table (tools/route_road_lut.py). A plan holds its junctions and joins in one block and
 * reads its places past it, a piece a frame; the block is freed before the walk begins: nothing of it is resident. A
 * missing, older, newer or damaged table, or one made from another stretches table, is no table: the walk plans as it
 * does without one.
 *
 * ---- the table id1/route-roads.lut (big-endian, the Amiga's order; every number unsigned unless it says i16) ----
 * header, AW_VR_HEADER (40) bytes:
 *    0 "AWVR"
 *    4 u16 version AW_VR_VERSION (1)
 *    6 u16 join: what a join counts more than its length, the original's units (256), and the longest a join is
 *    8 u32 places (2 to AW_VR_MAX_PLACES), 12 u32 junctions (2 to places), 16 u32 join rows (even: each join is kept from
 *      both its junctions; at most AW_VR_MAX_JOINS), 20 u32 chains (at most half the junctions)
 *   24 u32 the stretches of the stretches table it was made from, 28 u32 that table's hash of its rows (AW_VS_HEADER's
 *      last number): the two tables stand together or this one is refused
 *   32 u32 FNV-1a (32 bit) of the junction rows and the join rows, as stored; 36 u32 the same of the place rows
 * junction rows, junctions x AW_VR_JUNCTION (8), chain by chain; a chain is a run of one route's legs that follow each
 * other, a junction a place where a plan can turn: a chain's end, a join, an end of a way that goes one way only:
 *    0 u16 its place row; 2 u16 the units to the chain's next junction, the next row (0 only at the chain's end)
 *    4 u16 its first join row; they run to the next junction's first
 *    6 u16 marks of the way to the next junction: AW_VR_ALONG it goes that way only, AW_VR_AGAINST only back
 * join rows, join rows x AW_VR_JOIN (4), by their junction, then by the one they lead to, no row twice:
 *    0 u16 the junction it leads to; 2 u16 what it costs: its length and the header's join more
 *   A join says the two roads come within reach of each other, never that the ground between is open: the walk checks
 *   that in its own direction before it takes one
 * place rows, places x AW_VR_PLACE (12), chain by chain as the junctions:
 *    0 i16 x, 2 i16 y: the original's global units over AW_VR_UNIT (16), to the nearest; 4 i16 z (the player's origin,
 *      as the stretches keep it)
 *    6 u16 the units walked to the next place, the chain's next row (0 only at the chain's end)
 *    8 u16 stretch: the stretch it stands on (0 to stretches - 1)
 *   10 u16 spot: bits 0 to 10 the sample it stands at, by its index along the stretch; AW_VR_BACK the chain runs
 *      against the stretch as it was walked, so a walk went from the next place to this one; AW_VR_ONE_WAY the way to the next place is walked only as its stretch was
 *      (along the chain, or against it with AW_VR_BACK); AW_VR_SWIM its stretch swam; AW_VR_END the chain's last place;
 *      bit 15 always 0
 *   The way from a place to the next follows its stretch from its sample to the next place's, or to the stretch's end
 *   when the next place lies on another stretch
 * The file's size is exactly AW_VR_HEADER + junctions x AW_VR_JUNCTION + join rows x AW_VR_JOIN + places x AW_VR_PLACE.
 * ---- */
#ifndef AW_ROADPLAN_H
#define AW_ROADPLAN_H

#include <stdio.h>
#include "aw_routenet.h"

#define AW_VR_MAGIC "AWVR"
#define AW_VR_VERSION 1
#define AW_VR_HEADER 40
#define AW_VR_JUNCTION 8
#define AW_VR_JOIN 4
#define AW_VR_PLACE 12
#define AW_VR_UNIT 16
#define AW_VR_ALONG 1
#define AW_VR_AGAINST 2
#define AW_VR_SAMPLE 0x07FF
#define AW_VR_BACK 0x0800
#define AW_VR_ONE_WAY 0x1000
#define AW_VR_SWIM 0x2000
#define AW_VR_END 0x4000
/* what the reader takes as sane: more is a damaged table (a row's number is a u16, 0xffff none) */
#define AW_VR_MAX_PLACES 0xFFFEul
#define AW_VR_MAX_JOINS 0xFFFEul
#define AW_VR_SEARCH 10                /* what one plan keeps a junction beside the rows */
#define AW_VR_BUFFER 4092L             /* the piece of the place rows it reads in a frame (341 of them) */
#define AW_VR_PLAN_MOST 131072L        /* one plan's block, all of it, bytes at most (128 KB): a table whose plan takes more is
                                        * refused */
#define AW_VR_PLAN_OWN 4344L           /* what of it aw_vr_plan_t takes on the Amiga (the build reserves so much) */
#define AW_VR_ROWS_FRAME 512L          /* the junction and join rows checked in a frame */

/* why a table is no table (AW_VR_OK when it is one; AW_VR_MORE: not read to its end yet) */
enum {AW_VR_MORE=-1,AW_VR_OK,AW_VR_MISSING,AW_VR_SHORT,AW_VR_NOT_A_TABLE,AW_VR_OLD,AW_VR_NEWER,AW_VR_COUNTS,AW_VR_SIZE,
      AW_VR_BIG,AW_VR_PAIR,AW_VR_HASH,AW_VR_JUNCTION_BAD,AW_VR_JOIN_BAD,AW_VR_PLACE_BAD,AW_VR_READ};
const char *AW_VRWhy(int why);

typedef struct {
    long places,junctions,joins,chains,stretches,size;
    int join;                          /* what a join counts more than its length */
    unsigned long pair,held,rows;      /* the stretches table's hash, and the two of its own rows */
} aw_vr_file_t;
/* one junction row as read */
typedef struct {
    long place,units;                  /* its place row; the units to the chain's next junction, 0 at the chain's end */
    long first;                        /* its first join row */
    int marks;                         /* AW_VR_ALONG, _AGAINST or none, of the way to the next */
} aw_vr_junction_t;
/* one place row as read: its spot in the original's global units */
typedef struct {
    float at[3];
    long units;                        /* the way to the next place; 0 at a chain's end */
    int stretch,sample,flags;          /* flags: AW_VR_BACK, _ONE_WAY, _SWIM, _END */
} aw_vr_place_t;
/* a table being read: the caller's memory, what is read and checked so far */
typedef struct {
    aw_vr_file_t t;
    unsigned char *rows;               /* AW_VRRowBytes of them: the junction rows, then the join rows */
    unsigned char *buffer;             /* AW_VR_BUFFER bytes */
    long got,checked,ends,place;       /* the bytes read of the rows, the rows checked, the chains that end, the places read */
    long junction,along;               /* the junction at or before the last place, the units from it to that place */
    unsigned long hash;
    aw_vr_place_t last;
} aw_vr_load_t;
/* what the reader shows of every place as it goes past: its number and row, the junction at or before it on its chain and
 * the units from that junction. Nothing seen counts before the reader ends with AW_VR_OK */
typedef void (*aw_vr_seen_t)(void *ctx,long k,const aw_vr_place_t *p,long junction,long along);

/* the header H (AW_VR_HEADER bytes) of a file of SIZE bytes beside the stretches table PAIR: AW_VR_OK and *T, or why
 * not (no read) */
int AW_VRHeader(const unsigned char *h,long size,const aw_vs_file_t *pair,aw_vr_file_t *t);
long AW_VRRowBytes(const aw_vr_file_t *t);     /* the rows a plan holds */
long AW_VRPlanBytes(const aw_vr_file_t *t);    /* those, what the search keeps, the buffer: a plan's block but its own */
/* the header read from F (the table starts at BASE) into L: AW_VR_OK, then L->rows and L->buffer are the caller's to
 * give, or why not */
int AW_VRLoadBegin(FILE *f,long base,long size,const aw_vs_file_t *pair,aw_vr_load_t *l);
/* one step on, a frame's: the rows to hold read and hashed (BYTES of them), then checked (ROWS), then the places read
 * past (BYTES of them), each checked and shown to SEEN (none: NULL). AW_VR_MORE, AW_VR_OK when the last is, or why it is
 * no table. BYTES is AW_VR_PLACE to AW_VR_BUFFER */
int AW_VRLoadStep(FILE *f,long base,aw_vr_load_t *l,long bytes,long rows,aw_vr_seen_t seen,void *ctx);
/* junction K (0 to junctions - 1) of ROWS, and the count of its join rows */
long AW_VRJunction(const unsigned char *rows,const aw_vr_file_t *t,long k,aw_vr_junction_t *j);
/* the junction join row R leads to; *COST what it costs */
long AW_VRJoined(const unsigned char *rows,const aw_vr_file_t *t,long r,long *cost);

/* ---- THE PLAN: from a spot to another over the roads ----
 * Asked by a debug walk (aw_interact.c) whose target lies further than its local route reaches. While the places go
 * past, the plan keeps the nearest place of each road round both spots; then it searches the junctions, some a frame,
 * for the cheapest way from a place near the one to a place near the other; then it says which way is the cheaper, over
 * the roads or the walk's own of today.
 *
 * THE PRICE. A unit over ground a walk has passed counts one, a unit over ground none has passed AW_VR_UNKNOWN: on both
 * ways alike. Over the roads: the units walked along them, each join at its row's cost, and the way to the first place
 * and from the last as unknown ground. Today's way: the points it goes by (the path grid's, else the straight line), a
 * spot of it over walked ground when it lies within AW_VR_BESIDE on the level of the straight between two places that
 * follow each other on a road, where the walked way itself leaves that straight by no more than that, and on its floor
 * (within AW_VS_FLOOR_DZ, and AW_VS_FLOOR_SLOPE for each unit between the spot and that straight: a road's deck over it
 * is another ground, however few points today's way is known by). Ground walked one way only counts for a way that goes
 * the same way, ground found shut in a direction for none that goes in it. The roads are taken only when they are the
 * cheaper, so a long way round never wins over a shorter one that walks have passed as well.
 *
 * AGAINST THE WALKS. A road that does not go one way only may be taken from its end to its beginning, though every walk of
 * it went the other way: that it can be walked back is concluded from its slopes, not seen. The plan counts such units
 * (AGAINST) so that no line calls them walked; they are checked on the ground before they are taken (THE PIECES below), and
 * what is shut that way is left out that way.
 *
 * WHAT IS NOT TAKEN. A way that goes one way only is never taken against it. AW_VR_NO_ROAD, _JOIN, _ENTRY and _EXIT are
 * what the walk found shut in the direction it walked: from a place to the next one along its road, over a join, from
 * where it stood to a place, from a place to the target; the same the other way stays open. A join is only near: the
 * ground of each is checked before it is taken.
 *
 * THE BLOCK. AW_VRPlanBlock bytes: this struct, the junction and join rows, AW_VR_SEARCH bytes a junction, the buffer.
 * The caller frees it once it has the way (the runs), before anything is walked. */
#define AW_VR_UNKNOWN 2.5f             /* what a unit over ground no walk has passed counts: the rule's one number */
#define AW_VR_BESIDE 128.0f            /* this near a walked way (level) is over walked ground */
#define AW_VR_FAR 2048.0f              /* a target further than this from the player asks for the roads: about as far as the
                                        * widest local route reaches from him (aw_localroute.h AW_LR_SIZE2, 1008 a side) */
#define AW_VR_OFF_MOST 8192.0f         /* a road further than this from a spot is not one to begin or end on */
#define AW_VR_ENDS 24                  /* the places kept round a spot, the nearest of so many ways past it */
#define AW_VR_PASS 2048L               /* the same road counts once more when it comes past again after this far along it, and
                                        * past a piece of it that is shut or goes one way only */
#define AW_VR_NEAR_ROWS 8              /* the places of a road this near one whose way there is shut, by their rows, come
                                        * after the others for a walk that is stuck: most likely what shut it shuts them */
#define AW_VR_TODAY_POINTS 128         /* today's way by at most so many points (of a longer one every second, fourth, ...) */
#define AW_VR_TODAY_GROUP 8            /* its legs by so many, each group with its box: a place far from all costs little */
#define AW_VR_TODAY_STEPS 1024         /* and judged at so many spots at most, AW_VR_TODAY_STEP apart at least */
#define AW_VR_TODAY_STEP 64.0f
#define AW_VR_RUNS 64                  /* the runs of a way: more is no way */
#define AW_VR_REFUSED 16               /* the refusals a walk keeps */
#define AW_VR_NODES_FRAME 64           /* the junctions searched in a frame */
#define AW_VR_NONE 0xFFFFFFFFu         /* no price: not reached */
enum {AW_VR_NO_ROAD,AW_VR_NO_JOIN,AW_VR_NO_ENTRY,AW_VR_NO_EXIT};
typedef struct {unsigned short kind,from,to;} aw_vr_refused_t;    /* place rows; an entry its TO, an exit its FROM */
/* a run of a way: along one road from the place row FROM to TO, by every row between (TO the smaller: against the rows;
 * the same: only its spot is passed). From a run's TO to the next one's FROM the way goes over a join */
typedef struct {unsigned short from,to;} aw_vr_run_t;
/* what a plan ends with: no road near the player or near the target; none that leads from him to it; one that changes
 * road more often than a way holds; today's way the cheaper; the roads */
enum {AW_VR_WAY_NONE,AW_VR_WAY_CUT,AW_VR_WAY_LONG,AW_VR_WAY_TODAY,AW_VR_WAY_ROAD};
const char *AW_VRWayWords(int way);
/* a place near a spot, the nearest of its road where that comes past: its row, the junction at or before it and the units
 * from that, how far along its piece of road, how far from the spot (level) and what that costs */
typedef struct {long place,junction,along,at;int piece;float flat;unsigned int cost;} aw_vr_end_t;
typedef struct {
    aw_vr_load_t l;
    float from[3],to[3];               /* the two spots, the original's global units, heights a player's origin */
    const aw_vr_refused_t *refused;int nrefused;
    /* the ends */
    int piece;long at;                 /* the piece of road the places go past on, the units along it */
    float in_last,out_last;            /* how far from each spot the place before was, squared */
    int nin,nout;aw_vr_end_t in[AW_VR_ENDS],out[AW_VR_ENDS];
    /* today's way: x, y, z and the units from its start; the box of all of it and of each group of legs (the least x, y,
     * the most); the spots over walked ground, a bit each */
    int ntoday,every,skipped,nsteps;
    float today[AW_VR_TODAY_POINTS][4],pending[3],step,box[4],group[AW_VR_TODAY_POINTS/AW_VR_TODAY_GROUP][4];
    unsigned char walked[AW_VR_TODAY_STEPS/8];
    /* the search */
    int searching;long heaped,popped;
    unsigned int *cost;unsigned short *before,*heap,*where;
    unsigned int best;int best_in,best_out;long best_at;
    /* the answer: the way over the roads and its price, how long it is, how much of it no walk has passed (to its first
     * place, over its joins, from its last), and the same of today's way */
    int way,nruns,joins;aw_vr_run_t runs[AW_VR_RUNS];
    float price,length,unknown,entry,exit;
    float against;                     /* of LENGTH: along roads, but the other way than their walks went. Counted for the
                                        * roads taken only (WAY AW_VR_WAY_ROAD), else 0: not counted, not none */
    float today_price,today_length,today_unknown;
    int run;long row;                  /* the run being counted for that, and its rows done; RUN before that, without a way of
                                        * today's: the places round the player the search began at, the nearest first */
    int frames;
} aw_vr_plan_t;
/* 1 when TO lies further from FROM on the level than AW_VR_FAR (the original's global units): the walk asks for the roads */
int AW_VRFar(const float from[3],const float to[3]);
long AW_VRPlanBlock(const aw_vr_file_t *t);
/* the plan in BLOCK (AW_VRPlanBlock bytes) over the table L began (AW_VRLoadBegin gave AW_VR_OK), from FROM to TO, without
 * what REFUSED names (the caller's, kept while the plan runs) */
aw_vr_plan_t *AW_VRPlanBegin(void *block,const aw_vr_load_t *l,const float from[3],const float to[3],
                             const aw_vr_refused_t *refused,int nrefused);
/* today's way goes by AT next, from where the player stands to the target; before the first step. Fewer than two: no way
 * of today's to weigh (a walk that is stuck), and the way over the roads is taken that begins at the nearest place that leads
 * there: the cheapest from that one, not the cheapest of all. A place leads there when a way from it leaves the roads nearer
 * to the target than the player stands, by AW_VR_BESIDE at least: else he would be stuck again where he is */
void AW_VRPlanToday(aw_vr_plan_t *p,const float at[3]);
/* one frame of it: AW_VR_MORE, AW_VR_OK with P->way and what goes with it, or why the table is none */
int AW_VRPlanStep(FILE *f,long base,aw_vr_plan_t *p);

/* THE PIECES: a way over the roads in the order it is gone: from where the player stands to its first place, along each run,
 * over the join to the next, from the last place to the target. A run is cut where the walks' own direction changes and
 * after AW_VR_LEGS legs: a piece goes the way the walk of all its legs went (ALONG), or the other way (BACK). Only what
 * a walk went over that way is known to be open that way (AW_VRLegsGone). All the rest is taken once it was checked on the
 * ground in the direction it is gone: a piece BACK, the ways to the road and from it, a join, and of a piece ALONG the few
 * units from where one walk's leg ended to where another's goes on. What is found shut there is a refusal in that direction
 * alone */
enum {AW_VR_GO_START,AW_VR_GO_ENTRY,AW_VR_GO_ALONG,AW_VR_GO_BACK,AW_VR_GO_JOIN,AW_VR_GO_EXIT,AW_VR_GO_END};
typedef struct {int kind,run;long from,to;} aw_vr_piece_t;   /* place rows; -1 the player's place, or the target */
/* the piece after *P (all 0: the first) of the way RUNS: AW_VR_OK and *P (AW_VR_GO_END past the last), or why the table
 * is none; at most AW_VR_LEGS+1 place rows read */
int AW_VRPieceNext(FILE *f,long base,const aw_vr_file_t *t,const aw_vr_run_t *runs,int nruns,aw_vr_piece_t *p);
/* the longest way round that is still the piece the plan paid for, its two ends FLAT apart on the level: what a join costs
 * (JOIN more than its length); to a road and from it what unknown ground costs, where that is more */
float AW_VRPieceMost(int kind,float flat,int join);
/* the refusal of what is shut of piece P: of a run the leg from the place row AT to the next one that way */
void AW_VRPieceRefused(const aw_vr_piece_t *p,long at,aw_vr_refused_t *r);

/* THE WALK'S LEGS: the samples a walk follows along a run, from the place row FROM towards TO, a piece at a time: as many
 * whole legs (a leg: the way from one place row to the next, along the rows or against them) as fit into AW_VS_FOLLOW_MAX
 * samples, AW_VR_LEGS legs and AW_VS_READ_MAX bytes of the stretches table's cells, one leg at least. A leg's samples are
 * those its walk stood on, in the order it is walked now; a spot that two legs share is there once. The first sample is the
 * one FROM stands at and the last the one the piece's last place row stands at, where that is another walk's too */
#define AW_VR_LEGS 48
#define AW_VR_LEG_SWIM 1               /* a leg's own marks: its walk swam it */
#define AW_VR_LEG_AGAINST 2            /* it is gone the other way than its walk went */
#define AW_VR_LEG_OFFSET 4             /* it does not begin where the one before it ended: no walk went from there to it */
typedef struct {
    int n,legs;                        /* the samples and the legs taken */
    int from,dir;                      /* leg J goes from the place row FROM+J*DIR to the next, DIR 1 or -1 */
    int route,stretch,swim;            /* the first leg's route row and stretch; 1 when a leg of these was swum */
    int against;                       /* so many of these legs go the other way than their walk went */
    unsigned short begins[AW_VR_LEGS+1];   /* the sample each leg begins at; then the last sample */
    unsigned short on[AW_VR_LEGS];     /* each leg's stretch, and its marks (AW_VR_LEG_...): STRETCH, SWIM and AGAINST */
    unsigned char how[AW_VR_LEGS+1];   /* are made from them, for the legs taken and again for what a cut leaves; then the
                                        * last sample's (OFFSET: another walk's place, off the last leg's end) */
} aw_vr_legs_t;
/* place row K of the table T; 0 when it cannot be read */
int AW_VRPlaceRead(FILE *f,long base,const aw_vr_file_t *t,long k,aw_vr_place_t *p);
/* the sample place row K stands at, exactly, into AT (the row itself, its place rounded, into P); S, SBASE, PAIR and CELLS as
 * for the legs. AW_VR_OK, or why not */
int AW_VRPlaceSpot(FILE *f,long base,const aw_vr_file_t *t,FILE *s,long sbase,const aw_vs_file_t *pair,long k,
                   unsigned char *cells,float at[3],aw_vr_place_t *p);
/* the legs from FROM towards TO (not the same row) into L, their samples into OUT (AW_VS_FOLLOW_MAX of them, the original's
 * global units). F: the roads table at BASE; S: the stretches table PAIR at SBASE; CELLS: AW_VS_READ_MAX bytes to read its
 * cells into. AW_VR_OK, or why not */
int AW_VRLegs(FILE *f,long base,const aw_vr_file_t *t,FILE *s,long sbase,const aw_vs_file_t *pair,long from,long to,
              unsigned char *cells,float (*out)[3],aw_vr_legs_t *l);
/* the leg of L that sample K lies on */
int AW_VRLegOf(const aw_vr_legs_t *l,int k);
/* what is known of the way from sample K to the next (K 0 to n-2), AW_VR_LEG_... marks: neither AGAINST nor OFFSET, a walk
 * went it this way. The leg it is part of into *LEG: the one shut when it is */
int AW_VRLegsGone(const aw_vr_legs_t *l,int k,int *leg);
/* L and OUT from sample K on (0 to n-2): what lies before it is walked, or gone round */
void AW_VRLegsCut(aw_vr_legs_t *l,float (*out)[3],int k);

/* THE NAMES: a way over the roads told by the routes whose walks it uses, in the order it is gone: a part for all the legs
 * that follow each other on one route the same way, and one for each join between them. FROM and TO are points of the route file, as the way
 * goes: from the first leg's one end to the last leg's other, both legs whole though the way may begin or end within them.
 * AGAINST: the walk of these legs went from TO to FROM, so no walk is known to have gone them this way */
enum {AW_VR_PART_END,AW_VR_PART_ROAD,AW_VR_PART_JOIN};
typedef struct {int kind,route,from,to,against;float units;} aw_vr_part_t;   /* UNITS: of the way itself, on the level */
/* what is kept from one frame to the next (all 0: the way's start) beside the cells' AW_VS_READ_MAX bytes */
typedef struct {
    int run,begun;long k;              /* the run and its place row come to */
    int gathered,ends;long last;       /* PART holds legs not told yet, LAST the last one's row; ENDS: that is all of them */
    aw_vr_part_t part;
    int held;aw_vs_cell_t c;           /* the cell the caller's bytes hold */
    int known,stretch,route,from,to;   /* the stretch looked up last: its route row, its walk's two points */
} aw_vr_names_t;
/* the way RUNS' next part into *P: AW_VR_OK (P->kind AW_VR_PART_END past the last), AW_VR_MORE when more of the tables is to
 * be read first: asked again in the next frame, at most AW_VR_LEGS place rows and one look for a stretch in the cells each
 * time; or why a table is none. The files and CELLS as for the legs */
int AW_VRNamesNext(FILE *f,long base,const aw_vr_file_t *t,FILE *s,long sbase,const aw_vs_file_t *pair,
                   const aw_vr_run_t *runs,int nruns,unsigned char *cells,aw_vr_names_t *n,aw_vr_part_t *p);

#endif
