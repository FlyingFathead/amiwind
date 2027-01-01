# Route recovery

_Last updated with AmiWind v0.0.77-dev2 (26 December 2026)._

This page is the design of the recovery a waypoint walk will make when it stalls: instead of ending blocked, the walk
looks up the nearest stretch of road a validated walk has already used, walks onto it with the player's own controls,
follows it, and comes back to the same point it still owes. It is a design, not built yet: it waits until the current
walk fixes (the map border's target, the back-out's arrival) have been tried in play, so that the recovery is measured
against a walker whose own faults are out of the way. The network it reads is built on the build host by the tools of
[Linking the routes](WAYPOINT_PATHS.md#linking-the-routes).

## What it keeps

A recovery never changes what the walk owes. On the first stall it records, and keeps to the end:

- the route (its file's bytes and FNV-1a, as the walk's start line prints them), its direction and its range;
- the next point the walk must reach (its number in the file), and the FIND after the last point when there is one;
- the movement it walks by (walking or running, the debug help declared for the session) and the budget left;
- for an outdoor walk, the point it owes in global units, so a map border on the way changes nothing.

A point the recovery walks to is its own and never moves the walk's point count. The walk still prints one done line,
and a failure still resumes at the first point not credited.

## The states

| State | What it does | It ends |
|---|---|---|
| Consult | Records what the walk owes. Looks up, round the player, the validated stretches: the entries (a place on a stretch, on the player's floor, walked in a direction that leads on), each with the stretch it follows and the exit nearest the point owed. Recent places of the player's own trail are entries too (a way back out). Ranks them by the whole cost: to the entry, along the stretch, from the exit to the point owed; failed tries and unknown ground cost more; a stable order breaks ties. It writes why each nearer one lost. | With an entry chosen: Approach. With none: Stop, with the reason. |
| Approach | Walks to the entry by the ordinary local route search, even away from the point owed, the progress measured against this leg. | At the entry: Join. A stall: Retry. |
| Join | Checks the arrival: within the engine's point window on the level, on the stretch's floor, the player standing (not falling, not swimming unless the stretch swims), and the first step on along the stretch open. A start already on the stretch joins at once only after that step is checked. | Follow, or Retry. |
| Follow | Steers along the stretch's walked samples with the ordinary keys, checking each next piece against what stands there now (a person in the way is waited for as the walk waits). On a map border, the stretch's places and the point owed are put into the new map's frame and the old local plans are dropped. | At the exit: Rejoin. A stall: Retry. |
| Rejoin | Walks from the exit to the point owed and hands it back to the walk's own check: only its credit, its use or its FIND moves the route on. | The walk goes on as before. A stall: Retry. |
| Retry or Stop | Marks the entry, the stretch and the exit just tried as failed for this point, and consults again; at most three tries a point owed, counted across map borders and new plans. | Consult, or the walk's own blocked end with the tries and their reasons. |

A recovery that stalls is never recovered again from inside: its stall is a Retry. The list of the point owed, the
entry, the stretch and the exit already tried stops a walk from going back and forth between two stretches. Reaching a
new point the walk owes resets the tries. A person or creature that was in the way is forgotten after a while; one bad
walk never removes a stretch from the network itself.

## Where it goes in the engine

All in `engine/aga/src/aw_interact.c`, beside the stall handling that is there now:

| Function | Today | The recovery |
|---|---|---|
| `stall_next` | The stalled stretch's next step: round a person or creature, a wait, again round, then the local route (`local_stall`). | Unchanged for a person or creature that steps aside. The first stall of the map or a fixed shape is recorded as the recovery's start. |
| `local_stall` | The local route round what is in the way, that approach remembered as failed. | Unchanged on its first plans; when its plans make no measured way, Consult instead of the blocked end. |
| `lr_planned` | A plan's result: the grid route or the local one; no way on a lattice, the next wider one; no way on all of them, blocked. | On no way on the widest lattice: Consult before the blocked end. A plan made for the recovery's own leg returns to the recovery, not to the walk. |
| `backout_frame` | The back-out out of a pocket, walked by the forward key along its way back, judged by the way made along it. | A back-out counts as a way out only with its measured displacement (no zero-motion back-out is a success); the player's trail before the pocket is the first entry the Consult weighs. |
| `lr_end_reached` | The local route's end: the next plan, the next leg, or the target's last stretch. | At the end of a recovery leg: the next state (Join, Follow, Rejoin), never the walk's next point. |
| `cross_frame` | The map border's handoff: the player's global place kept, the walk planned again in the new map. | The recovery's places and the point owed converted into the new map's frame; its local plans dropped. |

It uses the scene probes of `aw_pathfind.c` and the step and follow rules of `aw_localroute.c` as the walk does, one
local search at a time, and it keeps the walk's handling of a pause, a cancel, the player's death, a load and a map
change.

## The network on the Amiga

The game reads only the validated stretches near the player, from a small file the build writes beside the world: per
exterior cell, the stretches that pass through it, each a route, its two points, its direction, and its walked samples
at least 64 units apart, each sample three 16-bit numbers in its cell's frame (6 bytes). The file is
`id1/route-stretches.lut` (version 1; its layout is the engine's, in `engine/aga/src/aw_routenet.h`), written by
`tools/route_stretch_lut.py` from `config/route-stretches-walks.json`: the evidence in the repository, the kept legs
only (each its route's name and points identity, its two points and its samples), made by the same tool from
the walked spans and the saved routes. No route file is needed for it. Every image gets the table from that file
alone, written beside the path grid table in under a second; a digest that does not read, or a table that fails its
own checks, stops the build. Its report (`route-stretches-table.json`) names the table's key: the digest's bytes and
the code that builds the table from them, never the version, so a new version label leaves the table as it was.
`tools/route_samples.py` makes the selection:
validated walks only, one walk per leg and direction (the newest), the samples and the cells. Assisted walks (god
mode, the fight helper) are kept out. From the evidence of every route walk from v0.0.77 to the first v0.0.79 trials,
the table is 194,578 bytes: 3,360 stretches (one leg each) of 151 routes, 20,105 samples in 3,792 pieces over 337 cells
(the v0.0.77-dev2 walks alone made 90,646 bytes, 1,550 stretches of 49 routes). The busiest cell is 5,008 bytes with its
row and the middle cell 440. The busiest block of three by three cells round the player is 16,724 bytes with its rows,
16,612 without them, and only the cells themselves count when a stall reads them. A recovery reads 12,288 bytes at most,
his own cell first and then the nearest: a cell that no longer fits is skipped and the next ones are still tried, so what
is left out is not always the farthest. Five places of the 780 that have a road in their nine cells hold more than that, four of them in Balmora. 142 walked files or legs are left out: 128
walked a file that is not among the saved routes (a joined or trial road), 9 a route whose points have changed since,
and 5 legs have all their walked samples within 64 units of where the session placed the player. Nothing of it is read
until a walk stalls; a missing, old or damaged file leaves the walk as it is today.

A row of the table names its route by its points, not by its file. The row's hash and bytes are the FNV-1a (32 bits)
and the length of the route's canonical point text: each point of the file in the file's order, written as three
whole numbers in decimal with one space between them and a minus sign when negative, each followed by a line feed,
and nothing else (no title, place, comment or note). The build computes it from the route as it is now: a walk of an
earlier revision of the file counts when the newest revision has the same points. The engine computes the same text
from the file it loads and uses a row only when its name, hash, bytes and point count are the loaded route's. So a
title or a note corrected later keeps the walks; a moved, added or removed point drops them until the route is walked
again.

| Cost | Bound |
|---|---|
| Fast RAM while recovering | The cells round the player: 12,288 bytes at most (`AW_VS_READ_MAX`), read once per Consult, freed at the end; the whole block with the rest of the work under 20 KB |
| Probes a frame | The walk's own 16 (`AW_LR_FRAME_TRACES`), shared with the local search, never more |
| Probes a plan | The walk's own 3,000 (`AW_LR_PLAN_TRACES`) for each Approach, Join check or Rejoin |
| Per point owed | At most three tries, each at most a plan to the entry, the follow's checks and a plan from the exit |
| Consult | No probe: a lookup of the loaded cells, up to eight entries ranked per radius, the radius doubled when none is usable |

The numbers to measure on the 32 MB machine when it is built: the Fast RAM added, the bytes read, the probes and frames
each state takes, the frames the keys are let go, and the walk's time with and without the recovery from the same
start.

## How it will be tested

In this order: the host's fixtures, the engine's own C tests, the replays on a build's collision, then walks in the
game, each from the same start with the recovery off and on.

- A walk that stalls beside a validated stretch reaches its point owed through it, and the point is credited by the
  walk's own check.
- A nearer entry on another floor, behind a wall or at a dead end is passed over for a farther one that leads on.
- A U-shaped pocket that needs the player to walk away from the point first: the recovery walks out and on.
- A recovery across a map border reaches the same point owed.
- A walk with no usable entry stops within its budget, says what it tried and why each failed, gives the keys back and
  resumes at the first point not credited.
