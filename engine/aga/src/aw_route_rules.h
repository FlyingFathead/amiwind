/* SPDX-License-Identifier: GPL-2.0-or-later
 * Named routes kept from walks (DBG-INTERACT-ROUTES-73 part 2; docs/FS-UAE-DEVELOPMENT.md "Routes that worked"):
 * the rules of dbg route record / stop / list / play, no engine in them (host-tested by tests/aga_route_test.c).
 *
 * A ROUTE is the way the player walked, by hand or with dbg goto, kept as the points that matter: each SEGMENT is one
 * place (the open world in the original's global units, the debug HUD's "global", which do not move with the
 * engine's world origin and run across the map borders; or one room in its own units, the HUD's "local"), its
 * points in order, and how it was left: the load door the player used (its reference) or a GAP (the scene changed
 * with no door seen: a travel, a script, a teleport), which a play never guesses across.
 *
 * THE POINTS: the walk is sampled every AW_ROUTE_SAMPLE units moved; a sample is kept as a point when the straight
 * line from the last point to the newest sample would leave one of the samples between them by more than
 * AW_ROUTE_SIDE level or AW_ROUTE_RISE in height (a turn, a corner, a stair's landing: the sample before it is kept),
 * when the line grows past AW_ROUTE_SPAN, or when AW_ROUTE_PENDING samples wait; the first and last of each segment
 * and the spot before a door are kept too. So a straight road keeps few points and a walk round a corner keeps its
 * corner, and a play walking straight from point to point stays within AW_ROUTE_SIDE of where the walk went.
 *
 * THE FILE (text, schema "aw-route 1"; awdbg/routes/NAME.route in the game folder, beside the macros):
 *   aw-route 1
 *   name NAME
 *   build VERSION                     the build that recorded it (a play in another build says so)
 *   units world: the original's global units (the debug HUD's global); room: the room's own (its local)
 *   seg world | seg room MAP          a segment: the open world, or the room of map MAP
 *   at TEXT                           where it begins, the debug HUD's words (for the reader; not read back)
 *   p X Y Z f YAW [cell CX,CY]        a point (one decimal) with the facing there (whole degrees); a world point's cell
 *   door REFERENCE                    the segment left through load door REFERENCE (dbg interact ref takes it)
 *   gap                               the segment left with no door seen
 *   end POINTS points SEGS segments DOORS doors
 * Lines are at most AW_ROUTE_LINE bytes; anything else is refused whole (AW_DbgRouteParse names the line and why). */
#ifndef AW_ROUTE_RULES_H
#define AW_ROUTE_RULES_H

#define AW_ROUTE_SCHEMA "aw-route 1"
#define AW_ROUTE_NAME 32         /* a name: 1 to 31 of A-Z a-z 0-9 - _ */
#define AW_ROUTE_MAP 40          /* a room's map name (sv.name), at most 39 bytes */
#define AW_ROUTE_BUILD 32
#define AW_ROUTE_POINTS 256      /* points of one route at most */
#define AW_ROUTE_SEGS 16         /* segments (places) of one route at most */
#define AW_ROUTE_PENDING 64      /* samples waiting since the last point at most */
#define AW_ROUTE_SAMPLE 16.0f    /* units moved between two samples */
#define AW_ROUTE_SIDE 24.0f      /* a sample farther than this to the side of the straight line: a turn */
#define AW_ROUTE_RISE 24.0f      /* a sample farther than this above or below the straight line: a stair, a step */
#define AW_ROUTE_SPAN 512.0f     /* the longest straight line between two points */
#define AW_ROUTE_JUMP 512.0f     /* moved farther than this in one frame in the same place: a door into the same map */
#define AW_ROUTE_LINE 300        /* a file line at most */
#define AW_ROUTE_LEG 16          /* points of one played leg at most (aw_interact.h AW_IX_ROUTE_POINTS) */
#define AW_ROUTE_TEXT (2048+AW_ROUTE_POINTS*48+AW_ROUTE_SEGS*(AW_ROUTE_LINE+24))   /* a whole file's text at most */

typedef struct {
    int world;                   /* 1 the open world (global units); 0 a room */
    char map[AW_ROUTE_MAP];      /* the room's map ("" for the world) */
    char at[AW_ROUTE_LINE-8];    /* where it begins, the HUD's words ("" when not known) */
    int first,count;             /* its points: at[first] to at[first+count-1] */
    int left;                    /* how it was left: 0 not (the last segment), 1 a door, 2 a gap */
    unsigned long door;          /* the door's reference when left by a door */
} aw_route_seg_t;

