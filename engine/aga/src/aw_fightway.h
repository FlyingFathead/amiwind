/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fightway.h: a fighter's way to its target over the path grid of its room (ARCHER-WAITS-UNDER-PLAYER-79).
 *
 * A walking fighter's chase (aw_combat.c think, aw_npcpath.c) goes straight at its target on the level and looks at most
 * eight cells of 16 units round itself when it stalls. A target on another floor is straight ahead of it only on the
 * map: in the Andrano Ancestral Tomb a skeleton archer ran to the spot under the player, 96 units below him, found no
 * way, fled for a second, stood three and ran there again, for as long as the player stayed, while the room's own path
 * grid led up the stairs to him in 542 units.
 *
 * The original's rules (OpenMW 0.51, apps/openmw/mwmechanics/aicombat.cpp; our own code, nothing copied): a fighter in
 * its weapon's range and in sight stands and strikes or shoots, and needs no way at all; else it walks the way planned
 * from where it stands to its target, which takes the stairs; with no whole way it goes to the end of a straight walk
 * toward the target that lies within its weapon's range of it (for a bow nearly always) and stays there; only when that
 * fails too does it flee. So with no way at all an archer stays near or under its target there as it does here, and here
 * it is the whole way that was never asked for.
 *
 * The rule here, for a walking fighter in a room (an interior) with a path grid (id1/path-grids.lut, aw_pathfind.h);
 * a flyer and a swimmer keep their own way (aw_combat.c think returns before it):
 *  - ASK: its target is out of sight and its feet are on another floor (more than AW_WAY_FLOOR above or below its own):
 *    it walks the grid at once; LOST: the straight walk found no way, whatever the sight: the grid before the flight.
 *  - the way starts at the grid point nearest to it on its own floor that its box goes straight to (the nearest one
 *    when none is clear) and ends at the reached point nearest to the target on the target's floor. One on the floor
 *    below the target is no end, however near: that is the spot under him. No such point, or it stands at it already: no
 *    way (the caller's straight walk, or its flight, as before).
 *  - AW_WAY_KEPT points of it are kept; at each point it comes to a second or more after its last plan it is planned
 *    anew from there, so it follows a target that moves. At the end, and (a way taken for the sight alone) once it sees
 *    its target on its own floor with the line clear for its box, the straight walk takes over.
 *  - at most AW_WAY_TRIES ways to one end in a row: then the flight, as before.
 * In range and in sight it strikes or shoots from wherever it is: the fight's own rules come first (think: ready), and
 * nothing is asked or planned.
 *
 * Cost: none while a fighter has its target on its own floor or in sight (one test and one short call at each of its
 * thinks). The grid of the room is read at the first question in it (one file opened, one grid: 24 points in the median
 * room, 217 in the largest) and held until the map changes: 28 bytes a point and 3 a link, 2 KB for that tomb's 58
 * points, 8 KB at most. A plan is one search over the room's points (all of them, 58 in that tomb), from memory, at most
 * one a second for each fighter (AW_WAY_EVERY). Outdoors nothing of this runs.
 * AW_WAY_FRAME spreads the search itself: all the fighters together go on from no more than that many points in a frame.
 * It is a weight and no bound on the work of a frame: a plan also goes over the whole grid once for its start
 * (AW_RouteNearest, when it starts from where the fighter stands), once to clear the search (AW_RouteSearchBegin) and
 * once for its end, so 434 looks at the 217 points of the largest grid come before the first point is searched; these
 * three are only charged at a fixed rate. Counted on a grid of that size (217 points, 650 links): 325 square roots and
 * 1,020 steps of the heap for a whole search. Its time has not been measured on a machine. A grid of up to AW_WAY_FRAME
 * points is searched at once. A larger one is
 * searched over 4 or 5 of its fighter's turns, one fighter's at a time: until its way is there a fighter walks on as it
 * did, one whose walk is lost stands (AW_WAY_WAIT), and one on its way goes on to the next kept point and is planned
 * anew from there. */
#ifndef AW_FIGHTWAY_H
#define AW_FIGHTWAY_H

struct edict_s;
#define AW_FIGHTWAY_SLOTS 16     /* aw_combat.c FIGHTS */
#define AW_WAY_FLOOR 32.0f       /* feet farther apart in height than this stand on two floors (a body is 33 high) */
#define AW_WAY_TRIES 2
#define AW_WAY_KEPT 16
#define AW_WAY_EVERY 1.0f        /* seconds between two plans of one fighter, at least */
#define AW_WAY_LOOK 0.5f         /* and between two looks at a clear line (the fight's own sight test's time) */
#define AW_WAY_FRAME 64          /* the weight of all the fighters' searches in one frame of the game (Cost, above) */
#define AW_WAY_LEAST 32          /* what a search counts for at least: two start in one frame at most (up to 7 traces) */
#define AW_WAY_IDLE 0.5f         /* seconds after which a search its fighter left alone is another's to replace */
/* what the chase asks: only the way under way, a way when there is one, or one because the walk is lost */
enum {AW_WAY_KEEP,AW_WAY_ASK,AW_WAY_LOST};
/* the answers: no way; on it; it was just taken; it just ended (the straight walk from here); to LOST alone: it is being
 * searched for over the next frames, or waits for another's search: stand, and ask again */
enum {AW_WAY_NONE,AW_WAY_ON,AW_WAY_TAKEN,AW_WAY_DONE,AW_WAY_WAIT};
/* The way of the fighter E of fight slot SLOT to its target T. SIGHT: E sees T now. On AW_WAY_ON and AW_WAY_TAKEN the
 * point to walk to is in GOAL (its floor's height in GOAL[2]); GOAL is left alone otherwise. LOST on a way gives it up
 * (AW_WAY_NONE). */
int AW_FightWay(int slot,struct edict_s *e,struct edict_s *t,int ask,int sight,int goal[3]);
/* slot SLOT has no way and no tries behind it (a fight's start, a strike in reach, a flight's end); -1: every slot, and
 * the room's grid freed (a new map) */
void AW_FightWayForget(int slot);
/* for dbg combat: plans made, ways taken, points walked to, ways ended, ways given up, questions with no way, the most
 * weight charged in one frame (Cost, above), the grid's points and the bytes held */
enum {AW_WAY_PLANS,AW_WAY_TAKES,AW_WAY_POINTS,AW_WAY_ENDS,AW_WAY_GIVEN_UP,AW_WAY_REFUSED,AW_WAY_PEAK,AW_WAY_GRID,
      AW_WAY_BYTES,AW_WAY_COUNTS};
void AW_FightWayCounts(unsigned long out[AW_WAY_COUNTS]);

#endif
