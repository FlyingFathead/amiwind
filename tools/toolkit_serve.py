#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Serve the AmiWind Toolkit locally with your own data preloaded.

Browsers do not let a page opened from disk read other local files, so the
toolkit normally asks you to pick each file. This tiny server, bound to this
machine only (127.0.0.1) and read-only, serves the toolkit pages plus the files
you point it at, so the World Map loads everything at once and the Local view
opens any map without picking a folder. Python standard library only. Its only
writes: the Faces page's rankings file, only when started with --faces SET, and
the Playtest page's start, retry and stop requests, only with --playtest DIR.

  --serial-logs DIR   Also serve the local Serial tab's capture list through a separate loopback helper.
               Add --serial-port PORT for an emulator on 127.0.0.1 or --serial-device TTY for a Linux adapter.
               No guest contact until you pair. See docs/EXPERIMENTAL-SERIAL.md.

  --data DIR   world-progress.json and the local layers (island.png/.json,
               island-world.png/.json, island-cells.json); missing ones are skipped
  --maps DIR   built maps (*.bsp), served on demand
  --metrics F  the Map metrics layer: a world-metrics.json written by
               tools/world_metrics.py, or the world estimate's metrics.json /
               metrics.csv itself (converted when the server starts); without
               it the World Map has no Map metrics layer
  --progress P the CHIM Progress Tracker: the folder tools/cell_progress.py writes
               (or its cell-progress.json). It is read again on every request, so
               running cell_progress.py after a build updates the page on reload
               without restarting the server; without it the tracker is empty
               until you use "Import progress" in the page. An island-cells.json in
               that folder is served for the Local view when --data has none

  --build DIR  a build folder of your own (tools/build.py run folder): its toolkit/cell-progress.json becomes
               --progress and, when the folder holds them, its world-progress.json / island files become --data,
               so `toolkit_serve.py --build BUILD` shows your own build's cell progress with nothing else to pass
               (and its toolkit/chim-inclusion.json: the World Map's "Included in build" list with this build on top)
  --served-build DIR  a delivered build's outputs, opened by default by the World Map and the Polycount inspector with no
               file picker. DIR holds one copy (or several copies in sub-folders; the newest is served, and a new one is
               picked up without restarting) laid out as the build wrote it: maps/ (the compiled maps, .bsp and .chim),
               chim/ (the CHIM world: world.cwi and frames/), chimi/ (the rooms store: world.cwi, packs, rooms/*.crm) and
               a SERVED-BUILD.json naming the build. The inspector lists its maps and rooms; map-inspector.html?room=NAME
               opens a room by name. /build/cell-maps.json names the frame that holds each exterior cell, /build/rooms.json
               the built room of each interior cell, /build/room-faces.json the drawn faces of every room (the World
               Map's Show in 3D, room 3D buttons and rooms heatmap). --maps and --chim-world still work and are served next to it
  --reference F  the project's reference progress file (default: docs/chim/cell-progress-reference.json of this
               repository, if present); the World Map's Compare layer shows your cells next to it

The Monitor (amiwind-toolkit/monitor.html), read-only: follow a build as it runs.
  --builds DIR       the folder holding your build runs (tools/build.py run folders: build-progress.json, logs/)
               (the World Map's "Included in build" list also shows the newest runs' own entries)
  --monitor-docker VOLUME[:PATH]  instead of --builds: builds kept in a Docker named volume, read through a throwaway
               read-only container (tools/build_docker.py and tools/run_docker.py write their runs to the volume
               amiwind-docker-builds under build/, which is the default PATH); --monitor-image picks the image that
               runs the reader (default amiwind-builder:local, the image tools/build_docker.py builds)
  --builds-command C instead of --builds: a command (your own, given here) that runs tools/monitor_read.py --serve
               where the builds are, for example in a read-only container that can see a build volume; the server
               sends it one JSON request per line (only the requests monitor_read.py knows) and never builds a
               command from what a page asks
  --results DIR      master builder results (aw-result-1 JSON files) shown as recent builds and gates
  --console-logs DIR master builder console logs (<run>.console.log), followed like a stage log
  --step-times FILE  a step-time ledger (JSON lines, one per step start and end: id, kind, variant, name, start, end,
               dur_s, exit) served as /monitor/steps.json: the newest runs with each step's time and the steps still
               running, and the count, median and 90th percentile of every kind of step, so what takes the time shows
  --build-eta-history FILE  with --console-logs: the stage history of the builds (tools/build_eta.py history --out
               FILE); /monitor/build-eta.json then estimates each of the newest builds from its own plan (what it
               rebuilds, the units it bakes, its lanes) and its progress lines, and checks a finished build's first
               estimate against its real time (docs/BUILD_ETA.md); steps.json carries the same estimates
  --machine-jobs     also list every job using the machine (gates, test sessions, pregates: containers named
               amiwind-gate-*, aw-*, aw-pregate-*) with their cores, so the monitor's core count matches the machine's load
  --machine-io       with --machine-jobs, also each listed container's read and write rates (file and disk) and its own
               strips: one fixed read-only command inside each container (a grep of its /proc and cgroup counters), at
               most every 15 s per container and only while a page shows the machine view
  --machine-hwinfo FILE  with --machine-jobs, also the whole computer's CPU use from a HWiNFO sensor log (CSV): the
               newest row's "Total CPU Usage" with its age; stale after 2 minutes; only the header and the last 16 KB are read
  With --machine-jobs each listed container also says what it does, who started it and when, the tickets it works on
  (or why none) and its image (a row click shows them above its strips; tools/machine_what.py): its record, else its
  amiwind.* labels (what, started, started-by, tickets, no-ticket, branch, base), else its services entry, else what
  its own name says for certain (a gate, a pregate, a build run), else "no description"; one more `docker ps` per
  refresh reads the labels. With --machine-io each also gets its activity: how long since it last used more than 0.05
  cores or read or wrote a byte, idle (red) past its limit.
  --machine-records PREFIX=DIR  with --machine-jobs, the job records: a container named PREFIX + JOB has its record at
               DIR/JOB.json ("what", "started", "tickets", "brief", "started_by", "branch", "base", "no_ticket"), which
               wins over its labels; read only
  --machine-services FILE  with --machine-jobs, a services list (JSON {"services": [{"name", "why", "container",
               "ticket", "idle_minutes"}]}): the entry naming a container gives its line, tickets and idle limit; read only
  --machine-gates DIR  with --machine-jobs, the gate's own records folder (claim-N/owner, par-N-repo.out): a gate
               container's branch and gated commit, and the tickets of the work items naming that branch; read only
  --machine-idle-minutes M  with --machine-io, the idle limit (default the settings file's "machine_idle_minutes", else 30)
  --bind ADDRESS    the address to listen on (default 127.0.0.1: this machine only). Another address, such as this
               machine's LAN address, lets a phone on your network open the Toolkit; anyone on that network can then
               read what the server serves (the Toolkit, your data, your build logs), so only do it on a network you trust

Mesh Compare (amiwind-toolkit/mesh-compare.html), read-only: two .OBJ files side by side.
  --mesh-cache DIR   a folder of mesh exports (tools/mesh_export.py --out DIR): the page lists them and opens two
  --mesh-data-files DIR  your own Morrowind Data Files: the page can then export a mesh by name into --mesh-cache
               (tools/mesh_export.py, the builder's own code path; needs numpy in this Python), or, with
               --mesh-docker IMAGE, in a throwaway container of that image (no network, Data Files read-only)

Gallery (amiwind-toolkit/gallery.html), read-only: stills and clips of the game with what they show, a table newest first.
  --gallery INDEX    an index of your own (aw-gallery-index-1: what, who, where, why, when, links per still or clip), read
               again whenever it changes; the page reloads its rows by itself
  --gallery-media DIR the folder the stills and clips are in; videos play with seeking (byte ranges), and a still or
               clip there without an entry, changed in the last --gallery-days (3), is listed as "unindexed"
  --gallery-posters S the server makes the missing previews itself (ffmpeg) into the thumbs folder beside the index,
               looking again S seconds after a change (30; 0 = off; also "gallery_posters" in the settings file)

Live Feed (amiwind-toolkit/live.html), read-only: scripted test sessions as they run, one tile each with its picture.
  --live DIR         the live folder your sessions write into (tools/live_feed.py, docs/LIVE_FEED.md: a folder per
               session with its status.json and newest frame.png or frame.jpg); without it, the folder the settings
               file names ("live", set by tools/live_feed.py settings), read again when it changes. A picture is served
               only when it is a whole PNG or JPEG, so one caught half written is never shown
  --live-keep-hours H  a session whose status has not moved for H hours (an ended run) is no longer listed (12)
  A running session started with video (live_feed.py start --video) can be watched live with its sound: the player
  asks /live/video/SESSION; a relay that can reach the session (docs/LIVE_FEED.md "Watching a session live") reads
  /live/wanted.json and sends the session's stream as POST /live/feed/SESSION; the server passes it to the players in
  memory and writes nothing. No player open, no stream.

Playtest (amiwind-toolkit/playtest.html): start one automated playtest at a time and follow it.
  --playtest DIR     the folder the page and a starter of your own share (tools/playtest_folder.py,
               docs/PLAYTEST_PAGE.md). The server starts no program: a start, a retry and a stop asked for on the
               page are written there as request.json and stop.json, taken only as JSON from a page of this server
               itself and only for choices the starter's own list holds, numbers inside their ranges and (a retry) a
               saved part the failed run's notice lists; the starter plays, and its state, game log and recording are
               shown, and after a failure its clips and notice (docs/FAILURE_CLIPS.md). Without it the page says that
               no starter is set up
Dev Tracker (amiwind-toolkit/tracker.html, tools/dev_tracker.py, docs/DEV_TRACKER.md): the bug register as one table
  that sorts and filters, always served (/tracker/bugs.json, each bug's report page at /tracker/page/ID.md, an entry as
  a document for the page's entry panel at /tracker/entry/bug/ID.json and /tracker/entry/todo/ID.json), read only.
  --maintainer-dir DIR  the maintainer's notes folder (tools/tracker_notes.py); without it the page says it is read only
               and shows no way to file anything, and every POST to /tracker/ answers 404. With it, this machine reads
               and writes the notes (each one appended to DIR/edits.jsonl, its stamp, who and version filled in here)
  --maintainer-allow NET  also a network (CIDR) whose browsers may read and write the notes once they give the access
               key (a file the server makes in DIR on first need; never printed); ten wrong keys in ten minutes lock
               that address out for ten minutes. Every address (/0) is refused
  --maintainer-local ADDR  one address that only this machine reaches the server from (for example the host side of a
               container whose port is published on 127.0.0.1 only): taken as this machine
  --public-version-file FILE  the latest public version each note records (a VERSION file); without it, this
               repository's VERSION, else the newest release of docs/CHANGELOG.md
  --line-version-file FILE  also the version of the line being made (a version file or a JSON file with "version")
  --stamp-zone NAME  the time zone of the notes' stamps (an IANA name); without it, this machine's
  --review-contract FILE  the reviews' outcomes and why rule from this file ("outcomes", "why_required_for")
  --tracker-register DIR  another register folder (bugs.json, families.json, the ID.md report pages) instead of the
               repository's docs/bugs, with the frozen archives under its own archive/ when it has them, read
               under the register's file names and in its order
  --tracker-todo FILE  work items of your own beside the bugs (/tracker/todo.json): a JSON file in the format
               aw-dev-tracker-todo-1 (tools/dev_tracker.py), read again whenever it changes; it need not exist yet
               when the server starts. Without it there are no work items and the page shows the bugs alone
  --stalemate-file FILE  the stalemate review (/tracker/stalemate.json) from FILE instead of the register's own
               stalemate.json (docs/bugs/stalemate.json, the stalemate hunter's public results, schema
               aw-stalemate-public-1, tools/dev_tracker.py); read again whenever it changes, and need not exist yet.
               Every browser is shown it; with --maintainer-dir the maintainer's answers and run requests are notes.
               Without the file the page shows no stalemate column, button or review
Faces (amiwind-toolkit/faces.html): the NPC gallery's stills of many characters, ranked and marked by hand.
  --faces SET        a set folder holding faces.json (tools/face_gallery.py collect) and the stills under it; the page
               ranks each character (good / off / broken, a note) and draws marks on its stills, saved by POST into
               SET/rankings.json (and every save appended to SET/rankings-log.jsonl), taken
               only as JSON from a page of this server itself (its own address, never another site's page)
  --faces-reference DIR  optional: reference stills named by record id (fargoth.png), shown beside each character
  --faces-who NAME   who the saved ranks and marks are recorded as (default: reviewer)
Map (amiwind-toolkit/map.html; tools/map_serve.py, docs/TOOLKIT_MAP.md): the game's map made from your own
  game files (the build's game-map stage, or tools/game_map.py make), its coordinates, the bug register's places, and
  paths drawn, saved and checked on it (docs/TOOLKIT_MAP.md). Its folders are Toolkit settings (python3
  tools/map_serve.py settings --game-map DIR --inbox DIR --library DIR --runs DIR --notify FILE, kept in the settings
  file under "map", read again when it changes); each option below wins over the file; the inbox defaults to
  ~/.amiwind-toolkit/map/inbox, the library to this checkout's tests/macros/waypoints.
  --game-map DIR     the folder tools/game_map.py made (index.json, maps/ID/...), served read only
  --map-inbox DIR    the Map's inbox, where the page writes: Save as .awpoint (saved/ and its index.txt, every change
               a new file, never overwritten), Save as an example (examples/), Commit path (paths/), comments (comments/) and
               Mark spot for an entry (places/) (docs/TOOLKIT_MAP.md "The Map's inbox"); a folder inside a git
               checkout is refused
  --map-notify FILE  an events file (JSON lines): one line for every file the page writes, so a watcher sees it
  --map-library DIR  the waypoint library the page draws (read only; default tests/macros/waypoints)
  --map-runs DIR     run folders with a trail.json (aw-run-trail-1): the page draws them as recorded movement
  The Issues layer (/map-issues/) is read from the repository's bug register itself (tools/map_issues.py).
  --map-route-image IMAGE  the route check (Assisted and Validate): tools/map_route_check.py in a throwaway container of
               IMAGE, one check at a time, with --map-route-data DIR (your Data Files) and --map-route-builds DIR (build
               runs with a chim-world) or --map-route-volume VOLUME[:PATH]; --map-route-timeout S (300) and
               --map-route-masters LIST (the masters the build was made with)
  Map writes are taken only as JSON from a page of this server itself, from this machine (or a browser the Dev
  Tracker's access lets write), with the token the page is given.

The header's NOW RUNNING panel and the activity dots on its page buttons (amiwind-toolkit/header.js, tools/toolkit_now.py,
docs/AMIWIND_TOOLKIT.md "The header"), always served: GET /api/now, one small document of what runs now, made from the
sources above that the server was given (the running builds with their stage, progress, start, elapsed and time left;
the gates with their phase; the open steps of --step-times; the Live Feed's sessions writing now; a running playtest;
with --maintainer-dir the maintainer's notes not yet answered, for a browser that may read them), at most every few
seconds while a page asks. A source the server was not given is an empty part. A build counts as running only while
its progress file was written in the last 20 minutes (three of its own write intervals and 30 s, when longer) or, with
--machine-jobs, while a container of its own runs; a build of an older release line than this server's version (the
--follow record's, else VERSION) is never shown as building.
  --now-extra FILE   lines of your own for the panel (a launcher's chains, routes or helpers): one JSON object per line,
               {"kind", "text"} with the optional "detail", "link" (a Toolkit page such as monitor.html), "page" (the page
               button whose dot it lights), "since" and "until" (epoch seconds); read again when it changes; it need not
               exist yet when the server starts

Keeping one server, on the newest checkout (tools/toolkit_supervisor.py; docs/AMIWIND_TOOLKIT.md "Starting it"):
  --follow RECORD --follow-checkout  run the server from the checkout of this repository that has the record's head
               checked out (git worktree list) and start it again there when the head moves (--follow-every 30 s,
               --follow-skip TEXT, --follow-prefer SUFFIX); an option that checkout's server does not know is left out
  --require-contains REF  serve only a checkout whose HEAD holds REF (e.g. origin/main), as a commit or as a tree
  --reuse-running    exit when a server of this checkout with the same options already answers on the port
  --replace-running  stop the Toolkit server answering on the port first (with --instances DIR: every other server
               registered there too); /amiwind-toolkit/server.json names each server's process
  --instances DIR    register this server in DIR; --progress-stale-hours H warns when --progress is H (6) hours older
               than the newest --results file. A container this server names after its port and an earlier server left
               behind is removed at start.

Usage:
  toolkit_serve.py [--builds DIR | --monitor-docker VOLUME[:PATH] | --builds-command C] [--results DIR] [--console-logs DIR]
  toolkit_serve.py [--build DIR] --data DIR [--maps DIR] [--metrics FILE] [--progress DIR|FILE] [--port 8031] [--open]
Then open http://127.0.0.1:8031/ (printed).
"""
import argparse, csv, datetime, errno, hmac, json, mimetypes, queue, re, secrets, shlex, signal, struct, subprocess, sys
import threading, time, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolkit_supervisor  # noqa: E402  (the start-up helpers and the checkout follower)
import build_profile  # noqa: E402  (read_host_cpu: the machine view's CPU percent)
import live_feed  # noqa: E402  (the Live Feed's format and its reader)
import playtest_folder  # noqa: E402  (the folder the Playtest page and a starter share)
import dev_tracker  # noqa: E402  (the Dev Tracker's rows: the bug register and the optional work items)
import tracker_notes  # noqa: E402  (the Dev Tracker's maintainer notes: their folder, their checks, who may write)
import toolkit_now  # noqa: E402  (the header's NOW RUNNING panel and activity dots: /api/now)
import map_serve  # noqa: E402  (the Map page: the game map's files, saved paths, examples, trails, the route check)
import machine_what  # noqa: E402  (what each container of the machine view does: records, labels, services, names)

ROOT = Path(__file__).resolve().parents[1]
DATA_FILES =('world-progress.json', 'island.png', 'island.json', 'island-world.png', 'island-world.json',
              'island-cells.json')
METRICS_FILE = 'world-metrics.json'   # served from --metrics, never from the data folder
CELLS_FILE = 'island-cells.json'      # the Local view: from --data, else from the --progress folder
# The CHIM Progress Tracker files, served from --progress under these names (the progress folder's own file names).
PROGRESS_FILES = {'cell-progress.json': 'application/json', 'cell-progress-next.json': 'application/json',
                  'cell-progress-curve.json': 'application/json', 'cell-progress-curve.png': 'image/png'}
PROGRESS_SOURCES = {'live-status.json': 'live-status.json', 'cell-progress.json': 'cell-progress.json', 'cell-progress-next.json': 'next.json',
                    'cell-progress-curve.json': 'mesh-curve.json', 'cell-progress-curve.png': 'mesh-curve.png'}


REFERENCE_FILE = 'cell-progress-reference.json'
# The CHIM inclusion ledger: served from the build when there is one (tools/chim_inclusion.py served_ledger).
INCLUSION_FILES = ('chim-inclusion.js', 'chim-inclusion.json')
REFERENCE_DEFAULT = ROOT / 'docs' / 'chim' / REFERENCE_FILE


SERVED_MARK = 'SERVED-BUILD.json'
SERVED_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,120}$')


def served_build_root(path):
    """The copy --served-build serves: PATH itself when it holds SERVED-BUILD.json, else the newest folder inside it that
    does (newest by the marker's write time, which a copy gets last), else None."""
    path = Path(path)
    if (path / SERVED_MARK).is_file():
        return path
    best = None
    try:
        for child in path.iterdir():
            mark = child / SERVED_MARK
            if child.is_dir() and not child.is_symlink() and mark.is_file():
                stamp = mark.stat().st_mtime
                if best is None or stamp > best[0]:
                    best = (stamp, child)
    except OSError:
        return None
    return best[1] if best else None


def served_build_info(root):
    """What a served build holds, for the pages (/build/config.json): its label (from SERVED-BUILD.json, else the folder
    name), the map names, the room names, and whether it has a CHIM world and a rooms store."""
    from map_files import map_files
    root = Path(root)
    try:
        mark = json.loads((root / SERVED_MARK).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        mark = {}
    mark = mark if isinstance(mark, dict) else {}
    maps = sorted({p.stem.lower() for p in map_files(root / 'maps')}) if (root / 'maps').is_dir() else []
    try:
        rooms = sorted(p.stem for p in (root / 'chimi' / 'rooms').iterdir() if p.suffix == '.crm' and p.is_file())
    except OSError:
        rooms = []
    return {'ok': True, 'label': str(mark.get('label') or root.name), 'version': mark.get('version'), 'run': mark.get('run'),
            'commit': mark.get('commit'), 'maps': maps, 'rooms': rooms, 'base': '/chim-world/build/',
            'world': (root / 'chim' / 'world.cwi').is_file(), 'interiors': (root / 'chimi' / 'world.cwi').is_file()}


CELL_UNITS, MAP_SCALE = 8192, 4         # an exterior cell in game units; game units per map unit (a frame's chunk grid)
INDEX_ROW = 60                          # a row of the CHIM world index's file table (tools/chim/format.py FILE_ENTRY)


def frame_rows(index):
    """{(x, y): frame folder} of a CHIM world index (chim/world.cwi): its FRAM rows. The rows' layout is the same in
    every world format, so this reads them directly (standard library only)."""
    if len(index) < 104 or index[:8] != b'CHIMINDX':
        return {}
    files_at, count = struct.unpack_from('>II', index, 72)
    out = {}
    for i in range(count):
        o = files_at + INDEX_ROW * i
        if o + INDEX_ROW > len(index):
            break
        if index[o:o + 4] == b'FRAM':
            path = index[o + 28:o + INDEX_ROW].split(b'\0')[0].decode('ascii', 'replace')
            out[struct.unpack_from('>hh', index, o + 6)] = path[:-len('/frame.ccf')] if path.endswith('/frame.ccf') else path
    return out


def frame_area(frame_file):
    """(x0, y0, x1, y1) in game units of a frame's chunk grid (its frame block: centre in game units, low corner and
    chunks in map units), or None."""
    try:
        with open(frame_file, 'rb') as f:
            head = f.read(64)
    except OSError:
        return None
    if len(head) < 64 or head[:8] != b'CHIMFRAM':
        return None
    _, _, cx, cy, lx, ly, grain, nx, ny = struct.unpack_from('>hhffffHHH', head, 32)
    x0, y0 = cx + MAP_SCALE * lx, cy + MAP_SCALE * ly
    return x0, y0, x0 + MAP_SCALE * nx * grain, y0 + MAP_SCALE * ny * grain


def served_map_heads(root):
    """{map name: worldspawn} of every map of a served copy whose worldspawn names a CHIM frame or a CHIM room (the map
    heads only: the header and the entity lump of each map, read on a thread pool)."""
    from concurrent.futures import ThreadPoolExecutor
    from map_files import FRAME_KEY, ROOM_KEY, head_bytes, map_files, worldspawn
    files = map_files(Path(root) / 'maps', '*')
    with ThreadPoolExecutor() as pool:            # a head read per map, about 1,300 on the island: I/O bound (default threads)
        heads = list(pool.map(lambda p: worldspawn(head_bytes(p)), files))
    return {p.stem.lower(): ws for p, ws in zip(files, heads) if FRAME_KEY in ws or ROOM_KEY in ws}


def served_rooms(root, heads=None):
    """The built room of each interior cell of a served copy: {cell ID: {"room": room record, "map": room map, "types":
    [room types], "default_type": the type the door opens}}, from the room maps' worldspawn ("_aw_cell_id", "_chim_room",
    "_chim_room_types"); the 3D Inspector opens a room by its record name (map-inspector.html?room=NAME)."""
    from map_files import ROOM_KEY
    heads = served_map_heads(root) if heads is None else heads
    out = {}
    for name, ws in sorted(heads.items()):
        if ROOM_KEY not in ws:
            continue
        cell = ws.get('_aw_cell_id') or ws.get('message')
        if cell and cell not in out:
            types = ws.get('_chim_room_types', '').split()
            out[cell] = {'room': ws[ROOM_KEY], 'map': name, 'types': [ws[ROOM_KEY] + 't' + t for t in types],
                         'default_type': ws[ROOM_KEY] + 't' + ws['_chim_room_type_default'] if ws.get('_chim_room_type_default') else None}
    return out


def store_models(root):
    """[(name, pack path, offset, bytes)] by model id of a served copy's rooms store index (chimi/world.cwi), read directly
    (the index layout of every store format: tools/chim/format.py INDEX_TOC, MODEL_DIR); [] without a store."""
    try:
        data = (Path(root) / 'chimi' / 'world.cwi').read_bytes()
    except OSError:
        return []
    if len(data) < 104 or data[:8] != b'CHIMINDX':
        return []
    files_at, nfiles, models_at, nmodels, _, _, _, names_at = struct.unpack_from('>8I', data, 72)
    paths = [data[files_at + INDEX_ROW * i + 28:files_at + INDEX_ROW * (i + 1)].split(b'\0')[0].decode('ascii', 'replace')
             for i in range(nfiles)]
    out = []
    for i in range(nmodels):
        fi, _, offset, nbytes, _, name_at, _ = struct.unpack_from('>HHIIIII', data, models_at + 24 * i)
        end = data.find(b'\0', names_at + name_at)
        out.append((data[names_at + name_at:end].decode('utf-8', 'replace'), paths[fi] if fi < len(paths) else None, offset, nbytes))
    return out


def served_room_faces(root, top=8):
    """The drawn faces of every room of a served copy's rooms store, for the rooms heatmap: {room: {"faces": the faces of
    every placement (a model's faces once per placement), "placements", "models", "top": [[model, faces, placements,
    placed faces]] the heaviest models first}}. A model's faces are its brush image's face lump (20 bytes a face), read
    from the image's header in its pack; the placements from chimi/rooms/<room>.crm (each record's model id)."""
    import collections
    root = Path(root)
    models = store_models(root)
    faces = [0] * len(models)
    packs = collections.defaultdict(list)
    for i, (_, pack, offset, nbytes) in enumerate(models):
        if pack and nbytes >= 124:
            packs[pack].append((offset, i))
    for pack, rows in packs.items():
        try:
            with open(root / 'chimi' / pack, 'rb') as f:
                for offset, i in sorted(rows):
                    f.seek(offset)
                    head = f.read(124)
                    if len(head) == 124 and struct.unpack_from('<i', head)[0] == 29:
                        faces[i] = max(0, struct.unpack_from('<i', head, 4 + 8 * 7 + 4)[0]) // 20
        except OSError:
            continue
    out = {}
    try:
        records = sorted((root / 'chimi' / 'rooms').glob('*.crm'))
    except OSError:
        records = []
    for p in records:
        try:
            b = p.read_bytes()
        except OSError:
            continue
        if len(b) < 64 or b[:8] != b'CHIMROOM':
            continue
        count, _, data_at = struct.unpack_from('>III', b, 16)
        size = (len(b) - data_at) // count if count else 56
        if size not in (48, 56):
            continue
        per = collections.Counter(struct.unpack_from('>I', b, data_at + size * k + 8)[0] for k in range(count))
        heavy = sorted(((faces[m] * n, m, n) for m, n in per.items() if m < len(faces)), reverse=True)
        out[p.stem] = {'faces': sum(f for f, _, _ in heavy), 'placements': count, 'models': len(per),
                       'top': [[models[m][0], faces[m], n, f] for f, m, n in heavy[:top]]}
    return out


def served_cell_maps(root, heads=None):
    """The frame that holds each exterior cell of a served copy, and that frame's maps: {"x,y": {"frame": folder,
    "frame_id": its id or null, "maps": [map names]}}. A cell's frame is its region frame in the ownership table
    (chim-regions.json, aw-chim-ownership-1), else the frame whose chunk area holds the cell's centre (a town frame:
    Balmora's holds nine cells); a frame's maps are the maps whose worldspawn names its cell ("_chim_frame", a town's
    -chim map). Read from the copy's world index, its frame files and its map heads; nothing else."""
    from map_files import FRAME_KEY
    root = Path(root)
    try:
        frames = frame_rows((root / 'chim' / 'world.cwi').read_bytes())
    except OSError:
        return {}
    maps = {}
    for name, ws in sorted((served_map_heads(root) if heads is None else heads).items()):
        try:
            cell = tuple(int(v) for v in ws.get(FRAME_KEY, '').split())
        except ValueError:
            continue
        if len(cell) == 2:
            maps.setdefault(cell, []).append(name)
    try:
        table = json.loads((root / 'chim-regions.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        table = None
    table = table if isinstance(table, dict) and table.get('format') == 'aw-chim-ownership-1' else {}
    id_cell = {f.get('id'): tuple(f.get('cell') or ()) for f in table.get('frames') or [] if isinstance(f, dict)}
    out = {}

    def held(key, cell, frame_id):
        out[key] = {'frame': frames[cell], 'frame_id': frame_id, 'maps': sorted(set(maps.get(cell, [])))}
    for key, row in (table.get('cells') or {}).items():
        cell = id_cell.get((row or {}).get('frame'))
        if cell in frames:
            held(key, cell, row['frame'])
    # the frames the table does not name (the towns): a cell whose centre lies in a town's chunk area is the town's; where
    # two towns' areas overlap (Seyda Neen's and Vivec's at cell 1,-10), the one the centre lies deeper inside (the larger
    # least distance to the area's edge: an area is its town's cells and a margin)
    named, best = set(id_cell.values()), {}
    for cell, folder in sorted(frames.items()):
        if cell in named:
            continue
        area = frame_area(root / 'chim' / folder / 'frame.ccf')
        if area is None:
            continue
        x0, y0, x1, y1 = area
        for x in range(int(x0 // CELL_UNITS) - 1, int(x1 // CELL_UNITS) + 1):
            for y in range(int(y0 // CELL_UNITS) - 1, int(y1 // CELL_UNITS) + 1):
                key, px, py = '%d,%d' % (x, y), (x + 0.5) * CELL_UNITS, (y + 0.5) * CELL_UNITS
                if key in out or not (x0 <= px < x1 and y0 <= py < y1):
                    continue
                inset = min(px - x0, x1 - px, py - y0, y1 - py)
                if key not in best or inset > best[key][0]:
                    best[key] = (inset, cell)
    for key, (_, cell) in best.items():
        held(key, cell, None)
    return out


def build_folders(build):
    """(progress folder, data folder) of a build folder: toolkit/ (or the folder itself) with cell-progress.json, and the
    folder that holds the world-progress layers; either may be None."""
    build = Path(build).resolve()
    progress = next((c for c in (build / 'toolkit', build, *sorted(build.glob('*/toolkit')), *sorted(build.glob('*/*/toolkit')))
                     if (c / 'cell-progress.json').is_file()), None)
    data = next((c for c in (build, build / 'toolkit', *sorted(build.glob('*/toolkit'))) if (c / 'world-progress.json').is_file()), None)
    return progress, data


class LocalBuilds:
    """The Monitor's build source for a local folder: tools/monitor_read.py in this process."""

    def __init__(self, root):
        import monitor_read
        self.reader = monitor_read.Reader(root)

    def ask(self, request):
        return self.reader.answer(request)


class CommandBuilds:
    """The Monitor's build source through a command that runs `monitor_read.py --serve` (one JSON request per line in,
    one answer per line out). The command is the operator's own (--builds-command); requests are JSON documents built
    by this server from checked values and are never part of a command line."""

    def __init__(self, argv, timeout=20.0):
        self.argv = list(argv)
        self.timeout = timeout
        self.lock = threading.Lock()
        self.proc = None
        self.lines = None

    def _start(self):
        self.proc = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding='utf-8', bufsize=1)
        self.lines = queue.Queue()
        proc, lines = self.proc, self.lines

        def pump():
            for line in proc.stdout:
                lines.put(line)
            lines.put(None)
        threading.Thread(target=pump, daemon=True).start()

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()

    def ask(self, request):
        with self.lock:
            for attempt in (1, 2):
                if self.proc is None or self.proc.poll() is not None:
                    self._start()
                try:
                    self.proc.stdin.write(json.dumps(request, separators=(',', ':')) + '\n')
                    self.proc.stdin.flush()
                    line = self.lines.get(timeout=self.timeout)
                except (OSError, queue.Empty):
                    line = None
                if line:
                    try:
                        return json.loads(line)
                    except ValueError:
                        pass
                self.stop()
                self.proc = None
            return {'ok': False, 'error': 'the build source did not answer'}


class Cached:
    """Answers kept briefly, so several pages polling every second or two cost one read."""

    def __init__(self, source, ttl=1.0):
        self.source, self.ttl, self.memo, self.lock = source, ttl, {}, threading.Lock()

    def ask(self, request):
        key = json.dumps(request, sort_keys=True)
        now = time.monotonic()
        with self.lock:
            hit = self.memo.get(key)
            if hit and now - hit[0] < self.ttl:
                return hit[1]
        answer = self.source.ask(request)
        with self.lock:
            if len(self.memo) > 500:
                self.memo.clear()
            self.memo[key] = (now, answer)
        return answer


DOCKER_VOLUME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$')
DOCKER_PATH = re.compile(r'^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$')
DOCKER_IMAGE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,254}$')
DOCKER_DEFAULT_PATH = 'build'          # tools/build_docker.py and run_docker.py: /work/build/<run> in the volume
DOCKER_DEFAULT_IMAGE = 'amiwind-builder:local'