typedef struct {
    int segs,points;
    aw_route_seg_t seg[AW_ROUTE_SEGS];
    float at[AW_ROUTE_POINTS][3];
    short facing[AW_ROUTE_POINTS];   /* whole degrees, 0 to 359 */
    int full;                        /* a point or a segment would have been past the limits: the way after it is cut */
    /* the recording's samples since the last point */
    int pending,have_sample;
    float pend[AW_ROUTE_PENDING][3];
    short pend_facing[AW_ROUTE_PENDING];
    float sample[3];short sample_facing;
    float here[3];short here_facing;   /* the walk's last place given, a sample or not: a segment's end */
} aw_route_t;

/* 1 when NAME is a route's name (1 to 31 of A-Z a-z 0-9 - _) */
int AW_DbgRouteNameOk(const char *name);
/* an empty route */
void AW_DbgRouteClear(aw_route_t *r);
/* A new segment: the open world (WORLD 1) or the room of map MAP, where it begins in the HUD's words AT_WORDS (may be
 * NULL), its first point AT with FACING. 0 when the segments or the points are full (r->full set). */
int AW_DbgRouteBegin(aw_route_t *r,int world,const char *map,const char *at_words,const float at[3],int facing);
/* The walk's place now in the segment being recorded: a sample when it moved AW_ROUTE_SAMPLE since the last one, a
 * point kept by the rules above. 1 when a point was kept. */
int AW_DbgRouteSample(aw_route_t *r,const float at[3],int facing);
/* The segment ends here: the walk's last place given kept as its last point (when it is not that point already). */
void AW_DbgRouteEndSegment(aw_route_t *r);
/* The segment was left (LEFT 1 by load door REFERENCE, 2 a gap) and the next begins: AW_DbgRouteEndSegment, then
 * AW_DbgRouteBegin for the new place. 0 when full: the segment is then the last one, without an exit. */
int AW_DbgRouteLeave(aw_route_t *r,int left,unsigned long reference,int world,const char *map,const char *at_words,
                  const float at[3],int facing);
/* the doors of R (segments left by a door) */
int AW_DbgRouteDoors(const aw_route_t *r);
/* The file's text of R named NAME from build BUILD into OUT (SIZE bytes, AW_ROUTE_TEXT is always enough): its length,
 * -1 when it does not fit or R has no point. */
int AW_DbgRouteText(const aw_route_t *r,const char *name,const char *build,char *out,int size);
/* A file's TEXT into R, its name into NAME (AW_ROUTE_NAME) and build into BUILD (AW_ROUTE_BUILD): 1 read; 0 refused,
 * WHY names the line and the reason. */
int AW_DbgRouteParse(const char *text,aw_route_t *r,char *name,char *build,char *why,int size);
/* The console line of leg LEG of segment SEG ("aw_goto route walk|run [path] X Y Z ..."): its points from the
 * segment's (LEG*AW_ROUTE_LEG)th, at most AW_ROUTE_LEG. 1 written; 0 no such leg. */
int AW_DbgRouteLegLine(const aw_route_t *r,int seg,int leg,int run,int path,char *out,int size);
/* the legs of segment SEG */
int AW_DbgRouteLegs(const aw_route_t *r,int seg);
/* X as one decimal ("-71280.5", "0.0") into OUT: its length */
int AW_DbgRouteNumber(char *out,int size,float x);

