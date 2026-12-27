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
  const POINT_LINE = /^([+-]?\d{1,7})[ \t]+([+-]?\d{1,7})[ \t]+([+-]?\d{1,7})[ \t]*$/;
  const HEAD_ROWS = ['from', 'to', 'drawn by', 'saved', 'committed', 'state'];
  const OWN_ROWS = ['name=', 'from:', 'to:', 'drawn by:', 'saved:', 'committed:', 'state:', 'note:', 'note+', 'warning:'];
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
  // DECK (deckAt) the bridge, dock, platform or walkway the point is on: follow ground takes it, not the land or the
  // water under it, at its top as an upper bound ("world": the map reads the piece's highest point, its posts, rails or
  // parapet; the deck's own height comes from the build's world, which Validate writes in)
  function placePoint(x, y, ground, water, followground, landCell, deck) {
    if (followground === false) return {g: gameUnits(x, y, ground), zsrc: 'own', notes: []};
    if (deck) return {g: gameUnits(x, y, deck.top), zsrc: 'world', notes: []};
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
    const out = {place: null, title: null, name: null, colour: null, comments: [], head: {}, note: null, points: [], notes: [], nodes: [], point_comments: [], find: null, followground: true, uses: []};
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
      out.points.push([1, 2, 3].map(i => Number(m[i]))); out.notes.push([]); out.nodes.push(null); remarks.push([]);
      out.uses.push(pending); pending = [];
    }
    if (out.place === null) throw new Error('no place line (EXTERIOR or INTERIOR "MAP")');
    if (!out.points.length) throw new Error('no point');
    if (pending.length) throw new Error('line ' + useAt + ': a USE after the last point (it is used on the way to the point after it)');
    out.note = readNote(bodies, 'note');
    out.point_comments = remarks.map(r => readNote(r, COMMENT));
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
    if (path.note && String(path.note).trim()) {
      if (String(path.note).length > MAX_FREE_NOTE) throw new Error('a note is at most ' + MAX_FREE_NOTE + ' characters');
      out.note = String(path.note);
    }
    return out;
  }
  function readSave(doc) {
    if (!doc || doc.format !== PATH_FORMAT) throw new Error('not an aw-map-path-1 file');
    if (!NAME.test(doc.name || '')) throw new Error('a name is 1 to 39 of A-Z a-z 0-9 _ -');
    if (!Array.isArray(doc.points) || !doc.points.length || doc.points.length > MAX_POINTS) throw new Error('a path has 1 to ' + MAX_POINTS + ' points');
    return {name: doc.name, title: cleanTitle(doc.title), colour: COLOUR.test(doc.colour || '') ? doc.colour : '#4da3ff',
      kind: doc.kind || 'manual', note: typeof doc.note === 'string' ? doc.note : null, find: cleanFind(doc.find),
      followground: doc.followground !== false,
      points: doc.points.map(p => ({g: p.g.map(int), zsrc: p.zsrc || 'land', notes: cleanNotes(p.notes), node: cleanNode(p.node),
        comment: cleanComment(p.comment), uses: cleanUses(p.uses)}))};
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
  // an .awpoint read back as a path of the page (its title, note, notes and nodes)
  function awpointPath(text, fallbackName) {
    const got = parseAwpoint(text);
    if (got.place !== 'EXTERIOR') throw new Error('an interior path is not drawn on the world map');
    return {name: got.name || fallbackName || 'imported', title: got.title, colour: got.colour || '#4da3ff', kind: 'manual',
      note: got.note, head: got.head, find: got.find, followground: got.followground,
      points: got.points.map((g, k) => ({g, zsrc: got.followground ? 'land' : 'own', notes: got.notes[k], node: got.nodes[k],
        comment: got.point_comments[k], uses: got.uses[k]}))};
  }
  function examplePlace(name) {
    if (typeof name !== 'string' || !EXAMPLE_PLACE.test(name.trim())) throw new Error('a place name is 1 to 40 letters, digits, spaces, \' , _ -');
    return name.trim();
  }
  // a place's words in lower case joined by - (the library's FROM-to-TO names; map_paths.py example_slug)
  function exampleSlug(name) {
    const words = examplePlace(name).toLowerCase().match(/[a-z0-9]+/g);
    if (!words) throw new Error('a place name needs a letter or a digit');
    return words.join('-');
  }
  function exampleName(start, end) {
    const a = exampleSlug(start), b = exampleSlug(end);
    if (a === b) throw new Error('the start and the end are the same place');
    const name = a + '-to-' + b;
    if (!NAME.test(name)) throw new Error('FROM-to-TO is at most 39 characters (' + name + ' is ' + name.length + '): shorten the place names');
    return name;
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
  const OPEN_KINDS = ['door'], DECK_KINDS = ['bridge', 'dock'], DECK_DEPTH = 128;
  const STAIR_ALONG = Math.cos(35 * (Math.PI / 180)), STAIR_END = 0.25, INSIDE_MIN = 16, DOOR_NEAR = 96, DOOR_REACH = 256;
  const STAIR_NAME = /step|stair/i, WALKWAY_NAME = /canal|walkway|ramp|striderport/i, GATE_NAME = /gate/i;
  // a game map's objects.json (tools/game_map.py OBJECT_ROW) -> [{kind, id, ref, top, bottom, poly, box, axis, stair,
  // deck, gate}] (map_paths.object_rows)
  function objectRows(value) {
    if (!value || typeof value !== 'object' || value.format !== OBJECTS_FORMAT) throw new Error('not a game map objects file (' + OBJECTS_FORMAT + ')');
    const out = [];
    for (const row of value.objects || []) {
      if (!Array.isArray(row) || row.length < 6 || !Array.isArray(row[5]) || row[5].length < 6) continue;
      const flat = row[5], poly = [];
      for (let i = 0; i + 1 < flat.length; i += 2) poly.push([Number(flat[i]), Number(flat[i + 1])]);
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]);
      const ref = row.length > 6 ? row[6] : null, bottom = row.length > 7 ? row[7] : null, axis = row.length > 8 ? row[8] : null;
      const kind = String(row[0]), id = String(row[1]), gate = GATE_NAME.test(id);
      out.push({kind, id, ref: Math.trunc(Number(ref || 0)), top: Number(row[4]),
        bottom: bottom === null || bottom === undefined ? null : Number(bottom), poly,
        box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)],
        axis: Array.isArray(axis) && axis.length === 2 ? axis : null, stair: STAIR_NAME.test(id) && !gate,
        deck: !gate && (DECK_KINDS.includes(kind) || WALKWAY_NAME.test(id)), gate});
    }
    return out;
  }
  // the highest deck whose outline holds X Y, or null: where follow ground takes the deck (map_paths.deck_at)
  function deckAt(x, y, list) {
    let best = null;
    for (const o of list || []) {
      if (o.deck && o.box[0] <= x && x <= o.box[2] && o.box[1] <= y && y <= o.box[3] && pointPolyDistance([x, y], o.poly) === 0 &&
          (!best || o.top > best.top)) best = o;
    }
    return best;
  }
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
  // POINTS [[x, y, z], ...], OBJECTS objectRows -> [{leg, id, ref, kind, why, at: [x, y], inside}]
  function crossings(points, objects) {
    const doors = objects.filter(o => o.kind === 'door'), out = [];
    for (let i = 0; i + 1 < points.length; i++) {
      const a = points[i], b = points[i + 1], run = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (run === 0) continue;
      const box = [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
      const near = doors.filter(o => overlaps(o.box, box, DOOR_NEAR));
      const doorA = near.some(o => pointPolyDistance(a, o.poly) <= DOOR_NEAR), doorB = near.some(o => pointPolyDistance(b, o.poly) <= DOOR_NEAR);
      const hits = [];
      for (const o of objects) {
        if (OPEN_KINDS.includes(o.kind) || !overlaps(o.box, box, 0)) continue;
        const got = clipConvex(a, b, o.poly);
        if (!got) continue;
        let t0 = got[0], t1 = got[1];
        if (doorA) t0 = Math.max(t0, Math.min(1, DOOR_REACH / run));
        if (doorB) t1 = Math.min(t1, Math.max(0, 1 - DOOR_REACH / run));
        if ((t1 - t0) * run <= INSIDE_MIN) continue;
        const z = a[2] + (t0 + t1) / 2 * (b[2] - a[2]);
        let why;
        if (o.deck) {
          // on and off by the deck's ends: on it; a point of the leg on the deck counts only on the ground or the water under it
          const low = [[a, got[0] <= 1e-9], [b, got[1] >= 1 - 1e-9]].filter(([p, inside]) => inside && p[2] < o.top - DECK_DEPTH);
          if (!low.length) continue;
          why = 'goes under the deck of';
        } else if (o.bottom !== null && o.bottom > z + WALKER_HEIGHT) continue;
        else if (o.top <= z + STEP_UNITS) continue;
        else why = o.gate ? 'passes the gate' : 'runs into';
        if (o.stair && !o.deck) {
          if (o.axis && stairAlong(a, b, run, got, o)) continue;
          why = o.axis ? 'enters the stairs from the side' : 'runs into the stairs (their axis unknown)';
        }
        hits.push({leg: i, id: o.id, ref: o.ref, kind: o.kind, why, at: [int(a[0] + t0 * (b[0] - a[0])), int(a[1] + t0 * (b[1] - a[1]))],
          inside: int((t1 - t0) * run)});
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
    flora: ['#3caa46', '#1d4a20']};
  function shadeHex(hex, f) {
    const n = parseInt(hex.slice(1), 16);
    const c = [n >> 16, (n >> 8) & 255, n & 255].map(v => Math.round(f >= 0 ? v + (255 - v) * f : v * (1 + f)));
    return '#' + c.map(v => (v < 16 ? '0' : '') + v.toString(16)).join('');
  }
  function objectStyle(o) {
    const st = OBJ_STYLE[o.kind] || OBJ_STYLE.other;
    return {fill: shadeHex(st[0], Math.max(-0.3, Math.min(0.3, o.top / 6000))), edge: st[1]};
  }
  const byTop = list => list.slice().sort((a, b) => a.top - b.top);
  // CTX a 2D context; LIST objectRows (byTop for the order); TO(x, y) -> [px, py]; BOX the visible [x0, y0, x1, y1];
  // UNITS the units of a screen pixel; OPTS {fill: one colour for all, edge: draw the edges}. -> how many were drawn
  function drawObjects(ctx, list, to, box, units, opts = {}) {
    let n = 0;
    for (const o of list) {
      if (o.box[2] < box[0] || o.box[0] > box[2] || o.box[3] < box[1] || o.box[1] > box[3]) continue;
      if (Math.max(o.box[2] - o.box[0], o.box[3] - o.box[1]) < 1.5 * units) continue;
      if (!o.style) o.style = objectStyle(o);
      ctx.beginPath();
      o.poly.forEach((p, i) => { const s = to(p[0], p[1]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); });
      ctx.closePath();
      ctx.fillStyle = opts.fill || o.style.fill; ctx.fill();
      if (opts.edge) { ctx.strokeStyle = o.style.edge; ctx.stroke(); }
      n++;
    }
    return n;
  }
  // the object under the global point X Y: the one with the highest top whose outline holds it, or null
  function objectAt(list, x, y) {
    let best = null;
    for (const o of list) {
      if (x < o.box[0] || x > o.box[2] || y < o.box[1] || y > o.box[3] || (best && o.top <= best.top)) continue;
      if (pointPolyDistance([x, y], o.poly) === 0) best = o;
    }
    return best;
  }
  function crossingText(hit, numbers) {
    const first = numbers ? numbers[hit.leg] : hit.leg + 1;
    return 'leg ' + first + '-' + (first + 1) + ' ' + hit.why + ' ' + hit.id + (hit.ref ? ' (ref ' + hit.ref + ')' : '') +
      (hit.why === 'passes the gate' ? '; gate: opening not checked' : '');
  }

  const api = {LAYER_KEY, makeRegistry, layers, registerLayer: def => layers.register(def), layerState, gridCells, nodeAt,
    pathNetwork, objectRows, deckAt, clipConvex, pointPolyDistance, crossings, crossingText, WALKER_HEIGHT, OBJ_STYLE, objectStyle,
    byTop, drawObjects, objectAt, CELL, MAP_SCALE, VERTS, VERTEX, SQUARES, AWPOINT, PATH_FORMAT, ROUTE, TRAIL, MAX_POINTS, MAX_NOTES, MAX_NOTE,
    MAX_TITLE, MAX_LINE, MAP_MAX, MAX_FREE_NOTE, MAX_COMMENT, cleanComment, OWN_ROWS, WALKABLE_Z, STEP_UNITS, CLIMB, SLOPE_RISE, LEGEND, LEGEND_TEXT,
    slopeRise, toScreen, toWorld, gameUnits, surface, placePoint, swimPoint, cellOf, cellLocal, overviewPixel, bytes,
    overviewGlobal, levelFor, tileRect, tilesOver, tilePixel, gridHeight, gridSlope, gridShade, heat, bandColour, contours,
    contourStep, placeLabels, cleanTitle, cleanNotes, cleanNode, FOLLOWGROUND_ON, FIND_KINDS, cleanFind, findLine, parseFind, MAX_USES, cleanUse, cleanUses, useLine, parseUse, commentLine, noteLines, readNote, awpointText, parseAwpoint,
    awpointPath, parseRoute, parseTrail, simplify, routePaths, profile, degrees, pathLength, pathSave, readSave, examplePlace,
    exampleSlug, exampleName, placeRows, asciiText, waypointFile, endPlace, passedPlaces, WAYPOINT_NAME_MAX,
    DRAFT_KEY, pathSig, draftStore};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.AwMapCore = api;
})(typeof window !== 'undefined' ? window : globalThis);
