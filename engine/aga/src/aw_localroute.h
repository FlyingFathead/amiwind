/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_localroute.h: the local route search (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): the way a walker takes round terrain and
 * objects near it (a tree on a hillside, a post with a rope, a rock field, a slope too steep, a dead end), judged by
 * the player's own movement, step by step on a lattice round him, before he walks it. aw_localroute.c has no engine
 * dependencies (tests/aga_localroute_test.c); the engine answers its probes (aw_pathfind.c lr_floor and lr_sweep: box
 * traces of the player's standing hull, nothing moved, no trigger touched) and walks the route (aw_interact.c, the
 * LOCAL stage of `dbg goto ... path` and `dbg interact ... path`).
 *
 * THE SEARCH. A lattice of AW_LR_STEP units, SIZE x SIZE points, centred on the player (a way may lead away from the
 * goal first: a U of rocks, a fence corner). A* over its eight neighbours (no corner cut: a diagonal needs both side
 * steps open), from the player's own place to the goal's REGION: within REACH of the goal (its height counted when it
 * is known: another floor above or below is not the goal), or, the goal outside the lattice, every point the plan's
 * PROGRESS nearer to it. The cost of a step: its run, its climb (AW_LR_CLIMB), half again next to something that
 * closed a step (AW_LR_NEAR), up to AW_LR_STEEP_COST more on ground steeper than AW_LR_EASY_RISE, AW_LR_OBJECT_COST
 * times its run more onto an object's top instead of the land (a rock, a roof: the probes say which); the estimate
 * left:
 * the level distance to the region, counted AW_LR_GREED times (a weighted A*: the route found costs at most that many
 * times the cheapest, and the search looks along an obstacle for its end instead of filling the ground behind it).
 *
 * A STEP from point A (standing, the box's origin at height ZA) to its neighbour B, as tools/walk_route.py Ground.edge
 * judges it and the player's movement takes it (sv_phys.c SV_WalkMove, STEPSIZE 8.5, quakedef.h AW_WALKABLE_Z 0.69):
 *   1. the floor at B: the box dropped from ZA + RISE to ZA - RISE (RISE: the step height or the steepest walkable
 *      slope over the run, the larger, AW_LR_RISE_MARGIN more): none in that range is a drop (or a climb) the walk
 *      does not take; a floor steeper than AW_LR_WALKABLE_Z is steep; under water at the box's middle, water; outside
 *      the collision loaded now, not loaded; the box's top in a solid, solid. The range the step height wider beyond
 *      RISE (LOCALROUTE-SLOPE-THEN-LIP-76: a walkable slope and a step one after the other, up a ramp onto a ledge):
 *      the box in a solid, it is dropped once more from ZA + RISE + the step height; in a plan without drops (DROPS
 *      below) the first drop looks down to ZA - RISE - the step height (the first floor it meets is the same, so
 *      within RISE nothing changes and past it no probe is added); a walkable floor found past RISE so is B's and is
 *      judged by rule 4 alone, a steeper one is steep;
 *   2. the rise ZB - ZA within the step height or the walkable slope over the run (walk_route SLOPE_RISE), or within
 *      that and the step height more, B's floor found past it in rule 1;
 *   3. the box raised at the lower point to the higher one's height (+ AW_LR_LIFT), then swept level to the other
 *      point: anything it meets (the map's walls, rocks and trunks, a brush model, a rope between two posts) closes
 *      the step. A step met before is not traced again (both ways: the traces are the same);
 *   4. a rise past the step height between A and B taken only as the walk takes it (LOCALROUTE-LIP-BETWEEN-POINTS-76):
 *      the step move climbs at most the step height at once (sv_move.c SV_StepMove: up STEPSIZE, across, down), a
 *      floor that climbs more only as a slope or a stair. The floor between the two ends probed at the middle (the box
 *      dropped there as in 1, from the higher end's height), each half judged so again, down to a run of
 *      AW_LR_LIP_RUN: a rise past the step height within that run is a lip the step move does not climb (at most the
 *      walkable slope over AW_LR_LIP_RUN, 0.26, of it the floor's own climb), and closes the step as a rise; a middle
 *      with no floor in range closes it as a rise too, a solid one or one under water as that. Only a step whose ends
 *      lie more than the step height apart is probed (a diagonal step rises up to 11.86 by 2, one of the widest lattice
 *      up to 16.8 and 23.7), and a diagonal step one of whose corner points lies more than the step height under its
 *      higher end (the box between can come off a raised floor's edge down onto the floor beside it, a dip the walk
 *      steps down into and not out of; a dip along a straight step, a trench wider than the box across it, is not
 *      probed). A step that rises past the walkable slope's rise over its run (rule 1's wider range) is taken only
 *      where every middle probed is a walkable floor (a slope that steep slides him back; a lip within the step height
 *      the step move climbs): up to v0.0.76-dev3 rule 2 took such a step whole, and a route crossed a lip between its
 *      points that the walk does not climb (Arkngthand, Hall of Centrifuge, map ri0affe0bf72: from the ramp,
 *      ex_dwrv_wall40 reference 468521, onto the bridge, ex_dwrv_bridge10 468519, over a lip of 8.52 to 10.89 at the
 *      ramp's top); and refused the steps up the ramp's slope over the lip where it is within the step height (8.0 to
 *      8.5, x -258 to -247 local): of the lattices 8 apart none crossed it, of the one 16 apart only one whose points
 *      fell in those 11 units: of six places on the ramp's top tested, from three no way was planned at all and from a
 *      fourth only part of the way.
 * A point is stood on once a step reaches it; a step refused from one neighbour never closes the point for the others
 * (a slope refused from below may be reached along it from the side: unlike aw_npcpath.c's flood, which marks a cell
 * seen before its step is judged).
 *
 * THE BUDGET (aw_npcpath.c's precedent): AW_LocalSearchRun traces at most BUDGET probes a call (the engine gives it
 * AW_LR_FRAME_TRACES a frame; the last step judged in it may run past by its own probes, at most AW_LR_STEP_PROBES less
 * one) and the plan's LIMIT a plan (past by as much; AW_LocalPlanTraces): AW_LR_PLAN_TRACES on the two lattices
 * AW_LR_STEP apart, and on the widest, the last one tried, AW_LR_POINT_TRACES for each of its points, enough to search
 * all of it (GOTO-LOCAL-SEARCH-PROBE-CAP-77). A plan that reaches its limit before its search ends is SPENT: its words
 * say so, apart from a lattice searched to its end with no way. Up to v0.0.77-dev2 every plan stopped at 3000 probes,
 * about 300 points expanded of the widest lattice's 4096, and said "no way": in Balmora, beside the strider port (map
 * balmora, Exterior, cell -3,-3, local -257 -1467 120, global -21510 -18156 480), the first point of a drawn route lay 32
 * units east on the port's top (its height in the file the ground's under it, the walk following X and Y), whose way up
 * goes round the port and up its ramp, about 1000 units, and all three lattices ended "no way" at 3000 probes each;
 * searched to its end, the widest finds it (tests/test_local_route_world.py StriderPort, natively walkway_ramp in
 * tests/aga_localroute_test.c). AW_LocalNextLattice orders the lattices: the 72 by 72 one after the 48 by 48 one only
 * when that one's search met its edge or its goal lay past it (the same points the same spacing apart round the same
 * start, the same goal's reach: inside the edge it expands the same points in the same order, its probes the same; up to
 * v0.0.77-dev2 such a second plan repeated the first one's 3000 probes exactly), else the widest next.
 * THE COST OF A POINT: a step's raise (rule 3) is not traced where the lower point's own floor probe already dropped the
 * box through that height (its column kept clear up to the top it was dropped from, to 1/AW_LR_CLEAR_UNIT: the same box
 * through the same space, the trace the same both ways). The lattice, its queue and the route are one block allocated
 * when the search begins (AW_LocalSearchBytes) and freed at the run's end; nothing is allocated during the search.
 *
 * FAILED APPROACHES (AW_LR_FAILS): a stall on a local route leaves where the player stood and the way he faced; a step
 * from within AW_LR_FAIL_NEAR of that place in that heading (within 45 degrees) is refused without a trace in every
 * later plan (the same place from another side stays open). A person's or creature's stall expires after
 * AW_LR_BEING_SECONDS; the map's or an object's lasts while the scene does. The estimate left from a route's end
 * counts AW_LR_FAIL_COST for each failed approach its straight line to the goal runs through (never a line through
 * ground known blocked as if it were open).
 *
 * THE ROUTE. The lattice points from the player to the region's point popped first (FOUND), else, when the lattice has
 * no way there within the plan's traces, the reached point with the least route length plus estimate left that is at
 * least AW_LR_GAIN nearer the goal (PARTIAL: walked, then the next plan from there), else NONE (a larger lattice, then
 * the run stops with the area searched and what closed it). Straightened without a trace: a stretch keeps going
 * straight while the lattice line under it crosses only steps found open.
 *
 * THE LAND BEFORE AN OBJECT'S TOP (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75). Off the path grid the walk crosses open land
 * strewn with rocks and stones; many of them have a walkable side, and the search, heading for a goal far past its
 * lattice, climbed them: east of Seyda Neen the walk to the crossroads signpost went up the west side of the big rock
 * east of the town (reference 251586, up to 530 original units over the land) and, its east side a cliff, ended its
 * partial plans on its top with no way on: two lattices with no way, then the widest one down its far side, or, the
 * ground loaded 350 units round the plan's start, no way at all (planned on a build's collision as here,
 * tests/test_local_route_world.py; natively, tests/aga_localroute_test.c seyda_rock). An object's top is a place the
 * walk must come down from again; the land goes on.
 * So a step onto an object costs AW_LR_OBJECT_COST times its run more, and a partial plan's end on one counts
 * AW_LR_OBJECT_END more: the way keeps to the land and goes round the objects in it (as the road there does round that
 * rock), and an object is still crossed where there is no land (a dock, a bridge, a roof the goal is on).
 *
 * LEDGES (WALK-FALLS-OFF-RAMP-EDGE-78). A step is judged at its two ends, and a straight stretch crosses steps between
 * points up to half a step off them, so a place between them that holds no one was not seen: in Arkngthand's Hall of
 * Centrifuge (map ri0affe0bf72, Interior, local -208 522 332) the ramp has a strip 8 units wide along its edge, too
 * steep to stand on, with nothing under its far side; the route's stretch ran over the strip's corner between two good
 * points, the walk cut the bend behind it over the strip, slid, and fell 270 units. A LEDGE (AW_LocalLedge) is a place
 * with no floor within AW_LR_LEDGE_DROP, or one too steep to stand on, not above the walker, with no floor within that
 * under one of the eight places AW_LR_LEDGE_SIDE round it: he slides down it and off. A steep floor with floor all
 * round it (a bank, a rock's side) is none.
 *   The route: before a plan's route is handed back, each stretch is looked at every AW_LR_LEDGE_RUN, and the bend it
 * leaves along a cut of AW_LR_BEND_CUT (wider than the walk's least, below), where a lattice point beside the place was
 * found too steep (F_STEEP; elsewhere nothing is probed). A stretch over a ledge is taken shorter;
 * a single step over one is closed and the way searched again, the steps judged before kept (no probe twice), at most
 * AW_LR_LEDGE_PLANS times and AW_LR_LEDGE_TRACES probes a plan (over the plan's own limit; an unlooked-at rest is as
 * the steps found it). Where closing them leaves no way, or only part of one that went all the way, or the plan's probes
 * are spent before it has found one, they are opened again and the route is one there was (LEDGE_KEPT counts such
 * steps): a walk is never refused for a ledge. That last search (REPLAY) takes no probe: it goes over the steps judged so
 * far alone, the first search's all among them, so it ends at least as well as that one did. Drop steps, slides and swum
 * steps are taken on purpose and are not looked at.
 *   The walk: within AW_LR_LOOK of a bend the steering point lies past it and the walk cuts the corner; the cut is
 * looked at the same way each frame (AW_LocalBend; nothing on a straight), and over a ledge the steering point is taken
 * half as far on, and half again, down to AW_LR_BEND_LOOK: close along the route round the bend, never back to it.
 * More than AW_LR_BEND_OFF beside the line (a fight that held the walk took him there) the way back to it is looked at so
 * too: nobody planned it.
 *
 * DROPS (GOTO-NO-DROP-TO-LOWER-FLOOR-76), only in a plan that asks for them (AW_LocalSearchDrops; every other plan is
 * as above): for a target that no place on the player's floor can use, on a floor below. A step whose floor probe
 * finds no floor (a drop) is probed once more from the same top, down by LOOK: a walkable floor there no deeper than
 * the fall the player survives (MOST, the caller's, from the game's fall rule) makes a DROP STEP, one way, down only.
 * The box is swept level over the edge at A's height (the walk off the ledge); the fall below B is that probe's own
 * trace. Its cost is its run, its height (AW_LR_CLIMB) and AW_LR_DROP_COST, so a stair near by is taken instead; the
 * estimate left of a point stood on above LAND_HI counts its height over it too (a stair down and a drop each cost the
 * height they go down), so the floor round the goal above it is not searched before its edges (a wide upper floor:
 * without it the plan's 3000 probes went round the goal over the target). A floor deeper than MOST closes the step as too deep to fall (AW_LR_FALL; the shallowest such landing is kept for the
 * refusal's words). The region is then the floor the target is used from: any point stood on with the box's middle
 * between LAND_LO and LAND_HI (the caller's stand rule), reached by a drop or a stair: FOUND. The goal's own reach on
 * the player's floor is no end (the target is not used from there); a goal outside the lattice still ends a plan part
 * of the way when the progress region is reached. A lattice point holds one height, so the floor under an overhang is
 * reached by no plan that stood on the overhang first: the landing ends the plan, and the walk plans on from where he
 * lands. The route is never straightened across a drop step: its top and its landing are route points (DROP_AT is
 * the top's index; DROP_FROM and DROP_TO the two points).
 *
 * SLIDES (GOTO-WAYPOINT-BELOW-NO-DROP-77), in a plan with drops only: a floor too steep to stand on (OpenMW's
 * sMaxSlope 46 degrees; here AW_LR_WALKABLE_Z) holds no one; he slides down it until he lands on a walkable floor, off
 * the ground all the way (sv_phys.c: no FL_ONGROUND on it). So a step from a point stood on onto such a floor no higher
 * than his is a SLIDE STEP, one way (the point slid on: never an end, never a partial plan's end, never on a straight
 * line of the route); from a point slid on only down: onto a floor too steep at least AW_LR_SLOPE_RISE x run x 0.707
 * lower (within 45 degrees of the fall line at the walkable limit, never across the slope), onto a walkable floor no
 * higher (the landing), or a drop step off it (a floor too steep found by a drop step is slid on too). Climbing such a
 * floor stays closed as steep, as in every plan. A new kind of step for plans with drops only: in a plan without drops
 * every step onto such a floor is closed as steep, as before (the STEEP rule there is unchanged; slide_down's plans
 * without drops in tests/aga_localroute_test.c). The fall is counted at the landing, from the point stood on the slide
 * began at (the height fallen since he left the ground, aw_move.c player_fall), deeper than MOST refused as too deep to
 * fall; the box is swept as in rule 3 (no rule 4: no walk climbs it). Cost: its run and its height, AW_LR_DROP_COST on
 * the step onto it once. In the route a slide that lands more than a step lower is the route's drop (DROP_FROM the point
 * it began at, DROP_TO its landing, the points slid on between not walked); a shallower one stays route points. Up to
 * v0.0.77-dev3 a floor too steep closed every step onto it, in a plan with drops too: the way down a slope too steep
 * to walk to the land at its foot was never planned (r010's walk at Molag Amur, map vf0944, a slope of 47 to 50
 * degrees down to the land; q017's in Balmora, a raised floor's edge too steep above the floor its point is on).
 *
 * THE BACK-OUT (WALK-WEDGED-BALMORA-CAIUS-77). A plan with no way on its widest lattice leaves the player where the walk
 * took him; in a pocket (a house wall and a hillside too steep to walk, every step from his place closed) no plan from
 * there ever finds one. His TRAIL is the way he came: the places he stood on (the box's origin, on the ground) while the
 * walk ran, a point each AW_LR_TRAIL_STEP on the level, the newest AW_LR_TRAIL of them (a place more than
 * AW_LR_TRAIL_JUMP from the newest starts a new trail: a teleport, a load). The back-out walks it back, newest point
 * first, each step judged by the rules above (AW_LocalStep from where the way back stands, at most AW_LR_STEP long, on
 * the straight line to the trail point). Where the way back starts: where he is stuck, or, his box there in a solid by
 * the probes (a zero-length sweep at AW_LR_LIFT over it), the first place clear of it in the order the walk's own
 * unstick tries them (sv_phys.c SV_CheckStuck: 0 to 17 units up, and a unit to either side on x and on y), one probe
 * each; none clear: AW_LR_BACK_CLOSED, solid (up to v0.0.77-dev3 the way back was judged from inside the solid, and its
 * first step closed 0 units back: r010's stall at the foot of a rock at Molag Amur, map vf0944, his box 3 units into
 * it). It looks at each point it reaches at least AW_LR_BACK_CLEAR from where he was
 * stuck for another way open: AW_LR_BACK_LOOK walked so along one of the 8 headings 45 degrees apart, none within
 * AW_LR_BACK_APART of the way into the pocket (toward the newer point) or of the way on back (toward the older one).
 * The first such point is the pick (AW_LR_FOUND; the way back to it, from where he was stuck, in ROUTE), from where the
 * walk plans again to its goal. AW_LR_NONE (WHY): a step of the way back closed (he came in by a way he cannot walk back:
 * down a slope too steep to climb, off a ledge), the trail walked back to its end with no other way open from any of
 * its points, no trail, or AW_LR_BACK_TRACES probes spent. AW_LocalBackRun traces at most BUDGET probes a call (past
 * it by one step's own at most, AW_LR_STEP_PROBES less one); nothing is allocated.
 *
 * SWIMS (ROUTE-WALK-SWIM-POINT-NO-WAY-77), only in a plan that asks for them (AW_LocalSearchSwim; every other plan is as
 * above, deep water closing its steps): the player swims where the box's middle is under water (sv_phys.c SV_CheckWater
 * waterlevel 2: sv_user.c SV_WaterMove, no gravity, no ground hold, aw_walk.c AW_WalkPlayer), and at the walk's level
 * view (pitch 0, no up key) a swimmer keeps his depth (aw_spawn.c, SWIM-PLAYER-DOES-NOT-STAY-AT-DEPTH-68). So a point
 * whose floor probe finds water there, or no floor within the step's range, is SWUM (F_SWIM) when the box's middle and
 * the point of his feet (AW_LR_SWIM_FEET under it: SV_CheckWater reads the feet first, then the middle) lie in water (the
 * water probe's water or slime, never lava: LAVA.md, it is walked on) at the plan's SWIM HEIGHT: the water's surface less
 * AW_LR_SWIM_DEPTH, or the start's own height when the plan starts in the water (the depth he swims at), or the bed's
 * where it lies higher (a swimmer rides up a bank: sv_phys.c SV_FlyMove clips along it); the box is clear there (the
 * floor probe dropped it through that height, or one more probe drops it on down to it from the same top). A step
 * between two points, either swum, is judged by rules 2 and 3 (the swim's levels a step apart at most; out of the water
 * up a bank or a step within rule 2: the step move takes a swimmer up, sv_phys.c SV_WalkMove with waterlevel); rule 4's
 * middle on a liquid (the floor probe's WATER: water, slime or lava) or with no floor in range is swum only where he
 * swims by the same check, at the higher of its floor and the lower end's height, and is judged by its kind otherwise.
 * A planned position is the box's middle (the box is symmetric, 16.625 over and under it): at the swim height, 1 under
 * the surface, both points SV_CheckWater needs for waterlevel 2 are wet in water deeper than the box, and a layer of
 * water over a dry gap (the feet in the gap) is not swum. A step from a point stood on down into the
 * water past rule 2 (off a dock, a bank) is an ENTRY, one way, down only, at most AW_LR_FALL_LOOK: the box swept level
 * over the edge at the dock's height, the fall below it the floor probe's own trace; no landing in water costs health
 * (aw_move.c player_fall), so no fall limit applies. A swum step costs AW_LR_SWIM_COST times its run (the time it
 * takes: the land first where it is no longer), an entry its height more. A swum point is never a drop's top or landing (DROPS), never
 * the floor a plan with drops ends on, never straightened across to the land: the shore's points stay route points.
 *
 * THE CORRIDOR (ROUTE-WALK-DETOUR-LEAVES-LINE-77), only in a plan that asks for it (AW_LocalSearchCorridor: a waypoint
 * walk's leg from the point before to the next one, its DRAWN LINE): a step to a point farther than HALF from that line
 * segment (level) is closed, no probe traced, unless the point lies nearer the line than the one it is taken from (a
 * plan started outside walks back in). It constrains the SEARCH: the plan's points (the box's middle at each), never
 * where the walk carries him between them or off them, nor a plan without it (a grid route's leg, the recovery's: the
 * walk's own lr_shape). HALF is AW_LR_CORRIDOR_HALF, chosen from the lattices and the player's box: four
 * of the widest lattice's spacing, so beside an obstacle centred on the line a row of lattice points lies inside the
 * corridor with the box (7.32 to its side) clear of the obstacle whenever the obstacle is at most 2 x (64 - 7.32 - 8) =
 * 97 across on the lattices 8 apart (2 x (64 - 7.32 - 16) = 81 on the widest): 390 and 325 of the original's units, a
 * tree, a rock, a cart, a hut's corner. Up to v0.0.77-dev5 a plan's way round went wherever its
 * lattice reached (the widest 1008 across): r129's walk up Red Mountain left its leg by 520 and died there. A way that
 * needs more is no way: the plan ends with its corridor's closed steps counted, and WALL says what closed the step from
 * the popped point nearest the goal most toward it (an object met first, else the kind of ground), the walk's blocked
 * line names it first (aw_interact.c lr_no_way; a placed model a ray along that step found, never named by the probe,
 * always as a candidate: aw_pathfind.h AW_PathfindLocalWall). */
#ifndef AW_LOCALROUTE_H
#define AW_LOCALROUTE_H

#define AW_LR_STEP 8.0f            /* lattice spacing (map units: tools/walk_route.py LATTICE 32 original units) */
#define AW_LR_STEP_HEIGHT 8.5f     /* sv_phys.c / sv_move.c STEPSIZE */
#define AW_LR_WALKABLE_Z 0.69f     /* quakedef.h AW_WALKABLE_Z: a floor whose normal is at least this upright */
#define AW_LR_SLOPE_RISE 1.0487f   /* sqrt(1 - 0.69^2) / 0.69: the rise per run on the steepest walkable floor */
#define AW_LR_EASY_RISE 0.7002f    /* tan 35 degrees: steeper, a step costs more (walk_route EASY_RISE) */
#define AW_LR_RISE_MARGIN 0.5f     /* the floor probe's range past the rise a step may take */
#define AW_LR_SLOPE_LOWER 2.0f     /* AW_LocalSlopeFloor: a start lowered by this under a low ceiling */
#define AW_LR_SLOPE_PROBES 15      /* the most traces it takes: 6 starts, 9 rays (one and 5 on open stairs) */
#define AW_LR_LIP_RUN 0.25f        /* LOCALROUTE-LIP-BETWEEN-POINTS-76 (rule 4 above): a rise past the step height between
                                    * two points split down to this run; past the step height within it, a lip */
#define AW_LR_LIP_PROBES 16        /* the most floor probes rule 4 takes for one step (then the step is refused) */
#define AW_LR_DIP_RUN 6.0f         /* rule 4's dip: the floor probed along the step at most this far apart */
#define AW_LR_STEP_PROBES (4+2+AW_LR_LIP_PROBES)   /* the most probes one step takes: its floor (up to 3 drops under a
                                    * low ceiling, then one from rule 1's wider range up), the two sweeps and rule 4's */
#define AW_LR_LIFT 0.125f          /* the box's lift over the higher point (walk_route.py's 0.125) */
#define AW_LR_CLIMB 1.0f           /* the cost of each unit climbed or dropped (walk_route CLIMB_COST) */
#define AW_LR_NEAR 1.5f            /* a step from a point next to something that closed a step (walk_route NEAR_COST) */
#define AW_LR_STEEP_COST 2.0f      /* the most a steep step costs more (walk_route STEEP_COST), at the walkable limit */
#define AW_LR_GREED 2.0f           /* the estimate left counted this many times: the search heads for the goal first and
                                    * looks along a wall instead of filling the ground behind it (a fence corner); its
                                    * route then costs at most this many times the cheapest */
#define AW_LR_SIZES 3              /* lattices tried for one goal, each when the one before had no way */
#define AW_LR_SIZE0 48             /* points a side, AW_LR_STEP apart: 376 units */
#define AW_LR_SIZE1 72             /* 568 units */
#define AW_LR_SIZE2 64             /* AW_LR_STEP_WIDE apart: 1008 units, for a long way round (a fence's end) */
#define AW_LR_STEP_WIDE 16.0f      /* the widest lattice's spacing: a gap narrower than two of it may be missed there
                                    * (the first two lattices find it) */
#define AW_LR_FRAME_TRACES 16      /* probes a frame while a plan is searched (the keys let go meanwhile) */
#define AW_LR_PLAN_TRACES 3000     /* probes one plan on a lattice AW_LR_STEP apart takes at most, then its best point */
#define AW_LR_POINT_TRACES 8       /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: the widest lattice's probes a point: its plan takes
                                    * at most this times its points (32,768: 2,048 frames), then its best point. Measured
                                    * on the dev2 build's ground there, 6.3 to 7.5 probes for each point expanded (r010
                                    * 19,480 for 2,792, r017 8,054 for 1,079, r014 6,153 for 983, searched to its end) */
#define AW_LR_CLEAR_UNIT 4.0f      /* a point's column kept clear over it in 1/4 units (THE COST OF A POINT above) */
#define AW_LR_GAIN 32.0f           /* a partial plan's end at least this much nearer the goal (level) */
#define AW_LR_POINTS 64            /* a route's points kept (straightened); past them, the next plan */
#define AW_LR_FAILS 16             /* failed approaches remembered (the oldest replaced) */
#define AW_LR_FAIL_NEAR 12.0f      /* a step from within this of a failed approach, in its heading, is refused */
#define AW_LR_FAIL_COST 64.0f      /* the estimate left, more for each failed approach on its straight line */
#define AW_LR_BEING_SECONDS 8.0    /* a person's or creature's failed approach lasts this long */
#define AW_LR_REPLANS 8            /* plans again after a stall on a local route, for one goal */
#define AW_LR_OFF_TRACK 24.0f      /* off the route's line this far (level): plan again from where he stands */
#define AW_LR_LOOK 12.0f           /* the route followed toward a point this far on along it (at least) */
#define AW_LR_LEDGE_DROP 64.0f     /* LEDGES: no floor within this under a place is none (256 original units) */
#define AW_LR_LEDGE_SIDE 16.0f     /* ... looked for this far round a floor too steep to stand on */
#define AW_LR_LEDGE_RUN 2.0f       /* ... and along a stretch or a bend's cut this far apart */
#define AW_LR_LEDGE_PROBES 11      /* the most probes one place takes: 3 starts under a low ceiling, 8 round it */
#define AW_LR_NOT_ENDS 4          /* the points within 3/4 of a step of a goal, at most */
#define AW_LR_LEDGE_PLANS 12       /* the most steps one plan closes for a ledge, the way searched again after each */
#define AW_LR_LEDGE_TRACES 256     /* the most probes a plan's route is looked at with (16 frames) */
#define AW_LR_LOOKS_TRACES 4096    /* ... when all of it is asked to be looked at (AW_LocalSearchLooks): a long way on
                                    * the widest lattice, past floors too steep to stand on */
#define AW_LR_AGAIN_POINTS 32      /* the most points a search made again expands in a frame (few of them probe) */
#define AW_LR_BEND_LOOK 3.0f       /* the least the steering point lies on at such a bend (a frame's walk at a run) */
#define AW_LR_BEND_OFF 2.0f        /* ... or on the way back to the route from farther beside it than this */
#define AW_LR_BEND_CUT 10.0f       /* a plan looks at each bend cut from this far before it to this far after it (the
                                    * hall's turn from 64 starts, walked at 2 to 4 a frame: at 10 at most a quarter of a
                                    * unit over the strip's edge; at 8 one route of 64 over it, at 6 two) */
#define AW_LR_OBJECT_COST 2.0f     /* a step onto an object's top (not the land) costs this many times its run more */
#define AW_LR_OBJECT_END 128.0f    /* a partial plan's end on an object's top counts this much more: the next plan
                                    * starts on the land, not on a rock's top with no way down toward the goal */
#define AW_LR_DROP_COST 64.0f      /* a drop step costs this much more than its run and its height (DROPS above) */
#define AW_LR_FALL_LOOK 512.0f     /* a drop's floor is looked for this far down at least (2048 original units) */
#define AW_LR_SWIM_DEPTH 1.0f      /* SWIMS: the box's middle this far under the water's surface (waterlevel 2 needs it
                                    * under; walked in off a beach he swims from where it first dips under) */
#define AW_LR_SWIM_FEET 15.625f    /* SWIMS: the point of his feet under the box's middle, as SV_CheckWater reads it
                                    * (sv_phys.c: the box's bottom, 16.625 under the middle, plus 1) */
#define AW_LR_SWIM_COST 1.5f       /* SWIMS: a swum step costs this many times its run: the time a unit swum takes (sv_user.c
                                    * SV_WaterMove, 0.7 the speed); under AW_LR_GREED, so a plan in the water still heads
                                    * for its goal (at walk_route's 4 a plan across open water spent its 3000 probes
                                    * within 160 units of its start) */
#define AW_LR_CORRIDOR_HALF 64.0f  /* THE CORRIDOR: a waypoint leg's search constrained to this either side of its drawn
                                    * line (256 original units: 4 x AW_LR_STEP_WIDE; the plan's points only) */

/* what closed a step (or opened it): the line's counts. AW_LR_FALL: a floor below the edge deeper than the player
 * survives (DROPS above). AW_LR_CORRIDOR: a step out of the drawn leg's corridor (THE CORRIDOR above) */
enum {AW_LR_OPEN,AW_LR_SOLID,AW_LR_STEEP,AW_LR_DROP,AW_LR_RISE,AW_LR_WATER,AW_LR_UNLOADED,AW_LR_FAILED,AW_LR_CORNER,
      AW_LR_FALL,AW_LR_CORRIDOR,AW_LR_KINDS};
const char *AW_LocalKindName(int kind);

/* the engine's probes, in the scene's units, the box's origin (its middle) given and answered:
 * FLOOR: the box dropped at X Y from height TOP to BOTTOM; AW_LR_OPEN with *Z where it stands and *NZ the floor's
 *        normal's upright part, else AW_LR_SOLID (it starts in a solid), AW_LR_DROP (no floor in the range),
 *        AW_LR_WATER (the box's middle under water or lava there), AW_LR_UNLOADED (no collision loaded there);
 *        *BLOCKER what it met: -1 nothing, 0 the map, else an entity number; on AW_LR_OPEN what the box stands on: -1
 *        the land (or a map that does not tell the land from its objects), 0 an object of the map's scenery (a
 *        rock, a house), else the entity (a brush model)
 * SWEEP: the box from A to B; 1 when nothing is met, else 0 with *BLOCKER
 * WATER (SWIMS above; may be NULL: no plan swims): 1 when the point X Y Z lies in water a player swims in (water or
 *        slime, never lava): a point's contents, no box traced, so not counted in a plan's probes (the floor probe
 *        that found the water there tells it the same way) */
typedef struct {
    void *context;
    int (*floor)(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker);
    int (*sweep)(void *context,const float a[3],const float b[3],int *blocker);
    int (*water)(void *context,float x,float y,float z);
} aw_lr_io_t;

/* a failed approach (a stall on a local route): where the player stood, the way he faced (a unit vector on the level),
 * a person or creature's (expires at UNTIL) or the map's (UNTIL 0: kept while the scene lasts). USED 1, or 2 once the walk
 * that met it is over (AW_LocalFailsAge): what stopped that one may be gone; and AW_LR_FAIL_ASIDE
 * added while it is put aside (AW_LocalFailsAside): no plan looks at it, and it comes back as old as it was */
#define AW_LR_FAIL_ASIDE 4
typedef struct {float at[3],dir[2];double until;int used;} aw_lr_fail_t;
typedef struct {aw_lr_fail_t f[AW_LR_FAILS];int next;} aw_lr_fails_t;
void AW_LocalFailsClear(aw_lr_fails_t *t);
/* one more (the oldest replaced when the table is full); BEING: a person's or creature's, kept SECONDS from NOW */
void AW_LocalFailAdd(aw_lr_fails_t *t,const float at[3],const float dir[2],int being,double now);
/* a new walk begins (a goto or interact of its own; a route or a waypoint walk once, when it is taken, never at its
 * points): the approaches remembered so far are an earlier walk's. FORGET: those are dropped, how many were
 * still alive at NOW. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: one stop in a doorway 14 wider than the player closed it to every
 * later plan of the visit (a step within AW_LR_FAIL_NEAR of it, that way), and where it was the only way each later walk
 * ended blocked or went looking elsewhere (on that room: 148 units found in 322 probes; with the stop remembered part of the
 * way, all 3000 spent). A plan with no way on any lattice, or one that ends short of a goal inside its lattice with a step
 * closed so, asks for this once (aw_interact.c earlier_stops) */
void AW_LocalFailsAge(aw_lr_fails_t *t);
int AW_LocalFailsForget(aw_lr_fails_t *t,double now);
/* WALK-STUCK-NEAREST-ROAD-77: ON: those of now are put aside, no plan looks at them; one that comes after counts. ON 0: they
 * count again */
void AW_LocalFailsAside(aw_lr_fails_t *t,int on);
/* 1 when the step from A toward B (level) is one remembered as failed (still alive at NOW) */
int AW_LocalFailHit(const aw_lr_fails_t *t,const float a[3],const float b[3],double now);
/* the failed approaches still alive at NOW that the straight line from A to GOAL runs through (within
 * AW_LR_FAIL_NEAR of it, its heading within 60 degrees of the line's) */
int AW_LocalFailsOnLine(const aw_lr_fails_t *t,const float a[3],const float goal[3],double now);

enum {AW_LR_RUNNING,AW_LR_FOUND,AW_LR_PARTIAL,AW_LR_NONE};
typedef struct {
    /* the plan: lattice, goal, region */
    int size,cells;
    float step;                   /* the spacing of its points */
    float ox,oy,z0;              /* point 0,0 (its x y) and the start's height (the heights kept from it) */
    float goal[3],reach,region,start_left;
    int goal_level,goal_inside;
    const aw_lr_io_t *io;
    const aw_lr_fails_t *fails;
    double now;
    /* the block (AW_LocalSearchBytes): per point its height (1/8 units from z0), its cost, the step it came by, its
     * flags, its steps found open and its steps judged; the queue (a heap of points) and each point's place in it */
    void *block;
    short *z;
    unsigned long *g;
    unsigned char *from,*flags,*open,*tried;
    unsigned char *clear;         /* its column known clear over its height (1/AW_LR_CLEAR_UNIT, 0 unknown) */
    unsigned short *heap,*at;
    int heap_n;
    int current,dir,near;         /* the point being expanded, its next step, something closed one of its steps */
    int state,end,best;
    float best_score;
    /* GOTO-LOCAL-SEARCH-PROBE-CAP-77: the plan's probe limit (AW_LocalPlanTraces); SPENT 1 when it ended there before
     * its search did, else its queue ran empty or it reached the region; EDGE 1 when a point expanded lay on the
     * lattice's edge (a step from it led off the lattice; AW_LocalNextLattice decides by it) */
    long limit;
    int spent,edge;
    /* counts for the plan's line (FRAMES: the calls of AW_LocalSearchRun that searched, one a frame in the engine, a
     * plan searched ahead of the walk too) */
    long traces,expanded,stood,frames;
    /* GOTO-LOCAL-SEARCH-PROBE-CAP-77 evidence (the plan's line says it; nothing decides by it): the popped point nearest
     * the goal on the level (CLOSEST its index, CLOSEST_FLAT its distance, CLOSEST_AT its place) and WHY, per heading
     * from it (0 east, counterclockwise), the kind that closed that step there (0: not closed from it) */
    int closest;
    float closest_flat,closest_at[3];
    unsigned char why[8];
    long closed[AW_LR_KINDS];
    int blockers[4],blocker_n;
    /* the route: points from the player's place to the end, straightened */
    float route[AW_LR_POINTS][3];
    int points;
    float length;                 /* the route's level length (all of it, past AW_LR_POINTS too) */
    float left;                   /* the estimate left from its end to the goal, failed approaches counted */
    /* DROPS (above): MOST the deepest fall taken (0: no drops), LOOK how far down a drop's floor is looked for, the
     * landing's box heights; the drop steps found open, the slide steps (SLIDES above: onto, along and off a floor
     * too steep to stand on), the shallowest landing refused as too deep (0 none), the route's drop (DROP_AT the index
     * of its top, -1 none; its two lattice points: a drop step's, or a slide's top and landing) */
    float drop_most,fall_look,land_lo,land_hi;
    long drop_steps,slide_steps;
    float fall_least;
    int drop_at;
    float drop_from[3],drop_to[3];
    /* SWIMS (above): SWIM 1 when the plan swims, its swim height, the swum steps found open (entries among them) */
    int swim;
    float swim_z;
    long swim_steps,swim_entries;
    /* THE CORRIDOR (above): its drawn line (two points, level) and HALF its width (0: none); WALL what closed the step
     * from the popped point nearest the goal most toward it (WALL_KIND AW_LR_OPEN: nothing recorded), the step's two
     * points (WALL_TO at WALL_FROM's height) and what the probe met (WALL_BLOCKER as BLOCKERS) */
    float corridor_a[2],corridor_b[2],corridor_half;
    int wall_kind,wall_blocker;
    float wall_from[3],wall_to[3],wall_toward;
    /* LEDGES (above): STEEPS the points found too steep; the route being looked at (CK_ON, its state when it is done
     * CK_STATE, its chain's length, its drop's two places in it, the stretch from CK_I to CK_K, the sample CK_N on it,
     * the floor's height followed CK_Z when CK_FOLLOW); its probes; the steps closed (point and heading), the searches
     * made again, the first search's end (AW_LR_RUNNING: none yet), the last search over the steps judged alone
     * (REPLAY), the steps over a ledge kept for want of another way */
    long steeps,ck_traces;
    int ck_on,ck_state,ck_count,ck_top,ck_land,ck_i,ck_k,ck_n,ck_follow;
    float ck_z;
    unsigned short ledge_at[AW_LR_LEDGE_PLANS];
    unsigned char ledge_way[AW_LR_LEDGE_PLANS];
    int ledges,again,first_state,replay,ledge_kept;
    /* WALK-STUCK-NEAREST-ROAD-77: LOOKS over 0: its route is looked at for ledges all along, with that many probes at
     * most (AW_LocalSearchLooks); UNLOOKED how often a place of the route could not be looked at for a ledge (its ground
     * not loaded, the probes for it used): the walk takes it for none, one who must know does not; LOOKED the route's
     * points up to the first of those; the points found to be no end after all (AW_LocalSearchNotThere) */
    int looks;
    long unlooked;int looked;
    unsigned short not_end[AW_LR_NOT_ENDS];int not_ends;
} aw_lr_search_t;

/* bytes of the block for SIZE points a side */
unsigned long AW_LocalSearchBytes(int size);
/* begin a plan in S over BLOCK (AW_LocalSearchBytes(SIZE) bytes) from the box's origin START (the player standing
 * there) to GOAL (GOAL_LEVEL: its height counts, within AW_LocalLevelOk) within REACH; the lattice SIZE points a side,
 * STEP apart, round START; FAILS (may be NULL) at NOW. The probes are IO's. */
void AW_LocalSearchBegin(aw_lr_search_t *s,void *block,int size,float step,const float start[3],const float goal[3],
                         int goal_level,float reach,const aw_lr_io_t *io,const aw_lr_fails_t *fails,double now);
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the plan just begun in S takes drop steps (DROPS above): falls of at most MOST units
 * (above 0; 0 takes none), a drop's floor looked for down to LOOK (at least AW_LR_FALL_LOOK and MOST), its region the
 * box heights LAND_LO to LAND_HI */
void AW_LocalSearchDrops(aw_lr_search_t *s,float most,float look,float land_lo,float land_hi);
/* ROUTE-WALK-SWIM-POINT-NO-WAY-77: the plan just begun in S swims (SWIMS above) where the water's SURFACE lies at that
 * height (the box's middle's units); its start in the water swims at its own height. 0 when it cannot (IO has no water
 * probe): the plan as before. A start counts as in the water, as every swum point does, with his feet's point and the
 * box's middle in it (SWIMS above) */
int AW_LocalSearchSwim(aw_lr_search_t *s,float surface);
/* ROUTE-WALK-DETOUR-LEAVES-LINE-77: the search of the plan just begun in S is constrained to the corridor HALF either
 * side of the line from A to B (level; THE CORRIDOR above; HALF 0: none) */
void AW_LocalSearchCorridor(aw_lr_search_t *s,const float a[2],const float b[2],float half);
/* the level distance from X Y to S's corridor's line */
float AW_LocalCorridorOff(const aw_lr_search_t *s,float x,float y);
/* the search on, BUDGET probes at most (a step's last probes may go past it, by AW_LR_STEP_PROBES less one at most):
 * AW_LR_RUNNING, or its end (AW_LR_FOUND, AW_LR_PARTIAL, AW_LR_NONE), the route then in S->route */
int AW_LocalSearchRun(aw_lr_search_t *s,int budget);
/* after AW_LocalSearchBegin: the route found is looked at for a ledge all along, not only where a point of the lattice was
 * found too steep (LEDGES): two of them can stand on both sides of a place no one crosses. MOST probes for it at most
 * (AW_LR_LEDGE_TRACES, or AW_LR_LOOKS_TRACES). WALK-STUCK-NEAREST-ROAD-77 */
void AW_LocalSearchLooks(aw_lr_search_t *s,int most);
/* the end of the way found is none after all (what is left from it to the goal is shut): the same search on, that point no
 * end any more, over the steps judged so far. 1: on (AW_LocalSearchRun), 0: it cannot (AW_LR_NOT_ENDS of them, or a last
 * search over a ledge). WALK-STUCK-NEAREST-ROAD-77 */
int AW_LocalSearchNotThere(aw_lr_search_t *s);
/* the plan's lattice side in units */
float AW_LocalSearchSpan(const aw_lr_search_t *s);
/* the size of lattice K (0 .. AW_LR_SIZES-1) and its spacing */
int AW_LocalSize(int k);
float AW_LocalSpacing(int k);
/* GOTO-LOCAL-SEARCH-PROBE-CAP-77 (THE BUDGET above): the probes a plan on a lattice of SIZE points a side, STEP apart,
 * takes at most; and the lattice tried after lattice K whose plan S had no way (-1: none, K the widest) */
long AW_LocalPlanTraces(int size,float step);
int AW_LocalNextLattice(int k,const aw_lr_search_t *s);

/* one step judged on its own, by the search's rules (1 to 4 above), from the box's origin A (standing there) to the
 * point BX BY: AW_LR_OPEN with B where the box stands there, else what closed it (*BLOCKER as the probes say); the
 * probes traced added to *TRACES (may be NULL) */
int AW_LocalStep(const aw_lr_io_t *io,const float a[3],float bx,float by,float b[3],int *blocker,long *traces);
/* LEDGES above: the place X Y is one for a walker whose box's middle is at height FROM there: 1, else 0 with *Z the
 * height he stands at there (FROM where no floor was met: a solid, water, nothing loaded). Its probes added to *TRACES
 * (may be NULL), at most AW_LR_LEDGE_PROBES */
int AW_LocalLedge(const aw_lr_io_t *io,float x,float y,float from,float *z,long *traces);
/* the same place for a walk nothing planned (the fight's): 1 a ledge, 0 a floor, its height in *Z, -1 no floor to judge there
 * (a wall, water, ground not loaded). AW_LocalOneWay: 1 when the floor falls from FROM to TO over RUN by more than a step and
 * the steepest slope he can stand on: he comes down there and not back up */
int AW_LocalFloor(const aw_lr_io_t *io,float x,float y,float from,float *z);
int AW_LocalOneWay(float from,float to,float run);
/* LEDGES above, the walk: AT the player's place on stretch SEG of ROUTE, TO the steering point AW_LocalFollow gave: when
 * the way there cuts a bend, or comes back to the route from beside it, over a ledge, TO is a nearer point of the route:
 * 1; else 0, TO as it was */
int AW_LocalBend(const aw_lr_io_t *io,const float (*route)[3],int points,int seg,const float at[3],float to[3],
                 long *traces);
/* the box walked from A along DIR (a level unit vector) for DISTANCE, in steps of about STEP, each judged so (the
 * ground followed: up a walkable slope, down one, a step up): AW_LR_OPEN when all of it is, else what closed the first
 * step refused; END (may be NULL) where the box stood last. aw_pathfind.c AW_PathfindSideOpen's side check */
int AW_LocalWalk(const aw_lr_io_t *io,const float a[3],const float dir[2],float distance,float step,float end[3],
                 int *blocker,long *traces);
/* GRID-POINT-IN-SLOPE-NOT-COUNTED-78: a place AT whose own height (O, the middle of a box HALF high standing on it) lies
 * inside a slope: a ramp, a staircase's walked surface. The path grid gives the ground under the walker's middle, and
 * that a step off at most; his box rests on a slope by its uphill side, so at such a place it stands higher than that
 * and no start at O or a step over it is free. 1 with *Z the box's middle standing there when the ground straight under
 * that (one ray) is within a step of the place, and the box over it by no more than the slope explains, by the box's
 * half widths WIDE (x and y: they differ), and when the ground goes on from there to the box's corner on that slope
 * without a jump of more than a step (a ray at every quarter of the way). 0 otherwise: a ramp or a raised thing only the
 * box's side or corner touches while the place itself is on the floor beside it, a top further than a step over the
 * place, a slope too steep to walk, no room to stand, no ground under it. At most AW_LR_SLOPE_PROBES traces.
 * LAND: the box (BOX 1) or a point (BOX 0) dropped at X Y from TOP to BOTTOM: 1 it lands, *Z where its middle is then
 * and N what it lands on; 0 its start is not free; -1 nothing there */
typedef int (*aw_lr_land_t)(void *context,float x,float y,float top,float bottom,int box,float *z,float n[3]);
int AW_LocalSlopeFloor(void *context,aw_lr_land_t land,const float at[2],float o,float half,const float wide[2],
                       float *z);

/* the route's line (aw_interact.c follows it): AT the player's place (level), *SEG the stretch he is on (from point SEG
 * to SEG + 1; 0 at first), LOOK how far on the steering point lies. The steering point into TO, the way walked along
 * the route into *ALONG (its count of progress: a detour away from the goal is progress on it), the distance off its
 * line into *OFF. AW_LR_FOLLOW_GOING, AW_LR_FOLLOW_END: on its last stretch, within REACH of its last point (never more
 * than AW_LR_END_NEAR) or past it by at most AW_LR_END_PAST (GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: up to
 * v0.0.77-dev2 it ended anywhere on the route within REACH of its last point, and the caller's REACH was a route
 * point's window, about 51 at a run's frame: nine back-outs of 26 to 46 units were "walked" after 0 to 6, and a plan's
 * route of 85 units after about 4). AW_LocalFollowDrop: the same route to a drop's top, by the rule it
 * had (anywhere on it within REACH, IX_DROP_OVER; or past its last point on its last stretch within AW_LR_OFF_TRACK of
 * its line): the drop's own walk to the top follows (aw_interact.c drop_frame). He is on the next
 * stretch once past this one's end, within half a step of its end, or nearer the next stretch than this one
 * (LOCALROUTE-FOLLOW-HELD-AT-SHARP-TURN-76: at a turn sharper than a right angle the steering point LOOK on from this
 * stretch lies on the next one, short of the corner; he walks to it, off this stretch and never past its end, and was
 * held there: the Hall of Centrifuge's ramp, a route west along the ramp's top and back north-east over the lip, the
 * steering point at local -246 661 on the bridge's deck, he 0.5 to either side of it for 1.5 s) */
enum {AW_LR_FOLLOW_GOING,AW_LR_FOLLOW_END};
#define AW_LR_END_NEAR (AW_LR_STEP*0.5f)   /* a walked route's end: within this of its last point on the level */
#define AW_LR_END_PAST AW_LR_STEP          /* ... or past it on its last stretch by at most this */
int AW_LocalFollow(const float (*route)[3],int points,const float at[3],int *seg,float look,float reach,float to[3],
                   float *along,float *off);
int AW_LocalFollowDrop(const float (*route)[3],int points,const float at[3],int *seg,float look,float reach,float to[3],
                       float *along,float *off);

/* his trail and the back-out (THE BACK-OUT above) */
#define AW_LR_TRAIL 32             /* trail points kept (the oldest replaced): 496 units of it at the spacing */
#define AW_LR_TRAIL_STEP 16.0f     /* a trail point each this far on the level from the newest */
#define AW_LR_TRAIL_JUMP 128.0f    /* farther than this from the newest at once: a new trail */
#define AW_LR_BACK_CLEAR 24.0f     /* a pick at least this far from where he was stuck (level) */
#define AW_LR_BACK_LOOK 32.0f      /* another way open this far, in AW_LR_STEP steps */
#define AW_LR_BACK_APART 0.64f     /* cos 50 degrees: a heading this near the trail's way at a point is the trail's */
#define AW_LR_BACK_TRACES 1500     /* probes one back-out takes at most */
typedef struct {float p[AW_LR_TRAIL][3];int n,next;} aw_lr_trail_t;
void AW_LocalTrailClear(aw_lr_trail_t *t);
/* AT (the box's origin, standing on the ground) added when it lies AW_LR_TRAIL_STEP from the newest on the level (the
 * trail begun again past AW_LR_TRAIL_JUMP): 1 added */
int AW_LocalTrailAdd(aw_lr_trail_t *t,const float at[3]);
/* point K, 0 the newest; NULL past the oldest */
const float *AW_LocalTrailAt(const aw_lr_trail_t *t,int k);
/* the K newest points dropped (point K the newest then) */
void AW_LocalTrailCut(aw_lr_trail_t *t,int k);
/* why a back-out ended: the pick found; no trail; a step of the way back closed (KIND, BLOCKER); the trail walked back to
 * its end; its probes spent */
enum {AW_LR_BACK_FOUND,AW_LR_BACK_NO_TRAIL,AW_LR_BACK_CLOSED,AW_LR_BACK_ENDED,AW_LR_BACK_SPENT};
typedef struct {
    const aw_lr_io_t *io;
    float trail[AW_LR_TRAIL][3];int n;   /* his trail, newest first (a copy) */
    float from[3];                       /* where he was stuck */
    float at[3];                         /* where the way back stands now */
    float look[3];                       /* where the look along a heading stands now */
    int k;                               /* the trail point walked back to next */
    int unstick;                         /* the next place where the way back may start (THE BACK-OUT above); -1 found */
    int dir,j;                           /* the heading looked along (8: none, walking back) and its steps made */
    int state,why,kind,blocker;          /* AW_LR_RUNNING, AW_LR_FOUND or AW_LR_NONE; WHY (AW_LR_BACK_*); a closed
                                          * step's kind and what it met */
    int pick;                            /* AW_LR_FOUND: the trail point of the pick (0 the newest) */
    float way[2];                        /* ... the heading of the other way open there */
    float route[AW_LR_TRAIL+1][3];       /* the way back: where he was stuck, then each trail point reached */
    int points;
    float length;                        /* its length on the level */
    long traces,looked;                  /* probes; headings looked along */
    long closed[AW_LR_KINDS];            /* the headings looked along, by what closed them */
} aw_lr_back_t;
/* a back-out in B from FROM (the box's origin where he is stuck) along trail T (copied), by IO's probes */
void AW_LocalBackBegin(aw_lr_back_t *b,const aw_lr_trail_t *t,const float from[3],const aw_lr_io_t *io);
/* on, BUDGET probes at most: AW_LR_RUNNING, or its end (AW_LR_FOUND, AW_LR_NONE) */
int AW_LocalBackRun(aw_lr_back_t *b,int budget);
/* the way into the pocket remembered as failed (FOUND only): at the pick and at the points of the way back after it
 * inward, each heading toward the next one in, MOST at most (AW_LR_BACK_FAILS), into T at NOW as the map's (kept while
 * the scene lasts); the count added */
#define AW_LR_BACK_FAILS 3
int AW_LocalBackFails(const aw_lr_back_t *b,aw_lr_fails_t *t,int most,double now);

/* A LINE (WALK-STUCK-NEAREST-ROAD-77): places to go through in their order, straight from each to the next, judged in
 * that direction before anyone walks there. He stands at the first (its floor within a step of its height), then goes on in
 * steps of AW_LR_STEP at most, each judged by rules 1 to 4 from where the box stood after the one before (AW_LocalStep: no
 * drop is taken). Over each place he must stand as high as it is, within LEVEL: a line that comes by under a bridge has not
 * reached a place on it. The last place is reached within REACH of it on the level, there within LEVEL and the walkable
 * slope over what is left; LEVEL below 0: its height does not count. MARKS, one for each way from a place to the next (NULL:
 * none): OPEN, a walk went there this way: not looked at. WALKED, a walk stood on both places, one after the other, the
 * other way; else every AW_LR_LEDGE_RUN between two steps is looked at for a ledge too (LEDGES above). SWIM, a walk swam
 * here: a step whose floor is under water, or out of range, is swum at the line's own height, or its lower place's, where
 * that is water, at most a step up, down into it as far as it is. The first step refused closes the line there: KIND and
 * BLOCKER as a step's, OFF how much he stands over (below 0: under) a place he came by, LEDGE 1 at a ledge. Ground not
 * loaded, under a step or where a ledge is looked for, closes it with AW_LR_UNLOADED: not known, neither open nor shut */
#define AW_LR_LINE_OPEN 1
#define AW_LR_LINE_WALKED 2
#define AW_LR_LINE_SWIM 4
typedef struct {
    const aw_lr_io_t *io;
    const float (*way)[3];int points;   /* the caller's, kept while it runs, the marks too */
    int round;                           /* 1: on to place K+1 from where a way round it ended (AW_LocalLineAt) */
    const unsigned char *marks;
    float reach,level;
    int k,stands,look;                   /* the place come from (the line ends between K and K+1); 1 once he stands there;
                                          * the ledge looks done of this step */
    float at[3],from[3];                 /* where he stands now, and where he stood at place K */
    float look_z;
    int state,kind,blocker,ledge;        /* AW_LR_RUNNING, AW_LR_FOUND (all of it open) or AW_LR_NONE */
    float off;
    long traces;
} aw_lr_line_t;
void AW_LocalLineBegin(aw_lr_line_t *l,const aw_lr_io_t *io,const float (*way)[3],const unsigned char *marks,int points,
                       float reach,float level);
/* the marks of the way from place K, where it stands now */
int AW_LocalLineMarks(const aw_lr_line_t *l);
/* the line on from place K, standing there */
void AW_LocalLineFrom(aw_lr_line_t *l,int k);
/* the line on from AT, where a way round what closed it ended (a search's end lies up to 3/4 of its lattice's step short of
 * the place, on whichever side of a wall, and up to a step's height and half a box over or under it): from there to place
 * K+1 by the same rules, no walk having gone there; FROM stays where he stood at place K */
void AW_LocalLineAt(aw_lr_line_t *l,const float at[3]);
/* on: its state. No step is begun once BUDGET probes are spent, and one that is begun is judged whole, so a call takes
 * BUDGET+AW_LR_LINE_PROBES-1 at most */
#define AW_LR_LINE_PROBES (AW_LR_STEP_PROBES+4)   /* the most of one step: AW_LocalStep's, and where it is swum the box's
                                    * way over and down, at the line's height and at its lower place's */
int AW_LocalLineRun(aw_lr_line_t *l,int budget);

/* another floor (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, the arrival at a point): the height DZ between the player's box's
 * middle and the goal's, FLAT apart on the level, is the same floor when within half the box's height (AW_LR_LEVEL) and
 * the steepest walkable slope over FLAT (a floor 64 above, 30 away on the level, is another one) */
#define AW_LR_LEVEL 16.625f
int AW_LocalLevelOk(float dz,float flat);

/* the grid route or the checked way (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (f)): both over the whole journey left. DIRECT:
 * the local route's checked level length plus its estimate left (failed approaches counted); GRID: the way to the
 * grid's first point, the grid's length and the way from its last point to the goal (its estimate). 1: the grid
 * route, when it is cheaper. Never the grid against a bare straight line: only a checked route is compared. */
int AW_LocalPreferGrid(float direct_checked,float direct_left,float grid_estimate);

#endif
