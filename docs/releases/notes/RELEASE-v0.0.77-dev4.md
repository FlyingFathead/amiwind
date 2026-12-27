# AmiWind v0.0.77-dev4 (in development)

_Last updated with AmiWind v0.0.77-dev4 (27 December 2026)._

Development snapshot, 27 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md); previous snapshot:
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md).

The fourth development snapshot of v0.0.77. It makes the automated route walks sturdier and gives the routes a network
to walk over: a waypoint below the player gets a plan with drops, a stalled walk recovers along stretches that earlier
walks validated, route heights on decks are read from the walking surface or not given at all, and the local route
search searches its widest lattice to its end. The Toolkit's Map cleans the place names of a route, draws lava and
takes route walks, and a new Toolkit page maps the walkways of Vivec by level. A walk may now declare debug help: it
then verifies the path and is never a played quest.

- **The Toolkit Map:** place names are cleaned, a stretch of road is taken as a route end, the route walks tool and the
  deck heights are added, and lava is drawn on the map.
- **The route network:** spans, junctions, links, a verified graph, a table of validated stretches that the image step
  builds, and a page on the recovery.
- **The walker:** a waypoint below gets a plan with drops, a slide down a slope too steep to stand on counts as a step,
  and the back-out starts from the first clear place; a stalled walk recovers along validated stretches, a fight holds
  the walk, and a map border converts the stretch.
- **Route walks with declared debug help:** `dbg smite`, and walk records that say which help was used.
- **The local route search:** its widest lattice is searched to its end, a spent budget is said, and a repeated lattice
  is skipped.
- **Route heights on decks:** no height where the walking surface is not read, the nearest level, and one straight leg
  over each bridge.
- **The builder:** the map stage's cache folder is not one of its inputs, every installed master is, and a failed map is
  never reused; a terrain pack finds a frame's ground tiles by the list itself.
- **The Vivec atlas:** a Toolkit page with the levelled walkways of Vivec.

Its emulator presets, `AmiWind-v0.0.77-dev4-FS-UAE.fs-uae` and `AmiWind-v0.0.77-dev4-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.77-dev3

Checked by the native and Python tests and not yet seen in play. Nothing in this snapshot is called fixed or working
until it has been seen in play.

### The Toolkit Map

- **Place names.** A name saved with an example route is cleaned, never refused for its characters: accents dropped,
  other characters made spaces, the ends trimmed and a name over 40 characters cut at its last whole word. A From or To
  that names a stretch of road ("Road (local)", a path, a trail) is taken as a stretch of road and is not reported as a
  missing place. The save form looks up the game's own place names while a name is typed
  ([the Map page](../../TOOLKIT_MAP.md)).
- **Saving.** A save to the inbox is confirmed on the map, in red with the reason when it fails. Submit all reviews and
  saves a route, commits it and makes its example in one go. The page opens with routes restored from the browser, and
  every Toolkit page warns when the server it came from has been restarted or updated.
- **Walks on the map.** A failed walk is drawn in red over the route's own colour, joined to the waypoint it did not
  reach, with how far short it stopped and why. The Walk results layer marks where walks stopped or ended, and the
  Validation layer draws the route network's saved, generated and failed links.
- **Objects.** Object kinds are read from the record id and the model name together, so rocks are no longer drawn as
  trees; switches, levers and cranks are drawn in a layer of their own; the walking surfaces of decks, stairs and
  Vivec's cantons are read from their collision.
- **Lava.** Lava pools and lava rock ground are layers of their own, and the crossing check names a leg that runs into
  lava. Lava rock ground does not hurt and is drawn as a muted hatch.
- **Deck heights.** A point on a deck keeps its own height as drawn, and the height of the deck's walking surface goes
  into its `# deck:` line ([waypoint paths](../../WAYPOINT_PATHS.md)).

### The route network

- **Spans and junctions.** The walked evidence of the saved routes is read span by span from the walks' logs; every leg
  of every saved route is indexed and the junctions between routes, and the gaps between groups of routes, are named.
- **The verified graph.** A second graph joins two routes only where walks showed the way from one to the other;
  generated ids are kept apart from the routes' own.
- **Links.** Each junction is checked offline per direction and a queue of short walks is made for the ones still to
  walk. The saved routes are also joined into one road network that walks are planned over.
- **Validated stretches.** A table of the stretches that validated walks used, per exterior cell, is built from a digest
  kept in the repository and written by the image step; its reader and its rules are tested natively. A route is named in
  the table by its points, so a corrected title or note keeps its walks and a moved point does not
  ([route recovery](../../ROUTE_RECOVERY.md)).
- **Walker v2.** The route planner's second walker prices the room round the player, so a way with little room costs
  more; the first walker is kept for comparing, and the Map shows both side by side.

### The walker