def docker_monitor_command(spec, image=DOCKER_DEFAULT_IMAGE, docker='docker', reader=None, name=None):
    """The fixed command of --monitor-docker VOLUME[:PATH]: a throwaway container that can only read (volume mounted
    read-only, read-only root, no network, no capabilities, unprivileged user, half a core) and runs
    tools/monitor_read.py --serve on VOLUME/PATH. Built once, when the server starts, from the operator's own options;
    a page never adds anything to it."""
    volume, _, path = spec.partition(':')
    path = (path or DOCKER_DEFAULT_PATH).strip('/')
    if not DOCKER_VOLUME.match(volume):
        raise ValueError('--monitor-docker: VOLUME must be a simple Docker volume name')
    if not DOCKER_PATH.match(path) or any(part in ('.', '..') for part in path.split('/')):
        raise ValueError('--monitor-docker: PATH must be a plain relative path inside the volume')
    if not DOCKER_IMAGE.match(image):
        raise ValueError('--monitor-image: not a Docker image name')
    reader = Path(reader or Path(__file__).resolve().parent / 'monitor_read.py').resolve()
    if ',' in str(reader) or not reader.is_file():
        raise ValueError('--monitor-docker: the reader %s is missing or its path has a comma' % reader)
    if name is not None and not DOCKER_VOLUME.match(name):
        raise ValueError('not a container name')
    # the failure details code beside the reader, read-only (tools/build_failure.py: the reader derives a failed run's
    # details with it when the run has no FAILURE.md); a tree without it serves only the files a build wrote
    helper = reader.with_name('build_failure.py')
    helpers = (['--mount', 'type=bind,source=%s,target=/amiwind-monitor/build_failure.py,readonly' % helper]
               if helper.is_file() and ',' not in str(helper) else [])
    return [docker, 'run', '-i', '--rm', '--pull', 'never', '--network', 'none', '--read-only',
            *(['--name', name] if name else []),
            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '65534:65534',
            '--cpus', '0.5', '--memory', '256m',
            '--mount', 'type=volume,source=%s,target=/vol,readonly' % volume,
            '--mount', 'type=bind,source=%s,target=/amiwind-monitor/monitor_read.py,readonly' % reader,
            *helpers,
            image, 'python3', '-I', '/amiwind-monitor/monitor_read.py', '--root', 'builds=/vol/' + path, '--serve']


RESULT_FIELDS = ('run_name', 'kind', 'status', 'gate', 'commit', 'version', 'started', 'finished', 'seconds',
                 'reason', 'requester', 'failed_steps', 'dry_run')
RESULT_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]*\.json$')
PERF_ONLY = 'passed-perf-guard-failed'   # a build whose stages all passed and whose only failed step is the perf guard


def result_outcome(d):
    """The outcome of a result record: its own `outcome` when it has one, else derived: a failed record whose only
    failed step is the perf guard, with the build step itself ok, is PERF_ONLY; otherwise the status."""
    status = d.get('status')
    if isinstance(d.get('outcome'), str):
        return d['outcome']
    steps = d.get('steps') if isinstance(d.get('steps'), dict) else {}
    build = steps.get('build') if isinstance(steps.get('build'), dict) else {}
    if status == 'failed' and d.get('failed_steps') == ['perf-guard'] and build.get('ok') is True:
        return PERF_ONLY
    return status


def perf_failing(d):
    """The sections the perf guard failed (a few short strings), for the hover text of a PERF_ONLY row."""
    guard = d.get('perf_guard') if isinstance(d.get('perf_guard'), dict) else {}
    failing = guard.get('failing') if isinstance(guard.get('failing'), list) else []
    return [str(x)[:160] for x in failing[:8]]


# The jobs that use the machine besides builds: gate containers (amiwind-gate-*), master builder jobs (aw-*) and
# pregates (aw-pregate-*). Read with one `docker stats --no-stream` call; nothing is started, stopped or changed.
MACHINE_PREFIXES = (('aw-pregate-', 'pregate'), ('amiwind-gate-', 'gate'), ('aw-', 'job'))
MACHINE_TTL = 4.0