/* WAYPOINT FILES (DBG-READMAP-ROUTE-77; dbg goto waypoint NAME, aw_interact.c; docs/WAYPOINT_PATHS.md): a way meant to be walked (drawn on the map page or written by hand), walked by dbg goto's own walk point
 * after point, the way dbg goto route walks its points. A route above is what a walk did; a waypoint file is what a walk
 * is to do: two files and two formats, never one read as the other. Text, one line each, at most AW_WAYPOINT_LINE bytes
 * (a CR before the line end left out):
 *   AWPOINT 1                          the first line
 *   TITLE TEXT                         the route's title, if it has one: at most one, before the first point (before or
 *                                        after the place line), 1 to AW_WAYPOINT_TITLE characters of printable ASCII;
 *                                        dbg goto waypoint names the route by it at its start, in its status and in its
 *                                        done line (the file's name when it has none)
 *   EXTERIOR                           the place: the open world, its points in the original's global units (the
 *   INTERIOR "MAP"                       debug HUD's global); or the room of map MAP (sv.name, as a route's seg room MAP)
 *                                        in its own units (the HUD's local)
 *   # TEXT                             a comment, on any line after the first; a blank line is passed over too; never
 *                                        shown
 *   X Y Z                              a point: three signed whole numbers (up to AW_WAYPOINT_DIGITS digits), blanks apart
 *   NOTE TEXT                          a note of the point before it (comments and blank lines between pass), printed
 *                                        when the walk reaches that point: 1 to AW_WAYPOINT_NOTE characters of printable
 *                                        ASCII (the console font's), at most AW_WAYPOINT_NOTES a point; the one kind of
 *                                        line that reaches the game. Nothing is done on its words (no swim, no spell)
 *   FOLLOWGROUND on                    the walk follows the surface it moves on (AWPOINT-FOLLOWGROUND-77): a point's Z
 *                                        is the ground's height where it was drawn, never a target: the point is reached
 *                                        on the level within the walk's reach, on the floor the player stands on, or
 *                                        swimming at the water's surface where its ground lies under the water. On when
 *                                        the line is absent too (every file before it reads the same); at most one,
 *                                        after the place line and before the first point. off (a Z to be reached: the
 *                                        fly and dive legs, AWPOINT-Z-FLY-LEGS-77) is refused: not yet
 *   FIND npc ID, FIND npc ref N        the walk's end after its last point (DBG-READMAP-ROUTE-77): that person or door
 *   FIND door ID, FIND door ref N        found as dbg goto ID usable finds it (the copy in the scene in play, or the
 *                                        reference N), walked to and faced in use reach; ID a record id (in quotes
 *                                        when it holds a blank, 1 to 63 characters), N a reference; at most one, after
 *                                        the last point, nothing but comments after it
 *   USE ref N, USE activator ID        a switch used on the way to the point after it (ROUTE-SWITCH-PRESS-77): before
 *   USE activator ref N                  the walk sets off for that point it walks to the activator (the reference N,
 *                                        or the copy of record id ID in the scene in play), faces it and presses the
 *                                        use key, as dbg interact does (never the console's Activate, never a
 *                                        teleport), then waits until the scripted movers it set going stand still;
 *                                        the Ghostgate's portcullises rise so (ex_gg_gateswitch_01, reference 296005,
 *                                        before the first). After the place line, before the point it opens the way
 *                                        to (one before the first point is used from where the walk starts), at most
 *                                        AW_WAYPOINT_USES before one point, in the order they are used; never after the
 *                                        last point, and no NOTE after it (a note belongs to the point before it)
 * One point at least, AW_WAYPOINT_POINTS at most; any other line, a NOTE before the first point, an empty or a longer
 * one, a fifth for one point, a second TITLE, a TITLE after a point, an empty or a longer one, a FOLLOWGROUND anywhere
 * else or of another value, a FIND before a point or with another kind or target, anything after the FIND, a USE of
 * another kind or target, a fifth before one point, one after the last point, a NOTE after a USE, refuses
 * the whole file by its number. Read a line at a time (no table of the points in
 * memory): the whole file once before anything is walked, then one leg of AW_ROUTE_LEG points at a time. */
#define AW_WAYPOINT_SCHEMA "AWPOINT 1"
/* a name: 1 to 39 of A-Z a-z 0-9 - _, the library's FROM-to-TO; the image keeps a file whose NAME.txt is over the
 * Amiga's 30 as h + its hash (tools/macro_library.py image_name, aw_script.c AW_ScriptImageName) */