- **A waypoint below.** A waypoint walk asks its plans for drops when the point lies well below the floor the player
  stands on, so a point beside a raised floor's edge can be reached. A floor too steep to stand on is slid down in a
  plan with drops, and the slide counts as a step; a plan without drops never slides.
- **The back-out.** A back-out from a place where the probes find the player's box inside rock or ground starts from the
  first clear place, in the order the player's own unstick tries them.
- **Recovery.** A walk that stalls outdoors, in the honest lane and not during a find or a switch, offers three of its
  blocked ends to the recovery: no way on the widest lattice, stalls spent, and a stalled walk to the point. The recovery
  joins a validated stretch, follows it and hands the point back to the walk. A fight holds the walk, and a map border
  converts the stretch into the next map's units. A recovery that does not get the player on ends the walk with the
  words it had before, plus what it tried.
- **The local route search.** The widest lattice is searched to its end where its plan may take more probes, the
  repeated lattice is skipped and a plan cut at its limit says its budget was spent
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md) stays open).
- **Route heights on decks.** A point on a deck, steps, stairs or a Vivec canton takes the height of the walking
  surface the walk comes in on, never the object's top; where the surface is not read, the point has no height. The
  nearest level is taken, not the highest, and the consecutive points on a bridge are walked as one straight leg along
  its deck. The walked copy of a route carries the measured deck heights in its points, so the walk to Ghostgate from
  Balmora's silt strider port arrives on the platform and the stair, not on the land under them; the file as drawn is not
  changed ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md) stays open).

### Route walks with declared debug help

- **`dbg smite on [RADIUS] / off / status`.** While on, each actor that fights the player within RADIUS map units
  (2048 by default) dies by the game's own death, with its body, loot, voice, script and crime rules. A line names each
  death. It turns on only by the command and costs one pointer test a frame when off. Its cost is on the
  [debug cost](../../performance/DEBUG_COST.md) page and its rows are in the
  [console command list](../../AMIWIND_CONSOLE_COMMANDS.md). It sets the save's debug-use mark when it is turned on.
- **Walk records.** A walk made with declared debug help says so in its record: it verifies the path, never the play. A
  route passed that way is a verified path and never a played quest ([waypoint paths](../../WAYPOINT_PATHS.md)).

### The builder

- **The map stage.** The map's cache folder is no longer one of the stage's inputs, so the first run no longer changes
  the key of the next build; every installed master is, and a map stage that ended after a failed conversion is never
  reused.
- **The terrain pack.** The generated ground records of an irregular frame read their tiles through the frame's list
  itself, not through its memory address, so two builds of the same pack code give the same files. A test changes only
  the tile size.
- **The image step** writes the validated stretches table beside the path grid table and reports its key.

### The Toolkit

- **The Vivec atlas.** A page of the levelled walkways of Vivec (canal, waistworks, plazas, upper levels), made from the
  player's own game files, with routes drawn on it and handed to the Map with explicit heights. Every sample is checked
  against the build's standing hull, and a sample the hull does not hold is painted apart and never offered as a deck
  ([the Vivec atlas](../../VIVEC_MAP.md)). It carries the shared header and its help.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release) and the checklists of
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#in-game-checklist-for-this-snapshot) and
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md#in-game-checklist-for-this-snapshot) stand. Also:

- **A waypoint below.** Walk a route with `dbg goto waypoint ROUTE run path` whose next point lies well below a raised
  floor, for example a way down from Balmora's silt strider port, and watch that the walk drops or slides down to it and
  does not stop at the edge.
- **A stalled walk.** Where a walk stalls outdoors, read the console line: a recovery names the stretch it joined and each
  try, and the walk goes on or ends with its own words.
- **A fight during a walk.** Start a walk where a creature attacks and watch that the walk holds until the fight is over.
- **A map border.** Walk a route that crosses into another map and watch that the walk goes on after the crossing.
- **Smite.** Type `dbg smite on` and walk where a creature attacks: the creature dies at once with its body and loot, the
  console names it, and `dbg smite off` ends it. A walk with it on is a path check, not a played quest.
- **A bridge and a deck.** Walk a route over a rope bridge or onto a deck and watch that the player is on the walking
  surface and not on the land under it.

## Known in this build

The Known list of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build),
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#known-in-this-build) and
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md#known-in-this-build) stands, except for the changes of this snapshot to test.
Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The local route search can still stop at its probe limit in places; its widest lattice is now searched to its end
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md)).
- A walked route whose saved point lies under a deck is walked on the deck only through the walked copy that carries the
  measured deck heights ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md)).
- A main quest step walked with the waypoint segment can start an automatic debug fight when a walk fails with an
  attacker near, and the step does not declare it; such a step is not a played step yet.
- Debug help that is on when a New Game starts is not yet carried into the new game's debug-use mark.
- Some windows on Seyda Neen's houses are not drawn from mid distance while the house is
  ([SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](../../bugs/SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md)).
- The main quest is not yet played to its end in the honest automated run.
- The changes of this snapshot are not seen in play yet.