def machine_jobs(docker='docker', run=subprocess.run):
    """{'ok', 'jobs': [{name, kind, cpu_pct, cores, mem}], 'cores_used', 'machine_cores'} for the containers named
    like MACHINE_PREFIXES. `cores` is the container's CPU percentage / 100 (docker stats: 100 % = one core)."""
    try:
        out = run([docker, 'stats', '--no-stream', '--format', '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}'],
                  capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        return {'ok': False, 'error': 'docker stats failed: %s' % type(e).__name__}
    if out.returncode != 0:
        return {'ok': False, 'error': 'docker stats failed (exit %s)' % out.returncode}
    jobs = []
    for line in out.stdout.splitlines():
        name, _, rest = line.partition('|')
        kind = next((k for prefix, k in MACHINE_PREFIXES if name.startswith(prefix)), None)
        if not kind:
            continue
        cpu, _, mem = rest.partition('|')
        try:
            pct = float(cpu.strip().rstrip('%'))
        except ValueError:
            pct = 0.0
        jobs.append({'name': name, 'kind': kind, 'cpu_pct': round(pct, 1), 'cores': round(pct / 100, 2),
                     'mem': mem.split('/')[0].strip()})
    jobs.sort(key=lambda j: -j['cores'])
    cores = None
    try:
        info = run([docker, 'info', '--format', '{{.NCPU}}'], capture_output=True, text=True, timeout=20)
        cores = int(info.stdout.strip()) if info.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        cores = None
    return {'ok': True, 'jobs': jobs, 'cores_used': round(sum(j['cores'] for j in jobs), 2), 'machine_cores': cores}


class MachineCpu:
    """The CPU use of everything the server's own system sees (TOOLKIT-MACHINE-CPU-TOTAL-77): the busy share of the
    /proc/stat jiffies between this reading and the one before it. In a container that is the whole container VM, every
    process and container in it; on a plain Linux machine the whole machine. The first reading after the start has
    nothing to compare with: its answer is None ("measuring"). Needs no second docker call."""

    def __init__(self, reader=build_profile.read_host_cpu):
        self.reader, self.last, self.lock = reader, None, threading.Lock()

    def percent(self):
        """The busy percent (0-100, one decimal) since the previous call, or None when there is nothing to compare."""
        now = self.reader()
        with self.lock:
            before, self.last = self.last, (now if now is not None else self.last)
        if now is None or before is None or now[1] <= before[1]:
            return None
        return round(100.0 * max(0.0, min(1.0, (now[0] - before[0]) / (now[1] - before[1]))), 1)


HWINFO_STALE = 120.0           # a sensor-log row older than this many seconds is shown as stale, never as current
HWINFO_TAIL = 16384            # bytes read from the end of the log (the file grows all day)
HWINFO_COLUMN = 'Total CPU Usage'


def hwinfo_cpu(path, now=None):
    """The newest row's Total CPU Usage from a HWiNFO sensor log (CSV), read from its header line and its last
    HWINFO_TAIL bytes only: {'percent', 'age_seconds', 'stale'} or {'error': why}. The reading's age is the time since
    the log was last written (the file's own clock, so a server in another time zone reads it right); a log not written
    for HWINFO_STALE seconds is marked stale."""
    now = time.time() if now is None else now
    try:
        with open(path, 'rb') as stream:
            header = stream.readline(65536)
            size = stream.seek(0, 2)
            stream.seek(max(0, size - HWINFO_TAIL))
            tail = stream.read()
        written = Path(path).stat().st_mtime
    except OSError:
        return {'error': 'sensor log not readable'}
    # HWiNFO writes a legacy code page; a decimal comma or a quoted field is read as it comes
    head = next(csv.reader([header.decode('latin-1').strip('\r\n')]), [])
    column = next((i for i, h in enumerate(head) if h.strip().startswith(HWINFO_COLUMN)), None)
    if column is None:
        return {'error': 'no "%s" column in the sensor log' % HWINFO_COLUMN}
    lines = [l for l in tail.decode('latin-1').splitlines() if l.strip()]
    for line in reversed(lines[1:] if size > HWINFO_TAIL else lines):    # a cut first line of a long file is skipped
        row = next(csv.reader([line]), [])
        if len(row) != len(head) or row == head:
            continue
        try:
            value = float(row[column].strip().replace(',', '.'))
        except ValueError:
            continue
        age = max(0.0, now - written)
        return {'percent': round(value, 1), 'age_seconds': round(age, 1), 'stale': age > HWINFO_STALE}
    return {'error': 'no readings in the sensor log yet'}


# Read and write per container for the machine view (--machine-io, TOOLKIT-DISK-IO-MONITOR-76). One fixed command per
# container, at most every MACHINE_IO_EVERY seconds and only while a page asks for machine.json: `docker exec NAME sh -c
# MACHINE_IO_SCRIPT`, a single grep that prints the container's own counters (its cgroup's CPU, memory and block device
# bytes, and every process's stat and io lines). It reads counters only: no file is opened for reading or writing
# beyond /proc and the cgroup files, nothing is started besides that one grep, nothing is changed.
MACHINE_IO_EVERY = 15.0
MACHINE_IO_KEEP = 240          # readings kept per container: an hour at 15 s
MACHINE_IO_TIMEOUT = 10
MACHINE_IO_SCRIPT = ('echo "@self $$"; exec grep -H "" /proc/uptime /sys/fs/cgroup/cpu.stat /sys/fs/cgroup/memory.current '
                     '/sys/fs/cgroup/io.stat /proc/[0-9]*/stat /proc/[0-9]*/io 2>/dev/null')
CONTAINER_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$')
IO_FIELDS = ('read_bytes', 'write_bytes', 'rchar', 'wchar')


def parse_container_reading(text):
    """One reading of MACHINE_IO_SCRIPT: {'self': its own pid, 'uptime': seconds, 'cpu_usec', 'memory', 'block': [read,
    write] bytes of the cgroup's block devices, 'procs': {pid: {'ppid', 'start', 'state', 'comm', 'io': [read_bytes,
    write_bytes, rchar, wchar] or None}}}; a counter the container has not is None."""
    out = {'self': None, 'uptime': None, 'cpu_usec': None, 'memory': None, 'block': None, 'procs': {}}
    io = {}
    for line in text.splitlines():
        if line.startswith('@self '):
            out['self'] = line[6:].strip()
            continue
        path, _, value = line.partition(':')
        if path == '/proc/uptime':
            try:
                out['uptime'] = float(value.split()[0])
            except (IndexError, ValueError):
                pass
        elif path == '/sys/fs/cgroup/cpu.stat':
            key, _, number = value.partition(' ')
            if key == 'usage_usec' and number.strip().isdigit():
                out['cpu_usec'] = int(number)
        elif path == '/sys/fs/cgroup/memory.current' and value.strip().isdigit():
            out['memory'] = int(value)
        elif path == '/sys/fs/cgroup/io.stat':
            block = out['block'] or [0, 0]
            for field in value.split()[1:]:
                key, _, number = field.partition('=')
                if number.isdigit() and key in ('rbytes', 'wbytes'):
                    block[0 if key == 'rbytes' else 1] += int(number)
            out['block'] = block
        elif path.startswith('/proc/') and path.count('/') == 3:
            pid, kind = path[6:].split('/')
            if not pid.isdigit():
                continue
            if kind == 'stat':
                comm_end = value.rfind(')')
                fields = value[comm_end + 2:].split()
                if comm_end < 0 or len(fields) < 20:
                    continue
                out['procs'][pid] = {'ppid': fields[1], 'start': fields[19], 'state': fields[0],
                                     'comm': value[value.find('(') + 1:comm_end][:40], 'io': None}
            elif kind == 'io':
                key, _, number = value.partition(':')
                if number.strip().isdigit():
                    io.setdefault(pid, {})[key.strip()] = int(number)
    for pid, rows in io.items():
        if pid in out['procs'] and all(k in rows for k in IO_FIELDS):
            out['procs'][pid]['io'] = [rows[k] for k in IO_FIELDS]
    out['procs'].pop(out['self'], None)        # the reading's own grep
    return out


def container_rates(before, after):
    """The rates between two readings of one container (parse_container_reading), or None when they cannot be compared:
    {'seconds', 'cores', 'memory', 'disk_read_bps', 'disk_write_bps' (the cgroup's block devices), 'storage_read_bps',
    'storage_write_bps', 'file_read_bps', 'file_write_bps' (summed over its processes), 'blocked' (processes waiting on
    I/O, state D), 'top' (the pid that read the most file bytes in the window)}. A process's counters include those of
    the children it waited for: a process seen in both readings counts its growth, a new one all its counters, and a
    child gone since BEFORE whose parent is still there has its bytes at BEFORE taken off the parent's growth (they were
    counted in an earlier window). A process that ended without a parent in the container that waited for it loses its
    bytes since BEFORE."""
    if not before or not after or before.get('uptime') is None or after.get('uptime') is None:
        return None
    seconds = after['uptime'] - before['uptime']
    if seconds <= 0:
        return None
    old, new = before['procs'], after['procs']
    same = {pid for pid, p in new.items() if pid in old and old[pid]['start'] == p['start']}
    growth = {}
    for pid, p in new.items():
        if p['io'] is None:
            continue
        q = old.get(pid) if pid in same else None
        growth[pid] = [max(0, a - b) for a, b in zip(p['io'], q['io'])] if q and q['io'] is not None else list(p['io'])
    for pid, q in old.items():
        if pid in same or q['io'] is None or q['ppid'] not in same or q['ppid'] not in growth:
            continue
        parent = growth[q['ppid']]
        growth[q['ppid']] = [max(0, a - b) for a, b in zip(parent, q['io'])]
    total = [sum(g[i] for g in growth.values()) for i in range(4)]
    out = {'seconds': round(seconds, 3), 'memory': after.get('memory'),
           'storage_read_bps': round(total[0] / seconds), 'storage_write_bps': round(total[1] / seconds),
           'file_read_bps': round(total[2] / seconds), 'file_write_bps': round(total[3] / seconds),
           'blocked': sum(1 for p in new.values() if p['state'] == 'D'),
           'top': max(growth, key=lambda pid: growth[pid][2]) if growth else None}
    cpu_a, cpu_b = before.get('cpu_usec'), after.get('cpu_usec')
    out['cores'] = round(max(0, cpu_b - cpu_a) / 1e6 / seconds, 3) if cpu_a is not None and cpu_b is not None else None
    blk_a, blk_b = before.get('block'), after.get('block')
    if blk_a and blk_b:
        out['disk_read_bps'] = round(max(0, blk_b[0] - blk_a[0]) / seconds)
        out['disk_write_bps'] = round(max(0, blk_b[1] - blk_a[1]) / seconds)
    else:
        out['disk_read_bps'] = out['disk_write_bps'] = None
    return out


class MachineIo:
    """The machine view's read and write rates per container (--machine-io): one reading of each listed container at
    most every EVERY seconds, in a thread of its own so a page's request never waits on it, started only by a page's
    machine.json request; the last KEEP readings of each container are kept for its own strips (machine/NAME.json)."""

    def __init__(self, docker='docker', run=subprocess.run, every=MACHINE_IO_EVERY, keep=MACHINE_IO_KEEP, clock=time.time):
        self.docker, self.run, self.every, self.keep, self.clock = docker, run, every, keep, clock
        self.lock = threading.Lock()
        self.last = {}       # name -> (epoch, reading)
        self.tried = {}      # name -> epoch of the last attempt (a container that gave no reading waits a period too)
        self.rates = {}      # name -> (epoch, rates)
        self.history = {}    # name -> {'kind', 'readings': [[epoch, cores, memory, dr, dw, fr, fw], ...]}
        self.activity = machine_what.Activity()   # when each one last did something (kept past the history's hour)
        self.busy = False
        self.cost = {'reads': 0, 'seconds': 0.0}   # wall seconds the readings took, for the page's note

    def read(self, name):
        """One reading of container NAME, or None (not running, no sh, refused)."""
        if not CONTAINER_NAME.match(name or ''):
            return None
        try:
            out = self.run([self.docker, 'exec', name, 'sh', '-c', MACHINE_IO_SCRIPT], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=MACHINE_IO_TIMEOUT)
        except (OSError, subprocess.SubprocessError):
            return None
        reading = parse_container_reading(out.stdout or '')
        return reading if reading['uptime'] is not None else None

    def round(self, jobs):
        """Read every job (name, kind) whose last reading is older than EVERY; record the rates and the history."""
        try:
            for name, kind in jobs:
                with self.lock:
                    tried = self.tried.get(name)
                    if tried is not None and self.clock() - tried < self.every:
                        continue
                    self.tried[name] = self.clock()
                began = time.monotonic()
                reading = self.read(name)
                with self.lock:
                    self.cost['reads'] += 1
                    self.cost['seconds'] += time.monotonic() - began
                if reading is None:
                    continue
                now = self.clock()
                with self.lock:
                    before = self.last.get(name)
                    self.last[name] = (now, reading)
                    rates = container_rates(before[1], reading) if before else None
                    entry = self.history.setdefault(name, {'kind': kind, 'readings': []})
                    entry['kind'] = kind
                    entry['readings'].append([round(now, 1), rates.get('cores') if rates else None, reading.get('memory')]
                                             + [rates.get(k) if rates else None for k in
                                                ('disk_read_bps', 'disk_write_bps', 'file_read_bps', 'file_write_bps')])
                    del entry['readings'][:-self.keep]
                    self.activity.observe(name, entry['readings'][-1])
                    if rates:
                        self.rates[name] = (now, rates)
        finally:
            with self.lock:
                self.busy = False

    def update(self, doc):
        """Add each job's latest rates to a machine.json DOC and start a reading round when one is due. Containers no
        longer listed are forgotten."""
        jobs = [(j['name'], j['kind']) for j in doc.get('jobs') or []]
        names = {name for name, _ in jobs}
        now = self.clock()
        with self.lock:
            for gone in [n for n in set(self.last) | set(self.tried) | set(self.history) if n not in names]:
                for table in (self.last, self.tried, self.rates, self.history):
                    table.pop(gone, None)
                self.activity.forget(gone)
            due = any(n not in self.tried or now - self.tried[n] >= self.every for n in names)
            start = due and not self.busy
            if start:
                self.busy = True
            for job in doc.get('jobs') or []:
                at, rates = self.rates.get(job['name'], (None, None))
                job['io'] = None if rates is None else dict(
                    {k: rates.get(k) for k in ('disk_read_bps', 'disk_write_bps', 'file_read_bps', 'file_write_bps',
                                               'storage_read_bps', 'storage_write_bps', 'blocked')},
                    age_seconds=round(now - at, 1))
            doc['io'], doc['io_every'] = True, self.every
            doc['io_cost'] = {'reads': self.cost['reads'], 'seconds_per_read':
                              round(self.cost['seconds'] / self.cost['reads'], 3) if self.cost['reads'] else None}
        if start:
            threading.Thread(target=self.round, args=(jobs,), name='machine-io', daemon=True).start()
        return doc

    def job(self, name):
        """{'ok', 'name', 'kind', 'io_every', 'readings'} of one listed container, or None for a name not listed."""
        with self.lock:
            entry = self.history.get(name)
            if entry is None:
                return None
            return {'ok': True, 'name': name, 'kind': entry['kind'], 'io_every': self.every,
                    'readings': [list(row) for row in entry['readings']]}


def recent_results(folder, limit=30):
    """The newest master builder results (aw-result-1), a few fields each."""
    out = []
    try:
        files = [f for f in Path(folder).iterdir() if RESULT_NAME.match(f.name) and f.is_file() and not f.is_symlink()]
    except OSError:
        return out
    for f in sorted(files, key=lambda f: -f.stat().st_mtime)[:limit]:
        try:
            if f.stat().st_size > 2 * 1024 * 1024:
                continue
            d = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get('schema') == 'aw-result-1':
            row = {k: d.get(k) for k in RESULT_FIELDS}
            row['outcome'] = result_outcome(d)
            if row['outcome'] == PERF_ONLY:
                row['perf_failing'] = perf_failing(d)
            numbers = d.get('numbers') if isinstance(d.get('numbers'), dict) else {}
            row['numbers'] = {k: v for k, v in numbers.items() if isinstance(v, (int, float, str)) and len(str(v)) < 80}
            out.append(row)
    return out


STEP_TIMES_MAX = 32 * 1024 * 1024     # the newest part of a step-time ledger that is read (bytes)
STEP_KIND = re.compile(r'^[a-z0-9][a-z0-9._-]{0,99}$')


def _quantile_90(values):
    """The 90th percentile by nearest rank."""
    v = sorted(values)
    return v[max(0, -(-9 * len(v) // 10) - 1)] if v else None


def _median(values):
    v = sorted(values)
    n = len(v)
    return None if not n else (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)


def step_times(path, now=None, runs=20, max_bytes=STEP_TIMES_MAX):
    """A step-time ledger (JSON lines: a "start" and an "end" line per step sharing an "id", or one "step" line with
    both ends) as the Monitor's steps view: {'ok', 'runs': the newest RUNS run names with their steps in order,
    'kinds': count, median, p90 and last duration per kind[variant] of the finished steps, 'open': the steps still
    running with their elapsed time}. Unreadable or torn lines are skipped; only the last MAX_BYTES are read."""
    now = time.time() if now is None else now
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            raw = f.read()
    except OSError:
        return {'ok': False, 'error': 'unreadable'}
    if size > max_bytes:
        raw = raw.split(b'\n', 1)[-1]
    steps, order = {}, []
    for line in raw.split(b'\n'):
        try:
            r = json.loads(line.decode('utf-8'))
        except ValueError:
            continue
        if not isinstance(r, dict) or not isinstance(r.get('id'), str):
            continue
        ev = r.get('ev')
        if ev in ('start', 'step') and r['id'] not in steps:
            if not STEP_KIND.match(str(r.get('kind'))) or not isinstance(r.get('start'), (int, float)):
                continue
            steps[r['id']] = {'id': r['id'], 'kind': r['kind'], 'variant': r.get('variant'),
                              'name': str(r.get('name') or '')[:200], 'parent': r.get('parent'), 'start': r['start'],
                              'end': r.get('end'), 'dur_s': r.get('dur_s'), 'exit': r.get('exit'),
                              'timing': r.get('timing'), 'open': ev == 'start'}
            order.append(r['id'])
        elif ev == 'end' and r['id'] in steps and isinstance(r.get('end'), (int, float)):
            s = steps[r['id']]
            s.update(end=r['end'], dur_s=r.get('dur_s'), exit=r.get('exit'), open=False)
            for k in ('variant',):
                if r.get(k):
                    s[k] = r[k]
    rows = [steps[i] for i in order]
    groups = {}
    for s in rows:
        if not s['open'] and isinstance(s['dur_s'], (int, float)):
            groups.setdefault(s['kind'] + ('[%s]' % s['variant'] if s['variant'] else ''), []).append(s)
    kinds = []
    for key, g in sorted(groups.items()):
        d = [s['dur_s'] for s in g]
        last = max(g, key=lambda s: s['end'] or 0)
        kinds.append({'key': key, 'n': len(d), 'median_s': _median(d), 'p90_s': _quantile_90(d), 'last_s': last['dur_s'],
                      'last_end': last['end']})
    for s in rows:
        if s['open']:
            s['elapsed_s'] = round(max(0.0, now - s['start']), 1)
    by_run = {}
    for s in rows:
        by_run.setdefault(s['name'], []).append(s)
    newest = sorted(by_run, key=lambda n: -max(x['end'] or x['start'] for x in by_run[n]))[:runs]
    out_runs = []
    for n in newest:
        g = sorted(by_run[n], key=lambda s: s['start'])
        out_runs.append({'name': n, 'start': g[0]['start'], 'end': max((s['end'] or 0) for s in g) or None,
                         'running': any(s['open'] for s in g), 'steps': g})
    return {'ok': True, 'runs': out_runs, 'kinds': kinds, 'open': [s for s in rows if s['open']], 'now': now}


BUILD_ETA_RUNS = 6                  # the newest build console logs with a stage plan that get an estimate
BUILD_ETA_LOOK = 16                 # the newest console logs looked at for them
BUILD_ETA_STOPPED_S = 2 * 3600      # a log without its end lines and unwritten this long: the build stopped
BUILD_ETA_MAX = 256 * 1024 * 1024   # a console log larger than this is not read


def _estimate_brief(doc):
    t = doc['total']
    return {'id': doc['id'], 'kind': doc['kind'], 'low_s': t['low_s'], 'mid_s': t['mid_s'], 'high_s': t['high_s'],
            'clock_s': doc['clock_s'], 'plan': doc['plan'], 'critical': doc['critical']}


class BuildEstimates:
    """The build estimates of the newest console logs (tools/build_eta.py, docs/BUILD_ETA.md). Each log is read on
    from where it stopped; the history file is read again when it changes; an answer is computed again only when its
    log or the history moved."""

    def __init__(self, console_dir, history_path):
        self.console_dir, self.history_path = Path(console_dir), Path(history_path)
        self.logs = {}                 # file name -> build_eta.Log
        self.history = (None, None)    # ((mtime_ns, size), document)
        self.memo = {}                 # file name -> (key, row)
        self.lock = threading.Lock()

    def _history(self):
        import build_eta
        st = self.history_path.stat()
        key = (st.st_mtime_ns, st.st_size)
        if self.history[0] != key:
            self.history = (key, build_eta.load_history(self.history_path))
        return self.history

    def _log(self, path, size):
        import build_eta
        log = self.logs.get(path.name)
        if log is None or size < log.offset:
            log = build_eta.Log()
        if size > log.offset:
            log.read_from(path)
        self.logs[path.name] = log
        return log

    def _row(self, name, log, history, mtime, now):
        import build_eta
        state = 'ended' if log.ended() else ('stopped' if now - mtime > BUILD_ETA_STOPPED_S else 'running')
        row = {'run': log.run or name[:-len('.console.log')], 'log': name, 'state': state, 'result': log.result,
               'updated': round(mtime, 1), 'first': _estimate_brief(build_eta.estimate(log, history))}
        if state == 'ended':
            sc = build_eta.score(log, history)
            row['score'] = {'actual_s': sc['actual_s'], 'first': sc['first'], 'at': sc['at']}
        elif state == 'running' and log.clock > 0:
            row['now'] = _estimate_brief(build_eta.estimate(log, history, clock=log.clock))
        return row

    def doc(self, now=None, run=None):
        """{'ok', 'builds': newest first, each {run, log, state (running, ended, stopped), first: the estimate from
        the plan alone, now: the running one with its time left, score: a finished build's check}, 'errors': the
        finished builds' first-estimate errors}."""
        import monitor_read
        now = time.time() if now is None else now
        with self.lock:
            try:
                hkey, history = self._history()
            except (OSError, ValueError):
                return {'ok': False, 'error': 'no build estimate history (%s)' % self.history_path.name}
            try:
                names = [e for e in self.console_dir.iterdir() if monitor_read.CONSOLE_NAME.match(e.name)
                         and (run is None or e.name == run + '.console.log')]
                files = sorted(((e.stat().st_mtime, e.stat().st_size, e) for e in names if e.is_file()),
                               key=lambda x: -x[0])[:BUILD_ETA_LOOK]
            except OSError:
                return {'ok': False, 'error': 'unreadable console logs'}
            rows = []
            for mtime, size, path in files:
                if size > BUILD_ETA_MAX or len(rows) >= BUILD_ETA_RUNS:
                    continue
                try:
                    log = self._log(path, size)
                except OSError:
                    continue
                if not log.has_plan():
                    continue
                key = (log.offset, hkey, log.ended(), now - mtime > BUILD_ETA_STOPPED_S)
                hit = self.memo.get(path.name)
                if hit is None or hit[0] != key:
                    hit = (key, self._row(path.name, log, history, mtime, now))
                    self.memo[path.name] = hit
                row = dict(hit[1])
                if row.get('now') and log.compile_started is not None:
                    elapsed = max(now - log.compile_started, 0.0)
                    row['elapsed_s'] = round(elapsed, 1)
                    row['left'] = {k: round(max(row['now'][k] - elapsed, 0.0), 1) for k in ('low_s', 'mid_s', 'high_s')}
                rows.append(row)
        errors = [{'run': r['run'], 'id': r['first']['id'], 'error_pct': r['score']['first']['error_pct'],
                   'inside': r['score']['first']['inside']} for r in rows if r.get('score')]
        return {'ok': True, 'builds': rows, 'errors': errors, 'now': now,
                'history': {'made': history.get('made'), 'builds': len(history.get('builds') or [])}}


DELIVERED_OUTCOMES = ('passed', PERF_ONLY)       # a build whose stages all passed (the perf guard alone failing still delivers)


def newest_delivered(folder):
    """The newest delivered full build in the master builder results (aw-result-1): {'ok', 'version', 'run', 'finished'}.
    A delivered build is a finished, non-dry-run build of a full image whose outcome is passed (or passed with only the perf
    guard failing). The World Map's status strip judges its tracker data against this version instead of against the clock
    (TOOLKIT-STATUS-STALE-BY-CLOCK-64)."""
    best = None
    for row in recent_results(folder, limit=200) if folder else []:
        if row.get('kind') != 'build' or row.get('dry_run') or row.get('outcome') not in DELIVERED_OUTCOMES:
            continue
        if '_full' not in str(row.get('run_name') or '') or not row.get('version'):
            continue
        key = str(row.get('finished') or '')
        if best is None or key > best[0]:
            best = (key, row)
    if best is None:
        return {'ok': False}
    row = best[1]
    return {'ok': True, 'version': str(row['version']), 'run': row.get('run_name'), 'finished': row.get('finished')}


def file_etag(path):
    """A validator for a file's current version: its size and write time (a weak-enough stamp; the tracker writes a file whole)."""
    st = Path(path).stat()
    return '"%x-%x"' % (st.st_size, st.st_mtime_ns)


def check_bind(address):
    """The listen address: this machine only (127.0.0.1, the default) or one address of this machine chosen on purpose
    (for example its LAN address, to reach the Toolkit from a phone). Every-interface addresses are refused: listening
    beyond this machine is always one named address."""
    import ipaddress
    if address == 'localhost':
        return '127.0.0.1'
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        raise ValueError('--bind takes an IP address of this machine (default 127.0.0.1)')
    if ip.is_unspecified or ip.is_multicast:
        raise ValueError('--bind refuses an every-interface address: name the one address to listen on')
    return str(ip)


MESH_FILE = re.compile(r'^[a-z0-9_][a-z0-9_.+-]{0,200}\.(obj|mtl)$')
MESH_RECORD = '.export.json'


def mesh_exports(folder):
    """The mesh exports in a --mesh-cache folder: one row per .OBJ (from each export record), newest first."""
    rows = []
    try:
        records = [f for f in Path(folder).iterdir() if f.name.endswith(MESH_RECORD) and f.is_file() and not f.is_symlink()]
    except OSError:
        return rows
    for f in sorted(records, key=lambda f: (-f.stat().st_mtime, f.name)):
        try:
            d = json.loads(f.read_text(encoding='utf-8')) if f.stat().st_size < 1024 * 1024 else {}
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or d.get('format') != 'amiwind-mesh-export-1':
            continue
        space = (d.get('profile') or {}).get('space') if isinstance(d.get('profile'), dict) else None
        for r in d.get('files') or []:
            if isinstance(r, dict) and MESH_FILE.match(str(r.get('file', ''))) and '..' not in r['file']:
                rows.append(dict({k: r.get(k) for k in ('source', 'method', 'file', 'faces', 'vertices', 'sha256')},
                                 space=space if isinstance(space, str) else None))
    return rows


class MeshExporter:
    """Exports a mesh into the --mesh-cache folder on request, one at a time, through tools/mesh_export.py: in this
    Python, or in a throwaway container (--mesh-docker IMAGE: no network, read-only root and Data Files, no
    capabilities). The command is fixed when the server starts; a page only names a mesh and methods, both checked."""

    def __init__(self, data_files, cache, image=None, docker='docker', name=None):
        self.data, self.cache, self.image, self.docker, self.name = Path(data_files), Path(cache), image, docker, name
        self.lock = threading.Lock()
        if image is not None and not DOCKER_IMAGE.match(image):
            raise ValueError('--mesh-docker: not a Docker image name')
        if name is not None and not DOCKER_VOLUME.match(name):
            raise ValueError('not a container name')
        if image is not None and any(',' in str(Path(x).resolve()) for x in (ROOT, self.data, self.cache)):
            raise ValueError('--mesh-docker: the repository, Data Files and cache paths must not contain a comma')

    def methods(self):
        import mesh_export
        return list(mesh_export.available_methods())     # what this checkout (also the container's /src) has

    def command(self, mesh, methods):
        return [self.docker, 'run', '--rm', '--pull', 'never', '--network', 'none', '--read-only',
                *(['--name', self.name] if self.name else []),
                '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '1000:1000',
                '--cpus', '2', '--memory', '4g', '-e', 'PYTHONDONTWRITEBYTECODE=1',
                '--mount', 'type=bind,source=%s,target=/src,readonly' % ROOT,
                '--mount', 'type=bind,source=%s,target=/data,readonly' % self.data.resolve(),
                '--mount', 'type=bind,source=%s,target=/out' % self.cache.resolve(),
                '-w', '/src', self.image, 'python3', '-I', '/src/tools/mesh_export.py', mesh,
                '--data-files', '/data', '--methods', ','.join(methods), '--out', '/out']

    def export(self, mesh, methods):
        import mesh_export
        mesh = mesh_export.check_mesh(mesh)
        known = mesh_export.available_methods()
        if not methods or any(m not in known for m in methods) or len(set(methods)) != len(methods):
            raise ValueError('methods: some of ' + ', '.join(known))
        with self.lock:
            record = self.cache / (mesh_export.file_stem(mesh, 'x')[:-2] + MESH_RECORD)
            try:
                old = json.loads(record.read_text(encoding='utf-8'))
                if {r['method'] for r in old.get('files', [])} >= set(methods):
                    return old                                 # exported already: the cache answers
            except (OSError, ValueError, KeyError, TypeError):
                pass
            self.cache.mkdir(parents=True, exist_ok=True)
            if self.image:
                out = subprocess.run(self.command(mesh, methods), capture_output=True, text=True, timeout=600)
                if out.returncode:
                    last = (out.stderr or out.stdout).strip().splitlines()[-1:]
                    if any('FileNotFoundError' in line for line in last):
                        raise FileNotFoundError(mesh)
                    raise RuntimeError(last[0] if last else 'export failed')
                return json.loads(record.read_text(encoding='utf-8'))
            return mesh_export.export_mesh(self.data, mesh, methods, self.cache)


SETTINGS_MAX = 64 * 1024   # the largest settings body or file read


def default_settings():
    """The Toolkit's own settings file: the gallery's location ("gallery", written by tools/gallery_index.py settings),
    the preview schedule ("gallery_posters") and the Live Feed's folder ("live", written by tools/live_feed.py
    settings); --settings changes it. The server only reads it."""
    return Path.home() / '.amiwind-toolkit' / 'settings.json'


def live_settings_command(path=None):
    """The command that sets the Live Feed's folder in the settings file PATH, as the Live Feed page shows it when no
    folder is set (the server never writes the file)."""
    out = 'python3 tools/live_feed.py settings --live /full/path/to/live'
    if path is not None and Path(path) != default_settings():
        out += ' --settings %s' % shlex.quote(str(path))
    return out


def settings_command(path=None):
    """The command that sets the gallery's location in the settings file PATH, as the Gallery page shows it when no
    gallery is set (the server never writes the file: every endpoint is read only)."""
    out = 'python3 tools/gallery_index.py settings --index /full/path/to/index.json --media-root /full/path/to/media'
    if path is not None and Path(path) != default_settings():
        out += ' --settings %s' % shlex.quote(str(path))
    return out


def read_settings(path):
    """The settings file as a dict; {} when there is none or it cannot be read."""
    try:
        p = Path(path)
        if p.stat().st_size > SETTINGS_MAX:
            return {}
        data = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


MACHINE_IDLE_MINUTES = 30   # the machine view's idle limit unless --machine-idle-minutes or the settings file says
_idle_kept = {}            # the settings file's (path, write time, size) -> its machine_idle_minutes, read once per change


def idle_minutes_of(value):
    """VALUE as an idle limit in minutes (a number from 1 to a week), else None."""
    ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    return value if ok and 1 <= value <= machine_what.IDLE_MINUTES_MAX else None


def machine_idle_limit():
    """(minutes, where from) of the machine view's idle limit: --machine-idle-minutes ('option'), else the settings
    file's "machine_idle_minutes" ('settings'), else MACHINE_IDLE_MINUTES ('default'). A services entry's own
    "idle_minutes" still wins for its container (machine_what.add_activity)."""
    if Handler.machine_idle_minutes:
        return Handler.machine_idle_minutes, 'option'
    path = Handler.machine_settings
    if path is not None:
        try:
            st = Path(path).stat()
            key = (str(path), st.st_mtime_ns, st.st_size)
        except OSError:
            key = None
        if key is not None:
            if key not in _idle_kept:
                _idle_kept.clear()
                _idle_kept[key] = idle_minutes_of(read_settings(path).get('machine_idle_minutes'))
            if _idle_kept[key]:
                return _idle_kept[key], 'settings'
    return MACHINE_IDLE_MINUTES, 'default'


def machine_branch_tickets(branch):
    """The ids of the work items (--tracker-todo, the Dev Tracker's own reading of the file) whose "branch" is BRANCH:
    the tickets of a gate that gates that branch."""
    todo = Handler.tracker_todo
    return machine_what.todo_branch_tickets(todo.read()[2])(branch) if todo is not None else []


def posters_setting(settings, every=None, jobs=None):
    """(seconds between preview rounds, previews made at once) from the command line, else the settings file's
    "gallery_posters" ({"every": S, "jobs": N}, or false for off), else the defaults (Handler.POSTERS_EVERY, None =
    half the cores). Seconds 0 = the server makes no previews."""
    kept = settings.get('gallery_posters') if isinstance(settings, dict) else None
    if kept is False:
        kept = {'every': 0}
    kept = kept if isinstance(kept, dict) else {}
    if every is None:
        every = kept.get('every', Handler.POSTERS_EVERY)
    if jobs is None:
        jobs = kept.get('jobs')
    try:
        every = max(0.0, float(every))
    except (TypeError, ValueError):
        every = Handler.POSTERS_EVERY
    try:
        jobs = max(1, int(jobs)) if jobs is not None else None
    except (TypeError, ValueError):
        jobs = None
    return every, jobs


def gallery_choice(index, media):
    """(a monitor_read.Gallery, its GalleryFiles or None) for an index FILE and media folder values (DIR, NAME=DIR), or
    monitor_read.Refused saying what is wrong: full paths only, the index a .json file (it may not exist yet: a new
    gallery) in an existing folder, every media folder existing."""
    import monitor_read
    text = str(index or '').strip()
    if not text:
        raise monitor_read.Refused('the gallery index file is missing')
    p = Path(text).expanduser()
    if not p.is_absolute():
        raise monitor_read.Refused('the gallery index is a full path: %s' % text)
    if p.suffix.lower() != '.json':
        raise monitor_read.Refused('the gallery index is a .json file: %s' % text)
    if p.exists() and not p.is_file():
        raise monitor_read.Refused('the gallery index is not a file: %s' % text)
    if not p.parent.is_dir():
        raise monitor_read.Refused('the gallery index\'s folder does not exist: %s' % p.parent)
    main, named = monitor_read.media_roots([str(m).strip() for m in media or []])
    for folder in [main] + list(named.values()):
        if folder and not (Path(folder).expanduser().is_absolute() and Path(folder).expanduser().is_dir()):
            raise monitor_read.Refused('the media folder is not an existing folder given by its full path: %s' % folder)
    main = str(Path(main).expanduser()) if main else None
    named = {name: str(Path(path).expanduser()) for name, path in named.items()}
    g = monitor_read.Gallery(p, main, named)
    return g, (GalleryFiles(main, named) if main else None)


class GalleryFiles:
    """The stills and clips under --gallery-media, scanned again every EVERY seconds on a thread of its own (a folder is
    listed again only when it changed: tools/monitor_read.py MediaScan), so a page never waits for a scan; 'generation'
    grows whenever the list changes, and the page's stamp carries it."""
    EVERY = 20.0

    def __init__(self, root, named=None):
        import monitor_read
        self.scan = monitor_read.MediaScan(root)
        # the named folders (--gallery-media NAME=DIR) are scanned too: the entries' files are looked up in this scan, never
        # one stat per entry when the page asks (TOOLKIT-PROGRESS-GALLERY-73: 12,000 entries took 105 s that way)
        self.named = {name: monitor_read.MediaScan(path) for name, path in (named or {}).items()}
        self.files, self.generation, self.scanned_at, self.lock = None, 0, None, threading.Lock()
        self._sizes = None
        self.stopped = False   # set when another gallery is served instead (Handler.use_gallery): the loop ends

    def once(self):
        files = sorted(self.scan.files())
        sizes = {rel: (size, mtime) for rel, size, mtime in files}
        for name, scan in self.named.items():
            sizes.update(('@%s/%s' % (name, rel), (size, mtime)) for rel, size, mtime in scan.files())
        with self.lock:
            if files != self.files or sizes != self._sizes:
                self.files, self._sizes = files, sizes
                self.generation += 1
            self.scanned_at = time.time()
        return files

    def sizes(self):
        """{media path: (bytes, time)} of every still and clip in every folder, or None before the first scan ends."""
        with self.lock:
            return self._sizes

    def loop(self):
        while not self.stopped:
            try:
                self.once()
            except Exception as exc:  # noqa: BLE001 - a scan failure never stops the Toolkit
                print('Gallery scan failed: %s' % exc, flush=True)
            time.sleep(self.EVERY)

    def current(self):
        with self.lock:
            return self.files, self.generation, self.scanned_at


def byte_range(header, size):
    """(start, end) inclusive of a single 'bytes=' Range header for a file of SIZE bytes, None for no range or one this
    server does not take (several ranges), or 'unsatisfiable'."""
    m = re.fullmatch(r'\s*bytes\s*=\s*(\d*)\s*-\s*(\d*)\s*', header or '')
    if not m or (m.group(1) == '' and m.group(2) == ''):
        return None
    if m.group(1) == '':
        length = int(m.group(2))
        if length == 0 or size == 0:
            return 'unsatisfiable'
        return max(0, size - length), size - 1
    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) else size - 1
    if start >= size or end < start:
        return 'unsatisfiable'
    return start, min(end, size - 1)


def content_disposition(name):
    """An attachment header for a file NAME: a plain ASCII fallback (quotes and backslashes taken out) and the exact
    name, UTF-8 and percent-encoded (RFC 6266 / 5987), so a name with spaces or other letters saves as it is."""
    from urllib.parse import quote
    plain = ''.join(c if 32 <= ord(c) < 127 and c not in '"\\' else '_' for c in name) or 'file'
    return 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (plain, quote(name, safe=''))


def int_param(query, name, default, lo, hi):
    """An integer query parameter (digits and an optional minus only), clamped to [lo, hi]."""
    from urllib.parse import parse_qs
    values = parse_qs(query).get(name)
    if not values:
        return default
    v = values[0]
    if not re.fullmatch(r'-?[0-9]{1,15}', v):
        raise ValueError('bad ' + name)
    return max(lo, min(hi, int(v)))


# THE FACES PAGE (amiwind-toolkit/faces.html, tools/face_gallery.py; NPC-FACE-GALLERY-RANKED-73): a set's stills and
# records read only; its rankings.json written by the page's POST
FACES_MEDIA = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}
FACES_POST_MAX = 1 << 20      # one character's rank, note and marks: a pen mark of 4,000 points is about 60 KB
LOOPBACK_NAMES = ('127.0.0.1', 'localhost', '::1')


def page_write_refusal(headers, bound, length, what='a ranking', most=FACES_POST_MAX):
    """(status, reason) when a page's POST (WHAT: a ranking of the Faces page, a start or a stop of the Playtest page, at
    most MOST bytes) is not taken, else None. A page of another site can send a POST to this
    machine (a form, or a fetch with a plain content type) and a renamed address can point at it, so: the body must be
    JSON (another site's page cannot send that type without asking first, and this server never says yes), the Host
    must be this server's own address (127.0.0.1, localhost, ::1 or the --bind address), and an Origin or Sec-Fetch-Site,
    when the browser sends them, this server itself."""
    ctype = (headers.get('Content-Type') or '').split(';')[0].strip().lower()
    if ctype != 'application/json':
        return 415, '%s is sent as application/json' % what
    host = headers.get('Host') or ''
    try:
        name = urlsplit('//' + host).hostname
    except ValueError:
        name = None
    if not name or name not in LOOPBACK_NAMES + ((bound,) if bound else ()):
        return 403, 'not addressed to this server by its own address'
    origin = headers.get('Origin')
    if origin is not None and origin != 'http://' + host:
        return 403, 'sent by a page of another site'
    site = headers.get('Sec-Fetch-Site')
    if site and site not in ('same-origin', 'none'):
        return 403, 'sent by a page of another site'
    if length is None or length <= 0 or length > most:
        return 413, '%s is 1 to %d bytes' % (what, most)
    return None


def upload_refusal(headers, bound, length):
    """(status, reason) when an attachment POST of the Dev Tracker's notes (/tracker/notes/upload) is not taken, else
    None: application/octet-stream (another site's page cannot send that type without asking first, and this server
    never says yes), addressed to this server by its own address, from a page of this server when a browser says where
    it comes from, with its length, at most tracker_notes.UPLOAD_MAX bytes."""
    ctype = (headers.get('Content-Type') or '').split(';')[0].strip().lower()
    if ctype != 'application/octet-stream':
        return 415, 'an attachment is sent as application/octet-stream'
    host = headers.get('Host') or ''
    try:
        name = urlsplit('//' + host).hostname
    except ValueError:
        name = None
    if not name or name not in LOOPBACK_NAMES + ((bound,) if bound else ()):
        return 403, 'not addressed to this server by its own address'
    origin = headers.get('Origin')
    if origin is not None and origin != 'http://' + host:
        return 403, 'sent by a page of another site'
    site = headers.get('Sec-Fetch-Site')
    if site and site not in ('same-origin', 'none'):
        return 403, 'sent by a page of another site'
    if length is None or length <= 0 or length > tracker_notes.UPLOAD_MAX:
        return 413, 'an attachment is 1 byte to %d MB' % (tracker_notes.UPLOAD_MAX >> 20)
    return None


LIVE_FEED_TYPE = 'video/webm'
LIVE_FEED_IDLE_S = 30.0       # a feed that sends nothing for this long is ended
LIVE_RELAY_FRESH_S = 10.0     # a relay that asked for what is wanted within this many seconds is shown as there


def live_feed_refusal(headers, bound):
    """(status, reason) when a POST of a session's stream (a relay's, /live/feed/SESSION) is not taken, else None. Only a
    program on this machine sends one, never a page: the body is video/webm (a page of another site cannot send that type
    without asking first, and this server never says yes), the Host is this server's own address (127.0.0.1, localhost,
    ::1 or the --bind address), a browser's Origin or Sec-Fetch-Site headers are refused (a page never feeds), and the body
    comes chunked or with its length."""
    ctype = (headers.get('Content-Type') or '').split(';')[0].strip().lower()
    if ctype != LIVE_FEED_TYPE:
        return 415, 'a stream is sent as %s' % LIVE_FEED_TYPE
    host = headers.get('Host') or ''
    try:
        name = urlsplit('//' + host).hostname
    except ValueError:
        name = None
    if not name or name not in LOOPBACK_NAMES + ((bound,) if bound else ()):
        return 403, 'not addressed to this server by its own address'
    if headers.get('Origin') is not None or headers.get('Sec-Fetch-Site'):
        return 403, 'a page does not send streams'
    chunked = 'chunked' in (headers.get('Transfer-Encoding') or '').lower()
    if not chunked and not (headers.get('Content-Length') or '').strip().isdigit():
        return 411, 'the stream comes chunked (Transfer-Encoding: chunked) or with its length'
    return None


def read_body_parts(rfile, headers, most=1 << 20):
    """The pieces of a request body as they come: a chunked body chunk by chunk (each at most MOST bytes; a larger chunk
    comes in pieces), else Content-Length bytes in pieces of at most MOST. ValueError on a broken chunk."""
    if 'chunked' in (headers.get('Transfer-Encoding') or '').lower():
        while True:
            line = rfile.readline(1024)
            if not line:
                return
            try:
                size = int(line.split(b';')[0].strip() or b'x', 16)
            except ValueError:
                raise ValueError('a broken chunk size')
            if size < 0:
                raise ValueError('a broken chunk size')
            if size == 0:
                while rfile.readline(1024) not in (b'\r\n', b'\n', b''):      # the trailer, read and dropped
                    pass
                return
            while size:
                data = rfile.read(min(size, most))
                if not data:
                    return
                size -= len(data)
                yield data
            rfile.readline(8)                                                   # the chunk's line end
    left = int(headers.get('Content-Length') or 0)
    while left > 0:
        data = rfile.read1(min(left, most)) if hasattr(rfile, 'read1') else rfile.read(min(left, most))
        if not data:
            return
        left -= len(data)
        yield data


def faces_references(folder):
    """{record id: file name} of the reference stills in FOLDER, each named by its record id (casefolded; an id's
    spaces may be written as _): fargoth.png, dralcea_arethi.png."""
    out = {}
    if folder and Path(folder).is_dir():
        for f in sorted(Path(folder).iterdir()):
            if f.suffix.lower() in FACES_MEDIA and not f.is_symlink() and f.is_file():
                stem = f.stem.casefold()
                out.setdefault(stem, f.name)
                out.setdefault(stem.replace('_', ' '), f.name)
    return out


class Handler(SimpleHTTPRequestHandler):
    reference = None   # the project's reference progress file, or None
    data_dir = None
    maps_dir = None
    metrics = None   # the Map metrics layer as JSON bytes, or None
    progress_dir = None   # the CHIM Progress Tracker folder (files are read on every request), or None
    builds = None   # the Monitor's build source (LocalBuilds or CommandBuilds, cached), or None
    results_dir = None   # master builder results for the Monitor, or None
    console_dir = None   # master builder console logs for the Monitor, or None
    step_times = None   # a step-time ledger for the Monitor's steps view (--step-times), or None
    build_eta = None    # the build estimates (--build-eta-history with --console-logs): a BuildEstimates, or None
    machine_docker = None   # the docker executable for the Monitor's machine view (--machine-jobs), or None
    machine_cache = (0.0, None)
    machine_io = None   # MachineIo: read and write per container in the machine view (--machine-io), or None
    machine_cpu = None   # MachineCpu: the CPU percent of everything the server's system sees (set with --machine-jobs)
    machine_hwinfo = None   # --machine-hwinfo FILE: a HWiNFO sensor log whose newest Total CPU Usage joins the view
    machine_what = None   # machine_what.Describer: what each listed container does (set with --machine-jobs), or None
    machine_idle_minutes = None   # --machine-idle-minutes M: the machine view's idle limit, or None (settings, default)
    machine_settings = None   # the settings file whose "machine_idle_minutes" is read (--settings FILE or the default)
    mesh_cache = None   # Mesh Compare: the folder of mesh exports, or None
    mesh_exporter = None   # Mesh Compare: a MeshExporter when --mesh-data-files is given, or None
    chim_worlds = {}   # --chim-world NAME=DIR: CHIM world folders served read-only at /chim-world/NAME/
    builds_dir = None   # --builds DIR (a local folder of runs): their CHIM inclusion entries join the served ledger
    follow_record = None   # --follow RECORD: the published working-version record whose head is served, or None
    stamp_cache = (0.0, None)
    served_build = None   # --served-build DIR: a delivered build's outputs (a copy, or a folder of copies), or None
    served_cache = (0.0, None)
    gallery = None   # --gallery INDEX: the progress gallery's reader (tools/monitor_read.py Gallery), or None
    gallery_files = None   # --gallery-media DIR: its media folder's scan (GalleryFiles), or None
    gallery_days = 3.0   # --gallery-days: how far back a still or clip without an entry is listed as unindexed
    gallery_fixed = False   # True when --gallery was given: the settings file's gallery is not read
    gallery_settings = None   # without --gallery: the settings file whose "gallery" is served (--settings FILE), or None
    settings_seen = None   # the settings file's (write time, size) when its gallery was last read, or None
    settings_looked = None   # when the settings file was last looked at (time.monotonic()), or None
    settings_error = None   # why the settings file's gallery is not served, or None
    settings_lock = threading.Lock()
    faces_dir = None   # --faces SET: the Faces page's set (faces.json, its stills, rankings.json), or None
    faces_reference = None   # --faces-reference DIR: reference stills named by record id, or None
    faces_who = 'reviewer'   # --faces-who: who the saved ranks and marks are recorded as
    faces_lock = threading.Lock()
    live_dir = None   # the Live Feed's folder (--live DIR, or the settings file's "live" folder), or None
    live_fixed = False   # True when --live was given: the settings file's folder is not read
    live_settings = None   # without --live: the settings file whose "live" folder is shown, or None
    live_keep_hours = live_feed.KEEP_HOURS   # --live-keep-hours
    live_looked = None   # when the settings file was last looked at for the live folder (time.monotonic()), or None
    live_seen = None   # the settings file's (write time, size) when its live folder was last read, or None
    live_error = None   # why the settings file's live folder is not shown, or None
    live_lock = threading.Lock()
    live_cache = (None, 0.0, None)   # (folder, when made (time.monotonic()), the listing): one listing per LIVE_CACHE_S
    LIVE_CACHE_S = 1.0
    live_video = live_feed.VideoHub()   # the players and the relay's streams, in memory (/live/video, /live/feed)
    live_relay_seen = None   # when a relay last asked /live/wanted.json (time.time()), or None
    playtest_dir = None   # --playtest DIR: the folder the Playtest page and a starter share, or None
    playtest_lock = threading.Lock()   # one start or stop at a time: two pages never both get a run
    tracker_bugs = None   # the Dev Tracker's bug rows (dev_tracker.BugTable of --tracker-register DIR or docs/bugs)
    tracker_todo = None   # --tracker-todo FILE: the Dev Tracker's work items (dev_tracker.TodoFile), or None
    tracker_notes = None  # --maintainer-dir DIR: the maintainer's notes folder, or None (the Dev Tracker is read only)
    tracker_store = None  # its tracker_notes.NoteStore, and who may read and write it (tracker_notes.Access)
    tracker_access = None
    tracker_token = None  # the token every write of the notes carries (X-Tracker-Token), made at start, given to a
                          # page of this server that may write (state.json): another site's page cannot read it
    tracker_stale = None  # the stalemate review's file (dev_tracker.StalemateFile): --stalemate-file FILE, or stale_file()
    tracker_stale_lock = threading.Lock()   # one run request at a time: its check and its write under this lock
    tracker_lock = threading.Lock()
    tracker_media_cache = (None, {})   # (the gallery list's ETag, {entry id: its slim rows, newest first})
    tracker_media_lock = threading.Lock()
    TRACKER_MEDIA_SHOWN = 24           # the stills and clips an entry's panel shows; the gallery's page has them all
    map_service = None   # the Map page's routes (map_serve.MapService), made in main(); a plain one answers otherwise
    now_extra = None   # --now-extra FILE: lines of the operator's own for the header's NOW RUNNING panel, or None
    now_board = None   # the /api/now document's maker (toolkit_now.NowBoard), made on the first ask from the options
    now_lock = threading.Lock()

    @staticmethod
    def now_board_made():
        """The header's /api/now maker over this server's own sources (made once, on the first ask)."""
        with Handler.now_lock:
            if Handler.now_board is None:
                def live():
                    folder = Handler.live_folder()
                    return Handler.live_list(folder) if folder is not None else None

                def playtest():
                    folder = Handler.playtest_dir
                    return playtest_folder.status(folder, Handler.live_folder()) if folder is not None else None

                def version():
                    # the version the pages show (tools/toolkit_stamp.py): the followed record's working_version, else
                    # this checkout's VERSION; a build run of an older release line is never shown as building
                    import toolkit_stamp
                    record = toolkit_stamp.read_record(Handler.follow_record) if Handler.follow_record else None
                    if record and record.get('version'):
                        return record['version']
                    try:
                        return (ROOT / 'VERSION').read_text(encoding='utf-8').strip() or None
                    except OSError:
                        return None
                Handler.now_board = toolkit_now.NowBoard(
                    builds=Handler.builds, estimates=Handler.build_eta, docker=Handler.machine_docker,
                    steps=Handler.step_times, live=live, playtest=playtest if Handler.playtest_dir is not None else None,
                    extra=Handler.now_extra, version=version)
            return Handler.now_board

    def now_view(self):
        """GET /api/now (the header's NOW RUNNING panel and its activity dots): toolkit_now's document, with the count of
        the maintainer's notes not yet answered added for a browser that may read the notes."""
        board = Handler.now_board_made()
        doc = dict(board.doc())
        store = Handler.tracker_store
        if store is None:
            doc['notes'] = {'there': False, 'shown': False, 'awaiting': 0}
        else:
            may = self.tracker_may()[0] if Handler.tracker_access is not None else False
            try:
                awaiting = board.notes(store) if may else 0
            except Exception:  # noqa: BLE001 - the notes failing never fails the answer
                awaiting, doc['errors'] = 0, dict(doc.get('errors') or {}, notes='the notes cannot be read')
            doc['notes'] = {'there': True, 'shown': bool(may), 'awaiting': awaiting, 'link': 'tracker.html'}
        return self.send_json(doc)

    @staticmethod
    def tracker_table():
        """The bug rows' table: the one main() made, else the repository register's, made on the first ask."""
        with Handler.tracker_lock:
            if Handler.tracker_bugs is None:
                Handler.tracker_bugs = dev_tracker.BugTable(None)
            return Handler.tracker_bugs

    @staticmethod
    def use_gallery(g, files):
        """Serve the gallery G (and the scan FILES of its media folders) from now on; the list is made again and the
        scan of the gallery served before stops."""
        with Handler.gallery_lock:
            old = Handler.gallery_files
            Handler.gallery, Handler.gallery_files, Handler.gallery_cache = g, files, (None, None)
        if old is not None and old is not files:
            old.stopped = True
        if files is not None:
            threading.Thread(target=files.loop, name='toolkit-gallery-scan', daemon=True).start()

    @staticmethod
    def follow_settings():
        """Without --gallery: serve the gallery the settings file names. The file is looked at again at most every two
        seconds and read again only when it changed, so a gallery set while the server runs is served without a restart.
        The server only reads it: tools/gallery_index.py settings writes it (tools/gallery_intake.py write_settings). A
        gallery that fails its checks is not served and its reason is shown; one removed from the file is no longer
        served."""
        if Handler.gallery_fixed or Handler.gallery_settings is None:
            return
        with Handler.settings_lock:
            now = time.monotonic()
            if Handler.settings_looked is not None and now - Handler.settings_looked < 2.0:
                return
            Handler.settings_looked = now
            try:
                st = Path(Handler.gallery_settings).stat()
                seen = (st.st_mtime_ns, st.st_size)
            except OSError:
                seen = None
            if seen == Handler.settings_seen:
                return
            Handler.settings_seen = seen
            chosen = read_settings(Handler.gallery_settings).get('gallery') if seen else None
            if not isinstance(chosen, dict):
                Handler.settings_error = None
                if Handler.gallery is not None:
                    Handler.use_gallery(None, None)
                return
            import monitor_read
            try:
                g, files = gallery_choice(chosen.get('index'), chosen.get('media') or [])
            except monitor_read.Refused as e:
                Handler.settings_error = str(e)
                print('Gallery from %s not opened: %s' % (Handler.gallery_settings, e), flush=True)
                if Handler.gallery is not None:
                    Handler.use_gallery(None, None)
                return
            Handler.settings_error = None
            Handler.use_gallery(g, files)

    def build_root(self):
        """The served build's current folder (--served-build), looked up again at most every two seconds, so a copy
        dropped in while the server runs is served without a restart; None when there is none."""
        if not Handler.served_build:
            return None
        now = time.monotonic()
        at, root = Handler.served_cache
        if now - at > 2.0:
            root = served_build_root(Handler.served_build)
            Handler.served_cache = (now, root)
        return root

    cell_cache = (None, None)       # (served copy and its marker's write time, the cell table): made once per copy
    cell_lock = threading.Lock()

    def cell_maps(self, root):
        """{'cells': served_cell_maps, 'rooms': served_rooms} of the served copy, made once per copy (a new copy has a new
        SERVED-BUILD.json); a few seconds on a whole island (every map's head is read once for both), so pages asking at
        once wait for the one table."""
        try:
            key = (str(root), (Path(root) / SERVED_MARK).stat().st_mtime_ns)
        except OSError:
            key = (str(root), None)
        with Handler.cell_lock:
            if Handler.cell_cache[0] != key:
                label, heads = served_build_info(root)['label'], served_map_heads(root)
                Handler.cell_cache = (key, {
                    'cells': {'ok': True, 'format': 'aw-toolkit-cell-maps-1', 'label': label, 'cells': served_cell_maps(root, heads)},
                    'rooms': {'ok': True, 'format': 'aw-toolkit-rooms-1', 'label': label, 'base': '/chim-world/build/',
                              'rooms': served_rooms(root, heads)}})
            return Handler.cell_cache[1]

    faces_cache = (None, None)

    def room_faces(self, root):
        """served_room_faces of the served copy, made once per copy."""
        try:
            key = (str(root), (Path(root) / SERVED_MARK).stat().st_mtime_ns)
        except OSError:
            key = (str(root), None)
        with Handler.cell_lock:
            if Handler.faces_cache[0] != key:
                Handler.faces_cache = (key, {'ok': True, 'format': 'aw-toolkit-room-faces-1', 'label': served_build_info(root)['label'],
                                             'rooms': served_room_faces(root)})
            return Handler.faces_cache[1]

    def maps_folder(self):
        """The folder maps are served from: --maps, else the served build's maps/."""
        if self.maps_dir:
            return self.maps_dir
        root = self.build_root()
        return root / 'maps' if root and (root / 'maps').is_dir() else None

    def worlds(self):
        """The served CHIM world folders: --chim-world NAME=DIR, plus the served build as NAME build."""
        worlds = dict(self.chim_worlds)
        root = self.build_root()
        if root:
            worlds['build'] = root.resolve()
        return worlds

    def log_message(self, fmt, *args):  # quiet: one line per request is noise here
        pass

    def send_bytes(self, body, ctype):
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    gz_cache = {}          # path -> (etag, gzip bytes): the compressed file of its current version, made once
    gz_lock = threading.Lock()

    def send_validated(self, path, ctype):
        """A tracker data file that can be big (cell-progress.json is over 100 MB): an ETag from its size and write time, a 304
        for a browser that already has this version, and gzip when the browser accepts it, compressed once per file version and
        kept (TOOLKIT-PROGRESS-FILE-REFETCHED-64: the page used to fetch and parse it again every 10 s)."""
        etag = file_etag(path)
        sent = [t.strip() for t in (self.headers.get('If-None-Match') or '').split(',')]
        if etag in sent or '*' in sent:
            self.send_response(304)
            self.send_header('ETag', etag)
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            return
        gzip_ok = 'gzip' in (self.headers.get('Accept-Encoding') or '')
        if gzip_ok:
            import gzip
            with Handler.gz_lock:
                have = Handler.gz_cache.get(str(path))
                if not have or have[0] != etag:
                    have = (etag, gzip.compress(path.read_bytes(), compresslevel=5))
                    Handler.gz_cache[str(path)] = have
            body = have[1]
        else:
            body = path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('ETag', etag)
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Vary', 'Accept-Encoding')
        if gzip_ok:
            self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        self.wfile.write(body)

    def send_nothing(self):
        self.send_response(204)
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

    def send_file(self, path):
        if not path.is_file():
            return self.send_error(404)
        self.send_bytes(path.read_bytes(), mimetypes.guess_type(path.name)[0] or 'application/octet-stream')

    def current_stamp(self):
        """The version stamp (tools/toolkit_stamp.py), recomputed at most every two seconds."""
        import toolkit_stamp
        now = time.monotonic()
        at, doc = Handler.stamp_cache
        if doc is None or now - at > 2.0:
            doc = toolkit_stamp.make_stamp(ROOT, Handler.follow_record, Handler.progress_dir)
            Handler.stamp_cache = (now, doc)
        return doc

    def send_toolkit_file(self, rel):
        """A Toolkit page or script: from the checkout, or in follow mode from the commit the published record names
        (git show, read only), so the page that is served is always the newest published line."""
        if Handler.follow_record:
            import toolkit_stamp
            commit = self.current_stamp().get('followed_commit')
            if commit:
                raw = toolkit_stamp.file_at(ROOT, commit, rel)
                if raw is None:
                    return self.send_error(404)
                return self.send_bytes(raw, mimetypes.guess_type(rel)[0] or 'application/octet-stream')
        return self.send_file(ROOT / rel)

    def send_inclusion(self, name):
        """The CHIM inclusion ledger the page reads: the build's own copy (--build, this build on top) or the repository's,
        plus the newest local runs' entries (--builds); tools/chim_inclusion.py served_ledger."""
        import chim_inclusion
        doc = chim_inclusion.served_ledger(self.progress_dir, self.builds_dir)
        if name.endswith('.js'):
            return self.send_bytes(chim_inclusion.script_text(doc).encode('utf-8'), 'text/javascript')
        return self.send_bytes(chim_inclusion.ledger_text(doc).encode('utf-8'), 'application/json')

    def send_json(self, doc, status=200):
        body = json.dumps(doc, separators=(',', ':')).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def monitor(self, parts, query):
        """The Monitor's read-only endpoints (GET only): /monitor/config.json, runs.json, results.json,
        run/<run>/{progress,state,timeline,files,failure}.json, run/<run>/FAILURE.md (a failed run's failure details as
        text), run/<run>/log/<name>?offset=&max=, run/<run>/trace/<name>?offset=&max= (a stage's read/write trace),
        run/<run>/sections/<NN-stage>.json (a stage's sections), console/<run>?offset=&max=, steps.json (the step-time
        ledger's runs, kinds and running steps, with --step-times), build-eta.json?run= (the newest builds' estimates
        and the finished ones' checks, with --build-eta-history)."""
        import monitor_read
        try:
            offset = int_param(query, 'offset', -1, -(1 << 62), 1 << 62)
            most = int_param(query, 'max', monitor_read.MAX_READ, 1, monitor_read.MAX_READ)
        except ValueError:
            return self.send_json({'ok': False, 'error': 'bad query'}, 400)
        if parts == ['config.json']:
            return self.send_json({'ok': True, 'builds': self.builds is not None, 'results': self.results_dir is not None,
                                   'console': self.console_dir is not None, 'machine': self.machine_docker is not None,
                                   'steps': self.step_times is not None, 'build_eta': self.build_eta is not None})
        if parts == ['steps.json']:
            if self.step_times is None:
                return self.send_json({'ok': False, 'error': 'no step times (start the server with --step-times FILE)'}, 404)
            doc = step_times(self.step_times)
            if doc.get('ok') and self.build_eta is not None:
                builds = self.build_eta.doc()
                doc['builds'] = builds.get('builds') if builds.get('ok') else None
                doc['build_errors'] = builds.get('errors') if builds.get('ok') else None
            return self.send_json(doc, 200 if doc.get('ok') else 404)
        if parts == ['build-eta.json']:
            if self.build_eta is None:
                return self.send_json({'ok': False, 'error': 'no build estimates (start the server with --console-logs '
                                                             'and --build-eta-history FILE)'}, 404)
            from urllib.parse import parse_qs
            run = (parse_qs(query).get('run') or [None])[0]
            if run is not None:
                try:
                    monitor_read.check_name(run, what='run')
                except monitor_read.Refused as e:
                    return self.send_json({'ok': False, 'error': str(e)}, 400)
            doc = self.build_eta.doc(run=run)
            return self.send_json(doc, 200 if doc.get('ok') else 404)
        if parts == ['machine.json']:
            if self.machine_docker is None:
                return self.send_json({'ok': False, 'error': 'no machine view (start the server with --machine-jobs)'}, 404)
            at, doc = type(self).machine_cache
            if doc is None or time.time() - at > MACHINE_TTL:
                doc = machine_jobs(self.machine_docker)
                if doc.get('ok'):
                    # one more reading of counters the system already keeps; the same refresh as the docker call
                    if self.machine_cpu is not None:
                        doc['vm_cpu_percent'] = self.machine_cpu.percent()
                    if self.machine_hwinfo is not None:
                        doc['hwinfo'] = hwinfo_cpu(self.machine_hwinfo)
                    # what each container does (CONTAINER-DESCRIPTION-IN-TOOLKIT-77): its record, labels, services
                    # entry or name; one `docker ps` in the same refresh, so cached with the rest
                    if self.machine_what is not None:
                        self.machine_what.add(doc)
                        self.machine_ticket_kinds(doc)
                type(self).machine_cache = (time.time(), doc)
            if self.machine_io is not None and doc.get('ok'):
                doc = self.machine_io.update(json.loads(json.dumps(doc)))
                # how long since each container last did something, from the same readings; past its limit = idle
                # (CONTAINER-DESCRIPTION-IN-TOOLKIT-77)
                machine_what.add_activity(doc, self.machine_io.activity, self.machine_io.clock(), *machine_idle_limit())
            return self.send_json(doc)
        if len(parts) == 2 and parts[0] == 'machine' and parts[1].endswith('.json'):
            # one listed container's readings for its own strips (--machine-io); a name the view does not list is refused
            name = parts[1][:-5]
            job = self.machine_io.job(name) if self.machine_io is not None and CONTAINER_NAME.match(name) else None
            if job is None:
                return self.send_json({'ok': False, 'error': 'no readings of that job (the machine view lists it and '
                                       'the server runs with --machine-io)'}, 404)
            return self.send_json(job)
        if parts == ['results.json']:
            return self.send_json({'ok': True, 'results': recent_results(self.results_dir) if self.results_dir else []})
        if len(parts) == 2 and parts[0] == 'console':
            if not self.console_dir:
                return self.send_json({'ok': False, 'error': 'no console logs (start the server with --console-logs)'}, 404)
            try:
                monitor_read.check_name(parts[1], what='run')
                return self.send_json(dict(monitor_read.tail_file(self.console_dir, parts[1] + '.console.log', offset, most),
                                           ok=True))
            except (monitor_read.Refused, OSError) as e:
                return self.send_json({'ok': False, 'error': str(e) if isinstance(e, monitor_read.Refused) else 'unreadable'}, 404)
        if self.builds is None:
            return self.send_json({'ok': False, 'error': 'no build source (start the server with --builds or --builds-command)'}, 404)
        request = None
        if parts == ['runs.json']:
            request = {'op': 'runs'}
        elif len(parts) == 3 and parts[0] == 'run' and parts[2] in ('progress.json', 'state.json', 'timeline.json', 'files.json',
                                                                    'failure.json'):
            request = {'op': parts[2][:-5], 'run': parts[1]}
        elif len(parts) == 3 and parts[0] == 'run' and parts[2] == 'FAILURE.md':
            # a failed run's failure details (tools/build_failure.py), shown as text in a page of its own
            request = {'op': 'failure', 'run': parts[1], 'as_text': True}
        elif len(parts) == 4 and parts[0] == 'run' and parts[2] == 'sections' and parts[3].endswith('.json'):
            request = {'op': 'sections', 'run': parts[1], 'stage': parts[3][:-5]}
        elif len(parts) == 4 and parts[0] == 'run' and parts[2] in ('log', 'trace'):
            request = {'op': parts[2], 'run': parts[1], 'name': parts[3], 'offset': offset, 'max': most}
        if request is None:
            return self.send_json({'ok': False, 'error': 'unknown'}, 404)
        # names are checked here as well as by the reader, so nothing unchecked reaches a build source
        try:
            if 'stage' in request:
                monitor_read.check_name(request['stage'], monitor_read.STAGE_NAME, 'stage')
            for k in ('run', 'name'):
                if k in request:
                    monitor_read.check_name(request[k], monitor_read.NAME if k == 'run' else
                                            monitor_read.TRACE_NAME if request['op'] == 'trace' else monitor_read.LOG_NAME, k)
        except monitor_read.Refused as e:
            return self.send_json({'ok': False, 'error': str(e)}, 400)
        if request.pop('as_text', False):
            answer = self.builds.ask(request)
            text = answer.get('text') if answer.get('ok') else None
            if isinstance(text, str) and text:
                return self.send_bytes(text.encode('utf-8'), 'text/plain; charset=utf-8')
            body = ('No failure details for %s: %s.\n' % (parts[1], answer.get('error') if not answer.get('ok') else
                    'the run has not failed, or its build left no build-state.json')).encode('utf-8')
            self.send_response(404)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return None
        answer = self.builds.ask(request)
        return self.send_json(answer, 200 if answer.get('ok') else 404)

    def send_ranged(self, path, ctype, download=False, immutable=False):
        """A media file with byte ranges (a video plays and seeks in the browser): 206 with Content-Range for one
        'bytes=' range, 416 for a range past the end, else the whole file; an ETag and 304 for a file the browser has.
        DOWNLOAD (the Gallery's Download button, ?download=1): sent as an attachment with its own file name, so the browser
        saves it instead of showing it. IMMUTABLE (a Gallery poster, whose name carries its file's path, size and time):
        the browser keeps it for good, so a preview scrolled away and back is never fetched again."""
        st = path.stat()
        etag = '"%x-%x"' % (st.st_size, st.st_mtime_ns)
        if etag in [t.strip() for t in (self.headers.get('If-None-Match') or '').split(',')]:
            self.send_response(304)
            self.send_header('ETag', etag)
            self.end_headers()
            return None
        size = st.st_size
        want = byte_range(self.headers.get('Range'), size)
        if want == 'unsatisfiable':
            self.send_response(416)
            self.send_header('Content-Range', 'bytes */%d' % size)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return None
        start, end = want if want else (0, size - 1)
        length = max(0, end - start + 1)
        self.send_response(206 if want else 200)
        self.send_header('Content-Type', ctype)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(length))
        if want:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
        self.send_header('ETag', etag)
        self.send_header('Cache-Control', 'public, max-age=31536000, immutable' if immutable else 'no-cache')
        if download:
            self.send_header('Content-Disposition', content_disposition(path.name))
        self.end_headers()
        with open(path, 'rb') as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(left, 256 * 1024))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break                                  # the browser stopped reading (a seek): nothing to do
                left -= len(chunk)
        return None

    gallery_cache = (None, None)   # (key, (etag, json bytes, gzip bytes)): the page's list as last made
    gallery_lock = threading.Lock()
    GALLERY_WARM_S = 2.0           # the list is made again this soon after a change, before a page asks for it
    gallery_warming = False        # the warm-up thread runs: a page gets the list as last made at once, never waits

    @staticmethod
    def gallery_version(g, generation):
        """The version of what the list is made from, as the page compares it: the index, the media scan, the posters."""
        return '%s|%s|%s' % (g.stamp(), generation, g.poster_stamp())

    @staticmethod
    def make_gallery_list(stale_ok=False):
        """The SLIM list (monitor_read.slim_row: what the table shows and filters by) as (etag, json bytes, gzip bytes),
        made once per version of the index, the media scan and the posters. One caller makes it, the others wait for it
        and share it (TOOLKIT-PROGRESS-GALLERY-73: the full list, 21 MB made again per request, took 105 s at 12,000
        entries). STALE_OK (a page's request while the warm-up thread runs): the list as last made of the same gallery is
        returned at once, even when a newer one is being made (reading 12,000 entries again takes seconds while stills,
        clips and posters keep arriving); the list says which version it is ("version") and the page asks again until
        it has the newest."""
        import gzip
        import hashlib
        g, scan, days = Handler.gallery, Handler.gallery_files, Handler.gallery_days
        if stale_ok:
            have_key, have = Handler.gallery_cache
            if have is not None and have_key[:2] == (id(g), id(scan)):
                return have
        files, generation, scanned_at = scan.current() if scan else (None, 0, None)
        version = Handler.gallery_version(g, generation)
        key = (id(g), id(scan), version, days)
        with Handler.gallery_lock:
            have_key, have = Handler.gallery_cache
            if have_key != key or have is None:
                t0 = time.time()
                g.load()
                t1 = time.time()
                sizes = scan.sizes() if scan else None
                doc = g.answer(files, days, sizes=sizes if sizes is not None else ('unknown' if scan else None), slim=True)
                t2 = time.time()
                doc.update(ok=True, scan=generation, scanned_at=scanned_at, scanning=scan is not None and sizes is None,
                           version=version)
                doc.pop('known', None)
                doc['made'] = {'at': round(t2, 3), 'read_s': round(t1 - t0, 3), 'list_s': round(t2 - t1, 3)}
                body = json.dumps(doc, separators=(',', ':')).encode('utf-8')
                have = ('"g-%s"' % hashlib.sha1(repr(key).encode('utf-8')).hexdigest()[:20], body,
                        gzip.compress(body, compresslevel=3))
                Handler.gallery_cache = (key, have)
        return have

    @staticmethod
    def gallery_warm():
        """A thread of its own: the list made again soon after the index, the scan or the posters change, so the page's
        request finds it ready; without --gallery it also looks at the settings file (follow_settings), so a gallery set
        there is served and its previews made before any page asks."""
        Handler.gallery_warming = True
        while True:
            try:
                Handler.follow_settings()
                if Handler.gallery is not None:
                    Handler.make_gallery_list()
            except Exception as exc:  # noqa: BLE001 - a failed list is made again on the page's request (its error shown there)
                print('Gallery list failed: %s' % exc, flush=True)
            time.sleep(Handler.GALLERY_WARM_S)

    # THE PREVIEWS, MADE BY THE SERVER ITSELF (TOOLKIT-PROGRESS-GALLERY-73): with a gallery set, a thread of its own makes
    # the missing poster of every still and clip (tools/gallery_index.py fill_posters, in the page's order) into the
    # thumbs folder beside the index, the cache the page's previews come from: named by each file's path, size and time,
    # so it is kept across restarts and a changed file gets a new one. A round runs when the index or the media scan
    # changed since the last one; between rounds it waits posters_every seconds. Off with --gallery-posters 0 or the
    # settings file's "gallery_posters": {"every": 0}.
    POSTERS_EVERY = 30.0
    posters_every = POSTERS_EVERY      # seconds between rounds; 0 = the server makes no previews
    posters_jobs = None                # previews made at once (default: half the cores)
    posters_ffmpeg = None              # the ffmpeg to use (default: the one on the PATH)
    posters_status = {'on': False}     # what config.json tells the page: on, every, last round, error
    _posters_key = None

    @staticmethod
    def posters_round(ffmpeg):
        """One round over the gallery being served: the missing posters made, from the server's own scan of the media
        folders (never a second scan). None when there was nothing new to look at (the index and the scan unchanged
        since the last round, or the first scan not finished)."""
        import os
        import gallery_index
        g, scan = Handler.gallery, Handler.gallery_files
        sizes = scan.sizes() if scan else None
        if g is None or sizes is None:
            return None
        key = (id(g), g.stamp(), scan.current()[1])
        if key == Handler._posters_key:
            return None
        files = {}
        for rel, (size, mtime) in sizes.items():
            if rel.startswith('@'):
                name, _, rest = rel[1:].partition('/')
                folder = g.roots.get(name)
                if folder is None or not rest:
                    continue
                files[rel] = (folder / rest, size, mtime)
            elif g.media is not None:
                files[rel] = (g.media / rel, size, mtime)
        t0 = time.time()
        made, there, failed = gallery_index.fill_posters(
            g.index, dict(g.roots, **({'': g.media} if g.media else {})), ffmpeg,
            jobs=Handler.posters_jobs or max(1, (os.cpu_count() or 2) // 2), days=Handler.gallery_days, files=files)
        Handler._posters_key = key
        return {'at': round(time.time(), 3), 'made': made, 'there': there, 'failed': len(failed),
                'took_s': round(time.time() - t0, 2)}

    @staticmethod
    def gallery_posters():
        """A thread of its own: posters_round every posters_every seconds while the server runs. Without ffmpeg (on the
        PATH or --gallery-ffmpeg) it says so once and stops; an error (a thumbs folder that cannot be written) is said
        once and the round is tried again later."""
        import shutil
        ffmpeg = Handler.posters_ffmpeg or shutil.which('ffmpeg')
        if not ffmpeg:
            Handler.posters_status = {'on': False, 'error': 'no ffmpeg on the PATH: the server makes no previews'}
            if Handler.gallery is not None:          # said at the start only to a server that has a gallery to show
                print('Gallery previews: %s' % Handler.posters_status['error'], flush=True)
            return
        Handler.posters_status = {'on': True, 'every': Handler.posters_every}
        said = None
        while True:
            try:
                done = Handler.posters_round(ffmpeg)
                if done is not None:
                    Handler.posters_status = {'on': True, 'every': Handler.posters_every, 'last': done}
                    if done['made'] or done['failed']:
                        print('Gallery previews: %(made)d made, %(there)d were there, %(failed)d cannot be read '
                              '(%(took_s)s s)' % done, flush=True)
                    said = None
            except Exception as exc:  # noqa: BLE001 - a failed round never stops the Toolkit; it is tried again
                Handler.posters_status = {'on': True, 'every': Handler.posters_every, 'error': str(exc)}
                Handler._posters_key = None
                if str(exc) != said:
                    print('Gallery previews failed: %s' % exc, flush=True)
                    said = str(exc)
            time.sleep(max(1.0, Handler.posters_every))

    def gallery_list(self):
        """/gallery/index.json: the slim list, sent with an ETag (a 304 for a page that has it) and compressed when the
        browser takes it."""
        etag, body, packed = Handler.make_gallery_list(stale_ok=Handler.gallery_warming)
        sent = [t.strip() for t in (self.headers.get('If-None-Match') or '').split(',')]
        if etag in sent:
            self.send_response(304)
            self.send_header('ETag', etag)
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            return None
        gzip_ok = 'gzip' in (self.headers.get('Accept-Encoding') or '')
        out = packed if gzip_ok else body
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(out)))
        self.send_header('ETag', etag)
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Vary', 'Accept-Encoding')
        if gzip_ok:
            self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        self.wfile.write(out)
        return None

    def gallery_view(self, parts, query=''):
        """The progress gallery's read-only endpoints (GET only): /gallery/config.json, /gallery/stamp.json (what a page
        polls: the index's version and the media scan's generation), /gallery/index.json (the entries newest first and
        the unindexed stills and clips), /gallery/media/<path> (a still or a clip, byte ranges for video; with
        ?download=1 sent as an attachment under its own name),
        /gallery/text/<path> (a text link beside the media, shown as text), /gallery/thumb/<name>.jpg,
        /gallery/entry/<id>.json (one entry with every field: a row's details)."""
        import monitor_read
        Handler.follow_settings()
        g, scan = self.gallery, self.gallery_files
        if parts == ['config.json']:
            chosen = read_settings(Handler.gallery_settings).get('gallery') if Handler.gallery_settings else None
            can_set = Handler.gallery_settings is not None and not Handler.gallery_fixed
            return self.send_json({'ok': True, 'index': g is not None, 'media': scan is not None,
                                   'days': self.gallery_days,
                                   # unless the server was started with --gallery, the gallery's location is set in the
                                   # settings file by this command (the page shows it; the server never writes the file)
                                   'can_set': can_set,
                                   'set_command': settings_command(Handler.gallery_settings) if can_set else None,
                                   'settings': str(Handler.gallery_settings) if Handler.gallery_settings else None,
                                   'settings_error': Handler.settings_error,
                                   'chosen': chosen if isinstance(chosen, dict) else None,
                                   # the server's own preview maker: on, its interval, the last round or its error
                                   'posters': Handler.posters_status})
        if g is None:
            return self.send_json({'ok': False, 'error': 'no gallery index (start the server with --gallery INDEX)'}, 404)
        files, generation, scanned_at = scan.current() if scan else (None, 0, None)
        if parts == ['stamp.json']:
            return self.send_json({'ok': True, 'index': g.stamp(), 'scan': generation, 'posters': g.poster_stamp(),
                                   'version': Handler.gallery_version(g, generation)})
        if parts == ['index.json']:
            return self.gallery_list()
        try:
            if len(parts) == 2 and parts[0] == 'entry' and parts[1].endswith('.json'):
                entry_id = parts[1][:-len('.json')]
                return self.send_json({'ok': True, 'entry': g.entry(entry_id), 'row': g.entry_row(entry_id)})
            if len(parts) >= 2 and parts[0] in ('media', 'text'):
                f = g.media_file('/'.join(parts[1:]), text=parts[0] == 'text')
                suffix = f.suffix.lower()
                if parts[0] == 'text':
                    if f.stat().st_size > monitor_read.MAX_TEXT_LINK:
                        raise monitor_read.Refused('too large to show')
                    return self.send_bytes(f.read_bytes(), 'text/plain; charset=utf-8')
                from urllib.parse import parse_qs
                return self.send_ranged(f, monitor_read.MEDIA_TYPES[suffix], download=parse_qs(query).get('download') == ['1'])
            if len(parts) == 2 and parts[0] == 'thumb':
                return self.send_ranged(g.thumb_file(parts[1]), 'image/jpeg',
                                        immutable=bool(monitor_read.POSTER_NAME.match(parts[1])))
        except monitor_read.Refused as e:
            return self.send_json({'ok': False, 'error': str(e)}, 404)
        except OSError:
            return self.send_json({'ok': False, 'error': 'unreadable'}, 404)
        return self.send_json({'ok': False, 'error': 'unknown'}, 404)

    # THE LIVE FEED (amiwind-toolkit/live.html, tools/live_feed.py; TOOLKIT-LIVE-TEST-VIEW-73): the scripted sessions a
    # live folder holds, each with its status and newest picture, read only. The folder: --live DIR, else the settings
    # file's "live" (tools/live_feed.py settings), looked at again at most every two seconds and read again only when it
    # changed, so a folder set while the server runs is shown without a restart.
    @staticmethod
    def live_folder():
        """The live folder now shown, or None."""
        if Handler.live_fixed or Handler.live_settings is None:
            return Handler.live_dir
        with Handler.live_lock:
            now = time.monotonic()
            if Handler.live_looked is not None and now - Handler.live_looked < 2.0:
                return Handler.live_dir
            Handler.live_looked = now
            try:
                st = Path(Handler.live_settings).stat()
                seen = (st.st_mtime_ns, st.st_size)
            except OSError:
                seen = None
            if seen == Handler.live_seen:
                return Handler.live_dir
            Handler.live_seen = seen
            chosen = read_settings(Handler.live_settings).get('live') if seen else None
            folder = chosen.get('folder') if isinstance(chosen, dict) else None
            Handler.live_dir, Handler.live_error = None, None
            if folder:
                try:
                    Handler.live_dir = live_feed.check_folder(folder, full=True)
                except live_feed.Refused as e:
                    Handler.live_error = str(e)
                    print('Live Feed folder from %s not shown: %s' % (Handler.live_settings, e), flush=True)
            return Handler.live_dir

    @staticmethod
    def live_list(folder):
        """The listing of FOLDER (tools/live_feed.py list_sessions), made at most once per LIVE_CACHE_S for every page
        that asks."""
        with Handler.live_lock:
            have, at, doc = Handler.live_cache
            now = time.monotonic()
            if have != folder or doc is None or now - at > Handler.LIVE_CACHE_S:
                doc = live_feed.list_sessions(folder, keep_hours=Handler.live_keep_hours)
                Handler.live_cache = (folder, now, doc)
            return doc

    @staticmethod
    def live_relay():
        """{"seen_s": seconds since a relay last asked what is wanted, or None; "there": within LIVE_RELAY_FRESH_S}."""
        seen = Handler.live_relay_seen
        age = round(max(0.0, time.time() - seen), 1) if seen is not None else None
        return {'seen_s': age, 'there': age is not None and age <= LIVE_RELAY_FRESH_S}

    @staticmethod
    def live_watchable(folder, session):
        """The status of SESSION when it can be watched live now (running or stalled, started with video), else
        live_feed.Refused saying why."""
        live_feed.check_session(session)
        doc = live_feed.read_status(Path(folder) / session)
        if doc['state'] in live_feed.ENDED:
            raise live_feed.Refused('the session has ended (%s)' % doc['state'])
        video = doc.get('video')
        if not isinstance(video, dict):
            raise live_feed.Refused('the session was started without video (live_feed.py start --video)')
        if video.get('off'):
            raise live_feed.Refused('the session has no video: %s' % video['off'])
        return doc

    def live_view(self, parts):
        """The Live Feed's endpoints (GET only): /live/config.json (whether a folder is shown, and without one the command
        that sets it), /live/sessions.json (the sessions, tools/live_feed.py list_sessions: running and stalled ones in
        the order they started, then the ended ones, newest first; with each session's players and whether a relay is
        there), /live/frame/<session> (its newest picture, only when it is a whole PNG or JPEG; with an ETag, so an
        unchanged one is a 304), /live/video/<session> (the session's live stream: live_video_view) and
        /live/wanted.json (for the relay: live_wanted)."""
        folder = Handler.live_folder()
        if parts == ['config.json']:
            can_set = Handler.live_settings is not None and not Handler.live_fixed
            return self.send_json({'ok': True, 'folder': folder is not None, 'path': str(folder) if folder else None,
                                   'keep_hours': Handler.live_keep_hours, 'can_set': can_set,
                                   'set_command': live_settings_command(Handler.live_settings) if can_set else None,
                                   'settings': str(Handler.live_settings) if Handler.live_settings else None,
                                   'settings_error': Handler.live_error, 'video_relay': Handler.live_relay()})
        if folder is None:
            return self.send_json({'ok': False, 'error': 'no live folder (start the server with --live DIR)'}, 404)
        if parts == ['sessions.json']:
            doc = Handler.live_list(folder)
            if doc.get('ok'):           # the cached listing stays as it is: the players are added to a copy
                rows = [dict(r, video=dict(r['video'], **Handler.live_video.info(r['id'])))
                        if (r.get('video') or {}).get('on') else r for r in doc['sessions']]
                doc = dict(doc, sessions=rows, video_relay=Handler.live_relay())
            return self.send_json(doc, 200 if doc.get('ok') else 404)
        if parts == ['wanted.json']:
            return self.live_wanted(folder)
        if len(parts) == 2 and parts[0] == 'video':
            return self.live_video_view(folder, parts[1])
        if len(parts) == 2 and parts[0] == 'frame':
            try:
                data, ctype = live_feed.read_frame(folder, parts[1])
            except live_feed.Refused as e:
                return self.send_json({'ok': False, 'error': str(e)}, 404)
            except OSError:
                return self.send_json({'ok': False, 'error': 'unreadable'}, 404)
            import hashlib
            etag = '"%s"' % hashlib.blake2b(data, digest_size=10).hexdigest()
            if etag in [t.strip() for t in (self.headers.get('If-None-Match') or '').split(',')]:
                self.send_response(304)
                self.send_header('ETag', etag)
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                return None
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('ETag', etag)
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(data)
            return None
        return self.send_json({'ok': False, 'error': 'unknown'}, 404)

    def live_wanted(self, folder):
        """GET /live/wanted.json, the relay's question (docs/LIVE_FEED.md "The relay"): the sessions someone watches now
        (a player open, or closed less than live_feed.LINGER_S ago), each with what its status says about where it runs:
        the container or machine, the writer's path there and the live folder's path there. A session that cannot be
        watched (ended, started without video) is left out. The relay runs only live_feed.py video there, never a
        command it is given."""
        Handler.live_relay_seen = time.time()
        out = []
        for session, n in sorted(Handler.live_video.wanted().items()):
            try:
                video = live_feed.clean_video(Handler.live_watchable(folder, session)['video'])
            except (live_feed.Refused, OSError):
                continue
            out.append({'session': session, 'viewers': n['viewers'], 'feeding': n['feeding'],
                        'container': video.get('container'), 'tool': video.get('tool'), 'live': video.get('live')})
        return self.send_json({'ok': True, 'sessions': out, 'linger_s': live_feed.LINGER_S})

    def live_video_view(self, folder, session):
        """GET /live/video/<session>: the session's live stream (WebM, VP8, libopus) for a player. The viewer joins the
        session's channel; a relay starts the stream when it sees the session wanted; the viewer gets the stream's header
        and then everything from the newest keyframe on, as it comes. The answer has no length and ends with the
        stream: the session ends, its feed ends, or nothing comes for live_feed.FEED_WAIT_S. A viewer that closes its
        player ends its own thread at the next write. 404 (JSON) when the session cannot be watched, 503 when no stream
        came."""
        try:
            Handler.live_watchable(folder, session)
            viewer = Handler.live_video.join(session)
        except live_feed.Refused as e:
            return self.send_json({'ok': False, 'error': str(e)}, 404)
        except OSError:
            return self.send_json({'ok': False, 'error': 'unreadable'}, 404)
        self.close_connection = True
        try:
            waited, data = 0.0, b''
            while not data and waited < live_feed.FEED_WAIT_S:
                data = viewer.get(1.0)
                if data is None:
                    break
                waited += 1.0
            if not data:
                relay = Handler.live_relay()
                return self.send_json({'ok': False, 'error': 'no stream came within %gs%s' % (
                    live_feed.FEED_WAIT_S, '' if relay['there'] else ' (no relay asks this server for streams)')}, 503)
            self.send_response(200)
            self.send_header('Content-Type', 'video/webm')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            idle = 0.0
            while data is not None:
                if data:
                    self.wfile.write(data)
                    self.wfile.flush()
                    idle = 0.0
                else:
                    idle += 1.0
                    if idle >= live_feed.FEED_WAIT_S:
                        break                                       # the stream stopped without ending: let go
                data = viewer.get(1.0)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError, OSError):
            pass                                                    # the player was closed
        finally:
            Handler.live_video.leave(viewer)
        return None

    def live_feed_take(self, session):
        """POST /live/feed/<session>: a relay sends the session's stream (live_feed.py video's output) while someone
        watches. Checked by live_feed_refusal; the session must be watchable and wanted, and fed by no other relay. The
        body is read as it comes and passed to the players in memory; the answer comes when the stream ends or when
        nobody has watched for live_feed.LINGER_S (the relay then stops the encoder)."""
        refused = live_feed_refusal(self.headers, self.server.server_address[0])
        self.close_connection = True
        if refused:
            return self.send_json({'ok': False, 'error': refused[1]}, refused[0])
        folder = Handler.live_folder()
        if folder is None:
            return self.send_json({'ok': False, 'error': 'no live folder (start the server with --live DIR)'}, 404)
        try:
            Handler.live_watchable(folder, session)
            token = Handler.live_video.start_feed(session)
        except live_feed.Refused as e:
            return self.send_json({'ok': False, 'error': str(e)}, 409)
        except OSError:
            return self.send_json({'ok': False, 'error': 'unreadable'}, 404)
        took, why, status = 0, 'the stream ended', 200
        try:
            self.connection.settimeout(LIVE_FEED_IDLE_S)
            for data in read_body_parts(self.rfile, self.headers):
                took += len(data)
                if not Handler.live_video.feed(token, data):
                    why = 'nobody watches'
                    break
        except ValueError as e:
            why, status = 'not a live WebM stream: %s' % e, 400
        except (OSError, TimeoutError):
            why = 'the relay stopped sending'
        finally:
            Handler.live_video.end_feed(token, why)
        try:
            self.send_json({'ok': status == 200, 'ended': why, 'bytes': took}, status)
            if why == 'nobody watches':     # what the relay sent before it read the answer is read and dropped, so the
                self.connection.settimeout(1.0)     # answer is not lost to a reset when the connection closes
                until = time.monotonic() + 2.0
                while time.monotonic() < until and self.rfile.read1(65536):
                    pass
        except OSError:
            pass
        return None

    def mesh(self, parts, query):
        """Mesh Compare's endpoints (GET only): /mesh/config.json, /mesh/list.json, /mesh/file/<name>.obj|.mtl (a file of
        the cache, by its plain name), /mesh/export.json?mesh=meshes/...nif&methods=original,current (export it first
        when --mesh-data-files is given; the cache answers when it was exported already)."""
        from urllib.parse import parse_qs
        if parts == ['config.json']:
            ex = self.mesh_exporter
            try:
                methods = ex.methods() if ex else []
            except ImportError:
                methods = []
            return self.send_json({'ok': True, 'cache': bool(self.mesh_cache), 'export': bool(ex) and bool(methods),
                                   'methods': methods})
        if not self.mesh_cache:
            return self.send_json({'ok': False, 'error': 'no mesh cache (start the server with --mesh-cache DIR)'}, 404)
        if parts == ['list.json']:
            return self.send_json({'ok': True, 'files': mesh_exports(self.mesh_cache)})
        if len(parts) == 2 and parts[0] == 'file' and MESH_FILE.match(parts[1]) and '..' not in parts[1]:
            f = self.mesh_cache / parts[1]
            if f.is_symlink() or not f.is_file():
                return self.send_error(404)
            return self.send_bytes(f.read_bytes(), 'text/plain; charset=utf-8')
        if parts == ['export.json']:
            if not self.mesh_exporter:
                return self.send_json({'ok': False, 'error': 'export is off (start the server with --mesh-data-files DIR)'}, 404)
            q = parse_qs(query)
            mesh = (q.get('mesh') or [''])[0]
            methods = [m for m in (q.get('methods') or ['original,current'])[0].split(',') if m]
            try:
                record = self.mesh_exporter.export(mesh, methods)
            except ValueError as e:
                return self.send_json({'ok': False, 'error': str(e)}, 400)
            except FileNotFoundError:
                return self.send_json({'ok': False, 'error': 'no such mesh in your Data Files'}, 404)
            except Exception as e:                              # a broken mesh: say so, keep serving
                return self.send_json({'ok': False, 'error': 'export failed: %s' % (e,)}, 500)
            return self.send_json({'ok': True, 'record': record})
        return self.send_error(404)

    def faces_view(self, parts):
        """The Faces page's endpoints (GET): /faces/config.json, /faces/index.json (the set's faces.json),
        /faces/rankings.json, /faces/stamp.json (the versions of both, which the page polls), /faces/media/<path> (a
        still under the set folder), /faces/references.json and /faces/ref/<name> (--faces-reference)."""
        import face_gallery
        root = self.faces_dir
        if parts == ['config.json']:
            return self.send_json({'ok': True, 'set': root is not None, 'name': root.name if root else None,
                                   'index': root is not None and (root / face_gallery.INDEX_NAME).is_file(),
                                   'reference': self.faces_reference is not None, 'who': self.faces_who,
                                   'views': list(face_gallery.VIEWS), 'ranks': list(face_gallery.RANKS),
                                   'kinds': [list(k) for k in face_gallery.KINDS], 'limits': face_gallery.LIMITS,
                                   'make': 'python3 tools/face_gallery.py collect --plan PLAN --out SET SESSION ...'})
        if root is None:
            return self.send_json({'ok': False, 'error': 'no faces set (start the server with --faces SET)'}, 404)
        index, ranks = root / face_gallery.INDEX_NAME, root / face_gallery.RANKINGS_NAME
        if parts == ['index.json']:
            if not index.is_file():
                return self.send_json({'ok': False, 'error': 'the set has no faces.json yet (python3 '
                                       'tools/face_gallery.py collect writes it)'}, 404)
            return self.send_validated(index, 'application/json')
        if parts == ['rankings.json']:
            if not ranks.is_file():
                return self.send_json(face_gallery.empty_rankings())
            return self.send_bytes(ranks.read_bytes(), 'application/json')
        if parts == ['stamp.json']:
            return self.send_json({'ok': True, 'index': file_etag(index) if index.is_file() else None,
                                   'rankings': file_etag(ranks) if ranks.is_file() else None})
        if len(parts) >= 2 and parts[0] == 'media':
            f = root.joinpath(*parts[1:])
            suffix = f.suffix.lower()
            if suffix not in FACES_MEDIA or not f.is_file() or not f.resolve().is_relative_to(root):
                return self.send_json({'ok': False, 'error': 'no such still in the set'}, 404)
            return self.send_ranged(f, FACES_MEDIA[suffix])
        if parts == ['references.json']:
            return self.send_json({'ok': True, 'files': faces_references(self.faces_reference)})
        if len(parts) == 2 and parts[0] == 'ref':
            f = self.faces_reference / parts[1] if self.faces_reference else None
            if f is None or f.suffix.lower() not in FACES_MEDIA or f.is_symlink() or not f.is_file():
                return self.send_nothing()
            return self.send_ranged(f, FACES_MEDIA[f.suffix.lower()])
        return self.send_json({'ok': False, 'error': 'unknown'}, 404)

    def faces_save(self):
        """POST /faces/rankings.json: one character's rank, note and marks, checked against the set's faces.json
        (tools/face_gallery.py apply_ranking: the marks keep their pixels and get their still's camera record copied
        beside them; who and when are the server's), written into rankings.json and appended to rankings-log.jsonl.
        Answers the saved entry."""
        import face_gallery
        if self.faces_dir is None:
            return self.send_json({'ok': False, 'error': 'no faces set (start the server with --faces SET)'}, 404)
        try:
            length = int(self.headers.get('Content-Length') or -1)
        except ValueError:
            length = None
        refused = page_write_refusal(self.headers, self.server.server_address[0], length)
        if refused:
            if length and 0 < length <= FACES_POST_MAX:
                self.rfile.read(length)                 # read and dropped: the answer reaches the page before the close
            return self.send_json({'ok': False, 'error': refused[1]}, refused[0])
        try:
            body = json.loads(self.rfile.read(length).decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            return self.send_json({'ok': False, 'error': 'the ranking is not JSON'}, 400)
        root, who, when = self.faces_dir, self.faces_who, face_gallery.utc_now()
        with Handler.faces_lock:
            try:
                index = json.loads((root / face_gallery.INDEX_NAME).read_text(encoding='utf-8'))
                rankings = face_gallery.read_rankings(root / face_gallery.RANKINGS_NAME)
                entry = face_gallery.apply_ranking(index, rankings, body, who, when)
            except OSError:
                return self.send_json({'ok': False, 'error': 'the set has no readable faces.json'}, 404)
            except ValueError as e:                     # face_gallery.Refused, or a file that is not JSON
                return self.send_json({'ok': False, 'error': str(e)}, 400)
            face_gallery.write_json(root / face_gallery.RANKINGS_NAME, rankings)
            with open(root / face_gallery.LOG_NAME, 'a', encoding='utf-8', newline='\n') as log:
                log.write(json.dumps({'when': when, 'who': who, 'id': body['id'], 'entry': entry},
                                     ensure_ascii=False) + '\n')
        return self.send_json({'ok': True, 'id': body['id'], 'who': who, 'when': when, 'entry': entry})

    # THE DEV TRACKER (amiwind-toolkit/tracker.html, tools/dev_tracker.py; TOOLKIT-TRACKER-TAB-76): the bug register as
    # one table, always; the work items of --tracker-todo FILE beside it only with that option. Read only.
    def tracker_view(self, parts):
        """/tracker/bugs.json (every register entry as a row; an ETag and gzip, made again when a register file or the
        day changes), /tracker/todo.json (the work items; 404 "not available" without --tracker-todo),
        /tracker/page/ID.md (a bug's report page as text, its bytes as the file has them) and
        /tracker/entry/bug/ID.json, /tracker/entry/todo/ID.json (an entry as a document for the entry panel); with
        --maintainer-dir also /tracker/notes/... (tracker_notes_get); /tracker/stalemate.json, the stalemate review
        (tracker_stalemate)."""
        if parts and parts[0] == 'notes':
            return self.tracker_notes_get(parts[1:])
        if parts == ['stalemate.json']:
            return self.tracker_stalemate()
        if parts == ['bugs.json']:
            try:
                body, packed, etag = Handler.tracker_table().answer(todo=Handler.tracker_todo is not None,
                                                                    maintainer=Handler.tracker_notes is not None,
                                                                    stalemate=Handler.stale_file().present())
            except (OSError, ValueError, KeyError, TypeError) as e:
                return self.send_json({'ok': False, 'error': 'the register cannot be read (%s)' % e}, 500)
            return self.send_made(body, packed, etag, 'application/json')
        if len(parts) == 3 and parts[0] == 'entry' and parts[1] in ('bug', 'todo') and parts[2].endswith('.json'):
            return self.tracker_entry(parts[1], parts[2][:-len('.json')])
        if parts == ['todo.json']:
            if Handler.tracker_todo is None:
                return self.send_json({'ok': False, 'error': 'not available: this server has no work items (it was '
                                                             'started without --tracker-todo FILE)'}, 404)
            doc, status = Handler.tracker_todo.answer()
            return self.send_json(doc, status)
        if len(parts) == 2 and parts[0] == 'page' and parts[1].endswith('.md'):
            raw = Handler.tracker_table().page(parts[1][:-len('.md')])
            return self.send_bytes(raw, 'text/plain; charset=utf-8') if raw is not None else self.send_error(404)
        return self.send_error(404)

    @staticmethod
    def tracker_tag_ids():
        """The tags the tracker has: the notes folder's (tags.json, else the defaults), the defaults without a folder."""
        store = Handler.tracker_store
        if store is None:
            return {t[0] for t in tracker_notes.DEFAULT_TAGS}
        return {t['id'] for t in store.read()['tags']}

    @staticmethod
    def stale_file():
        """The stalemate review's file (dev_tracker.StalemateFile): --stalemate-file FILE, else the register's own
        stalemate.json beside its bugs.json (docs/bugs/stalemate.json in a clone), made on the first ask."""
        with Handler.tracker_lock:
            if Handler.tracker_stale is None:
                Handler.tracker_stale = dev_tracker.StalemateFile(dev_tracker.stale_default(
                    Handler.tracker_bugs.folder if Handler.tracker_bugs is not None else None))
            return Handler.tracker_stale

    def tracker_stalemate(self):
        """/tracker/stalemate.json: the stalemate hunter's results (dev_tracker.StalemateFile; an ETag and gzip, made
        again when the file changes), public as the register is: to every browser, with or without the notes. 404
        while there is no file."""
        stale = Handler.stale_file()
        if not stale.present():
            return self.send_json({'ok': False, 'error': 'not available: the register has no stalemate file (%s)'
                                                         % dev_tracker.STALE_NAME}, 404)
        try:
            body, packed, etag = stale.answer(Handler.tracker_tag_ids())
        except (OSError, ValueError, KeyError, TypeError) as e:
            return self.send_json({'ok': False, 'error': 'the stalemate file cannot be read (%s)' % e}, 500)
        return self.send_made(body, packed, etag, 'application/json')

    @staticmethod
    def tracker_stale_state(store):
        """What state.json says of the stalemate review to a browser that may write: his answers (NoteStore.stalemate),
        the runs (his requests with the run records of the file that took them up, and the other records, newest
        first) and the request open now; None while there is no readable stalemate file."""
        stale = Handler.stale_file()
        doc = stale.read(Handler.tracker_tag_ids()) if stale.present() else None
        if not doc or not doc.get('ok'):
            return None
        answers = store.stalemate()
        merged = dev_tracker.stale_runs(answers['runs'], doc.get('runs') or [])
        return {'entries': answers['entries'], 'nebulae': answers['nebulae'], 'runs': merged['rows'], 'open': merged['open']}

    def tracker_stale_refusal(self, body, store):
        """Why a stalemate note of BODY is not taken here, as (status, reason), or None: the server has no stalemate
        file; an answer on an entry the file has no card of, or on a nebula it does not have; a run request while
        another one is still requested."""
        kind = body.get('kind') if isinstance(body, dict) else None
        if kind not in ('stalemate-answer', 'stalemate-nebula', 'stalemate-run'):
            return None
        stale = Handler.stale_file()
        if not stale.present():
            return 404, 'this server has no stalemate review (the register has no %s)' % dev_tracker.STALE_NAME
        tags = Handler.tracker_tag_ids()
        if kind == 'stalemate-answer' and stale.assessment(body.get('entry_id'), tags) is None:
            return 409, 'the stalemate review has no assessment of %s now: load the review again' % body.get('entry_id')
        if kind == 'stalemate-nebula' and stale.nebula(body.get('nebula'), tags) is None:
            return 409, 'the stalemate review has no nebula %s now: load the review again' % body.get('nebula')
        if kind == 'stalemate-run':
            now = (Handler.tracker_stale_state(store) or {}).get('open')
            if now is not None:
                return 409, 'a run is %s already (%s): one at a time' % (now['state'], now.get('request') or 'started by hand')
        return None

    def tracker_entry(self, kind, entry_id):
        """One entry as the entry panel shows it: a register entry, or a work item of --tracker-todo (404 without it)."""
        table, todo = Handler.tracker_table(), Handler.tracker_todo
        if not dev_tracker.ITEM_ID.match(entry_id or '') or (kind == 'todo' and todo is None):
            return self.send_json({'ok': False, 'error': 'no such entry'}, 404)
        try:
            links = dev_tracker.Links(table.ids(), todo.ids() if todo else ())
            doc = table.entry(entry_id, links) if kind == 'bug' else todo.entry(entry_id, links)
        except (OSError, ValueError, KeyError, TypeError) as e:
            return self.send_json({'ok': False, 'error': 'the entry cannot be read (%s)' % e}, 500)
        if doc is None:
            return self.send_json({'ok': False, 'error': 'no such entry'}, 404)
        media = Handler.tracker_media(entry_id)
        doc['media'] = media
        doc['work'] = list(doc.get('work') or []) + Handler.tracker_more_work(entry_id, media)
        return self.send_json(doc)

    @staticmethod
    def tracker_media(entry_id):
        """The gallery's stills and clips whose why names ENTRY_ID (a TODO item or a register id), for the entry panel:
        {'count', 'stills', 'clips', 'rows' (the newest TRACKER_MEDIA_SHOWN, newest first), 'runs' (the scripted play
        runs among them: {'count', 'results' {result: runs}, 'newest' epoch}), 'link' (the gallery page with that item
        filter)}; None without a gallery. Made from the gallery's own list (make_gallery_list: its posters and checks),
        indexed by id once per version of that list; no worker name, the place or the who of a row is passed on."""
        if Handler.gallery is None:
            return None
        try:
            etag, body, _ = Handler.make_gallery_list(stale_ok=True)
        except (OSError, ValueError) as e:
            return {'count': 0, 'stills': 0, 'clips': 0, 'rows': [], 'runs': None, 'error': str(e),
                    'link': 'gallery.html?item=' + entry_id}
        with Handler.tracker_media_lock:
            key, by_id = Handler.tracker_media_cache
            if key != etag:
                by_id = {}
                for r in json.loads(body.decode('utf-8')).get('entries') or []:
                    why = r.get('why') or {}
                    for i in dict.fromkeys(list(why.get('todo') or []) + list(why.get('register') or [])):
                        by_id.setdefault(i, []).append(r)
                Handler.tracker_media_cache = (etag, by_id)
        found = by_id.get(entry_id, [])
        keep = ('id', 'kind', 'media', 'poster', 'poster_failed', 'thumb', 'description', 'description_cut', 'macro',
                'result', 'error')
        rows = [dict({k: r[k] for k in keep if k in r}, when={k: v for k, v in (r.get('when') or {}).items()
                                                               if k in ('epoch', 'version', 'commit')})
                for r in found[:Handler.TRACKER_MEDIA_SHOWN]]
        runs = {}
        for r in found:                                  # newest first: a run's result is its newest row's
            if r.get('run'):
                runs.setdefault(r['run'], (r.get('result') or 'not recorded', (r.get('when') or {}).get('epoch')))
        results = {}
        for result, _ in runs.values():
            results[result] = results.get(result, 0) + 1
        newest = max((e for _, e in runs.values() if isinstance(e, (int, float))), default=None)
        return {'count': len(found), 'stills': sum(1 for r in found if r.get('kind') == 'still'),
                'clips': sum(1 for r in found if r.get('kind') == 'clip'), 'rows': rows,
                'runs': {'count': len(runs), 'results': results, 'newest': newest},
                'link': 'gallery.html?item=' + entry_id}

    @staticmethod
    def tracker_more_work(entry_id, media, now=None):
        """The entry panel's work rows this server adds (dev_tracker WORK SO FAR): the gallery's stills and clips that
        name the entry and the scripted play runs among them; with the maintainer's notes on, the workers' spans of the
        work-item file."""
        def utc(epoch):
            return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        rows = []
        if media is None:
            rows += [dev_tracker._row('media', 'Pictures and clips', None, 'this server shows no gallery'),
                     dev_tracker._row('plays', 'Scripted play runs', None, 'this server shows no gallery')]
        else:
            newest = next((r['when'].get('epoch') for r in media['rows'] if isinstance(r['when'].get('epoch'), (int, float))), None)
            kinds = ' and '.join(dev_tracker._many(n, word) for n, word in ((media['stills'], 'still'), (media['clips'], 'clip')) if n) \
                or dev_tracker._many(media['count'], 'shot')
            text = kinds + (', the newest %s' % utc(newest) if newest is not None else '') if media['count'] else 'none in the gallery'
            rows.append(dev_tracker._row('media', 'Pictures and clips', text))
            runs = media.get('runs') or {'count': 0, 'results': {}, 'newest': None}
            rows.append(dev_tracker._row('plays', 'Scripted play runs', '%s: %s%s' % (
                dev_tracker._many(runs['count'], 'run'), ', '.join('%d %s' % (n, k) for k, n in sorted(runs['results'].items())),
                ', the newest %s' % utc(runs['newest']) if runs['newest'] is not None else '') if runs['count'] else 'none in the gallery'))
        if Handler.tracker_notes is not None:
            spans = Handler.tracker_todo.spans(entry_id) if Handler.tracker_todo is not None else None
            rows.append(dev_tracker._row('workers', 'Workers', dev_tracker.span_text(spans, now) if spans is not None else None,
                                         'this server has no work-item file to read them from'))
        return rows

    def tracker_post(self, parts):
        """A POST to /tracker/PARTS. Without --maintainer-dir the Dev Tracker takes nothing (read only), so every one
        answers 404. With it: /tracker/notes/add (a note), /tracker/notes/upload (an attachment, kept until a note takes
        it) and /tracker/notes/key (the access key of an allowed network, kept as a cookie); anything else is 404.
        A body not taken (up to 1 MB) is read and dropped, so the answer reaches the page before the connection closes."""
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = 0
        if Handler.tracker_store is not None and parts in (['notes', 'add'], ['notes', 'upload'], ['notes', 'key']):
            return self.tracker_notes_post(parts[1], length)
        if 0 < length <= 1 << 20:
            self.rfile.read(length)
        return self.send_json({'ok': False, 'error': 'not found'}, 404)

    # THE MAINTAINER'S NOTES (tools/tracker_notes.py; docs/DEV_TRACKER.md "The maintainer's notes"): only with
    # --maintainer-dir; read and written from this machine, or from an allowed network with the access key
    def tracker_peer(self):
        return self.client_address[0] if self.client_address else ''

    def tracker_may(self):
        return Handler.tracker_access.may(self.tracker_peer(), self.headers.get('Cookie'))

    def tracker_known(self):
        """(KNOWN: id -> 'bug', 'todo' or None, BRIEF: (kind, id) -> what a note needs of that entry, or None)."""
        table, todo = Handler.tracker_table(), Handler.tracker_todo
        bugs, items = table.ids(), (todo.ids() if todo else set())

        def known(x):
            return 'bug' if x in bugs else 'todo' if x in items else None

        def brief(kind, entry_id):
            if kind == 'bug' and entry_id in bugs:
                data = table.loaded()
                row = dev_tracker.bug_row(data['by_id'][entry_id], data['rel'], {}, {}, table.folder, datetime.date.today())
                return tracker_notes.entry_brief(row)
            if kind == 'todo' and entry_id in items:
                return tracker_notes.entry_brief(dev_tracker.todo_row(todo.read()[2][entry_id]))
            return None
        return known, brief

    def machine_ticket_kinds(self, doc):
        """The Dev Tracker entry each described job's ticket opens (CONTAINER-DESCRIPTION-IN-TOOLKIT-77): ticket_kinds
        {id: 'bug', 'todo' or None (not in the tracker's table)} on every job with tickets, from the table the tracker
        page itself reads; the tracker failing leaves every kind None and never fails the machine view."""
        wanted = [j for j in doc.get('jobs') or [] if isinstance(j, dict) and j.get('tickets')]
        if not wanted:
            return
        try:
            known = self.tracker_known()[0]
        except Exception:  # noqa: BLE001 - the tracker's register or work items unreadable: the kinds stay unknown
            known = None
        for j in wanted:
            j['ticket_kinds'] = {t: (known(t) if known else None) for t in j['tickets']}

    def tracker_notes_get(self, parts):
        """/tracker/notes/state.json (whether this browser may write; with that: the token, the tags, the versions,
        every entry's notes summary and how many issues were filed from the page), /tracker/notes/thread/ID.json (an
        entry's notes as threads and its maintainer timeline), /tracker/notes/filed.json (the new issues filed from the
        page, with their answers) and /tracker/notes/file/NOTE/NAME (an attachment: this machine only). 404 without
        --maintainer-dir."""
        store = Handler.tracker_store
        if store is None:
            return self.send_json({'ok': False, 'error': 'not found'}, 404)
        may, why = self.tracker_may()
        peer = Handler.tracker_access.peer(self.tracker_peer())
        if parts == ['state.json']:
            if not may:
                return self.send_json({'ok': True, 'can_write': False, 'need_key': peer == 'allowed', 'why': why})
            data = store.read()
            return self.send_json({'ok': True, 'can_write': True, 'token': Handler.tracker_token, 'tags': data['tags'],
                                   'flag_levels': [list(f) for f in tracker_notes.FLAG_LEVELS],
                                   'reactions': list(tracker_notes.REACTIONS), 'outcomes': list(store.outcomes),
                                   'priorities': list(tracker_notes.PRIORITIES), 'versions': store.versions.now(),
                                   'attach': {'max_mb': tracker_notes.UPLOAD_MAX >> 20,
                                              'per_note': tracker_notes.UPLOADS_PER_NOTE},
                                   'issue_types': list(tracker_notes.ISSUE_TYPES),
                                   'place_keys': list(tracker_notes.PLACE_KEYS), 'filed': store.filed_summary(),
                                   'suggest': {k: list(v) for k, v in tracker_notes.SUGGEST.items()},
                                   'files': peer == 'local', 'index': store.index(), 'problems': data['problems'],
                                   'stalemate': Handler.tracker_stale_state(store)})
        if not may:
            return self.send_json({'ok': False, 'error': why, 'need_key': peer == 'allowed'}, 403)
        if len(parts) == 2 and parts[0] == 'thread' and parts[1].endswith('.json'):
            entry_id = parts[1][:-len('.json')]
            if not tracker_notes.ANY_ID.match(entry_id):
                return self.send_json({'ok': False, 'error': 'no such entry'}, 404)
            todo = Handler.tracker_todo
            links = dev_tracker.Links(Handler.tracker_table().ids(), todo.ids() if todo else ())
            return self.send_json(store.thread(entry_id, links, dev_tracker.md_html))
        if parts == ['filed.json']:
            todo = Handler.tracker_todo
            links = dev_tracker.Links(Handler.tracker_table().ids(), todo.ids() if todo else ())
            return self.send_json(store.filed(links, dev_tracker.md_html))
        if len(parts) == 3 and parts[0] == 'file':
            if peer != 'local':
                return self.send_json({'ok': False, 'error': 'attachments are shown on this machine only'}, 403)
            found = store.attachment(parts[1], parts[2])
            return self.send_stream(*found) if found else self.send_error(404)
        return self.send_json({'ok': False, 'error': 'not found'}, 404)

    def send_stream(self, path, ctype):
        """A file as it is, in pieces (an attachment may be large): never whole in memory."""
        size = path.stat().st_size
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(size))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if ctype.startswith('text/') or ctype == 'application/json':
            self.send_header('Content-Disposition', 'inline; filename="%s"' % path.name)
        self.end_headers()
        with open(path, 'rb') as f:
            while True:
                piece = f.read(1 << 20)
                if not piece:
                    break
                self.wfile.write(piece)

    def tracker_notes_post(self, what, length):
        """POST /tracker/notes/WHAT: 'key' (an allowed network's access key, as JSON; right: kept as an HttpOnly cookie),
        'add' (a note, as JSON) or 'upload' (an attachment's bytes, application/octet-stream, its name in X-File-Name).
        A write comes from a page of this server only (its own address; JSON or the attachment type; the token of
        state.json in X-Tracker-Token), from a browser that may write."""
        bound = self.server.server_address[0]
        if what == 'upload':
            refused = upload_refusal(self.headers, bound, length)
        else:
            refused = page_write_refusal(self.headers, bound, length, 'a note', 1 << 20)
        if refused:
            if length and 0 < length <= 1 << 20:
                self.rfile.read(length)
            return self.send_json({'ok': False, 'error': refused[1]}, refused[0])
        peer = self.tracker_peer()
        if what == 'key':
            try:
                body = json.loads(self.rfile.read(length).decode('utf-8'))
                right, wrong = Handler.tracker_access.try_key(peer, body.get('key') if isinstance(body, dict) else None)
            except (ValueError, UnicodeDecodeError):
                return self.send_json({'ok': False, 'error': 'the key is sent as {"key": "..."}'}, 400)
            except tracker_notes.NoteError as e:
                return self.send_json({'ok': False, 'error': str(e)}, e.status)
            if not right:
                print('Dev Tracker: a wrong maintainer key from %s (%d in %d minutes)'
                      % (peer, wrong, tracker_notes.KEY_WINDOW // 60), flush=True)
                return self.send_json({'ok': False, 'error': 'not the key'}, 403)
            body = json.dumps({'ok': True}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Set-Cookie', '%s=%s; HttpOnly; SameSite=Strict; Path=/tracker/; Max-Age=31536000'
                             % (tracker_notes.KEY_COOKIE, Handler.tracker_access.key()))
            self.end_headers()
            self.wfile.write(body)
            return None
        may, why = self.tracker_may()
        token = self.headers.get('X-Tracker-Token') or ''
        if not may or not hmac.compare_digest(token.encode(), Handler.tracker_token.encode()):
            if what != 'upload' and 0 < length <= 1 << 20:
                self.rfile.read(length)
            return self.send_json({'ok': False, 'error': why or 'this page is older than the server: load it again',
                                   'need_key': Handler.tracker_access.peer(peer) == 'allowed'}, 403)
        store = Handler.tracker_store
        try:
            if what == 'upload':
                name = unquote(self.headers.get('X-File-Name') or 'file')
                info = store.stage(read_body_parts(self.rfile, self.headers), name)
                return self.send_json({'ok': True, 'upload': info})
            try:
                body = json.loads(self.rfile.read(length).decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                return self.send_json({'ok': False, 'error': 'a note is JSON'}, 400)
            known, brief = self.tracker_known()
            entry = None
            if isinstance(body, dict) and body.get('entry_kind') in ('bug', 'todo') and isinstance(body.get('entry_id'), str):
                entry = brief(body['entry_kind'], body['entry_id'])
            with Handler.tracker_stale_lock:              # one run request at a time: the check and the write together
                stale_refused = self.tracker_stale_refusal(body, store)
                if stale_refused:
                    return self.send_json({'ok': False, 'error': stale_refused[1]}, stale_refused[0])
                rec = store.add(body, entry, known)
        except tracker_notes.NoteError as e:
            return self.send_json({'ok': False, 'error': str(e)}, e.status)
        except OSError as e:
            return self.send_json({'ok': False, 'error': 'the note could not be written (%s)' % e.strerror}, 503)
        except ValueError as e:
            return self.send_json({'ok': False, 'error': str(e)}, 400)
        return self.send_json({'ok': True, 'note': rec})

    def send_made(self, body, packed, etag, ctype):
        """An answer made once per version (BODY, its gzip PACKED, its ETAG): a 304 for a browser that has it, gzip
        when the browser takes it."""
        sent = [t.strip() for t in (self.headers.get('If-None-Match') or '').split(',')]
        if etag in sent:
            self.send_response(304)
            self.send_header('ETag', etag)
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            return
        gzip_ok = 'gzip' in (self.headers.get('Accept-Encoding') or '')
        out = packed if gzip_ok else body
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(out)))
        self.send_header('ETag', etag)
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Vary', 'Accept-Encoding')
        if gzip_ok:
            self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        self.wfile.write(out)

    # THE PLAYTEST PAGE (amiwind-toolkit/playtest.html, tools/playtest_folder.py; TOOLKIT-PLAYTEST-LAUNCHER-75): the
    # server reads what the starter writes and writes only the two requests of a page, request.json and stop.json
    def playtest_view(self, parts, query=''):
        """The Playtest page's endpoints (GET): /playtest/config.json, /playtest/status.json (the starter's beat and the
        run waiting, running or ended last), /playtest/choices.json, /playtest/runs.json (the earlier runs),
        /playtest/log/<run>?from=N (whole lines of its game log from byte N; without it the last part), and the run's
        files, /playtest/run/<run>/game.log and /playtest/run/<run>/recording, and after a failure (docs/FAILURE_CLIPS.md)
        /playtest/run/<run>/failure-first-stall, failure-final, failure-map, failure-notice and failure-text."""
        folder = Handler.playtest_dir
        if parts == ['config.json']:
            return self.send_json({'ok': True, 'folder': folder is not None, 'pause_ms': list(playtest_folder.PAUSE_MS),
                                   'human_ms': playtest_folder.HUMAN_MS,
                                   'make': 'python3 tools/toolkit_serve.py --playtest DIR --live LIVE'})
        if folder is None:
            return self.send_json({'ok': False, 'error': 'no starter is set up (start the server with --playtest DIR)'}, 404)
        try:
            if parts == ['status.json']:
                return self.send_json(playtest_folder.status(folder, Handler.live_folder()))
            if parts == ['choices.json']:
                return self.send_json(dict({'ok': True}, **playtest_folder.read_choices(folder)))
            if parts == ['runs.json']:
                return self.send_json({'ok': True, 'runs': playtest_folder.earlier(folder)})
            if len(parts) == 2 and parts[0] == 'log':
                return self.send_json(playtest_folder.read_log(folder, parts[1], int_param(query, 'from', None, 0, 1 << 40)))
            if len(parts) == 3 and parts[0] == 'run' and parts[2] in (playtest_folder.LOG, 'recording'):
                f = playtest_folder.run_file(folder, parts[1], parts[2])
                return self.send_ranged(f, playtest_folder.RECORDINGS.get(f.name, 'text/plain; charset=utf-8'))
            if len(parts) == 3 and parts[0] == 'run' and parts[2] in playtest_folder.FAILURE_FILES:
                f = playtest_folder.run_file(folder, parts[1], parts[2])
                return self.send_ranged(f, playtest_folder.FAILURE_FILES[parts[2]][1])
        except playtest_folder.Refused as e:
            return self.send_json({'ok': False, 'error': str(e)}, e.status)
        except ValueError as e:
            return self.send_json({'ok': False, 'error': str(e)}, 400)
        except OSError:
            return self.send_json({'ok': False, 'error': 'unreadable'}, 503)
        return self.send_json({'ok': False, 'error': 'unknown'}, 404)

    def playtest_ask(self, what):
        """POST /playtest/start, /playtest/retry and /playtest/stop (WHAT), behind the Faces write's own guard
        (page_write_refusal): playtest_folder checks the body against the starter's list, the ranges and (a retry) the
        ended run's failure notice, and writes request.json or stop.json. Answers the run's id."""
        try:
            length = int(self.headers.get('Content-Length') or -1)
        except ValueError:
            length = None
        most = playtest_folder.POST_MAX
        refused = page_write_refusal(self.headers, self.server.server_address[0], length, 'a ' + what, most)
        if refused:
            if length and 0 < length <= most:
                self.rfile.read(length)                 # read and dropped: the answer reaches the page before the close
            return self.send_json({'ok': False, 'error': refused[1]}, refused[0])
        raw = self.rfile.read(length)
        if Handler.playtest_dir is None:
            return self.send_json({'ok': False, 'error': 'no starter is set up (start the server with --playtest DIR)'}, 404)
        try:
            body = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            return self.send_json({'ok': False, 'error': 'the %s is not JSON' % what}, 400)
        try:
            with Handler.playtest_lock:
                run = {'start': playtest_folder.start, 'retry': playtest_folder.retry,
                       'stop': playtest_folder.stop}[what](Handler.playtest_dir, body)
        except playtest_folder.Refused as e:
            return self.send_json({'ok': False, 'error': str(e)}, e.status)
        except OSError as e:
            return self.send_json({'ok': False, 'error': 'the %s could not be written (%s)' % (what, e.strerror)}, 503)
        return self.send_json({'ok': True, 'run': run})

    def do_POST(self):
        """The server's writes: the Faces page's ranking (POST /faces/rankings.json, with --faces) and the Playtest page's
        start, retry and stop (POST /playtest/start, /playtest/retry and /playtest/stop, with --playtest). Besides them, a
        relay's live stream
        (POST /live/feed/<session>), kept in memory only. A POST to /tracker/ answers 404: the Dev Tracker takes nothing
        (read only). Any other POST is refused (405); PUT, DELETE and the other methods are not served at all."""
        parts = [p for p in unquote(urlsplit(self.path).path).split('/') if p]
        if parts and parts[0] == 'tracker':
            return self.tracker_post(parts[1:])
        if parts == ['faces', 'rankings.json']:
            return self.faces_save()
        if len(parts) == 3 and parts[:2] == ['live', 'feed']:
            return self.live_feed_take(parts[2])
        if parts in (['playtest', 'start'], ['playtest', 'retry'], ['playtest', 'stop']):
            return self.playtest_ask(parts[1])
        if self.map_post(parts):
            return None
        return self.send_json({'ok': False, 'error': 'read only: the only writes are the Faces page\'s ranking, the '
                               'Playtest page\'s start, retry and stop and the Map page\'s paths, examples, place '
                               'proposals and route checks'}, 405)

    def map_writer(self):
        """True when this browser may write the Map page's paths: this machine, or one the Dev Tracker's access lets
        write (--maintainer-dir with --maintainer-allow or --maintainer-local)."""
        peer = self.tracker_peer()
        if peer in ('127.0.0.1', '::1') or peer.startswith('127.') or peer == '::ffff:127.0.0.1':
            return True
        return bool(Handler.tracker_access and self.tracker_may())

    def map_service_made(self):
        if Handler.map_service is None:
            Handler.map_service = map_serve.MapService(map_serve.Folders(settings=default_settings()),
                                                       refusal=page_write_refusal, may_write=Handler.map_writer)
        return Handler.map_service

    def map_post(self, parts):
        """POST /map-paths/save, /map-inbox/example, /map-inbox/path, /map-inbox/comment, /map-inbox/place and
        /map-route/check (tools/map_serve.py); False for others."""
        if not parts or parts[0] not in ('map-paths', 'map-route', 'map-inbox'):
            return False
        if not self.map_service_made().post(self, parts):
            self.send_json({'ok': False, 'error': 'unknown'}, 404)
        return True

    def do_GET(self):
        split = urlsplit(self.path)
        path = unquote(split.path)
        if path in ('/', '/index.html'):
            self.send_response(302); self.send_header('Location', '/amiwind-toolkit/index.html?served=1'); self.end_headers(); return
        parts = [p for p in path.split('/') if p]
        if any(p in ('..', '.') or '\\' in p for p in parts):
            return self.send_error(400)
        if parts and parts[0] == 'monitor':
            return self.monitor(parts[1:], split.query)
        if parts and parts[0] == 'mesh':
            return self.mesh(parts[1:], split.query)
        if parts and parts[0] == 'gallery':
            return self.gallery_view(parts[1:], split.query)
        if parts and parts[0] == 'live':
            return self.live_view(parts[1:])
        if parts and parts[0] == 'faces':
            return self.faces_view(parts[1:])
        if parts and parts[0] == 'playtest':
            return self.playtest_view(parts[1:], split.query)
        if parts and parts[0] == 'tracker':
            return self.tracker_view(parts[1:])
        if parts == ['api', 'now']:
            return self.now_view()
        if parts and parts[0] in ('game-map', 'map-paths', 'map-runs', 'map-route', 'map-issues', 'map-inbox',
                                  'map-library'):
            return self.map_service_made().get(self, parts, split.query)
        if len(parts) == 2 and parts[0] == 'amiwind-toolkit' and parts[1] in INCLUSION_FILES:
            return self.send_inclusion(parts[1])
        if parts == ['amiwind-toolkit', 'version.json']:
            return self.send_json(self.current_stamp())
        if parts == ['amiwind-toolkit', 'server.json']:      # which process serves (--reuse-running, --replace-running)
            info = getattr(self, 'server_info', None)
            return self.send_json(info, 200) if info else self.send_error(404)
        if len(parts) == 2 and parts[0] == 'amiwind-toolkit' and parts[1].endswith(('.html', '.js')):
            return self.send_toolkit_file('amiwind-toolkit/' + parts[1])
        if parts == ['docs', 'chim', 'CHIM_PROGRESS_MAP.md']:      # the legend's "what do these colours mean?" guide, shown as text
            p = ROOT / 'docs' / 'chim' / 'CHIM_PROGRESS_MAP.md'
            return self.send_bytes(p.read_bytes(), 'text/plain; charset=utf-8') if p.is_file() else self.send_error(404)
        if len(parts) == 3 and parts[:2] == ['resources', 'media'] and parts[2].endswith('.png'):
            return self.send_file(ROOT / 'resources' / 'media' / parts[2])
        if parts == ['data', METRICS_FILE]:
            return self.send_bytes(self.metrics, 'application/json') if self.metrics else self.send_error(404)
        if len(parts) == 2 and parts[0] == 'data' and parts[1] in PROGRESS_FILES:
            f = self.progress_dir / PROGRESS_SOURCES[parts[1]] if self.progress_dir else None
            return self.send_validated(f, PROGRESS_FILES[parts[1]]) if f and f.is_file() else self.send_error(404)
        if parts == ['data', 'progress-stamp.json']:
            f = self.progress_dir / PROGRESS_SOURCES['cell-progress.json'] if self.progress_dir else None
            return self.send_json({'ok': True, 'etag': file_etag(f)} if f and f.is_file() else {'ok': False}, 200 if f and f.is_file() else 404)
        # Optional files answer 204 (nothing) when absent, so the browser console shows no 404 for them.
        if parts == ['data', REFERENCE_FILE]:
            return self.send_file(self.reference) if self.reference else self.send_nothing()
        if parts == ['data', 'live-status.json']:
            f = self.progress_dir / PROGRESS_SOURCES['live-status.json'] if self.progress_dir else None
            return self.send_bytes(f.read_bytes(), 'application/json') if f and f.is_file() else self.send_nothing()
        if parts == ['data', CELLS_FILE] and not (self.data_dir and (self.data_dir / CELLS_FILE).is_file()):
            # the Local view's terrain and placements: beside the tracker data when --data has none (a served Toolkit
            # whose data folder holds only the tracker still draws the cell; TOOLKIT-LOCAL-CHIM-CELL-NO-MAP-67)
            f = self.progress_dir / CELLS_FILE if self.progress_dir else None
            return self.send_validated(f, 'application/json') if f and f.is_file() else self.send_error(404)
        if len(parts) == 2 and parts[0] == 'data' and parts[1] in DATA_FILES and self.data_dir:
            return self.send_file(self.data_dir / parts[1])
        if parts == ['data', 'newest-build.json']:
            return self.send_json(newest_delivered(self.results_dir))
        if parts == ['build', 'config.json']:
            root = self.build_root()
            return self.send_json(served_build_info(root)) if root else self.send_json({'ok': False, 'error': 'no served build'}, 404)
        if parts == ['build', 'room-faces.json']:
            # the drawn faces of every room of the served build and its heaviest models (the rooms heatmap)
            root = self.build_root()
            if not root:
                return self.send_json({'ok': False, 'error': 'no served build'}, 404)
            return self.send_json(self.room_faces(root))
        if parts in (['build', 'cell-maps.json'], ['build', 'rooms.json']):
            # the frame and frame maps that hold each exterior cell, and the built room of each interior cell, of the served
            # build (the World Map's Show in 3D and its room tiles' 3D buttons)
            root = self.build_root()
            if not root:
                return self.send_json({'ok': False, 'error': 'no served build'}, 404)
            return self.send_json(self.cell_maps(root)['cells' if parts[1] == 'cell-maps.json' else 'rooms'])
        maps_dir = self.maps_folder()
        if parts == ['maps', 'index.json']:
            # x.bsp and the CHIM frame maps x.chim (tools/map_files.py): one name each
            from map_files import map_files
            names = sorted({p.stem.lower() for p in map_files(maps_dir)}) if maps_dir else []
            return self.send_bytes(json.dumps(names).encode(), 'application/json')
        worlds = self.worlds()
        if parts == ['chim-world', 'index.json']:
            return self.send_json(sorted(worlds))
        if len(parts) >= 3 and parts[0] == 'chim-world' and parts[1] in worlds:
            # a file of a served CHIM world (the Polycount inspector's ?world=/chim-world/NAME/), never outside it
            root = worlds[parts[1]]
            f = root.joinpath(*parts[2:]).resolve()
            return self.send_file(f) if f.is_relative_to(root) else self.send_error(400)
        from map_files import is_map_name
        if len(parts) == 2 and parts[0] == 'maps' and is_map_name(parts[1]) and maps_dir:
            # a map by name, resolved as the engine does (a frame map's .chim when there is one)
            from map_files import map_file, map_stem
            return self.send_file(map_file(maps_dir, map_stem(parts[1])))
        self.send_error(404)


def load_metrics(path):
    """The Map metrics layer as bytes: a layer file as is, a metrics table converted."""
    import world_metrics
    return world_metrics.dumps(world_metrics.load_any(path)).encode('utf-8')


def progress_folder(path):
    """The tracker folder for --progress: a folder, or the cell-progress.json inside it."""
    path = path.resolve()
    return path.parent if path.is_file() else path


TRANSIENT_SOCKET_ERRNOS = {errno.ENOBUFS, errno.ENFILE, errno.EMFILE}
TRANSIENT_SOCKET_WINERRORS = {10055, 10024}         # WSAENOBUFS, WSAEMFILE


def transient_socket_error(exc):
    """True when an OSError from the server's select loop is a passing shortage of socket buffers or file handles
    (the host busy with builds), after which serving can simply go on (TOOLKIT-SERVE-SOCKET-BUFFER-57)."""
    return (getattr(exc, 'winerror', None) in TRANSIENT_SOCKET_WINERRORS
            or getattr(exc, 'errno', None) in TRANSIENT_SOCKET_ERRNOS)


class StallHook:
    """--on-stall: asks the builds reader for its runs every INTERVAL s and runs COMMAND + [run, state, reason] once per
    stall incident (a run's stall block leaving "ok"; the same run, state and start is one incident)."""
    INTERVAL = 30

    def __init__(self, builds, command, runner=None):
        self.builds, self.command = builds, list(command)
        self.runner = runner or (lambda argv: subprocess.run(argv, timeout=120, capture_output=True))
        self.seen = set()

    def check(self):
        answer = self.builds.ask({'op': 'runs'}) or {}
        fired = []
        for run in answer.get('runs') or ():
            stall = run.get('stall') or {}
            if stall.get('state') in (None, 'ok'):
                continue
            key = (run.get('run'), stall.get('state'), stall.get('since'))
            if key in self.seen:
                continue
            self.seen.add(key)
            argv = self.command + [str(run.get('run')), str(stall['state']), str(stall.get('reason') or '')]
            try:
                self.runner(argv)
            except (OSError, subprocess.SubprocessError) as exc:
                print('Stall hook failed: %s' % exc, flush=True)
            fired.append(argv)
        return fired

    def loop(self):
        while True:
            try:
                self.check()
            except Exception as exc:  # noqa: BLE001 - the hook never stops the Toolkit
                print('Stall hook: check failed: %s' % exc, flush=True)
            time.sleep(self.INTERVAL)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--data', type=Path)
    p.add_argument('--build', type=Path, help='your own build folder: loads its toolkit/cell-progress.json (and layers)')
    p.add_argument('--reference', type=Path, help='the project reference progress file (default: the repository copy)')
    p.add_argument('--maps', type=Path)
    p.add_argument('--metrics', type=Path, help='Map metrics layer, or a world estimate metrics.json/.csv')
    p.add_argument('--progress', type=Path, help='CHIM Progress Tracker folder (tools/cell_progress.py --out) or its cell-progress.json')
    p.add_argument('--serial-logs', type=Path, help='Serial: private transcript and timeline folder')
    serial_target = p.add_mutually_exclusive_group()
    serial_target.add_argument('--serial-port', type=int, help='Serial: emulator TCP serial port on 127.0.0.1')
    serial_target.add_argument('--serial-device', help='Serial: dedicated Linux tty')
    p.add_argument('--builds', type=Path, help='Monitor: the folder holding your build runs')
    p.add_argument('--monitor-docker', metavar='VOLUME[:PATH]',
                   help='Monitor: builds in a Docker volume (default PATH build), read by a read-only container')
    p.add_argument('--monitor-image', default=DOCKER_DEFAULT_IMAGE, help='Monitor: the image that runs the reader')
    p.add_argument('--docker', default='docker', help='Monitor: the docker executable')
    p.add_argument('--builds-command', help='Monitor: a command that runs tools/monitor_read.py --serve where the builds are')
    p.add_argument('--bind', default='127.0.0.1', help='listen address (default 127.0.0.1, this machine only)')
    p.add_argument('--results', type=Path, help='Monitor: master builder results (aw-result-1 JSON)')
    p.add_argument('--console-logs', type=Path, help='Monitor: master builder console logs (<run>.console.log)')
    p.add_argument('--step-times', type=Path, help='Monitor: a step-time ledger (JSON lines, one per step start and end), '
                                                   'served as /monitor/steps.json')
    p.add_argument('--build-eta-history', type=Path,
                   help='Monitor, with --console-logs: the builds\' stage history (tools/build_eta.py history --out '
                        'FILE); /monitor/build-eta.json estimates each newest build from its own plan and progress and '
                        'checks a finished one against its real time')
    p.add_argument('--machine-jobs', action='store_true',
                   help='Monitor: also list the gates, test sessions and other jobs using the machine (containers named '
                        'amiwind-gate-*, aw-*, aw-pregate-*) with their cores, read with one `docker stats --no-stream`')
    p.add_argument('--machine-io', action='store_true',
                   help='Monitor, with --machine-jobs: also each listed container\'s read and write rates and its own '
                        'strips, read with one fixed grep of its /proc and cgroup counters inside it (docker exec), at most '
                        'every %d s per container and only while a page shows the machine view' % MACHINE_IO_EVERY)
    p.add_argument('--machine-hwinfo', type=Path, metavar='FILE',
                   help='Monitor, with --machine-jobs: also the whole computer\'s CPU use from a HWiNFO sensor log (CSV) '
                        'you give: the newest row\'s "Total CPU Usage" column with its age (a log not written for 2 '
                        'minutes is shown as stale). Reads only the header line and the last 16 KB of the file; default off')
    p.add_argument('--machine-records', metavar='PREFIX=DIR',
                   help='Monitor, with --machine-jobs: the job records of the listed containers, so a row click shows '
                        'what each one does: a container named PREFIX + JOB has its record at DIR/JOB.json (a JSON object '
                        'with "what", "started", "tickets", "brief", "started_by", "branch", "base" and "no_ticket"); the '
                        'record wins over the container\'s labels. Read only, again when a record changes; default off')
    p.add_argument('--machine-services', type=Path, metavar='FILE',
                   help='Monitor, with --machine-jobs: a services list (JSON {"services": [{"name", "why", "container", '
                        '"ticket", "idle_minutes"}]}) whose entry with a container\'s name gives that container\'s line, '
                        'its tickets and its own idle limit. Read only; default off')
    p.add_argument('--machine-gates', type=Path, metavar='DIR',
                   help='Monitor, with --machine-jobs: the folder the gate writes its records into (claim-N/owner, '
                        'par-N-repo.out), so a gate container shows the branch and the commit it gates and the tickets of '
                        'the work items naming that branch (--tracker-todo). Read only; default off')
    p.add_argument('--machine-idle-minutes', type=float, metavar='M',
                   help='Monitor, with --machine-io: a container with no activity (no more than %.2f cores, no byte read '
                        'or written) for M minutes, watched at least that long, is shown idle in red; default the settings '
                        'file\'s "machine_idle_minutes", else %d' % (machine_what.ACTIVE_CORES, MACHINE_IDLE_MINUTES))
    p.add_argument('--mesh-cache', type=Path, help='Mesh Compare: a folder of mesh exports (tools/mesh_export.py --out)')
    p.add_argument('--mesh-data-files', type=Path, help='Mesh Compare: your own Data Files, to export meshes into --mesh-cache')
    p.add_argument('--mesh-docker', metavar='IMAGE', help='Mesh Compare: export in a throwaway container of this image')
    p.add_argument('--chim-world', action='append', default=[], metavar='NAME=DIR',
                   help="a build's chim-world folder, served read-only at /chim-world/NAME/ (repeatable); the Polycount "
                        'inspector opens it with map-inspector.html?world=/chim-world/NAME/ (memory heatmap from its '
                        'chim-heap.json)')
    p.add_argument('--served-build', type=Path, metavar='DIR',
                   help="a delivered build's outputs (maps/, chim/, chimi/, SERVED-BUILD.json), or a folder of such copies "
                        '(the newest is served, and a new one is picked up without a restart): the World Map and the '
                        'Polycount inspector open it by default')
    p.add_argument('--follow', type=Path, metavar='RECORD',
                   help='follow the newest published line: a JSON record with "head" (a commit of this repository) and '
                        '"working_version"; the Toolkit pages are served from that commit and the pages reload by '
                        'themselves when it moves. Without it the checkout itself is served and the version stamp '
                        'follows its own HEAD (the pages reload when the repository moves)')
    p.add_argument('--on-stall', metavar='COMMAND',
                   help='Monitor: run COMMAND once per stall incident of a build (state slow, under-cores or stalled in '
                        'its build-progress.json), with the run name, the state and the reason as its last three '
                        'arguments; the page shows its stall banner without it')
    p.add_argument('--gallery', type=Path, metavar='INDEX',
                   help='the progress gallery (amiwind-toolkit/gallery.html): an index of your own stills and clips '
                        '(aw-gallery-index-1, docs/AMIWIND_TOOLKIT.md "Gallery"), read again whenever it changes')
    p.add_argument('--gallery-media', metavar='[NAME=]DIR', action='append',
                   help='the folder the gallery\'s stills and clips are in (read only); its stills and clips without an '
                        'entry are listed as unindexed. Repeat as NAME=DIR for extra folders, named @NAME/ in the index')
    p.add_argument('--gallery-days', type=float, default=3.0,
                   help='a still or clip without an entry is listed as unindexed when it changed in this many days (3)')
    p.add_argument('--live', type=Path, metavar='DIR',
                   help='the Live Feed (amiwind-toolkit/live.html): the folder your scripted sessions write their status '
                        'and newest picture into (tools/live_feed.py, docs/LIVE_FEED.md), read only; without it, the '
                        'settings file\'s "live" folder (tools/live_feed.py settings --live DIR)')
    p.add_argument('--live-keep-hours', type=float, default=live_feed.KEEP_HOURS, metavar='H',
                   help='the Live Feed lists a session until its status has not moved for H hours (default %g)'
                        % live_feed.KEEP_HOURS)
    p.add_argument('--settings', type=Path, metavar='FILE',
                   help='without --gallery (or --live): the settings file whose gallery (or live folder) is served (default '
                        '~/.amiwind-toolkit/settings.json), read again when it changes; the server never writes it: '
                        'tools/gallery_index.py settings --index INDEX --media-root DIR sets the gallery there, '
                        'tools/live_feed.py settings --live DIR the live folder')
    p.add_argument('--gallery-posters', type=float, metavar='SECONDS',
                   help='the gallery\'s previews: the server makes the missing ones itself, looking again every SECONDS '
                        'after a change (default %g, or "gallery_posters": {"every": S} in the settings file); 0 = off '
                        '(previews then come only from tools/gallery_index.py posters)' % Handler.POSTERS_EVERY)
    p.add_argument('--gallery-poster-jobs', type=int, metavar='N',
                   help='previews made at once (default half the cores, or "gallery_posters": {"jobs": N})')
    p.add_argument('--gallery-ffmpeg', metavar='PATH', help='the ffmpeg that makes the previews (default: on the PATH)')
    p.add_argument('--faces', type=Path, metavar='SET',
                   help='the Faces page (amiwind-toolkit/faces.html): a set folder holding faces.json (tools/'
                        'face_gallery.py collect) and its stills; ranks and marks are saved into SET/rankings.json')
    p.add_argument('--faces-reference', type=Path, metavar='DIR',
                   help='the Faces page: reference stills named by record id (fargoth.png), shown beside each character')
    p.add_argument('--faces-who', default='reviewer', metavar='NAME',
                   help='the Faces page: who the saved ranks and marks are recorded as (default: reviewer)')
    p.add_argument('--playtest', type=Path, metavar='DIR',
                   help='the Playtest page (amiwind-toolkit/playtest.html): the folder it shares with a starter of your own '
                        '(docs/PLAYTEST_PAGE.md); a start, a retry and a stop asked for on the page are written there, '
                        'and the starter\'s state, game log, recording and a failed run\'s clips and notice are shown')
    p.add_argument('--tracker-register', type=Path, metavar='DIR',
                   help='the Dev Tracker (amiwind-toolkit/tracker.html): another register folder (bugs.json, '
                        'families.json and the ID.md report pages) instead of the repository\'s docs/bugs, with '
                        'the frozen archives under its own archive/ when it has them, read under the register\'s '
                        'file names and in its order')
    p.add_argument('--tracker-todo', type=Path, metavar='FILE',
                   help='the Dev Tracker: work items of your own beside the bugs, a JSON file in the format '
                        'aw-dev-tracker-todo-1 (tools/dev_tracker.py; docs/DEV_TRACKER.md), read again whenever it '
                        'changes; its folder must exist, the file need not exist yet')
    p.add_argument('--stalemate-file', type=Path, metavar='FILE',
                   help='the Dev Tracker: the stalemate review from FILE instead of the register\'s own stalemate.json '
                        '(schema aw-stalemate-public-1, tools/dev_tracker.py; docs/DEV_TRACKER.md); read again whenever '
                        'it changes; its folder must exist, the file need not yet')
    p.add_argument('--maintainer-dir', type=Path, metavar='DIR',
                   help='the Dev Tracker: the maintainer\'s notes folder (docs/DEV_TRACKER.md); without it the page is '
                        'read only')
    p.add_argument('--maintainer-allow', action='append', default=[], metavar='NET',
                   help='with --maintainer-dir: a network (CIDR) whose browsers may write notes with the access key')
    p.add_argument('--maintainer-local', action='append', default=[], metavar='ADDR',
                   help='with --maintainer-dir: an address only this machine reaches the server from, taken as this machine')
    p.add_argument('--public-version-file', type=Path, metavar='FILE',
                   help='with --maintainer-dir: the latest public version every note records (default: VERSION)')
    p.add_argument('--line-version-file', type=Path, metavar='FILE',
                   help='with --maintainer-dir: also the version of the line being made, recorded beside it')
    p.add_argument('--stamp-zone', metavar='NAME', help='with --maintainer-dir: the time zone of the notes\' stamps')
    p.add_argument('--review-contract', type=Path, metavar='FILE',
                   help='with --maintainer-dir: the reviews\' outcomes and why rule from this file')
    p.add_argument('--now-extra', type=Path, metavar='FILE',
                   help='the header\'s NOW RUNNING panel: lines of your own, one JSON object per line ({"kind", "text"}, '
                        'optional "detail", "link", "page", "since", "until"), read again when the file changes')
    p.add_argument('--game-map', type=Path, metavar='DIR',
                   help='the Map page: the folder tools/game_map.py made (index.json, maps/ID/), read only; without '
                        'it the settings file\'s (python3 tools/map_serve.py settings --game-map DIR)')
    p.add_argument('--map-inbox', type=Path, metavar='DIR',
                   help='the Map page\'s inbox: saved paths and their index.txt, examples, committed paths, comments '
                        'and place proposals (saved/, examples/, paths/, comments/, places/); a folder inside a git '
                        'checkout is refused; without it the settings file\'s, else ~/.amiwind-toolkit/map/inbox')
    p.add_argument('--map-notify', type=Path, metavar='FILE',
                   help='the Map page: an events file (JSON lines, {t, at, source, kind, text}) that gets one line for '
                        'every file the page writes; without it the settings file\'s, else none')
    p.add_argument('--map-library', type=Path, metavar='DIR',
                   help='the Map page: the waypoint library it draws, read only (default this checkout\'s '
                        'tests/macros/waypoints)')
    p.add_argument('--map-runs', type=Path, metavar='DIR',
                   help='the Map page: run folders holding a trail.json (aw-run-trail-1), drawn as recorded movement')
    p.add_argument('--map-route-image', metavar='IMAGE',
                   help='the Map page\'s route check: tools/map_route_check.py in a throwaway container of IMAGE')
    p.add_argument('--map-route-data', type=Path, metavar='DIR', help='the route check: your Data Files')
    p.add_argument('--map-route-builds', type=Path, metavar='DIR',
                   help='the route check: a folder of build runs, each with its chim-world')
    p.add_argument('--map-route-volume', metavar='VOLUME[:PATH]',
                   help='the route check: build runs kept in a Docker volume (PATH: the folder of runs inside it)')
    p.add_argument('--map-route-timeout', type=float, default=map_serve.ROUTE_TIMEOUT, metavar='SECONDS',
                   help='the route check: the longest one check may take (%d)' % map_serve.ROUTE_TIMEOUT)
    p.add_argument('--map-route-masters', metavar='LIST',
                   help='the route check: the masters the build was made with (AMIWIND_MASTERS, a comma list)')
    p.add_argument('--port', type=int, default=8031)
    p.add_argument('--open', action='store_true', help='open the toolkit in your browser')
    p.add_argument('--follow-checkout', action='store_true',
                   help='with --follow RECORD: run the server from the checkout of this repository (git worktree list) '
                        "that has the record's head checked out, and start it again there when the head moves; without "
                        'such a checkout this one serves until one appears')
    p.add_argument('--follow-every', type=float, default=toolkit_supervisor.FOLLOW_EVERY, metavar='SECONDS',
                   help='--follow-checkout: how often the record is read (30)')
    p.add_argument('--follow-skip', action='append', default=[], metavar='TEXT',
                   help='--follow-checkout: never serve a checkout whose path contains TEXT (repeatable; throwaway copies)')
    p.add_argument('--follow-prefer', action='append', default=[], metavar='SUFFIX',
                   help='--follow-checkout: of several checkouts at the head, the one whose folder name ends in SUFFIX '
                        "(repeatable, in order; the record's own \"worktree\" comes first)")
    p.add_argument('--require-contains', metavar='REF',
                   help='serve only a checkout whose HEAD holds REF (for example origin/main) as a commit, or its tree in '
                        'its last 5000 commits; with --follow-checkout another checkout is not moved to')
    p.add_argument('--reuse-running', action='store_true',
                   help='exit at once when a Toolkit server of this checkout with the same options already answers on '
                        'the port')
    p.add_argument('--replace-running', action='store_true',
                   help='stop the Toolkit server answering on the port first (its /amiwind-toolkit/server.json names its '
                        'process); with --instances also every other server registered there, so only this one runs')
    p.add_argument('--instances', type=Path, metavar='DIR',
                   help='register this server in DIR (toolkit-PORT.json: its process, port and checkout), for '
                        '--replace-running')
    p.add_argument('--progress-stale-hours', type=float, default=6.0, metavar='H',
                   help='with --progress and --results: warn at start when the tracker data is more than H hours older '
                        'than the newest build result (0: never)')
    argv = list(sys.argv[1:] if argv is None else argv)
    a = p.parse_args(argv)
    if a.machine_io and not a.machine_jobs:
        p.error('--machine-io needs --machine-jobs (it reads the containers the machine view lists)')
    if a.machine_hwinfo and not a.machine_jobs:
        p.error('--machine-hwinfo needs --machine-jobs (it adds a figure to the machine view)')
    if (a.machine_records or a.machine_services or a.machine_gates) and not a.machine_jobs:
        p.error('--machine-records, --machine-services and --machine-gates need --machine-jobs (they describe the jobs '
                'it lists)')
    if a.machine_idle_minutes is not None and not a.machine_io:
        p.error('--machine-idle-minutes needs --machine-io (the activity comes from its readings)')
    if a.machine_idle_minutes is not None and not idle_minutes_of(a.machine_idle_minutes):
        p.error('--machine-idle-minutes wants minutes from 1 to %d' % machine_what.IDLE_MINUTES_MAX)
    if a.machine_gates and not a.machine_gates.is_dir():
        p.error('--machine-gates wants an existing folder (the one the gate writes its records into): %s' % a.machine_gates)
    machine_records = None
    if a.machine_records:
        try:
            machine_records = machine_what.records_option(a.machine_records)
        except ValueError as e:
            p.error(str(e))
    if a.machine_services and not a.machine_services.is_file():
        p.error('--machine-services wants an existing file (a JSON services list): %s' % a.machine_services)
    if a.follow_checkout:
        if not a.follow:
            p.error('--follow-checkout needs --follow RECORD')
        if a.reuse_running:
            p.error('--reuse-running does not go with --follow-checkout (the follower always starts its server; '
                    'use --replace-running)')
        return follow_checkout(p, a, argv)
    if a.follow_skip or a.follow_prefer or a.follow_every != toolkit_supervisor.FOLLOW_EVERY:
        p.error('--follow-every, --follow-skip and --follow-prefer need --follow-checkout')
    if a.gallery_media and not a.gallery:
        p.error('--gallery-media needs --gallery INDEX')
    gallery_main, gallery_named = None, {}
    if a.gallery:
        import monitor_read
        try:
            gallery_main, gallery_named = monitor_read.media_roots(a.gallery_media)
        except monitor_read.Refused as e:
            p.error('--gallery-media: %s' % e)
        for folder in [gallery_main] + list(gallery_named.values()):
            if folder and not Path(folder).is_dir():
                p.error('--gallery-media wants an existing folder: %s' % folder)
        Handler.gallery = monitor_read.Gallery(a.gallery, gallery_main, gallery_named)
        Handler.gallery_days = max(0.0, a.gallery_days)
        Handler.gallery_fixed = True
        if gallery_main:
            Handler.gallery_files = GalleryFiles(gallery_main, gallery_named)
            threading.Thread(target=Handler.gallery_files.loop, name='toolkit-gallery-scan', daemon=True).start()
    else:
        # no --gallery: the one the settings file names (tools/gallery_index.py settings), if there is one and it still
        # exists; the file is read again when it changes
        Handler.gallery_settings = a.settings or default_settings()
        Handler.gallery_days = max(0.0, a.gallery_days)
        Handler.follow_settings()
    if a.live:
        if not a.live.is_dir():
            p.error('--live wants an existing folder (the live folder your sessions write into): %s' % a.live)
        Handler.live_dir, Handler.live_fixed, Handler.live_settings = a.live.resolve(), True, None
    else:
        # no --live: the folder the settings file names (tools/live_feed.py settings), read again when it changes
        Handler.live_dir, Handler.live_fixed, Handler.live_settings = None, False, a.settings or default_settings()
        Handler.live_looked = Handler.live_seen = None
        Handler.live_folder()
    Handler.live_keep_hours = a.live_keep_hours
    build_progress = build_data = None
    if a.build:
        build_progress, build_data = build_folders(a.build)
        if not build_progress:
            p.error('no toolkit/cell-progress.json found under %s (build with the CHIM builder, or run cell_progress.py ingest)' % a.build)
    data = a.data or build_data
    monitor = a.builds or a.builds_command or a.monitor_docker or a.results or a.console_logs or a.machine_jobs
    Handler.machine_docker = a.docker if a.machine_jobs else None
    Handler.machine_io = MachineIo(a.docker) if a.machine_io else None
    Handler.machine_cpu = MachineCpu() if a.machine_jobs else None
    Handler.machine_hwinfo = a.machine_hwinfo if a.machine_jobs else None
    # what each listed container does: its labels always (the one `docker ps` of a refresh), the records and the
    # services list when given (CONTAINER-DESCRIPTION-IN-TOOLKIT-77)
    Handler.machine_what = machine_what.Describer(
        a.docker, records=machine_records,
        services=machine_what.Services(a.machine_services.resolve()) if a.machine_services else None,
        gates=machine_what.Gates(a.machine_gates.resolve()) if a.machine_gates else None,
        branch_tickets=machine_branch_tickets if a.tracker_todo else None) if a.machine_jobs else None
    # the activity's idle limit: this option, else the settings file's machine_idle_minutes, else 30 minutes
    Handler.machine_idle_minutes = a.machine_idle_minutes
    Handler.machine_settings = a.settings or default_settings()
    worlds = {}
    for item in a.chim_world:
        name, sep, folder = item.partition('=')
        if not sep or not name or '/' in name or name in ('.', '..') or not Path(folder).is_dir():
            p.error('--chim-world wants NAME=DIR with an existing folder: %s' % item)
        worlds[name] = Path(folder).resolve()
    Handler.chim_worlds = worlds
    if a.served_build and not a.served_build.is_dir():
        p.error('--served-build wants an existing folder: %s' % a.served_build)
    Handler.served_build = a.served_build.resolve() if a.served_build else None
    if a.faces and not a.faces.is_dir():
        p.error('--faces wants an existing folder (the set tools/face_gallery.py collect wrote): %s' % a.faces)
    if a.faces_reference and (not a.faces or not a.faces_reference.is_dir()):
        p.error('--faces-reference wants --faces SET and an existing folder: %s' % a.faces_reference)
    if not re.match(r'^[^\x00-\x1f"<>]{1,60}$', a.faces_who):
        p.error('--faces-who: 1 to 60 printable characters')
    Handler.faces_dir = a.faces.resolve() if a.faces else None
    Handler.faces_reference = a.faces_reference.resolve() if a.faces_reference else None
    Handler.faces_who = a.faces_who
    if a.playtest and not a.playtest.is_dir():
        p.error('--playtest wants an existing folder (the one your starter writes its choices and state into): %s' % a.playtest)
    Handler.playtest_dir = a.playtest.resolve() if a.playtest else None
    if a.tracker_register and not (a.tracker_register / 'bugs.json').is_file():
        p.error('--tracker-register wants a register folder holding bugs.json: %s' % a.tracker_register)
    if a.tracker_todo and (a.tracker_todo.is_dir() or not a.tracker_todo.resolve().parent.is_dir()):
        p.error('--tracker-todo wants a file in an existing folder (the work-item file of docs/DEV_TRACKER.md): %s'
                % a.tracker_todo)
    if a.stalemate_file and (a.stalemate_file.is_dir() or not a.stalemate_file.resolve().parent.is_dir()):
        p.error('--stalemate-file wants a file in an existing folder (the stalemate file of docs/DEV_TRACKER.md "The '
                'stalemate review"): %s' % a.stalemate_file)
    if a.maintainer_dir and not a.maintainer_dir.is_dir():
        p.error('--maintainer-dir wants an existing folder (the maintainer\'s notes of docs/DEV_TRACKER.md): %s'
                % a.maintainer_dir)
    Handler.tracker_bugs = dev_tracker.BugTable(a.tracker_register) if a.tracker_register else None
    Handler.tracker_todo = dev_tracker.TodoFile(a.tracker_todo.resolve()) if a.tracker_todo else None
    Handler.tracker_stale = dev_tracker.StalemateFile(a.stalemate_file.resolve()) if a.stalemate_file else None
    Handler.tracker_notes = a.maintainer_dir.resolve() if a.maintainer_dir else None
    notes_only = [o for o, v in (('--maintainer-allow', a.maintainer_allow), ('--maintainer-local', a.maintainer_local),
                                 ('--public-version-file', a.public_version_file), ('--line-version-file', a.line_version_file),
                                 ('--stamp-zone', a.stamp_zone), ('--review-contract', a.review_contract)) if v]
    if notes_only and not a.maintainer_dir:
        p.error('%s need --maintainer-dir DIR' % ', '.join(notes_only))
    if Handler.tracker_notes:
        for o, f in (('--public-version-file', a.public_version_file), ('--line-version-file', a.line_version_file)):
            if f and not f.is_file():
                p.error('%s wants an existing file: %s' % (o, f))
        try:
            outcomes, why_for = tracker_notes.read_contract(a.review_contract)
            Handler.tracker_access = tracker_notes.Access(Handler.tracker_notes, a.maintainer_allow, a.maintainer_local)
            zone = tracker_notes.zone_named(a.stamp_zone)
        except (OSError, ValueError) as e:
            p.error(str(e))
        Handler.tracker_store = tracker_notes.NoteStore(
            Handler.tracker_notes, tracker_notes.Versions(a.public_version_file, a.line_version_file), zone, outcomes, why_for)
        Handler.tracker_token = secrets.token_urlsafe(24)
        if a.maintainer_allow:
            Handler.tracker_access.key()          # made now, so it is there to open; never printed
    route_options = [o for o, v in (('--map-route-data', a.map_route_data), ('--map-route-builds', a.map_route_builds),
                                    ('--map-route-volume', a.map_route_volume),
                                    ('--map-route-masters', a.map_route_masters)) if v]
    if route_options and not a.map_route_image:
        p.error('%s need --map-route-image IMAGE' % ', '.join(route_options))
    if a.game_map and not (a.game_map / 'index.json').is_file():
        p.error('--game-map wants the folder tools/game_map.py make wrote (it holds index.json): %s' % a.game_map)
    for option, folder in (('--map-inbox', a.map_inbox), ('--map-library', a.map_library), ('--map-runs', a.map_runs)):
        if folder and folder.exists() and not folder.is_dir():
            p.error('%s wants a folder: %s' % (option, folder))
    if a.map_notify and (a.map_notify.is_dir() or not a.map_notify.resolve().parent.is_dir()):
        p.error('--map-notify wants a file in an existing folder (the events file): %s' % a.map_notify)
    if a.map_inbox and map_serve.inside_git(a.map_inbox) is not None:
        p.error('--map-inbox: %s lies inside the checkout %s; give an inbox outside any checkout'
                % (a.map_inbox, map_serve.inside_git(a.map_inbox)))
    if a.map_library and not a.map_library.is_dir():
        p.error('--map-library wants an existing folder of .awpoint files: %s' % a.map_library)
    if a.map_runs and not a.map_runs.is_dir():
        p.error('--map-runs wants an existing folder of runs: %s' % a.map_runs)
    route = None
    if a.map_route_image:
        if not a.map_route_data or not a.map_route_data.is_dir():
            p.error('--map-route-image needs --map-route-data DIR (your Data Files, an existing folder)')
        if a.map_route_builds and not a.map_route_builds.is_dir():
            p.error('--map-route-builds wants an existing folder of build runs: %s' % a.map_route_builds)
        try:
            route = map_serve.RouteChecker(a.map_route_image, a.map_route_data, a.map_route_builds, a.map_route_volume,
                                           a.map_route_timeout, a.docker, name='aw-maproute-%d' % a.port,
                                           masters=a.map_route_masters)
        except ValueError as e:
            p.error(str(e))
    fixed = {k: v.resolve() for k, v in (('game_map', a.game_map), ('inbox', a.map_inbox), ('library', a.map_library),
                                         ('runs', a.map_runs), ('notify', a.map_notify)) if v}
    Handler.map_service = map_serve.MapService(map_serve.Folders(fixed, a.settings or default_settings()), route,
                                               refusal=page_write_refusal, may_write=Handler.map_writer)
    map_given = a.game_map or a.map_inbox or a.map_library or a.map_runs or a.map_notify or route
    if (a.serial_port is not None or a.serial_device) and not a.serial_logs:
        p.error('a serial target requires --serial-logs DIR')
    if a.serial_logs and a.bind not in ('127.0.0.1', 'localhost'):
        p.error('serve Serial only on 127.0.0.1')
    if (not a.serial_logs and not data and not a.build and not monitor and not a.mesh_cache and not worlds and not a.served_build
            and not a.gallery and not a.faces and not a.live and not a.playtest and not a.tracker_todo
            and not a.tracker_register and not a.stalemate_file and not map_given):
        p.error('give --data DIR or --build DIR (or --served-build DIR, the Monitor options --builds / --builds-command, '
                '--mesh-cache DIR, --gallery INDEX, --faces SET, --live DIR, --playtest DIR, --tracker-todo FILE or '
                'the Map\'s --game-map DIR)')
    if (a.mesh_data_files or a.mesh_docker) and not a.mesh_cache:
        p.error('--mesh-data-files and --mesh-docker need --mesh-cache DIR (where the exports go)')
    if a.mesh_docker and not a.mesh_data_files:
        p.error('--mesh-docker needs --mesh-data-files DIR')
    Handler.mesh_cache = a.mesh_cache.resolve() if a.mesh_cache else None
    if a.mesh_data_files:
        if not a.mesh_data_files.is_dir():
            p.error('--mesh-data-files: no such folder')
        try:
            Handler.mesh_exporter = MeshExporter(a.mesh_data_files, a.mesh_cache, a.mesh_docker, a.docker,
                                                 name='aw-toolkit-mesh-export-%d' % a.port if a.mesh_docker else None)
        except ValueError as e:
            p.error(str(e))
    if sum(bool(x) for x in (a.builds, a.builds_command, a.monitor_docker)) > 1:
        p.error('give one of --builds, --monitor-docker or --builds-command')
    if a.monitor_docker:
        try:
            Handler.builds = Cached(CommandBuilds(docker_monitor_command(a.monitor_docker, a.monitor_image, a.docker,
                                                                         name='amiwind-toolkit-monitor-%d' % a.port)))
        except ValueError as e:
            p.error(str(e))
    elif a.builds:
        Handler.builds = Cached(LocalBuilds(a.builds.resolve()))
    elif a.builds_command:
        Handler.builds = Cached(CommandBuilds(shlex.split(a.builds_command, posix=True)))
    Handler.builds_dir = a.builds.resolve() if a.builds else None
    Handler.follow_record = a.follow.resolve() if a.follow else None
    Handler.results_dir = a.results.resolve() if a.results else None
    Handler.console_dir = a.console_logs.resolve() if a.console_logs else None
    Handler.step_times = a.step_times.resolve() if a.step_times else None
    if a.build_eta_history and not a.console_logs:
        p.error('--build-eta-history needs --console-logs (the build logs it estimates)')
    Handler.build_eta = (BuildEstimates(a.console_logs.resolve(), a.build_eta_history.resolve())
                         if a.build_eta_history else None)
    if a.now_extra and (a.now_extra.is_dir() or not a.now_extra.resolve().parent.is_dir()):
        p.error('--now-extra wants a file in an existing folder (it need not exist yet): %s' % a.now_extra)
    Handler.now_extra = a.now_extra.resolve() if a.now_extra else None
    Handler.now_board = None                     # made on the first /api/now from the options above
    Handler.reference = (a.reference or REFERENCE_DEFAULT).resolve() if (a.reference or REFERENCE_DEFAULT.is_file()) else None
    Handler.data_dir = data.resolve() if data else None
    Handler.maps_dir = a.maps.resolve() if a.maps else None
    Handler.metrics = load_metrics(a.metrics) if a.metrics else None
    Handler.progress_dir = progress_folder(a.progress or build_progress) if (a.progress or build_progress) else None
    try:
        bind = check_bind(a.bind)
    except ValueError as e:
        p.error(str(e))
    say = lambda text: print(text, flush=True)  # noqa: E731
    if a.require_contains:
        stale = toolkit_supervisor.stale_reason(ROOT, a.require_contains)
        if stale:
            print('Toolkit server refused: this checkout (%s) may not serve: %s' % (ROOT, stale), flush=True)
            return 1
    key = toolkit_supervisor.server_key(ROOT, argv, toolkit_supervisor.takes_value(p))
    if a.reuse_running:
        running = toolkit_supervisor.ask_server(bind, a.port)
        if running and running.get('key') == key:
            print('A Toolkit server of this checkout with the same options already answers on port %d (process %d): '
                  'reusing it, nothing started\n%s' % (a.port, running['pid'], toolkit_supervisor.host_url(
                      bind, a.port, '/amiwind-toolkit/index.html?served=1')), flush=True)
            return 0
    if a.replace_running:
        toolkit_supervisor.replace_running(bind, a.port, a.instances, log=say)
    try:
        server = ThreadingHTTPServer((bind, a.port), Handler)
    except OSError as e:
        if e.errno not in (errno.EADDRINUSE, getattr(errno, 'WSAEADDRINUSE', -1)):
            raise
        print('Toolkit server: port %d is in use (%s). --replace-running stops a Toolkit server that answers '
              '/amiwind-toolkit/server.json; any other program on the port is yours to stop.' % (a.port, e), flush=True)
        return 1
    Handler.server_info = toolkit_supervisor.server_info(ROOT, a.port, key)
    registration = toolkit_supervisor.register(a.instances, dict(Handler.server_info, bind=bind)) if a.instances else None
    # this server's own containers are named after its port: one left by an earlier server would stop the new one
    toolkit_supervisor.remove_leftovers(a.docker, (['amiwind-toolkit-monitor-%d' % a.port] if a.monitor_docker else [])
                                        + (['aw-toolkit-mesh-export-%d' % a.port] if a.mesh_docker else []), log=say)
    stale = toolkit_supervisor.progress_stale(
        Handler.progress_dir / PROGRESS_SOURCES['cell-progress.json'] if Handler.progress_dir else None,
        Handler.results_dir, a.progress_stale_hours)
    if stale:
        print('WARNING: ' + stale, flush=True)
    url = 'http://%s:%d/' % ('[%s]' % bind if ':' in bind else bind, a.port)
    if bind not in ('127.0.0.1', '::1'):
        print('WARNING: listening on %s, not only on this machine: anyone who can reach it on your network can read the '
              'Toolkit, your data and your build logs. Use this only on a network you trust.' % a.bind, flush=True)
    present = [n for n in DATA_FILES if Handler.data_dir and (Handler.data_dir / n).is_file()]
    from map_files import map_files
    maps = len(map_files(Handler.maps_dir)) if Handler.maps_dir else 0
    print('AmiWind Toolkit at %s (this machine only; Ctrl+C stops)\n  data: %s\n  maps: %d\n  CHIM progress: %s' %
          (url, ', '.join(present) or 'none', maps, Handler.progress_dir or 'none (use Import progress in the page)'), flush=True)
    if monitor:
        print('  Monitor (read-only): %samiwind-toolkit/monitor.html  builds: %s' %
              (url, 'a command' if a.builds_command else ('Docker volume ' + a.monitor_docker) if a.monitor_docker
               else (a.builds or 'none')), flush=True)
    if Handler.mesh_cache:
        print('  Mesh Compare: %samiwind-toolkit/mesh-compare.html  exports: %s%s' %
              (url, Handler.mesh_cache, ' (export on request%s)' % (' in a container' if a.mesh_docker else '')
               if Handler.mesh_exporter else ''), flush=True)
    if Handler.served_build:
        root = Handler.build_root(Handler)
        print('  Served build: %s (%s); the World Map and %samiwind-toolkit/map-inspector.html open it by default' %
              (served_build_info(root)['label'] if root else 'none yet', Handler.served_build, url), flush=True)
    for name in sorted(worlds):
        print('  CHIM world %s: %samiwind-toolkit/map-inspector.html?world=/chim-world/%s/' % (name, url, name), flush=True)
    if Handler.gallery:
        print('  Gallery: %samiwind-toolkit/gallery.html  index: %s  media: %s%s' %
              (url, a.gallery, gallery_main or 'none (no stills or clips are served)',
               ''.join('  @%s: %s' % kv for kv in sorted(gallery_named.items()))), flush=True)
    if Handler.live_dir:
        print('  Live Feed: %samiwind-toolkit/live.html  folder: %s%s' %
              (url, Handler.live_dir, '' if Handler.live_fixed else ' (from %s)' % Handler.live_settings), flush=True)
    if Handler.playtest_dir:
        print('  Playtest: %samiwind-toolkit/playtest.html  folder: %s  (a start and a stop are written there)' %
              (url, Handler.playtest_dir), flush=True)
    print('  Dev Tracker: %samiwind-toolkit/tracker.html  bugs: %s  work items: %s  %s' %
          (url, a.tracker_register or 'the repository register', a.tracker_todo or 'none (--tracker-todo FILE)',
           'maintainer notes: %s' % Handler.tracker_notes if Handler.tracker_notes else 'read only (--maintainer-dir DIR)'),
          flush=True)
    if Handler.tracker_stale:
        print('  Stalemate review: %s' % Handler.tracker_stale.path, flush=True)
    if Handler.tracker_notes and a.maintainer_allow:
        print('  Maintainer notes also from %s with the access key: open %s yourself (it is never printed)'
              % (', '.join(a.maintainer_allow), Handler.tracker_access.key_path), flush=True)
    if Handler.faces_dir:
        print('  Faces: %samiwind-toolkit/faces.html  set: %s%s  (ranks and marks saved into its rankings.json as %s)' %
              (url, Handler.faces_dir, '  references: %s' % Handler.faces_reference if Handler.faces_reference else '',
               Handler.faces_who), flush=True)
    if a.on_stall:
        if not Handler.builds:
            p.error('--on-stall needs the Monitor builds (--builds, --monitor-docker or --builds-command)')
        watcher = StallHook(Handler.builds, shlex.split(a.on_stall, posix=True))
        threading.Thread(target=watcher.loop, name='toolkit-on-stall', daemon=True).start()
        print('  Stall hook: %s (once per stall incident)' % a.on_stall, flush=True)
    # the gallery's own threads start only once every option has been checked and the port is taken: a start that is
    # refused leaves none behind (in a test run, a thread left behind would work on the next test's gallery)
    threading.Thread(target=Handler.gallery_warm, name='toolkit-gallery-list', daemon=True).start()
    every, jobs = posters_setting(read_settings(a.settings or default_settings()), a.gallery_posters,
                                  a.gallery_poster_jobs)
    Handler.posters_every, Handler.posters_jobs, Handler.posters_ffmpeg = every, jobs, a.gallery_ffmpeg
    if every > 0:
        # waits for a gallery (one set in the settings file later is served too)
        threading.Thread(target=Handler.gallery_posters, name='toolkit-gallery-posters', daemon=True).start()
    else:
        Handler.posters_status = {'on': False, 'every': 0}
    serial_server = None
    if a.serial_logs:
        import toolkit_serial
        try:
            a.serial_logs.mkdir(mode=0o700, parents=True, exist_ok=True)
            hub = toolkit_serial.SerialHub(a.serial_logs, a.serial_port, a.serial_device)
            serial_server = toolkit_serial.make_server(hub, url.rstrip('/'))
        except (ValueError, OSError) as exc:
            server.server_close()
            if registration:
                toolkit_supervisor.mark_stopped(registration, Handler.server_info)
            p.error('Serial: ' + str(exc))
        threading.Thread(target=serial_server.serve_forever, name='toolkit-serial', daemon=True).start()
        url += 'amiwind-toolkit/index.html?served=1#serial'
        print('  Serial: %s' % url, flush=True)
    if a.open:
        webbrowser.open(url)
    if a.instances:
        print('  Registered in %s (process %d)' % (registration, Handler.server_info['pid']), flush=True)
    stop_on_term()
    try:
        while True:
            try:
                server.serve_forever()
                break
            except OSError as exc:
                # TOOLKIT-SERVE-SOCKET-BUFFER-57: a host short of socket buffers or file handles for a moment (busy
                # builds) must not end the Toolkit; anything else still stops it
                if not transient_socket_error(exc):
                    raise
                print('Toolkit server: transient socket error (%s); serving again in 2 s' % exc, flush=True)
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        if serial_server:
            serial_server.shutdown()
            serial_server.server_close()
            hub.close()
        if isinstance(Handler.builds, Cached) and isinstance(Handler.builds.source, CommandBuilds):
            Handler.builds.source.stop()
        if registration:
            toolkit_supervisor.mark_stopped(registration, Handler.server_info)
    return 0


def stop_on_term():
    """A stop request (SIGTERM) ends the server or the follower as Ctrl+C does, so its containers are stopped too; not
    in a thread other than the main one, nor where the signal does not exist."""
    def interrupt(*_):
        raise KeyboardInterrupt
    try:
        signal.signal(signal.SIGTERM, interrupt)
    except (ValueError, OSError, AttributeError):
        pass


def follow_checkout(p, a, argv):
    """--follow RECORD --follow-checkout: this process runs the server from the checkout at the record's head (see
    tools/toolkit_supervisor.py Follower) and does not serve itself."""
    try:
        bind = check_bind(a.bind)
    except ValueError as e:
        p.error(str(e))
    say = lambda text: print(text, flush=True)  # noqa: E731
    if a.replace_running:
        toolkit_supervisor.replace_running(bind, a.port, a.instances, log=say)
    if a.open:
        threading.Timer(3.0, webbrowser.open, [toolkit_supervisor.host_url(bind, a.port, '/')]).start()
    follower = toolkit_supervisor.Follower(ROOT, a.follow, argv, toolkit_supervisor.takes_value(p),
                                           every=a.follow_every, skip=a.follow_skip, prefer=a.follow_prefer,
                                           require=a.require_contains, log=say)
    stop_on_term()
    try:
        return follower.serve()
    except KeyboardInterrupt:
        follower.stop()
        return 0


if __name__ == '__main__':
    sys.exit(main())
