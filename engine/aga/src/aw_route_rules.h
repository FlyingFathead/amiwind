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
 * AW_DbgRouteBegin for the new place. 0 when full. */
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

#endif
