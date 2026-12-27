# AmiWind v0.0.77-dev3 (in development)

_Last updated with AmiWind v0.0.77-dev3 (26 December 2026)._

Development snapshot, 26 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md); previous snapshot:
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md).

The third development snapshot of v0.0.77. It changes how a walked route ends and what a walk carries across a map
border: a walked route counts as arrived only on its last stretch, a walk that crosses into another map keeps no goal of
the old map, a walk that stalls going straight on takes a fresh goal, a back-out that moved nothing is reported as none,
and a local route search that stops says why and how near it came. A drawn route can now name a switch to use on the
way, such as the two switches of Ghostgate's portcullises, and the image step of the builder takes less time. The bug
pages filed during dev2 are in the register.

- **Arrival:** a walked route counts as arrived only on its last stretch, near its end or just past it, no longer on a
  point in the middle of it.
- **A map border:** a walk that crosses into another map keeps no goal of the old map, so the next point is aimed at in
  the new map's own coordinates.
- **A stall going straight on** takes a fresh goal.
- **A back-out of zero length** is reported as none, no longer as a walked trail.
- **The local route search** says why it stopped, at the probe limit or with its queue empty, and names the nearest
  point it reached.
- **A switch on the way:** a drawn route can name a switch to use before a point, and the walk uses it the player's
  own way before it walks on.
- **The image step** of the builder takes the partitions from its cache in one pass and reads the master once.
- **Bug pages** for the findings filed during dev2 are added to the register.

Its emulator presets, `AmiWind-v0.0.77-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.77-dev3-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.77-dev2

Checked by the native and Python tests and not yet seen in play. Nothing in this snapshot is called fixed or working
until it has been seen in play.

### The automated playthrough and the debug tools

- **Where a walked route ends.** `dbg goto waypoint ROUTE` counts a route as arrived only on its last stretch, near its
  end or just past it ([waypoint paths](../../WAYPOINT_PATHS.md)).
- **A map border.** When a walked route crosses into another map, the walk keeps no goal of the old map: the next
  point is aimed at in the new map's own coordinates, where a near point had read as thousands of units away
  ([GOTO-TARGET-OLD-MAP-FRAME-77](../../bugs/GOTO-TARGET-OLD-MAP-FRAME-77.md)).
- **A point that begins on a map border.** A walk keeps the player's place before the border from the frame its point
  begins, so the border's check measures how far the handoff moved him. A point that began right on the crossing had
  failed there as if he had been teleported (seen on the road from Seyda Neen to Moonmoth Legion Fort). A move that
  cannot be measured still ends the walk, and its line says which place was missing.
- **A stall going straight on.** A walk that stalls while heading straight for its goal takes a fresh goal.
- **A back-out of zero length** is reported as none, where it had been reported as a walked trail after moving zero
  units ([GOTO-BACKOUT-ZERO-REPORTS-WALKED-77](../../bugs/GOTO-BACKOUT-ZERO-REPORTS-WALKED-77.md)).
- **The local route search's stop line.** When the local route search stops, its line says why, at the probe limit or
  with its queue empty, and names the nearest point it reached. The search itself and its limit are not changed
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md) stays open).
- **The debug cost page** says that the local route's search block holds the words of a stopped plan
  ([debug cost](../../performance/DEBUG_COST.md)).
- **A switch on the way.** A `USE ref N` or `USE activator ID` line before a point of a drawn route names a switch to
  use on the way to it: the walk walks to the switch, faces it, presses the use key and waits for what it set going to
  stand still, then walks on. Never a console activation and never a teleport. A table of the switches a way needs,
  among them the two portcullises of Ghostgate and the crank of a Dwemer door, is read by the route check, which names
  a route that crosses a shut way without its switch ([switches on the way](../../WAYPOINT_PATHS.md#switches-on-the-way-use)).
  The Map page reads and writes a route's `USE` lines.

### The builder

- **The image step** takes the partitions from its cache in one pass, where it had written them twice, and its spec
  check reads the master once: about 40 seconds less per image, and the speed check no longer fails on that step
  ([IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77](../../bugs/IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77.md)).

### The register

- **Bug pages.** The findings filed during dev2, among them the route walk's start under a deck
  ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md)), the map's crossing check
  ([MAP-CROSSING-FALSE-ALARMS-77](../../bugs/MAP-CROSSING-FALSE-ALARMS-77.md)) and the local search's probe limit, have
  their pages in [the bug tracker](../../BUGS.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release) and the checklists of
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md#in-game-checklist-for-this-snapshot) and
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#in-game-checklist-for-this-snapshot) stand. Also:

- **A walked route.** Type `dbg goto waypoint list`, then walk a drawn route with `dbg goto waypoint ROUTE run path`
  (the name from the list) and watch that the walk stops only at the route's end: not at a point in the middle, and not
  before the last stretch.
- **A map border.** Walk a route that crosses into another map, for example one along the road out of Seyda Neen, and
  watch that the walk goes on after the crossing and does not fail on a point that reads as far away. Seyda Neen's road
  crosses a map border in the Ascadian Isles.
- **A switch on the way.** Walk the example route of [switches on the way](../../WAYPOINT_PATHS.md#switches-on-the-way-use)
  at Ghostgate and watch that the walk presses both switches, waits for the portcullises to rise and walks through.
- **A stall.** Where a walk stalls, read the console line: a stop of the local route search names its reason and the
  nearest point it reached.

## Known in this build

The Known list of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build) and of
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#known-in-this-build) stands, except for the changes of this snapshot to test.
Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The local route search still stops at its probe limit in places; this snapshot only says why it stopped
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md)).
- A walked route that starts on the deck of Balmora's silt strider port finds no way to its first point: the saved
  point lies under the deck ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md)).
- The main quest is not yet played to its end in the honest automated run.
- The changes of this snapshot are not seen in play yet.
