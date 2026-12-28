// SPDX-License-Identifier: GPL-3.0-only
// The Map page's arithmetic and file formats (amiwind-toolkit/map.html), apart from the page so tests run it
// (tests/test_toolkit_map.js). The formats are those of tools/map_paths.py, line for line: an .awpoint ("AWPOINT 1"),
// the page's save (aw-map-path-1), a recorded walk ("aw-route 1", the engine's awdbg/routes/NAME.route) and a run's
// trail (aw-run-trail-1). One coordinate system everywhere: the game's global units, 8192 to a cell.
(function (root) {
  'use strict';
  const CELL = 8192, MAP_SCALE = 0.25, VERTS = 65, VERTEX = 128, SQUARES = 16;
  const AWPOINT = 'AWPOINT 1', PATH_FORMAT = 'aw-map-path-1', ROUTE = 'aw-route 1', TRAIL = 'aw-run-trail-1';
  // the waypoint file's limits, the engine's (dbg goto waypoint): 4096 points, 7 digits, a line of 128 bytes, a map
  // of 39 bytes, a file name of 39
  const MAX_POINTS = 4096, MAX_COORD = 1e7, MAX_TEXT = 1 << 20, MAX_NOTES = 4, MAX_NOTE = 120, MAX_TITLE = 80;
  const MAX_LINE = 128, MAP_MAX = 39, MAX_FREE_NOTE = 4000, MAX_COMMENT = 1000, COMMENT = 'comment';
  const NAME = /^[A-Za-z0-9_-]{1,39}$/, ROUTE_NAME = /^[A-Za-z0-9_-]{1,31}$/, COLOUR = /^#[0-9A-Fa-f]{6}$/;
  const NOTE = /^[\x20-\x7e]{1,120}$/, TITLE = /^[\x20-\x7e]{1,80}$/;
  const NODE = /^(door|place|transport|aw|path|pin):[\x20-\x7e]{1,100}$/;
  const EXAMPLE_PLACE = /^[A-Za-z0-9][A-Za-z0-9 ',_-]{0,39}$/;
  // a From or To that is a stretch of road or path, not a named place: the place check says nothing about it
  // (map_paths.py ROAD_STRETCH, the same words)
  const ROAD_STRETCH = /\b(?:road|roads|path|paths|trail|track|roadside|crossroads?)\b/i;
  const POINT_LINE = /^([+-]?\d{1,7})[ \t]+([+-]?\d{1,7})[ \t]+([+-]?\d{1,7})[ \t]*$/;
  const HEAD_ROWS = ['from', 'to', 'drawn by', 'saved', 'committed', 'state', 'from place', 'to place', 'title place', 'note place'];
  const OWN_ROWS = ['name=', 'from:', 'to:', 'drawn by:', 'saved:', 'committed:', 'state:', 'note:', 'note+', 'warning:', 'place:',
    'from place:', 'to place:', 'title place:', 'note place:'];
  const bytes = s => (typeof TextEncoder !== 'undefined') ? new TextEncoder().encode(s).length : unescape(encodeURIComponent(s)).length;
  // The engine's walk limit: engine/aga/src/quakedef.h AW_WALKABLE_Z (the map's index.json "engine" carries it),
  // the step a walker climbs: 8.5 map units (tools/player_hull.py STEP_HEIGHT) = 34 global units.
  const WALKABLE_Z = 0.69, STEP_UNITS = 34, CLIMB = 256, PROFILE_STEP = 64, STEEP_RUN = 128;
  const slopeRise = wz => Math.sqrt(1 - wz * wz) / wz;
  const SLOPE_RISE = slopeRise(WALKABLE_Z);
  // The legend: one colour per kind of line, the same in the still (tools/game_map.py LEGEND).
  // Drawn, Planned and Walked are three layers of their own (hand, planned, recorded), each shown or hidden apart.
  const LEGEND = {hand: '#4da3ff', planned: '#ff79c6', recorded: '#ffd60a', verified: '#34c759', failed: '#ff453a',
    door: '#bf5af2', steep: '#ff9500'};
  const LEGEND_TEXT = {hand: 'drawn by hand', planned: 'planned by the route check', recorded: 'recorded movement',
    verified: 'verified walkable', failed: 'failed or blocked', door: 'door, travel or map change', steep: 'too steep'};

  // ---- coordinates: ONE conversion between the page and the game. VIEW {x, y, s}: the global point at the canvas's
  // centre and the screen pixels a unit; W x H the canvas. A global point's screen pixel, a screen pixel's global
  // point, and a global point in the game's own whole units: what a placed point keeps, the .awpoint writes, the
  // readout and the tips show (tools/map_paths.py _int rounds the same way, half up) ----
  function toScreen(view, W, H, x, y) { return [(x - view.x) * view.s + W / 2, (view.y - y) * view.s + H / 2]; }
  function toWorld(view, W, H, px, py) { return [(px - W / 2) / view.s + view.x, view.y - (py - H / 2) / view.s]; }
  function gameUnits(x, y, z) { return [int(x), int(y), int(z === null || z === undefined ? 0 : z)]; }
  // the surface a follow-ground point moves on: GROUND (null where there is no land), or where the ground lies under
  // WATER (that place's water level, from the map) the water's level, and then the point is a swim point
  function surface(ground, water) {
    if (typeof water !== 'number' || !isFinite(water)) throw new Error('the water level is a number from the map');
    if (ground === null || ground === undefined || ground < water) return {z: water, swim: true};
    return {z: ground, swim: false};
  }
  // a point put on the map at X Y (global units): FOLLOWGROUND on (the default), its Z is the surface there, filled in
  // (GROUND the land's height or null where there is none; WATER that place's water level from the map; LANDCELL: X Y
  // lies in a land cell, so a null GROUND is a height not read yet, never water): {g, zsrc 'land' | 'water'}; off,
  // the ground's height as the start of its own Z: {g, zsrc 'own'}
  // DECK (deckAt) the bridge, dock, platform, walkway, steps or stairs the point is on: follow ground takes it, not the
  // land or the water under it, at its walking surface there as the map reads it from the collision (deckHeight;
  // "world": the deck's own height comes from the build's world, which Validate writes in); a deck whose walking
  // surface the map has not read gives no height (unmeasured, never its top): the point is put on the ground as drawn
  // and its tip says so (unmeasuredAt)
  // NEAR: the height the walker comes from (the path's point before), which of a deck's levels it is put on
  function placePoint(x, y, ground, water, followground, landCell, deck, near) {
    if (followground === false) return {g: gameUnits(x, y, ground), zsrc: 'own', notes: []};
    const h = deck ? deckHeight(deck, x, y, near) : null;
    if (h !== null) return {g: gameUnits(x, y, h), zsrc: 'world', notes: [], deck: deckMark(deck, h)};
    if ((ground === null || ground === undefined) && landCell) return {g: gameUnits(x, y, 0), zsrc: 'land', notes: []};
    const s = surface(ground, water);
    return {g: gameUnits(x, y, s.z), zsrc: s.swim ? 'water' : 'land', notes: []};
  }
  // a swim point: one a follow-ground path keeps on the water's surface (its own mark on the map, "swim" in its tip)
  const swimPoint = (path, pt) => !!path && path.followground !== false && !!pt && pt.zsrc === 'water';
  function cellOf(x, y) { return [Math.floor(x / CELL), Math.floor(y / CELL)]; }
  // The engine's local coordinates in a cell's frame (tools/chim/regions.py: the frame's origin is the cell's centre)
  function cellLocal(x, y, z) {
    const [cx, cy] = cellOf(x, y);
    return [(x - (cx * CELL + CELL / 2)) * MAP_SCALE, (y - (cy * CELL + CELL / 2)) * MAP_SCALE, z * MAP_SCALE];
  }
  // The game's own overview (world/map.awm): the engine's place of a global point on it (aw_worldui.c map_player)
  function overviewPixel(ov, x, y) {
    const b = ov.bounds_units, [w, h] = ov.size;
    return [(x - b[0]) * w / (b[2] - b[0]), (b[3] - y) * h / (b[3] - b[1])];
  }
  function overviewGlobal(ov, px, py) {
    const b = ov.bounds_units, [w, h] = ov.size;
    return [b[0] + px * (b[2] - b[0]) / w, b[3] - py * (b[3] - b[1]) / h];
  }
  // The level to draw at PX_PER_UNIT screen pixels a unit: the coarsest whose pixel is no larger than a screen pixel,
  // else the deepest.
  function levelFor(levels, pxPerUnit) {
    for (const lv of levels) if (1 / lv.units_per_px >= pxPerUnit * 0.999) return lv;
    return levels[levels.length - 1];
  }
  function tileRect(lv, tx, ty) { const t = lv.tile_units; return [tx * t, ty * t, (tx + 1) * t, (ty + 1) * t]; }
  function tilesOver(lv, box) {
    const t = lv.tile_units, out = [];
    for (let ty = Math.floor(box[1] / t); ty <= Math.floor((box[3] - 1e-6) / t); ty++)
      for (let tx = Math.floor(box[0] / t); tx <= Math.floor((box[2] - 1e-6) / t); tx++) out.push([tx, ty]);
    return out;
  }
  // a tile's place and its pixel: the tile's first row is its north edge
  function tilePixel(lv, x, y) {
    const t = lv.tile_units, u = lv.units_per_px, tx = Math.floor(x / t), ty = Math.floor(y / t);
    return [tx, ty, (x - tx * t) / u, ((ty + 1) * t - y) / u];
  }

  // ---- land heights: a grid of N x N heights per cell, rows south to north (tools/game_map.py heights files) ----
  function gridHeight(grid, n, cx, cy, x, y) {
    const step = CELL / (n - 1), u = (x - cx * CELL) / step, v = (y - cy * CELL) / step;
    const i = Math.min(Math.max(Math.floor(u), 0), n - 2), j = Math.min(Math.max(Math.floor(v), 0), n - 2);
    const fu = u - i, fv = v - j, at = (a, b) => grid[b * n + a];
    return at(i, j) * (1 - fu) * (1 - fv) + at(i + 1, j) * fu * (1 - fv) + at(i, j + 1) * (1 - fu) * fv +
      at(i + 1, j + 1) * fu * fv;
  }
  // the rise per unit of run at each point of a grid (the steepest of the central differences, as the land's slope)
  function gridSlope(grid, n) {
    const step = CELL / (n - 1), out = new Float32Array(n * n);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const l = grid[j * n + Math.max(i - 1, 0)], r = grid[j * n + Math.min(i + 1, n - 1)];
      const d = grid[Math.max(j - 1, 0) * n + i], u = grid[Math.min(j + 1, n - 1) * n + i];
      const sx = (r - l) / (step * ((i > 0 && i < n - 1) ? 2 : 1)), sy = (u - d) / (step * ((j > 0 && j < n - 1) ? 2 : 1));
      out[j * n + i] = Math.hypot(sx, sy);
    }
    return out;
  }
  // The 3D Inspector's heat scale (amiwind-toolkit/map-inspector.html: blue, green, yellow, red over 0..1)
  function heat(d) {
    d = Math.max(0, Math.min(1, d));
    const mix = (a, b, t) => a.map((v, k) => v + (b[k] - v) * t);
    const A = [0.15, 0.35, 1], B = [0.1, 1, 0.6], C = [1, 0.8, 0.2], D = [1, 0.15, 0.15];
    let c = mix(A, B, Math.min(d * 3, 1));
    c = mix(c, C, Math.max(0, Math.min(1, (d - 0.333) * 3)));
    c = mix(c, D, Math.max(0, Math.min(1, (d - 0.666) * 3)));
    return c.map(v => Math.round(v * 255));
  }
  // the colour of a value V in the band LO..HI ({band: true}: null outside it, greyed by the page)
  function bandColour(v, lo, hi, band) {
    if (band && (v < lo || v > hi)) return null;
    return heat(hi > lo ? (v - lo) / (hi - lo) : 0.5);
  }
  // hill shading of a grid, lit from the north-west 45 degrees up: 0..1 per point
  function gridShade(grid, n) {
    const step = CELL / (n - 1), out = new Float32Array(n * n), L = [-1, 1, Math.SQRT2], ln = Math.hypot(...L);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const l = grid[j * n + Math.max(i - 1, 0)], r = grid[j * n + Math.min(i + 1, n - 1)];
      const d = grid[Math.max(j - 1, 0) * n + i], u = grid[Math.min(j + 1, n - 1) * n + i];
      const dx = (r - l) / (2 * step), dy = (u - d) / (2 * step), nl = Math.hypot(dx, dy, 1);
      out[j * n + i] = Math.max(0, (-dx * L[0] - dy * L[1] + L[2]) / (nl * ln));
    }
    return out;
  }
  // Contour lines of a grid (marching squares): [[height, x0, y0, x1, y1], ...] in global units, one line every
  // EVERY units of height (heights that are a multiple of EVERY).
  function contours(grid, n, cx, cy, every) {
    const step = CELL / (n - 1), out = [], X = i => cx * CELL + i * step, Y = j => cy * CELL + j * step;
    for (let j = 0; j < n - 1; j++) for (let i = 0; i < n - 1; i++) {
      const a = grid[j * n + i], b = grid[j * n + i + 1], c = grid[(j + 1) * n + i + 1], d = grid[(j + 1) * n + i];
      const lo = Math.min(a, b, c, d), hi = Math.max(a, b, c, d);
      for (let h = Math.ceil(lo / every) * every; h <= hi; h += every) {
        if (h === hi && h === lo) continue;
        const pts = [], edge = (p, q, xp, yp, xq, yq) => {
          if ((p < h) !== (q < h)) { const t = (h - p) / (q - p); pts.push([xp + (xq - xp) * t, yp + (yq - yp) * t]); }
        };
        edge(a, b, X(i), Y(j), X(i + 1), Y(j));
        edge(b, c, X(i + 1), Y(j), X(i + 1), Y(j + 1));
        edge(c, d, X(i + 1), Y(j + 1), X(i), Y(j + 1));
        edge(d, a, X(i), Y(j + 1), X(i), Y(j));
        for (let k = 0; k + 1 < pts.length; k += 2) out.push([h, pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1]]);
      }
    }
    return out;
  }
  // a contour step for a land of heights LO..HI: about 25 lines over the range, rounded to 25, 50, 100, 200, 250, 500
  function contourStep(lo, hi) {
    const want = Math.max(1, (hi - lo) / 25);
    for (const s of [25, 50, 100, 200, 250, 500, 1000, 2000]) if (s >= want) return s;
    return 5000;
  }

  // ---- labels that never overlap: [{x, y, w, h, rank}] (screen box of each); the higher rank keeps its place ----
  function placeLabels(labels) {
    const kept = [], order = labels.map((l, k) => [l, k]).sort((p, q) => (q[0].rank - p[0].rank) || (p[1] - q[1]));
    const hits = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
    for (const [l] of order) if (!kept.some(k => hits(k, l))) kept.push(l);
    return kept;
  }

  // ---- the .awpoint ----
  function cleanTitle(title) {
    if (title === null || title === undefined) return null;
    if (typeof title !== 'string') throw new Error('a title is a text');
    const t = title.trim();
    if (!t) return null;
    if (!TITLE.test(t)) throw new Error('a title is 1 to ' + MAX_TITLE + ' printable ASCII characters');
    return t;
  }
  function cleanNotes(notes) {
    if (!notes) return [];
    if (!Array.isArray(notes)) throw new Error('notes are a list of texts');
    const out = [];
    for (const n of notes) {
      const t = typeof n === 'string' ? n.trim() : '';
      if (!t) continue;
      if (!NOTE.test(t)) throw new Error('a note is 1 to ' + MAX_NOTE + ' printable ASCII characters');
      out.push(t);
    }
    if (out.length > MAX_NOTES) throw new Error('a point has at most ' + MAX_NOTES + ' notes');
    return out;
  }
  function int(v) {
    if (typeof v !== 'number' || !isFinite(v)) throw new Error('a coordinate is a finite number');
    const n = Math.round(v) + 0;      // half up, as tools/map_paths.py _int; + 0: -0.5 rounds to 0, never -0
    if (Math.abs(n) >= MAX_COORD) throw new Error('a coordinate is out of range');
    return n;
  }
  function cleanNode(node) {
    if (node === null || node === undefined || node === '') return null;
    if (typeof node !== 'string' || !NODE.test(node.trim())) throw new Error('a node is KIND:ID (door, place, transport, aw, path or pin)');
    return node.trim();
  }
  // a point's deck mark, its '# deck:' line: the deck a follow-ground point is walked on and the Z of its walking
  // surface there, KIND ref N RECORD z Z (map_paths.py DECK_MARK, deck_mark, clean_deck, deck_z); the point's own Z
  // stays as drawn. A mark without its ' z Z' (written before the mark carried it) leaves the point's own Z walked.
  const DECK_MARK = /^([a-z_]{1,16}) ref ([0-9]{1,9}) ([\x21-\x7e][\x20-\x7e]{0,63}?)(?: z ([+-]?[0-9]{1,7}))?$/;
  function cleanDeck(mark) {
    if (mark === null || mark === undefined || mark === '') return null;
    if (typeof mark !== 'string' || !DECK_MARK.test(mark.trim())) throw new Error('a deck mark is KIND ref N RECORD z Z (a kind, a reference number, a record id of 1 to 64 printable ASCII, the Z of its walking surface)');
    return mark.trim();
  }
  // Z: the height of the deck's walking surface under the point (undefined or null: no ' z' part)
  function deckMark(o, z) {
    const ident = String(o.id).replace(/[^\x20-\x7e]/g, '?').trim().slice(0, 64).trim() || '?';
    return cleanDeck((/^[a-z_]{1,16}$/.test(String(o.kind)) ? o.kind : 'other') + ' ref ' + Math.max(0, Math.trunc(Number(o.ref) || 0)) + ' ' + ident +
      (z === null || z === undefined ? '' : ' z ' + int(z)));
  }
  // the Z a deck mark carries, or null (no mark, or one without it); the mark without it (which deck), or null
  function deckZ(mark) { const m = typeof mark === 'string' ? DECK_MARK.exec(mark.trim()) : null; return m && m[4] !== undefined ? Number(m[4]) : null; }
  function deckName(mark) { const m = typeof mark === 'string' ? DECK_MARK.exec(mark.trim()) : null; return m ? m[1] + ' ref ' + m[2] + ' ' + m[3] : null; }
  // the points a deck mark is kept on (map_paths.py DECK_ZSRC): never a height the build gave (floor) or a point's own
  const DECK_ZSRC = ['land', 'water', 'world'];
  const deckKept = p => p.zsrc === undefined || DECK_ZSRC.includes(p.zsrc);
  // the height a point of PATH is walked at (map_paths.py walked_z): the deck's Z from its mark on a follow-ground
  // path, else its own Z as drawn; and the path's points as walked (walked_points), the points themselves unchanged
  function walkedZ(path, pt) { const w = path && path.followground !== false && pt ? deckZ(pt.deck) : null; return w === null ? pt.g[2] : w; }
  function walkedPoints(path) { return path.points.map(pt => [pt.g[0], pt.g[1], walkedZ(path, pt)]); }
  // the path's end: FIND after its last point, who or what to find there (tools/map_paths.py clean_find, find_line,
  // parse_find): {kind: 'npc' | 'door', record: ID} or {kind, ref: N}; null for none
  // FOLLOWGROUND on|off: after the place, before the first point; absent means on. On: every point a walk point on the
  // surface, its Z filled in from the ground (or the water where the ground is under it). Off: each point's Z is its
  // own (the game reads such a file once its fly legs land)
  const FOLLOWGROUND_ON = 'FOLLOWGROUND on';
  const FIND_KINDS = ['npc', 'door'], FIND_RECORD = /^[\x20\x21\x23-\x7e]{1,64}$/, FIND_REF = /^[0-9]{1,10}$/, FIND_REF_MAX = 0xffffffff;
  function cleanFind(find) {
    if (find === null || find === undefined || (typeof find === 'object' && !Object.keys(find).length)) return null;
    if (typeof find !== 'object' || !FIND_KINDS.includes(find.kind)) throw new Error('FIND looks for an npc or a door');
    const hasRecord = find.record !== undefined && find.record !== null && find.record !== '';
    const hasRef = find.ref !== undefined && find.ref !== null && find.ref !== '';
    if (hasRecord === hasRef) throw new Error('FIND names its target: a record id or a reference (ref N), one of them');
    if (hasRef) {
      let ref = find.ref;
      if (typeof ref === 'string' && FIND_REF.test(ref)) ref = Number(ref);
      if (typeof ref !== 'number' || !Number.isInteger(ref) || ref < 1 || ref > FIND_REF_MAX) throw new Error('a FIND reference is a whole number 1 to ' + FIND_REF_MAX);
      return {kind: find.kind, ref};
    }
    const record = typeof find.record === 'string' ? find.record.replace(/^[ \t]+|[ \t]+$/g, '') : '';
    if (!record || !FIND_RECORD.test(record)) throw new Error('a FIND record id is 1 to 64 printable ASCII characters without a double quote');
    return {kind: find.kind, record};
  }
  function findLine(find) {
    if ('ref' in find) return 'FIND ' + find.kind + ' ref ' + find.ref;
    const r = find.record;
    return 'FIND ' + find.kind + ' ' + (/[ \t]/.test(r) || r === 'ref' ? '"' + r + '"' : r);
  }
  function parseFind(text) {
    const m = /^(\S+)(?:[ \t]+([\s\S]*))?$/.exec(text);
    if (!text || !m) throw new Error('a FIND without its kind and target (FIND npc RECORD, FIND npc ref REFERENCE, FIND door ...)');
    const kind = m[1];
    if (!FIND_KINDS.includes(kind)) throw new Error('an unknown FIND kind ' + JSON.stringify(kind.slice(0, 20)) + ' (npc or door)');
    const rest = (m[2] || '').replace(/^[ \t]+|[ \t]+$/g, '');
    if (!rest) throw new Error('FIND ' + kind + ' without its target (a record id, or ref and a reference)');
    if (rest === 'ref' || rest.startsWith('ref ') || rest.startsWith('ref\t')) {
      const ref = rest.slice(3).replace(/^[ \t]+/, '');
      if (!ref) throw new Error('FIND ' + kind + ' ref without its reference');
      if (!FIND_REF.test(ref) || Number(ref) < 1 || Number(ref) > FIND_REF_MAX) throw new Error('a bad FIND reference ' + JSON.stringify(ref.slice(0, 20)) + ' (a whole number 1 to ' + FIND_REF_MAX + ')');
      return {kind, ref: Number(ref)};
    }
    let record;
    if (rest.startsWith('"')) {
      if (rest.length < 3 || !rest.endsWith('"') || rest.slice(1, -1).includes('"')) throw new Error('a quoted FIND record id is "ID", one pair of quotes around it');
      record = rest.slice(1, -1);
    } else if (/[ \t"]/.test(rest)) throw new Error('a FIND record id with a blank is quoted: FIND npc "caius cosades"');
    else record = rest;
    return cleanFind({kind, record});
  }
  // ROUTE-SWITCH-PRESS-77: a switch used on the way to a point (USE lines before it; tools/map_paths.py clean_use,
  // clean_uses, use_line, parse_use): {ref: N} or {record: ID}; at most MAX_USES before one point
  const MAX_USES = 4;
  function cleanUse(use) {
    if (!use || typeof use !== 'object') throw new Error('a USE names its switch: {"ref": N} or {"record": ID}');
    const hasRecord = use.record !== undefined && use.record !== null && use.record !== '';
    const hasRef = use.ref !== undefined && use.ref !== null && use.ref !== '';
    if (hasRecord === hasRef) throw new Error('a USE names its switch: a record id or a reference (ref N), one of them');
    if (hasRef) {
      let ref = use.ref;
      if (typeof ref === 'string' && FIND_REF.test(ref)) ref = Number(ref);
      if (typeof ref !== 'number' || !Number.isInteger(ref) || ref < 1 || ref > FIND_REF_MAX) throw new Error('a USE reference is a whole number 1 to ' + FIND_REF_MAX);
      return {ref};
    }
    const record = typeof use.record === 'string' ? use.record.replace(/^[ \t]+|[ \t]+$/g, '') : '';
    if (!record || !FIND_RECORD.test(record)) throw new Error('a USE record id is 1 to 64 printable ASCII characters without a double quote');
    return {record};
  }
  function cleanUses(uses) {
    if (uses === null || uses === undefined) return [];
    if (!Array.isArray(uses) || uses.length > MAX_USES) throw new Error('a point has at most ' + MAX_USES + ' USE lines');
    return uses.map(cleanUse);
  }
  function useLine(use) {
    if ('ref' in use) return 'USE ref ' + use.ref;
    const r = use.record;
    return 'USE activator ' + (/[ \t]/.test(r) || r === 'ref' ? '"' + r + '"' : r);
  }
  function parseUse(text) {
    const m = /^(\S+)(?:[ \t]+([\s\S]*))?$/.exec(text);
    if (!text || !m || (m[1] !== 'ref' && m[1] !== 'activator')) throw new Error('USE ref N or USE activator TARGET: what is used first');
    let rest = text;
    if (m[1] === 'activator') {
      rest = (m[2] || '').replace(/^[ \t]+|[ \t]+$/g, '');
      if (!rest) throw new Error('USE activator without its target (a record id, an id in quotes, or ref N)');
    }
    if (rest === 'ref' || rest.startsWith('ref ') || rest.startsWith('ref\t')) {
      const ref = rest.slice(3).replace(/^[ \t]+|[ \t]+$/g, '');
      if (!FIND_REF.test(ref) || Number(ref) < 1 || Number(ref) > FIND_REF_MAX) throw new Error('USE ref N, a reference of 1 to 10 digits, above 0');
      return {ref: Number(ref)};
    }
    let record;
    if (rest.startsWith('"')) {
      if (rest.length < 3 || !rest.endsWith('"') || rest.slice(1, -1).includes('"')) throw new Error('a quoted USE record id is "ID", one pair of quotes around it');
      record = rest.slice(1, -1);
    } else if (/[ \t"]/.test(rest)) throw new Error('a USE record id with a blank is quoted: USE activator "a switch"');
    else record = rest;
    return cleanUse({record});
  }
  // '# TEXT' as one line of at most MAX_LINE bytes (tools/map_paths.py comment_line)
  function commentLine(text) {
    let body = ('# ' + String(text).replace(/[\r\n\t]/g, ' ').trim()).replace(/[\x00-\x1f\x7f]/g, '');
    while (bytes(body) > MAX_LINE) body = body.slice(0, -1);
    return body;
  }
  // a free text kept word for word in '# LABEL: ' lines, going on in '# LABEL+ ' lines (map_paths.py note_lines)
  function noteLines(label, text) {
    const out = [];
    for (let line of String(text).replace(/\r\n?/g, '\n').split('\n')) {
      line = line.replace(/[\x00-\x08\x0a-\x1f\x7f]/g, c => '\\x' + c.charCodeAt(0).toString(16).padStart(2, '0'));
      let head = '# ' + label + ': ';
      for (;;) {
        const room = MAX_LINE - bytes(head);
        let cut = 0;
        const chars = Array.from(line);
        for (let k = 0; k <= chars.length; k++) { if (bytes(chars.slice(0, k).join('')) > room) break; cut = k; }
        let back = cut;                  // a line that goes on is never cut after a blank (the blanks start the next)
        while (cut < chars.length && back > 0 && (chars[back - 1] === ' ' || chars[back - 1] === '\t')) back--;
        cut = back || cut;
        out.push(cut ? head + chars.slice(0, cut).join('') : head.replace(/ $/, ''));
        line = chars.slice(cut).join('');
        head = '# ' + label + '+ ';
        if (!line) break;
      }
    }
    return out;
  }
  // a point's comment (tools/map_paths.py clean_comment): null for none; each line's end blanks off, at most
  // MAX_COMMENT characters, no control character but a tab and a line end
  function cleanComment(text) {
    if (text === null || text === undefined) return null;
    if (typeof text !== 'string') throw new Error('a comment is a text');
    const t = text.replace(/\r\n?/g, '\n').split('\n').map(l => l.replace(/[ \t]+$/, '')).join('\n').replace(/^\n+|\n+$/g, '');
    if (!t.trim()) return null;
    if (/[\x00-\x08\x0b-\x1f\x7f]/.test(t)) throw new Error('a comment holds no control character but a tab');
    if (t.length > MAX_COMMENT) throw new Error('a comment is at most ' + MAX_COMMENT + ' characters');
    return t;
  }
  // a comment line (its leading blanks off) without its '#' and the one blank after it (map_paths.py comment_body)
  function commentBody(p) { const b = p.slice(1); return b.startsWith(' ') ? b.slice(1) : b; }
  function isLabelLine(body, label) { return body.startsWith(label + ': ') || body === label + ':' || body.startsWith(label + '+ '); }
  function readNote(comments, label) {
    const lines = [];
    for (const c of comments) {
      if (c.startsWith(label + ': ') || c === label + ':') lines.push(c.slice(label.length + 2));
      else if (c.startsWith(label + '+ ') && lines.length) lines[lines.length - 1] += c.slice(label.length + 2);
    }
    return lines.length ? lines.join('\n') : null;
  }
  // PATH: {name, title, colour, note, head, points: [{g: [x, y, z], notes, node}], comments}. The order is the
  // library's (tests/macros/waypoints/README.md): AWPOINT 1, TITLE, the comments, the place, the points.
  function awpointText(path) {
    const pts = path.points || [];
    if (!pts.length) throw new Error('a path has at least one point');
    if (pts.length > MAX_POINTS) throw new Error('a path has at most ' + MAX_POINTS + ' points');
    const lines = [AWPOINT], title = cleanTitle(path.title);
    if (title) lines.push('TITLE ' + title);
    for (const h of path.head || []) {
      if (!h.startsWith('#') || bytes(h) > MAX_LINE || /[\x00-\x1f]/.test(h)) throw new Error('a head line is a comment of at most ' + MAX_LINE + ' bytes');
      lines.push(h);
    }
    if (path.note && String(path.note).trim()) {
      if (String(path.note).length > MAX_FREE_NOTE) throw new Error('a note is at most ' + MAX_FREE_NOTE + ' characters');
      lines.push(...noteLines('note', path.note));
    }
    // the places picked for its fields, as given (cleanPlaces), one row each (MAP-SAVE-PICKED-PLACES-77)
    for (const p of cleanPlaces(path.places)) lines.push(placeLine(p));
    const meta = [];
    if (path.name) { if (!NAME.test(path.name)) throw new Error('a name is 1 to 39 of A-Z a-z 0-9 _ -'); meta.push('name=' + path.name); }
    if (path.colour) { if (!COLOUR.test(path.colour)) throw new Error('a colour is #rrggbb'); meta.push('colour=' + path.colour.toLowerCase()); }
    if (meta.length) lines.push('# ' + meta.join(' '));
    for (const c of path.comments || []) { if (String(c).trim()) lines.push(commentLine(c)); }
    lines.push('EXTERIOR', path.followground === false ? 'FOLLOWGROUND off' : FOLLOWGROUND_ON);
    for (const p of pts) {
      for (const u of cleanUses(p.uses)) lines.push(useLine(u));   // ROUTE-SWITCH-PRESS-77: right before its point
      lines.push(int(p.g[0]) + ' ' + int(p.g[1]) + ' ' + int(p.g[2]));
      const node = cleanNode(p.node);
      if (node) lines.push('# node: ' + node);
      // the deck a follow-ground point is walked on, with its Z (a point whose height came from the build or is its
      // own has none: map_paths.py path_awpoint); the point's line above stays as drawn
      const deck = path.followground !== false && deckKept(p) ? cleanDeck(p.deck) : null;
      if (deck) lines.push('# deck: ' + deck);
      const remark = cleanComment(p.comment);
      if (remark) lines.push(...noteLines(COMMENT, remark));
      for (const n of cleanNotes(p.notes)) lines.push('NOTE ' + n);
    }
    const find = cleanFind(path.find);
    if (find) {
      const line = findLine(find);
      if (bytes(line) > MAX_LINE) throw new Error('the FIND line is longer than a waypoint line (' + MAX_LINE + ' bytes)');
      lines.push(line);
    }
    const text = lines.join('\n') + '\n';
    if (text.length > MAX_TEXT) throw new Error('an .awpoint is at most ' + MAX_TEXT + ' bytes (shorten the comments)');
    return text;
  }
  // P is WORD alone or WORD, blanks and a text: the text; null for another word
  function wordText(p, word) {
    if (!p.startsWith(word)) return null;
    const t = p.slice(word.length);
    if (t && t[0] !== ' ' && t[0] !== '\t') return null;
    return t.replace(/^[ \t]+|[ \t]+$/g, '');
  }
  // read by the engine's rules (dbg goto waypoint; the host twin tools/map_paths.py parse_awpoint)
  function parseAwpoint(text) {
    if (text.length > MAX_TEXT) throw new Error('an .awpoint is at most ' + MAX_TEXT + ' bytes');
    const lines = text.split('\n');
    if (lines.length && lines[lines.length - 1] === '') lines.pop();
    if (!lines.length) throw new Error('empty (no AWPOINT 1 line)');
    const out = {place: null, title: null, name: null, colour: null, comments: [], head: {}, note: null, points: [], notes: [], nodes: [], decks: [], point_comments: [], find: null, followground: true, uses: [], places: []};
    let groundLine = false, pending = [], useAt = 0;   // the USE lines before the next point, the last one's line
    const bodies = [], remarks = [];   // the comments as written (commentBody), and each point's comment lines
    for (let k = 0; k < lines.length; k++) {
      const no = k + 1;
      let line = lines[k];
      if (line.endsWith('\r')) line = line.slice(0, -1);
      if (bytes(line) > MAX_LINE) throw new Error('line ' + no + ': longer than a waypoint line (' + MAX_LINE + ' bytes)');
      if (/[\x00-\x08\x0a-\x1f]/.test(line)) throw new Error('line ' + no + ': a control character');
      if (no === 1) { if (line !== AWPOINT) throw new Error('line 1: not a waypoint file (its first line is not AWPOINT 1)'); continue; }
      const p = line.replace(/^[ \t]+/, '');
      if (!p || p[0] === '#') {
        if (p) {
          const body = p.slice(1).trim(), raw = commentBody(p);
          if (body.startsWith('node: ') && out.points.length && out.nodes[out.nodes.length - 1] === null) {
            try { out.nodes[out.nodes.length - 1] = cleanNode(body.slice(6)); continue; } catch (e) { /* a plain comment */ }
          }
          if (body.startsWith('deck: ') && out.points.length && out.decks[out.decks.length - 1] === null) {
            try { out.decks[out.decks.length - 1] = cleanDeck(body.slice(6)); continue; } catch (e) { /* a plain comment */ }
          }
          if (out.points.length && isLabelLine(raw, COMMENT)) { remarks[remarks.length - 1].push(raw); continue; }
          bodies.push(raw);
          out.comments.push(body);
          const words = {};
          for (const w of body.split(/\s+/)) { const e = w.indexOf('='); if (e > 0) words[w.slice(0, e)] = w.slice(e + 1); }
          if (words.name && out.name === null && NAME.test(words.name)) out.name = words.name;
          if (words.colour && out.colour === null && COLOUR.test(words.colour)) out.colour = words.colour.toLowerCase();
          for (const row of HEAD_ROWS) if (body.startsWith(row + ': ') && !(row in out.head)) out.head[row] = body.slice(row.length + 2).trim();
        }
        continue;
      }
      let t = wordText(p, 'TITLE');
      if (t !== null) {
        if (out.points.length) throw new Error('line ' + no + ': a TITLE after a point (the title comes before the first point)');
        if (out.title !== null) throw new Error('line ' + no + ': a second TITLE (a file has one at most)');
        if (!t) throw new Error('line ' + no + ': a TITLE without its text');
        if (!TITLE.test(t)) throw new Error('line ' + no + ': a title is 1 to ' + MAX_TITLE + ' printable ASCII characters');
        out.title = t; continue;
      }
      t = wordText(p, 'FIND');
      if (t !== null) {
        if (out.find !== null) throw new Error('line ' + no + ': a second FIND (a file has one at most)');
        if (!out.points.length) throw new Error('line ' + no + ': a FIND before a point (FIND comes after the last point)');
        if (pending.length) throw new Error('line ' + useAt + ': a USE after the last point (it is used on the way to the point after it)');
        try { out.find = parseFind(t); } catch (e) { throw new Error('line ' + no + ': ' + e.message); }
        continue;
      }
      if (out.find !== null) throw new Error('line ' + no + ': only comments may follow the FIND line');
      if (out.place === null) {
        const m = /^INTERIOR "([^"]+)"$/.exec(p);
        if (p === 'EXTERIOR') out.place = 'EXTERIOR';
        else if (m && bytes(m[1]) <= MAP_MAX) out.place = ['INTERIOR', m[1]];
        else if (p.startsWith('INTERIOR "')) throw new Error('line ' + no + ': INTERIOR "MAP": the room\'s map in quotes, at most ' + MAP_MAX + ' bytes');
        else throw new Error('line ' + no + ': the place first: EXTERIOR or INTERIOR "MAP"');
        continue;
      }
      t = wordText(p, 'FOLLOWGROUND');
      if (t !== null) {
        if (out.points.length) throw new Error('line ' + no + ': a FOLLOWGROUND after a point (it comes after the place, before the first point)');
        if (groundLine) throw new Error('line ' + no + ': a second FOLLOWGROUND (a file has one at most)');
        if (t !== 'on' && t !== 'off') throw new Error('line ' + no + ': FOLLOWGROUND is on or off');
        out.followground = t === 'on'; groundLine = true; continue;
      }
      t = wordText(p, 'USE');   // ROUTE-SWITCH-PRESS-77
      if (t !== null) {
        if (pending.length >= MAX_USES) throw new Error('line ' + no + ': more than ' + MAX_USES + ' USE lines before one point');
        try { pending.push(parseUse(t)); } catch (e) { throw new Error('line ' + no + ': ' + e.message); }
        useAt = no; continue;
      }
      t = wordText(p, 'NOTE');
      if (t !== null) {
        if (!out.points.length) throw new Error('line ' + no + ': a NOTE before the first point (a note belongs to the point before it)');
        if (pending.length) throw new Error('line ' + no + ': a NOTE after a USE (a note belongs to the point before it: put it before the USE)');
        if (!t) throw new Error('line ' + no + ': a NOTE without its text');
        if (!NOTE.test(t)) throw new Error('line ' + no + ': a note is 1 to ' + MAX_NOTE + ' printable ASCII characters');
        if (out.notes[out.notes.length - 1].length >= MAX_NOTES) throw new Error('line ' + no + ': more than ' + MAX_NOTES + ' NOTE lines for one point');
        out.notes[out.notes.length - 1].push(t); continue;
      }
      if (out.points.length >= MAX_POINTS) throw new Error('line ' + no + ': more points than a waypoint file holds (' + MAX_POINTS + ')');
      const m = POINT_LINE.exec(p);
      if (!m) throw new Error('line ' + no + ': a point is X Y Z: three signed whole numbers of up to 7 digits');
      out.points.push([1, 2, 3].map(i => Number(m[i]))); out.notes.push([]); out.nodes.push(null); out.decks.push(null); remarks.push([]);
      out.uses.push(pending); pending = [];
    }
    if (out.place === null) throw new Error('no place line (EXTERIOR or INTERIOR "MAP")');
    if (!out.points.length) throw new Error('no point');
    if (pending.length) throw new Error('line ' + useAt + ': a USE after the last point (it is used on the way to the point after it)');
    out.note = readNote(bodies, 'note');
    out.point_comments = remarks.map(r => readNote(r, COMMENT));
    // the places picked for its fields: the title's and the note's while they hold them, From's and To's while its
    // "from:" and "to:" rows do, when it has them (map_paths.py parse_awpoint)
    const texts = {title: out.title || '', note: out.note || ''};
    for (const k of ['from', 'to']) if (k in out.head) texts[k] = out.head[k];
    out.places = readPlaces(out.comments, texts);
    return out;
  }
  // ---- the recorded walk ("aw-route 1") ----
  function parseRoute(text) {
    const lines = text.replace(/\r\n/g, '\n').split('\n');
    if (lines.length && lines[lines.length - 1] === '') lines.pop();
    if (!lines.length || lines[0].trim() !== ROUTE) throw new Error('line 1: not "aw-route 1"');
    const out = {name: null, build: null, units: null, segments: [], end: null}, num = '-?\\d+(?:\\.\\d+)?';
    const P = new RegExp('^(' + num + ') (' + num + ') (' + num + ') f (-?\\d+)(?: cell (-?\\d+),(-?\\d+))?$');
    let seg = null;
    for (let k = 1; k < lines.length; k++) {
      const no = k + 1, raw = lines[k];
      if (raw.length > 300) throw new Error('line ' + no + ': longer than 300 bytes');
      const line = raw.trim();
      if (!line) continue;
      const sp = line.indexOf(' '), word = sp < 0 ? line : line.slice(0, sp), rest = sp < 0 ? '' : line.slice(sp + 1).trim();
      if (out.end) throw new Error('line ' + no + ': after the end line');
      if (word === 'name') { if (!ROUTE_NAME.test(rest)) throw new Error('line ' + no + ': a name is 1 to 31 of A-Z a-z 0-9 _ -'); out.name = rest; }
      else if (word === 'build') out.build = rest.slice(0, 31);
      else if (word === 'units') out.units = rest;
      else if (word === 'seg') {
        const kind = rest.split(/\s+/);
        if (kind.length === 1 && kind[0] === 'world') seg = {world: true, map: null};
        else if (kind.length === 2 && kind[0] === 'room') seg = {world: false, map: kind[1].slice(0, 39)};
        else throw new Error('line ' + no + ': seg world or seg room MAP');
        Object.assign(seg, {at: null, points: [], left: null, door: null});
        out.segments.push(seg);
        if (out.segments.length > 16) throw new Error('line ' + no + ': more than 16 segments');
      } else if (['at', 'p', 'door', 'gap'].includes(word)) {
        if (!seg) throw new Error('line ' + no + ': ' + word + ' before a seg line');
        if (seg.left) throw new Error('line ' + no + ': the segment was already left');
        if (word === 'at') seg.at = rest;
        else if (word === 'p') {
          const m = P.exec(rest);
          if (!m) throw new Error('line ' + no + ': p X Y Z f YAW [cell CX,CY]');
          const p = [1, 2, 3].map(i => Number(m[i]));
          if (p.some(v => Math.abs(v) >= MAX_COORD)) throw new Error('line ' + no + ': a coordinate is out of range');
          seg.points.push({p, f: Number(m[4]), cell: m[5] !== undefined ? [Number(m[5]), Number(m[6])] : null});
          if (out.segments.reduce((s, g) => s + g.points.length, 0) > 256) throw new Error('line ' + no + ': more than 256 points');
        } else if (word === 'door') {
          if (!/^\d+$/.test(rest)) throw new Error('line ' + no + ': door REFERENCE (a number)');
          seg.left = 'door'; seg.door = Number(rest);
        } else seg.left = 'gap';
      } else if (word === 'end') {
        const m = /^(\d+) points (\d+) segments (\d+) doors$/.exec(rest);
        if (!m) throw new Error('line ' + no + ': end N points N segments N doors');
        out.end = [Number(m[1]), Number(m[2]), Number(m[3])];
      } else throw new Error('line ' + no + ': unknown line ' + JSON.stringify(word.slice(0, 20)));
    }
    if (!out.end) throw new Error('no end line');
    const pts = out.segments.reduce((s, g) => s + g.points.length, 0), doors = out.segments.filter(s => s.left === 'door').length;
    if (out.end[0] !== pts || out.end[1] !== out.segments.length || out.end[2] !== doors)
      throw new Error('the end line says ' + out.end.join(' ') + ', the file holds ' + [pts, out.segments.length, doors].join(' '));
    return out;
  }
  function parseTrail(value) {
    if (typeof value === 'string') value = JSON.parse(value);
    if (!value || value.format !== TRAIL) throw new Error('not an aw-run-trail-1 file');
    const points = (value.points || []).filter(p => p && Array.isArray(p.global) && p.global.length >= 3 &&
      p.global.slice(0, 3).every(v => typeof v === 'number'));
    const events = (value.events || []).filter(e => e && typeof e.kind === 'string');
    return Object.assign({}, value, {points, events});
  }
  // ---- simplify (Ramer-Douglas-Peucker, as tools/map_paths.py simplify) ----
  function side(p, a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
    if (!d) return Math.hypot(p[0] - a[0], p[1] - a[1]);
    const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (d * d)));
    return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
  }
  function simplify(points, sideUnits, rise) {
    if (points.length < 3) return points.map(p => p.slice());
    const keep = points.map(() => false), stack = [[0, points.length - 1]];
    keep[0] = keep[points.length - 1] = true;
    while (stack.length) {
      const [i, j] = stack.pop(), a = points[i], b = points[j], run = Math.hypot(b[0] - a[0], b[1] - a[1]);
      let worst = -1, at = -1;
      for (let k = i + 1; k < j; k++) {
        const p = points[k];
        let off = side(p, a, b), over = off > sideUnits;
        if (rise !== undefined && rise !== null) {
          const t = run === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (run * run)));
          const dz = Math.abs(p[2] - (a[2] + t * (b[2] - a[2])));
          over = over || dz > rise;
          off = Math.max(off, rise ? dz * sideUnits / rise : dz);
        }
        if (over && off > worst) { worst = off; at = k; }
      }
      if (at >= 0) { keep[at] = true; stack.push([i, at]); stack.push([at, j]); }
    }
    return points.filter((p, k) => keep[k]).map(p => p.slice());
  }
  // a recorded walk as intended paths: one per open-world segment, simplified as the engine keeps its points
  function routePaths(route, sideUnits = 24, rise = 24) {
    return route.segments.filter(s => s.world && s.points.length).map(s => ({
      points: simplify(s.points.map(q => q.p), sideUnits, rise).map(p => p.map(Math.round)), left: s.left, door: s.door,
      recorded: s.points.length}));
  }
  // ---- the elevation profile (tools/map_paths.py profile): the land's height and the height walked ----
  function profile(points, land, own, step = PROFILE_STEP, slope = SLOPE_RISE) {
    own = own || points.map(() => true);
    const samples = [], legs = [];
    let d0 = 0;
    for (let i = 0; i + 1 < points.length; i++) {
      const a = points[i], b = points[i + 1], run = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.ceil(run / step));
      const rows = [];
      for (let k = 0; k <= n; k++) {
        const t = k / n, x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]), g = land(x, y);
        let chord = null;
        if (own[i] && own[i + 1]) chord = a[2] + t * (b[2] - a[2]);
        else if (own[i] && t === 0) chord = a[2];
        else if (own[i + 1] && t === 1) chord = b[2];
        let walked;
        if (g === null || g === undefined) walked = chord !== null ? chord : a[2] + t * (b[2] - a[2]);
        else if (chord !== null && chord > g + STEP_UNITS) walked = chord;
        else walked = g;
        rows.push([d0 + t * run, x, y, g === undefined ? null : g, walked, i]);
      }
      samples.push(...(samples.length ? rows.slice(1) : rows));
      let steepest = 0, steep = false;
      for (let u = 0; u < rows.length; u++) for (let v = u + 1; v < rows.length; v++) {
        const dd = rows[v][0] - rows[u][0];
        if (dd >= STEEP_RUN - 1e-9) {
          const r = Math.abs(rows[v][4] - rows[u][4]), gr = r / dd;
          if (gr > steepest) steepest = gr;
          if (gr > slope && r > STEP_UNITS) steep = true;
          break;
        }
      }
      const rise = b[2] - a[2];
      legs.push({i, run, rise, grade: run ? Math.abs(rise) / run : (rise ? Infinity : 0), steepest,
        steep: steep || (run > 0 && Math.abs(rise) / run > slope && Math.abs(rise) > STEP_UNITS), climb: Math.abs(rise) >= CLIMB});
      d0 += run;
    }
    if (!samples.length && points.length) { const p = points[0], g = land(p[0], p[1]); samples.push([0, p[0], p[1], g === undefined ? null : g, p[2], 0]); }
    return {samples, legs};
  }
  const degrees = grade => isFinite(grade) ? Math.atan(grade) * 180 / Math.PI : 90;
  function pathLength(points) {
    let s = 0;
    for (let i = 1; i < points.length; i++) s += Math.hypot(points[i].g[0] - points[i - 1].g[0], points[i].g[1] - points[i - 1].g[1]);
    return s;
  }
  // the page's save (aw-map-path-1), as tools/map_paths.py check_path takes it
  function pathSave(path, mapId, created) {
    const out = {format: PATH_FORMAT, name: path.name, created, map: mapId || null, colour: (path.colour || '#4da3ff').toLowerCase(),
      kind: path.kind || 'manual', points: path.points.map(p => {
        const g = p.g.map(Math.round), row = {g, cell: cellOf(g[0], g[1]), local: cellLocal(g[0], g[1], g[2]).map(v => Math.round(v * 100) / 100),
          zsrc: p.zsrc || 'land'};
        const notes = cleanNotes(p.notes);
        if (notes.length) row.notes = notes;
        const node = cleanNode(p.node);
        if (node) row.node = node;
        const deck = cleanDeck(p.deck);
        // the deck it is walked on and its Z, beside its own Z as drawn (map_paths.py check_path)
        if (deck && path.followground !== false && DECK_ZSRC.includes(row.zsrc)) row.deck = deck;
        const remark = cleanComment(p.comment);
        if (remark) row.comment = remark;
        const uses = cleanUses(p.uses);   // ROUTE-SWITCH-PRESS-77
        if (uses.length) row.uses = uses;
        return row;
      })};
    const title = cleanTitle(path.title);
    if (title) out.title = title;
    const find = cleanFind(path.find);
    if (find) out.find = find;
    out.followground = path.followground !== false;
    const from = cleanEnd(path.from), to = cleanEnd(path.to);       // typed in the form (else worked out at a save)
    if (from) out.from = from;
    if (to) out.to = to;
    if (path.note && String(path.note).trim()) {
      if (String(path.note).length > MAX_FREE_NOTE) throw new Error('a note is at most ' + MAX_FREE_NOTE + ' characters');
      out.note = String(path.note);
    }
    // the places picked for its fields that they still hold (optional: a save without them reads as before)
    const places = pathPlaces(path);
    if (places.length) out.places = places;
    return out;
  }
  function readSave(doc) {
    if (!doc || doc.format !== PATH_FORMAT) throw new Error('not an aw-map-path-1 file');
    if (!NAME.test(doc.name || '')) throw new Error('a name is 1 to 39 of A-Z a-z 0-9 _ -');
    if (!Array.isArray(doc.points) || !doc.points.length || doc.points.length > MAX_POINTS) throw new Error('a path has 1 to ' + MAX_POINTS + ' points');
    const out = {name: doc.name, title: cleanTitle(doc.title), colour: COLOUR.test(doc.colour || '') ? doc.colour : '#4da3ff',
      kind: doc.kind || 'manual', note: typeof doc.note === 'string' ? doc.note : null, find: cleanFind(doc.find),
      followground: doc.followground !== false,
      points: doc.points.map(p => ({g: p.g.map(int), zsrc: p.zsrc || 'land', notes: cleanNotes(p.notes), node: cleanNode(p.node),
        deck: doc.followground !== false && DECK_ZSRC.includes(p.zsrc || 'land') ? cleanDeck(p.deck) : null, comment: cleanComment(p.comment),
        uses: cleanUses(p.uses)}))};
    const from = cleanEnd(doc.from), to = cleanEnd(doc.to);
    if (from) out.from = from;
    if (to) out.to = to;
    // the places picked for its fields, those they hold (map_paths.py check_path: From and To when it has them)
    const texts = {title: out.title || '', note: out.note || ''};
    for (const k of ['from', 'to']) if (typeof doc[k] === 'string') texts[k] = doc[k];
    const places = cleanPlaces(doc.places, texts);
    if (places.length) out.places = places;
    return out;
  }
  // a path's from or to as typed in the form: ASCII, trimmed, at most 64 characters (tools/waypoint_index.py FIELD_MAX);
  // null for none
  function cleanEnd(value) {
    if (typeof value !== 'string') return null;
    const t = asciiText(value).replace(/\s+/g, ' ').trim().slice(0, 64).trim();
    return t || null;
  }
  // ---- a place picked from the place suggestions for a field of the path (map_paths.py PLACE_FIELDS, the same rules;
  // MAP-SAVE-PICKED-PLACES-77): that very place, kept beside the typed text while the field still holds its name, so of
  // two places of one name the one picked stays. In the page's save the optional list "places"; in an .awpoint its
  // '# FIELD place:' comment rows (every reader of the game's rules passes a comment by) ----
  const PLACE_FIELDS = ['from', 'to', 'title', 'note'], PLACE_ROW = /^(from|to|title|note) place: (.*)$/;
  const PLACE_TEXT_MAX = 64, PLACES_MAX = 8, PLACE_KIND = /^[a-z][a-z _-]{0,23}$/;
  const BRACKET_NOTE = /^(.*?\S)\s*\(([^()]*)\)\s*$/;     // "Vemynal (towards)": a place, then a note of one's own
  const escRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  function placeText(value) {
    let t = value.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^\x20-\x7e]/g, ' ').replace(/;/g, ',');
    t = t.replace(/ +/g, ' ').trim().slice(0, PLACE_TEXT_MAX).trim();
    return t || null;
  }
  function placePair(v) {
    if (!Array.isArray(v) || (v.length !== 2 && v.length !== 3)) return null;
    try { return [int(v[0]), int(v[1])]; } catch (e) { return null; }
  }
  // {field, name, kind, region, cell [x, y], at [x, y] (global units), interior (true for a room), through}
  function cleanPlace(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('a picked place is {field, name, ...}');
    if (!PLACE_FIELDS.includes(value.field)) throw new Error('a picked place is for one of ' + PLACE_FIELDS.join(', '));
    const name = typeof value.name === 'string' ? placeText(value.name) : null;
    if (!name || !/[A-Za-z0-9]/.test(name)) throw new Error('a picked place has its name');
    const str = v => typeof v === 'string' ? placeText(v) : null;
    return {field: value.field, name, kind: typeof value.kind === 'string' && PLACE_KIND.test(value.kind) ? value.kind : null,
      region: str(value.region), cell: placePair(value.cell), at: placePair(value.at), interior: value.interior === true,
      through: str(value.through)};
  }
  // the field's TEXT still holds the picked NAME: From or To starts with it as a whole word (alone, a note of one's own
  // after it, another name after a comma), the title or the note has it among its words
  function placeHeld(field, name, text) {
    if (typeof text !== 'string' || !text.trim()) return false;
    const k = placeKey(name), t = placeKey(text);
    if (field === 'from' || field === 'to') return new RegExp('^' + escRe(k) + '(?![a-z0-9])').test(t);
    return new RegExp('(?<![a-z0-9])' + escRe(k) + '(?![a-z0-9])').test(t);
  }
  // the picked places of VALUE that read (each cleanPlace; one that does not is left out) and that TEXTS ({field: its
  // text}; a field not in it is not checked) still holds: one for From and one for To (the last), at most PLACES_MAX
  // each for the title and the note, each name once a field; in PLACE_FIELDS' order
  function cleanPlaces(value, texts) {
    if (!Array.isArray(value)) return [];
    texts = texts || {};
    let out = [];
    for (const v of value.slice(0, 4 * PLACES_MAX)) {
      let p;
      try { p = cleanPlace(v); } catch (e) { continue; }
      const f = p.field, words = f === 'title' || f === 'note';
      if (Object.prototype.hasOwnProperty.call(texts, f) && !placeHeld(f, p.name, texts[f])) continue;
      out = out.filter(q => q.field !== f || (words && placeKey(q.name) !== placeKey(p.name)));
      if (words && out.filter(q => q.field === f).length >= PLACES_MAX) continue;
      out.push(p);
    }
    return out.map((p, k) => [PLACE_FIELDS.indexOf(p.field), k, p]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
  }
  // a place of the suggestions (placeIndex matches, the page's nearest places) picked for FIELD
  const pickedPlace = (field, m) => cleanPlace({field, name: m.name, kind: m.kind, region: m.region, cell: m.cell, at: m.at,
    interior: m.interior, through: m.through});
  // a path's fields as its picked places are held by: its title, note, from and to
  function pathTexts(path) {
    let title = '';
    try { title = cleanTitle(path.title) || ''; } catch (e) { title = String(path.title || ''); }
    return {title, note: typeof path.note === 'string' ? path.note : '', from: cleanEnd(path.from) || '', to: cleanEnd(path.to) || ''};
  }
  // the places picked for PATH's fields that its fields still hold
  const pathPlaces = path => cleanPlaces(path && path.places, pathTexts(path || {}));
  // '# FIELD place: NAME; cell X Y; at X Y; kind K; interior; region R; through T' (the parts it has, the last left out
  // where the row would pass MAX_LINE bytes), and back
  function placeLine(place) {
    const p = cleanPlace(place), parts = [p.name];
    if (p.cell) parts.push('cell ' + p.cell[0] + ' ' + p.cell[1]);
    if (p.at) parts.push('at ' + p.at[0] + ' ' + p.at[1]);
    if (p.kind) parts.push('kind ' + p.kind);
    if (p.interior) parts.push('interior');
    for (const k of ['region', 'through']) if (p[k]) parts.push(k + ' ' + p[k]);
    const head = '# ' + p.field + ' place: ';
    while (parts.length > 1 && (head + parts.join('; ')).length > MAX_LINE) parts.pop();
    return head + parts.join('; ');
  }
  function parsePlaceLine(field, rest) {
    const bits = String(rest).split(';').map(b => b.trim()), value = {field, name: bits[0]};
    for (const b of bits.slice(1)) {
      const s = b.indexOf(' '), key = s < 0 ? b : b.slice(0, s), v = s < 0 ? '' : b.slice(s + 1).trim();
      if ((key === 'cell' || key === 'at') && !(key in value)) {
        const nums = v.split(/\s+/).filter(Boolean);
        if (nums.length === 2 && nums.every(n => /^[+-]?\d{1,7}$/.test(n))) value[key] = nums.map(Number);
      } else if (key === 'interior' && !v) value.interior = true;
      else if (['kind', 'region', 'through'].includes(key) && v && !(key in value)) value[key] = v;
    }
    try { return cleanPlace(value); } catch (e) { return null; }
  }
  function readPlaces(comments, texts) {
    const got = [];
    for (const c of comments) {
      const m = PLACE_ROW.exec(c), p = m ? parsePlaceLine(m[1], m[2]) : null;
      if (p) got.push(p);
    }
    return cleanPlaces(got, texts);
  }
  // ---- the open paths kept in this browser (per viewer, localStorage) so a reload loses nothing unsaved: each path
  // as pathSave writes it, those UNSAVED says are not saved (the page: its text differs from what it was last saved,
  // committed or opened from the saved folder as); none kept = the entry removed. A store that refuses (private
  // window, full, blocked) loses only this.
  const DRAFT_KEY = 'aw-map-open-paths-1', DRAFT_MAX = 2 << 20;
  function pathSig(p) { try { return JSON.stringify(pathSave(p, null, '')); } catch (e) { return null; } }
  function draftStore(store) {
    const read = () => {
      try {
        const d = JSON.parse((store && store.getItem(DRAFT_KEY)) || 'null');
        return d && d.format === DRAFT_KEY && Array.isArray(d.paths) ? d : null;
      } catch (e) { return null; }
    };
    return {
      // the paths of LIST with points that UNSAVED(p) says are not saved (every one without it); true when written
      // (or nothing to keep and the entry is gone)
      keep(list, at, unsaved) {
        if (!store) return false;
        const open = [];
        for (const p of list) {
          if (!p.points || !p.points.length || (unsaved && !unsaved(p))) continue;
          const sig = pathSig(p);
          if (sig !== null) open.push(JSON.parse(sig));
        }
        try {
          if (!open.length) { store.removeItem(DRAFT_KEY); return true; }
          const text = JSON.stringify({format: DRAFT_KEY, at, paths: open});
          if (text.length > DRAFT_MAX) return false;
          store.setItem(DRAFT_KEY, text); return true;
        } catch (e) { return false; }
      },
      // the kept paths as paths of the page ({at, paths}), the unreadable ones left out; null when none
      load() {
        const d = read();
        if (!d) return null;
        const paths = [];
        for (const doc of d.paths) { try { paths.push(readSave(doc)); } catch (e) { /* a damaged one is dropped */ } }
        return paths.length ? {at: typeof d.at === 'string' ? d.at : null, paths} : null;
      },
    };
  }
  // an .awpoint read back as a path of the page (its title, note, notes, nodes and deck marks: a follow-ground point
  // keeps its own Z as drawn and its '# deck:' mark beside it, map_paths.py awpoint_path)
  function awpointPath(text, fallbackName) {
    const got = parseAwpoint(text);
    if (got.place !== 'EXTERIOR') throw new Error('an interior path is not drawn on the world map');
    const fg = got.followground;
    const out = {name: got.name || fallbackName || 'imported', title: got.title, colour: got.colour || '#4da3ff', kind: 'manual',
      note: got.note, head: got.head, find: got.find, followground: fg, places: got.places,
      points: got.points.map((g, k) => ({g, zsrc: fg ? 'land' : 'own', notes: got.notes[k], node: got.nodes[k],
        deck: fg ? got.decks[k] : null, comment: got.point_comments[k], uses: got.uses[k]}))};
    // From and To of a file that keeps a place picked for them (MAP-SAVE-PICKED-PLACES-77): its "from:" and "to:" rows,
    // else the picked place's name; a file without the rows reads as before
    for (const f of ['from', 'to']) {
      const pick = got.places.find(p => p.field === f);
      const v = pick ? cleanEnd(f in got.head ? got.head[f] : pick.name) : null;
      if (v) out[f] = v;
    }
    return out;
  }
  // a place name cleaned, never refused for its characters (map_paths.py example_place, the same rules; "Road (local)"
  // was refused for its brackets): accents dropped, anything but letters, digits, spaces and ' , _ - made a space, the
  // spaces run together, the ends trimmed of punctuation, over 40 characters cut at the last whole word
  function examplePlace(name) {
    if (typeof name !== 'string') throw new Error('a place name is text');
    let text = name.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9 ',_-]/g, ' ');
    const trim = s => s.replace(/ +/g, ' ').replace(/^[ ',_-]+|[ ',_-]+$/g, '');
    text = trim(text);
    if (text.length > 40) {
      const cut = text.slice(0, 41).lastIndexOf(' ');
      text = trim(cut > 0 ? text.slice(0, cut) : text.slice(0, 40));
    }
    if (!/[A-Za-z0-9]/.test(text) || !EXAMPLE_PLACE.test(text)) throw new Error('a place name needs a letter or a digit');
    return text;
  }
  // a place's words in lower case joined by - (the library's FROM-to-TO names; map_paths.py example_slug)
  function exampleSlug(name) {
    const words = examplePlace(name).toLowerCase().match(/[a-z0-9]+/g);
    if (!words) throw new Error('a place name needs a letter or a digit');
    return words.join('-');
  }
  // a longer FROM-to-TO is shortened by whole words, never refused (MAP-EXAMPLE-NAME-TOO-LONG-77; map_paths.py
  // example_name, the same name): each end keeps its last words in its share of 30 characters, then '-' and four hex
  // digits of the full name's FNV-1a; the place names stay word for word in the file's from/to lines and title
  function fnv1a32(text) {
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193) >>> 0;
    return h;
  }
  function fitWords(slug, most) {
    if (slug.length <= most) return slug;
    let out = '';
    for (const word of slug.split('-').reverse()) {
      const longer = out ? word + '-' + out : word;
      if (longer.length > most) break;
      out = longer;
    }
    return out || slug.slice(0, most).replace(/^-+|-+$/g, '');
  }
  // START and END name one place: a loop, out from a place and back to it, road like any other route; a warning,
  // never a refusal (MAP-SAME-START-END-REFUSED-77; map_paths.py same_place)
  const SAME_PLACE = 'the start and the end are the same place';
  function samePlace(start, end) { return exampleSlug(start) === exampleSlug(end); }
  // ---- a stray end (MAP-DRAW-STRAY-FIRST-POINT-77): the first or the last point of a path of three points or more
  // whose leg is STRAY_MIN units or longer and more than STRAY_TIMES times every leg between the two ends (the other
  // leg, on three points), as a first point left far off (a route through Balmora that starts on Red Mountain); both
  // ends can be stray. POINTS [[x, y, ...], ...] -> [{point (from 1), at [x, y], to (the point next to it), length,
  // longest (of the legs it is compared with)}], the first end first; a warning, never a refusal (map_paths.py
  // stray_ends, the same) ----
  const STRAY_MIN = 4 * CELL, STRAY_TIMES = 10;
  function strayEnds(points) {
    if (!Array.isArray(points) || points.length < 3) return [];
    const legs = [];
    for (let i = 0; i + 1 < points.length; i++) legs.push(Math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]));
    const out = [], last = points.length - 1, mid = legs.length > 2 ? legs.slice(1, -1) : null;
    for (const [leg, point, to, rest] of [[legs[0], 1, 2, mid || legs.slice(1)], [legs[legs.length - 1], last + 1, last, mid || legs.slice(0, -1)]]) {
      const longest = Math.max(...rest);
      if (leg >= STRAY_MIN && leg > STRAY_TIMES * longest) {
        const p = points[point - 1];
        out.push({point, at: [int(p[0]), int(p[1])], to, length: int(leg), longest: int(longest)});
      }
    }
    return out;
  }
  // one line of a file's head (at most 128 bytes with its '# warning: ', whatever the numbers)
  const strayText = s => 'stray end? point ' + s.point + ' (' + s.at.join(' ') + ') is ' + s.length + ' units from point ' + s.to +
    '; the legs between: ' + s.longest + ' at most';
  // an example's title when it has none of its own: "Around START" for a loop, else "START to END" (map_paths.py
  // example_awpoint, the same)
  function exampleTitle(start, end) {
    let loop = false;
    try { loop = samePlace(start, end); } catch (e) { loop = false; }
    return (loop ? 'Around ' + String(start).trim() : String(start).trim() + ' to ' + String(end).trim()).slice(0, 80);
  }
  // a loop is around-PLACE (its place in 27 characters when long, then the same four hex digits)
  function exampleName(start, end) {
    const a = exampleSlug(start), b = exampleSlug(end), hex = name => '-' + (fnv1a32(name) & 0xffff).toString(16).padStart(4, '0');
    if (a === b) {
      const around = 'around-' + a;
      return NAME.test(around) ? around : 'around-' + fitWords(a, 39 - 'around-'.length - '-0000'.length) + hex(around);
    }
    const name = a + '-to-' + b;
    if (NAME.test(name)) return name;
    const room = 39 - '-to-'.length - '-0000'.length, keepA = Math.min(a.length, Math.max(Math.floor(room / 2), room - b.length));
    return fitWords(a, keepA) + '-to-' + fitWords(b, room - keepA) + hex(name);
  }
  // ---- a saved path's file name and ends, as tools/waypoint_index.py and tools/map_serve.py make them ----
  const WAYPOINT_EXT = '.awpoint', WAYPOINT_NAME_MAX = 30, WAYPOINT_STEM_MAX = WAYPOINT_NAME_MAX - WAYPOINT_EXT.length;
  const PLAIN = {'\u2018': "'", '\u2019': "'", '\u02bc': "'", '\u201c': '"', '\u201d': '"', '\u2013': '-', '\u2014': '-'};
  // one line of printable ASCII (waypoint_index.ascii_text): accents taken off, quotes and dashes plain, a space for a
  // control character, ? for anything else
  function asciiText(value) {
    const text = String(value).replace(/[\u2018\u2019\u02bc\u201c\u201d\u2013\u2014]/g, c => PLAIN[c]).normalize('NFKD');
    let out = '';
    for (const ch of text) {
      if (/\p{M}/u.test(ch)) continue;
      const o = ch.codePointAt(0);
      out += o >= 32 && o < 127 ? ch : (o < 32 || o === 127 || /\s/u.test(ch)) ? ' ' : '?';
    }
    return out.replace(/ +/g, ' ').trim();
  }
  // the file a path of TITLE is saved as (waypoint_index.slug): a-z 0-9 _, the name with .awpoint at most 30
  // characters (classic FFS), "Seyda Neen to Balmora" -> seyda_neen_to_balmora.awpoint
  function waypointFile(title) {
    const stem = asciiText(title || '').toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')
      .slice(0, WAYPOINT_STEM_MAX).replace(/_+$/, '');
    return (stem || 'route') + WAYPOINT_EXT;
  }
  // the place a path's end at X Y is named by: the named cell it lies in, else the nearest named cell around it
  // (its centre within 1.5 cells), else its region; '' for none. CELLNAME(key) and CELLREGION(key) by "x,y"
  function endPlace(x, y, cellName, cellRegion) {
    const [cx, cy] = cellOf(x, y), own = cellName(cx + ',' + cy);
    if (own) return own;
    let best = '', bd = 1.5 * CELL;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const n = cellName((cx + dx) + ',' + (cy + dy));
      if (!n) continue;
      const d = Math.hypot((cx + dx + 0.5) * CELL - x, (cy + dy + 0.5) * CELL - y);
      if (d < bd) { bd = d; best = n; }
    }
    return best || cellRegion(cx + ',' + cy) || '';
  }
  // the places a path passes, in order, each once: every 1024 units along it, its cell's name, else its region
  function passedPlaces(points, cellName, cellRegion, step) {
    const out = [], seen = new Set(), every = step || 1024;
    const add = (x, y) => {
      const [cx, cy] = cellOf(x, y), k = cx + ',' + cy, n = cellName(k) || cellRegion(k) || '';
      if (n && !seen.has(n)) { seen.add(n); out.push(n); }
    };
    if (points.length) add(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1], b = points[i], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / every));
      for (let k = 1; k <= n; k++) add(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n);
    }
    return out;
  }
  // the place rows of a point, as the register's form takes them (the page fills the keys the intake names)
  function placeRows(x, y, z, mapId) {
    const [cx, cy] = cellOf(x, y), local = cellLocal(x, y, z);
    return {map: mapId || null, kind: 'exterior', global: [Math.round(x), Math.round(y), Math.round(z)],
      local: local.map(v => Math.round(v * 100) / 100), cell: [cx, cy]};
  }

  // ---- the layers: every kind of marker is a layer of its own with its own switch; each switch's state is kept in
  // the browser (STORAGE: localStorage, or null), every read and write wrapped (a private window or blocked storage
  // throws), the default when nothing is kept. DEFAULTS: {layer: on}. ----
  const LAYER_KEY = 'aw-map-layers-1', LAYER_ID = /^[a-z][a-z0-9-]{0,31}$/;
  // THE LAYER LIST: every layer registers itself here (registerLayer) with its id, its switch's label, whether it is
  // on by default, its place in the drawing order, what it shows, and its draw(view) (and, when it has data of its
  // own, load(view) the first time it is switched on). The page makes one switch per registered layer and draws each
  // one only while its switch is on. A new layer is a module of its own (amiwind-toolkit/map-layer-NAME.js, named in
  // the list amiwind-toolkit/map-layers.js, which the page reads), so it joins without the page being changed
  // (docs/TOOLKIT_MAP.md "Adding a layer").
  function makeRegistry() {
    const list = [];
    return {
      register(def) {
        if (!def || !LAYER_ID.test(def.id || '')) throw new Error('a layer id is 1 to 32 of a-z 0-9 - (a letter first)');
        if (list.some(l => l.id === def.id)) throw new Error('a second layer ' + def.id);
        if (typeof def.label !== 'string' || !def.label) throw new Error('layer ' + def.id + ': its switch needs a label');
        if (typeof def.draw !== 'function') throw new Error('layer ' + def.id + ': draw(view) is its drawing');
        if (typeof def.order !== 'number' || !isFinite(def.order)) throw new Error('layer ' + def.id + ': order is a number');
        list.push(Object.assign({on: false, title: ''}, def, {on: !!def.on}));
        list.sort((a, b) => a.order - b.order);
        return def.id;
      },
      list: () => list.slice(),
      get: id => list.find(l => l.id === id) || null,
      defaults: () => Object.fromEntries(list.map(l => [l.id, l.on])),
      // one frame: each layer drawn only while it is on, in its order (its load(view) once, before its first
      // draw); a layer that throws is reported in ERRORS and the others still draw; the ids drawn
      draw(state, view, errors) {
        const done = [];
        for (const l of list) {
          if (!state.on(l.id)) continue;
          try {
            if (l.load && !l.loaded) { l.loaded = true; l.load(view); }
            l.draw(view); done.push(l.id);
          } catch (e) { if (errors) errors.push([l.id, String(e && e.message || e)]); }
        }
        return done;
      },
    };
  }
  const layers = makeRegistry();
  function layerState(storage, defaults) {
    let kept = {};
    try { const raw = storage && storage.getItem(LAYER_KEY); if (raw) kept = JSON.parse(raw) || {}; } catch (e) { kept = {}; }
    const on = Object.assign({}, defaults);
    for (const k of Object.keys(defaults)) if (typeof kept[k] === 'boolean') on[k] = kept[k];
    return {
      on: name => !!on[name],
      all: () => Object.assign({}, on),
      add(name, value) { if (!(name in on)) { defaults[name] = !!value; on[name] = typeof kept[name] === 'boolean' ? kept[name] : !!value; } },
      // on for this visit only (a link that asks for a layer), the kept choice unchanged
      show(name) { if (!(name in on)) throw new Error('no layer ' + name); on[name] = true; },
      set(name, value) {
        if (!(name in on)) throw new Error('no layer ' + name);
        on[name] = !!value; kept[name] = !!value;
        try { if (storage) storage.setItem(LAYER_KEY, JSON.stringify(kept)); } catch (e) { /* kept for this visit only */ }
      },
    };
  }
  // the cell grid over BOX [x0, y0, x1, y1] at PPC screen pixels a cell: its lines, and a label every STEP cells so
  // labels keep about 60 pixels apart (every cell up close, every 2nd, 4th ... farther out); none below 2 px a cell
  function gridCells(box, ppc) {
    const out = {lines: {x: [], y: []}, labels: [], step: 1};
    if (!(ppc >= 2)) return out;
    const step = ppc >= 60 ? 1 : Math.pow(2, Math.ceil(Math.log2(60 / ppc)));
    out.step = step;
    for (let cx = Math.ceil(box[0] / CELL); cx * CELL <= box[2]; cx++) out.lines.x.push(cx * CELL);
    for (let cy = Math.ceil(box[1] / CELL); cy * CELL <= box[3]; cy++) out.lines.y.push(cy * CELL);
    const m = v => ((v % step) + step) % step;
    for (let cy = Math.floor(box[1] / CELL); cy * CELL <= box[3]; cy++) if (!m(cy))
      for (let cx = Math.floor(box[0] / CELL); cx * CELL <= box[2]; cx++) if (!m(cx)) out.labels.push([cx, cy]);
    return out;
  }
  // ---- nodes: a marker of a layer that is on, as a point to start, end or pass through. MARKERS [{id, kind, name,
  // g: [x, y, z], box: [x, y, w, h] on the screen}]; the one whose box holds the pointer, the nearest centre first ----
  function nodeAt(markers, sx, sy) {
    let best = null, bd = Infinity;
    for (const m of markers) {
      const b = m.box;
      if (!b || sx < b[0] || sx > b[0] + b[2] || sy < b[1] || sy > b[1] + b[3]) continue;
      const d = Math.hypot(sx - (b[0] + b[2] / 2), sy - (b[1] + b[3] / 2));
      if (d < bd) { bd = d; best = m; }
    }
    return best;
  }
  // the network of saved paths: two paths are joined where they start or end at the same node.
  // PATHS [{name, points: [{node}]}] -> [{node, paths: [name, ...]}] for every node at least two paths end at
  function pathNetwork(paths) {
    const at = new Map();
    for (const p of paths) {
      const pts = p.points || [];
      if (!pts.length) continue;
      for (const q of [pts[0], pts[pts.length - 1]]) {
        if (!q.node) continue;
        if (!at.has(q.node)) at.set(q.node, new Set());
        at.get(q.node).add(p.name);
      }
    }
    return [...at].filter(([, s]) => s.size >= 2).map(([node, s]) => ({node, paths: [...s].sort()}))
      .sort((a, b) => a.node < b.node ? -1 : a.node > b.node ? 1 : 0);
  }

  // ---- the crossing check: a leg of a path that runs into a placed object (tools/map_paths.py crossings, the same
  // numbers and rules; tests/test_toolkit_map.py keeps the two agreeing) ----
  const OBJECTS_FORMAT = 'aw-game-map-objects-1';
  const WALKER_HEIGHT = 133;                       // global units: the engine's standing hull (tools/player_hull.py)
  const SWIM_DEPTH = WALKER_HEIGHT / 2;            // how far a swimmer at the surface is taken to reach under it: an estimate (map_paths.SWIM_DEPTH)
  // DECK_DEPTH: a point this far below a deck's top is still on its planks (posts and rails stand up to 160 above them:
  // map_paths.py DECK_DEPTH); WALKWAY_NAME: decks whatever their kind, the Vivec-style bridge pieces among them
  // DECK_SLACK: with its walking surface (walkLevels), a point within this of a level there is on it (map_paths.py)
  // WORKED_KINDS: worked, not walked into (a switch's pylon or lever): never in the way (map_paths.py)
  // GROUND_KINDS: flat on the land or the water, walked over (an ice sheet, pond scum, a rug): never in the way
  const OPEN_KINDS = ['door'], WORKED_KINDS = ['switch'], GROUND_KINDS = ['ground'], DECK_KINDS = ['bridge', 'dock'], DECK_DEPTH = 176, DECK_SLACK = 64;
  const SEABED_KINDS = ['seabed'];                 // a rock's part under the water (seabed.json): drawn only (map_paths.SEABED_KINDS)
  const STAIR_ALONG = Math.cos(35 * (Math.PI / 180)), STAIR_END = 0.25, INSIDE_MIN = 16, DOOR_NEAR = 96, DOOR_REACH = 256;
  const BAND_SLACK = 1e-6;                         // a rock in the water counts from INSIDE_MIN on (map_paths.BAND_SLACK)
  const STAIR_NAME = /step|stair/i, WALKWAY_NAME = /canal|walkway|ramp|striderport|^ex_vivec_bt?_/i, GATE_NAME = /gate/i;
  const WALKED_BUILDING = /^ex_vivec_c_/i;        // a building walked on outside: the Vivec cantons (map_paths.py)
  // a placed object walked on, never a wall's gate (map_paths.is_deck)
  const isDeck = (kind, id) => !GATE_NAME.test(id) && (DECK_KINDS.includes(kind) || WALKWAY_NAME.test(id));
  // a game map's objects.json (tools/game_map.py OBJECT_ROW) -> [{kind, id, ref, top, bottom, poly, box, axis, stair,
  // deck, gate, title, walk, ground, walked, lava, switch, solid, hit, hitbox}] (map_paths.object_rows; lava a lava
  // pool's {dps, visible}, switch a switch's {script, acts [{verb, id, ref}]}; solid false when its model has no
  // collision in the game, hit and hitbox the outline the crossing check tests: its collision outline when the row
  // carries one, else its outline; band, a rock standing in the water, the squares where it is in the way at the water
  // line, which the crossing check tests instead: bandField)
  function objectRows(value) {
    if (!value || typeof value !== 'object' || value.format !== OBJECTS_FORMAT) throw new Error('not a game map objects file (' + OBJECTS_FORMAT + ')');
    const out = [];
    for (const row of value.objects || []) {
      if (!Array.isArray(row) || row.length < 6 || !Array.isArray(row[5]) || row[5].length < 6) continue;
      const flat = row[5], poly = [];
      for (let i = 0; i + 1 < flat.length; i += 2) poly.push([Number(flat[i]), Number(flat[i + 1])]);
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]);
      const ref = row.length > 6 ? row[6] : null, bottom = row.length > 7 ? row[7] : null, axis = row.length > 8 ? row[8] : null;
      const title = row.length > 9 && row[9] && typeof row[9] === 'object' && !Array.isArray(row[9]) ? row[9] : null;
      const w = row.length > 10 ? row[10] : null;
      const walk = Array.isArray(w) && w.length >= 5 && w.length === 5 + Math.trunc(w[3]) * Math.trunc(w[4]) ? w : null;
      const g = row.length > 11 ? row[11] : null, ground = walk && Array.isArray(g) && g.length === walk.length - 5 ? g : null;
      const kind = String(row[0]), id = String(row[1]), gate = GATE_NAME.test(id) && !WORKED_KINDS.includes(kind);   // a gate's switch is no wall's gate
      const l = kind === 'lava' && row.length > 12 && row[12] && typeof row[12] === 'object' && !Array.isArray(row[12]) ? row[12] : null;
      const lava = l ? {dps: Number(l.dps || 0), visible: (Array.isArray(l.visible) ? l.visible : [])
        .filter(r => Array.isArray(r) && r.length === 4 && r[2] > r[0] && r[3] > r[1]).map(r => r.map(Number))} : null;
      const s = kind === 'switch' && row.length > 12 && row[12] && typeof row[12] === 'object' && !Array.isArray(row[12]) ? row[12] : null;
      const sw = s ? {script: String(s.script || ''), acts: (Array.isArray(s.acts) ? s.acts : [])
        .filter(a => a && typeof a === 'object' && !Array.isArray(a))
        .map(a => ({verb: String(a.verb || ''), id: String(a.id || ''), ref: Number.isInteger(a.ref) && a.ref > 0 ? a.ref : null}))} : null;
      const c = row.length > 13 ? row[13] : null, hit = [];
      if (Array.isArray(c) && c.length >= 6) for (let i = 0; i + 1 < c.length; i += 2) hit.push([Number(c[i]), Number(c[i + 1])]);
      const hp = hit.length ? hit : poly, hx = hp.map(p => p[0]), hy = hp.map(p => p[1]);
      out.push({kind, id, ref: Math.trunc(Number(ref || 0)), top: Number(row[4]),
        bottom: bottom === null || bottom === undefined ? null : Number(bottom), poly,
        box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)],
        axis: Array.isArray(axis) && axis.length === 2 ? axis : null, stair: STAIR_NAME.test(id) && !gate,
        deck: isDeck(kind, id), gate, title, walk, ground, walked: WALKED_BUILDING.test(id) && !gate, lava, switch: sw,
        solid: c !== 0, hit: hp, hitbox: [Math.min(...hx), Math.min(...hy), Math.max(...hx), Math.max(...hy)],
        band: bandField(row.length > 14 ? row[14] : null)});
    }
    return out;
  }
  // a rock standing in the water: its row's band field [x0, y0, step, nx, ny, j, i, n, water, ...] -> {x0, y0, step,
  // nx, ny, runs [[j, i, n, water], ...]} (each run's water the level of the cell it lies in), or null when it is not
  // one (map_paths.band_field)
  function bandField(b) {
    if (!Array.isArray(b) || b.length < 9 || (b.length - 5) % 4 || !b.every(v => typeof v === 'number' && Number.isFinite(v))) return null;
    const step = b[2], nx = b[3], ny = b[4];
    if (!Number.isInteger(nx) || !Number.isInteger(ny) || nx < 1 || ny < 1 || step <= 0) return null;
    const runs = [];
    for (let k = 5; k < b.length; k += 4) {
      const j = b[k], i = b[k + 1], n = b[k + 2];
      if (!(Number.isInteger(j) && Number.isInteger(i) && Number.isInteger(n) && j >= 0 && j < ny && i >= 0 && n > 0 && i + n <= nx)) return null;
      runs.push([j, i, n, b[k + 3]]);
    }
    return {x0: b[0], y0: b[1], step, nx, ny, runs};
  }
  // the square outline of one run [j, i, n, water] of BAND (map_paths.band_rect)
  function bandRect(band, run) {
    const [j, i, n] = run, x0 = band.x0 + i * band.step, x1 = band.x0 + (i + n) * band.step;
    const y0 = band.y0 + j * band.step, y1 = band.y0 + (j + 1) * band.step;
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  }
  // [[t0, t1, waters], ...]: the parts of the segment A-B inside the squares of BAND, in order, never overlapping, each
  // with the sorted water levels of the runs over it (map_paths.band_parts)
  function bandParts(a, b, band) {
    const loX = Math.min(a[0], b[0]), hiX = Math.max(a[0], b[0]), loY = Math.min(a[1], b[1]), hiY = Math.max(a[1], b[1]);
    const parts = [];
    for (const run of band.runs) {
      const r = bandRect(band, run);
      if (r[0][0] > hiX || r[1][0] < loX || r[0][1] > hiY || r[2][1] < loY) continue;
      const got = clipConvex(a, b, r);
      if (got && got[1] > got[0]) parts.push([got[0], got[1], run[3]]);
    }
    const cuts = [...new Set(parts.flatMap(p => [p[0], p[1]]))].sort((p, q) => p - q), out = [];
    for (let k = 0; k + 1 < cuts.length; k++) {
      const t0 = cuts[k], t1 = cuts[k + 1];
      const waters = [...new Set(parts.filter(p => p[0] <= t0 && t1 <= p[1]).map(p => p[2]))].sort((p, q) => p - q);
      if (!waters.length) continue;
      const last = out[out.length - 1];
      if (last && last[1] === t0 && last[2].length === waters.length && last[2].every((w, n) => w === waters[n])) last[1] = t1;
      else out.push([t0, t1, waters]);
    }
    return out;
  }
  // the part [t0, t1] of P0 to P1 (fractions of a leg whose height is ZA + t * DZ) where that height lies from LO to HI
  // (HI left out when OPEN_HI; either may be infinite), or null; a level leg is in it whole or not (map_paths.z_window)
  function zWindow(za, dz, p0, p1, lo, hi, openHi) {
    if (dz === 0) return lo <= za && (openHi ? za < hi : za <= hi) ? [p0, p1] : null;
    let tLo = (lo - za) / dz, tHi = (hi - za) / dz;
    if (dz < 0) [tLo, tHi] = [tHi, tLo];
    const t0 = Math.max(p0, tLo), t1 = Math.min(p1, tHi);
    return t1 > t0 ? [t0, t1] : null;
  }
  // [[t0, t1], ...]: the parts of the leg A-B from LO to HI where a rock standing in the water (BAND, TOP, BOTTOM) is in
  // the way: inside its squares, at its own cell's water surface or by the rock's top and bottom, each place by its own
  // height, each part cut to the union of those intervals (map_paths.band_kept)
  function bandKept(a, b, band, lo, hi, top, bottom) {
    const za = a[2], dz = b[2] - a[2], solidLo = bottom === null || bottom === undefined ? -Infinity : bottom - WALKER_HEIGHT;
    const kept = [];
    for (const p of bandParts(a, b, band)) {
      const p0 = Math.max(p[0], lo), p1 = Math.min(p[1], hi);
      if (p1 <= p0) continue;
      const spans = p[2].map(w => zWindow(za, dz, p0, p1, w - STEP_UNITS, w + STEP_UNITS, false));
      spans.push(zWindow(za, dz, p0, p1, solidLo, top - STEP_UNITS, true));
      const got = spans.filter(Boolean).sort((s, q) => s[0] - q[0] || s[1] - q[1]);
      for (const [t0, t1] of got) {
        const last = kept[kept.length - 1];
        if (last && t0 <= last[1]) last[1] = Math.max(last[1], t1);
        else kept.push([t0, t1]);
      }
    }
    return kept;
  }
  // BAND holds the point X Y: it lies in one of its squares, on any of its sides too (map_paths.band_holds)
  function bandHolds(band, x, y) {
    const s = band.step;
    return band.runs.some(([j, i, n]) => band.y0 + j * s <= y && y <= band.y0 + (j + 1) * s && band.x0 + i * s <= x && x <= band.x0 + (i + n) * s);
  }
  // a record id as words, its exterior or interior prefix left out (map_paths.readable_id)
  function readableId(id) {
    let parts = String(id).split(/[_\s]+/).filter(Boolean);
    if (parts.length > 1 && ['ex', 'in'].includes(parts[0].toLowerCase())) parts = parts.slice(1);
    const text = parts.join(' ') || String(id);
    return text.slice(0, 1).toUpperCase() + text.slice(1);
  }
  // the title an object is shown with: its record's game name, else the interior a door on it leads into, else its id
  // as words with its kind: {text, from 'record' | 'door' | 'id', more, to} (map_paths.object_title)
  function objectTitle(o) {
    const t = o.title || {};
    if (t.name) return {text: t.name, from: t.from || 'record', more: Math.trunc(Number(t.more || 0)), to: t.to || null};
    return {text: readableId(o.id) + ' (' + o.kind + ')', from: 'id', more: 0, to: t.to || null};
  }
  // the levels a deck can be stood on at X Y from its walking surface, the most sampled first: [] where it has none
  // there, null without a walking surface (map_paths.walk_levels)
  function walkLevels(o, x, y) {
    const w = o.walk;
    if (!w) return null;
    const step = w[2], nx = Math.trunc(w[3]), ny = Math.trunc(w[4]), i = Math.floor((x - w[0]) / step), j = Math.floor((y - w[1]) / step);
    if (!(i >= 0 && i < nx && j >= 0 && j < ny)) return [];
    const v = w[5 + j * nx + i];
    return v === null || v === undefined ? [] : Array.isArray(v) ? v.map(Number) : [Number(v)];
  }
  // follow ground's height on the deck O at X Y: its walking surface's level there nearest NEAR, else its main level;
  // null where it has none, and null for a deck whose walking surface the map has not read: unmeasured, never its top
  // (map_paths.deck_height)
  const hasNear = near => near !== null && near !== undefined && Number.isFinite(Number(near));
  function deckHeight(o, x, y, near) {
    const lv = walkLevels(o, x, y);
    if (lv === null || !lv.length) return null;
    return hasNear(near) ? nearestOf(lv, Number(near)) : lv[0];
  }
  // tools/game_map.py TOOL_VERSION from which every walked-on object carries its walking surface read from its
  // collision (map_paths.SURFACE_TOOL_VERSION), and why a map's index gives no deck, stair or canton heights, or ''
  // (map_paths.surface_problem)
  const SURFACE_TOOL_VERSION = 8;
  function surfaceProblem(index) {
    const v = index && typeof index === 'object' ? index.tool_version : null;
    if (!Number.isInteger(v) || v < SURFACE_TOOL_VERSION)
      return 'the map ' + (index && index.id) + ' was made by tools/game_map.py version ' + (v === null || v === undefined ? 'unknown' : v) +
        ': its decks\', stairs\' and cantons\' walking surfaces are not read from their collision (version ' + SURFACE_TOOL_VERSION +
        ' reads them), so a point on one is unmeasured; make the map again (tools/game_map.py make)';
    if (!(index.layers || {}).objects) return 'the map ' + index.id + ' was made without its placed objects: no deck, stair or canton height';
    return null;
  }
  // the object is walked on: a deck, steps or stairs, a building walked on outside (map_paths.walked_row)
  const walkedRow = o => !!(o.deck || o.stair || o.walked);
  const holds = (o, x, y) => o.solid !== false && o.box[0] <= x && x <= o.box[2] && o.box[1] <= y && y <= o.box[3] &&
    pointPolyDistance([x, y], o.poly) === 0;
  // X Y Z lies on the ground or the water under the deck O (map_paths.under_deck)
  function underDeck(o, x, y, z) {
    const lv = walkLevels(o, x, y);
    if (lv === null) return z < o.top - DECK_DEPTH;
    return lv.length > 0 && z < Math.max(...lv) - DECK_SLACK && lv.every(h => Math.abs(z - h) > DECK_SLACK);
  }
  // the deck whose outline holds X Y with a place to stand there, or null: where follow ground takes the deck
  // (map_paths.deck_at): of several, the one whose level is nearest NEAR (the height the walker comes from), the
  // higher of two as near; without NEAR the highest. A deck, a building walked on outside (a Vivec canton), with
  // STAIRS the steps and stairs too; never one whose walking surface the map has not read (unmeasuredAt); a piece
  // without collision in the game is stood on by no one: no deck
  function deckAt(x, y, list, near, stairs) {
    let best = null, bestKey = null;
    const n = hasNear(near) ? Number(near) : null;
    for (const o of list || []) {
      if ((o.deck || o.walked || (stairs && o.stair)) && holds(o, x, y)) {
        const z = deckHeight(o, x, y, near);
        if (z === null) continue;
        const key = n === null ? [-z, 0] : [Math.abs(z - n), -z];
        if (!best || key[0] < bestKey[0] || (key[0] === bestKey[0] && key[1] < bestKey[1])) { best = o; bestKey = key; }
      }
    }
    return best;
  }
  // the deck or canton (with STAIRS the steps and stairs too) whose outline holds X Y and whose walking surface the map
  // has not read, or null: a point there is unmeasured, given no height (map_paths.unmeasured_at)
  function unmeasuredAt(x, y, list, stairs) {
    for (const o of list || []) if ((o.deck || o.walked || (stairs && o.stair)) && walkLevels(o, x, y) === null && holds(o, x, y)) return o;
    return null;
  }
  // the height a follow-ground point at X Y Z picks the level of the deck O by (map_paths.deck_near): its own Z on or
  // above the deck, else (the height under it, a path saved before the map knew the deck) PREV, the walked height of
  // the point before (walkedZ), and without one (the first point) undefined: the deck's main level, the top of a
  // strider's port
  function deckNear(o, x, y, z, prev) { return o && underDeck(o, x, y, z) ? (prev === null ? undefined : prev) : z; }
  // the part [t0, t1] of the segment A-B inside the convex outline POLY, or null (Cyrus-Beck; either winding)
  function clipConvex(a, b, poly) {
    const n = poly.length;
    if (n < 3) return null;
    let turn = 0;
    for (let i = 0; i < n; i++) { const p = poly[(i - 1 + n) % n], q = poly[i]; turn += p[0] * q[1] - q[0] * p[1]; }
    if (turn === 0) return null;
    const sign = turn > 0 ? 1 : -1, dx = b[0] - a[0], dy = b[1] - a[1];
    let t0 = 0, t1 = 1;
    for (let i = 0; i < n; i++) {
      const p = poly[(i - 1 + n) % n], q = poly[i];
      const nx = -(q[1] - p[1]) * sign, ny = (q[0] - p[0]) * sign;
      const num = nx * (a[0] - p[0]) + ny * (a[1] - p[1]), den = nx * dx + ny * dy;
      if (den === 0) { if (num < 0) return null; continue; }
      const t = -num / den;
      if (den > 0) t0 = Math.max(t0, t); else t1 = Math.min(t1, t);
      if (t0 > t1) return null;
    }
    return [t0, t1];
  }
  function segmentDistance(p, a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1], d = dx * dx + dy * dy;
    const t = d === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d));
    return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
  }
  function pointPolyDistance(p, poly) {
    const n = poly.length, sides = [];
    for (let i = 0; i < n; i++) { const o = poly[(i - 1 + n) % n], q = poly[i]; sides.push((q[0] - o[0]) * (p[1] - o[1]) - (q[1] - o[1]) * (p[0] - o[0])); }
    if (n >= 3 && (sides.every(s => s >= 0) || sides.every(s => s <= 0))) return 0;
    let best = Infinity;
    for (let i = 0; i < n; i++) best = Math.min(best, segmentDistance(p, poly[(i - 1 + n) % n], poly[i]));
    return best;
  }
  // the leg walks up or down stairs whose axis is unknown on their walking surface (map_paths.stair_walked)
  const STAIR_SAMPLE = 16, STAIR_RISE = 2 * STEP_UNITS;
  // the land's height under the stairs O at X Y from its row, or null (map_paths.ground_at)
  function groundAt(o, x, y) {
    const w = o.walk, g = o.ground;
    if (!w || !g) return null;
    const nx = Math.trunc(w[3]), ny = Math.trunc(w[4]), i = Math.floor((x - w[0]) / w[2]), j = Math.floor((y - w[1]) / w[2]);
    if (!(i >= 0 && i < nx && j >= 0 && j < ny)) return null;
    const v = g[j * nx + i];
    return v === null || v === undefined ? null : Number(v);
  }
  const nearestOf = (levels, to) => levels.reduce((p, h) => Math.abs(h - to) < Math.abs(p - to) ? h : p);
  // the leg keeps to the platforms and walkways of a building walked on outside (map_paths.walked_building)
  function walkedBuilding(a, b, run, got, o) {
    const [t0, t1] = got, n = Math.max(1, Math.ceil((t1 - t0) * run / STAIR_SAMPLE));
    let h = null;
    for (let k = 0; k <= n; k++) {
      const t = t0 + (t1 - t0) * k / n, x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]), z = a[2] + t * (b[2] - a[2]);
      if (h === null) h = z;
      const lv = walkLevels(o, x, y);
      if (!lv || !lv.length) continue;
      const near = lv.filter(v => Math.abs(v - h) <= STAIR_RISE || Math.abs(v - z) <= STAIR_RISE);
      if (near.length) h = nearestOf(near, h);
      else if (lv.every(v => v < h - STAIR_RISE)) h = z;
      else return false;
    }
    return true;
  }
  // the level a walker steps onto at X Y (map_paths.on_stairs): POINT a point of the path on the stairs
  function onStairs(o, levels, x, y, z, point) {
    const g = groundAt(o, x, y);
    if (point) return Math.abs(nearestOf(levels, z) - z) <= DECK_SLACK || (g !== null && Math.abs(z - g) <= DECK_SLACK) ? nearestOf(levels, z) : null;
    const start = g === null ? z : g, near = nearestOf(levels, start);
    return Math.abs(near - start) <= DECK_SLACK ? near : null;
  }
  function stairWalked(a, b, run, got, o) {
    const [t0, t1] = got, n = Math.max(1, Math.ceil((t1 - t0) * run / STAIR_SAMPLE));
    let level = null, last = null;
    for (let k = 0; k <= n; k++) {
      const t = t0 + (t1 - t0) * k / n, x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]), z = a[2] + t * (b[2] - a[2]);
      const lv = walkLevels(o, x, y);
      if (!lv || !lv.length) continue;
      last = [t, x, y, z];
      if (level === null) {
        level = onStairs(o, lv, x, y, z, t0 <= 1e-9 && k === 0);
        if (level === null) return false;
        continue;
      }
      const near = nearestOf(lv, level);
      if (Math.abs(near - level) > STAIR_RISE) return false;
      level = near;
    }
    if (level === null) return true;
    const [t, x, y, z] = last;
    return onStairs(o, [level], x, y, z, t1 >= 1 - 1e-9 && t >= t1 - 1e-9) !== null;
  }
  function stairAlong(a, b, run, got, o) {
    const ax = o.axis[0], ay = o.axis[1], dx = (b[0] - a[0]) / run, dy = (b[1] - a[1]) / run;
    if (Math.abs(dx * ax + dy * ay) < STAIR_ALONG) return false;
    const proj = o.poly.map(p => p[0] * ax + p[1] * ay), lo = Math.min(...proj), hi = Math.max(...proj), band = STAIR_END * (hi - lo);
    for (const [t, inside] of [[got[0], got[0] === 0], [got[1], got[1] === 1]]) {
      if (inside) continue;
      const s = (a[0] + t * (b[0] - a[0])) * ax + (a[1] + t * (b[1] - a[1])) * ay;
      if (lo + band < s && s < hi - band) return false;
    }
    return true;
  }
  const overlaps = (box, b, m) => !(box[0] > b[2] + m || box[2] < b[0] - m || box[1] > b[3] + m || box[3] < b[1] - m);
  // ---- lava: a pool (objectRows kind 'lava') is crossed where a place of the leg (every LAVA_SAMPLE units) lies in
  // its visible part at most a step over its surface; the land's lava rock (the textures whose "lava" is true) is
  // information only, the game hurts no one there (map_paths.py lava_crossing, LavaGround, lava_ground_legs) ----
  const LAVA = 'crosses lava', LAVA_SAMPLE = 16, LAVA_GROUND_SAMPLE = 64;
  // a lava texture file or record name (tools/lava.py is_lava_texture): its name holds lava
  const isLavaTexture = name => /lava/i.test(String(name || '').replace(/\\/g, '/').split('/').pop());
  function lavaCrossing(a, b, run, o) {
    const visible = o.lava ? o.lava.visible : null, n = Math.max(1, Math.ceil(run / LAVA_SAMPLE));
    let first = null, count = 0;
    for (let k = 0; k <= n; k++) {
      const t = k / n, x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]), z = a[2] + t * (b[2] - a[2]);
      if (z > o.top + STEP_UNITS) continue;
      const inside = visible === null ? pointPolyDistance([x, y], o.poly) === 0 : visible.some(r => r[0] <= x && x <= r[2] && r[1] <= y && y <= r[3]);
      if (inside) { count++; if (!first) first = [int(x), int(y)]; }
    }
    return count ? [first, int(count * run / n)] : null;
  }
  // CELLS the index's cells ([cx, cy] in order), SQUARES their 16 x 16 texture numbers (squares.u16), TEXTURES the
  // index's textures -> {names: {n: id}, cells: Map 'cx,cy' -> 256 numbers, at(x, y) -> the lava texture's id or null}
  function lavaGround(cells, squares, textures) {
    const names = {}, kept = new Map();
    for (const t of textures || []) if (t.lava) names[t.n] = String(t.id);
    if (Object.keys(names).length) (cells || []).forEach(([cx, cy], k) => {
      const part = Array.from(squares.slice(k * 256, (k + 1) * 256));
      if (part.some(v => v in names)) kept.set(cx + ',' + cy, part);
    });
    return {names, cells: kept, at(x, y) {
      const cx = Math.floor(x / CELL), cy = Math.floor(y / CELL), part = kept.get(cx + ',' + cy);
      if (!part) return null;
      const i = Math.min(15, Math.floor((x - cx * CELL) / 512)), j = Math.min(15, Math.floor((y - cy * CELL) / 512));
      return names[part[j * 16 + i]] === undefined ? null : names[part[j * 16 + i]];
    }};
  }
  function lavaGroundLegs(points, ground) {
    if (!ground || !ground.cells.size) return [];
    const out = [];
    for (let i = 0; i + 1 < points.length; i++) {
      const a = points[i], b = points[i + 1], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / LAVA_GROUND_SAMPLE));
      const got = new Set();
      for (let k = 0; k <= n; k++) { const v = ground.at(a[0] + k / n * (b[0] - a[0]), a[1] + k / n * (b[1] - a[1])); if (v !== null) got.add(v); }
      if (got.size) out.push({leg: i, textures: [...got].sort()});
    }
    return out;
  }
  function lavaGroundText(legs, numbers) {
    if (!legs.length) return '';
    const first = legs.map(l => numbers ? numbers[l.leg] : l.leg + 1), names = [...new Set(legs.flatMap(l => l.textures))].sort();
    return 'on lava rock ground (a land texture; it does not hurt): leg' + (legs.length > 1 ? 's ' : ' ') +
      first.map(f => f + '-' + (f + 1)).join(', ') + ' (' + names.join(', ') + ')';
  }
  // ---- the crossing check's index, so a leg tests only the objects near it: the objects that can be in a leg's way
  // by the squares of CROSS_GRID units that their outline's box and their collision's box cover, and the doors by the
  // squares their box covers DOOR_NEAR wider; an object over CROSS_WIDE squares a side (or without a box) is tested on
  // every leg. Built once for a list and kept with it while its length stays (the page reads its list once a map); a
  // leg's objects are tested in the list's own order, so the answer is the one of testing every object (crossings
  // with {index: false} does that) ----
  const CROSS_GRID = 2048, CROSS_WIDE = 64, CROSS_LEG = 4096, crossKept = new WeakMap();
  const crossSkip = kind => OPEN_KINDS.includes(kind) || WORKED_KINDS.includes(kind) || GROUND_KINDS.includes(kind) || SEABED_KINDS.includes(kind);
  const isBox = b => Array.isArray(b) && b.length >= 4 && b.slice(0, 4).every(Number.isFinite);
  const gridKey = (gx, gy) => (gx + 32768) * 65536 + (gy + 32768);
  function gridAdd(part, k, x0, y0, x1, y1) {
    const gx0 = Math.floor(x0 / CROSS_GRID), gy0 = Math.floor(y0 / CROSS_GRID), gx1 = Math.floor(x1 / CROSS_GRID), gy1 = Math.floor(y1 / CROSS_GRID);
    if (!(gx1 - gx0 < CROSS_WIDE && gy1 - gy0 < CROSS_WIDE && Math.abs(gx0) < 32000 && Math.abs(gy0) < 32000)) { part.wide.push(k); return; }
    for (let gx = gx0; gx <= gx1; gx++) for (let gy = gy0; gy <= gy1; gy++) {
      const key = gridKey(gx, gy), c = part.cells.get(key);
      if (c) c.push(k); else part.cells.set(key, [k]);
    }
  }
  function crossIndex(objects) {
    const kept = crossKept.get(objects);
    if (kept && kept.n === objects.length) return kept;
    const solid = {cells: new Map(), wide: []}, doors = {cells: new Map(), wide: []};
    objects.forEach((o, k) => {
      const kind = o.kind;
      if (kind === 'door') {
        if (isBox(o.box)) gridAdd(doors, k, o.box[0] - DOOR_NEAR, o.box[1] - DOOR_NEAR, o.box[2] + DOOR_NEAR, o.box[3] + DOOR_NEAR);
        else doors.wide.push(k);
      }
      if (crossSkip(kind)) return;
      const b = o.box, h = o.hitbox || o.box;
      if (isBox(b) && isBox(h)) gridAdd(solid, k, Math.min(b[0], h[0]), Math.min(b[1], h[1]), Math.max(b[2], h[2]), Math.max(b[3], h[3]));
      else solid.wide.push(k);
    });
    const ix = {n: objects.length, solid, doors};
    crossKept.set(objects, ix);
    return ix;
  }
  // the objects of OBJECTS in the squares of PART (crossIndex's solid or doors) that the box BOX covers, in their order
  function gridNear(objects, part, box) {
    const got = new Set(part.wide);
    const gx0 = Math.floor(box[0] / CROSS_GRID), gy0 = Math.floor(box[1] / CROSS_GRID), gx1 = Math.floor(box[2] / CROSS_GRID), gy1 = Math.floor(box[3] / CROSS_GRID);
    for (let gx = gx0; gx <= gx1; gx++) for (let gy = gy0; gy <= gy1; gy++) {
      const c = part.cells.get(gridKey(gx, gy));
      if (c) for (const k of c) got.add(k);
    }
    return [...got].sort((p, q) => p - q).map(k => objects[k]);
  }
  // POINTS [[x, y, z], ...], OBJECTS objectRows -> [{leg, id, ref, kind, why, at: [x, y], inside}]; OPTS {index: false}
  // tests every object on every leg (the same answer, slower: the tests compare the two)
  function crossings(points, objects, opts = {}) {
    let doors = null, ix = null;
    const out = [], every = opts.index === false, allDoors = () => doors || (doors = objects.filter(o => o.kind === 'door'));
    for (let i = 0; i + 1 < points.length; i++) {
      const a = points[i], b = points[i + 1], run = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (run === 0) continue;
      const box = [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
      // a leg over CROSS_LEG squares (across most of the map), or not a number, tests every object, as without the index
      const all = every || !box.every(Number.isFinite) ||
        (Math.floor(box[2] / CROSS_GRID) - Math.floor(box[0] / CROSS_GRID) + 1) * (Math.floor(box[3] / CROSS_GRID) - Math.floor(box[1] / CROSS_GRID) + 1) > CROSS_LEG;
      if (!all && !ix) ix = crossIndex(objects);
      const near = (all ? allDoors() : gridNear(objects, ix.doors, box)).filter(o => overlaps(o.box, box, DOOR_NEAR));
      const doorA = near.some(o => pointPolyDistance(a, o.poly) <= DOOR_NEAR), doorB = near.some(o => pointPolyDistance(b, o.poly) <= DOOR_NEAR);
      const hits = [];
      for (const o of all ? objects : gridNear(objects, ix.solid, box)) {
        if (OPEN_KINDS.includes(o.kind) || WORKED_KINDS.includes(o.kind) || GROUND_KINDS.includes(o.kind) || SEABED_KINDS.includes(o.kind)) continue;
        if (o.kind === 'lava') {
          if (!overlaps(o.box, box, 0)) continue;
          const l = lavaCrossing(a, b, run, o);
          if (l) hits.push({leg: i, id: o.id, ref: o.ref, kind: o.kind, why: LAVA, at: l[0], inside: l[1]});
          continue;
        }
        // a model with no collision in the game is walked through; the test is on its collision outline (objectRows)
        if (o.solid === false || !overlaps(o.hitbox || o.box, box, 0)) continue;
        let got, t0, t1, inside, why;
        if (o.band) {
          // a rock standing in the water: the leg inside its squares, a door's reach taken off each part; where the leg is
          // at its own cell's water surface it counts whatever the rock's top and bottom, elsewhere by them, each place by
          // its own height (bandKept); summed, from INSIDE_MIN on
          const lo = doorA ? Math.min(1, DOOR_REACH / run) : 0, hi = doorB ? Math.max(0, 1 - DOOR_REACH / run) : 1;
          const kept = bandKept(a, b, o.band, lo, hi, o.top, o.bottom);
          inside = 0;
          for (const p of kept) inside += (p[1] - p[0]) * run;
          if (!kept.length || inside < INSIDE_MIN - BAND_SLACK) continue;
          got = [kept[0][0], kept[kept.length - 1][1]];
          t0 = got[0]; t1 = got[1];
          why = o.gate ? 'passes the gate' : 'runs into';
        } else {
          got = clipConvex(a, b, o.hit || o.poly);
          if (!got) continue;
          t0 = got[0]; t1 = got[1];
          if (doorA) t0 = Math.max(t0, Math.min(1, DOOR_REACH / run));
          if (doorB) t1 = Math.min(t1, Math.max(0, 1 - DOOR_REACH / run));
          inside = (t1 - t0) * run;
          if (inside <= INSIDE_MIN) continue;
          const z = a[2] + (t0 + t1) / 2 * (b[2] - a[2]);
          if (o.deck) {
            // on and off by the deck's ends: on it; a point of the leg on the deck counts only on the ground or the water under it
            const low = [[a, got[0] <= 1e-9], [b, got[1] >= 1 - 1e-9]].filter(([p, inside]) => inside && underDeck(o, p[0], p[1], p[2]));
            if (!low.length) continue;
            why = 'goes under the deck of';
          } else if (o.bottom !== null && o.bottom > z + WALKER_HEIGHT) continue;
          else if (o.top <= z + STEP_UNITS) continue;
          else why = o.gate ? 'passes the gate' : 'runs into';
        }
        if (o.walked && o.walk && walkedBuilding(a, b, run, got, o)) continue;
        if (o.stair && !o.deck) {
          if (o.axis && stairAlong(a, b, run, got, o)) continue;
          if (!o.axis && o.walk && stairWalked(a, b, run, got, o)) continue;
          why = o.axis || o.walk ? 'enters the stairs from the side' : 'runs into the stairs (their axis unknown)';
        }
        hits.push({leg: i, id: o.id, ref: o.ref, kind: o.kind, why, at: [int(a[0] + t0 * (b[0] - a[0])), int(a[1] + t0 * (b[1] - a[1]))],
          inside: int(inside)});
      }
      hits.sort((p, q) => q.inside - p.inside || (p.id < q.id ? -1 : p.id > q.id ? 1 : 0) || p.ref - q.ref);
      out.push(...hits);
    }
    return out;
  }
  // ---- drawing the placed objects: solid by kind with a dark edge, the lower first (a canton's top over its base),
  // lighter the higher their top; an object under a pixel and a half across is left out ----
  const OBJ_STYLE = {building: ['#b8a488', '#3a2f22'], wall: ['#9a9286', '#2b2723'], bridge: ['#dcc07e', '#4a3816'],
    dock: ['#ad8a62', '#3a2916'], rock: ['#85827b', '#2a2926'], door: ['#bf5af2', '#24092f'], other: ['#aaa498', '#34302a'],
    flora: ['#3caa46', '#1d4a20'], lava: ['#ff3b1f', '#ffd6a0'], switch: ['#64d2ff', '#06303f'], ground: ['#c4d6de', '#46565e']};
  // the Lava pools and Lava rock ground layers (map.html), the page's legend and the still's (tools/game_map.py)
  // the pools blaze (clear red, an orange glow, a yellow rim on every visible part); the harmless lava rock is a muted
  // brown hatch, so the two never read as the same thing
  const LAVA_STYLE = {pool: OBJ_STYLE.lava[0], edge: OBJ_STYLE.lava[1], rock: 'rgba(160,82,52,.5)', glow: 'rgba(255,140,0,.95)', rim: '#ffd84d'};
  function shadeHex(hex, f) {
    const n = parseInt(hex.slice(1), 16);
    const c = [n >> 16, (n >> 8) & 255, n & 255].map(v => Math.round(f >= 0 ? v + (255 - v) * f : v * (1 + f)));
    return '#' + c.map(v => (v < 16 ? '0' : '') + v.toString(16)).join('');
  }
  // The still has a single ground swatch in OBJ_STYLE. The interactive map can show the land and water through it.
  const GROUND_STYLE = {
    sheet: {label: 'Ice sheet', fill: 'rgba(158,220,248,0.23)', edge: null},
    chunk: {label: 'Ice chunk', fill: 'rgba(205,239,255,0.42)', edge: null},
    scum: {label: 'Swamp scum on the water', fill: 'rgba(119,137,65,0.21)', edge: null},
    mist: {label: 'Mist', fill: 'rgba(222,228,230,0.12)', edge: null},
    other: {fill: 'rgba(173,152,121,0.16)', edge: null}
  };
  function objectStyle(o) {
    if (GROUND_KINDS.includes(o.kind)) {
      if (/icelayer/i.test(o.id)) return GROUND_STYLE.sheet;
      if (/icechunk/i.test(o.id)) return GROUND_STYLE.chunk;
      if (/_scum_/i.test(o.id)) return GROUND_STYLE.scum;
      if (/^furn_mist/i.test(o.id)) return GROUND_STYLE.mist;
      return GROUND_STYLE.other;
    }
    const st = OBJ_STYLE[o.kind] || OBJ_STYLE.other;
    return {fill: shadeHex(st[0], Math.max(-0.3, Math.min(0.3, o.top / 6000))), edge: st[1]};
  }
  // what a switch's script does (ACTS, tools/game_map.py switch_acts), a line per object it acts on, its verbs in the
  // script's order: "moves ex_gg_portcullis_01 (ref 248226)"; an object with no placed reference near it says so
  function switchActs(acts) {
    const by = [];
    for (const a of acts || []) {
      const key = a.id + '|' + (a.ref || '');
      let e = by.find(x => x.key === key);
      if (!e) by.push(e = {key, id: a.id, ref: a.ref, verbs: []});
      if (!e.verbs.includes(a.verb)) e.verbs.push(a.verb);
    }
    return by.map(e => e.verbs.join(' and ') + ' ' + e.id + (e.ref ? ' (ref ' + e.ref + ')' : ' (none placed near it)'));
  }
  const byTop = list => list.slice().sort((a, b) => a.top - b.top);
  // CTX a 2D context; LIST objectRows (byTop for the order); TO(x, y) -> [px, py]; BOX the visible [x0, y0, x1, y1];
  // UNITS the units of a screen pixel; OPTS {fill: one colour for all, edge: draw the edges}. -> how many were drawn
  // the box of everything an object row draws or is tested by: its outline's and its collision outline's together
  const reachBox = o => o.hitbox ? [Math.min(o.box[0], o.hitbox[0]), Math.min(o.box[1], o.hitbox[1]),
    Math.max(o.box[2], o.hitbox[2]), Math.max(o.box[3], o.hitbox[3])] : o.box;
  function drawObjects(ctx, list, to, box, units, opts = {}) {
    const ground = new Map(), solids = [];
    function outline(poly) {
      poly.forEach((p, i) => { const s = to(p[0], p[1]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); });
      ctx.closePath();
    }
    let n = 0;
    for (const o of list) {
      if (o.kind === 'lava') continue;                // the Lava pools layer's (drawLava)
      const ob = reachBox(o);                         // a collision outline wider than the drawn one is drawn too
      if (ob[2] < box[0] || ob[0] > box[2] || ob[3] < box[1] || ob[1] > box[3]) continue;
      if (Math.max(ob[2] - ob[0], ob[3] - ob[1]) < 1.5 * units) continue;
      if (!o.style) o.style = objectStyle(o);
      if (GROUND_KINDS.includes(o.kind)) {
        const fill = opts.fill || o.style.fill;
        if (!ground.has(fill)) ground.set(fill, []);
        ground.get(fill).push(o.poly);
      } else solids.push(o);
      n++;
    }
    // One fill per tint under the rocks. Adjacent sheets share a path so their joins get no outlines or extra alpha.
    for (const [fill, polys] of ground) {
      ctx.beginPath();
      for (const poly of polys) outline(poly);
      ctx.fillStyle = fill; ctx.fill();
    }
    for (const o of solids) {
      if (o.band) {                                   // a rock standing in the water: its squares at the water line
        ctx.fillStyle = opts.fill || o.style.fill;
        for (const run of o.band.runs) {
          const r = bandRect(o.band, run), p = to(r[0][0], r[2][1]), q = to(r[1][0], r[0][1]);
          ctx.fillRect(p[0], p[1], Math.max(1, q[0] - p[0]), Math.max(1, q[1] - p[1]));
        }
        continue;
      }
      ctx.beginPath(); outline(o.poly);
      ctx.fillStyle = opts.fill || o.style.fill; ctx.fill();
      if (opts.edge) { ctx.strokeStyle = o.style.edge; ctx.stroke(); }
      if (opts.edge && o.hit && o.hit !== o.poly) {      // its collision outline, where that is not its drawn one: dotted
        ctx.beginPath(); outline(o.hit);
        ctx.setLineDash([3, 3]); ctx.strokeStyle = o.style.edge; ctx.stroke(); ctx.setLineDash([]);
      }
    }
    return n;
  }
  // the lava pools of LIST (objectRows kind 'lava'): each one's visible part solid in clear red, its outline in a light
  // edge from mid zoom (EDGE), so a buried part reads as the land it is; as drawObjects -> how many were drawn
  function drawLava(ctx, list, to, box, units, edge) {
    let n = 0;
    ctx.save();
    for (const o of list) {
      if (o.kind !== 'lava' || o.box[2] < box[0] || o.box[0] > box[2] || o.box[3] < box[1] || o.box[1] > box[3]) continue;
      ctx.fillStyle = LAVA_STYLE.pool;
      ctx.shadowColor = LAVA_STYLE.glow; ctx.shadowBlur = 10;
      for (const r of o.lava ? o.lava.visible : []) {
        const p = to(r[0], r[3]), q = to(r[2], r[1]), w = Math.max(1, q[0] - p[0]), h = Math.max(1, q[1] - p[1]);
        ctx.fillRect(p[0], p[1], w, h);
        if (w >= 4 && h >= 4) { ctx.strokeStyle = LAVA_STYLE.rim; ctx.lineWidth = 1.5; ctx.strokeRect(p[0], p[1], w, h); }
      }
      ctx.shadowBlur = 0;
      if (edge || !o.lava) {
        ctx.beginPath();
        o.poly.forEach((p, i) => { const s = to(p[0], p[1]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); });
        ctx.closePath(); ctx.strokeStyle = LAVA_STYLE.edge; ctx.lineWidth = 1; ctx.stroke();
      }
      n++;
    }
    ctx.restore();
    return n;
  }
  // the Seabed layer (tools/game_map.py seabed.json, rows of the kind seabed): a rock standing in the water as it
  // reaches down to the land under the water, drawn faintly (a thin fill, a dashed edge) under the solid rocks; never
  // in the way of a swimmer, never picked; as drawObjects -> how many were drawn
  const SEABED_STYLE = {fill: 'rgba(133,130,123,0.16)', edge: 'rgba(200,196,186,0.6)'};
  function drawSeabed(ctx, list, to, box, units) {
    let n = 0;
    ctx.save();
    ctx.setLineDash([4, 4]); ctx.lineWidth = 1;
    for (const o of list) {
      if (o.box[2] < box[0] || o.box[0] > box[2] || o.box[3] < box[1] || o.box[1] > box[3]) continue;
      if (Math.max(o.box[2] - o.box[0], o.box[3] - o.box[1]) < 1.5 * units) continue;
      ctx.beginPath();
      o.poly.forEach((p, i) => { const s = to(p[0], p[1]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); });
      ctx.closePath();
      ctx.fillStyle = SEABED_STYLE.fill; ctx.fill();
      ctx.strokeStyle = SEABED_STYLE.edge; ctx.stroke();
      n++;
    }
    ctx.restore();
    return n;
  }
  // the object under the global point X Y: the one with the highest top whose outline, collision outline or (a rock
  // standing in the water) squares hold it, or null
  function objectAt(list, x, y) {
    let best = null;
    for (const o of list) {
      const ob = reachBox(o);
      if (x < ob[0] || x > ob[2] || y < ob[1] || y > ob[3] || (best && o.top <= best.top)) continue;
      if (o.band ? bandHolds(o.band, x, y) : pointPolyDistance([x, y], o.poly) === 0 ||
          (o.hit && o.hit !== o.poly && pointPolyDistance([x, y], o.hit) === 0)) best = o;
    }
    return best;
  }
  function crossingText(hit, numbers) {
    const first = numbers ? numbers[hit.leg] : hit.leg + 1;
    return 'leg ' + first + '-' + (first + 1) + ' ' + hit.why + (hit.why === LAVA ? ':' : '') + ' ' + hit.id + (hit.ref ? ' (ref ' + hit.ref + ')' : '') +
      (hit.why === 'passes the gate' ? '; gate: opening not checked' : '');
  }

  // ---- the served map under an open page: the map the server serves now (its /map-paths/state.json "map", the id
  // of tools/map_serve.py's game map folder) against the one the page loaded. {from, to} when they differ, else null
  // (no server, no map served, the same one, or a map opened from a folder). A changed map is opened again in full:
  // the old map's tiles, heights and objects are never drawn beside the new one's (map.html checkServedMap) ----
  function servedMapChange(loaded, state) {
    const now = state && typeof state.map === 'string' && state.map ? state.map : null;
    return now && typeof loaded === 'string' && loaded && now !== loaded ? {from: loaded, to: now} : null;
  }

  // ---- the place index: the game's own spelling of every named place, for the save form's title, from, to and
  // notes (tools/map_paths.py PlaceIndex and its helpers, the same answers: tests/test_toolkit_map.py). Nothing is
  // ever put in by itself: every answer offers the game's spelling, the page puts it in on a click ----
  const PLACE_INDEX_FORMAT = 'aw-game-map-place-index-1', PLACE_KINDS_FIRST = ['place', 'region'];
  const CONNECTIVES = new Set(['to', 'from', 'via', 'around', 'through', 'past', 'then', 'and', 'or', 'by', 'using', 'along',
    'the', 'a', 'an', 'of', 'in', 'at', 'on', 'near', 'into', 'onto', 'over', 'up', 'down', 'back', 'with', 'without', 'road',
    'roads', 'way', 'route']);
  const TITLE_SPAN = 8, NEAR_SPAN = 4, NEAR_START_LETTERS = 6;
  // a made map's place index (rows [name, kind, region, cell x, cell y, x, y, z, interior, through]) as
  // {name, kind, region, cell, at, interior, through}
  function placeIndexRows(value) {
    if (!value || value.format !== PLACE_INDEX_FORMAT) throw new Error('not a place index (' + PLACE_INDEX_FORMAT + ')');
    const out = [];
    for (const raw of value.places || []) {
      const r = raw.slice();
      while (r.length < 10) r.push(null);
      if (typeof r[0] !== 'string' || !r[0].trim()) continue;
      const cell = r[3] !== null && r[4] !== null ? [Math.trunc(r[3]), Math.trunc(r[4])] : null;
      const at = r[5] !== null && r[6] !== null ? [Number(r[5]), Number(r[6]), r[7] === null ? null : Number(r[7])] : null;
      out.push({name: r[0], kind: r[1] || 'place', region: r[2] || '', cell, at, interior: !!r[8], through: r[9] || null});
    }
    return out;
  }
  // a map made before it held one: its place markers (places.json), each name once
  function placesFromMarkers(places) {
    const out = [], seen = new Set();
    const add = (name, kind, region, cell, at, interior) => {
      if (typeof name === 'string' && name.trim() && !seen.has(name.toLowerCase())) {
        seen.add(name.toLowerCase());
        out.push({name, kind, region: region || '', cell, at, interior, through: null});
      }
    };
    if (!places || typeof places !== 'object') return out;
    for (const r of places.regions || []) add(r.name, 'region', r.name, null, [Number(r.x), Number(r.y), null], false);
    for (const p of places.places || []) {
      const cells = p.cells || [], cell = cells.length ? [Math.trunc(cells[0][0]), Math.trunc(cells[0][1])] : null;
      for (const name of [p.name].concat(p.names || [])) add(name, 'place', '', cell, [Number(p.x), Number(p.y), null], false);
    }
    for (const d of places.doors || []) add(d.name, d.interior ? 'interior' : 'place', '', d.cell ? d.cell.slice() : null,
      [Number(d.x), Number(d.y), d.z !== undefined && d.z !== null ? Number(d.z) : null], !!d.interior);
    return out;
  }
  // the islands the game's regions lie on (map_paths.py ISLANDS): no record names Vvardenfell as a place
  const ISLANDS = ['Vvardenfell', 'Solstheim'], PLACE_QUALIFIER = /(\s*[,()]\s*)/;
  // the names a save's place check knows beside ROWS (map_paths.py place_extras, the same rows in the same order): each
  // region's own name without its island and the word Region, the islands, and the named landmarks of PLACES
  // (places.json): an activator whose name no other one carries (the Wind Stone, the Beast Stone)
  function placeExtras(rows, places) {
    const known = new Set((rows || []).map(r => placeCompact(placeKey(r.name)))), out = [];
    const add = (name, kind, region, cell, at) => {
      const c = placeCompact(placeKey(name));
      if (c.length >= 2 && !known.has(c)) { known.add(c); out.push({name, kind, region: region || '', cell, at, interior: false, through: null}); }
    };
    for (const r of rows || []) {
      if (r.kind !== 'region') continue;
      const k = r.name.lastIndexOf(','), island = k < 0 ? '' : r.name.slice(0, k).trim();
      add(r.name.slice(k + 1).trim().replace(/\s+Region$/i, ''), 'region', r.name, r.cell, r.at);
      if (island) add(island, 'island', '', null, null);
    }
    for (const name of ISLANDS) add(name, 'island', '', null, null);
    const switches = (places && typeof places === 'object' && Array.isArray(places.switches) ? places.switches : [])
      .filter(s => s && typeof s === 'object' && typeof s.name === 'string' && s.name.trim());
    const count = new Map();
    for (const s of switches) count.set(placeKey(s.name), (count.get(placeKey(s.name)) || 0) + 1);
    for (const s of switches) {
      if (count.get(placeKey(s.name)) !== 1) continue;
      add(s.name.trim(), 'landmark', '', s.cell ? [Math.trunc(s.cell[0]), Math.trunc(s.cell[1])] : null,
        [Number(s.x), Number(s.y), s.z !== undefined && s.z !== null ? Number(s.z) : null]);
    }
    return out;
  }
  const withPlaceExtras = (rows, places) => (rows || []).concat(placeExtras(rows || [], places));
  function placeKey(text) {
    const t = String(text === null || text === undefined ? '' : text).replace(/[\u2019\u2018`]/g, "'").replace(/[_-]+/g, ' ');
    return t.replace(/\s+/g, ' ').trim().toLowerCase();
  }
  const placeCompact = key => key.replace(/[^a-z0-9]/g, '');
  const nearLimit = n => n < 4 ? 0 : n <= 6 ? 1 : 2;
  // the optimal string alignment distance of A and B, or MOST + 1 when it is more than MOST
  function editDistance(a, b, most) {
    if (Math.abs(a.length - b.length) > most) return most + 1;
    let prev2 = null, prev = Array.from({length: b.length + 1}, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i].concat(new Array(b.length).fill(0));
      let low = cur[0];
      for (let j = 1; j <= b.length; j++) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
        if (prev2 !== null && i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, prev2[j - 2] + 1);
        cur[j] = v;
        low = Math.min(low, v);
      }
      if (low > most) return most + 1;
      prev2 = prev; prev = cur;
    }
    return prev[b.length] <= most ? prev[b.length] : most + 1;
  }
  const cmp = (a, b) => { for (let i = 0; i < a.length; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return 0; };
  // ROWS (placeIndexRows or placesFromMarkers) -> {rows, matches(typed, n, prefix), check(typed), title(title),
  // lines(title, from, to), tail(text, caret)}: the lookups of map_paths.PlaceIndex
  function placeIndex(rows) {
    rows = (rows || []).slice();
    const keyed = rows.map(r => { const k = placeKey(r.name); return [r, k, placeCompact(k)]; }), byCompact = new Map();
    for (const [r, , c] of keyed) { if (!byCompact.has(c)) byCompact.set(c, []); byCompact.get(c).push(r); }
    const rank = r => PLACE_KINDS_FIRST.includes(r.kind) ? PLACE_KINDS_FIRST.indexOf(r.kind) : PLACE_KINDS_FIRST.length;
    const outRow = (r, how, distance) => ({name: r.name, kind: r.kind, region: r.region, cell: r.cell, at: r.at, interior: r.interior,
      through: r.through, how, distance});
    function matches(typed, n, prefix) {
      n = n === undefined ? 8 : n; prefix = prefix !== false;
      const text = String(typed === null || typed === undefined ? '' : typed).trim(), k = placeKey(text), c = placeCompact(k);
      if (c.length < 2) return [];
      const lim = nearLimit(c.length), got = [];
      for (const [r, rk, rc] of keyed) {
        let how, tier, d = 0;
        if (rc === c) { how = r.name === text ? 'same' : 'spelling'; tier = 0; }
        else if (rk.startsWith(k) || rc.startsWith(c)) { how = 'starts'; tier = 1; }
        else if ((' ' + rk).includes(' ' + k)) { how = 'word'; tier = 2; }
        else if (rc.includes(c)) { how = 'contains'; tier = 3; }
        else if (!lim) continue;
        else {
          d = editDistance(c, rc, lim);
          if (d <= lim) { how = 'near'; tier = 4; }
          else if (prefix && rc.length > c.length) {
            d = Math.min(...[c.length - 1, c.length, c.length + 1].filter(m => m > 0 && m <= rc.length).map(m => editDistance(c, rc.slice(0, m), lim)));
            if (d > lim) continue;
            how = 'near start'; tier = 5;
          } else continue;
        }
        got.push([[tier, d, rank(r), r.name.length, r.name.toLowerCase(), r.name], r, how, d]);
      }
      got.sort((a, b) => cmp(a[0], b[0]));
      return got.slice(0, n).map(([, r, how, d]) => outRow(r, how, d));
    }
    function check(typed) {
      const text = String(typed === null || typed === undefined ? '' : typed).trim();
      if (!text) return {typed: text, how: 'empty', place: null, nearest: []};
      const got = matches(text, 4);
      if (got.length && (got[0].how === 'same' || got[0].how === 'spelling')) return {typed: text, how: got[0].how, place: got[0].name, nearest: []};
      // a name qualified by another after a comma or in brackets ("Wind Stone, Solstheim"), part by part
      const bits = text.split(PLACE_QUALIFIER);
      if (bits.length > 1) {
        const parts = bits.map((b, k) => k % 2 === 0 && b ? check(b) : null), said = parts.filter(p => p !== null);
        if (said.length > 1 && said.every(p => ['same', 'spelling', 'near'].includes(p.how))) {
          const how = said.every(p => p.how === 'same') ? 'same' : said.every(p => p.how !== 'near') ? 'spelling' : 'near';
          return {typed: text, how, place: bits.map((b, k) => parts[k] === null ? b : parts[k].place).join(''), nearest: []};
        }
      }
      // a name followed by a note of one's own in brackets ("Vemynal (towards)"): that name, the note kept as it is
      const bm = BRACKET_NOTE.exec(text);
      if (bm && bm[2].trim()) {
        const base = check(bm[1]);
        if (['same', 'spelling', 'near'].includes(base.how) && !base.place.includes('(')) {
          const note = bm[2].trim();
          return {typed: text, how: base.how, place: base.place + ' (' + note + ')', nearest: base.nearest, note};
        }
      }
      if (got.length) return {typed: text, how: 'near', place: got[0].name, nearest: got.slice(1).map(g => g.name)};
      return {typed: text, how: 'none', place: null, nearest: []};
    }
    function title(value) {
      const text = String(value === null || value === undefined ? '' : value).replace(/_+/g, ' ').replace(/\s+/g, ' ').trim();
      const words = [...text.matchAll(/[^\s,;:()/]+/g)].map(m => [m.index, m.index + m[0].length]), parts = [];
      let i = 0;
      while (i < words.length) {
        let found = null;
        for (let j = Math.min(words.length, i + TITLE_SPAN) - 1; j >= i; j--) {
          const span = text.slice(words[i][0], words[j][1]), list = byCompact.get(placeCompact(placeKey(span)));
          if (list) {
            const best = list.slice().sort((a, b) => cmp([a.name !== span ? 1 : 0, rank(a), a.name], [b.name !== span ? 1 : 0, rank(b), b.name]))[0];
            found = [j, {start: words[i][0], end: words[j][1], typed: span, how: best.name === span ? 'same' : 'spelling', place: best.name, nearest: []}];
            break;
          }
        }
        const first = text.slice(words[i][0], words[i][1]);
        if (found === null && /^[A-Z]/.test(first) && !CONNECTIVES.has(first.toLowerCase())) {
          for (let j = Math.min(words.length, i + NEAR_SPAN) - 1; j >= i; j--) {
            const span = text.slice(words[i][0], words[j][1]), last = text.slice(words[j][0], words[j][1]).toLowerCase();
            if (j > i && CONNECTIVES.has(last)) continue;
            const longEnough = placeCompact(placeKey(span)).length >= NEAR_START_LETTERS;
            let got = matches(span, 3).filter(g => g.how === 'near' || (g.how === 'near start' && longEnough));
            // the title's first word has its capital from the sentence: read only when near a whole name (map_paths.py)
            if (got.length && i === 0 && got[0].how !== 'near') got = [];
            if (got.length) {
              found = [j, {start: words[i][0], end: words[j][1], typed: span, how: 'near', place: got[0].name, nearest: got.slice(1).map(g => g.name)}];
              break;
            }
          }
        }
        if (found === null) { i++; continue; }
        parts.push(found[1]);
        i = found[0] + 1;
      }
      let suggested = '', at = 0;
      for (const p of parts) { suggested += text.slice(at, p.start) + p.place; at = p.end; }
      return {text, parts, suggested: suggested + text.slice(at)};
    }
    // PLACES: the places picked for the fields (cleanPlaces), never said: a From or To that holds its pick, a part of the
    // title that is a picked name
    function lines(t, from, to, places) {
      const out = [], got = t ? title(t) : null;
      const picked = cleanPlaces(places, {title: t || '', from: from || '', to: to || ''});
      const held = new Set(picked.map(p => p.field)), titlePicks = new Set(picked.filter(p => p.field === 'title').map(p => placeKey(p.name)));
      if (got && got.text !== String(t).trim()) out.push('title: "' + String(t).trim() + '" is "' + got.text + '" with blanks');
      for (const p of got ? got.parts : []) {
        if (titlePicks.has(placeKey(p.typed))) continue;
        if (p.how === 'spelling') out.push('title: "' + p.typed + '" is "' + p.place + '" in the game');
        else if (p.how === 'near') out.push('title: "' + p.typed + '" names no place; the nearest: ' + [p.place].concat(p.nearest).join(', '));
      }
      for (const [field, value] of [['from', from], ['to', to]]) {
        if (held.has(field)) continue;        // the place picked for it
        const c = check(value);
        // "Road (local)", "a nearby road", "path": a stretch of road, not a place to look up (map_paths.py ROAD_STRETCH)
        if ((c.how === 'near' || c.how === 'none') && ROAD_STRETCH.test(String(value || ''))) continue;
        if (c.how === 'spelling') out.push(field + ': "' + c.typed + '" is "' + c.place + '" in the game');
        else if (c.how === 'near') out.push(field + ': "' + c.typed + '" names no place; the nearest: ' + [c.place].concat(c.nearest).join(', '));
        else if (c.how === 'none') out.push(field + ': "' + c.typed + '" names no place');
      }
      return out;
    }
    // the place being typed at CARET in TEXT (a note, or a title as it is typed): the last 1 to NEAR_SPAN words of its
    // line before the caret that a place's name begins or holds (or, from a capital, a near spelling of one), the
    // longest first, never from a word such as to, from or via: {start, end, typed, matches}, or null
    function tail(text, caret) {
      text = String(text || ''); caret = caret === undefined ? text.length : caret;
      const lineStart = text.lastIndexOf('\n', caret - 1) + 1, line = text.slice(lineStart, caret);
      const words = [...line.matchAll(/[^\s,;:()/]+/g)].map(m => [m.index, m.index + m[0].length]);
      if (!words.length || words[words.length - 1][1] !== line.length) return null;     // a blank typed: nothing
      for (let i = Math.max(0, words.length - NEAR_SPAN); i < words.length; i++) {
        const typed = line.slice(words[i][0]), first = line.slice(words[i][0], words[i][1]);
        if (CONNECTIVES.has(first.toLowerCase()) || placeCompact(placeKey(typed)).length < 3) continue;
        const got = matches(typed, 8).filter(g => ['same', 'spelling', 'starts', 'word'].includes(g.how) || /^[A-Z]/.test(first));
        if (got.length) return {start: lineStart + words[i][0], end: caret, typed, matches: got};
      }
      return null;
    }
    return {rows, matches, check, title, lines, tail};
  }

  // ---- the planner's walkers (tools/walk_route.py WALKERS, DEFAULT_WALKER first; tools/map_serve.py ROUTE_WALKERS):
  // the choice beside Plan asks the route check for one of them, or for both, one check after the other; the Planned
  // layer draws each walker's way in its own colour and dashes, v2 in the planned colour of the legend ----
  const WALKERS = ['v2', 'v1'];
  const PLANNED_COLOURS = {v2: LEGEND.planned, v1: '#64d2ff'};
  const PLANNED_DASH = {v2: [9, 5], v1: [3, 5]};
  // the walkers a choice of the Walker box asks for, in the order they are asked: 'both' both (v2 first), a walker's
  // name that one, anything else the default
  function planWalkers(choice) { return choice === 'both' ? WALKERS.slice() : WALKERS.includes(choice) ? [choice] : [WALKERS[0]]; }
  // one route check answer D (tools/map_route_check.py, mode assisted) as a line of the Planned layer: {walker (the
  // answer's own, else WALKER), points (the legs' ways joined, rounded), ok, length (the units of the ways the planner
  // found, by its measure; null when no leg was measured), room (the least room round the player along them, the
  // measure's room_min; null when none was measured), stops ([{leg (1 = the first leg), why}] the legs it found no way
  // for or found blocked), seconds}
  function planLine(d, walker) {
    const legs = (d && Array.isArray(d.legs)) ? d.legs : [], points = [], stops = [];
    let length = null, room = null;
    legs.forEach((leg, k) => {
      for (const g of (k && points.length ? (leg.points || []).slice(1) : (leg.points || []))) points.push(g.map(Math.round));
      if (!leg.ok) stops.push({leg: (Number.isInteger(leg.i) ? leg.i : k) + 1, why: leg.why || 'no way'});
      const m = leg.measure;
      if (m && Number.isFinite(m.length)) length = (length || 0) + m.length;
      if (m && Number.isFinite(m.room_min)) room = room === null ? m.room_min : Math.min(room, m.room_min);
    });
    return {walker: (d && WALKERS.includes(d.walker)) ? d.walker : walker || WALKERS[0], points, ok: !!(d && d.ok) && !stops.length,
      length: length === null ? null : Math.round(length), room: room === null ? null : Math.round(room), stops,
      seconds: d && Number.isFinite(d.seconds) ? d.seconds : null};
  }
  // a Planned line's numbers in words: "walker v2: 812 units, least room 46, every stretch has a way" or "... 2 stretches
  // without a way: 3 why; 5 why"
  function planText(line) {
    const s = line.stops;
    return 'walker ' + line.walker + ': ' + (line.length === null ? 'no length measured' : line.length + ' units') +
      (line.room === null ? '' : ', least room ' + line.room) + ', ' +
      (s.length ? s.length + ' stretch' + (s.length > 1 ? 'es' : '') + ' without a way: ' + s.map(x => x.leg + ' ' + x.why).join('; ') : 'every stretch has a way');
  }

  // ---- a saved route's newest walk in the game (/map-paths/list.json check.walk: tools/map_serve.py walk_mark from
  // the walk records of walks.txt, tools/route_checks.py): what the Map marks for it. FAILED: the part it covered in a
  // green shade up to where it stopped, red dashes over the rest of the route's own colour (its colour= line is never
  // written) and a red X where the walk stopped; PASSED: a green check where it ended (walked with debug help: the
  // path verified, never the play, said in its tip and tag); INTERVENED (a debug step stood in for the player: never
  // a pass): an amber ring where it ended. A
  // route not walked yet has no mark and is drawn as before. A walk of an earlier version of the route's file (changed
  // since): its mark dimmed and no dashes, the route is walked again to count ----
  const WALK_COLOUR = {failed: LEGEND.failed, passed: LEGEND.verified, intervened: '#ff9f0a'};
  const WALK_DASH = [7, 7];
  // the part of a route a failed walk covered (MAP-WALKED-PART-SHOWN-GREEN-77): a green shade, solid, lighter than the
  // verified green of a passed walk
  const WALKED = '#7be495';
  // the two parts of LINE ([[x, y, ...], ...], the route as drawn) a failed walk MARK (walkMark) splits it into:
  // {walked: points 1 to N - 1 then the place it stopped (mark.at), the rest: from that place on through point N to
  // the end}, N the waypoint it did not reach; null when it is not split: not a failed walk of this file (mark.dashes
  // false: an earlier file's walk, a passed or helped one), no waypoint, or a waypoint the line does not have. At
  // waypoint 1 the walked part is empty.
  function walkSplit(mark, line) {
    if (!mark || !mark.dashes || !mark.point || !Array.isArray(line) || mark.point > line.length) return null;
    const n = mark.point, stop = mark.at ? [mark.at] : [];
    if (n === 1) return {walked: [], rest: line.slice()};
    const walked = line.slice(0, n - 1).concat(stop);
    return {walked, rest: [walked[walked.length - 1]].concat(line.slice(n - 1))};
  }
  function walkMark(walk, title) {
    if (!walk || typeof walk !== 'object' || !Object.prototype.hasOwnProperty.call(WALK_COLOUR, walk.result)) return null;
    const g = walk.global, at = Array.isArray(g) && g.length === 3 && g.every(v => typeof v === 'number' && isFinite(v)) ? g.slice() : null;
    const n = Number.isInteger(walk.point) && walk.point > 0 ? walk.point : null;
    const of = Number.isInteger(walk.of) && walk.of > 0 ? walk.of : null, failed = walk.result === 'failed';
    const where = n ? 'waypoint ' + n + (of ? ' of ' + of : '') : '';
    // HELP: the debug help the walk was run with (route_checks.walk_help: god mode, raised stats, fights, smite, set up
    // before the walk): a passed walk with it verifies the path, never the play, and says so
    const help = typeof walk.help === 'string' && walk.help.trim() ? walk.help.trim() : '';
    const head = failed ? 'the walk in the game FAILED' + (where ? ' at ' + where : '') :
      walk.result === 'passed' ? 'walked in the game to its end' + (of ? ' (' + of + ' waypoints)' : '') +
        (help ? ' with debug help: the path verified, never the play' : '') :
        'walked in the game with help (intervened): not a pass';
    const why = typeof walk.why === 'string' && walk.why.trim() && walk.why !== '-' ? walk.why.trim().replace(/^failed:\s*/, '') : '';
    // the waypoint the failed walk did not reach (tools/route_checks.py walk_mark target), and how far short the
    // player stopped: the Map joins the X to it with red dashes and rings it
    const t = walk.target, target = failed && Array.isArray(t) && t.length === 3 && t.every(v => typeof v === 'number' && isFinite(v)) ? t.slice() : null;
    const short = target && at ? Math.round(Math.hypot(target[0] - at[0], target[1] - at[1])) : null;
    const lines = [(title ? title + ': ' : '') + head];
    if (failed && short !== null) {
      lines.push('The player stopped at the red X, ' + short + ' units short of waypoint ' + (n || '?') +
        ' (the red ring; the red dashes lead to it), and went no further.');
      const dz = Math.round(target[2] - at[2]);
      if (Math.abs(dz) > 64) lines.push('Waypoint ' + (n || '?') + ' is ' + Math.abs(dz) + ' units ' + (dz < 0 ? 'below' : 'above') +
        ' where the player stood (' + Math.round(Math.atan2(Math.abs(dz), Math.max(1, short)) * 180 / Math.PI) + ' degrees over the ' + short + ' units' +
        (dz < 0 ? ': a drop' : ': a climb') + ').');
      if (target[2] === 0) lines.push('Waypoint ' + (n || '?') + ' lies on the water (height 0): a swim point.');
    }
    if (why) lines.push((failed ? 'why: ' : 'what stood in: ') + walkWhyText(why));
    if (help) lines.push('debug help: ' + help);
    if (at) lines.push((failed ? 'stopped at' : 'ended at') + ' global ' + at.join(' '));
    if (typeof walk.place === 'string' && walk.place.trim() && walk.place !== '-') lines.push('place: ' + walk.place.trim());
    lines.push('run ' + (walk.run || '?') + ', ' + (walk.utc || '?') + (walk.build ? ', build ' + walk.build : ''));
    if (walk.changed) lines.push('the route\'s file changed since this walk: it counts once it is walked again');
    return {result: walk.result, colour: WALK_COLOUR[walk.result], at, point: failed ? n : null, of, target, short,
      dashes: failed && !walk.changed, dim: !!walk.changed, tip: lines.join('\n'), help: help || null,
      tag: failed ? 'walk FAILED' + (where ? ' at ' + where : '') :
        walk.result === 'passed' ? (help ? 'walked with debug help' : 'walked to its end') : 'walk INTERVENED'};
  }
  // a failed walk's reason in plain words: the walker's "no way to point X Y Z (waypoint N of M) within the local
  // route's lattices (the widest A by B points C apart, D units a side)" said as what it means; any other reason as
  // written
  function walkWhyText(why) {
    // (a walk record may cut the words short: the square's size is then left out)
    const m = /^blocked: point (-?\d+ -?\d+ -?\d+) \(waypoint (\d+) of (\d+)\) no way to point -?\d+ -?\d+ -?\d+ \(waypoint \d+ of \d+\) within the local route's lattices/.exec(why);
    if (!m) return why;
    const side = /apart, (\d+) units/.exec(why);
    return 'the walker looked for a way on to waypoint ' + m[2] + ' of ' + m[3] + ' (at ' + m[1] + ') in a square ' +
      (side ? side[1] + ' units a side ' : '') + 'around where it stood, and found none: nothing it can walk (or swim) joins the two';
  }
  // MARK (walkMark) drawn with CTX: PARTS.line, over the route's LINE ([[x, y, ...], ...] global, the route as drawn
  // with WIDTH) the part a failed walk covered in a green shade (walkSplit: up to the place it stopped), the rest in
  // red dashes, and a red ring on the waypoint the walk did not reach; PARTS.end, the X, the check or the ring at the
  // walk's place (a passed walk without one: the route's last point). TO: global to screen. Returns {x, y, r} of the
  // end mark on the screen, or null when none was drawn (nothing at all for a route not walked)
  function drawWalk(ctx, mark, line, to, width, parts) {
    if (!mark) return null;
    parts = parts || {line: true, end: true};
    line = Array.isArray(line) ? line : [];
    ctx.save();
    ctx.globalAlpha = mark.dim ? 0.45 : 1;
    const stroke = (pts, colour, dash) => {
      if (pts.length < 2) return;
      ctx.strokeStyle = colour; ctx.lineWidth = width || 2.5; ctx.setLineDash(dash); ctx.beginPath();
      pts.forEach((g, i) => { const s = to(g[0], g[1]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); });
      ctx.stroke(); ctx.setLineDash([]);
    };
    if (parts.line && mark.dashes && line.length > 1) {
      const split = walkSplit(mark, line);
      if (split) { stroke(split.walked, WALKED, []); stroke(split.rest, mark.colour, WALK_DASH); }
      else stroke(line, mark.colour, WALK_DASH);
    }
    if (parts.line && mark.point && line[mark.point - 1]) {
      const s = to(line[mark.point - 1][0], line[mark.point - 1][1]);
      ctx.strokeStyle = mark.colour; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(s[0], s[1], 10, 0, 7); ctx.stroke();
    }
    let out = null;
    const end = mark.at || (mark.result !== 'failed' && line.length ? line[line.length - 1] : null);
    // a failed walk's X joined to the waypoint it did not reach: red dashes from the X, a red ring and its number;
    // not for a walk of an earlier file (mark.dashes false): its waypoint numbers are the old file's
    if (parts.end && end && mark.target && mark.dashes) {
      const a = to(end[0], end[1]), b = to(mark.target[0], mark.target[1]);
      ctx.setLineDash([5, 5]); ctx.strokeStyle = 'rgba(0,0,0,.6)'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      ctx.strokeStyle = mark.colour; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); ctx.setLineDash([]);
      ctx.lineWidth = 2.5; ctx.beginPath(); ctx.arc(b[0], b[1], 9, 0, 7); ctx.stroke();
      if (mark.point) {
        ctx.font = 'bold 12px sans-serif'; ctx.textBaseline = 'middle';
        ctx.lineWidth = 3; ctx.strokeStyle = 'rgba(0,0,0,.8)'; ctx.strokeText(String(mark.point), b[0] + 12, b[1] - 10);
        ctx.fillStyle = mark.colour; ctx.fillText(String(mark.point), b[0] + 12, b[1] - 10);
      }
    }
    if (parts.end && end) {
      const [x, y] = to(end[0], end[1]);
      const shape = () => {
        ctx.beginPath();
        if (mark.result === 'failed') { ctx.moveTo(x - 7, y - 7); ctx.lineTo(x + 7, y + 7); ctx.moveTo(x + 7, y - 7); ctx.lineTo(x - 7, y + 7); }
        else if (mark.result === 'passed') { ctx.moveTo(x - 6, y); ctx.lineTo(x - 2, y + 5); ctx.lineTo(x + 7, y - 6); }
        else ctx.arc(x, y, 8, 0, 7);
        ctx.stroke();
      };
      ctx.setLineDash([]);
      ctx.strokeStyle = 'rgba(0,0,0,.75)'; ctx.lineWidth = 6; shape();         // a dark edge: seen on any ground
      ctx.strokeStyle = mark.colour; ctx.lineWidth = 3; shape();
      out = {x, y, r: 10};
    }
    ctx.restore();
    return out;
  }

  // ---- the validation overlay (the Map's "Validation" layer; GET /map-paths/links.json, tools/map_serve.py
  // overlay_rows): the route network file's "overlay" rows (saved/links.json, aw-route-links-1), each drawn as the
  // file gives it and never worked out again here. A saved route's row is a wide translucent band, so the route's own
  // colour stays as drawn over it; a join between routes is a line of its status's colour, dashed while it is a
  // candidate by its verdict (not checked, or checked offline and not walked yet); the selected one is white. A failed
  // walk keeps its red X (the Walk results layer, walkMark) ----
  const OVERLAY_STATUS = {
    drawn: {colour: LEGEND.verified, label: 'human-drawn route'},
    alternate: {colour: '#0a84ff', label: 'human-drawn alternate route'},
    generated: {colour: '#30d5e8', label: 'automatically generated connection'},
    'awaiting a walk': {colour: '#ffd60a', label: 'awaiting a walk in the game'},
    failed: {colour: LEGEND.failed, label: 'failed traversal'},
  };
  const OVERLAY_STATUSES = Object.keys(OVERLAY_STATUS);
  const OVERLAY_SELECTED = '#ffffff';
  const OVERLAY_VERDICT = {
    'unknown': {dash: [2, 4], text: 'not checked yet: a candidate'},
    'offline-checked': {dash: [9, 4], text: 'checked offline: a candidate until it is walked in the game'},
    'failed offline': {dash: [], text: 'failed the offline check'},
  };
  const OVERLAY_TEXT = /^[\x20-\x7e]{1,80}$/;
  const OVERLAY_POINTS_MAX = 8192;
  const overlayPoint = p => Array.isArray(p) && p.length === 3 && p.every(v => typeof v === 'number' && isFinite(v) && Math.abs(v) <= 1e7);
  // ROW as drawn: [{status, kind, id, line, verdict, queue}, null] or [null, why] (map_serve.py overlay_row's twin)
  function overlayRow(row) {
    if (!row || typeof row !== 'object' || Array.isArray(row)) return [null, 'not an object'];
    if (!OVERLAY_STATUSES.includes(row.status)) return [null, 'its status is none of ' + OVERLAY_STATUSES.join(', ')];
    for (const key of ['kind', 'id'])
      if (typeof row[key] !== 'string' || !OVERLAY_TEXT.test(row[key])) return [null, 'its ' + key + ' is not 1 to 80 printable characters'];
    const line = row.line;
    if (!Array.isArray(line) || line.length < 2 || line.length > OVERLAY_POINTS_MAX || !line.every(overlayPoint))
      return [null, 'its line is not 2 to ' + OVERLAY_POINTS_MAX + ' points of X Y Z'];
    const out = {status: row.status, kind: row.kind, id: row.id, line};
    for (const key of ['verdict', 'queue']) {
      const v = row[key] === undefined ? null : row[key];
      if (v !== null && (typeof v !== 'string' || !OVERLAY_TEXT.test(v))) return [null, 'its ' + key + ' is not 1 to 80 printable characters'];
      out[key] = v;
    }
    return [out, null];
  }
  // ROWS (the served answer's "overlay", or a file's) as drawn: {rows, dropped: [{row: its place, why}]}
  function overlayRows(rows) {
    const out = {rows: [], dropped: []};
    (Array.isArray(rows) ? rows : []).forEach((row, k) => {
      const [got, why] = overlayRow(row);
      if (got) out.rows.push(got); else out.dropped.push({row: k + 1, why});
    });
    return out;
  }
  // how ROW is drawn: its status's colour (white when SELECTED), a band under a saved route, a line for a join, dashed
  // while its verdict makes it a candidate
  function overlayStyle(row, selected) {
    const st = OVERLAY_STATUS[row.status] || {colour: '#8e8e93'}, route = row.kind === 'route';
    const v = row.verdict === null || row.verdict === undefined ? null : OVERLAY_VERDICT[row.verdict] || {dash: [2, 4]};
    return {colour: selected ? OVERLAY_SELECTED : st.colour, width: route ? (selected ? 10 : 8) : (selected ? 4.5 : 2.5),
      alpha: route ? (selected ? 0.55 : 0.35) : 0.95, dash: route || !v ? [] : v.dash.slice(),
      candidate: !!v && row.verdict !== 'failed offline'};
  }
  function overlayText(row) {
    const st = OVERLAY_STATUS[row.status], v = row.verdict, a = row.line[0], b = row.line[row.line.length - 1];
    const lines = ['Validation: ' + (st ? st.label : row.status) + ' (' + row.status + ')', row.kind + ' ' + row.id];
    if (v !== null && v !== undefined) lines.push('verdict ' + v + ': ' + (OVERLAY_VERDICT[v] ? OVERLAY_VERDICT[v].text : 'as the route network gives it'));
    if (row.queue) lines.push('in the walk queue as ' + row.queue);
    lines.push(row.line.length + ' points, from ' + a.map(Math.round).join(' ') + ' to ' + b.map(Math.round).join(' '));
    return lines.join('\n');
  }
  // ROWS drawn with CTX (TO: global to screen; the canvas W x H): the saved routes' bands, then the joins, then the row
  // whose id is SELECTED; returns [{x, y, r, row}] for each of their points on the screen
  function drawOverlay(ctx, rows, to, selected, W, H) {
    const hits = [], on = (x, y) => x >= -20 && y >= -20 && x <= W + 20 && y <= H + 20;
    const pass = (row, sel) => {
      const st = overlayStyle(row, sel), pts = row.line.map(g => to(g[0], g[1]));
      ctx.globalAlpha = st.alpha; ctx.lineWidth = st.width; ctx.strokeStyle = st.colour; ctx.setLineDash(st.dash);
      ctx.beginPath(); pts.forEach((s, i) => { if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); }); ctx.stroke();
      for (const s of pts) if (on(s[0], s[1])) hits.push({x: s[0], y: s[1], r: 5, row});
    };
    ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    for (const row of rows) if (row.kind === 'route' && row.id !== selected) pass(row, false);
    for (const row of rows) if (row.kind !== 'route' && row.id !== selected) pass(row, false);
    for (const row of rows) if (row.id === selected) pass(row, true);
    ctx.restore();
    return hits;
  }

  const api = {LAYER_KEY, makeRegistry, layers, registerLayer: def => layers.register(def), layerState, gridCells, nodeAt, servedMapChange,
    pathNetwork, objectRows, isDeck, readableId, objectTitle, walkLevels, deckHeight, underDeck, groundAt, stairWalked, DECK_SLACK, deckAt, unmeasuredAt, walkedRow, SURFACE_TOOL_VERSION, surfaceProblem, deckNear, deckMark, cleanDeck, DECK_MARK, deckZ, deckName, DECK_ZSRC, walkedZ, walkedPoints, clipConvex, pointPolyDistance, crossings, crossingText, WALKER_HEIGHT, OBJ_STYLE, objectStyle,
    LAVA, LAVA_STYLE, isLavaTexture, lavaCrossing, lavaGround, lavaGroundLegs, lavaGroundText, drawLava,
    PLACE_INDEX_FORMAT, placeIndexRows, placesFromMarkers, placeExtras, withPlaceExtras, ISLANDS, placeKey, editDistance, placeIndex, cleanEnd,
    PLACE_FIELDS, cleanPlace, cleanPlaces, placeHeld, pickedPlace, pathTexts, pathPlaces, placeLine, parsePlaceLine, readPlaces,
    WALK_COLOUR, WALK_DASH, WALKED, walkSplit, walkMark, walkWhyText, drawWalk, OVERLAY_STATUS, OVERLAY_STATUSES, OVERLAY_SELECTED, OVERLAY_VERDICT,
    OVERLAY_POINTS_MAX, overlayRow, overlayRows, overlayStyle, overlayText, drawOverlay, WORKED_KINDS, GROUND_KINDS, switchActs,
    WALKERS, PLANNED_COLOURS, PLANNED_DASH, planWalkers, planLine, planText,
    byTop, drawObjects, objectAt, bandField, bandRect, bandParts, bandHolds, bandKept, zWindow, SWIM_DEPTH, SEABED_KINDS, SEABED_STYLE, drawSeabed, CELL, MAP_SCALE, VERTS, VERTEX, SQUARES, AWPOINT, PATH_FORMAT, ROUTE, TRAIL, MAX_POINTS, MAX_NOTES, MAX_NOTE,
    MAX_TITLE, MAX_LINE, MAP_MAX, MAX_FREE_NOTE, MAX_COMMENT, cleanComment, OWN_ROWS, WALKABLE_Z, STEP_UNITS, CLIMB, SLOPE_RISE, LEGEND, LEGEND_TEXT,
    slopeRise, toScreen, toWorld, gameUnits, surface, placePoint, swimPoint, cellOf, cellLocal, overviewPixel, bytes,
    overviewGlobal, levelFor, tileRect, tilesOver, tilePixel, gridHeight, gridSlope, gridShade, heat, bandColour, contours,
    contourStep, placeLabels, cleanTitle, cleanNotes, cleanNode, FOLLOWGROUND_ON, FIND_KINDS, cleanFind, findLine, parseFind, MAX_USES, cleanUse, cleanUses, useLine, parseUse, commentLine, noteLines, readNote, awpointText, parseAwpoint,
    awpointPath, parseRoute, parseTrail, simplify, routePaths, profile, degrees, pathLength, pathSave, readSave, examplePlace,
    exampleSlug, exampleName, samePlace, exampleTitle, SAME_PLACE, STRAY_MIN, STRAY_TIMES, strayEnds, strayText, placeRows, asciiText, waypointFile, endPlace, passedPlaces, WAYPOINT_NAME_MAX,
    DRAFT_KEY, pathSig, draftStore};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.AwMapCore = api;
})(typeof window !== 'undefined' ? window : globalThis);
