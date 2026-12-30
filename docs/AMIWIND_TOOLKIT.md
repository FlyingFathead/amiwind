# AmiWind Toolkit

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

<!-- contents start -->
## Contents

- [v0.0.38 controls](#v0038-controls)
- [Starting it](#starting-it)
- [Your data](#your-data)
- [The header](#the-header)
- [The tabs](#the-tabs)
  - [World](#world)
  - [Local](#local)
  - [3D Inspector](#3d-inspector)
- [Map metrics layer](#map-metrics-layer)
  - [Making the layer](#making-the-layer)
  - [Reading it](#reading-it)
- [CHIM Progress Tracker](#chim-progress-tracker)
  - [Making the data](#making-the-data)
  - [Showing it](#showing-it)
  - [Sea squares on the map](#sea-squares-on-the-map)
  - [Sea squares on the map](#sea-squares-on-the-map-1)
  - [One Toolkit, your data loaded locally](#one-toolkit-your-data-loaded-locally)
  - [Track your own build](#track-your-own-build)
- [Monitor](#monitor)
- [Serial](#serial)
- [Gallery](#gallery)
- [Live Feed](#live-feed)
- [Playtest](#playtest)
- [Map](#map)
- [Dev Tracker](#dev-tracker)
- [Faces](#faces)
- [Mesh Compare](#mesh-compare)
- [Seam Check](#seam-check)
- [Using it for development](#using-it-for-development)
- [Other parts](#other-parts)

<!-- contents end -->

Current controls are documented below. The Toolkit header currently names
v0.0.38, its last update; that label is independent of the game release.
Screenshots in this guide are historical and do not supply current coverage totals.

The AmiWind Toolkit is the browser workbench for anyone developing AmiWind: it
shows how much of Morrowind's world has been converted to the Amiga, what is
missing and where, and lets you open any built map in 3D to see its actual
polygons. It runs entirely on your machine; nothing is uploaded.

The public viewer contains no preloaded game world. Its views use your own
Morrowind files and AmiWind build output. Documentation includes selected
historical screenshots; those are illustrations, not distributable game data.

The header line "Last updated with AmiWind v..." names the AmiWind release
containing the latest Toolkit changes. The release check requires an update
when Toolkit files change. Final v0.0.39 updates the documentation and verified
RC1 inclusion data, with Toolkit metadata version 0.1.3; inspection controls
remain those introduced in v0.0.38. This label is not native gameplay acceptance.

## v0.0.38 controls

The [Toolkit README](../amiwind-toolkit/README.md#v0038-inspection-controls)
describes Names on/off, per-panel Copy JSON, textured heatmaps and direct
CHIM archive links. Names default to on and remember your choice. These
controls are included in the public source and operate on your own data.

## Starting it

Either way opens [`amiwind-toolkit/index.html`](../amiwind-toolkit/index.html).

**With your data preloaded (recommended).** A tiny read-only server, bound to
this machine only, serves the Toolkit and your files so everything loads at
once and the Local view opens maps without picking a folder:

```bash
python3 tools/toolkit_serve.py --data DIR --maps MAPS_DIR --open
```

`DIR` holds `world-progress.json` and the local layers listed below; `MAPS_DIR`
is a build's `id1/maps` folder. Add `--metrics FILE` for the
[Map metrics layer](#map-metrics-layer) and `--progress DIR` for the
[CHIM Progress Tracker](#chim-progress-tracker). Without `--open`, browse to the address it
prints (default `http://127.0.0.1:8031/`). Python standard library only.

**Always the newest version.** A served page asks `/amiwind-toolkit/version.json` every 30 seconds: the commit served,
the version line and when the tracker data was last written. When any of them changes the page reloads itself, keeps your
view (zoom, pan, selected tab) and shows a short note that a newer version was loaded. Opened from a file, the pages do
not ask. By default the server follows its own checkout's HEAD, so pulling new commits into it is enough. With
`--follow RECORD` (a JSON file with `head`, a commit of this repository, and `working_version`) it serves the Toolkit
straight from that commit instead, and follows the record when it moves.

**The whole server on the newest checkout.** `--follow RECORD --follow-checkout` goes one step further: the server
itself (its pages, its tools and its endpoints) runs from the checkout of this repository that has the record's head
checked out, found with `git worktree list`, and is started again there when the head moves. The record is read every
`--follow-every` seconds (30). Of several checkouts at the head, the one the record's own `worktree` field names comes
first, then the first whose folder name ends in a `--follow-prefer SUFFIX`, then the first listed; a checkout whose path
contains a `--follow-skip TEXT` (throwaway copies, for example) is never served. While no checkout has the head, the
checkout the command was started from serves. An option that the followed checkout's server does not know yet is left
out with a note, so an older line can still be served. The process started this way only watches; the server it runs
names it in `/amiwind-toolkit/server.json` (`supervisor`).

```bash
python3 tools/toolkit_serve.py --follow published.json --follow-checkout --follow-prefer line \
    --require-contains origin/main --replace-running --instances ~/.amiwind-toolkit/servers --progress DIR --open
```

**Only a current checkout.** `--require-contains REF` serves a checkout only when its HEAD holds `REF` (for example
`origin/main`) as a commit, or `REF`'s tree among its last 5000 commits (a release commit made again from a line
commit's tree counts); otherwise the server refuses to start, and with `--follow-checkout` that checkout is not moved
to.

**One server per port.** Every server answers `/amiwind-toolkit/server.json`: its process id, port, checkout, start time
and a key of the options that decide what it serves. `--reuse-running` exits at once, starting nothing, when a server of
the same checkout with the same options already answers on the port. `--replace-running` first stops the Toolkit server
that answers on the port (only a process that names itself there is stopped; any other program on the port is yours to
stop) and waits until the port is free. With `--instances DIR` each server registers itself in `DIR` (`toolkit-PORT.json`,
marked stopped when it ends), and `--replace-running` also stops every other registered server that still answers, so
only one Toolkit runs. These act once, when you start the server; no page request can start or stop anything.

**At start**, once the port is its own, the server removes a container it names after its port (the Monitor's reader
`amiwind-toolkit-monitor-PORT`, the Mesh Compare export `aw-toolkit-mesh-export-PORT`) when an earlier server left one
behind, since a leftover would keep the new reader from starting. With `--progress` and `--results` it warns when the
tracker data is more than `--progress-stale-hours` (6; 0 turns it off) older than the newest build result: a delivered
build was not ingested ([Making the data](#making-the-data)). A stop request (Ctrl+C, or SIGTERM where the system has
it) stops its containers too.

**Straight from disk.** Open `amiwind-toolkit/index.html` in a desktop browser
and pick the files with the **Status**, **Island (local)** and **Maps folder
(local)** buttons. Browsers do not let a page opened from disk read other files
by itself, so each one has to be chosen.

## Your data

1. **Status.** Every image build writes `world-progress.json` (counts and status
   only, no names) next to `entity-tracker.json`.
2. **Island (local)**, optional, made from your own `Morrowind.esm`:

   ```bash
   python3 tools/world_progress_background.py --esm /path/to/Morrowind.esm --out island.png
   python3 tools/world_progress_background.py --esm /path/to/Morrowind.esm --out island-world.png --style world
   python3 tools/world_progress_background.py --esm /path/to/Morrowind.esm --out island-cells.json --style cells
   ```

   `island.png` is the topographic view, `island-world.png` the look of the
   game's own World map, and `island-cells.json` the Local level: each cell's
   terrain, its original placements, and the place and region names.
3. **Maps folder (local).** A build's `id1/maps`, for the 3D Inspector: Quake maps (`.bsp`) and
   CHIM maps (`.chim`); where a map has both, the `.chim` is used, as the engine does.
4. **Build folder (local).** A build's image `id1` folder (or a delivered copy: `maps`, `chim`, `chimi`): the World
   Map then opens a cell's CHIM frame and any room the build holds in the 3D Inspector without a server (the files are
   handed to the inspector; only the room maps' headers are read to name the rooms).

## The header

Every Toolkit page starts with the same header: the AmiWind logo, "Toolkit" with "Last updated with AmiWind vX" under
it, the **?** help button, the page's own name, and the page buttons (on the main page, its tabs).

**Now running.** When `tools/toolkit_serve.py` serves the Toolkit, the right end of the logo row says what runs now. It
is one line, a button with a summary: **Running: 2 builds, 1 gate** (each kind counted: builds, gates, steps, live
sessions, a playtest, lines of your own), or **Idle** when nothing runs, with a green dot while something does. Its
tooltip lists every running thing. Click it (or press Enter on it) to open the lines; click again, or press Escape, to
fold them back. The lines open as a box under the summary, over the page, so neither opening them nor their changing
moves the page. One line per running thing, each a link to its page:

- a build: `Now building v0.0.76-dev3 full: stage 5 of 12 (world: 340 of 1200 cells), 4 of 12 stages done, 41 %`, and
  under it when it started (a full stamp: your local time and zone, then UTC), how long it has run and the time left
  the [Monitor](#monitor) expects; a build whose progress has not moved for five minutes says so, in amber;
- a gate: its number and the part that runs (`Gate 18240 running: suite`), with its elapsed time;
- the other steps the step-time ledger (`--step-times`) has open, with how long that kind of step usually takes;
- the [Live Feed](#live-feed): how many sessions write to the live folder now, their macros and steps, and how many
  have stalled (in amber);
- a [playtest](#playtest): what plays, on which build, its step and when it started;
- lines of your own (`--now-extra`, below).

**Which builds count as running.** A build writes its progress file every few seconds while it lives (every 5 seconds
while it starts, every 10 while its stages run). The panel shows a build only while that file was written in the last
20 minutes (the builder's own stall line; a file that names a longer write interval of its own gets three of those
intervals and 30 seconds) or, when the server was started with `--machine-jobs`, while a container of that build's own
runs (the master builder names them `aw-STEP-RUN`). A build that stopped without writing a result, such as one that
ended during its start-up, therefore leaves the panel at most 20 minutes after its last write, however its files were
left. A build with no time of any write at all is not counted as running. A build of an older release line than the one
the server serves (the followed record's version with `--follow`, else the checkout's `VERSION`) is never shown as
building. The builds left out are named in the summary's tooltip ("Not shown as running: ...").

**Collapse and hide.** The panel starts folded to its summary. The small **x** beside it hides the panel; the **?** help
panel then has a **Show the running panel** button that brings it back. Folded, open or hidden is remembered for this
browser (in its local storage, under `amiwind-toolkit-now-panel`) and applies on every Toolkit page and tab; a browser
that keeps no storage starts folded each time. Hiding the panel leaves the activity dots on.

A line too long for the room is cut; its tooltip has all of it. The header asks the server every 5 seconds (every 30
while the browser tab is hidden), renews the summary and the lines on every answer and drops the lines of what has
ended; when the server does not answer, the last summary and lines stay, dimmed, until it does. Only the header asks:
the pages inside the main page's tabs ask nothing of their own. Opened from a file, or from a server without this
endpoint, the header shows no panel.

**Activity dots.** A green dot on a page button says something is active there: **Build Monitor** while a build or a
gate runs, **Live Feed** while a session writes to the live folder, **Playtest** while one runs, and **Dev Tracker**
while maintainer notes wait for an answer (only for a browser that may read the notes, [Dev Tracker](#dev-tracker)). A
line of your own can light any page's button. The dot is never the only sign: its tooltip and its accessible label say
what is active ("now active: gate 18240 running (suite)"), and so does the button's own tooltip.

**In a narrow window** (760 pixels or less) the panel leaves the logo row and shows at the end of the folded page menu
when it is opened, with the same summary, folding and hiding; there its lines open inside the menu. The three-line menu
button carries a dot while anything is active.

**The endpoint.** `GET /api/now` answers one small JSON document (format `aw-toolkit-now-1`) made from what the server
was started with. A source it was not given is an empty part; a source that fails says why under `errors`, and the rest
is answered as usual.

| Part | From | Holds |
|---|---|---|
| `builds` | `--builds`, `--builds-command` or `--monitor-docker`; `--build-eta-history`; `--machine-jobs` (the build's own containers) | each running build: run, version, kind, stages done of total, the running stage with its units, percent, started, elapsed, time left, seconds since its progress was written |
| `builds_left_out` | the same | the builds not counted as running, at most 8: run, version, kind, why (`silent`: not written within its limit and no container of its own; `unmeasured`: no time of any write; `old line`), seconds since the last write |
| `working_line` | `--follow` or `VERSION` | the release line served (`v0.0.76`); builds of an older line are left out |
| `gates` | `--machine-jobs` (the gate's containers) and `--step-times` | each running gate: number, phase, elapsed |
| `steps` | `--step-times` | the other open steps, with elapsed and their kind's usual time |
| `live` | `--live` or the settings file | the sessions writing now, the stalled ones |
| `playtest` | `--playtest` | whether one runs, and what |
| `notes` | `--maintainer-dir` | the notes not yet answered, counted only for a browser that may read them |
| `extra` | `--now-extra` | your own lines |

The document is made at most once every 4 seconds for every page that asks, and only while a page asks; with
`--machine-jobs` it lists the running containers once (`docker ps`, nothing else) for both the gates and the builds. The step-time
ledger is read once, then only what was added to it; an open step far past its kind's usual time (four times its 90th
percentile, at least 15 minutes, at most 12 hours) is taken as ended without its end line and not shown.

**Lines of your own.** `--now-extra FILE` names a file of JSON lines that a script of yours writes (a release route, a
chain of builds, a test run): one object per line, `{"kind": "chain", "text": "Dev chain: step 3 of 7 (gate)"}`, with
the optional `"detail"` (the smaller second line), `"link"` (a Toolkit page, such as `monitor.html?run=RUN`), `"page"`
(the page whose button gets the dot: `monitor`, `live`, `playtest`, `tracker` or another page's key; without it, the
page its link opens), `"since"` and `"until"` (epoch seconds: since when it runs, shown as its elapsed time, and after
when it is no longer shown). The file is read again when it changes and need not exist when the server starts. A line
of another form is left out (the document counts them under `extra_file`), and when the file has not been written for
ten minutes its lines turn amber and say so. Write the file whole and rename it into place, so that the server never
reads half of it.

```bash
python3 tools/toolkit_serve.py --monitor-docker VOLUME:PATH --step-times steps.jsonl --live LIVE --now-extra now-extra.jsonl
```

## The tabs

### World

![World view: the whole island on the topomap, with Balmora and Seyda Neen outlined as full town maps and named places and interior entrances shown](images/amiwind-v0.0.31-toolkit-world.png)

Historical interface and data; these totals are not current coverage. See the
[dated coverage guide](chim/CHIM_PROGRESS_MAP.md) for separate audit, native and package records.

![World view in v0.0.36 with the CHIM progress tracker: each cell coloured by its conversion status, the headline and the legend](images/amiwind-v0.0.36-toolkit-world-chim-tracker.png)

Historical interface and data; these totals are not current coverage. See the
[dated coverage guide](chim/CHIM_PROGRESS_MAP.md) for separate audit, native and package records.

Vvardenfell's exterior cells, one square per cell, north up.

- **Bottom layer** (‹ dropdown ›): the topomap (terrain converted for the whole
  island; the basis every other layer sits on) or the game's own World map look.
- **Layers**: topomap, heatmap of original entities, share of entities placed,
  full town/area maps (white border, black outline), content missing, interiors,
  named places, points of interest (interior entrances: green converted, white
  not converted), maintainer-checked cells, cell grid. More switches behind the
  cog (Options).
- **Map metrics** (only when a metrics layer is loaded): the estimated heap and
  BSP limits of every exterior cell; see [Map metrics layer](#map-metrics-layer).
- **Collapsible panel**: the summary line (island totals) stays at the top with a thin line under it. Below it, each
  block of controls (the colour legend, the file pickers, the layer views, Map metrics and the CHIM Progress Tracker)
  has a triangle button, ▾ open or ▸ closed, before its title, and **Collapse all** / **Expand all** folds the lot, so
  the map gets the room. Folded blocks keep their settings. Each block's state is remembered in this browser (everything
  starts open); the Monitor tab folds its run, log and timeline controls the same way.
- **Grid: on | off** at the map's top left switches the cell grid, in step with
  the Cell grid layer.
- **Paint: on | off** and the copy button next to it: with Paint on, a click or drag marks cells (a drag
  that starts on a marked cell erases; Esc clears). Shift-drag, in any mode, selects the rectangle from the
  start cell to the pointer (or erases it when it starts on a marked cell). The copy button puts the
  marked cells on the clipboard as a CHIM cell list (`aw-chim-cells-1` JSON with place names), the format the
  builder's `--chim-regions @FILE` reads.
- **Zoom**: − / reset / + at the top right, the mouse wheel, or drag to pan.
- **Keys**: while the map is active (clicked, or under the mouse), the arrow
  keys or WASD pan it: up/W north, down/S south, left/A west, right/D east.
- **Hover**: the tooltip gives the cell's place and region, its map, entities
  placed against the original, interiors converted and named places. Over an
  interior-entrance marker the marker turns gold and the tooltip starts with
  "Highlighted: <name>".
- **Click** a cell: the Selected-area bar names it ("Selected area: Balmora
  (West Gash Region) · cell -3, -2 ...") and **Local view** opens it.
- **Copy state (JSON)**: the AmiWind version the Toolkit ships with ("version",
  for example 0.0.64-dev5), the Toolkit's own counter ("toolkit_build"), the
  loaded data, the layers and the selection, ready to paste into a bug report
  or a message. The Polycount inspector's JSON copies carry the same AmiWind
  version as program.version.

### Local

One cell up close: its terrain, its named places and every original placement
(filled = placed, red ring = not placed), counted by kind (statics, doors,
lights, containers, NPCs and more), and the list of places in the cell with
whether each interior is converted. **Map** lists what the cell can be opened
as; **Show in 3D** opens the chosen one in the 3D Inspector tab:

- **The CHIM frame that holds the cell**, first, on every cell the newest build holds on CHIM: the frame the CHIM
  Progress Tracker's memory audit names for the cell, else the served build's own cell table (below). A town cell
  opens its town's frame (Balmora's frame holds nine cells). With a served build (`--served-build`) **Show in 3D**
  opens that frame of the build's open world in the 3D Inspector; opened from disk, the inspector names the frame
  to pick after **Open CHIM world**.
- **The frame's own maps** (a town's `-chim` map: its entities as markers), then the built maps of the older World
  progress table.

With nothing to open, the World tab's **Local view** button says why (for example "not in the newest build"), and
**Show in 3D** says so again when clicked. Without `island-cells.json` (made from your own `Morrowind.esm`, see
[Your data](#your-data)) the Local view shows the tracker's record of the cell instead of the terrain picture: its
state, its objects by type (placed in the original and converted by the build) and its region. A served Toolkit
takes `island-cells.json` from `--data`, or from the `--progress` folder when `--data` has none.

### 3D Inspector

The compiled geometry of a built map: from above, fly view or orbit, with
wireframe or solid display, optional textures with your own palette, polygon
heatmap, collision preview, a compass and orientation gizmo, face selection and
markup for planning, and session export. Until a map is loaded it says so under
the crosshair. Open a map with **Show in 3D** in Local, or with **Open BSP /
CHIM / JSON** in the inspector itself. A Quake map (`.bsp`) shows its polygons;
a CHIM map (`.chim`) shows its entities and names the CHIM frame that holds its
geometry; **Open CHIM world** shows a frame of a build's CHIM world with the
memory each player position needs (every world format the builder writes, 0.5
to 0.12: compact and generated terrain records, placed records turned by all
three angles, reach references), and `map-inspector.html?world=URL&cell=X,Y`
opens the frame that holds an exterior cell
([CHIM maps and CHIM worlds](POLYCOUNT_INSPECTOR.md#chim-maps-and-chim-worlds)).

![3D Inspector on a CHIM map (.chim): its entities as markers and the CHIM frame that holds its geometry](images/amiwind-v0.0.36-toolkit-inspector-chim-map.png)

![3D Inspector on a CHIM world: a Balmora frame from above with the memory overlay and the worst position's ring](images/amiwind-v0.0.36-toolkit-inspector-chim-world-memory.png)

Fly with WASD (E/Q up and down); the **Speed** slider (0.05x to 4x, scaled to the
size of the loaded map) sets the pace, Shift flies 4x faster and Ctrl or Alt 4x
slower.

The inspector also works on its own:
[`amiwind-toolkit/map-inspector.html`](../amiwind-toolkit/map-inspector.html),
[details](POLYCOUNT_INSPECTOR.md).

#### CHIM rooms and collision data

A CHIM room keeps its meshes in the interior store: `chimi/rooms/<room>.crm`
lists the placements, `chimi/world.cwi` and its packs hold the models. The
**CHIM room** panel opens an image's `id1` folder (or the build's
`chim-interiors` folder) and shows one room; a served store opens with
`map-inspector.html?rooms=/chim-world/NAME/&room=<room>&heat=collision`.

Every placed model is split into two parts:

- **drawing**: faces, edges, vertexes, texture data, lighting, the hull 0 nodes
  and leaves, and the planes the faces and nodes use;
- **collision**: the clipnodes (the standing hulls 1 and 2), the collision piece
  table that placed traces test, and the planes only the clipnodes use.

The selection shows faces, triangles, both byte counts, the planes by use, the
clipnodes each hull reaches and the deepest chain a trace can walk, the collision
pieces, and the collision / visual ratio by bytes and by counts (clipnodes and
pieces per face). The panel totals the room twice: each stored model once, and
every placement.

The **Heat** switch colours the scene by **Visual** (vertex density, as before),
**Collision** (collision bytes per placed model) or **Ratio** (collision /
visual bytes).

The same split for a whole build: `python3 tools/collision_census.py RUN`
(in the build container) reads every model of the open world and of the rooms
and writes `collision-census.json` and `collision-census.md`, sorted by the
byte ratio. Every image build runs it with the size ledger: the 20 worst models
are in `size-ledger.json` and the build summary, and a model warns (never
fails) when its collision bytes are more than 2.0 times its drawing bytes and
at least 64 KiB. The threshold comes from the v0.0.64-dev3 census of 37,706
models: the byte ratio's median is 0.044, and over the 632 models with at least
64 KiB of collision its 90th percentile is 2.03 and its maximum 2.98.

#### Sub-cell cuts and the divider

The **Sub-cell cuts** panel shows where a map is, or would be, divided: region
borders and section cuts are drawn as translucent coloured rectangles standing
through the map, in the perspective and the From above views, with a label on
each. Hover one for its name and position. **Show cuts and region borders**
turns them all off; **Show coverage** turns off the dashed coverage outlines.

- **Load cut overlay JSON** draws an overlay written by
  `tools/region_cuts.py` (or exported by the divider). For a town region map:

  ```bash
  python3 tools/region_cuts.py town --config config/balmora.json --map bm019 --out bm019-cuts.json
  python3 tools/region_cuts.py town --config config/seyda-bounded-regions.json --map sn012 --out sn012-cuts.json
  python3 tools/region_cuts.py plan --plan section-plan.json --out room-cuts.json
  ```

  A town overlay holds the map's own core (solid) and coverage (dashed) plus
  the cores of every region that reaches into it, so the borders you see are
  the sub-cell cuts that pass through that map. A section plan overlay holds
  each section's coverage box and each portal as a plane at its split.
- **The divider** adds cuts by hand: **Add X cut** (a plane of constant X) or
  **Add Y cut**. Move a cut with the position box or slider, or drag it in
  **From above**; drag its end squares to shorten it. Undo and Redo cover every
  cut change. The panel lists, for every section between the cuts, its faces,
  the placements inside it and straddling it, lightmap bytes and an estimated
  heap share against the 11,534,336-byte map budget (an estimate, with its
  method printed under the numbers).
- **Export cut overlay JSON** saves the cuts and sections as an overlay;
  **Export section plan JSON** writes them in the format of
  `tools/prepare_interior_sections.py` (2 to 8 sections, one portal per shared
  cut), with the fields only a build can supply marked `PENDING`. **Import
  cuts** reads either file back. Nothing is installed or changed in any map.

Interiors are divided at doorways and corridors first
([interior sections](INTERIOR_SECTIONS.md)); the divider is where you try those
cuts against the actual polygons before writing the plan. Format and method:
[sub-cell cuts](POLYCOUNT_INSPECTOR.md#build-020-sub-cell-cuts-and-divider).

## Map metrics layer

The Map metrics layer shows, for every exterior cell, how close the maps
covering it come to the engine's limits: the estimated map heap against the
11,534,336-byte budget, and faces, texinfo, nodes, clipnodes, marksurfaces,
vertexes, edicts, inline brush models, static flames and lights against
theirs. It is an estimate made from your own game data, before anything is
converted, so you can see where the world will not fit and plan the sub-cell
cuts there.

### Making the layer

1. Run the builder's world estimate on your own Morrowind data files. It writes
   `metrics.json` and `metrics.csv`, one row per proposed map: every exterior
   sub-cell region (its core cells, set and counts) and every interior cell,
   each with `cur_*` columns (what the converters convert today) and `evr_*`
   columns (every placed object converted, actors as edicts).
2. Serve it with the Toolkit. The server converts the table when it starts:

   ```bash
   python3 tools/toolkit_serve.py --data DIR --maps MAPS_DIR --metrics metrics.json --open
   ```

   Or convert it once into the smaller layer file and serve that:

   ```bash
   python3 tools/world_metrics.py metrics.json --out world-metrics.json
   python3 tools/toolkit_serve.py --data DIR --metrics world-metrics.json
   ```

   Opened from disk, pick `world-metrics.json` with **Metrics (local)**.

The layer file (format `aw-world-metrics-1`) holds, per exterior cell, the
worst value of each metric among the regions whose core lies in the cell, its
ratio to the limit and the region it comes from, plus the cell's region list;
every region's values; every interior's values; and summary counts. Optional
columns missing from the table are left empty. It holds names and numbers from
your game data: keep it with your own files. Without `--metrics` the server
serves no layer and the World Map shows no Map metrics bar.

### Reading it

- **Map metrics** switches the layer; it widens the map to Solstheim.
- **Metric**: heap, faces, texinfo, nodes, clipnodes, marksurfaces, vertexes,
  edicts, inline models, static flames or lights.
- **Current content | Everything**: today's converters, or every placed object.
- **Texinfo limit**: 32,767 today or 65,535 planned.
- **Colours** (value / limit, as on the world heat map chart): the palest blue
  is up to 50 %, then one darker blue per 10 % up to 100 %; red is over the
  limit. Bloodmoon (Solstheim) cells have a dark outline. Town labels come
  from your local `island-cells.json`.
- The bar and the side panel count the cells that hold at least one region
  over the limit, and the cells with objects.
- **Hover** a cell: its coordinates and name, the worst value, its share of
  the limit and the region it comes from.
- **Click** a cell: the panel under the map lists every sub-cell region with
  its core in the cell, with all its numbers; the region that sets the cell's
  value is outlined for each metric. **3D** opens a region in the 3D Inspector
  when a map of that name is in your maps folder; the built maps covering the
  cell are listed with their own **3D** buttons.
- **Interiors table**: every interior (the Tribunal set is interiors only),
  filtered by set, by name and by "over any engine limit" (lights excluded) or
  "over the selected metric's limit", sorted by any column.
- **Copy state (JSON)** includes the layer, metric, content, counts and the
  clicked cell.

The limits are the engine's own: `AMIWIND_HEAP_MB` (the map heap budget),
`MAX_MAP_FACES`, `MAX_MAP_NODES`, `MAX_MAP_VERTS`, `MAX_MAP_MARKSURFACES`, the
clipnode count check (65,520), `MAX_EDICTS` (600), the inline model budget
(220), `STATIC_FLAME_MAX` (128) and `MAX_DLIGHTS` (32, as if every light were
a dynamic light). `tests/test_world_metrics.py` checks them against the
sources.

## CHIM Progress Tracker

The CHIM Progress Tracker drives and shows the whole-island conversion to CHIM, cell by cell: one record per
exterior cell, the interiors reached from it, what is converted, what each audit found, what the legacy converters had
mapped there before, and the order to convert the rest in. It is built on the data the Toolkit already has (the
World progress table for the legacy mapping quality, the Map metrics layer for risk and cost) and adds the CHIM side.

A headline sits at the top of the Toolkit page, on every tab. Its top row is the **Full Morrowind Game of the Year
Edition (Morrowind + Tribunal + Bloodmoon)**: all lands together in three columns, **open terrain ready**, **rooms
ready** and **total ready**, and the game's scripts ready. Vvardenfell (Morrowind), Mournhold (Tribunal) and Solstheim
(Bloodmoon) hang under it as branches of a tree, each in the same three columns with its own lines under it; the
figures of the top row are the sums of the three. The arrow at the side of the block folds it to that one row (folded on
a first visit) and each land's arrow folds its own lines; the browser remembers both. A last row, under the block, is for
the build (how many cells are in the game and the newest ingested build). Ready means in the game on CHIM, the same for every
land; a room in the game as a room map of our own is ready and named on the land's line as a special interior; a
district a land presents as open terrain (Mournhold's five) is counted once, under open terrain, and everything not
ready is named with its reason, a room no door leads to as a room still to build
([ready, per land](chim/PROGRESS_TRACKER.md#ready-per-land-one-count-for-every-land); the same numbers as that page and
the README, from one generator). Under each land, on a line of its own, are the audit figures: **Fully approved cells**,
**Fully approved terrain**, awaiting lighting and the release the eligible figure is for (Vvardenfell's 1,390 cells with a
LAND record: 1,292 land cells and 98 sea-floor cells; open ocean is apart, see
[what we count](chim/CELL_TRACKER.md#what-we-count)). Older tracker data without the readiness count draws the earlier
rows: Done means converted and eligible for the release; "Fully approved" means not a single
polygon off and approved by the project maintainer, so it can be lower than Done. The release in the eligible figure is
computed from the VERSION file whenever the data is written (`tools/cell_progress.py`, `restamp` refreshes it without a
new ingest), and `tools/tracker_version_check.py` (run by the pregate and the gate) fails when the data or the pages show
a version that does not match VERSION. A cell counts as passed only when it is converted **and
every audit that was measured passed**. Audits that were not measured are
counted apart ("unmeasured audits on N converted cells") and are never counted as passed. Under the headline are the
breakdown (maintainer-approved, playtested, audits passed, converted with failing audits, converted with nothing measured,
not started) and a history line (passed cells per day). Click a number to highlight those cells on the map.

Above the World map a view switch offers one pane per map: Vvardenfell (the base game), Solstheim (the Bloodmoon expansion, the same grid framed on the island, with its rooms under the map) and Mournhold (the Tribunal expansion, a screen of its own with its districts and rooms). Each pane shows its own done, partial and missing counts, and a line under the switch gives the completion rate of each. A data set without an expansion hides its pane. The headline's rows for Solstheim and Mournhold read the same figures as these cards: the rooms in the game (for example "rooms 89 of 96 in the game"), the cells in the game, and both together, so an expansion whose rooms are in the game never reads "not started". On the Mournhold screen a click on a tile picks the room, and **Open ... in 3D** under the screen opens it in the 3D Inspector; the rooms listed under the screen have the same **3D** buttons as the interior tracker. Details: [the expansion views](chim/PROGRESS_TRACKER.md#the-expansion-views-solstheim-and-mournhold).

The view switch starts with **Full Morrowind GOTY Edition**, chosen until you choose another: the whole Game of the Year
edition, Morrowind with the Tribunal and Bloodmoon expansions. Its figures are the three games' cells and rooms added up
(every room counted for the game of its master), and its view is the whole map with the expansions' rooms on the screen
under it. A data set with one game has no such button.

**Completion by part of the game.** Under the view switch a panel gives the **Full GOTY Edition** (first and chosen by
default), then Morrowind (Vvardenfell), Tribunal (Mournhold) and Bloodmoon (Solstheim), by number: the cells and rooms
ready, the scripts by state, the variables, the things placed by kind, the start scripts and the load doors, every count
opening the list behind it; what no source measures yet says "not measured yet". For the whole edition the cells, rooms,
placed things and load doors are the three lands' added up (each belongs to one land), and the scripts are given per game
(a record a later game overrides counts in each, so they are not added up). The room list groups each room under the
land of that count, so a land's group and its count hold the same rooms. Details: [completion by part of the
game](chim/PROGRESS_TRACKER.md#completion-by-part-of-the-game-goty-morrowind-tribunal-bloodmoon).

**Folding.** Every big section of the World page folds to its title with the arrow at its side, like the control blocks:
the view switch, the completion panel, the rooms screen and the interiors table. The browser remembers each; they start
open, and the headline block above them starts folded.

**The rooms heatmap.** On the Mournhold screen (and under Solstheim's map) **Colour by** switches the room tiles from their
state to their drawn faces in the served build: every placement counts its model's faces (the face lump of the model in the
rooms store), so a room crowded with lamps and furniture reads hot. Hovering a tile names its faces and its heaviest models;
under the screen the heaviest rooms of the view are listed with their heaviest models (faces x placements) and a **3D**
button that opens the room in the 3D Inspector with the polygon heatmap on. The figures come from `/build/room-faces.json`
of `toolkit_serve.py --served-build` (read once per delivered copy, from the copy's rooms store).

**Expansion views.** Solstheim is on the main map view beside Vvardenfell. Mournhold has no exterior, so it has a map
screen of its own (its districts and rooms) behind a view switch above the map. Each view shows its done, partial and
missing counts, and the completion of Bloodmoon and Tribunal is shown beside the base game's. A build without an
expansion shows no view and no figure for it. Details: [the expansion views](chim/PROGRESS_TRACKER.md#the-expansion-views-solstheim-and-mournhold).

### Making the data

The data is derived from your own Morrowind files and your own build output, so it lives in a private folder, never in
the repository. `tools/cell_progress.py` is the only writer of that folder:

```bash
python3 tools/cell_progress.py ingest --out DIR \
    --progress world-progress.json --metrics world-metrics.json --cells island-cells.json \
    --bugs docs/bugs/bugs.json --ledger build-ledger.jsonl --areas config/cell-progress-areas.json \
    --chim-run balmora=BUILD_FOLDER --chim-run seyda=OTHER_BUILD_FOLDER \
    --data-files "Morrowind/Data Files" --png
```

- `--chim-run NAME=PATH`: a folder written by `chim_build --validate --stats` (its `chim-receipt.json`,
  `chim-validate.json`, `chim-stairs.json`, `chim-heap.json`, `chim-zone-walk.json`, `chim-stats.json`; every report is
  optional). Which cells a build converted comes from the chunks the frame owns placements in. The digest of each run is
  kept in `DIR/runs`, so later ingests need no access to the build folders. `--run-label` and `--run-commit` record a
  label and the source commit.
- `--data-files` parses your game files once into `DIR/mesh-census.json`: per exterior cell the references by type, the
  unique meshes, the doors and where they lead; per interior cell its counts and doors. Without it the tracker still
  works, without contents, mesh numbers and interiors.
- `--door-graph door-graph.json --batch-plan batch-plan.json` (made by `tools/door_graph.py`,
  [DOOR_GRAPH.md](chim/DOOR_GRAPH.md)) add the interiors: every interior cell of the game as a room with its state,
  batch and reasons, none left out. `--chim-rooms FILE` (repeatable) is a CHIM rooms receipt or a build's
  `chim-interiors.json`: the rooms on CHIM rooms. Without them the tracker works as before, without the interior
  tracker.
- `--presented presented-data.json` (the receipt of a presented data folder, `tools/presented_data.py`) adds
  Mournhold's outdoor districts as exterior cells. Each cell of a district's block is a cell of Mournhold (island 3),
  named after its district, with no LAND and no census row, so its contents stay not measured until it is converted.
  The World Map counts these cells on the Mournhold card beside the district rooms. Without the receipt the data is
  the same as before.
- The command remembers its inputs (`DIR/sources.json`). Run it again after every build; it is idempotent: the same
  inputs give the same files. Anything it cannot measure is `not_measured`, never a guess.

Other commands, all of them go through the same ingester:

```bash
python3 tools/cell_progress.py result --out DIR --file RESULT.json    # per-cell stats, audits, errors from the conversion job
python3 tools/cell_progress.py record --out DIR --mechanism seam_tears --build NAME --status passed --cells "-3,-2 -3,-1"
python3 tools/cell_progress.py maintainer  --out DIR --status playtested --cells "-3,-2"    # or approved
python3 tools/cell_progress.py export --out DIR --csv cells.csv --json cells.json
python3 tools/cell_progress.py status --out DIR
python3 tools/cell_progress.py render-md --out DIR    # writes docs/chim/CELL_TRACKER.md (generated, compact, public)
python3 tools/cell_progress.py check-md               # header, private content and policy section of the committed page
```

`render-md` writes the public page [docs/chim/CELL_TRACKER.md](chim/CELL_TRACKER.md): the headline ("Done: N of 1,390"), a
"What we count" table that names every cell count and checks that they add up,
totals, a table per ring, failures by mechanism class, objects by type and an import policy generated from the code's own
constants. Re-run it after every ingest; the page is never edited by hand. `check-md` (and the test suite) fails when the
committed page lacks its generated header, mentions a private path, or has an import policy that no longer matches the code.

Completion levels (map fill, headline and totals): **Terrain complete** (shown as "Fully approved terrain") = all audits
pass and every placed object except actors is converted (bright green); **Cell complete** (shown as "Fully approved
cells") = terrain complete and every actor converted too (the same bright
green plus a solid white border around a run of such cells; the legacy full town/area map border is dashed amber).

**Lighting** (`tools/cell_lighting.py`): a cell is only complete when it is lit like the original, so both completion
levels also need the lighting audit to say **lit**. The audit compares the original light placements of the cell (from
`--data-files`: by class, with and without a mesh, with their lightstyles) with what the CHIM build lit: how each light
reaches the frame (baked into the lightmaps, only through the night lamp table, or not at all) and how many terrain and
model surfaces carry real light data. Status **lit** (every light baked, every surface lit), **partial**, **unlit** or
**not measured**. A build that does not report its lighting figures (`stats.lighting`: `mode`, `terrain_faces`,
`terrain_lit`, `model_faces`, `model_lit`, `baked`) is read as lighting mode `lamps` (constant terrain light, models
without lightmaps, night lamp table), and the cell panel says so. Colour by **Lighting** shows it on the map; the
headline and the generated page carry an island-wide lighting line. Lights deferred for want of a light path (lights
without a mesh) are judged by this audit, not by the Lights category.

A cell the conversion job found to hold nothing but terrain and water is sent with `"status": "empty"`: it gets its own
status and chip, **empty sea**, and is never counted as passed or converted. A converted cell whose only problem is hull-chain depth is sent with
`"policy_pending": true`: status **hull policy pending**, counted neither as passed nor as failing.

A result file (`aw-cell-result-1`) carries per cell: `converted`, `errors`, `audits` (mechanism, status, detail) and a
`stats` block (records, meshes new/reused, faces before/after, textures, bytes, chunks, hull, memory, vis, time). Every
field is optional. The audit mechanisms are the ones listed in `MECHANISMS` in the tool: format validation, stair walk,
memory fit (zone ring and heap), seam tears, hull bevels and chain length, sky-bank texels, hidden faces, far-terrain
coverage, sprite shape, actor grounding and doors/interior links. An audit result measured on another build than the
cell's current one is shown as stale and counts as not measured.

### Showing it

```bash
python3 tools/toolkit_serve.py --data DIR --maps MAPS_DIR --metrics world-metrics.json --progress DIR --open
```

The **CHIM Progress Tracker** bar folds to its title with the arrow in front of it (the
choice is remembered in the browser). To look at a build's CHIM world in the 3D Inspector, add
`--chim-world NAME=DIR` (the build's `chim-world` folder) and open
`amiwind-toolkit/map-inspector.html?world=/chim-world/NAME/` ([Polycount inspector](POLYCOUNT_INSPECTOR.md)).

**Serving a delivered build.** `--served-build DIR` serves a build's outputs so that the World Map and the Polycount
inspector open them by default, with no file picker. `DIR` holds one copy, or several copies in sub-folders (the newest is
served, and a copy added while the server runs is picked up without a restart). A copy is laid out as the build wrote it:
`maps/` (the compiled maps, `.bsp` and `.chim`), `chim/` (the CHIM world: `world.cwi` and `frames/`), `chimi/` (the rooms
store: `world.cwi`, its packs and `rooms/*.crm`) and a `SERVED-BUILD.json` naming the build (label, version, run, commit),
written last so a copy still being written is never served. The server answers `/build/config.json` with the build's
label, maps and rooms, and `/build/cell-maps.json` with the frame that holds each exterior cell and that frame's maps
(read from the copy's ownership table `chim-regions.json`, its world index and frame files and its map heads, once per
copy: a cell's region frame, else the town frame whose chunk area holds the cell's centre), and `/build/rooms.json`
with the built room of each interior cell (from the room maps' `_aw_cell_id` and `_chim_room`); the World Map's Local view
opens any of the maps by name and the frame of a clicked cell; the inspector, opened with no `map`,
`world` or `rooms` in its address, lists the maps and the rooms, opens the CHIM world, and
`map-inspector.html?room=NAME` opens a room by name. `--maps` and `--chim-world` keep working beside it.

**Making a served copy.** `tools/toolkit_served_copy.py` writes that layout from a build's run folder, so a server
given the folder shows each new build by itself:

```bash
python3 tools/toolkit_served_copy.py copy --run RUN --out SERVED_DIR [--name NAME] [--label TEXT]
python3 tools/toolkit_served_copy.py list --out SERVED_DIR
```

`--version V` and `--commit SHA` are kept in the copy's `SERVED-BUILD.json` beside the label.

It copies `image/boot/id1/maps/` to `maps/`, `chim-world/chim/` to `chim/`, `chim-interiors/chimi/` to `chimi/` (the
last two when the build made them) and the run's `chim-world/*.json` and `chim-interiors/*.json` records into
`SERVED_DIR/NAME` (by default the run folder's name). The copy is written as `NAME.partial`, renamed when whole, and its
`SERVED-BUILD.json` is written last; an earlier copy or an unfinished one of the same name is renamed aside
(`NAME.old-TIME`), and `finish --name NAME` completes a copy whose run stopped after the files were copied. Nothing is
ever removed: `list` and every copy name the copies older than the newest `--keep` (2), which are yours to remove. A
rename the system refuses for a moment (a file scanner holding the new folder) is tried again for up to two minutes.
The files are copied side by side, `--processes` (4) processes of `--threads` (16) threads each; `--threads 1
--processes 1` copies one file after another. The copy is the same either way: the same folders, bytes, modes and
modification times. Into a folder shared from another system, where each file waits on its own round trips, this
matters most: a build's 56,000 files took about 30 ms each one after another, and about 2 ms each side by side.

**The "?" next to the word Toolkit** (on every Toolkit page) is a button: a click, Enter or Space opens a short help panel for
the page that is open (what it shows, its controls, a link to its docs page); Escape or a click outside closes it.

**The headline** shows one block per land: the land and its main figure as the heading (for example *Done: 1,390 of 1,390*),
the other figures (fully approved cells and terrain, awaiting lighting, eligible for the release) as indented lines under it,
then one line for the build in the game. Long rows wrap inside the window. Under them a rule runs across the window, and the
**Tracker summary** (the state chips, the accounted-for line, lighting and history) folds with its own toggle; the choice is
kept in the browser, and **Collapse all** on the World Map folds it too. The **status strip** judges the data against the newest
delivered build, not the clock: *current (v0.0.64-dev3)* when the tracker data covers that build, *stale: newer build vX not
ingested* only when a newer delivered build exists. The mouse wheel scrolls the page, also over the map; the map zooms with the
wheel only while **wheel zoom** is on (or Ctrl or Alt is held).

`--progress` takes the folder the ingester writes (or its `cell-progress.json`). The file is read again on every
request: run `cell_progress.py` after a build and reload the page (or press **Reload progress**, or return to the window);
the server does not need a restart. The file can be over 100 MB, so the server gives it an ETag (an unchanged file answers
304 and is not sent again), compresses it with gzip when the browser accepts it (about 15 MB, made once per file version),
and serves a small stamp (`/data/progress-stamp.json`) that the page's auto-update checks first: the file is fetched only
when the stamp changes, never twice at once. Without `--progress`, or when you open the pages from disk, use **Import progress**
and pick `cell-progress.json`.

The **CHIM Progress Tracker** layer has its own bar and is exclusive with Map metrics (both colour cells); every older
layer stays selectable.

- **Colour by**: CHIM status; spiral ring; scout risk (the estimator's share of the tightest engine limit); legacy mapping
  quality (grade A full town/area map with 80 % or more of the entities placed, B full map, C terrain with some entities
  placed, D terrain only, E no terrain); lighting (lit, partial, unlit); open bugs linked to the cell; last build time; or
  any single audit.
- **Show**: all cells, any failing audit, any audit not measured, or one mechanism failing or not measured; the other
  cells fade.
- **Sweep order**: the **spiral** goes from the coast inwards, ring by ring (ring 1 touches the sea; sea-only cells that
  hold something are ring 0 and come first; Solstheim is its own island), always stepping to the nearest unvisited cell
  of the ring so the converted area stays contiguous. The **risk** list (scout list) goes riskiest first. Ring numbers are
  drawn in the cells when zoomed in, the next 25 cells of the chosen order are outlined, and the 25 riskiest cells are
  marked with a diamond. Both lists, 300 cells each, are also written to `next.json`.
- **Find a cell or interior**: one search box finds a cell or interior by in-game name, region, coordinates, cell ID,
  our map name or door reference number, and jumps to it on the map.
- **Hover** a cell for its status, ring and rank, risk, legacy grade and failing audits. **Click** it for the record:
  contents; the stats (records by type, unique meshes new and reused, faces before and after, textures, bytes CHIM against
  legacy, chunks, clipnodes and hull depth, zone ring and frame heap, vis, conversion time, errors; fields nobody has
  measured say "not measured"); the legacy mapping quality; every audit with its detail and build; the build provenance
  (build, source commit, CHIM version, world format); the linked bugs; and **the interiors reached from the cell**.
- **Interiors reached from a cell** are found from the door destinations in your game files: the interior cells whose
  doors stand in the exterior cell, with a door inside an interior leading deeper shown indented under it (loops are
  not followed twice, depth is capped at 8). Each row gives the in-game name, the cell ID, our map name where one
  exists, the door's reference number, object and position, the status ("not started" for CHIM, legacy converted or not),
  the contents counts and the linked bug IDs. Click a row for the interior's own page.
- **Overview** (nothing selected): the next ten cells of the chosen order, the audits over all converted cells, totals
  per island and ring, the CHIM builds read, and the **mesh-first view**: the store-once reuse curve (cumulative unique
  meshes against cells converted, in the spiral and risk orders, compared with every cell converting its own meshes) and the
  numbers behind it.
- **Export CSV** and **Export JSON** write the cells shown (after the filter): status, audits and every numeric stat.
- **Interior tracker** (under the map, with interiors in the data): a block that folds like the other blocks, closed
  by default; its title line always shows how many rooms are in the game, not in the game yet and set aside. Opened,
  it lists every interior by island, then by entrance (town or place and its exterior cell), each group folding out
  to its rooms: name (the cell ID), state chip in the legend colours, batch, reasons and master, and, with a served build
  or a build folder chosen with **Build folder (local)**, a **3D** button on every room the build holds (a dash on the
  others) that opens the room in the 3D Inspector (a room with several types, such as the Arena Pit, opens the type its
  door opens). A search box filters the list; clicking a room selects and centres its entrance cell on the map. The rooms with no entrance area are their
  own group at the end. The overview keeps only a short table of rooms per island in the three groups. The
  **Interiors** layer then marks each exterior cell that holds an entrance, coloured by its rooms' state. How the
  states are decided: [Interiors](chim/PROGRESS_TRACKER.md#interiors-every-room-on-the-tracker).

**Seeing the whole island.** The map canvas is sized to the window, so the whole island (Vvardenfell and Solstheim, or what
the loaded data covers) is visible at once: the **fit** button (next to **-**, **reset** and **+**) returns to that view, and
it is the view on first load. You can zoom out further, down to a fifth of the fitted size, and in up to 16 times; zoomed out,
the map sits centred in its frame. Cell-name labels hide when a cell is smaller than 16 pixels on the screen, so a far-out view
stays clean. The rows of controls (files, layers, map metrics, the CHIM bar) fold away behind the **Controls** button, which is
closed by default in a window shorter than 900 pixels; your choice, and the last zoom and position you left, are remembered in
your browser (local storage; the page works without it). The legend wraps beside the map on a wide window and below it on a
narrow one.

**The store-once mesh chart.** At the bottom of the overview the chart answers one question: what does storing every mesh
once save? Its title says it in words, computed from the data (for example "Store-once: 1,777 mesh conversions instead of
38,790 (22x fewer)"). Panel (a) counts meshes converted as cells are converted in sweep order, with store-once against every
cell converting its own meshes, on a log scale so both lines fit; the ring labels sit above the plot, staggered. Panel (b)
compares the two sweep orders by the distinct meshes each has met so far: the spiral order grows one contiguous playable area
from the coast inwards, and the risk order meets the most distinct meshes first, so a bug in a mesh shows up early. The legend
sits below each panel, never over the lines. `cell_progress.py ingest --png` writes the same chart as a picture
(`mesh-curve.png`).

**One header.** Every Toolkit page opened on its own carries the same header as the index page: the AmiWind logo, "Toolkit"
with "Last updated with AmiWind vX" under it, and the page's own name next to it. Inside the Toolkit's tabs only the index
header shows. The standalone 3D inspector export carries the header too, without the logo picture. At the right of the
logo row the header says what runs now, and dots on the page buttons say where ([The header](#the-header)).

The status chips above the map and the status rows of the **legend** come in three groups, so every square says where it
stands:

- **In the game**: what the newest ingested build ships. The land cells in their states (complete, awaiting lighting,
  passed with something deferred, and so on) and **sea, in the game**: every sea cell that build holds.
- **Not in the game yet**: the work left. **Solstheim (Bloodmoon)** is named as such; converted cells the newest build does
  not hold, sea it does not hold, cells not started and the problem states (failing, not converted, hull policy pending)
  are here too.
- **Beyond the world's edge: settled**: squares with no cell record in the original game data that no build holds. They are
  drawn faint grey; their hover text says why: "No cell exists here in the original game data. AmiWind's edge current turns
  the player back before this point, so there is nothing to build."

Each group header gives its number of cells, and a line under them gives **accounted for**: in the game plus settled, out of
every square of the grid. Settled squares count toward "accounted for", never toward the cells in the game. A state with no
cells waits in the **More states** fold-out (open it with its triangle; the page remembers it) and comes back to its group by
itself once it has cells. The tracker works the groups out (`cell_progress.py ingest`: `chim.group` and `chim.state` per
cell, `groups` and `states` in the headline), so the page, the generated cell tracker and `cell_progress.py status` give the
same figures. Tracker data made before the groups existed still draws, with the flat row of chips it had.

The **legend** has a checkbox on every row (an unticked row dims its cells), **all** and **none** buttons, a **Preset**
pull-down (everything, in the game, not in the game yet, eligible for the next release, awaiting lighting, problems only,
not started, lighting, release content; a hand tick switches it to Custom) and a **Version** pull-down with a summary line
per release. "Eligible for vX" names the upcoming release of the release plan, or the version in development when the plan
is older than it. Your choices are
remembered in the browser. The full explanation, every status and the maintainer's release commands are in the
[CHIM Progress Tracker guide](chim/PROGRESS_TRACKER.md); the live figures are on the generated
[CHIM cell tracker](chim/CELL_TRACKER.md). The **Included in build** pull-down shows what each build really
holds (built, packaged or released); a build's own World map lists that build on top. How its data is made is in [Included in build](chim/PROGRESS_TRACKER.md#included-in-build-what-each-packaged-build-holds).

### Sea squares on the map

The map draws the whole grid, so it also shows squares far out at sea. Three kinds look alike but mean different things:

- **Open ocean (silver)**: squares beyond the game's own cells, for example -19,-5. The original game has no cell record
  there, and no build contains them. AmiWind keeps the player near the island with the world-bounds drift (a current that
  turns you back along the edge, [WORLD_BOUNDS.md](WORLD_BOUNDS.md)), so these squares are outside the playable world by
  design, not unfinished work. Selecting one only shows that grid square; nothing is there.
- **Empty sea (blue)**: cells the game defines with no land and no objects, such as the seabed cells. They are built as flat
  seabed with water on top, as Morrowind and OpenMW do for a cell without land, and they count as done.
- **Empty records in open water**: the game data also holds 112 empty cell records in open water (cell -15,-8 is a lone
  example, far from the coast). Every release builds them, so they are in the game. Today some of them still read "open
  ocean, not yet placed in the game", which is wrong; the maintainer reported it as
  [TRACKER-IN-GAME-SEA-LABELLED-OCEAN-48](bugs/TRACKER-IN-GAME-SEA-LABELLED-OCEAN-48.md). Once it is fixed they draw as
  "sea, in the game".

### Sea squares on the map

The map draws the whole grid, so it also shows squares far out at sea. They fall into the legend's groups:

- **Settled (faint grey, beyond the world's edge)**: squares beyond the game's own cells, for example -19,-5. The original
  game has no cell record there, and no build contains them. AmiWind keeps the player near the island with the edge current
  (a current that turns you back along the edge, [WORLD_BOUNDS.md](WORLD_BOUNDS.md)), so these squares are outside the
  playable world by design, not unfinished work. Selecting one only shows that grid square; nothing is there.
- **Sea, in the game (sea blue with green stripes)**: every sea cell the newest build holds. These are the seabed cells
  (built as flat seabed with water on top, as Morrowind and OpenMW do for a cell without land) and the 112 empty cell
  records the game data holds in open water (cell -15,-8 is a lone example, far from the coast). Every release builds them.
  Some of them used to read "open ocean, not yet placed in the game", which was wrong
  ([TRACKER-IN-GAME-SEA-LABELLED-OCEAN-48](bugs/TRACKER-IN-GAME-SEA-LABELLED-OCEAN-48.md), fixed for v0.0.48).
- **Not in the game yet**: a sea cell the game defines that the newest build does not hold is "empty sea" or "open sea, not
  in the newest build"; around Solstheim it counts under Solstheim.

### One Toolkit, your data loaded locally

There is one Toolkit. The public repository carries all of its code and none of the game-derived data: the map layers made
from your Morrowind files, the tracker data of your conversion runs and your build outputs stay on your machine and are
loaded into the same pages with `--data`, `--metrics`, `--progress` or `--build`, or with the import buttons in the page.
Nothing in the pages needs a different copy for different data; what you see differs only by the data you load.

### Track your own build

You do not need the project's data to use the tracker: your own build produces it.

1. **The builder writes it.** A CHIM build (the default builder) runs the cell ingest over its own CHIM world and your own
   Morrowind data in its own stage, `cell-progress`, right after the `chim` stage, and leaves
   `BUILD/toolkit/cell-progress.json` in the build folder. It is on by default and never fails the build;
   `--no-cell-progress` turns it off. Nothing private is involved: it reads only your build and your game files.
2. **Look at it.**

   ```bash
   python3 tools/toolkit_serve.py --build BUILD_FOLDER --open
   ```

   `--build` finds `toolkit/cell-progress.json` in the build folder (and the World Map layers if the folder holds them) and
   serves it on 127.0.0.1 only. Without a server, open the Toolkit's World Map page from disk and use **Import progress** on
   `BUILD/toolkit/cell-progress.json`.
3. **Compare with the project.** Each release publishes a reference file, `docs/chim/cell-progress-reference.json`: cell IDs,
   names as in the public docs, statuses, lighting state, release and each audit's result, plus a few size figures, and
   nothing else (no assets, no textures, no game text). `toolkit_serve.py` serves the repository copy automatically (or give
   `--reference FILE`); from disk, use **Compare with** and pick the file. The **Compare with the project reference** colouring
   then shows each of your cells as the same, better or worse than the project's, so you can see how far your build is.
   `cell_progress.py publish` writes the file; `check-reference` and the test suite scan it for anything private.

#### Live build tracker

A guided build can show its progress on the map while it runs: the cells that have been converted, the current stage, the
cells done out of the total and a rough time left. At the start of a guided CHIM build the builder asks once, in plain words:

- **[F]ile (the default): no server.** The builder keeps a small page and a data file in `BUILD/toolkit/live/` and prints the
  `file:` address of the page. You open it from disk; it loads its data with a script tag, which browsers allow from disk
  (reading files with fetch is what they block), and refreshes the data itself every 10 seconds without reloading, so your
  zoom and selection stay. Nothing listens on your computer. This is the default because it is the least machinery: no
  process, no port.
- **[S]erver:** starts a small local web server (`tools/toolkit_serve.py --build`, Python standard library only) bound to
  127.0.0.1 only, on a free port. It prints `Track the build on the map: http://127.0.0.1:PORT/` when it is up and again in
  the final summary. It is read-only on your build data, runs at low priority, serves only this machine and stops when the
  build ends (or when you press Enter with `--keep-tracker`, or Ctrl+C cancels the build and stops it).
- **[N]o.**

Either way nothing leaves your computer. The flags: `--live-tracker file|server` starts it without asking (it is off in
non-guided builds unless you give the flag), `--no-live-tracker` turns the offer off, `--keep-tracker` leaves the server up
after the build until you press Enter. The map page has a **status strip** in the bar directly above the map (visible even when the controls are folded), in every
mode: a state dot with its word, **Source** (the live build folder, the server address, the project reference or the imported
file), **Last updated** (the data's own timestamp, with an "N s ago" that ticks every second) and an **Auto-update** switch
showing its interval. The dot is green only while a running build refreshes the data (updated within the last 20 seconds,
"live"), amber when auto-update is on and the data is older ("stale", or still waiting for the first data), grey when
auto-update is off or the build is finished ("final"), and red when the last load failed. Finished, ingested data therefore
reads amber "stale" with auto-update on, because nothing refreshes it
([TOOLKIT-STALE-DOT-FOR-INGESTED-DATA-48](bugs/TOOLKIT-STALE-DOT-FOR-INGESTED-DATA-48.md); it should show the data's date). Under it a status line gives the stage, the cells done out of the total and a rough time left from the
finished stages; the switch unticks itself when the build finishes. Files are written
atomically, so the page never reads half a file, and a tracker problem is one printed warning, never a failed build. It works
the same on Linux, macOS and Windows hosts.

`tests/test_cell_progress.py` and `tests/test_live_tracker.py` check the schema, the orders, the audit and "not measured"
handling, idempotence, results, the interiors tree, the serving, the legend filter, the release field, the reference file,
the build-side ingest and the live tracker's prompt, files and server lifecycle, on synthetic data only.

## Monitor

![Monitor: a running build's progress, its stages, the live log of the running stage and the live stage timeline under it](images/amiwind-v0.0.36-toolkit-monitor.png)

The **Monitor** tab (`amiwind-toolkit/monitor.html`) follows a build as it runs, in any browser, phones included:

- **Stall alert (on by default):** a red banner at the top names every recent build whose own stall block
  (`build-progress.json` `stall`, written by the builder) is not `ok`: `slow` (a stage past three times its recorded
  time), `under-cores` (under half of the planned cores for five minutes) or `stalled` (no progress for 20 minutes and
  almost no CPU), with how long and the reason. A new incident also raises one browser notification while the page is
  open (the browser asks once). A build still in its start-up (before its first stage) is listed as a starting run.
  `toolkit_serve.py --on-stall COMMAND` runs COMMAND once per incident with the run, the state and the reason as its
  last three arguments, for your own alert (a chat message, a sound); without it the banner and the notification are
  the alert.
- **Started at / Ended at:** the Progress panel names when the run started and, once it has ended (passed, failed or
  stopped), when it ended, in local time with the date and the offset, from the run's own `build-progress.json`; the
  failed count is the number of failed stages in its stage list (stopped or cancelled stages are counted apart).
- **What runs now first:** with the Machine view on (`--machine-jobs`) and no build running, the page leads with a
  one-line summary ("Running now: 1 gate, 2 jobs, 2.2 of 24 cores") and the Machine panel; the last build follows
  under "Last build: <status>, ended at <time>". While a build runs, it stays first and the summary line sits under
  the header.
- **Follow latest** is on at every page load; picking a run or unticking it turns it off for that visit only. "Follow
  the running stage" is remembered in the browser.

- **Overall progress bar:** at the top of Progress, one bar for the whole build with the percentage and, while it
  runs, the expected finish time (local time with its offset and in UTC) and the time left; green when the build
  passed, red when it failed;
- **Failure details** (v0.0.66): when the run failed, under the bar the failed stage with its number and exit and its
  error line, and a **See failure details** link that opens the run's `FAILURE.md` as text in a page of its own: the
  failed stage, its error lines, the traceback, the last 60 lines of its log, what was not completed (the stages not
  started or cancelled, the units it refused or left out), the settings the build ran with (since v0.0.67), the
  run's commit and the command that builds again from the run (written by the builder when a stage or the build
  fails, see [Linux build](LINUX_BUILD.md#3-check-then-build)). For a failed run of an earlier builder the reader
  makes the same page from the run's `build-state.json` and the failed stage's log, without writing anything;
- **Progress:** status, percent done, stages passed, running, pending and failed, elapsed time, the time left and the
  finish time in rows of their own (the finish time in local time with its offset and in UTC, both dated), the ETA's
  basis (critical path or history) and the cores in use now, from the run's `build-progress.json`. Under "Cores now" a
  square of one box per core of the budget shows the busy cores filled: green at half the budget or more, amber under
  it, red once the build has stayed under the low-cores line (see the stage timeline) for its set time. Above the squares
  three lines in numbers: **RAM** (used and available, of the container's limit or, without a container, the machine's
  RAM, with the peak, when it came and the stages that ran then; orange under 20 % available, red under 10 %, with the
  count of low-RAM warnings of the build), **Disk** (free of the build disk's total, how full, the lowest free seen;
  orange under 20 % free, red when the build reports it nearly full, with the count of low-disk warnings; v0.0.55)
  and **Cores** (busy of the build's threads). Under the RAM line a yellow
  **Warnings: N [view]** row gathers every warning the build has printed in its stage logs (WARNING lines, underuse
  lines, the scheduler's alarms and memory cuts) with the time and the stage; `[view]` opens the list, and the row is
  hidden while there are none;
- **Activity:** what the running stage is doing even when its log is silent, from its read/write trace
  (`profile/reads/NN-stage.txt`: files written, files read, code entered): the files written and read and the code
  entries of the last 10 seconds, the code it is in now, the last entries, how long ago the trace and the log last
  grew (more than a minute is marked) and the cores in use;
- **Stages:** each stage's elapsed time against its expected time, after a status mark that differs by shape as well as
  colour: ✓ passed (built in this run), ↺ reused from an earlier run, ● running, ○ pending, ✗ failed,
  ⊘ cancelled or skipped (hover for the reason);
- **Log:** the live log, read in byte ranges as it grows: the running stage's log by default (it follows the stage
  that is running), any other stage log (for example the CHIM stage's per-frame stair gate lines) or a master
  builder's console log; **Pause** stops reading, scrolling up keeps your place;
- **Stage timeline** (under the log): one time axis from the build's start, each stage a bar from its start to its
  end (reused stages as thin marks, the running stage growing to a "now" line, failed stages red), stages that ran
  at the same time on rows of their own so the parallelism shows; hover or tap a bar for its start, end, duration
  and jobs. Live from the run's `build-state.json`; for a finished run with a `build-profile.json` it also draws the
  cores over time ([Build Timeline](BUILD_PROFILE.md)). Under each stage bar are its **sections**: the profiler's
  section timer where the stage has one, and sections derived from the stage's trace, named by the files they wrote
  (for example `vf*.chim x30`) and then by the code they entered, timed by the modification times of those files
  (marked "derived from trace (approximate)"; module loads and pool start-up are never used as names). Sections under 4
  cores for over a minute are hatched red with their names shown. The **cores line** turns red, with a faint red fill,
  wherever the build stays under 2.5 cores for 30 s or more (both values can be changed above the chart); the live
  "Cores now" readout turns red the same way. The **memory line** (orange) runs beside the cores, scaled to the limit,
  with a dot at the peak, live from `build-progress.json` and for a finished run from its `build-profile.json`. Hover shows a cursor across every row with the time, the cores, the stage
  and sections running then; click or tap a red stretch to select it (highlighted, with a list of what ran in it),
  arrows step to the next or previous stretch, Esc clears. Wheel zooms the time axis, drag pans, **Reset zoom** shows
  the whole run, and **Fullscreen** fills the screen (a maximised panel where the browser has no fullscreen).
- **Strips** (v0.0.76): the timeline's measures are drawn as strips stacked on the one time axis, each with its own
  scale, unit and label: **Cores used**, **Memory**, **Disk read**, **Disk write**, **File read** and **File write**,
  with the stage rows under them. Zoom and pan move every strip together, the hover cursor runs through all of them
  with each strip's value at that time, and the red low-cores rule stays on the Cores strip. Each strip has a checkbox
  in the Timeline controls (all on by default) that hides or shows it. The strips are live from `build-progress.json`
  while the build runs and, for a finished run, from its `build-profile.json`. A run profiled before v0.0.76 has no
  read or write samples: Cores and Memory are drawn as before, and the four I/O strips are marked "not recorded in
  this build". Click or tap a stage bar for what that stage read and wrote: its own processes' totals and mean rates of
  file reads and writes and of storage reads and writes (what they fetched for the page cache or sent to be stored, a
  disk or a file share), the highest one-sample rate of each and when it came, and the whole build's strips over the
  time the stage ran, with how many other stages ran then. While a build runs, the Progress
  panel adds a **Read/write now** line with the current rates. At a phone's width the strips fit the panel.
- **What each read and write strip measures** (the profiler's counters, sampled every second with the cores; see
  [Build profile](BUILD_PROFILE.md#how-it-is-measured)):
  - **File read / File write:** every byte the build's processes read or wrote through the system's read and write
    calls (`rchar` and `wchar` of `/proc/PID/io`), summed over the build's processes. This counts files on a volume,
    files on a **file share**, files served from memory (the page cache) and pipes alike. A build that reads its inputs
    from a file share shows it here and only here. A high File read with a low Disk read means the data came from
    memory or from a file share, not from the disks.
  - **Disk read / Disk write:** the bytes the build's container moved on its block devices (its cgroup's `io.stat`):
    its volumes and disks. A file share never shows here, and neither does a read served from memory. Writes show when
    the system writes them out, which can come seconds after the write call. A build outside a container has no such
    counter: these strips then show the bytes its processes made the storage layer read or write (`read_bytes` and
    `write_bytes`), which do count a file share, and the strip says "from the build's own processes".
  - None of them is a test read or write: the profiler only reads counters the system already keeps.
- **Machine:** with `--machine-jobs`, every job using the machine and not only builds: gates, test sessions,
  pregates and master builder jobs (containers named `amiwind-gate-*`, `aw-*` and `aw-pregate-*`), each with its kind,
  cores in use and memory, and the total against the machine's cores, so the core count matches the machine's real
  load. One `docker stats --no-stream` call, read-only, repeated at most every few seconds. The note above the table
  gives the jobs' share as a percent of the machine's cores ("9 jobs using 11.1 cores of 24 on the machine (46 %)") and,
  beside it, **the machine: N % CPU**, the busy share of all processors between two readings of the server's own
  `/proc/stat` (one reading per refresh, no further docker call). It counts every process the system the server runs
  in can see: in a container that is the whole container system with all its jobs, on a plain Linux machine the whole
  machine; it does not include other processes of a host that runs the container system in a virtual machine. The
  first reading after the server starts has nothing to compare with and says "measuring". With `--machine-hwinfo FILE`
  (default off) the note adds **the computer: N % CPU**, the newest row's `Total CPU Usage` of a HWiNFO sensor log
  (a CSV) that you point the option at, with the reading's age (the time since the log was last written). A log not
  written for 2 minutes is reported as stale, with its last value and age, and never as current. Only the header line
  and the last 16 KB of the file are read, so a log that grows all day stays cheap; a log the server cannot read, or
  one without that column, is named in the note. With `--machine-io` as
  well (v0.0.76), each job also gets its **read** and **write** rates: the file rate (every byte its processes read or
  wrote, a file share included) and after it the disk rate (its block devices). Click a job's row for its own strips
  (Cores used, Memory and the four read and write strips over the time this server has been reading it), so a job
  without a build profile (a gate, a kit check, a test session) can be followed like a build. The rates come from one
  fixed command per job, `docker exec NAME sh -c` with a single `grep` over its `/proc` and cgroup counter files, at
  most every 15 seconds and only while a page has the Monitor open; the panel says how long each reading took. Inside
  the job's container one reading costs about 6 ms of CPU for a hundred processes;
- **What each job does** (v0.0.77): under each job's name the Machine table shows one cut-off line: the tracker
  entries it works on, each a direct link to its entry in the Dev Tracker (or marked as not in it), then what it does,
  with the whole line on hover. A job with no ticket says why in plain words (for example **no ticket: a service
  (recall_watch)**), never a blank, and a job nothing describes shows **no description**, so a gap is never hidden. A
  click on its row opens its facts at the top of the panel, above its strips: what it is, its tickets as links, when
  it started (local time and UTC, and where that came from), how long it has run (counting live), who started it
  (the coordinator, a named worker, the gate run and the branch it gates, the services entry that keeps it running,
  the build launcher and its run), its activity, a worker sandbox's branch and base commit, a gate's number, part,
  gated commit, branch and when it was claimed, its image, its job and purpose, its brief and where the description
  came from. The facts come from, in this order:
  - its **job record** (`--machine-records PREFIX=DIR`): a container named `PREFIX` + `JOB` has its record at
    `DIR/JOB.json`, a JSON object with `what` (one plain line), `started` (a full stamp), `tickets` (a list of tracker
    ids), `brief`, `started_by`, `branch`, `base` and `no_ticket` (why it has none); a `container` field, when there,
    must be that container's name. The record wins over the labels, since it can change while the container runs and a
    label cannot;
  - the container's own **labels** `amiwind.what`, `amiwind.started`, `amiwind.started-by`, `amiwind.tickets` (space
    separated), `amiwind.no-ticket`, `amiwind.branch` and `amiwind.base`, set when the container is started;
  - a **services list** (`--machine-services FILE`, a JSON object `{"services": [{"name", "why", "container",
    "ticket", "idle_minutes"}]}`): the entry whose `container` names it gives its `what` line (else its `why`), its
    tickets (`ticket` or `tickets`) and its own idle limit;
  - the **gate's own records** (`--machine-gates DIR`, the folder the gate writes: `claim-N/owner` and
    `par-N-repo.out`): a gate container's gated commit, its worktree's branch (read from that worktree's `HEAD`) and
    its claim time; its tickets are the work items (`--tracker-todo`) whose `branch` is that branch, the open ones
    first;
  - its **name**, for the names the project's own tools give and only for what the name says for certain: a gate's
    number and part (`amiwind-gate-PART-N`), a pregate check (`aw-pregate-*`), a build run (`aw-build-RUN`, with the
    version and purpose its run name holds), each with its `amiwind.job` and `amiwind.purpose` labels;
  - nothing: **no description**. A job with no recorded start shows its container's creation time, said so; one
    whose start recorded nobody says **not recorded at its start**.

  The labels, images and creation times come from one more `docker ps` per refresh of the machine view (the same
  refresh as `docker stats`, cached with it), an argument list the server makes, never a page. The records are read
  only for the listed containers (a job name of letters, digits and `. _ -`, inside `DIR`, at most 1 MB), each again
  only when it changes; the services list and the gate records likewise. These options are off by default and need
  `--machine-jobs`;
- **Activity** (v0.0.77, with `--machine-io`): an **activity** column says how long since each job last did
  something, from the readings the panel already takes every 15 seconds: a reading counts as activity when the job
  used more than 0.05 cores, or read or wrote any byte on its disks or files, since the reading before it. **active
  now** or **active N min ago** while within its limit; **watching N min** while this server has watched it for less
  than the limit with no activity seen, never a guess; **idle N min** once nothing has been seen for the whole limit:
  the row turns red and the Dev Tracker's warning triangle appears beside its name, with **Inactive: no CPU or disk
  activity for N min (limit L min); last activity HH:MM, what it was** on hover. A finished worker's sandbox that sits
  at 0 cores and 0 bytes is the case it is made for. The limit is 30 minutes, set with the Toolkit setting
  `machine_idle_minutes` in the settings file or `--machine-idle-minutes M` (from 1 minute to a week; the option wins
  over the setting). The only exception is a services entry's own `idle_minutes`, for a service that rightly waits;
  its facts name the limit and where it came from. The watch starts when the server starts reading a job, so after
  a restart a job first shows **watching**;
- **Recent builds and gates:** the newest master builder results, when the server is given them. A 🔍 on a row whose run
  the monitor can read (and a click on its name) opens that run and highlights the row; gates have no run of their own.
  A build whose stages all passed and whose only failed step is the performance guard shows as **passed, perf guard
  failed** in amber, with the failing sections on hover, not as failed; the result record keeps `status` `failed` and
  adds `outcome` `passed-perf-guard-failed`. A performance-only failure does not block a build.
- **Step times** (`--step-times FILE`, v0.0.76): `/monitor/steps.json` serves a step-time ledger (JSON lines, one
  per step start and end, written by the tool that runs the steps) as the newest runs with each step's duration in
  order, the steps still running with how long they have run, and per kind of step (and its variant, such as the
  route a step took) the count, median, 90th percentile and last duration, so the steps that take the time show and
  an estimate comes from recorded times. Only the newest 32 MB of the ledger are read.
- **Build estimates** (`--build-eta-history FILE` with `--console-logs`, v0.0.76): `/monitor/build-eta.json`
  estimates each of the newest builds from its own stage plan, what it rebuilds and how many units it bakes, placed
  on the plan's lanes ([BUILD_ETA.md](BUILD_ETA.md)): the first estimate from the plan alone, with its id and its low
  and high ends, and while the build runs the estimate from its progress lines with the time left. A finished build
  shows its real time and how far its first estimate was off. `steps.json` carries the same estimates (`builds`) and
  the finished builds' errors (`build_errors`). `FILE` is written by `python3 tools/build_eta.py history --runs
  BUILDS_DIR --out FILE`.
- **Reload:** the open tab is kept in the address (`#monitor`), so a reload of the Toolkit opens it again.
- **Build run:** the run list is read again every 15 seconds and with **Refresh**, keeping your choice; runs that
  appeared after the page opened are marked "new", and **follow latest** switches to the newest running build.

Start it with the Toolkit server:

```bash
python3 tools/toolkit_serve.py --builds BUILDS_DIR [--results DIR] [--console-logs DIR] [--step-times FILE] [--build-eta-history FILE] [--machine-jobs [--machine-io] [--machine-hwinfo FILE] [--machine-records PREFIX=DIR] [--machine-services FILE] [--machine-gates DIR] [--machine-idle-minutes M]] --open
```

`BUILDS_DIR` is the folder holding your build runs. **Docker builds** (`tools/run_docker.py`,
[Docker builder](DOCKER_BUILD.md#watch-a-build-in-the-monitor)) keep their runs in a Docker volume; read them
with one option:

```bash
python3 tools/toolkit_serve.py --monitor-docker amiwind-docker-builds --open
```

`--monitor-docker VOLUME[:PATH]` (default PATH `build`) starts one throwaway reader container (image
`amiwind-builder:local`, or `--monitor-image IMAGE`) with the volume and the reader mounted read-only, a read-only
root, no network, no capabilities, an unprivileged user and half a core; it is removed when the server stops.
For any other place, `--builds-command CMD` takes a command of your own that runs
`tools/monitor_read.py --root builds=DIR --serve` there.

**From a phone.** The server listens on 127.0.0.1 (this machine only) unless you start it with `--bind ADDRESS`,
for example this machine's LAN address; then anyone on that network can read what it serves (the Toolkit, your data,
your build logs), so only do it on a network you trust. It prints a warning when it does, and refuses an every-interface address: it always listens on the one address you name.

Read-only by construction:

- the `/monitor/` endpoints answer GET only; nothing starts, stops or writes anything (only with `--machine-jobs` the
  server runs three fixed, read-only calls, `docker stats --no-stream`, `docker info` and `docker ps` (the labels and
  creation times of the jobs' descriptions), that no page request can change; with `--machine-records`,
  `--machine-services` and `--machine-gates` it also reads the listed containers' records, the one services list and
  the listed gates' two records and their worktree's `HEAD`, read only;
  with `--machine-io` also the one fixed counter reading per listed job, whose container name comes from that list,
  never from a page: `/monitor/machine/NAME.json` answers only for a job the list holds; with `--machine-hwinfo` also
  reads the end of the one sensor log you name, read only);
- every request names a run and a log (or a stage trace) by a strict name pattern, checked by the server and again by the reader, and
  must resolve inside the builds folder (no `..`, no path separators, no symbolic links); logs are read in capped byte
  ranges; `build-state.json` is summarised (stage names, status, times), never sent whole; a failed run's
  `FAILURE.md` and `failure.json` are read as they are (`/monitor/run/RUN/FAILURE.md` and `failure.json`);
- with `--monitor-docker` or `--builds-command` the command is fixed when the server starts; a page's request
  reaches it only as a JSON document on its input (`tools/monitor_read.py` refuses any request it does not know),
  never as part of a command;
- the server is bound to this machine (127.0.0.1) unless you choose `--bind`, as for the rest of the Toolkit.

`tests/test_toolkit_monitor.py` checks the reader, the endpoints, traversal and bad input being refused, log offsets,
the fixed command and the page on a sample run folder, and the strips on synthetic profiles: one with read and write
samples, one from before v0.0.76 without them, a stage click and a phone's width; and the machine view's readings
(each byte counted once, one fixed command per job and period, only listed jobs served). `tests/test_machine_what.py`
checks the jobs' facts: the record over the label, the label without a record, a gate's, pregate's and build's line
from its name and labels, a gate's branch, commit and tickets from its own records, a services entry's line, ticket and
idle limit reaching its container, the reason given for no ticket, no source giving none, and the records read by a
strict name inside their folder; and the activity: the floor, a finished sandbox at 0 cores and 0 bytes turning idle
at its limit and not before, a services limit winning for its container, and the limit from the option, the setting
and the default. The page check renders the facts for each case, the ticket links, the activity column, the red idle
row and its warning triangle.

## Serial

**Serial** sits beside **Build Monitor**. Choose **Live** to watch a real or emulated Amiga,
or **Recent logs** for transcripts and timings. The public Toolkit includes both views.
**Open local log** also works when you open the page from disk. The file stays in the browser.

For a new local Toolkit on the same computer as the emulator, start it from the project folder.

```sh
python3 tools/toolkit_serve.py --serial-logs ~/aw-captures --serial-port 1234 --open
```

Use the serial socket port configured in your emulator. For a real Amiga with a dedicated
Linux serial adapter, replace `--serial-port 1234` with `--serial-device /dev/ttyUSB0`.
To review existing captures without opening a connection, supply just `--serial-logs DIR`.

Already running the Toolkit? Leave it running. On the computer with the browser and serial
connection, run the helper below. Its default Toolkit address is `http://localhost:8090`.
Use the exact origin shown in the browser, including the port. For example, add
`--origin http://127.0.0.1:8031` for the Toolkit's usual standalone address.

```sh
python3 tools/toolkit_serial.py --logs ~/aw-captures --port 1234
```

Open **Serial** in the Toolkit or go straight to `/amiwind-toolkit/index.html?served=1#serial`.
For pairing and game settings, see [the serial guide](EXPERIMENTAL-SERIAL.md#toolkit-serial).

The recent list groups the newest 100 transcript and timeline files by capture. Select a row
to view it without sending anything. **Console** shows the transcript. **Timeline** shows
host UTC, elapsed milliseconds and the bridge's events. Filtering searches the displayed
64 KiB window. **Earlier**, **Later** and **Latest** move through a long capture.
**Pause view** freezes the display while logging continues. **Follow** keeps the newest output
in view. Return to **Live** to type in the paired tab.

## Gallery

The **Gallery** tab (`amiwind-toolkit/gallery.html`) shows a gallery of your own stills and clips as a table, newest
first: a thumbnail (click it for the still full size, or the clip played with seeking), the date, the time, the
description (what it shows, what it was for, where, which job or session made it), the version and the commit. A row's
**Details** open the entry's structured fields: what it shows, who took it (with the run, macro and session of an
automated run), where in the game (map, interior or exterior, cell, position, camera facing and tilt, the object
clicked), why (task and bug IDs) and links (a receipt or log opens as text). Every row has a "who" line saying how that
was found. At the top: **View All / Images / Videos** with their counts, **Sort** newest or oldest first by the time a
picture or clip was taken, and **Unindexed on top** (cleared, the unindexed files sit among the rest by their file
time); the browser remembers all three. Filters: task or bug ID, who, run or macro, version, **Indexed** (written,
auto-filler, unindexed) and any words. A row an auto-filler indexed (a tool that makes entries for files that had none,
from what is on disk) says "Was unindexed; indexed by the auto-filler on ..." with how its fields were found; when a
written entry is put over it later, the row says it was first indexed by the auto-filler.

The main page's buttons are **Game** (the game's features as a tree; in this version the page says the tree comes
later), World, Local, 3D Inspector, [**Map**](#map) (the game's own map and its waypoint editor), **Build Monitor** (the Monitor above), Mesh Compare, Seam Check, Gallery,
[**Faces**](#faces), [**Live Feed**](#live-feed) (scripted test sessions as they run, one tile each) and
[**Playtest**](#playtest) (start an automated playtest and follow it).
A page opened on its own shows the same list of pages under its header, back to the main page. In a narrow window the list folds behind a three-line
menu button that opens it, with the lines of what runs now at its end ([The header](#the-header)).

```sh
python3 tools/toolkit_serve.py --gallery INDEX --gallery-media DIR
```

- `--gallery INDEX`: the gallery index, format `amiwind-gallery` schema 1 ([the format](GALLERY_INDEX.md), written by
  `tools/gallery_index.py`). Without it the server serves the gallery its settings file names (`--settings FILE`, by
  default `~/.amiwind-toolkit/settings.json`), and the Gallery page shows the command that sets it there:

  ```sh
  python3 tools/gallery_index.py settings --index /full/path/to/index.json --media-root /full/path/to/media
  ```

  The index file is a full path (it may not exist yet, its folder must); `--media-root` is the folder of its stills and
  clips (repeat it as `NAME=FOLDER` for more; the first is the main one); `--settings FILE` names another settings file.
  The command checks the paths, keeps the file's other settings as they were and refuses to touch a settings file it
  cannot read. The server reads the file again when it changes, so a running server serves the new gallery within a few
  seconds and the page opens it by itself; it opens it again at every start. The server never writes the file: every
  gallery endpoint is read only (the server's only writes are the [Faces](#faces) page's rankings file and the
  [Playtest](#playtest) page's requests). A server started
  with `--gallery` keeps that gallery and does not read the file's. The other tabs are unchanged.
- `--gallery-media DIR`: the folder the stills and clips are in, served read only (no symbolic links followed, plain
  file names only). Every still or clip there without an entry, changed in the last `--gallery-days` days (3), is listed
  at the top as **Unindexed**, so nothing is missed. Repeat it as `NAME=DIR` for extra folders (files kept elsewhere),
  which the index names `@NAME/path`.
- `--gallery-posters SECONDS` (30), `--gallery-poster-jobs N` (half the cores), `--gallery-ffmpeg PATH`: the previews.
  The server makes the missing ones itself on a thread of its own whenever a gallery is set, after the index or the
  media folders change, into the `thumbs` folder beside the index (the cache, kept across restarts); `0` turns it off.
  Also kept in the settings file as `"gallery_posters": {"every": S, "jobs": N}` or `false`; the command line wins.

It updates by itself: the page asks the server every five seconds whether the index or the media folder changed and
reads the rows again when they did (the server lists the folder again on a thread of its own every 20 seconds, re-reading
only the folders that changed). An entry that breaks the format is shown as a red error row naming the problem. A gallery
started late fills from what is there: `tools/gallery_index.py import` (records of older files) and `autofill` (entries
for the files that have none, from their folders, sessions and times); `item`, `receipt` and `digest` look it up
([filling it](GALLERY_INDEX.md#filling-it-from-what-is-there)).

The table's previews are pictures only (a clip plays in the full-size view): each still and clip has a small cached
JPEG, its poster, made by the server itself (above; or ahead of time by `tools/gallery_index.py posters`) and kept by the
browser; a row without one yet shows a plain placeholder, and the status line says who makes them
([the previews](GALLERY_INDEX.md#the-previews)). The rows are redrawn in place, never while the full-size
view is open or the page is being scrolled.

The full-size view has **Download** (key D: the file saved under its own name), **Open file** (the file itself in a new
tab; the caption's file name links there too) and, when the page is opened from the same machine, **Copy path** (key P:
the file's path on that machine, for an upload dialog).

Endpoints, all read only (GET; any other method is refused): `/gallery/config.json` (with `posters`: the server's
preview maker, on, its wait, its last round or its error; without `--gallery`, `set_command`, the settings file and why
the gallery set there is not opened, if it is not),
`/gallery/stamp.json` (what the page polls), `/gallery/index.json`
(a slim list: per entry what the table shows and filters by, with each file's `local_path`, and the unindexed files;
made once per version of the index, the media scan and the posters, by a thread of its own soon after a change, and sent
at once as last made with its `version`, compressed, with an ETag; the page asks again while `/gallery/stamp.json` names
a newer version; each entry's file is looked up in the server's background scan of the media folders, never read per
request), `/gallery/entry/<id>.json`
(one entry in full, and its row as the server checks it on the disk: what the row's details and the full-size view
read), `/gallery/media/<path>` (byte ranges for video; with `?download=1` sent as an attachment under its own name; each
row names its `poster` once it is made, and `/gallery/thumb/p-....jpg` sends it with a long cache time),
`/gallery/text/<path>` (a text link beside the media), `/gallery/thumb/<name>.jpg`. `tests/test_toolkit_gallery.py`
checks them with an index holding a still, a clip and a broken entry.

## Live Feed

The **Live Feed** tab (`amiwind-toolkit/live.html`) shows the scripted test sessions that are running now, one tile
each: the newest picture of the session's screen (click it for a bigger view; Esc closes it), the macro or script it
plays, the step it is at ("Step 3 of 12: ..."), its last result, where it is in the game (map or cell, local position,
facing and tilt, when the session knows them), its state and how long ago it last moved. The page asks the server every
3 seconds and updates the tiles in place; a new picture replaces the old one only once it has loaded, so a tile never
goes blank. A running session that has not moved for its stall time (60 seconds unless the session sets another) turns
amber and says **stalled**. A run that ended says passed or failed and links to its recording and result in the
[Gallery](#gallery) (`gallery.html?who=RUN`). Until a session writes to the live folder, the page says that no live
feed is running.

```sh
python3 tools/toolkit_serve.py --live DIR
```

- `--live DIR`: the live folder your sessions write into: a folder per session holding its `status.json` and its newest
  `frame.png` or `frame.jpg` ([the format and the writer](LIVE_FEED.md), `tools/live_feed.py`). Without it the server
  shows the folder its settings file names, and the page shows the command that sets it there:

  ```sh
  python3 tools/live_feed.py settings --live /full/path/to/live
  ```

  The server reads the file again when it changes, so a running server shows the folder within a few seconds, and never
  writes it. A server started with `--live` keeps that folder.
- `--live-keep-hours H` (12): a session whose status has not moved for H hours (a run that ended) is no longer listed;
  nothing is removed.

A running session started with video is marked **live** on its tile: click its picture to watch it as a video with its
sound. The player starts without sound (browsers start videos muted; **Sound on** turns it on), **Full screen** shows the
picture with the step and the newest events over it, and **Back to live** appears when the player has fallen more than
3 seconds behind. The video is made only while a player is open, by a relay that can reach the session, and nothing of it
is written to disk: see [Watching a session live](LIVE_FEED.md#watching-a-session-live).

Endpoints, read only (GET): `/live/config.json` (whether a folder is shown, and without `--live` the command that
sets it), `/live/sessions.json` (the sessions: running and stalled ones in the order they started, then the ended ones,
newest first; a session folder that cannot be shown is an error row saying why), `/live/frame/<session>` (its newest
picture, only when it is a whole PNG or JPEG, so a picture caught half written is never served; with an ETag),
`/live/video/<session>` (its live video) and `/live/wanted.json` (the sessions someone watches, for the relay). The one
POST is the relay's stream, `/live/feed/<session>`, passed to the players in memory. Nothing outside the live folder is
served. `tests/test_toolkit_live.py` checks them with a live folder holding two running sessions and one that ended, and
a session with video fed a stream made in the test.

## Playtest

The **Playtest** tab (`amiwind-toolkit/playtest.html`) starts one automated playtest at a time and shows it as it plays:
its picture and sound (the Live Feed's own player), the script that is running and its step, and the game's log line by
line with a **Follow** switch. Before the start you pick the build, what to play (each entry says honest or assisted),
whether to record it, and the pace: fast, or a human view that waits while a text can be read and pauses before each
choice. **Stop** ends only the run shown; its result, log and recording stay linked, and earlier runs are listed.

The **Type** row under **What to play** shows the honest entries, the assisted ones, or all, each with its count; the
browser keeps the choice. At the top of each type are the end-to-end runs: the main quest, Tribunal and Bloodmoon, each
as one session of its rungs in order. The honest run uses only honest parts and stops at the first rung without one,
saying so ("honest as far as rung N; rung N+1 has no honest segment yet"). The assisted run may use an assisted part for
any rung. Each says how far its parts got at their last tries, on which build, and its length when known ([End to
end](PLAYTEST_PAGE.md#end-to-end)).

A failed run shows **What failed**: the work item, the leg and waypoint, what failed, the target, the tries and the last
place from the console (map, interior or exterior, cell, local XYZ, facing and tilt), the clips of the first stall and of
the final failure (30 seconds before each to 5 seconds after; one clip when the two are close), links to the console
log, the notice and the route on the map page (**Inspect route**, `map.html?run=RUN`), and a **Retry from** button for
each saved part the run's chain left. A retry plays the same build, play and pace from that part's save
([Failure clips](FAILURE_CLIPS.md), [A failed run](PLAYTEST_PAGE.md#a-failed-run)).

```sh
python3 tools/toolkit_serve.py --playtest DIR --live LIVE
```

- `--playtest DIR`: the folder the server shares with a starter, a program of your own on the machine that can run the
  emulator. The server starts nothing itself: it writes what the page asks for there, only ids out of the starter's own
  list and numbers inside their ranges, behind the same guard as the [Faces](#faces) saves. Without it the page says that
  no starter is set up.

The page, the folder's format and what a starter does: [PLAYTEST_PAGE.md](PLAYTEST_PAGE.md).

## Map

The **Map** tab (`amiwind-toolkit/map.html`, between 3D Inspector and Build Monitor) shows Vvardenfell and Solstheim
made from your own copy of the game at build time (the build's `game-map` stage, or `tools/game_map.py make`; nothing
of it is shipped), from the whole island down to a single texture square. A Layers box switches each layer on or off
(heights, contours, roads, trees, buildings, place names, doors, the cell grid, runs, the bug register's entries, the
waypoint library, the inbox and your paths), and a readout shows the game's coordinates, cell and height under the
pointer. Its editor draws paths the game walks with `dbg goto waypoint NAME`: click or drag to draw, Follow ground on
by default, a title, comments on points, a person or door to find at the end; **Save as .awpoint** keeps each one in the
Map's local folder with its index, never overwriting one.

```sh
python3 tools/toolkit_serve.py --game-map MAP --map-inbox DIR --map-notify FILE
```

Everything else, the inbox's format and how to add a layer: [TOOLKIT_MAP.md](TOOLKIT_MAP.md).

## Dev Tracker

The **Dev Tracker** tab (`amiwind-toolkit/tracker.html`) shows the bug register as one table: each entry's type (Bug or
Regression), status and since when, its priority, its area, when it was last updated, how long it has been open, how
often it was reported (persisting entries carry a warning triangle), when it was last seen and whether it came back
after a fix. The newest changes come first. View buttons sort and filter at once (last updated, open first, open P0
first, oldest first, most reported first, recently seen, by area, came back after a fix); the chips 1 and 2 under each
heading pick the primary and the secondary sort; the status chips above the table show or hide each status (Closed is
hidden at first); at the left of a row, a small eye opens the entry in a panel (its facts, timeline and report page
drawn as a page, a fixed or closed entry's report beside its closing, Copy and Save of the page and the record) and the
clipboard under it copies its ticket line. An entry with a fix that is in no release yet carries a **Fix inbound**
badge and a small arrow to the version it lands in. The eye button (**What to show**) picks the columns and their
order, the sort and the filters, kept in the browser, with **Reset to default**. Every server serves it; it reads the
repository's register, read only.

- `--tracker-register DIR`: another register folder instead of `docs/bugs`.
- `--tracker-todo FILE`: work items of your own in the same table, a JSON file in the format `aw-dev-tracker-todo-1`,
  read again whenever it changes. Without it the page shows the bugs alone.
- `--maintainer-dir DIR`: the maintainer's notes folder; without it the page says it is read only. With it, a wrench
  under each row's eye opens the entry at the maintainer's comment box: a comment with tags (his own too), saved after
  one more question, with its full stamp and the latest public version filled in by the server; a finished entry warns
  first. Each note waits for a reviewer's answer, shown under it, with his reactions on it; a speech bubble in the row's
  status shows the talk, and his flags (show-stopper, breakage, urgent, needs looking into, why not done yet) show
  under it, with a Flagged chip and a Flagged first view; a Comments chip and a Commented first view gather the
  entries he wrote on, those awaiting an answer first. The parchment with the cog beside the eye files a new issue (a
  bug, regression, TODO, comment or question, with its area picked from the list or typed new, where in the game, and
  attachments: pictures, clips and text files, also in the comment box), and lists what was filed from there with the
  answers. Only this machine writes notes, unless
  `--maintainer-allow NET` lets a network in with the access key (`--maintainer-local`, `--public-version-file`,
  `--line-version-file`, `--stamp-zone`, `--review-contract`: [DEV_TRACKER.md](DEV_TRACKER.md#the-maintainers-notes)).
- The stalemate review: the stalemate hunter's results, the register's own `stalemate.json` (`docs/bugs/stalemate.json`,
  schema `docs/bugs/stalemate.schema.json`), read again whenever it changes, public as the register is: a plain clone
  shows all of it, read-only without the maintainer's notes (`--stalemate-file FILE` reads another file). A ⚙ mark
  under the row's Type chip (no column of its own) puts a badge on each assessed Stale row (the verdict, outdated, likely fixed, part of bigger, still live
  or needs a look, and its leading score; the pointer shows all four scores; "affected by N" where another entry's
  fault touches it, and "age?" where its age may be overstated; "answered" where the maintainer answered it already;
  a quiet "hunted" on a judged row that is no longer stale). Every judged entry carries its stalemate-hunted mark (on
  the row, its card and its entry panel): when and in which version it was hunted, the proposal, the decision, and
  always the entry's own status now, so the mark never reads as a fix. The ⚙ Stalemate review button in the header bar
  opens the review: its head (the rule, the counts, the last run, when and at which
  commit the file was made); a card per entry with the suggestion, why, the evidence, the scores, the signals (the
  finals, release candidates and dev snapshots since the last look counted apart; the code it names still there,
  removed or never in this code; the work as its public line and state, never a planning id), the entry's lineage
  (filed, seen, linked, merged, fixed, came back, each with its date, version and commit) and the recommended note as
  lit tag buttons, answered with **Agree** or **Disagree** (and apart on the rationale); a duplicate's card shows the
  entry kept and ties the two in one click; the Nebulae tab lists the duplicate pairs and each cluster with how long it
  has lingered, the releases it spans, its sightings, the commits on it and its fix attempts, answered for the whole
  cluster; the History tab lists what was done on the proposals, newest first (when, version, entry, what was done, the
  ticket, the commit, the decision, the entry's status now), with the queue of proposals by kind, and "Nothing applied
  yet" until a row exists; the Release record tab lists the CHANGELOG versions without a release note and the release
  notes without a CHANGELOG line; the runs of the hunter, and with the notes a run asked for from there, one at a time.
  Every answer is a note; an agreed one names the proposal it decides. Without the file the page has no column, button
  or review
  ([DEV_TRACKER.md](DEV_TRACKER.md#the-stalemate-review)).

The columns, the views, the notes, the stalemate review and the work-item format: [DEV_TRACKER.md](DEV_TRACKER.md).

## Faces

The **Faces** tab (`amiwind-toolkit/faces.html`) shows the NPC gallery's stills of many characters, one card per
character: its four stills (body, face, left and right, from `dbg npcgallery view`), its name, record id, gallery
number, race, sex, class, cell, head and hair parts and model, and each still's camera record (the line the game
printed for it, [the record line](CHARACTER_MODEL_GALLERY.md#the-record-line)). It is for going through many faces at
once and saying, per character, what is wrong and where.

```sh
python3 tools/toolkit_serve.py --faces SET [--faces-reference DIR] [--faces-who NAME]
```

- `--faces SET`: the set folder: its `faces.json` (format `amiwind-faces-1`,
  [config/schemas/amiwind-faces-1.json](../config/schemas/amiwind-faces-1.json)), written by
  `python3 tools/face_gallery.py collect` ([making the stills](CHARACTER_MODEL_GALLERY.md#stills-of-many-characters)), and
  the stills under it. A new `collect` into the set while the page is open is picked up within ten seconds.
- `--faces-reference DIR` (optional): a folder of reference stills named by record id (`fargoth.png`,
  `dralcea_arethi.png`; PNG, JPEG or WebP), for example the same character in OpenMW, shown as a fifth picture beside the
  four.
- `--faces-who NAME`: who the saved ranks and marks are recorded as (default `reviewer`).

Then open `http://127.0.0.1:8031/amiwind-toolkit/faces.html` (or the main page's Faces tab).

**Ranking.** Each card has **good**, **off** and **broken** (a second press clears it) and a note. Filters: race, sex,
head, hair (with the parts of the set to pick from), rank (not ranked, each rank, with marks) and any words (name, record
id, cell, class, number). The cards come 60 at a time (**Show more**).

**Marking.** Click a still to open it at its own pixels (**Zoom** fit, 1x, 2x, 3x). **Pen** draws freehand, **Line** a
straight line (keys P and L); pick the fault kind first, each drawn in its own colour, as the legend at the top shows:

| Kind | Colour |
| --- | --- |
| Hole or open seam | red |
| Wrong or missing texture | amber |
| Face sunk or flattened | violet |
| Thin or stick limb | cyan |
| Spike or stray face | pink |
| Wrong part or placement | green |
| Other | white |

Each mark is listed beside the still with its kind (it can be changed), its points, a note of its own and **Delete**;
**Undo** (Ctrl+Z) takes back the still's last mark; the arrow keys go to the character's other stills, Escape closes.
A mark's points are the still's own pixel coordinates (from its top left, the middle of pixel *i* at *i* + 0.5), never
the size it is shown at, so `python3 tools/face_gallery.py unproject` turns them into rays and the model's triangles.

**Saving.** Every change is saved by itself a moment later (the card says "saved" with the time, or what went wrong):
the page sends the character's rank, note and marks to `POST /faces/rankings.json`, and the server checks them against
`faces.json` and writes them into `SET/rankings.json` (format `amiwind-faces-rankings-1`, in the same schema file),
each save also appended to `SET/rankings-log.jsonl`. Beside each mark the server copies, from the index, the still's
file, its size, where the game's screen is in it and its whole camera record; who saved it is the server's
`--faces-who` and when is the server's clock (the page cannot set either). A mark saved before keeps its first who and
when, and gets a `changed` time when it changes. The page reads the file back and draws every mark again when it opens.

This is one of the Toolkit server's two writes (the other is the [Playtest](#playtest) page's), and only with `--faces`:
the server takes it only as JSON
(`Content-Type: application/json`, which another site's page cannot send to it without asking first), addressed to
the server by its own address (127.0.0.1, localhost, ::1 or the `--bind` address), from a page of the server itself
(its `Origin` and `Sec-Fetch-Site` when the browser sends them), at most 1 MiB; anything else is refused and writes
nothing, and every other `POST` answers 405. The file is written whole (a new file put in place of the old one).

Endpoints: `/faces/config.json` (the views, ranks, fault kinds with their colours and the limits), `/faces/index.json`
(the set's `faces.json`), `/faces/rankings.json` (GET the saved ranks; POST one character's), `/faces/stamp.json`
(what the page polls), `/faces/media/<path>` (a still of the set; PNG, JPEG or WebP under the set folder only),
`/faces/references.json` and `/faces/ref/<name>`. `tests/test_face_gallery.py` checks the round trip, the refusals and
that nothing else is written.

## Mesh Compare

The **Mesh Compare** tab (`amiwind-toolkit/mesh-compare.html`) shows two Wavefront `.OBJ` files side by side,
**A** on the left and **B** on the right, for example a Morrowind mesh as the game has it and the same mesh as the
converter makes it:

- open each one with its file picker (the file is read in your browser), or pick it from the server's list;
- both views share one camera and move like the [3D Inspector](#3d-inspector): drag to orbit, middle-drag to move
  closer or farther, right-drag or Shift-drag to pan, the wheel to zoom, WASD and E/Q to fly with the same **Speed**
  slider (Shift 4x faster, Ctrl or Alt 4x slower);
- **Wireframe** draws each polygon's edges over the solid faces, **Reset view** fits both meshes again;
- under each view: its faces and vertices (and the triangles drawn). Back faces are drawn darker red, so a face that
  points the wrong way or a hole shows at once.

The OBJ files come from `tools/mesh_export.py`, which runs the builder's own mesh path, never a second
implementation:

```bash
python3 tools/mesh_export.py meshes/x/ex_hlaalu_b_01.nif --data-files "DATA_FILES" --methods original,current --out DIR
```

- `original`: the NIF's triangles as the converter reads them;
- `current`: the converter as shipped: the mesh's reduction profile (the town, scenery group, open world or interior
  path that reduces it; `--space` picks one) and the converter's face list;
- `merge`, `meshopt+merge`: the candidate mesh methods, when the checkout has them (`tools/mesh_methods.py`).

Coordinates are Quake units (Morrowind units x 0.25) and every face is counter-clockwise seen from its front. The
output is deterministic: the same mesh and code give byte-identical files, and `NAME.export.json` records each
file's faces, vertices and SHA-256 and the profile used. The `.mtl` file names materials and texture file names
only. The OBJ files are made from your own game files: keep them to yourself.

With the Toolkit server, the page lists the exports of a folder and can make new ones:

```bash
python3 tools/toolkit_serve.py --mesh-cache DIR [--mesh-data-files "DATA_FILES" [--mesh-docker IMAGE]] --open
```

`--mesh-cache DIR` serves the exports in `DIR` (`/mesh/list.json`, `/mesh/file/NAME.obj`, GET only, plain file
names inside `DIR` only). With `--mesh-data-files`, typing a mesh name (`meshes/.../NAME.nif`) and **Export to the
list** runs `tools/mesh_export.py` into `DIR` (in the server's Python, which then needs numpy, or with
`--mesh-docker IMAGE` in a throwaway container of an image you already have: no network, read-only root, Data Files
and repository mounted read-only); a mesh already exported is answered from `DIR`. Mesh names and methods are checked
against fixed patterns before anything runs. `tests/test_mesh_compare.py` checks the export's determinism, the
endpoints refusing anything outside `DIR` and the page on a synthetic cube.

Later (not yet in the page): a deviation heat map between A and B, saved camera presets, an overlay of both meshes in
one view and a statistics table.

## Seam Check

`amiwind-toolkit/seam-check.html` shows one reduced actor model's seam receipt: whether it passes, its uncovered
(and, for a character, covered) new openings with their positions, each part's thickness at 25 %, 50 % and 75 % of
its length with every value under 0.5 in red, and the join map (every seam of the original, which parts meet, the
seam's length, how much of it stayed open and the widest opening), open seams first. Open a receipt with the
button: the `--json` file of `tools/mesh_seam_check.py check`, or the receipt the builder writes for a baked
character. Served by `tools/toolkit_serve.py`, `seam-check.html?receipt=<path>` opens one directly. The method and
the pass rule: [MODEL_REDUCTION.md](MODEL_REDUCTION.md).

## Using it for development

- **Find what is missing.** In World, turn on *Content missing* or the
  *Heatmap*; zoom in on the hot spots; hover for placed-against-original counts;
  open the cell in Local to see exactly which placements are not placed.
- **Check a converter change.** Rebuild, load the new `world-progress.json`
  (and maps folder), compare the cell counts and look at the map in 3D. The
  entity tracker gives the reason for every placement that is not placed
  ([trackers](trackers/README.md)).
- **Report a bug precisely.** Select the cell, press *Copy state (JSON)* and
  paste it into the report together with the in-game position.
- **Find what will not fit.** Load the Map metrics layer, pick a metric and
  *Everything*; click a red cell to see which sub-cell region is over and by
  how much, then plan its cuts in the 3D Inspector's divider.
- **Plan optimisation.** Open a heavy map in the 3D Inspector, use the polygon
  heatmap and face markup to find what to simplify; see the
  [Map Optimization Toolkit](AMIWIND_MAP_OPTIMIZATION_TOOLKIT.md).
- **Plan lighting.** [Light sources](LIGHT_SOURCES.md) counts every original
  lamp, candle, torch and fire per cell (`tools/light_sources.py census`).

## Other parts

| Part | What it is | Where |
| --- | --- | --- |
| Trackers | Entity tracker (original against placed, with reasons) and world progress table, written by every image build; POI checklist. | [trackers](trackers/README.md), [world progress](trackers/WORLD_PROGRESS.md) |
| Map optimisation | Map inspection, conversion and verification tools for reducing compiled-world costs. | [Map Optimization Toolkit](AMIWIND_MAP_OPTIMIZATION_TOOLKIT.md) |
| Console commands | Every `dbg` command in the game's own catalogue. | [console commands](AMIWIND_CONSOLE_COMMANDS.md) |

The private Game world map background can be preloaded with
`tools/toolkit_serve.py --data PRIVATE_MAP_DIRECTORY --progress TRACKER_DIRECTORY`.
Keep `island-world.png` and matching `island-world.json` in the data directory;
choose **Bottom layer > Game world map**. The tracker directory is independent.
A PNG alone has no geographic bounds. See
[user-supplied reference background](ORIGINAL_MAP_DATA.md#load-an-user-supplied-reference-background)
for sidecar format, local file selection and acceptance limits. Keep game-derived
backgrounds outside public source and source exports.
