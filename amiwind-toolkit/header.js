// SPDX-License-Identifier: GPL-3.0-only
// The Toolkit's shared header: the gold AmiWind logo, "Toolkit" with "Last updated with AmiWind vX" under it, and the page's
// own name as a subtitle. index.html keeps its markup exactly (logo, Toolkit, the World / Local / 3D Inspector buttons); this
// is the same logo block for every Toolkit page opened on its own. Embedded pages (inside index.html) show nothing: the
// index header is already above them. tests/test_cell_progress.py checks that the logo block here and in index.html agree.
//   AmiWindToolkitHeader.mount('World Map', '#pagetitle')   adds the header at the top of the page, hides the old title
// The logo address can be replaced before mount (window.AW_LOGO_SRC), as the standalone inspector export does with a data URI.
// At the right of the logo row the header shows what runs now and puts a dot on the pages that have something active (now(),
// below; the main page calls it for its own buttons).
(function (root) {
  const VERSION_TEXT = 'Last updated with AmiWind v0.0.79';     // set by hand when the Toolkit is next updated, as in index.html
  const LOGO = '../resources/media/AmiWind_logo_name_only.png';
  const NOTE = 'Everything here runs in your browser. Views of the world are made from your own Morrowind files and build output ' +
    'on your machine; nothing is uploaded.';
  const CSS = '.awhead{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;padding:8px 16px;border-bottom:1px solid #345;' +
    'background:#162433;color:#edf3fa;font:14px system-ui,sans-serif}.awhead img{height:46px;width:auto}' +
    '.awhead h1{font-size:24px;margin:0 6px 0 -4px;font-weight:700;color:#e8c46a;letter-spacing:.5px;line-height:1.1;white-space:normal}' +
    '.awhead h1 small{display:block;font-size:11px;font-weight:400;color:#9fb3c8;letter-spacing:0}' +
    '.awhead .awsub{font-size:18px;color:#ffe28a}.awhead .awnote{margin-left:auto;display:inline-flex;align-items:center;' +
    'justify-content:center;width:18px;height:18px;border:1px solid #6f8193;border-radius:50%;color:#8a9bad;font-size:12px;font-weight:700;' +
    'cursor:pointer;user-select:none;flex:0 0 auto}.awhead .awnote:hover{color:#edf3fa;border-color:#9fb3c8}' +
    '.awhead button.awnote{background:none;padding:0;font-family:inherit}' +
    '.awhead h1 .awnote{margin:0 0 0 10px;vertical-align:middle;position:relative;top:-2px;line-height:1}';
  function esc(t) { return String(t).replace(/[&<>"]/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[ch])); }
  // The "?" is a real button: click, Enter or Space opens a small help panel for the page (what it shows, its controls, a link to its
  // docs page); Esc or a click outside closes it (TOOLKIT-HELP-BUTTON-INERT-64). HELP: page key -> [title, what it shows, controls, docs file].
  const DOCS = 'https://github.com/FlyingFathead/amiwind/blob/main/docs/';
  const HELP = {
    world: ['World Map', 'The map of the game world, coloured by how far the conversion has come, with the CHIM Progress Tracker headline above it.',
      ['Click a cell to select it; shift-click or shift-drag selects several.', 'Drag pans; + / - / fit / reset zoom; the wheel scrolls the page (turn on "wheel zoom", or hold Ctrl or Alt, to zoom the map with it).',
        'Colour by, Layers and the colour legend choose what the cells show; Controls and Collapse all fold the control blocks.',
        'Ready, in the headline: in the game on CHIM, the same for every land. Open terrain counts the land\'s exterior cells of land or empty sea (open ocean and cells beyond the world\'s edge are not counted); rooms count every interior cell for the land of its master, and a district the land presents as open terrain is counted once, under open terrain. Everything else is not ready, with its reason; a room no door leads to is a room still to build. The approval and lighting audit figures are on the line under each land.',
        'The headline\'s top row is the Full Morrowind Game of the Year Edition (Morrowind + Tribunal + Bloodmoon): all three lands together; Vvardenfell, Mournhold and Solstheim hang under it. The arrow at its side folds the block to that one row and back, each land\'s arrow folds its own lines, and the browser remembers both.',
        'The view switch above the map starts with the Full Morrowind GOTY Edition (the whole Game of the Year edition: Morrowind with the Tribunal and Bloodmoon expansions): its figures are the three games\' cells and rooms added up, its view the whole map with the expansions\' rooms under it; then Vvardenfell, Solstheim and Mournhold.',
        'Completion by part of the game (under the view switch): the Full GOTY Edition first, then Morrowind, Tribunal and Bloodmoon: the cells and rooms, the scripts by state, the start scripts, the things placed by kind and the load doors; every count opens the list behind it, and what nothing measures yet says "not measured yet".',
        'Every big section (the view switch, the completion, the rooms, the interiors table) folds to its title with the arrow at its side; the browser remembers each.'], 'AMIWIND_TOOLKIT.md'],
    local: ['Local view', 'One cell and the places it reaches, with its map, rooms and counts.',
      ['Pick a cell on the World tab, then open Local.', 'Show in 3D opens the CHIM frame that holds the cell (or its map) in the 3D Inspector, or says why there is nothing to open.'], 'AMIWIND_TOOLKIT.md'],
    inspector: ['3D Map Inspector (Polycount inspector)', 'A compiled map, a CHIM world or a CHIM room in 3D, with its faces, drawing and collision figures.',
      ['Open BSP / CHIM / JSON, or pick a map, or name a room (?room=NAME) on a served build.', 'Fly or orbit the camera; the heat switch colours by faces or collision.', 'Copy JSON exports the view; its "program.version" is the AmiWind version.'], 'POLYCOUNT_INSPECTOR.md'],
    map: ['Map', 'The game\'s own map, made from your game files: Vvardenfell and Solstheim as a terrain map you can zoom into down to a road\'s edge, with the coordinates the debug HUD shows, and paths drawn, saved and checked on it.',
      ['Drag to move, the wheel or + and - to zoom; the readout under the Layers box gives X (east), Y (north) and Z (the height) as the debug HUD shows them, the cell and its region.',
       'The Layers box switches each layer on or off: place names (on), the cell grid, placed objects, trees and plants, height colours, slope and contours, the bug register\'s places (off).',
       'The seven icons of the toolbar choose what a click on the map does (Look, Draw, Assisted, Comment, Mark) and how the place names show (beside the markers, or on hover); point at one or reach it with Tab to read what it does, click it or press Enter to choose it.',
       'Draw: a click adds a point (when the path\'s last point is far off the screen, the page asks first: join it, start here, or cancel), a drag draws a line, dragging a point moves it, a click on a line inserts one, Delete or a right click removes it. Follow ground (on) fills in each point\'s height; under water it is the water\'s (a swim point).',
       'Save as .awpoint keeps every change as a new file in the Map\'s local folder, named from its title or its two ends and listed in its index.txt (dbg goto waypoint NAME); Commit path leaves it for finishing; Validate and Plan ask the route check of a build\'s world.',
       'Retire: in Look, click a drawn path\'s line (or choose a saved path and press Retire beside Load), then Retire on the bar over the map; give the reason and confirm. Its file is moved into its folder\'s retired/, nothing is deleted; Put back on the bar or in Retired paths brings it home.',
       'Live walk (under Load, experimental) follows a game in play from the serial link\'s position file: the last five seconds of samples, one session and build until it is chosen again.'], 'TOOLKIT_MAP.md'],
    vivec: ['Vivec Atlas', 'Vivec City from above, made from your game files: its cantons, bridges, decks, doors and path-grid points, to help a route author pick the right level, entrance or point.',
      ['Click a district label or use the district menu; drag to move, the wheel zooms at the cursor.',
       'Search by door reference, destination, person or class, or by global coordinates; an interior shows the entrance outside and the chain of doors to it.',
       'Find a bridge and the height buttons pick the level where structures overlap; Copy location copies the reference and coordinates.',
       'Opened from the Map (its Vivec button) it reads the map\'s own atlas data; opened on its own it is the page tools/vivec_map.py --html writes.'], 'VIVEC_MAP.md'],
    monitor: ['Build Monitor', 'A build as it runs: stages, cores in use, logs and recent results, read only.',
      ['Pick a run to follow its stages and logs.', 'The machine view lists the jobs using the cores.'], 'AMIWIND_TOOLKIT.md'],
    serial: ['Serial', 'Watch the game console live or open a recent serial log on this computer.',
      ['Enable serial debugging in the game and start the local serial bridge.',
       'You can read the output without sending commands. To type a command, enter the one-time code from the host.'],
      'EXPERIMENTAL-SERIAL.md'],
    meshes: ['Mesh Compare', 'Two exports of the same mesh side by side (original and converted).',
      ['Pick two exports from the list.', 'Both views turn together.'], 'AMIWIND_TOOLKIT.md'],
    seam: ['Seam Check', 'The seams where neighbouring cells join, checked on a map.', ['Open a map or a cell pair to inspect its joins.'], 'AMIWIND_TOOLKIT.md'],
    gallery: ['Gallery', 'Your own stills and clips as a table, newest or oldest first: a description, who took it, when, version and commit; what, where, why and links in the details. It updates by itself.',
      ['Click a thumbnail: the still full size, or the clip played with seeking; the arrow keys step through the rows.',
        'In that view, Download (or D) saves the file, Open file shows it in a tab of its own, and the file name under it links to it; opened on your own machine, Copy path (or P) copies where the file is, for an upload dialog.',
        'View All, Images or Videos (with their counts); Sort newest or oldest first by the time taken; Unindexed on top keeps the files without an entry first. The browser remembers these.',
        'Filter by task or bug ID, by who, run or macro, by version, by how it was indexed (written, auto-filler, unindexed), or by any words.',
        'Rows marked Unindexed are files without an entry yet; a row an auto-filler indexed says so and how it found each field; a red row is an entry that breaks the format.',
        'No gallery found: start the server with --gallery INDEX --gallery-media DIR.'], 'GALLERY_INDEX.md'],
    faces: ['Faces', 'The NPC gallery\'s stills of many characters (body, face, left and right), one card each, with the camera record of each still: rank each character and mark what is wrong on its stills.',
      ['Rank a character good, off or broken and add a note; it is saved at once.',
        'Click a still to mark it: Pen draws freehand, Line a straight line; pick the fault kind first (its colour is in the legend), and give each mark a note. Marks keep the still\'s own pixel coordinates and its camera record.',
        'Filter by race, sex, head, hair, rank or any words.',
        'No set found: start the server with --faces SET, the folder that python3 tools/face_gallery.py collect wrote.'], 'AMIWIND_TOOLKIT.md'],
    game: ['Game', 'The game as a tree of its features: the Game of the Year Edition first, with Morrowind, Tribunal and Bloodmoon as branches, each feature with its state.',
      ['A version of the Toolkit or a build without the game data says so on the page; the other pages keep working.'], 'AMIWIND_TOOLKIT.md'],
    live: ['Live Feed', 'Scripted test sessions as they run, one tile per session: its newest picture, its macro, the step it is at, its last result, its state and how long ago it last moved; a run that ends links to its recording and result in the Gallery.',
      ['The page updates by itself every 3 seconds; click a picture for a bigger view (Esc closes it).',
       'A tile turns amber and says stalled when its session has not moved for its stall time, or when the session says it stalls.',
       'The server shows the folder given with --live DIR, or the one set with tools/live_feed.py settings --live DIR (shown within seconds, no restart).',
       'Until a session writes to the live folder, the page says that no live feed is running.'], 'LIVE_FEED.md'],
    playtest: ['Playtest', 'Start an automated playtest, one at a time, and follow it: its picture and sound, the script and the step it is at, and the game\'s own log line by line.',
      ['Pick the build and what to play, whether to record it, and the pace. Human view turns and aims at a person\'s rate, waits while text can be read and pauses before each choice; Fast is the scripts\' own speed.',
       'Honest plays only as a player can; assisted uses debug help on the way. Each entry says which it is.',
       'Follow keeps the newest log line in view; it lets go when you scroll up, and holds again at the bottom.',
       'Stop asks once and ends only the run shown. The result, the log and the recording stay linked on the page.',
       'The server itself starts nothing: a starter on your machine does (--playtest DIR). Without one the page says so.'], 'PLAYTEST_PAGE.md'],
    tracker: ['Dev Tracker', 'The bug register as one table: each entry\'s type (bug, or regression when it came back after a fix), its status and since when, its priority, its area, when it was last updated, how long it has been open and how often it was reported. A server with work items of its own lists them in the same table.',
      ['The newest changes come first. The view buttons sort and filter at once: last updated, open first, open P0 first, oldest first, most reported first, recently seen, by area, came back after a fix.',
       'Click a column heading to sort by it; click it again for the other direction.',
       'The eye button (What to show) chooses the columns and their order, the sort and the filters. Your choice is kept in this browser; Reset to default goes back.',
       'Each bug\'s id opens its report page. The page reads the register again when it changes.'], 'DEV_TRACKER.md']};
  const KEYS = {'Game': 'game', 'World Map': 'world', 'Local': 'local', '3D Map Inspector': 'inspector', 'Map': 'map', 'Build Monitor': 'monitor', 'Monitor': 'monitor', 'Serial': 'serial',
    'Mesh Compare': 'meshes', 'Seam Check': 'seam', 'Gallery': 'gallery', 'Faces': 'faces', 'Live Feed': 'live',
    'Playtest': 'playtest', 'Dev Tracker': 'tracker', 'Vivec Atlas': 'vivec'};
  // Every page of the Toolkit, in the order of the main page's buttons: a page opened on its own shows this list under its header,
  // so every page reaches every other page and the main page (index.html; a page that is a tab of it opens there by its #name).
  // tests/test_toolkit_gallery.py checks that each page here exists and mounts this header, and that index.html has a button for each.
  const PAGES = [['Main page', 'index.html', null], ['Game', 'game.html', 'game'], ['World', 'index.html#world', 'world'], ['Local', 'index.html#local', 'local'],
    ['3D Inspector', 'map-inspector.html', 'inspector'], ['Map', 'map.html', 'map'], ['Build Monitor', 'monitor.html', 'monitor'],
    ['Serial', 'serial.html', 'serial'], ['Mesh Compare', 'mesh-compare.html', 'meshes'],
    ['Seam Check', 'seam-check.html', 'seam'], ['Gallery', 'gallery.html', 'gallery'], ['Faces', 'faces.html', 'faces'],
    // the Vivec atlas opens from the Map, not as a tab of the main page: listed so every page reaches it, with no tab key (the
    // Map keeps its place between the 3D Inspector and the Build Monitor, and Playtest and the Dev Tracker stay last)
    ['Vivec Atlas', 'vivec.html', null],
    ['Live Feed', 'live.html', 'live'], ['Playtest', 'playtest.html', 'playtest'], ['Dev Tracker', 'tracker.html', 'tracker']];
  // In a narrow window (NARROW) the list folds behind a three-line menu button that opens it as a column; the main page's
  // own buttons fold the same way (burger(), used by index.html).
  const NARROW = 760;
  const BURGER_CSS = '.awburger{display:none;background:#203346;color:#edf3fa;border:1px solid #456;border-radius:5px;padding:2px 10px;' +
    'font-size:18px;line-height:1.2;cursor:pointer}.awburger:hover,.awburger[aria-expanded="true"]{border-color:#ffe28a;color:#ffe28a}' +
    '@media (max-width:' + NARROW + 'px){.awburger{display:inline-block}.awfold:not(.awopen) .awlinks{display:none!important}' +
    '.awfold.awopen .awlinks{display:flex!important;flex-direction:column;align-items:stretch;width:100%}}';
  const NAV_CSS = '.awnav{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;padding:5px 16px;border-bottom:1px solid #345;background:#13202d;font:13px system-ui,sans-serif}' +
    '.awnav .awlinks{display:flex;flex-wrap:wrap;gap:4px 6px}' +
    '.awnav a{color:#edf3fa;background:#203346;border:1px solid #456;border-radius:5px;padding:3px 10px;text-decoration:none}' +
    '.awnav a:hover{border-color:#9fb3c8}.awnav a[aria-current="page"]{border-color:#ffe28a;color:#ffe28a}' + BURGER_CSS;
  const BURGER = '<button type="button" class="awburger" aria-label="Toolkit pages" aria-expanded="false" title="Toolkit pages">&#9776;</button>';
  // nav(key, search): the menu button and the links of PAGES, the page KEY marked as the current one; the server's ?served=1
  // is carried along.
  function nav(key, search) {
    const served = /(?:^|[?&])served=1(?:&|$)/.test(search || '') ? '?served=1' : '';
    return BURGER + '<span class="awlinks">' + PAGES.map(([label, href, k]) => {
      const hash = href.indexOf('#'), url = hash < 0 ? href + served : href.slice(0, hash) + served + href.slice(hash);
      return '<a href="' + esc(url) + '"' + (k && k === key ? ' aria-current="page"' : '') + '>' + esc(label) + '</a>';
    }).join('') + '</span>';
  }
  // burger(box, button): the three-line button opens and closes the list in BOX (class awfold; its list is .awlinks); a choice
  // in the list, Escape or a click outside closes it. The CSS is added once per page.
  function burger(box, button) {
    const doc = root.document;
    if (!doc.getElementById('aw-burger-css')) { const st = doc.createElement('style'); st.id = 'aw-burger-css'; st.textContent = BURGER_CSS; doc.head.appendChild(st); }
    box.classList.add('awfold');
    const set = open => { box.classList.toggle('awopen', open); button.setAttribute('aria-expanded', open ? 'true' : 'false'); };
    button.addEventListener('click', e => { e.stopPropagation(); set(!box.classList.contains('awopen')); });
    box.addEventListener('click', e => { if (e.target !== button && e.target.closest && e.target.closest('.awlinks a, .awlinks button')) set(false); });
    doc.addEventListener('keydown', e => { if (e.key === 'Escape') set(false); });
    doc.addEventListener('click', e => { if (!box.contains(e.target)) set(false); });
    return set;
  }
  // ---- What runs now (TOOLKIT-HEADER-NOW-RUNNING-76) ----
  // The server's /api/now (tools/toolkit_now.py) says what runs: builds, gates, open steps, the Live Feed's sessions, a playtest,
  // the maintainer's notes not yet answered, and lines of the operator's own (--now-extra). The header asks it every NOW_MS
  // (NOW_HIDDEN_MS while the tab is hidden) and shows, at the right of the logo row, what runs: one line per running thing, each a
  // link to its page ("Idle" when nothing runs), and a green dot on the button of each page that has something active, whose title and
  // aria-label say what. Only the header asks, once per window: the pages in the main page's tabs ask nothing. A server without
  // /api/now (a plain file server) answers 404, and an exported page opened from a file asks nothing: no panel, no dots. In a
  // narrow window (NARROW) the lines move into the folded menu and the menu button carries the dot.
  // TOOLKIT-NOW-RUNNING-STALE-RUNS-77: the panel is one line in the logo row, a button with the summary ("Running: 2 builds,
  // 1 gate", or "Idle") that opens the lines as a box under it, over the page, so neither the lines nor their changes move the
  // page; and a small x that hides the panel. Collapsed, open or hidden is remembered per viewer (localStorage NOW_STATE_KEY,
  // every access guarded: without storage the panel starts collapsed and the choice lasts until the page closes). Collapsed is
  // the start. A hidden panel comes back from the ? help panel ("Show the running panel"); the dots stay either way.
  const NOW_URL = '/api/now', NOW_FORMAT = 'aw-toolkit-now-1', NOW_MS = 5000, NOW_HIDDEN_MS = 30000, NOW_RETRY_MAX = 60000, NOW_SHOWN = 4;
  const DOT_PAGES = ['monitor', 'live', 'playtest', 'tracker'];
  const NOW_STATE_KEY = 'amiwind-toolkit-now-panel', NOW_STATES = ['open', 'collapsed', 'hidden'], NOW_START = 'collapsed';
  // the panel sits at the logo row's right end, at most 600px or half the window; its summary is one line, so the row keeps the
  // logo's height; the open lines are a box under it (absolute: over the page, never pushing it down); in the narrow menu the
  // box is part of the menu's column
  const NOW_CSS = '.awnow{margin-left:auto;flex:0 1 auto;position:relative;display:flex;flex-direction:column;align-items:flex-end;min-width:0;max-width:min(600px,50vw);' +
    'font:12px/1.35 system-ui,sans-serif;color:#cfe0f0}.awnow[hidden]{display:none!important}' +
    '.awnow .awnowbar{display:flex;align-items:center;gap:2px;min-width:0;max-width:100%}' +
    '.awnow .awnowtoggle{display:inline-flex;align-items:center;gap:6px;min-width:0;max-width:100%;background:#203346;color:#edf3fa;border:1px solid #456;' +
    'border-radius:5px;padding:2px 8px;font:inherit;cursor:pointer;white-space:nowrap}' +
    '.awnow .awnowtoggle:hover,.awnow .awnowtoggle:focus-visible,.awnow.awnowopen .awnowtoggle{border-color:#9fb3c8}' +
    '.awnow .awnowarrow{color:#9fb3c8;font-size:11px}.awnow .awnowsum{min-width:0;overflow:hidden;text-overflow:ellipsis}' +
    '.awnow.awnowquiet .awnowsum{color:#7f95ab}.awnow.awnowwarnall .awnowsum{color:#f2c46b}.awnow.awnowstale .awnowsum{opacity:.55}' +
    '.awnow i.awnowlive[hidden]{display:none}' +
    '.awnow .awnowhide{background:none;border:1px solid transparent;border-radius:4px;color:#7f95ab;font:inherit;font-size:15px;line-height:1;padding:1px 6px;cursor:pointer}' +
    '.awnow .awnowhide:hover,.awnow .awnowhide:focus-visible{color:#edf3fa;border-color:#456}' +
    '.awnow .awnowlist{position:absolute;top:calc(100% + 6px);right:0;z-index:1000;box-sizing:border-box;width:min(600px,calc(100vw - 32px));' +
    'display:flex;flex-direction:column;align-items:flex-start;gap:1px;padding:8px 12px;background:#162433;border:1px solid #6a85a3;border-radius:8px;box-shadow:0 6px 24px #000a}' +
    '.awnow .awnowlist[hidden]{display:none!important}' +
    '.awnowmenu .awnowlist{position:static;width:100%;box-shadow:none;margin-top:4px}' +
    '.awnow .awnowh{font-size:10px;letter-spacing:.6px;text-transform:uppercase;color:#7f95ab}' +
    '.awnow .awnowi{display:block;max-width:100%;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#edf3fa;text-decoration:none}' +
    '.awnow a.awnowi:hover,.awnow a.awnowi:focus{color:#ffe28a}' +
    '.awnow .awnowi small{display:block;color:#9fb3c8;font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '.awnow .awnowidle{color:#7f95ab}.awnow .awnowwarn{color:#f2c46b}.awnow .awnowmore{color:#9fb3c8}.awnow.awnowstale .awnowi{opacity:.55}' +
    '.awnow i.awnowlive{display:inline-block;width:7px;height:7px;border-radius:50%;background:#3ddc84;margin:0 6px 1px 0;vertical-align:middle}' +
    '.awnow .awnowtoggle i.awnowlive{margin:0;flex:0 0 auto}' +
    '.awhasdot{position:relative}.awdot{position:absolute;top:-4px;right:-4px;width:10px;height:10px;border-radius:50%;background:#3ddc84;' +
    'border:2px solid #0f1b27;box-sizing:border-box;cursor:help}' +
    '.awnowmenu{display:none!important}' +
    '@media (max-width:' + NARROW + 'px){.awnow.awinbar{display:none!important}' +
    '.awfold.awopen .awnowmenu:not([hidden]){display:flex!important;align-items:flex-start;margin:6px 0 0;max-width:100%;width:100%}}';
  // the panel's state for this viewer: 'open', 'collapsed' or 'hidden' (NOW_START when none is kept or storage is blocked)
  function nowStateKept() {
    try { const v = root.localStorage.getItem(NOW_STATE_KEY); return NOW_STATES.indexOf(v) >= 0 ? v : NOW_START; } catch (_) { return NOW_START; }
  }
  function nowStateKeep(v) {
    try { root.localStorage.setItem(NOW_STATE_KEY, v); } catch (_) { /* no storage: the choice lasts until the page closes */ }
  }
  const isNum = v => typeof v === 'number' && isFinite(v);
  // A duration as the Build Monitor writes it: "1 h 5 min", "3 min 4 s", "12 s".
  function nowSpan(s) {
    if (!isNum(s)) return '';
    s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
    return ((h ? h + ' h ' : '') + (h || m ? m + ' min ' : '') + (h ? '' : (s % 60) + ' s')).trim();
  }
  // A moment (epoch seconds) as a full stamp: the local date, time and zone of this browser, then the UTC date and time.
  function nowStamp(epoch) {
    if (!isNum(epoch)) return '';
    const d = new Date(epoch * 1000), p = n => String(n).padStart(2, '0'), off = -d.getTimezoneOffset();
    const zone = (off >= 0 ? '+' : '-') + p(Math.floor(Math.abs(off) / 60)) + p(Math.abs(off) % 60);
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()) + ' ' + zone +
      ' / ' + d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) + ' ' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()) + ' UTC';
  }
  const count = (n, one, many) => n + ' ' + (n === 1 ? one : (many || one + 's'));
  const timing = (started, elapsed, left) => [started ? 'started ' + nowStamp(started) : '', isNum(elapsed) ? 'elapsed ' + nowSpan(elapsed) : '',
    isNum(left) ? 'about ' + nowSpan(left) + ' left' : ''].filter(Boolean).join(', ');
  const stepText = s => s && isNum(s.n) ? 'step ' + s.n + (isNum(s.of) ? ' of ' + s.of : '') + (s.text ? ': ' + s.text : '') : (s && s.text) || '';
  const buildName = b => [b.version, b.kind].filter(Boolean).join(' ') || b.run || 'a build';
  function buildDone(b) {
    const out = [];
    if (b.stage) {
      const u = b.stage.units, what = [b.stage.name, u ? u.done + ' of ' + u.total + ' ' + u.unit : ''].filter(Boolean).join(': ');
      out.push('stage ' + b.stage.n + (isNum(b.stages_total) ? ' of ' + b.stages_total : '') + (what ? ' (' + what + ')' : ''));
    }
    if (isNum(b.stages_done) && isNum(b.stages_total)) out.push(b.stages_done + ' of ' + count(b.stages_total, 'stage') + ' done');
    if (isNum(b.percent)) out.push(b.percent + ' %');
    return out.join(', ');
  }
  const pageOf = link => { const file = String(link || '').split(/[?#]/)[0]; const hit = PAGES.find(p => p[1] === file && p[2]); return hit ? hit[2] : null; };
  // nowLines(doc): the panel's lines for an /api/now answer, [{kind, page, text, detail, href, title, warn}]; one quiet "Idle"
  // line when nothing runs; [] for an answer that is not one.
  function nowLines(doc) {
    if (!doc || !doc.ok || doc.format !== NOW_FORMAT) return [];
    const out = [], add = (kind, page, text, detail, href, warn) => out.push({kind, page, text, detail: detail || '', href: href || null,
      warn: !!warn, title: text + (detail ? ' · ' + detail : '')});
    for (const b of doc.builds || []) {
      const left = isNum(b.left_s) ? b.left_s : b.estimate_left && isNum(b.estimate_left.mid_s) ? b.estimate_left.mid_s : null;
      const quiet = isNum(b.quiet_s) && b.quiet_s >= 300 ? 'no news for ' + nowSpan(b.quiet_s) : '';
      const done = buildDone(b);
      add('build', 'monitor', 'Now building ' + buildName(b) + (b.status === 'starting' ? ' (starting)' : '') + (done ? ': ' + done : ''),
        [timing(b.started, b.elapsed_s, left), quiet].filter(Boolean).join(', '), b.link || 'monitor.html', !!quiet);
    }
    for (const g of doc.gates || []) {
      const phase = g.phase ? ': ' + g.phase : '';
      add('gate', 'monitor', 'Gate ' + g.gate + ' running' + phase, [timing(g.started, g.elapsed_s),
        g.phase && isNum(g.phase_elapsed_s) ? g.phase + ' for ' + nowSpan(g.phase_elapsed_s) : ''].filter(Boolean).join(', '), g.link || 'monitor.html');
    }
    for (const s of doc.steps || [])
      add('step', 'monitor', 'Running ' + (s.name || s.kind), [timing(s.started, s.elapsed_s), isNum(s.p90_s) ? 'usually ' + nowSpan(s.p90_s) : '']
        .filter(Boolean).join(', '), s.link || 'monitor.html');
    const live = doc.live || {};
    if (live.writing > 0)
      add('live', 'live', 'Live feed: ' + count(live.writing, 'session') + ' writing' + (live.stalled ? ', ' + live.stalled + ' stalled' : ''),
        (live.sessions || []).map(s => [s.macro || s.title || s.id, stepText(s.step)].filter(Boolean).join(' ')).join('; '), live.link || 'live.html');
    else if (live.stalled > 0)
      add('live', 'live', 'Live feed: ' + count(live.stalled, 'session') + ' stalled', 'no news within its stall time', live.link || 'live.html', true);
    const play = doc.playtest || {};
    if (play.running && play.run) {
      const r = play.run;
      add('playtest', 'playtest', 'Playtest running: ' + (r.play || r.id || 'a play'), [r.build ? 'build ' + r.build : '', stepText(r.step),
        timing(r.started, r.elapsed_s)].filter(Boolean).join(', '), play.link || 'playtest.html');
    }
    const file = doc.extra_file || {}, stale = file.stale && isNum(file.age_s) ? 'not updated for ' + nowSpan(file.age_s) : '';
    for (const x of doc.extra || [])
      add('extra', x.page || pageOf(x.link), x.text, [x.detail, isNum(x.elapsed_s) ? 'for ' + nowSpan(x.elapsed_s) : '', stale].filter(Boolean).join(', '),
        x.link, !!stale);
    if (!out.length) out.push({kind: 'idle', page: null, text: 'Idle', detail: '', href: null, warn: false,
      title: 'Nothing runs now: no build, gate, live session or playtest' + (doc.now ? ' (as of ' + nowStamp(doc.now) + ')' : '')});
    return out;
  }
  // nowLeftOut(doc): one sentence on the build runs the server left out as not running (builds_left_out: their progress not
  // written within the limit and no container of their own, nothing that says they run, or an older release line), or ''.
  function nowLeftOut(doc) {
    const runs = doc && Array.isArray(doc.builds_left_out) ? doc.builds_left_out.filter(r => r && typeof r === 'object') : [];
    if (!runs.length) return '';
    const why = {silent: 'no news within the limit and no container of its own', unmeasured: 'nothing says it runs',
      'old line': 'older than ' + (doc.working_line || 'the version served')};
    return 'Not shown as running: ' + runs.map(r => buildName(r) + ' (' + (why[r.why] || String(r.why || '')) +
      (r.why === 'silent' && isNum(r.quiet_s) ? ', no news for ' + nowSpan(r.quiet_s) : '') + ')').join('; ');
  }
  // nowSummary(doc): the panel's one line for an answer, {text, title, active, warn}: "Running: 2 builds, 1 gate" (each kind
  // counted, in the order of the lines) or "Idle"; its title holds every line and the runs left out; null for an answer that
  // is not one. ACTIVE: something runs (the green dot), WARN: a line is amber (a build without news, stalled sessions).
  function nowSummary(doc) {
    const lines = nowLines(doc);
    if (!lines.length) return null;
    const left = nowLeftOut(doc), tail = left ? '\n' + left : '';
    if (lines[0].kind === 'idle') return {text: 'Idle', title: lines[0].title + tail, active: false, warn: false};
    const parts = [], live = doc.live || {}, play = doc.playtest || {}, extra = {};
    const n = k => (doc[k] || []).length;
    if (n('builds')) parts.push(count(n('builds'), 'build'));
    if (n('gates')) parts.push(count(n('gates'), 'gate'));
    if (n('steps')) parts.push(count(n('steps'), 'step'));
    if (live.writing > 0) parts.push(count(live.writing, 'live session') + (live.stalled ? ' (' + live.stalled + ' stalled)' : ''));
    else if (live.stalled > 0) parts.push(count(live.stalled, 'live session') + ' stalled');
    if (play.running && play.run) parts.push('1 playtest');
    for (const x of doc.extra || []) extra[x.kind] = (extra[x.kind] || 0) + 1;
    for (const k of Object.keys(extra)) parts.push(count(extra[k], k));
    return {text: 'Running: ' + parts.join(', '), title: lines.map(l => l.title).join('\n') + tail,
      active: lines.some(l => !l.warn), warn: lines.some(l => l.warn)};
  }
  // nowDots(doc): {page key: what is active there} for the dots: Build Monitor while a build or a gate runs, Live Feed while a
  // session writes, Playtest while one runs, Dev Tracker while maintainer notes wait for an answer, and the page an extra line names.
  function nowDots(doc) {
    const dots = {};
    if (!doc || !doc.ok || doc.format !== NOW_FORMAT) return dots;
    const add = (page, text) => { if (page && text) dots[page] = dots[page] ? dots[page] + '; ' + text : text; };
    for (const b of doc.builds || []) { const done = buildDone(b); add('monitor', 'build ' + buildName(b) + ' running' + (done ? ', ' + done : '')); }
    for (const g of doc.gates || []) add('monitor', 'gate ' + g.gate + ' running' + (g.phase ? ' (' + g.phase + ')' : ''));
    const live = doc.live || {};
    if (live.writing > 0) add('live', count(live.writing, 'session') + ' writing to the live folder');
    const play = doc.playtest || {};
    if (play.running && play.run) add('playtest', 'playtest running: ' + (play.run.play || play.run.id || 'a play'));
    const notes = doc.notes || {};
    if (notes.shown && notes.awaiting > 0) add('tracker', count(notes.awaiting, 'maintainer note') + ' not yet answered');
    for (const x of doc.extra || []) add(x.page || pageOf(x.link), x.text);
    return dots;
  }
  // The server's ?served=1 is carried along on every link, as nav() does.
  function withServed(href, search) {
    if (!/(?:^|[?&])served=1(?:&|$)/.test(search || '') || /(?:^|[?&])served=1(?:&|#|$)/.test(href)) return href;
    const hash = href.indexOf('#'), base = hash < 0 ? href : href.slice(0, hash), tail = hash < 0 ? '' : href.slice(hash);
    return base + (base.indexOf('?') < 0 ? '?' : '&') + 'served=1' + tail;
  }
  // nowPanel(doc, search, shown): the panel's markup for an answer: a heading and at most SHOWN lines (the rest counted), or one
  // quiet "Idle" line.
  function nowPanel(doc, search, shown) {
    const lines = nowLines(doc), max = shown || NOW_SHOWN;
    if (!lines.length) return '';
    if (lines[0].kind === 'idle') return '<span class="awnowi awnowidle" title="' + esc(lines[0].title) + '">Idle</span>';
    const rest = lines.slice(max);
    return '<span class="awnowh">Now running</span>' + lines.slice(0, max).map(l => {
      const cls = 'awnowi' + (l.warn ? ' awnowwarn' : ''), body = (l.warn ? '' : '<i class="awnowlive" aria-hidden="true"></i>') + esc(l.text) +
        (l.detail ? '<small>' + esc(l.detail) + '</small>' : '');
      return l.href ? '<a class="' + cls + '" href="' + esc(withServed(l.href, search)) + '"' + (l.page ? ' data-page="' + esc(l.page) + '"' : '') +
        ' title="' + esc(l.title) + '">' + body + '</a>' : '<span class="' + cls + '" title="' + esc(l.title) + '">' + body + '</span>';
    }).join('') + (rest.length ? '<span class="awnowi awnowmore" title="' + esc(rest.map(l => l.title).join('\n')) + '">and ' + rest.length + ' more</span>' : '');
  }
  // paintDots(dotFor, dots, keys): a dot on the element dotFor(key) of each KEY with something active in DOTS (its title and
  // aria-label say what; the element's own title gets it too, and has its old one back when the dot goes), none on the others.
  function paintDots(dotFor, dots, keys) {
    for (const key of keys) {
      const host = dotFor(key);
      if (!host) continue;
      const text = dots[key] || '';
      let dot = host.querySelector('.awdot');
      if (host.getAttribute('data-awtitle') === null) host.setAttribute('data-awtitle', host.getAttribute('title') || '');
      const own = host.getAttribute('data-awtitle');
      if (!text) {
        if (dot) dot.remove();
        host.classList.remove('awhasdot');
        if (own) host.setAttribute('title', own); else host.removeAttribute('title');
        continue;
      }
      if (!dot) { dot = root.document.createElement('span'); dot.className = 'awdot'; dot.setAttribute('role', 'img'); host.appendChild(dot); }
      dot.setAttribute('title', 'Now active: ' + text);
      dot.setAttribute('aria-label', 'now active: ' + text);
      host.classList.add('awhasdot');
      host.setAttribute('title', (own ? own + ' · ' : '') + 'Now active: ' + text);
    }
  }
  let nowOn = null;
  // now({bar, fold, burger, dotFor, pick, search, url, onSize}): the panel at the end of BAR (the logo row), its copy for the
  // narrow menu at the end of FOLD (the box burger() folds), the dots on dotFor(page key) and on BURGER; PICK(page key) may take a
  // click on a line instead of the link (the main page opens its tab). Each copy is a summary button (it opens and closes the
  // lines), the x that hides the panel, and the lines' box. Once per window; only over http(s). Returns {stop, tick, panel, menu,
  // list, menuList, summary, toggle, hide, state(), setState(state)} or null when nothing is asked.
  // ---- THE OUT-OF-DATE PAGE WARNING (TOOLKIT-OUTDATED-PAGE-WARNING-77): a page left open while its server was restarted,
  // moved to another tree or updated kept running the old page code against the new server (an empty map, saves to a
  // server that was gone). The top page reads the server's identity (server.json: pid, start, tree) and the Toolkit's
  // commit (version.json) when it opens and every SERVER_MS after (and when it is shown again); a different one = a bar
  // with a Reload button; two misses in a row = a bar that the server is not answering, gone when it answers again ----
  const SERVER_URL = '/amiwind-toolkit/server.json', VERSION_URL = '/amiwind-toolkit/version.json', SERVER_FORMAT = 'aw-toolkit-server-1';
  const SERVER_MS = 20000, SERVER_MISSES = 2;
  // FIRST: {server, commit} read when the page opened; NOW: the same read now (null when not read); MISSES: failed reads in a
  // row -> '' (all well), 'down' (not answering) or 'changed' (restarted, another tree or another commit since)
  function serverVerdict(first, now, misses) {
    if (misses >= SERVER_MISSES || !now) return misses >= SERVER_MISSES ? 'down' : '';
    if (!first || !first.server || !now.server) return '';
    const a = first.server, b = now.server;
    if (a.pid !== b.pid || a.started !== b.started || a.root !== b.root) return 'changed';
    if (first.commit && now.commit && first.commit !== now.commit) return 'changed';
    return '';
  }
  function serverText(verdict, now, since) {
    if (verdict === 'down') return 'The Toolkit server is not answering' + (since ? ' (since ' + since + ')' : '') +
      ': anything you save now does not reach it. This page keeps asking and says so when it answers again.';
    if (verdict !== 'changed') return '';
    const s = now && now.server || {}, tree = String(s.root || '').split(/[\\/]/).filter(Boolean).slice(-2).join('/');
    return 'This page is out of date: the Toolkit server was restarted or updated since you opened it' +
      (tree ? ' (now serving ' + tree + (now.commit ? ' at ' + String(now.commit).slice(0, 10) : '') + ')' : '') +
      '. Reload to get the current page; open map paths are kept by this browser.';
  }
  let serverWatching = false;
  function serverWatch() {
    const doc = root.document, loc = root.location || {};
    if (serverWatching || !doc || root.parent !== root || !/^https?:$/.test(loc.protocol || '') || typeof root.fetch !== 'function') return;
    serverWatching = true;
    let first = null, misses = 0, sticky = '', downSince = '', bar = null, timer = 0;
    const read = async url => { const r = await root.fetch(url, {cache: 'no-store'}); if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); };
    function show(verdict, now) {
      const text = serverText(verdict, now, downSince);
      if (!text) { if (bar) bar.hidden = true; return; }
      if (!bar) {
        bar = doc.createElement('div'); bar.className = 'awstale'; bar.setAttribute('role', 'alert');
        bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483001;padding:8px 16px;font:14px/1.4 system-ui,sans-serif;' +
          'display:flex;gap:12px;align-items:center;box-shadow:0 -2px 12px #000a';
        bar.innerHTML = '<span></span><button type="button" style="background:#203346;color:#edf3fa;border:1px solid #6a85a3;border-radius:5px;padding:3px 10px;cursor:pointer">Reload</button>';
        bar.querySelector('button').onclick = () => root.location.reload();
        doc.body.appendChild(bar);
      }
      bar.hidden = false;
      bar.style.background = verdict === 'down' ? '#4a1c1c' : '#4a3a10';
      bar.style.color = verdict === 'down' ? '#ffb4a8' : '#ffe28a';
      bar.querySelector('button').hidden = verdict === 'down';
      bar.firstChild.textContent = text;
    }
    async function tick() {
      clearTimeout(timer);
      let now = null;
      try {
        const server = await read(SERVER_URL);
        if (!server || server.format !== SERVER_FORMAT) return;          // not this Toolkit's server (or an older one): nothing to watch
        const v = await read(VERSION_URL).catch(() => null);
        now = {server, commit: v && v.commit || null};
        misses = 0; downSince = '';
        if (!first) first = now;
      } catch (e) {
        misses += 1;
        if (misses === SERVER_MISSES) downSince = new Date().toTimeString().slice(0, 8);
      }
      const verdict = serverVerdict(first, now, misses);
      if (verdict === 'changed') sticky = 'changed';               // a changed server stays changed until the page is reloaded
      show(verdict === 'down' ? 'down' : sticky || verdict, now || (first && sticky ? first : null));
      timer = setTimeout(tick, SERVER_MS);
    }
    doc.addEventListener('visibilitychange', () => { if (!doc.hidden) tick(); });
    if (doc.body) tick(); else doc.addEventListener('DOMContentLoaded', tick);
  }
  function now(opts) {
    const doc = root.document, loc = root.location || {};
    opts = opts || {};
    serverWatch();
    if (nowOn) return nowOn;
    if (!doc || !opts.bar || !/^https?:$/.test(loc.protocol || '') || typeof root.fetch !== 'function') return null;
    if (!doc.getElementById('aw-now-css')) { const st = doc.createElement('style'); st.id = 'aw-now-css'; st.textContent = NOW_CSS; doc.head.appendChild(st); }
    let state = nowStateKept(), shown = false;
    const make = (cls, n) => {
      const el = doc.createElement('div'); el.className = cls; el.setAttribute('role', 'group'); el.setAttribute('aria-label', 'Now running'); el.hidden = true;
      const bar = doc.createElement('div'); bar.className = 'awnowbar';
      const toggle = doc.createElement('button'); toggle.type = 'button'; toggle.className = 'awnowtoggle';
      const arrow = doc.createElement('span'); arrow.className = 'awnowarrow'; arrow.setAttribute('aria-hidden', 'true');
      const live = doc.createElement('i'); live.className = 'awnowlive'; live.setAttribute('aria-hidden', 'true'); live.hidden = true;
      const sum = doc.createElement('span'); sum.className = 'awnowsum';
      const hide = doc.createElement('button'); hide.type = 'button'; hide.className = 'awnowhide'; hide.textContent = '\u00d7';
      hide.setAttribute('aria-label', 'Hide the running panel'); hide.setAttribute('title', 'Hide the running panel (the ? help shows it again)');
      const list = doc.createElement('div'); list.className = 'awnowlist'; list.id = 'awnowlist-' + n; list.hidden = true;
      toggle.setAttribute('aria-controls', list.id);
      toggle.appendChild(arrow); toggle.appendChild(live); toggle.appendChild(sum);
      bar.appendChild(toggle); bar.appendChild(hide); el.appendChild(bar); el.appendChild(list);
      toggle.addEventListener('click', () => setState(state === 'open' ? 'collapsed' : 'open'));
      hide.addEventListener('click', () => setState('hidden'));
      el.addEventListener('keydown', e => { if (e.key === 'Escape' && state === 'open') { setState('collapsed'); try { toggle.focus(); } catch (_) { /* gone */ } } });
      return {el, toggle, arrow, live, sum, hide, list};
    };
    const parts = [make('awnow awinbar', 'bar')].concat(opts.fold ? [make('awnow awnowmenu', 'menu')] : []);
    const panel = parts[0].el, menu = opts.fold ? parts[1].el : null;
    opts.bar.appendChild(panel);
    if (menu) opts.fold.appendChild(menu);
    const search = opts.search !== undefined ? opts.search : loc.search || '';
    const dotFor = key => key === '_menu' ? opts.burger || null : opts.dotFor ? opts.dotFor(key) : null;
    let timer = null, last = null, failed = 0, stopped = false, summary = null;
    const painted = new Set(DOT_PAGES.concat('_menu'));
    const onPick = e => {
      const a = e.target && e.target.closest ? e.target.closest('a[data-page]') : null;
      if (a && opts.pick && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey && !e.button && opts.pick(a.getAttribute('data-page'))) e.preventDefault();
    };
    for (const el of [panel, menu]) if (el) el.addEventListener('click', onPick);
    // apply(): the state on every copy: hidden (or nothing to show yet), collapsed to its summary, or open with its lines
    function apply() {
      const open = state === 'open';
      for (const p of parts) {
        p.el.hidden = !shown || state === 'hidden';
        p.list.hidden = !open;
        p.el.classList.toggle('awnowopen', open);
        p.toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        p.arrow.textContent = open ? '\u25be' : '\u25b8';
        p.toggle.setAttribute('aria-label', (summary ? summary.text : 'Now running') + (open ? ': hide the lines' : ': show the lines'));
      }
    }
    // setState(state): open, collapsed or hidden, on every copy, kept for this viewer
    function setState(v) {
      if (NOW_STATES.indexOf(v) < 0) return state;
      if (v !== state) { state = v; nowStateKeep(v); }
      apply();
      if (opts.onSize) opts.onSize();
      return state;
    }
    function render(d, stale) {
      const html = nowPanel(d, search), dots = nowDots(d);
      summary = nowSummary(d);
      const why = Object.keys(d.errors || {}).map(k => k + ': ' + d.errors[k]);
      const title = stale ? 'No answer from the server; the last answer was of ' + nowStamp(d.now) : (why.length ? 'Not read now: ' + why.join('; ') : '');
      const text = summary ? summary.text : '', tip = [summary ? summary.title : '', title].filter(Boolean).join('\n');
      for (const p of parts) {
        if (p.list.awNowHtml !== html) { p.list.innerHTML = html; p.list.awNowHtml = html; }       // unchanged lines are left as they are
        if (p.sum.textContent !== text) p.sum.textContent = text;
        p.live.hidden = !(summary && summary.active);
        p.el.classList.toggle('awnowquiet', !!summary && !summary.active && !summary.warn);
        p.el.classList.toggle('awnowwarnall', !!(summary && summary.warn));
        p.el.classList.toggle('awnowstale', !!stale);
        if (tip) p.toggle.setAttribute('title', tip); else p.toggle.removeAttribute('title');
        if (title) p.el.setAttribute('title', title); else p.el.removeAttribute('title');
      }
      shown = !!html;
      apply();
      const all = Object.values(dots);
      if (all.length) dots._menu = all.join('; ');
      for (const k of Object.keys(dots)) painted.add(k);
      paintDots(dotFor, dots, Array.from(painted));
      if (opts.onSize) opts.onSize();
    }
    function stop(clear) {
      stopped = true; clearTimeout(timer);
      if (clear) {
        shown = false; summary = null;
        for (const p of parts) { p.list.innerHTML = ''; p.list.awNowHtml = ''; p.sum.textContent = ''; }
        apply(); paintDots(dotFor, {}, Array.from(painted)); if (opts.onSize) opts.onSize();
      }
    }
    // the same viewer's choice made in another tab of this browser
    if (typeof root.addEventListener === 'function')
      root.addEventListener('storage', e => { if (e && e.key === NOW_STATE_KEY) { state = nowStateKept(); apply(); if (opts.onSize) opts.onSize(); } });
    const later = ms => { clearTimeout(timer); if (!stopped) timer = setTimeout(tick, ms); };
    async function tick() {
      if (stopped) return;
      try {
        const r = await root.fetch(opts.url || NOW_URL, {cache: 'no-store'});
        if (r.status === 404 || r.status === 405 || r.status === 501) { stop(true); return; }
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const d = await r.json();
        if (!d || d.format !== NOW_FORMAT) { stop(true); return; }       // not this Toolkit's server
        failed = 0; last = d; render(d, false);
      } catch (e) {
        failed += 1;
        if (last) render(last, true);
      }
      later(failed ? Math.min(NOW_RETRY_MAX, NOW_MS * Math.pow(2, failed)) : doc.hidden ? NOW_HIDDEN_MS : NOW_MS);
    }
    doc.addEventListener('visibilitychange', () => { if (!doc.hidden && !stopped) later(0); });
    later(300);
    apply();
    nowOn = {stop, tick, panel, menu, list: parts[0].list, menuList: menu ? parts[1].list : null, summary: parts[0].sum,
      toggle: parts[0].toggle, hide: parts[0].hide, state: () => state, setState, stopped: () => stopped};
    return nowOn;
  }
  const HELP_CSS = '.awhelp{position:fixed;top:64px;right:16px;z-index:2147483000;width:min(420px,calc(100vw - 32px));max-height:calc(100vh - 80px);overflow:auto;' +
    'background:#162433;color:#edf3fa;border:1px solid #6a85a3;border-radius:8px;padding:12px 16px;box-shadow:0 6px 24px #000a;font:14px/1.5 system-ui,sans-serif}' +
    '.awhelp h2{font-size:16px;margin:0 0 6px;color:#ffe28a}.awhelp p{margin:0 0 6px}.awhelp ul{margin:0 0 8px;padding-left:18px}.awhelp a{color:#8bd5ff}' +
    '.awhelp button{float:right;background:#203346;color:#edf3fa;border:1px solid #456;border-radius:5px;padding:2px 8px;cursor:pointer}' +
    '.awhelp button.awnowshow{float:none}.awhelp .small{font-size:12px}';
  // the line of the help panel that brings a hidden running panel back ('' while it is not hidden)
  const helpNow = () => nowOn && !nowOn.stopped() && nowOn.state() === 'hidden'
    ? '<p><button type="button" class="awnowshow">Show the running panel</button> <span class="small">It is hidden on this browser.</span></p>' : '';
  let helpPanel = null, helpAnchor = null;
  function closeHelp() {
    if (!helpPanel) return;
    helpPanel.remove(); helpPanel = null;
    if (helpAnchor) { helpAnchor.setAttribute('aria-expanded', 'false'); try { helpAnchor.focus(); } catch (_) { /* gone */ } }
    root.document.removeEventListener('keydown', onHelpKey, true); root.document.removeEventListener('mousedown', onHelpOutside, true);
  }
  function onHelpKey(e) { if (e.key === 'Escape') { e.preventDefault(); closeHelp(); } }
  function onHelpOutside(e) { if (helpPanel && !helpPanel.contains(e.target) && e.target !== helpAnchor) closeHelp(); }
  // help(key, anchor): open (or, when open, close) the panel for a page key (world, local, inspector, monitor, meshes, seam).
  function help(key, anchor) {
    const doc = root.document;
    if (helpPanel) { const was = helpAnchor; closeHelp(); if (was === anchor) return null; }
    const h = HELP[key] || HELP.world;
    if (!doc.getElementById('aw-help-css')) { const st = doc.createElement('style'); st.id = 'aw-help-css'; st.textContent = HELP_CSS; doc.head.appendChild(st); }
    const p = doc.createElement('div');
    p.className = 'awhelp'; p.setAttribute('role', 'dialog'); p.setAttribute('aria-label', 'Help: ' + h[0]); p.tabIndex = -1;
    p.innerHTML = '<button type="button" class="awhelpclose" aria-label="Close help">Close</button><h2>' + esc(h[0]) + '</h2><p>' + esc(h[1]) + '</p><ul>' +
      h[2].map(t => '<li>' + esc(t) + '</li>').join('') + '</ul>' + helpNow() + '<p><a href="' + DOCS + h[3] + '" target="_blank" rel="noopener">Read more: docs/' + esc(h[3]) + '</a></p><p class="small" style="font-size:12px;color:#9fb3c8">' + esc(NOTE) + '</p>';
    doc.body.appendChild(p);
    helpPanel = p; helpAnchor = anchor || null;
    if (anchor) anchor.setAttribute('aria-expanded', 'true');
    p.querySelector('.awhelpclose').onclick = closeHelp;
    if (helpNow()) { const show = p.querySelector('.awnowshow'); if (show) show.onclick = () => { nowOn.setState('collapsed'); closeHelp(); }; }
    doc.addEventListener('keydown', onHelpKey, true); doc.addEventListener('mousedown', onHelpOutside, true);
    try { p.focus(); } catch (_) { /* no focus */ }
    return p;
  }
  function markup(subtitle) {
    return '<img src="' + esc(root.AW_LOGO_SRC || LOGO) + '" alt="AmiWind" onerror="this.style.display=\'none\'">' +
      '<h1>Toolkit<button type="button" class="awnote" title="' + esc(NOTE) + '" aria-label="Help for this page" aria-haspopup="dialog" aria-expanded="false">?</button>' +
      '<small title="Set by hand when the Toolkit is next updated">' + esc(VERSION_TEXT) + '</small></h1>' +
      (subtitle ? '<span class="awsub">' + esc(subtitle) + '</span>' : '');
  }
  function mount(subtitle, hide) {
    if (root.parent !== root || !root.document) return false;      // embedded: the index header is above
    if (!root.document.body) { root.document.addEventListener('DOMContentLoaded', () => mount(subtitle, hide)); return true; }
    const style = root.document.createElement('style'); style.textContent = CSS + NAV_CSS; root.document.head.appendChild(style);
    const bar = root.document.createElement('div'); bar.className = 'awhead'; bar.innerHTML = markup(subtitle);
    const links = root.document.createElement('nav'); links.className = 'awnav'; links.setAttribute('aria-label', 'Toolkit pages');
    links.innerHTML = nav(KEYS[subtitle], root.location && root.location.search);
    root.document.body.insertBefore(links, root.document.body.firstChild);
    root.document.body.insertBefore(bar, links);
    burger(links, links.querySelector('.awburger'));
    const helpBtn = bar.querySelector('.awnote');
    if (helpBtn) helpBtn.onclick = () => help(KEYS[subtitle] || 'world', helpBtn);       // a button: click, Enter and Space all arrive here
    const size = () => root.document.documentElement.style.setProperty('--awh', (bar.offsetHeight + links.offsetHeight) + 'px');
    size();       // pages that size to the window subtract it
    // what runs now: the lines at the right of the logo row, the dots on the page links (the links are in the order of PAGES)
    const linkFor = key => { const i = PAGES.findIndex(p => p[2] === key); return i < 0 ? null : links.querySelectorAll('.awlinks a')[i] || null; };
    now({bar, fold: links, burger: links.querySelector('.awburger'), dotFor: linkFor, onSize: size});
    for (const sel of [].concat(hide || [])) for (const el of root.document.querySelectorAll(sel)) el.style.display = 'none';
    return true;
  }
  // A page without a script of its own to call mount from names itself on the tag:
  //   <script src="header.js" data-subtitle="3D Map Inspector" data-hide="header h1"></script>
  const tag = typeof document !== 'undefined' && document.currentScript;
  if (tag && tag.dataset && tag.dataset.subtitle) mount(tag.dataset.subtitle, tag.dataset.hide || '');
  const api = {VERSION_TEXT, LOGO, NOTE, markup, mount, help, nav, burger, HELP, KEYS, PAGES, NARROW, BURGER_CSS,
    NOW_URL, NOW_FORMAT, NOW_MS, NOW_HIDDEN_MS, NOW_SHOWN, NOW_CSS, DOT_PAGES, NOW_STATE_KEY, NOW_STATES, NOW_START, now, nowLines, nowDots,
    nowPanel, nowSummary, nowLeftOut, paintDots, nowSpan, nowStamp, withServed,
    SERVER_URL, VERSION_URL, SERVER_FORMAT, SERVER_MS, SERVER_MISSES, serverVerdict, serverText, serverWatch};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.AmiWindToolkitHeader = api;
})(typeof window !== 'undefined' ? window : this);