#define AW_WAYPOINT_NAME 40
#define AW_WAYPOINT_EXT ".awpoint"
#define AW_WAYPOINT_POINTS 4096    /* points of one file at most */
#define AW_WAYPOINT_LINE 128       /* a line at most, its line end apart (NOTE and its 120 fit) */
#define AW_WAYPOINT_NOTE 120       /* a note's text at most */
#define AW_WAYPOINT_NOTES 4        /* notes of one point at most */
#define AW_WAYPOINT_TITLE 80       /* the title's text at most */
#define AW_WAYPOINT_DIGITS 7       /* digits of a number at most (the debug HUD's widest global is 6) */
#define AW_WAYPOINT_FIND_ID 64     /* a FIND line's record id, its end byte included (dbg goto's AW_IX_ID) */
#define AW_WAYPOINT_REF_DIGITS 10  /* a FIND or USE line's reference at most (32 bits) */
#define AW_WAYPOINT_USES 4         /* USE lines before one point at most (ROUTE-SWITCH-PRESS-77) */
enum {AW_WAYPOINT_FIND_NONE,AW_WAYPOINT_FIND_NPC,AW_WAYPOINT_FIND_DOOR};
typedef struct {
    int line;                      /* the lines read so far */
    int stage;                     /* 0 the schema line next, 1 the place line next, 2 the points, 3 after the FIND */
    int interior;                  /* 1 INTERIOR, 0 EXTERIOR */
    char map[AW_ROUTE_MAP];        /* INTERIOR's map */
    int points;                    /* the points read so far */
    int notes;                     /* the NOTE lines of the last point so far */
    int notes_all;                 /* the NOTE lines of the file so far */
    char title[AW_WAYPOINT_TITLE+1];   /* its TITLE ("": none) */
    int ground;                    /* the FOLLOWGROUND on line's number (0: none; the walk follows the ground all the same) */
    int find,find_line;            /* the FIND line's kind (AW_WAYPOINT_FIND_, NONE: none) and its number */
    unsigned long find_ref;        /* its reference (0: by its record id) */
    char find_id[AW_WAYPOINT_FIND_ID];   /* its record id ("": by its reference) */
    /* ROUTE-SWITCH-PRESS-77: the USE lines before the next point so far, the file's, the last one's number, and the
     * last one's target (its reference, or its record id when that is 0) */
    int uses,uses_all,use_line;
    unsigned long use_ref;
    char use_id[AW_WAYPOINT_FIND_ID];
} aw_waypoint_read_t;
/* a FIND kind's word: "npc", "door" ("" none) */
const char *AW_WaypointFindWord(int kind);
/* 1 when NAME is a waypoint file's name (1 to 39 of A-Z a-z 0-9 - _) */
int AW_WaypointNameOk(const char *name);
/* WORD, NAME or NAME.awpoint (the ending in any case), as its NAME into STEM (AW_WAYPOINT_NAME bytes): 1 a name */
int AW_WaypointStem(const char *word,char *stem,int size);
void AW_WaypointReadBegin(aw_waypoint_read_t *w);
/* the file's next LINE as fgets reads it (its line end there or not): 1 a point (AT), 2 a note of point w->points (its
 * text into NOTE, AW_WAYPOINT_NOTE+1 bytes, when NOTE is not NULL), 3 a USE of point w->points+1 (its target in
 * w->use_ref, w->use_id), 0 neither (the schema, the place, a comment, a blank line), -1 refused (WHY "line N: ...";
 * nothing of the file may be walked) */
int AW_WaypointReadLine(aw_waypoint_read_t *w,const char *line,long at[3],char *note,char *why,int size);
/* the file's bytes counted as dbg goto waypoint reads them, N bytes at a time from H (AW_WAYPOINT_HASH0 first):
 * FNV-1a, 32 bits, printed on its start line so a run's record names the very file it walked (tools/awpoint.py
 * fnv1a, tools/waypoint_presets.py) */
#define AW_WAYPOINT_HASH0 2166136261UL
unsigned long AW_WaypointHash(unsigned long h,const char *bytes,int n);
/* after the last line: 1 when the file held its place and a point; 0 refused (WHY) */
int AW_WaypointReadEnd(const aw_waypoint_read_t *w,char *why,int size);

/* THE ROUTE INDEX (DBG-READMAP-ROUTE-77; docs/WAYPOINT_PATHS.md "Names and the index"): index.txt beside the
 * waypoint files, written by the tools only (tools/waypoint_index.py add: the Toolkit map page's save, the presets'
 * add): plain ASCII, LF line ends, the first line AW_WAYPOINT_INDEX_HEAD, # a comment, then one route a line, its
 * fields apart by TABs, the line at most AW_WAYPOINT_INDEX_LINE bytes (waypoint_index.LINE_MAX):
 *   id (r001, r002 ..., never used again), file (NAME.awpoint, at most 30 characters), title (at most 80), from, to
 *   (at most 64 each), replaces (the id this route revises, or empty), description (at most 256)
 * dbg goto waypoint takes a route by its id, its file's name or its title (case not counted); by its title the newest
 * line (the highest id) that no other line replaces, the newest of that title when every one is replaced
 * (waypoint_index.find_title). A longer line than the writer writes keeps its id and file (the first fields) and is
 * never matched by its title. */
