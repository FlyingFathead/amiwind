// SPDX-License-Identifier: GPL-3.0-only
// The CHIM Progress Tracker's headline, shared by the Toolkit page (index.html) and the World Map page run on its own.
// ChimHead.render(el, headline, history, onPick, picked): "<island> Done: <done> of <cells> (<pct> %)" with cell/terrain complete, other islands separately, the breakdown
// below it (every number picks those cells on the map) and a small history line (passed cells per day).
// Data with the legend groups (tools/cell_progress.py classify, TOOLKIT-LEGEND-STATES-UNCLEAR-48) draws the chips under three
// headers: In the game, Not in the game yet, Beyond the world's edge: settled. A chip whose count is 0 waits in the "More
// states" fold-out and comes back by itself when it has cells. Older data draws the flat row of chips as before.
// A cell is successful when it is converted and every measured audit passed; unmeasured audits are counted apart and
// never as passed. Nothing here reads game data: it only draws the numbers it is given.
(function (root) {
  const esc = t => String(t).replace(/[&<>"]/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[ch]));
  const PARTS = [
    ['complete', 'Fully approved cells', '#7dffa6'],
    ['terrain_complete', 'Fully approved terrain', '#7dffa6'],
    ['complete_unlit', 'cell complete, awaiting lighting', 'repeating-linear-gradient(135deg,#7dffa6 0 4px,#00e5ff 4px 7px)'],
    ['terrain_complete_unlit', 'terrain complete, awaiting lighting', 'repeating-linear-gradient(135deg,#7dffa6 0 4px,#00e5ff 4px 7px)'],
    ['approved', 'maintainer-approved', '#ffd23f'],
    ['playtested', 'playtested', '#2ec4b6'],
    ['audits_passed', 'passed (something deferred)', '#46c37b'],
    ['converted_failing', 'converted, failing audits', '#e5484d'],
    ['not_converted', 'not converted (tried, could not finish)', '#c2185b'],
    ['converted_unmeasured', 'converted, nothing measured', '#6ea4df'],
    ['not_started', 'not started', '#8a9bad'],
    ['empty_sea', 'empty sea', '#2f7fa6'],
    ['sea_in_game', 'sea, in the game (CHIM)', 'repeating-linear-gradient(135deg,#2f7fa6 0 4px,#7dffa6 4px 7px)'],
    ['ocean', 'open ocean, not counted as done (shared ocean chunk made, not yet placed)', '#c0c6cc'],
    ['hull_policy_pending', 'hull policy pending', '#b07ae0'],
  ];
  // The grouped chips: state -> [label, colour, hover text]. The colours are the map's (world-map.html CHIM_BUCKETS).
  const STRIPES = (a, b) => 'repeating-linear-gradient(135deg,' + a + ' 0 4px,' + b + ' 4px 7px)';
  const SETTLED_GREY = '#5a626b';
  const SETTLED_TEXT = "No cell exists here in the original game data. AmiWind's edge current turns the player back before this point, so there is nothing to build.";
  const STATE_PARTS = {
    complete: ['Fully approved cells', '#7dffa6', 'Not a single polygon off, every audit passed, lit like the original, approved by the project maintainer'],
    terrain_complete: ['Fully approved terrain', '#7dffa6', 'The same for everything but the actors: not a single polygon off, every audit passed, lit, approved'],
    complete_unlit: ['cell complete, awaiting lighting', STRIPES('#7dffa6', '#00e5ff'), 'Cell complete except the lighting audit'],
    terrain_complete_unlit: ['terrain complete, awaiting lighting', STRIPES('#7dffa6', '#00e5ff'), 'Terrain complete except the lighting audit'],
    approved: ['maintainer-approved', '#ffd23f', 'In the game and approved by the maintainer'],
    playtested: ['playtested', '#2ec4b6', 'In the game and playtested'],
    audits_passed: ['passed (something deferred)', '#46c37b', 'In the game; every measured audit passed, something placed is still deferred'],
    converted_unmeasured: ['in the game, nothing measured', '#6ea4df', 'In the newest build; no audit measured yet'],
    sea_in_game: ['sea, in the game', STRIPES('#2f7fa6', '#7dffa6'), 'Sea cells the newest build holds: empty sea and open water the game defines'],
    solstheim: ['Solstheim (Bloodmoon)', '#7f6fb0', 'Solstheim, the Bloodmoon island: not in the game yet'],
    not_started: ['not started', '#8a9bad', 'Cells the game defines that the conversion has not reached yet'],
    not_in_build: ['converted, not in the newest build', '#4f6f93', 'Converted cells the newest ingested build does not hold'],
    empty_sea: ['empty sea, not in the newest build', '#2f7fa6', 'Sea cells measured empty that the newest build does not hold'],
    ocean: ['open sea, not in the newest build', '#c0c6cc', 'Open sea the game defines (a cell record without LAND) that the newest build does not hold'],
    converted_failing: ['converted, failing audits', '#e5484d', 'At least one audit failed or the conversion reported an error'],
    not_converted: ['not converted (tried, could not finish)', '#c2185b', 'The conversion was tried and could not finish the cell'],
    hull_policy_pending: ['hull policy pending', '#b07ae0', 'Converted; only a standing-hull chain deeper than the limit is left'],
    settled: ['settled', SETTLED_GREY, SETTLED_TEXT],
  };
  const GROUP_HINTS = {in_game: 'What the newest ingested build ships', not_in_game: 'Work left',
    settled: SETTLED_TEXT + ' Counted toward "accounted for", never toward the cells in the game.'};
  const MORE_KEY = 'amiwind-chim-more-1', OPEN = '\u25be', CLOSED = '\u25b8';
  function moreOpen() { try { return root.localStorage.getItem(MORE_KEY) === 'open'; } catch (_) { return false; } }
  function setMoreOpen(v) { try { root.localStorage.setItem(MORE_KEY, v ? 'open' : 'closed'); } catch (_) { /* no storage: lasts until reload */ } }
  // The group is one full-width block; the rule under its rows is positioned against the headline box itself, so it runs from
  // window edge to window edge whatever padding the headline has (the page header's 1px line colour, var(--line)); the
  // headline keeps the page header's 16px left and right padding, so the rows never start at the window edge.
  const CSS = '#chimhead{position:relative;padding-left:16px;padding-right:16px}.chimrows{display:block;flex:0 0 100%;width:100%;padding-bottom:6px}' +
    '.chimrows .chimrow{display:block;margin:1px 0;white-space:normal;overflow-wrap:anywhere}.chimrows .chimdetail{display:block;margin-left:1.6em;font-size:13px;font-weight:400;color:var(--muted,#9fb3c8)}' +
    '.chimrows .chimdetail b{color:inherit;font-weight:600}.chimsumbar{flex:0 0 100%}.chimsumbar .chimsumbtn{background:none;border:0;color:var(--muted,#9fb3c8);font-size:13px;padding:2px 5px;cursor:pointer}' +
    '.chimsummary{display:flex;flex-wrap:wrap;align-items:center;gap:4px 18px;flex:0 0 100%;width:100%}.chimsummary[hidden]{display:none!important}' +
    '.chimrows .chimrule{position:absolute;left:0;right:0;height:0;border-top:1px solid var(--line,#345)}' +
    '.chimgroups{display:flex;flex-direction:column;gap:4px;width:100%}.chimgroup{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px}' +
    '.chimgh{font-size:12px;font-weight:600;color:#9fb3c8;min-width:13em}.chimgh b{color:#edf3fa}.chimmore .chimmorebtn{background:none;border:0;color:#9fb3c8;padding:2px 5px}' +
    '.chimmore .chimparts[hidden]{display:none!important}.chimgroup[data-group="settled"] button i{opacity:.55}' +
    // the Game of the Year block: a plain arrow at the side of each row that folds (over the pages' own button look), the
    // tree's connecting lines (a trunk down the left, a branch line to each land, the last one ending at its land)
    '#chimhead .chimrows .chimfold{background:none;border:0;border-radius:3px;color:var(--muted,#9fb3c8);font-size:13px;line-height:1;padding:1px 5px 1px 1px;margin:0 2px 0 0;cursor:pointer;vertical-align:1px}' +
    '#chimhead .chimrows .chimfold:hover,#chimhead .chimrows .chimfold:focus-visible{color:var(--ink,#edf3fa);background:#203346}' +
    '.chimrows .chimtree{margin-left:.4em}.chimrows .chimtree[hidden],.chimrows .chimlines[hidden]{display:none!important}' +
    '.chimrows .chimtree>.chimlines{border-left:1px solid #4d6479;padding:1px 0 3px}' +
    '.chimrows .chimbranch{position:relative;padding-left:1.3em}' +
    '.chimrows .chimbranch::before{content:"";position:absolute;left:0;top:0;width:1em;height:.8em;border-left:1px solid #4d6479;border-bottom:1px solid #4d6479}' +
    '.chimrows .chimbranch:not(:last-child)::after{content:"";position:absolute;left:0;top:.8em;bottom:0;border-left:1px solid #4d6479}';
  const fmt = n => (n || 0).toLocaleString();
  function chip(k, n, picked, extra) {
    const [t, c, tip] = STATE_PARTS[k] || [k, '#3a4f66', ''];
    return '<button type="button" data-bucket="' + k + '" aria-pressed="' + (picked === k ? 'true' : 'false') + '" title="' + esc(tip + (extra || '') + '. Click to highlight these cells on the map.') +
      '"><i style="background:' + c + '"></i>' + esc(t) + ' <b>' + fmt(n) + '</b></button>';
  }
  // The grouped chips (layout from ChimLegend.groupLayout's rule, repeated here so the index page needs no other script).
  const GROUPS = [['in_game', 'In the game', ['complete', 'terrain_complete', 'complete_unlit', 'terrain_complete_unlit', 'approved', 'playtested', 'audits_passed', 'converted_unmeasured', 'sea_in_game']],
    ['not_in_game', 'Not in the game yet', ['solstheim', 'not_started', 'not_in_build', 'empty_sea', 'ocean', 'converted_failing', 'not_converted', 'hull_policy_pending']],
    ['settled', "Beyond the world's edge: settled", ['settled']]];
  function layout(h) {
    if (!h || !h.groups || !h.states) return null;
    const out = {groups: [], more: []};
    for (const [id, title, states] of GROUPS) {
      const rows = [];
      for (const s of states) { const n = h.states[s] || 0; if (n) rows.push([s, n]); else out.more.push([s, 0, id]); }
      out.groups.push({id, title, count: h.groups[id] || 0, rows});
    }
    out.accounted = h.groups.accounted_for || 0; out.cells = h.groups.cells || 0;
    return out;
  }
  function groupsHtml(h, picked) {
    const g = layout(h);
    const titles = Object.fromEntries(GROUPS.map(([id, t]) => [id, t]));
    const open = moreOpen();
    return '<span class="chimgroups">' + g.groups.map(x => '<span class="chimgroup" data-group="' + x.id + '"><span class="chimgh" title="' + esc(GROUP_HINTS[x.id]) + '">' + esc(x.title) +
      ' <b>' + fmt(x.count) + '</b></span><span class="chimparts">' + (x.rows.length ? x.rows.map(([k, n]) => chip(k, n, picked)).join('') : '<span class="chimnote">none</span>') + '</span></span>').join('') +
      (g.more.length ? '<span class="chimgroup chimmore"><button type="button" class="chimmorebtn" aria-expanded="' + open + '">' + (open ? OPEN : CLOSED) + ' More states (' + g.more.length +
        ' with no cells now)</button><span class="chimparts"' + (open ? '' : ' hidden') + '>' + g.more.map(([k, n, id]) => chip(k, n, picked, ' (' + titles[id] + ')')).join('') + '</span></span>' : '') +
      '<span class="chimnote" title="In the game plus settled: every cell whose fate is known">accounted for: ' + fmt(g.accounted) + ' of ' + fmt(g.cells) + ' cells (in the game ' +
      fmt(g.groups[0].count) + ' + settled ' + fmt(g.groups[2].count) + '; settled cells never count as in the game)</span></span>';
  }
  function spark(history) {
    const pts = (history || []).filter(h => h && h.land_cells);
    if (pts.length < 2) return '';
    const W = 90, H = 20, max = Math.max(1, ...pts.map(h => h.passed)), n = pts.length;
    const xy = pts.map((h, i) => (i * (W - 4) / (n - 1) + 2).toFixed(1) + ',' + (H - 2 - (H - 4) * h.passed / max).toFixed(1));
    return '<svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="passed cells per day">' +
      '<polyline points="' + xy.join(' ') + '" fill="none" stroke="#46c37b" stroke-width="1.6"/></svg>';
  }
  // Island-wide lighting line (tools/cell_lighting.py): lit is required for both completion levels.
  function lightLine(lt) {
    if (!lt || !lt.status) return '';
    const s = lt.status, r = lt.reach || {};
    return '<span class="chimnote" title="A cell is only complete when it is lit like the original">lighting: lit ' + (s.lit || 0).toLocaleString() +
      ' · partial ' + (s.partial || 0).toLocaleString() + ' · unlit ' + (s.unlit || 0).toLocaleString() + ' · lights baked ' + (r.baked || 0).toLocaleString() +
      ', night lamps only ' + (r.lamp_table || 0).toLocaleString() + ', not represented ' + (r.none || 0).toLocaleString() + '</span>';
  }
  // The headline's rows, one per land and one for the build: [{html, title}]. Every number is the data's own; the release in
  // "eligible for" is the data's eligible_release (computed from VERSION when the data is written).
  const LEGEND = 'Done = converted and eligible for the release (fully approved, awaiting lighting, passed with something deferred, or empty sea). ' +
    'Fully approved cells = not a single polygon off and approved by the project maintainer; fully approved terrain = the same for everything but the actors.';
  const LANDS = [[1, 'Vvardenfell (main game)'], [2, 'Solstheim (Bloodmoon DLC)'], [3, 'Mournhold (Tribunal DLC)']];
  function landRow(label, isl, release) {
    if (!isl) return {html: esc(label) + ': <b>not started</b> · not in the tracker’s cell data yet', title: LEGEND};
    const n = v => (v || 0).toLocaleString();
    if (!isl.done) return {html: esc(label) + ': <b>not started</b> · ' + n(isl.cells) + ' cells', title: LEGEND};
    const pct = (+isl.percent).toFixed(1) + ' %';
    // the land and its main figure on the row; the details (all the other numbers) on a smaller line under it
    return {html: esc(label) + ': <b>Done: ' + n(isl.done) + ' of ' + n(isl.cells) + ' (' + pct + ')</b>' +
      '<span class="chimdetail">' + FULL_CELLS + ' ' + n(isl.complete) + ' · ' + FULL_TERRAIN + ' ' + n(isl.terrain_complete) + '</span>' +
      '<span class="chimdetail">awaiting lighting: ' + n((isl.complete_unlit || 0) + (isl.terrain_complete_unlit || 0)) + '</span>' +
      (isl.eligible != null ? '<span class="chimdetail"><b>eligible for ' + esc(release || 'the next release') + ': ' + n(isl.eligible) + '</b></span>' : ''), title: LEGEND};
  }
  // An expansion's row from the same figures as its card and the completion line (expansion-views.js completion(): rooms and
  // cells done / partial / missing): the rooms in the game are counted, never "not started" while its rooms are in the game
  // (TOOLKIT-DLC-VIEWS-64). exp: completion()'s row of the expansion; isl: its island row of the headline (cells), or none.
  function expansionRow(label, exp) {
    const r = exp.rooms || {}, c = exp.cells || {}, n = v => (v || 0).toLocaleString(), pct = (a, b) => b ? (Math.round(1000 * a / b) / 10).toFixed(1) + ' %' : '';
    const roomsPart = r.total ? 'rooms ' + n(r.done) + ' of ' + n(r.total) + ' in the game (' + pct(r.done, r.total) + ')' : 'no rooms in the tracker';
    const cellsPart = c.total ? 'cells ' + n(c.done) + ' of ' + n(c.total) + ' in the game' : 'no exterior cells in the tracker';
    return {html: esc(label) + ': <b>' + roomsPart + '</b>' +
      '<span class="chimdetail">' + cellsPart + ' · rooms and cells together ' + n(exp.done) + ' of ' + n(exp.total) + ' (' + (+exp.rate).toFixed(1) + ' %)' +
      (r.partial ? ' · rooms partial ' + n(r.partial) : '') + (r.set_aside ? ' · rooms set aside ' + n(r.set_aside) : '') + '</span>',
      title: 'The same numbers as the view switch and the completion line above the map: rooms and cells in the game, partial and missing.'};
  }
  function buildRow(h) {
    if (!(h.groups && h.states)) return null;
    const label = h.in_game_label || h.in_game_build || 'none';
    return {html: '<b>In the game: ' + fmt(h.groups.in_game) + ' cells</b> · newest ingested build ' + esc(label) + ' · accounted for ' + fmt(h.groups.accounted_for) + ' of ' + fmt(h.groups.cells),
      title: 'Build run: ' + (h.in_game_build || 'none')};
  }
  // THE UNIFIED COUNT (TOOLKIT-EXPANSION-COMPLETION-67): with the data's readiness (tools/master_completion.py, through
  // expansion-views.js readiness()), every land gets the same row: open terrain ready, rooms ready, total ready, then one row
  // for all lands together. The approval and lighting audit figures stay, on the line under the land, apart from the count.
  const READY_LABELS = {vvardenfell: 'Vvardenfell (main game)', solstheim: 'Solstheim (Bloodmoon DLC)', mournhold: 'Mournhold (Tribunal DLC)'};
  const SPECIAL_TEXT = 'special interiors, in the game as room maps of our own';   // as expansion-views.js SPECIAL_TEXT
  const figText = f => fmt(f.ready) + ' of ' + fmt(f.total) + ' (' + (+f.percent).toFixed(1) + ' %)';
  const readyCounts = x => 'open terrain ready <b>' + figText(x.terrain) + '</b> · rooms ready <b>' + figText(x.rooms) + '</b> · total ready <b>' + figText(x.total) + '</b>';
  function notReadyText(land) {
    const part = (name, p) => ((p && p.not_ready) || []).map(r => name + ' ' + r.label + ' ' + fmt(r.count));
    const bits = part('open terrain:', land.terrain).concat(part('rooms:', land.rooms));
    const asT = (land.rooms && land.rooms.as_terrain) || [];
    // the special interiors are ready rooms (in the count), named from the data, never a reason (TRACKER-ROOM-MAPS-NOT-READY-67)
    const special = (land.rooms && land.rooms.special) || [];
    return (bits.length ? 'not ready: ' + bits.join(' · ') : 'not ready: none') +
      (asT.length ? ' · ' + fmt(asT.length) + ' district' + (asT.length === 1 ? '' : 's') + ' counted once, as open terrain' : '') +
      (special.length ? ' · ' + SPECIAL_TEXT + ': ' + special.join('; ') : '');
  }
  // A land's row: its heading (the land and its three columns) and its lines (the audits and what is not ready).
  function readinessRow(land, isl, release) {
    const audit = isl && isl.cells ? '<span class="chimdetail">audits (open terrain): ' + FULL_CELLS + ' ' + fmt(isl.complete) + ' · ' + FULL_TERRAIN + ' ' + fmt(isl.terrain_complete) +
      ' · awaiting lighting ' + fmt((isl.complete_unlit || 0) + (isl.terrain_complete_unlit || 0)) + ' · passed, something deferred ' + fmt(isl.audits_passed) +
      (isl.eligible != null ? ' · eligible for ' + esc(release || 'the next release') + ': ' + fmt(isl.eligible) : '') + '</span>' : '';
    const head = esc(READY_LABELS[land.id] || land.name) + ': ' + readyCounts(land), lines = audit + '<span class="chimdetail">' + esc(notReadyText(land)) + '</span>';
    return {head, lines, html: head + lines, title: null};
  }
  // TOOLKIT-PROGRESS-MWSCRIPT-MASTERS-69: the game's scripts in each land's block, in the same style, from the data's
  // completion.script_summary (tools/master_completion.py, counted from the MWScript tracker at the ingest): used in the
  // original, run, AmiWind adaptation (feature complete only), not yet; the scripts the original never runs on their own
  // line, never counted toward completion; and, on the All lands row, the functions' effect in play.
  const UNUSED_TEXT = 'not used in the original game (never runs there either)';
  const scriptFig = s => fmt(s.done) + ' of ' + fmt(s.used) + (s.used ? ' (' + (Math.round(1000 * s.done / s.used) / 10).toFixed(1) + ' %)' : '');
  // onRow: the figure "scripts ready" already stands on the row above (the Game of the Year row), so the line starts with the parts
  function scriptsLine(s, onRow) {
    if (!s) return '';
    return '<span class="chimdetail">' + (onRow ? 'scripts: ' : 'scripts ready <b>' + scriptFig(s) + '</b> · ') + 'used in the original ' + fmt(s.used) +
      ' · run ' + fmt(s.run) + ' · AmiWind adaptation ' + fmt(s.adaptation) + ' · not yet ' + fmt(s.not_yet) + '</span>' +
      '<span class="chimdetail">' + UNUSED_TEXT + ': ' + fmt(s.unused) + ' · not counted</span>';
  }
  function functionsLine(f) {
    if (!f) return '';
    return '<span class="chimdetail">script functions, effect in play: full <b>' + fmt(f.full) + ' of ' + fmt(f.called) + '</b> · in part ' + fmt(f.part) +
      ' · none ' + fmt(f.none) + ' · seen in play ' + fmt(f.seen_in_play) + '</span>';
  }
  // THE GAME OF THE YEAR TREE (TOOLKIT-COMPLETION-GOTY-73; the maintainer, 10 December 2026: the whole game on top, the
  // rest as its branches, neat, and foldable so it does not always take the space). The data's all-lands figures (never
  // recounted here; tools/master_completion.py writes them as the sums of the three lands) lead as the Full Morrowind Game
  // of the Year Edition: one row with open terrain, rooms, total and scripts ready, its script lines under it, then the
  // lands as branches in the order of the games (Morrowind, Tribunal, Bloodmoon), each with its own lines.
  const GOTY_LABEL = 'Full Morrowind Game of the Year Edition (Morrowind + Tribunal + Bloodmoon)';
  const GOTY_ORDER = ['vvardenfell', 'mournhold', 'solstheim'];
  function readinessRows(h, ready, scripts) {
    const isl = h.islands || [], title = ready.definition || '';
    const lands = (scripts && scripts.lands) || {}, help = scripts && scripts.definition ? title + ' ' + scripts.definition : title;
    const rank = l => { const i = GOTY_ORDER.indexOf(l.id); return i < 0 ? GOTY_ORDER.length : i; };
    const rows = ready.lands.slice().sort((a, b) => rank(a) - rank(b)).map(l => {
      const r = readinessRow(l, isl.find(i => i.island === l.island), h.eligible_release), lines = r.lines + scriptsLine(lands[l.id]);
      return {kind: 'land', id: String(l.id), head: r.head, lines, html: r.head + lines, title: help};
    });
    const s = scripts && scripts.all;
    const head = '<b>' + esc(GOTY_LABEL) + '</b>: ' + readyCounts(ready.all) + (s ? ' · scripts ready <b>' + scriptFig(s) + '</b>' : '');
    const lines = scripts ? scriptsLine(s, true) + functionsLine(scripts.functions) : '';
    rows.unshift({kind: 'goty', head, lines, html: head + lines, title: help});
    return rows;
  }
  // The fold of the tree, kept per browser (localStorage, every access guarded): the whole block starts folded to its one
  // Game of the Year row on a first visit; a land's lines are open until that land is folded.
  const TREE_KEY = 'amiwind-chim-goty-1';
  let memTree = null;
  function treeState() {
    if (memTree) return memTree;
    let saved = null;
    try { saved = JSON.parse(root.localStorage.getItem(TREE_KEY)); } catch (_) { saved = null; }
    const lands = saved && saved.lands && typeof saved.lands === 'object' ? saved.lands : {};
    memTree = {open: !!(saved && saved.open === true), lands: Object.assign({}, lands)};
    return memTree;
  }
  const treeOpen = key => key === 'goty' ? treeState().open : treeState().lands[key] !== false;
  function setTree(el, key, open) {
    key = String(key);
    if (!/^[\w-]+$/.test(key)) return;
    const st = treeState();
    if (key === 'goty') st.open = !!open; else st.lands[key] = !!open;
    try { root.localStorage.setItem(TREE_KEY, JSON.stringify(st)); } catch (_) { /* no storage: lasts until the page closes */ }
    const btn = el && el.querySelector('button[data-fold="' + key + '"]'), body = el && el.querySelector('[data-foldbody="' + key + '"]');
    if (body) body.hidden = !open;
    if (btn) { btn.setAttribute('aria-expanded', open ? 'true' : 'false'); btn.textContent = open ? OPEN : CLOSED; }
  }
  const foldBtn = (key, open, what) => '<button type="button" class="chimfold" data-fold="' + esc(key) + '" aria-expanded="' + open +
    '" title="' + esc('Fold or unfold ' + what) + '" aria-label="' + esc('Fold or unfold ' + what) + '">' + (open ? OPEN : CLOSED) + '</button>';
  const rowDiv = r => '<div class="chimrow"' + (r.title ? ' title="' + esc(r.title) + '"' : '') + '>' + r.html + '</div>';
  // the block: the Game of the Year row with the arrow at its side, then (unfolded) its lines and the lands as branches
  // with connecting lines; the rows that are not part of it (the build) follow under the block
  function treeHtml(rows) {
    const goty = rows.find(r => r.kind === 'goty'), lands = rows.filter(r => r.kind === 'land'), rest = rows.filter(r => !r.kind);
    const tip = r => r.title ? ' title="' + esc(r.title) + '"' : '', open = treeOpen('goty');
    const branch = l => {
      const o = treeOpen(l.id), name = l.head.split(':')[0];
      return '<div class="chimbranch" data-land="' + esc(l.id) + '"><div class="chimrow"' + tip(l) + '>' + foldBtn(l.id, o, name + ', its lines') + l.head + '</div>' +
        '<div class="chimlines" data-foldbody="' + esc(l.id) + '"' + (o ? '' : ' hidden') + '>' + l.lines + '</div></div>';
    };
    return '<div class="chimgoty"><div class="chimrow chimgotyrow"' + tip(goty) + '>' + foldBtn('goty', open, 'the Game of the Year block (the lands under it)') + goty.head + '</div>' +
      '<div class="chimtree" data-foldbody="goty"' + (open ? '' : ' hidden') + '>' + (goty.lines ? '<div class="chimlines">' + goty.lines + '</div>' : '') +
      lands.map(branch).join('') + '</div></div>' + rest.map(rowDiv).join('');
  }
  // expansions: expansion-views.js completion(doc) (the World Map page sends it with the headline), or nothing (older pages):
  // then the expansion rows are made from the headline's cells alone, as before. readiness: the unified count (above), which
  // replaces the land rows when it is given.
  const EXPANSION_OF = {2: 'bloodmoon', 3: 'tribunal'};
  function headRows(h, expansions, ready, scripts) {
    if (ready && ready.lands && ready.all) {
      const b0 = buildRow(h);
      return b0 ? readinessRows(h, ready, scripts).concat([b0]) : readinessRows(h, ready, scripts);
    }
    const isl = h.islands || [];
    const rows = LANDS.map(([id, label]) => {
      const exp = expansions && EXPANSION_OF[id] ? expansions.find(e => e.id === EXPANSION_OF[id] && e.present) : null;
      return exp && exp.rooms && exp.rooms.total ? expansionRow(label, exp) : landRow(label, isl.find(i => i.island === id), h.eligible_release);
    });
    const b = buildRow(h);
    return b ? rows.concat([b]) : rows;
  }
  // TOOLKIT-HEADLINE-ROWS-INLINE-64: the rows were inline spans, so Firefox (and any browser without the page's own CSS) ran them
  // into one line ("1 390Solstheim"). Real block elements, one <div class="chimrow"> per land and one for the build, inside one
  // full-width <div class="chimrows chimtitle"> (chimtitle keeps the group at the top of the World Map's page header); the layout
  // CSS is injected with the script, so every page that draws the headline gets it.
  function rowsHtml(h, expansions, ready, scripts) {
    const rows = headRows(h, expansions, ready, scripts);
    return '<div class="chimrows chimtitle">' + (rows.some(r => r.kind === 'goty') ? treeHtml(rows) : rows.map(rowDiv).join('')) + '<div class="chimrule"></div></div>';
  }
  const FULL_CELLS = 'Fully approved cells:', FULL_TERRAIN = 'Fully approved terrain:';
  // The fold state of the summary block, kept per browser in localStorage (every access guarded; without storage it lasts until reload).
  const SUM_KEY = 'amiwind-chim-summary-1';
  let memFolded = null;
  function summaryFolded() {
    if (memFolded !== null) return memFolded;
    try { return root.localStorage.getItem(SUM_KEY) === 'closed'; } catch (_) { return false; }
  }
  function setSummary(el, folded) {
    memFolded = !!folded;
    try { root.localStorage.setItem(SUM_KEY, folded ? 'closed' : 'open'); } catch (_) { /* no storage: lasts until the page closes */ }
    const btn = el && el.querySelector('.chimsumbtn'), body = el && el.querySelector('.chimsummary');
    if (body) body.hidden = !!folded;
    if (btn) { btn.setAttribute('aria-expanded', folded ? 'false' : 'true'); btn.textContent = (folded ? CLOSED : OPEN) + ' Tracker summary'; }
  }
  function render(el, h, history, onPick, picked, opts) {
    if (!el) return;
    const doc = el.ownerDocument;
    if (doc && doc.head && !doc.getElementById('chim-head-css')) {
      const st = doc.createElement('style'); st.id = 'chim-head-css'; st.textContent = CSS; doc.head.appendChild(st);
    }
    if (!h) { el.innerHTML = ''; el.hidden = true; return; }
    el.hidden = false;
    const grouped = !!(h.groups && h.states);
    const hist = (history || []).slice(-5).map(x => esc(x.date.slice(5, 10)) + ' ' + x.passed).join(' · ');
    const rest = (grouped ? groupsHtml(h, picked) : '<span class="chimparts">' +
      PARTS.filter(([k]) => k !== 'sea_in_game' || h.sea_in_game != null).map(([k, t, c]) => '<button type="button" data-bucket="' + k + '" aria-pressed="' + (picked === k ? 'true' : 'false') +
        '" title="Highlight these cells on the map"><i style="background:' + c + '"></i>' + esc(t) + ' <b>' + (h[k] || 0).toLocaleString() +
        '</b></button>').join('') +
      '</span>') + lightLine(h.lighting) + '<span class="chimnote">unmeasured audits on ' + (h.with_unmeasured_audits || 0) + ' converted cell' +
      (h.with_unmeasured_audits === 1 ? '' : 's') + ' (never counted as passed)</span>' +
      (hist ? '<span class="chimhist" title="Passed cells per day, last five days">' + spark(history) + ' ' + hist + '</span>' : '');
    // The summary under the rows (chips, accounted for, lighting, unmeasured, history) folds as one block; the choice is kept per
    // browser. A page with its own fold for it (the World Map's legend block) passes opts.noFold and gets the plain pieces.
    const fold = !(opts && opts.noFold), folded = summaryFolded();
    el.innerHTML = rowsHtml(h, opts && opts.expansions, opts && opts.readiness, opts && opts.scripts) +(fold ? '<div class="chimsumbar"><button type="button" class="chimsumbtn" aria-expanded="' + !folded + '" title="Fold or unfold the tracker summary">' +
      (folded ? CLOSED : OPEN) + ' Tracker summary</button></div><div class="chimsummary"' + (folded ? ' hidden' : '') + '>' + rest + '</div>' : rest);
    const sumBtn = el.querySelector('.chimsumbtn');
    if (sumBtn) sumBtn.onclick = () => setSummary(el, sumBtn.getAttribute('aria-expanded') === 'true');
    for (const b of el.querySelectorAll('button[data-bucket]')) b.onclick = () => onPick && onPick(b.dataset.bucket);
    for (const b of el.querySelectorAll('button[data-fold]')) b.onclick = () => setTree(el, b.getAttribute('data-fold'), b.getAttribute('aria-expanded') !== 'true');
    const more = el.querySelector('.chimmorebtn');
    if (more) more.onclick = () => {
      const open = more.getAttribute('aria-expanded') !== 'true';
      setMoreOpen(open);
      more.setAttribute('aria-expanded', open ? 'true' : 'false');
      more.textContent = (open ? OPEN : CLOSED) + more.textContent.slice(1);
      more.nextElementSibling.hidden = !open;
    };
  }
  const api = {render, setSummary, summaryFolded, SUM_KEY, rowsHtml, headRows, expansionRow, readinessRows, scriptsLine, functionsLine, UNUSED_TEXT, CSS, PARTS, STATE_PARTS, GROUPS, SETTLED_TEXT, SETTLED_GREY, layout, groupsHtml, MORE_KEY,
    GOTY_LABEL, GOTY_ORDER, TREE_KEY, treeState, setTree, treeHtml};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.ChimHead = api;
})(typeof window !== 'undefined' ? window : this);