#define AW_WAYPOINT_INDEX "index.txt"
#define AW_WAYPOINT_INDEX_HEAD "# awpoint index v1"
#define AW_WAYPOINT_INDEX_LINE 512
#define AW_WAYPOINT_INDEX_FIELDS 7
enum {AW_WPI_ID,AW_WPI_FILE,AW_WPI_TITLE,AW_WPI_FROM,AW_WPI_TO,AW_WPI_REPLACES,AW_WPI_DESCRIPTION};
/* WORD as an index id (r and 3 to 6 digits, as waypoint_index.ID): 1 and its number in *N */
int AW_WaypointIndexId(const char *word,unsigned long *n);
/* LINE (an index line as fgets read it, its line end cut here) split at its TABs, in place, into FIELD (up to
 * AW_WAYPOINT_INDEX_FIELDS; the rest ""): the fields found, AW_WAYPOINT_INDEX_FIELDS+1 when it has more; 0 a
 * comment, a blank line or the head */
int AW_WaypointIndexFields(char *line,char **field);
/* THE LIST, A PAGE AT A TIME (WAYPOINT-LIST-CONSOLE-OVERFLOW-77; docs/WAYPOINT_PATHS.md "The list"): dbg goto
 * waypoint list [WORD ...] [N] says the index's routes AW_WAYPOINT_LIST_PAGE at a time, so every route of a full
 * library can be read in the console, whose buffer keeps CON_TEXTSIZE 16384 characters (console.c: 431 rows at 38
 * columns, 210 at 78) and is never made bigger for it. Before, every line was said at once: the 239 routes of
 * v0.0.77 are about 31 KB, 1053 rows at 38 columns, and only the last hundred or so stayed. The routes of a page
 * of 20 take at most 98 rows of the library at 38 columns; the route line is bounded below (302 characters with its
 * "goto: waypoint list: ", so at most 17 rows), so a page of any index fits in the buffer (tests/test_waypoint.py
 * WaypointList).
 *   N, a whole number last (1 to 5 digits): the page, 1 the first and the default; past the last: said so
 *   WORD ...: the words before it, one space between them (or one quoted word), the filter: only the routes that
 *     hold it, case not counted, in their title, from, to, file's name or the places they pass (the description
 *     after its "through ", as tools/public_routes.py describe writes it), counted and paged among themselves;
 *     none: said so */
#define AW_WAYPOINT_LIST_PAGE 20
#define AW_WAYPOINT_LIST_FILTER 80    /* a filter's characters at most (a title's) */
#define AW_WAYPOINT_LIST_SAID 400     /* a line of the list at most, its end byte included */
/* the N WORDS after "list" into FILTER (AW_WAYPOINT_LIST_FILTER+1 bytes, "" none) and *PAGE: 1, or 0 refused (WHY) */
int AW_WaypointListArgs(int n,char **words,char *filter,int *page,char *why,int size);
/* one route line of the index (FIELD as AW_WaypointIndexFields split it, CUT: the line was longer than
 * AW_WAYPOINT_INDEX_LINE) on the list's way: when FILTER holds it, *MATCHED counted on, and when that count is on page
 * PAGE, the line said into OUT (after "goto: waypoint list: "): id (7 at most), file (30), "title" (80, "..." when
 * it or the line was cut), from and to (64 each), the route it replaces (7), each at most what the index allows it.
 * 1 said, 0 not */
int AW_WaypointListRoute(char **field,int cut,const char *filter,int page,int *matched,char *out,int size);
/* the list's last line into OUT (after "goto: waypoint list: "): which routes of how many the page holds (with FILTER:
 * of the ROUTES in the index), the page of how many, and the command for the next page; a filter that kept none, a
 * page past the last and an index of no route said so */
void AW_WaypointListEnd(int routes,int matched,int page,const char *filter,char *out,int size);

#endif
