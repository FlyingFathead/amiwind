// SPDX-License-Identifier: GPL-3.0-only
// Run by tests/test_toolkit_map.py with node: the Map page's arithmetic and files (amiwind-toolkit/map-core.js) and its
// layer modules. Arguments: the Toolkit folder, and a fixture file the Python side wrote with tools/map_paths.py (the
// same paths written there, the refusals and their lines, the rounding), so both writers and readers agree.
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const kit = process.argv[2], fixture = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const C = require(path.join(kit, 'map-core.js'));
globalThis.AwMapCore = C;

// ---- one conversion: a point placed on the screen saves and reloads to the same game units ----
{
  const view = {x: -10957.3, y: -72364.8, s: 0.37}, W = 900, H = 600;
  for (const [px, py] of [[450, 300], [17.5, 590.25], [899, 1]]) {
    const [x, y] = C.toWorld(view, W, H, px, py), back = C.toScreen(view, W, H, x, y);
    assert(Math.abs(back[0] - px) < 1e-6 && Math.abs(back[1] - py) < 1e-6, 'screen to world and back');
    const pt = C.placePoint(x, y, 282.49, 0, true, true);
    const text = C.awpointText({name: 'placed', points: [pt]});
    const got = C.parseAwpoint(text);
    assert.deepStrictEqual(got.points[0], pt.g, 'the .awpoint keeps the placed point\'s game units');
    assert.deepStrictEqual(C.awpointPath(text).points[0].g, pt.g);
    assert.deepStrictEqual(pt.g, C.gameUnits(x, y, 282.49), 'the readout and the tips show these numbers');
  }
  for (const [v, want] of fixture.rounding) assert.strictEqual(C.gameUnits(v, 0, 0)[0], want, 'rounds ' + v + ' as the files do');
}

// ---- follow ground: on writes the surface's Z, off keeps the typed Z; water: the water's level and a swim mark ----
{
  const land = C.placePoint(100, 200, 55.4, 0, true, true), swim = C.placePoint(300, 200, -40, 12, true, true);
  const sea = C.placePoint(500, 200, null, 0, true, false), unread = C.placePoint(700, 200, null, 0, true, true);
  assert.deepStrictEqual([land.g, land.zsrc], [[100, 200, 55], 'land']);
  assert.deepStrictEqual([swim.g, swim.zsrc], [[300, 200, 12], 'water'], 'under water: the water level of that place');
  assert.deepStrictEqual([sea.g, sea.zsrc], [[500, 200, 0], 'water'], 'no land: the sea');
  assert.strictEqual(unread.zsrc, 'land', 'a land cell whose heights are not read yet is never a swim point');
  const on = {name: 'ground', points: [land, swim]};
  assert(C.swimPoint(on, swim) && !C.swimPoint(on, land));
  let text = C.awpointText(on);
  assert(text.includes('EXTERIOR\nFOLLOWGROUND on\n100 200 55\n300 200 12\n'), text);
  assert(!/#.*z/i.test(text.split('\n').filter(l => l.startsWith('#')).join('\n')), 'no height comment');
  const off = {name: 'own', followground: false, points: [C.placePoint(100, 200, 55.4, 0, false, true)]};
  assert.strictEqual(off.points[0].zsrc, 'own');
  off.points[0].g = C.gameUnits(100, 200, 900);                       // its own Z, typed in its panel
  assert(!C.swimPoint(off, Object.assign({}, swim)), 'follow ground off has no swim points');
  text = C.awpointText(off);
  assert(text.includes('EXTERIOR\nFOLLOWGROUND off\n100 200 900\n'), text);
  const back = C.awpointPath(text);
  assert.deepStrictEqual([back.followground, back.points[0].g, back.points[0].zsrc], [false, [100, 200, 900], 'own']);
  const save = C.pathSave(Object.assign({kind: 'manual'}, off), 'ab12', '2026-12-26 10:00:00 UTC');
  assert.strictEqual(save.followground, false);
  assert.strictEqual(C.readSave(save).followground, false);
  assert.strictEqual(C.readSave(C.pathSave(Object.assign({kind: 'manual'}, on), null, 'x')).followground, true);
  assert.throws(() => C.surface(10, NaN), /water level/);
}

// ---- the same files as tools/map_paths.py, both ways ----
for (const c of fixture.written) {
  const mine = C.awpointText(c.path);
  assert.strictEqual(mine, c.text, 'the page writes what map_paths.py writes: ' + c.path.name);
  const got = C.parseAwpoint(c.text);
  for (const k of ['title', 'name', 'colour', 'note', 'points', 'notes', 'nodes', 'decks', 'point_comments', 'find', 'followground', 'head', 'uses'])
    assert.deepStrictEqual(got[k], c.parsed[k], c.path.name + ': ' + k);
  // a deck mark read back beside the point's own Z as drawn, on its "land" point, and kept by its save
  // (map_paths.py awpoint_path, check_path); the point walked at the mark's Z (walked_points)
  const read = C.awpointPath(c.text);
  assert.deepStrictEqual(read.points.map(p => [p.g, p.zsrc, p.deck]),
    c.parsed.points.map((g, k) => [g, c.parsed.followground ? 'land' : 'own', c.parsed.followground ? c.parsed.decks[k] : null]),
    c.path.name + ': its own Z as drawn, its mark beside it');
  assert.deepStrictEqual(C.readSave(C.pathSave(Object.assign({kind: 'manual'}, read), null, 'x')).points.map(p => p.deck),
    c.parsed.decks, c.path.name + ': the deck marks through the save');
  assert.deepStrictEqual(C.walkedPoints(read), c.walked, c.path.name + ': walked as map_paths.walked_points walks it');
  for (const line of mine.split('\n')) assert(!/[ \t]$/.test(line), 'no written line ends in a blank: ' + JSON.stringify(line));
  // a point's comment, JSON -> .awpoint -> JSON, every one kept
  const save = C.pathSave(Object.assign({kind: 'manual'}, c.path), null, 'x');
  const back = C.readSave(C.pathSave(Object.assign({kind: 'manual'}, C.awpointPath(C.awpointText(C.readSave(save)))), null, 'x'));
  assert.deepStrictEqual(back.points.map(p => p.comment), C.readSave(save).points.map(p => p.comment), c.path.name + ': the comments come back');
  // ROUTE-SWITCH-PRESS-77: and the switches used on the way, each before its point
  assert.deepStrictEqual(back.points.map(p => p.uses), c.parsed.uses, c.path.name + ': the USE lines come back');
}
for (const [line, want] of fixture.uses) {
  assert.deepStrictEqual(C.parseUse(line.slice(4)), want, line);
  assert.strictEqual(C.useLine(want), line);
}
assert.throws(() => C.cleanUse({ref: 3, record: 'a'}), /one of them/);
assert.throws(() => C.awpointText({name: 'x', points: [{g: [1, 2, 3], uses: [{ref: 1}, {ref: 2}, {ref: 3}, {ref: 4}, {ref: 5}]}]}), /at most 4 USE/);
assert.strictEqual(C.cleanComment('  \n'), null);
assert.strictEqual(C.cleanComment('keep left  \r\nhere\t\n'), 'keep left\nhere');
assert.throws(() => C.cleanComment('a\x01b'), /control character/);
assert.throws(() => C.cleanComment('x'.repeat(1001)), /at most 1000/);
assert.deepStrictEqual(C.noteLines('note', 'a\n\nb'), ['# note: a', '# note:', '# note: b'], 'an empty line is "# note:"');
for (const [text, prefix] of fixture.refused) {
  assert.throws(() => C.parseAwpoint(text), e => e.message.startsWith(prefix), 'refused as map_paths.py refuses it: ' + prefix);
}
for (const [line, want] of fixture.finds) {
  assert.deepStrictEqual(C.parseFind(line.slice(5)), want, line);
  assert.strictEqual(C.findLine(want), line);
}
assert.throws(() => C.cleanFind({kind: 'npc', record: 'a', ref: 3}), /one of them/);
assert.throws(() => C.awpointText({name: 'x', points: [{g: [1, 2, 3]}], find: {kind: 'creature', record: 'a'}}), /npc or a door/);

// ---- an example's place names cleaned as map_paths.example_place cleans them, never refused for their characters ----
assert(fixture.example_places.length >= 10);
for (const [raw, clean] of fixture.example_places) assert.strictEqual(C.examplePlace(raw), clean, 'the page cleans ' + JSON.stringify(raw) + ' as the server does');
for (const bad of ['', '   ', '()', '?!', null]) assert.throws(() => C.examplePlace(bad), /a letter or a digit|is text/);
assert.strictEqual(C.exampleName('Road (local)', "Yakaridan Camp, Kitbael's Yurt").length <= 39, true, 'a cleaned name fits the engine');

// ---- a saved path's file name, as tools/waypoint_index.py makes it; its ends and the places it passes ----
for (const [title, file, text] of fixture.slugs) {
  assert.strictEqual(C.waypointFile(title), file, 'the page names ' + JSON.stringify(title) + ' as the server does');
  assert.strictEqual(C.asciiText(title), text);
  assert(file.length <= C.WAYPOINT_NAME_MAX && /^[a-z0-9_]+\.awpoint$/.test(file), file);
}
{
  const names = {'0,0': 'Seyda Neen', '3,0': 'Balmora'}, regions = {'0,0': 'Bitter Coast Region', '1,0': 'Bitter Coast Region',
    '2,0': 'West Gash Region', '3,0': 'West Gash Region', '9,9': 'Ashlands Region'};
  const cn = k => names[k] || '', cr = k => regions[k] || '';
  assert.strictEqual(C.endPlace(100, 100, cn, cr), 'Seyda Neen', 'the named cell it lies in');
  assert.strictEqual(C.endPlace(8192 + 500, 4096, cn, cr), 'Seyda Neen', 'the nearest named cell around it');
  assert.strictEqual(C.endPlace(2 * 8192 + 8000, 4096, cn, cr), 'Balmora');
  assert.strictEqual(C.endPlace(9 * 8192 + 10, 9 * 8192 + 10, cn, cr), 'Ashlands Region', 'else its region');
  assert.strictEqual(C.endPlace(-50 * 8192, 0, cn, cr), '', 'nothing named');
  assert.deepStrictEqual(C.passedPlaces([[100, 4096, 0], [3 * 8192 + 4000, 4096, 0]], cn, cr),
    ['Seyda Neen', 'Bitter Coast Region', 'West Gash Region', 'Balmora'], 'every place it passes, in order, once');
  assert.deepStrictEqual(C.passedPlaces([], cn, cr), []);
}

// ---- the layers: each its own switch, kept when storage works, the default when it does not; a layer that is off
// draws nothing ----
{
  const throwing = {getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }};
  const st = C.layerState(throwing, {names: true, grid: false});
  assert(st.on('names') && !st.on('grid'));
  st.set('grid', true);                                         // kept for this visit only, never throws
  assert(st.on('grid'));
  const mem = {};
  const kept = {getItem: k => mem[k] || null, setItem: (k, v) => { mem[k] = v; }};
  C.layerState(kept, {names: true, grid: false}).set('names', false);
  assert.deepStrictEqual(JSON.parse(mem[C.LAYER_KEY]), {names: false});
  assert(!C.layerState(kept, {names: true, grid: false}).on('names'));
  const reg = C.makeRegistry(), drew = [];
  reg.register({id: 'a', label: 'A', on: true, order: 2, draw: () => drew.push('a')});
  reg.register({id: 'b', label: 'B', on: false, order: 1, draw: () => drew.push('b')});
  reg.register({id: 'c', label: 'C', on: true, order: 3, draw: () => { throw new Error('broken'); }});
  assert.throws(() => reg.register({id: 'a', label: 'A', order: 4, draw() {}}), /second layer/);
  assert.throws(() => reg.register({id: 'Bad id', label: 'x', order: 1, draw() {}}), /layer id/);
  const errors = [], s2 = C.layerState(null, reg.defaults());
  assert.deepStrictEqual(reg.draw(s2, {}, errors), ['a'], 'b is off, c throws and the others still draw');
  assert.deepStrictEqual(drew, ['a']);
  assert.strictEqual(errors[0][0], 'c');
}

// ---- the layer modules the page loads (map-layers.js): each registers one layer, off ones draw nothing ----
{
  const src = fs.readFileSync(path.join(kit, 'map-layers.js'), 'utf8');
  const win = {};
  new Function('window', src)(win);
  assert(Array.isArray(win.AwMapLayerModules) && win.AwMapLayerModules.length >= 1);
  for (const m of win.AwMapLayerModules) {
    assert(/^map-layer-[a-z0-9-]+\.js$/.test(m), m);
    const before = C.layers.list().length;
    require(path.join(kit, m));
    assert.strictEqual(C.layers.list().length, before + 1, m + ' registers one layer');
  }
  const grid = C.layers.get('grid');
  assert(grid && grid.on === false, 'the cell grid is off by default');
  const calls = [];
  const ctx = new Proxy({}, {get: (t, k) => k === 'measureText' ? () => ({width: 20}) : (typeof k === 'string' && /^[a-z]/.test(k) && !['strokeStyle', 'fillStyle', 'lineWidth', 'font'].includes(k)) ? (...a) => calls.push(k) : t[k],
    set: (t, k, v) => { t[k] = v; return true; }});
  const hits = [];
  const view = {ctx, W: 800, H: 600, idx: {cell_units: 8192}, sx: x => (x + 20000) / 50, sy: y => (20000 - y) / 50,
    box: () => [-20000, -10000, 20000, 20000], ppc: () => 8192 / 50, hasLand: k => k === '0,0', cellName: k => k === '0,0' ? 'Test Town' : '',
    cellRegion: () => 'test region', hit: h => hits.push(h)};
  const offState = C.layerState(null, C.layers.defaults());
  for (const l of C.layers.list()) assert.deepStrictEqual(C.layers.draw({on: id => id === l.id && offState.on(id)}, view, []), [],
    l.id + ' is off by default and draws nothing');
  assert.strictEqual(calls.length, 0, 'nothing drawn while the layers are off');
  assert.deepStrictEqual(C.layers.draw({on: id => id === 'grid'}, view, []), ['grid']);
  assert(calls.includes('stroke') && hits.some(h => /^cell 0,0 Test Town \(test region\)/.test(h.text)), 'the grid draws its lines and names its cells');
}

// ---- the grid's labels thin out with the zoom; nodes and the network of paths ----
{
  const near = C.gridCells([0, 0, 8192 * 4, 8192 * 2], 100), far = C.gridCells([0, 0, 8192 * 64, 8192 * 64], 10);
  assert.strictEqual(near.step, 1);
  assert.strictEqual(far.step, 8);
  assert(far.labels.every(([x, y]) => x % 8 === 0 && y % 8 === 0));
  assert.deepStrictEqual(C.gridCells([0, 0, 8192, 8192], 1).lines.x, [], 'no grid below 2 pixels a cell');
  const markers = [{id: 'door:1', box: [0, 0, 20, 20]}, {id: 'door:2', box: [5, 5, 20, 20]}];
  assert.strictEqual(C.nodeAt(markers, 14, 14).id, 'door:2');
  assert.strictEqual(C.nodeAt(markers, 100, 100), null);
  assert.deepStrictEqual(C.pathNetwork([{name: 'a', points: [{node: 'place:Seyda Neen'}, {node: 'door:5'}]},
    {name: 'b', points: [{node: 'door:5'}, {}]}, {name: 'c', points: [{node: 'place:Pelagiad'}]}]), [{node: 'door:5', paths: ['a', 'b']}]);
}

// ---- the placed objects as tools/game_map.py writes them (the outline a nested list): read as map_paths reads them,
// drawn on the screen point by point, and the crossing check gives the same answer as map_paths.crossings ----
if (fixture.objects) {
  const fx = fixture.objects, rows = C.objectRows(fx.value);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(rows)), fx.rows, 'objectRows reads each row as map_paths.object_rows');
  assert.deepStrictEqual(JSON.parse(JSON.stringify(C.objectRows({format: fx.value.format, objects: [fx.old_row]}))), fx.old,
    'a row without the reference, bottom and axis');
  assert.throws(() => C.objectRows({format: 'other', objects: []}));
  const raw = fx.value.objects.find(r => r[1] === 'ex_t_house_01');
  assert(Array.isArray(raw[5]) && raw.length === 9, 'the outline is a nested list in the file');
  const ops = [], ctx = {beginPath: () => ops.push(['begin']), moveTo: (x, y) => ops.push(['move', x, y]), lineTo: (x, y) => ops.push(['line', x, y]),
    closePath: () => ops.push(['close']), fill: () => ops.push(['fill', ctx.fillStyle]), stroke: () => ops.push(['stroke', ctx.strokeStyle])};
  const to = (x, y) => [(x - 500) / 4, (2000 - y) / 4], house = rows.filter(o => o.id === 'ex_t_house_01');
  assert.strictEqual(C.drawObjects(ctx, house, to, [0, 0, 2000, 2000], 4, {edge: true}), 1, 'one real row drawn');
  const pts = raw[5], want = [['begin']];
  for (let i = 0; i < pts.length; i += 2) want.push([i ? 'line' : 'move', (pts[i] - 500) / 4, (2000 - pts[i + 1]) / 4]);
  want.push(['close'], ['fill', C.objectStyle(house[0]).fill], ['stroke', C.OBJ_STYLE.building[1]]);
  assert.deepStrictEqual(ops, want, 'the outline drawn at its screen points, solid with its edge');
  assert(want.slice(1, -3).every(o => Number.isFinite(o[1]) && Number.isFinite(o[2])));
  assert.strictEqual(C.drawObjects(ctx, house, to, [5000, 5000, 6000, 6000], 4), 0, 'off the screen: not drawn');
  assert.strictEqual(C.drawObjects(ctx, house, to, [0, 0, 2000, 2000], 400), 0, 'under a pixel and a half: not drawn');
  const order = C.byTop(rows).map(o => o.top);
  assert.deepStrictEqual(order, order.slice().sort((a, b) => a - b), 'the lower drawn first');
  assert.strictEqual(C.objectAt(rows, 1000, 1000).id, 'ex_t_house_01');
  assert.strictEqual(C.objectAt(rows, 1000, 1000 + 400), null);
  // the bridge's walking surface is not read in this map: no deck to stand on there, unmeasured (map_paths.deck_at,
  // unmeasured_at); a point on it gets the land's height, never the bridge's top
  assert.strictEqual(C.deckAt(5000, 5000, rows), null, 'a deck not read gives no height');
  const deck = C.unmeasuredAt(5000, 5000, rows);
  assert.strictEqual(deck.id, 'ex_t_bridge_02');
  assert.strictEqual(C.deckAt(1000, 1000, rows), null, 'a house is no deck');
  assert.strictEqual(C.unmeasuredAt(1000, 1000, rows), null, 'nor unmeasured');
  const onDeck = C.placePoint(5000, 5000, 0, -50, true, true, deck), offDeck = C.placePoint(5000, 5000, 0, 0, false, true, deck);
  assert.deepStrictEqual([onDeck.g, onDeck.zsrc, onDeck.deck], [[5000, 5000, 0], 'land', undefined], 'unmeasured: the land, no mark');
  assert.strictEqual(offDeck.zsrc, 'own', 'follow ground off: its own height');
  for (const [index, why] of fx.surface_problems) assert.strictEqual(C.surfaceProblem(index), why, 'the map says why: ' + JSON.stringify(index));
  assert.strictEqual(C.SURFACE_TOOL_VERSION, 8);
  // of two levels over one place, the one nearest the height the walk comes from; steps only with STAIRS
  for (const [x, y, near, stairs, id] of fx.nearest.picks) {
    const got = C.deckAt(x, y, fx.nearest.rows, near === null ? undefined : near, stairs);
    assert.strictEqual(got ? got.id : null, id, 'deckAt as map_paths.deck_at: ' + [x, y, near, stairs].join(' '));
  }
  for (const [x, y, stairs, id] of fx.nearest.unmeasured) {
    const got = C.unmeasuredAt(x, y, fx.nearest.rows, stairs);
    assert.strictEqual(got ? got.id : null, id === undefined ? null : id, 'unmeasuredAt as map_paths.unmeasured_at: ' + [x, y, stairs].join(' '));
  }
  for (const [name, points] of Object.entries(fx.paths))
    assert.deepStrictEqual(C.crossings(points, rows), fx.hits[name], 'the crossing check agrees: ' + name);
  // a switch (the kind switch): what its script does, a line per object it acts on (the page's tips), never in the way
  const sw = rows.find(o => o.id === 'ex_t_gateswitch_01');
  assert.deepStrictEqual([sw.kind, sw.gate, sw.switch.script], ['switch', false, 't_opengate'], 'a gate\'s switch is no wall\'s gate');
  assert.deepStrictEqual(C.switchActs(sw.switch.acts), ['moves ex_t_portcullis_01 (ref 121)']);
  assert.deepStrictEqual(C.switchActs([{verb: 'disables', id: 'steam_01', ref: 5}, {verb: 'enables', id: 'steam_01', ref: 5},
    {verb: 'unlocks', id: 'door_01', ref: null}]), ['disables and enables steam_01 (ref 5)', 'unlocks door_01 (none placed near it)']);
  assert.deepStrictEqual(C.switchActs([]), []);
  assert.deepStrictEqual(C.crossings(fx.paths['past the gate switch'], rows), [], 'worked, not walked into');
  assert.strictEqual(C.crossings(fx.paths['past the gate switch'], rows.map(o => o === sw ? Object.assign({}, o, {kind: 'other'}) : o)).length, 1,
    'read as another kind it is in the way');
  assert.strictEqual(rows.find(o => o.id === 'ex_t_house_01').switch, null);
  // the kinds and the collision: a ground piece and a model with no collision are never in the way; a tent whose
  // collision is a post in its middle is checked by the post, and drawn with the post's outline dotted
  assert.deepStrictEqual(C.GROUND_KINDS, ['ground']);
  const tent = rows.find(o => o.id === 'ex_t_tent_01'), bones = rows.find(o => o.id === 'furn_bone_t_01');
  assert.deepStrictEqual([tent.hitbox, bones.solid, rows.find(o => o.id === 'terrain_rock_t_01').hit === rows.find(o => o.id === 'terrain_rock_t_01').poly],
    [[32950, 350, 33050, 450], false, true]);
  assert.strictEqual(C.crossings(fx.paths['through the bones, no collision'], rows.map(o => o === bones ? Object.assign({}, o, {solid: true}) : o)).length, 1,
    'solid, the bones would be in the way');
  const dash = [], dctx = {beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, fill() {}, stroke() { dash.push(this.dashed || []); },
    setLineDash(d) { this.dashed = d; }};
  assert.strictEqual(C.drawObjects(dctx, [tent], (x, y) => [x / 4, y / 4], [32000, 0, 34000, 1000], 4, {edge: true}), 1);
  assert.deepStrictEqual(dash, [[], [3, 3]], 'its drawn edge, then its collision dotted');
  // the titles (map_paths.object_title, readable_id) and the walking surfaces (walk_levels, deck_height, under_deck,
  // ground_at) as map_paths gives them
  assert.deepStrictEqual(rows.map(C.objectTitle), fx.titles, 'each row\'s title as map_paths.object_title');
  for (const [id, words] of fx.readable) assert.strictEqual(C.readableId(id), words, 'the id as words: ' + id);
  const byRef = new Map(rows.map(o => [o.ref, o]));
  for (const [ref, x, y, z, levels, height, under, ground, fromZ] of fx.surface) {
    const o = byRef.get(ref), at = ref + ' at ' + [x, y, z].join(' ');
    assert.deepStrictEqual(C.walkLevels(o, x, y), levels, 'its levels: ' + at);
    assert.strictEqual(C.deckHeight(o, x, y), height, 'follow ground\'s height: ' + at);
    assert.strictEqual(C.deckHeight(o, x, y, z), fromZ, 'follow ground\'s height coming from Z: ' + at);
    assert.strictEqual(C.underDeck(o, x, y, z), under, 'under it: ' + at);
    assert.strictEqual(C.groundAt(o, x, y), ground, 'the land under it: ' + at);
  }
  const pier = C.deckAt(15000, 1000, rows);
  assert.strictEqual(pier.id, 'ex_t_pier_01');
  assert.deepStrictEqual(C.placePoint(15000, 1000, 0, 0, true, true, pier).g, [15000, 1000, 20],
    'follow ground takes the planks under the pier\'s roof, not its top');
  assert.deepStrictEqual(C.placePoint(15000, 1000, 0, 0, true, true, C.deckAt(15000, 1000, rows, 290), 290).g, [15000, 1000, 300],
    'coming from its roof: the roof');
  // the points of a save made before the map knew the decks, marked as map_paths.mark_decks marks them (the page's
  // settleGround): each keeps its own Z as drawn, its mark the deck and the Z of its walking surface there
  let prev;
  const marked = fx.settle.points.map(([x, y, z]) => {
    const near = C.deckNear(C.deckAt(x, y, rows, z, true), x, y, z, prev), deck = C.deckAt(x, y, rows, near, true);
    const w = deck ? C.deckHeight(deck, x, y, near) : z;               // a deck not read: none (unmeasured), no mark
    const out = [z, w, deck ? C.deckMark(deck, w) : null];
    prev = out[1];
    return out;
  });
  assert.deepStrictEqual(marked, fx.settle.want, 'the page marks a save on the decks as map_paths does, its points as drawn');
  assert.strictEqual(C.placePoint(15000, 1000, 0, 0, true, true, pier).deck, C.deckMark(pier, 20), 'a deck point carries its mark and its Z');
  assert.deepStrictEqual([C.deckZ(C.deckMark(pier, 20)), C.deckName(C.deckMark(pier, 20)), C.deckZ(C.deckMark(pier)), C.deckZ(null)],
    [20, C.deckMark(pier), null, null], 'the Z a mark carries');
  const walk = {followground: true, points: [{g: [15000, 1000, -150], zsrc: 'land', deck: C.deckMark(pier, 20)}, {g: [1000, 1000, 0], zsrc: 'land'}]};
  assert.deepStrictEqual(C.walkedPoints(walk), [[15000, 1000, 20], [1000, 1000, 0]], 'walked at the mark\'s Z');
  assert.deepStrictEqual(walk.points[0].g, [15000, 1000, -150], 'its own Z kept');
  assert.deepStrictEqual(C.walkedPoints(Object.assign({}, walk, {followground: false})), [[15000, 1000, -150], [1000, 1000, 0]], 'follow ground off: its own');
  // the mark carried through the file and the save, the point line as drawn
  const text = C.awpointText(Object.assign({name: 'w'}, walk));
  assert(text.includes('\n15000 1000 -150\n# deck: ' + C.deckMark(pier, 20) + '\n'), text);
  assert.deepStrictEqual(C.readSave(C.pathSave(Object.assign({kind: 'manual', name: 'w'}, walk), null, 'x')).points[0].deck, C.deckMark(pier, 20));
  assert.strictEqual(C.readSave(C.pathSave({kind: 'manual', name: 'w', followground: true,
    points: [{g: [1, 2, 3], zsrc: 'floor', deck: C.deckMark(pier, 20)}]}, null, 'x')).points[0].deck, null, 'never on a height the build gave');
  assert.strictEqual(C.deckAt(15000, 1000, rows.map(o => o === pier ? Object.assign({}, o, {solid: false}) : o)), null,
    'a piece without collision is no deck');
  assert.throws(() => C.cleanDeck('Dock ref 1 x'), /deck mark/);
  const canton = C.deckAt(19000, 1230, rows, 480);
  assert.strictEqual(canton.id, 'ex_vivec_c_t_01', 'a canton is walked on');
  assert.deepStrictEqual(C.placePoint(19000, 1230, -400, 0, true, true, canton, 480).g, [19000, 1230, 500], 'its walkway, coming from it');
  assert.deepStrictEqual(C.placePoint(19000, 1230, -400, 0, true, true, canton, 90).g, [19000, 1230, 100], 'its platform under it');
  // the lava pool: not drawn with the buildings, drawn by the Lava pools layer (its visible part solid, its outline
  // from mid zoom), its crossing said as map_paths says it; the lava rock ground as map_paths reads it
  const pool = rows.filter(o => o.kind === 'lava');
  assert.deepStrictEqual(pool.map(o => o.id), ['in_t_lava_01']);
  ops.length = 0;
  assert.strictEqual(C.drawObjects(ctx, pool, to, [0, 0, 30000, 30000], 1), 0, 'a pool is not a building');
  const rects = [], rims = [];
  ctx.fillRect = (x, y, w, hh) => rects.push([x, y, w, hh]);
  ctx.strokeRect = (x, y, w, hh) => rims.push([x, y, w, hh, ctx.strokeStyle]);
  ctx.save = () => ops.push(['save']); ctx.restore = () => ops.push(['restore']);
  assert.strictEqual(C.drawLava(ctx, rows, to, [0, 0, 30000, 30000], 1, true), 1, 'only the pool is drawn as lava');
  assert.strictEqual(rects.length, pool[0].lava.visible.length, 'each visible part');
  // the bright rim: around every visible part at least 4 pixels each way, in the rim colour, on the part itself
  const big = rects.filter(r => r[2] >= 4 && r[3] >= 4);
  assert.deepStrictEqual(rims.map(r => r.slice(0, 4)), big, 'a rim around each part big enough to show one');
  assert(rims.every(r => r[4] === C.LAVA_STYLE.rim), 'the rim in the rim colour');
  const r0 = pool[0].lava.visible[0];
  assert.deepStrictEqual(rects[0], [(r0[0] - 500) / 4, (2000 - r0[3]) / 4, (r0[2] - r0[0]) / 4, (r0[3] - r0[1]) / 4]);
  assert(ops.some(o => o[0] === 'stroke' && o[1] === C.LAVA_STYLE.edge), 'its outline in the light edge');
  assert.strictEqual(C.drawLava(ctx, rows, to, [0, 0, 2000, 2000], 1, true), 0, 'off the screen: not drawn');
  assert.strictEqual(C.crossingText(fx.hits['across the lava pool'][0]), 'leg 1-2 crosses lava: in_t_lava_01 (ref 119)');
  const rock = fx.rock, ground = C.lavaGround(rock.cells, rock.squares, rock.textures);
  assert.deepStrictEqual([...ground.cells.keys()], ['0,0']);
  for (const [name, points] of Object.entries(rock.paths)) {
    assert.deepStrictEqual(C.lavaGroundLegs(points, ground), rock.legs[name], 'the lava rock legs agree: ' + name);
    assert.strictEqual(C.lavaGroundText(C.lavaGroundLegs(points, ground)), rock.texts[name], 'and their line: ' + name);
  }
  assert.deepStrictEqual(C.lavaGroundLegs(rock.paths['over the lava rock'], null), []);
  for (const [name, is] of rock.names) assert.strictEqual(C.isLavaTexture(name), is, 'a lava texture as tools/lava.py says: ' + name);
  // the still (tools/game_map.py) draws in the page's colours: its legend in the page's order, its objects by kind
  const hex = rgb => '#' + rgb.map(v => v.toString(16).padStart(2, '0')).join('');
  assert.deepStrictEqual(fx.legend.map(([label, rgb]) => [label, hex(rgb)]),
    Object.keys(C.LEGEND).map(k => [C.LEGEND_TEXT[k], C.LEGEND[k]]), 'the still\'s legend is the page\'s');
  assert.deepStrictEqual(Object.fromEntries(Object.entries(fx.style).map(([k, [f, e]]) => [k, [hex(f), hex(e)]])),
    Object.fromEntries(Object.entries(C.OBJ_STYLE).filter(([k]) => k in fx.style)), 'the still\'s objects are the page\'s');
  assert.deepStrictEqual(Object.keys(fx.style).sort(), Object.keys(C.OBJ_STYLE).filter(k => k !== 'flora').sort());
  const h = fx.hits['through the house'][0];
  assert.strictEqual(C.crossingText(h), 'leg 1-2 runs into ex_t_house_01 (ref 101)');
}
// ---- the place index of the save form (map_paths.PlaceIndex): the same rows, keys, distances, matches, checks, titles
// and lines; the typed tail of a note (the page's own) ----
if (fixture.places) {
  const P = fixture.places, J = o => JSON.parse(JSON.stringify(o));
  assert.deepStrictEqual(J(C.placeIndexRows(P.value)), P.rows, 'placeIndexRows reads the rows as map_paths.place_index_rows');
  assert.throws(() => C.placeIndexRows({format: 'other'}));
  assert.deepStrictEqual(J(C.placesFromMarkers(P.markers)), P.from_markers, 'placesFromMarkers as map_paths.places_from_markers');
  assert.deepStrictEqual(C.placesFromMarkers(null), []);
  for (const [t, k] of P.keys) assert.strictEqual(C.placeKey(t), k, 'the key of ' + t);
  for (const [a, b, m, d] of P.distances) assert.strictEqual(C.editDistance(a, b, m), d, 'the distance of ' + a + ' and ' + b);
  const index = C.placeIndex(C.placeIndexRows(P.value));
  for (const [t, want] of P.matches) assert.deepStrictEqual(J(index.matches(t)), want, 'the matches of ' + JSON.stringify(t));
  for (const [t, want] of P.checks) assert.deepStrictEqual(J(index.check(t)), want, 'the check of ' + JSON.stringify(t));
  for (const [t, want] of P.titles) assert.deepStrictEqual(J(index.title(t)), want, 'the title ' + JSON.stringify(t));
  for (const [args, want] of P.lines) assert.deepStrictEqual(index.lines(...args), want, 'the lines of ' + JSON.stringify(args));
  // a note's last words before the caret: the longest run a place begins, never from to, from or via; a blank typed
  // last, or no place: nothing
  const tail = (text, caret) => { const got = index.tail(text, caret); return got && [got.start, got.end, got.typed, got.matches[0].name]; };
  assert.deepStrictEqual(tail('walk on to Molag'), [11, 16, 'Molag', 'Molag Mar']);
  assert.deepStrictEqual(tail('first line\nthen past Uvirith\'s gr'), [21, 33, 'Uvirith\'s gr', 'Uvirith\'s Grave']);
  assert.deepStrictEqual(tail('the camp at Erabenimsum'), [12, 23, 'Erabenimsum', 'Erabenimsun Camp'], 'a near spelling from a capital');
  assert.deepStrictEqual(tail('across DDagon Fel'), [7, 17, 'DDagon Fel', 'Dagon Fel'], 'a doubled capital');
  assert.strictEqual(tail('to Molag '), null, 'a blank typed last');
  assert.strictEqual(tail('nothing here'), null);
  assert.deepStrictEqual(tail('Molag Mar, then Tel Vos', 9), [0, 9, 'Molag Mar', 'Molag Mar'], 'at the caret, not the end');
  assert.deepStrictEqual(C.cleanEnd('  Molag   Mar '), 'Molag Mar');
  assert.strictEqual(C.cleanEnd('   '), null);
  assert.strictEqual(C.cleanEnd(null), null);
  assert.strictEqual(C.cleanEnd('x'.repeat(70)).length, 64);
  // a typed from and to are kept with the path (its save and the browser's copy), and only when typed
  const doc = C.pathSave({name: 'p', points: [{g: [0, 0, 0]}], from: ' Molag Mar ', to: ''}, null, 'now');
  assert.deepStrictEqual([doc.from, 'to' in doc], ['Molag Mar', false]);
  assert.deepStrictEqual([C.readSave(doc).from, 'to' in C.readSave(doc)], ['Molag Mar', false]);
  assert(!('from' in C.pathSave({name: 'p', points: [{g: [0, 0, 0]}]}, null, 'now')));
}
// ---- the served map under an open page (map.html checkServedMap): another id is a change, the same id, no server,
// no map served or a folder map is none ----
assert.deepStrictEqual(C.servedMapChange('bbdf79c7a05e9263', {ok: true, map: 'caa8ebcbabd85142'}), {from: 'bbdf79c7a05e9263', to: 'caa8ebcbabd85142'});
assert.strictEqual(C.servedMapChange('caa8ebcbabd85142', {ok: true, map: 'caa8ebcbabd85142'}), null, 'the same map');
assert.strictEqual(C.servedMapChange('caa8ebcbabd85142', null), null, 'no Toolkit server');
assert.strictEqual(C.servedMapChange('caa8ebcbabd85142', {ok: true, map: null}), null, 'the server serves no map');
assert.strictEqual(C.servedMapChange('caa8ebcbabd85142', {ok: true}), null);
assert.strictEqual(C.servedMapChange(null, {ok: true, map: 'caa8ebcbabd85142'}), null, 'no map open yet');
assert.strictEqual(C.servedMapChange('caa8ebcbabd85142', {ok: true, map: ''}), null);
// the open paths a reload must not lose (map.html keepOpenNow / restoreOpen over C.draftStore)
{
  const mem = new Map(), store = {getItem: k => (mem.has(k) ? mem.get(k) : null), setItem: (k, v) => mem.set(k, String(v)),
    removeItem: k => mem.delete(k)};
  const drawn = {name: 'path_1', title: null, colour: '#4da3ff', kind: 'manual', find: null, followground: true,
    points: [{g: [100, 200, 50], zsrc: 'land', notes: ['by the dock']}, {g: [400, 250, 3], zsrc: 'water', notes: []}]};
  const empty = {name: 'path_2', title: null, colour: '#4da3ff', kind: 'manual', find: null, followground: true, points: []};
  const d = C.draftStore(store);
  assert.strictEqual(d.load(), null, 'nothing kept yet');
  assert(d.keep([drawn, empty], '2026-12-26 03:00:00 UTC'));
  const got = d.load();
  assert.strictEqual(got.at, '2026-12-26 03:00:00 UTC');
  assert.deepStrictEqual(got.paths.map(p => [p.name, p.points.map(q => q.g), p.points[0].notes]),
    [['path_1', [[100, 200, 50], [400, 250, 3]], ['by the dock']]], 'the drawn path comes back, the empty one is not kept');
  assert.strictEqual(C.pathSig(got.paths[0]), C.pathSig(drawn), 'it comes back as it was');
  // the page's unsaved: its text differs from the text last saved (a map by name, never on the path)
  const savedTexts = new Map([['path_1', C.pathSig(drawn)]]), unsaved = p => C.pathSig(p) !== savedTexts.get(p.name);
  assert(d.keep([drawn], 'later', unsaved));                              // saved: no longer kept
  assert.strictEqual(d.load(), null);
  assert(!mem.has(C.DRAFT_KEY), 'nothing kept: the entry is gone');
  assert(!('savedSig' in drawn), 'nothing about saving is put on the path');
  drawn.points.push({g: [500, 300, 9], zsrc: 'land', notes: []});         // changed after the save: kept again
  d.keep([drawn], 'later still', unsaved);
  assert.strictEqual(d.load().paths[0].points.length, 3);
  mem.set(C.DRAFT_KEY, '{not json');
  assert.strictEqual(d.load(), null, 'a damaged entry is nothing');
  mem.set(C.DRAFT_KEY, JSON.stringify({format: C.DRAFT_KEY, at: 'x', paths: [{format: 'other'}, C.pathSave(drawn, null, '')]}));
  assert.strictEqual(d.load().paths.length, 1, 'a damaged path is dropped, the rest come back');
  const refusing = {getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('full'); }, removeItem: () => { throw new Error('blocked'); }};
  assert.strictEqual(C.draftStore(refusing).keep([drawn], 'x'), false, 'a store that refuses says so');
  assert.strictEqual(C.draftStore(refusing).load(), null);
  assert.strictEqual(C.draftStore(null).keep([drawn], 'x'), false);
}
// ---- a saved route's newest walk (/map-paths/list.json check.walk, route_checks.walk_mark): a failed one red dashes
// over its own colour and a red X where it stopped, its tip waypoint n of m, why, the place, the run and its date; a
// passed one a green check where it ended; a route not walked nothing at all, drawn as before ----
{
  const w = fixture.walks, to = (x, y) => [x / 100, -y / 100];
  const failed = C.walkMark(w.failed, 'r005 Seyda Neen to Moonmoth'), passed = C.walkMark(w.passed), helped = C.walkMark(w.intervened);
  assert.deepStrictEqual([failed.result, failed.colour, failed.at, failed.point, failed.of, failed.dashes, failed.dim],
    ['failed', C.LEGEND.failed, [2001, -45959, 13], 64, 138, true, false]);
  for (const words of ['r005 Seyda Neen to Moonmoth: the walk in the game FAILED at waypoint 64 of 138',
    'why: the walker looked for a way on to waypoint 64 of 138 (at -2275 -56401 850) in a square around where it stood, ' +
    'and found none: nothing it can walk (or swim) joins the two', 'stopped at global 2001 -45959 13',
    'place: map vf0930, Exterior, cell 0,-6 (Ascadian Isles Region), local 1524 1822 3', 'run r005, 2026-12-26 12:23 UTC, build v0.0.77-dev2 67e0a78'])
    assert(failed.tip.includes(words), words + '\n' + failed.tip);
  assert.strictEqual(failed.tag, 'walk FAILED at waypoint 64 of 138');
  // the why in plain words: the lattice stop said as the walker's search, its square's size when the record has it;
  // any other why passed on as the walk wrote it
  const lattice = 'blocked: point 1 2 3 (waypoint 5 of 9) no way to point 1 2 3 (waypoint 5 of 9) within the local route\'s lattices';
  assert.strictEqual(C.walkWhyText(lattice + ' (4000 apart, 6000 units a side)'), 'the walker looked for a way on to waypoint 5 ' +
    'of 9 (at 1 2 3) in a square 6000 units a side around where it stood, and found none: nothing it can walk (or swim) joins the two');
  assert.strictEqual(C.walkWhyText(lattice), 'the walker looked for a way on to waypoint 5 of 9 (at 1 2 3) in a square around ' +
    'where it stood, and found none: nothing it can walk (or swim) joins the two');
  assert.strictEqual(C.walkWhyText('blocked: point 1 2 3 (an actor in the way: Dagoth Ur)'), 'blocked: point 1 2 3 (an actor in the way: Dagoth Ur)');
  assert.deepStrictEqual([passed.result, passed.colour, passed.dashes, passed.point, passed.at], ['passed', C.LEGEND.verified, false, null, [-174316, 142534, 952]]);
  assert(passed.tip.startsWith('walked in the game to its end (80 waypoints)\nended at global -174316 142534 952'), passed.tip);
  assert.deepStrictEqual([helped.result, helped.dashes, helped.colour], ['intervened', false, C.WALK_COLOUR.intervened]);
  assert(helped.tip.includes('what stood in: the session step "dbg tp 1 2 3" ran during the walk (teleport)'), helped.tip);
  // walked with the declared debug help (route_checks.walk_mark help): a green check, the path verified, never the
  // play, said in its tip and its tag; a walk without it says nothing of help
  const assisted = C.walkMark(w.assisted, 'r010 Balmora to Ghostgate');
  assert.deepStrictEqual([assisted.result, assisted.colour, assisted.help, assisted.tag],
    ['passed', C.LEGEND.verified, 'god mode, every attribute and skill 100, fightallhostiles on, smite on', 'walked with debug help']);
  assert(assisted.tip.startsWith('r010 Balmora to Ghostgate: walked in the game to its end (120 waypoints) with debug help: ' +
    'the path verified, never the play\ndebug help: god mode, every attribute and skill 100, fightallhostiles on, smite on\n'), assisted.tip);
  assert(!assisted.tip.includes('what stood in'), assisted.tip);
  assert.deepStrictEqual([passed.tag, passed.help, failed.help], ['walked to its end', null, null]);
  assert(!passed.tip.includes('debug help'), passed.tip);
  for (const none of [null, undefined, {}, {result: 'walked'}, 'failed']) assert.strictEqual(C.walkMark(none), null, 'not walked: no mark');
  const rec = () => {
    const ops = [], ctx = {dash: [], globalAlpha: 1, save: () => ops.push(['save']), restore: () => ops.push(['restore']), beginPath: () => ops.push(['begin']),
      moveTo: (x, y) => ops.push(['move', x, y]), lineTo: (x, y) => ops.push(['line', x, y]), arc: (x, y, r) => ops.push(['arc', x, y, r]),
      setLineDash: d => { ctx.dash = d; }, stroke: () => ops.push(['stroke', ctx.strokeStyle, ctx.lineWidth, ctx.dash.length ? 'dashed' : 'solid', ctx.globalAlpha]),
      strokeText: (s, x, y) => ops.push(['edge text', s, x, y]), fillText: (s, x, y) => ops.push(['text', s, x, y, ctx.fillStyle])};
    return {ops, ctx};
  };
  const line = [[0, 0, 0], [1000, 0, 0], [2000, 1000, 0]], [x, y] = to(2001, -45959);
  let r = rec(), hit = C.drawWalk(r.ctx, failed, line, to, 2.5);
  const red = r.ops.findIndex(o => o[0] === 'stroke' && o[1] === C.LEGEND.failed && o[3] === 'dashed');
  assert(red > 0 && r.ops[red][2] === 2.5, 'red dashes over the route, as wide as its line');
  assert.deepStrictEqual(r.ops.slice(red - 3, red), [['move', 0, -0], ['line', 10, -0], ['line', 20, -10]], 'along its own points');
  assert(r.ops.some(o => o[0] === 'move' && o[1] === x - 7 && o[2] === y - 7) && r.ops.some(o => o[0] === 'line' && o[1] === x + 7 && o[2] === y + 7), 'the X where it stopped');
  assert.deepStrictEqual(r.ops.filter(o => o[0] === 'stroke').slice(-1)[0], ['stroke', C.LEGEND.failed, 3, 'solid', 1], 'a solid red X');
  assert.deepStrictEqual(hit, {x, y, r: 10}, 'its tip at the X');
  // the waypoint it did not reach (64, at its target -2275 -56401): joined to the X by red dashes, ringed, numbered
  const [tx, ty] = to(-2275, -56401);
  assert.deepStrictEqual(r.ops.filter(o => o[0] === 'arc'), [['arc', tx, ty, 9]], 'one ring, on the waypoint it did not reach');
  const join = r.ops.findIndex((o, i) => o[0] === 'move' && o[1] === x && o[2] === y && r.ops[i + 1][0] === 'line' &&
    r.ops[i + 1][1] === tx && r.ops[i + 1][2] === ty && r.ops[i + 2][0] === 'stroke' && r.ops[i + 2][1] === C.LEGEND.failed);
  assert(join > 0 && r.ops[join + 2][3] === 'dashed', 'red dashes from the X to that waypoint');
  assert.deepStrictEqual(r.ops.filter(o => o[0] === 'text'), [['text', '64', tx + 12, ty - 10, C.LEGEND.failed]], 'its number beside the ring');
  r = rec(); C.drawWalk(r.ctx, Object.assign({}, failed, {point: 2}), line, to, 2.5, {line: true});
  assert(r.ops.some(o => o[0] === 'arc' && o[1] === 10 && o[2] === -0), 'the waypoint it did not reach ringed');
  assert(!r.ops.some(o => o[0] === 'move' && o[1] === x - 7), 'the line part alone: no X');
  r = rec(); C.drawWalk(r.ctx, failed, line, to, 2.5, {end: true});
  assert(!r.ops.some(o => o[0] === 'move' && o[1] === 0 && o[2] === -0), 'the end part alone: no dashes along the route');
  assert(r.ops.some(o => o[0] === 'arc' && o[1] === tx && o[2] === ty), 'the end part alone: the X and its missed waypoint');
  r = rec(); hit = C.drawWalk(r.ctx, passed, line, to, 2.5);
  const strokes = r.ops.filter(o => o[0] === 'stroke');
  assert(!strokes.some(o => o[1] === C.LEGEND.failed), 'a passed walk: no red');
  assert(!strokes.some(o => o[3] === 'dashed'), 'a passed walk: no dashes');
  assert.deepStrictEqual(strokes.slice(-1)[0], ['stroke', C.LEGEND.verified, 3, 'solid', 1], 'a green check');
  assert.deepStrictEqual(hit, {x: to(-174316, 142534)[0], y: to(-174316, 142534)[1], r: 10});
  r = rec(); hit = C.drawWalk(r.ctx, Object.assign({}, passed, {at: null}), line, to, 2.5);
  assert.deepStrictEqual(hit, {x: 20, y: -10, r: 10}, 'a passed walk without its place: the check at the route\'s end');
  r = rec();
  assert.strictEqual(C.drawWalk(r.ctx, C.walkMark(null), line, to, 2.5), null);
  assert.deepStrictEqual(r.ops, [], 'a route not walked: nothing drawn');
  const old = C.walkMark(Object.assign({}, w.failed, {changed: true}));
  assert.deepStrictEqual([old.dashes, old.dim], [false, true]);
  assert(old.tip.includes('changed since this walk'));
  r = rec(); C.drawWalk(r.ctx, old, line, to, 2.5);
  assert(r.ops.filter(o => o[0] === 'stroke').every(o => o[3] === 'solid' && o[4] === 0.45), 'a walk of an earlier file: dimmed, no dashes');
  assert(!r.ops.some(o => o[0] === 'arc' || o[0] === 'text'), 'nor the old file\'s missed waypoint ringed or numbered');
}

// ---- the walker beside Plan: which walkers a choice asks for, and each answer as a line of the Planned layer ----
{
  assert.deepStrictEqual(C.WALKERS, ['v2', 'v1'], 'tools/walk_route.py WALKERS, the default first');
  assert.deepStrictEqual([C.planWalkers('v2'), C.planWalkers('v1'), C.planWalkers('both'), C.planWalkers(''), C.planWalkers('v3')],
    [['v2'], ['v1'], ['v2', 'v1'], ['v2'], ['v2']]);
  assert.strictEqual(C.PLANNED_COLOURS.v2, C.LEGEND.planned, 'v2 in the legend\'s planned colour');
  assert.notStrictEqual(C.PLANNED_COLOURS.v1, C.PLANNED_COLOURS.v2);
  assert.notDeepStrictEqual(C.PLANNED_DASH.v1, C.PLANNED_DASH.v2);
  const m = (length, room) => ({length, cost: length * 1.5, room_min: room, room_mean: room + 20, under_32: 0, under_64: 0, unknown: 0, rise: 0, fall: 0});
  const v2 = C.planLine({ok: true, walker: 'v2', seconds: 4.2, legs: [
    {i: 0, ok: true, points: [[0, 0, 10.4], [300, 80, 12], [600, 0, 11]], measure: m(640.4, 52.6)},
    {i: 1, ok: true, points: [[600, 0, 11], [900, 0, 13]], measure: m(300, 71)}]}, 'v2');
  assert.deepStrictEqual(v2, {walker: 'v2', points: [[0, 0, 10], [300, 80, 12], [600, 0, 11], [900, 0, 13]], ok: true,
    length: 940, room: 53, stops: [], seconds: 4.2}, 'the legs\' ways joined, their lengths added, the least room');
  assert.strictEqual(C.planText(v2), 'walker v2: 940 units, least room 53, every stretch has a way');
  const v1 = C.planLine({ok: false, legs: [
    {i: 0, ok: true, points: [[0, 0, 10], [600, 0, 11]], measure: m(600, 18)},
    {i: 1, ok: false, why: 'no way within the lattice', points: []}]}, 'v1');
  assert.deepStrictEqual([v1.walker, v1.ok, v1.length, v1.room, v1.stops], [
    'v1', false, 600, 18, [{leg: 2, why: 'no way within the lattice'}]], 'an answer without its walker: the one asked');
  assert.strictEqual(C.planText(v1), 'walker v1: 600 units, least room 18, 1 stretch without a way: 2 no way within the lattice');
  const none = C.planLine({ok: false, legs: [{i: 0, ok: false, why: 'no floor at the start', points: []}]}, 'v2');
  assert.deepStrictEqual([none.points, none.length, none.room], [[], null, null], 'nothing found: nothing measured');
  assert.strictEqual(C.planText(none), 'walker v2: no length measured, 1 stretch without a way: 1 no floor at the start');
  // a first leg with no way: the next leg's way starts the line with its own first point
  assert.deepStrictEqual(C.planLine({ok: false, legs: [{i: 0, ok: false, points: []}, {i: 1, ok: true, points: [[5, 5, 0], [9, 9, 0]]}]}, 'v2').points,
    [[5, 5, 0], [9, 9, 0]]);
}

// ---- the validation overlay: the rows read as tools/map_serve.py overlay_rows reads them, drawn as given ----
{
  const ov = fixture.overlay, got = C.overlayRows(ov.given);
  assert.deepStrictEqual(got.rows, ov.rows, 'the overlay rows the page draws are the server\'s');
  assert.deepStrictEqual(got.dropped, ov.dropped, 'the rows it leaves out, and why, the server\'s');
  assert.deepStrictEqual(C.OVERLAY_STATUSES, ov.statuses, 'the same statuses');
  assert.deepStrictEqual(C.overlayRows(null), {rows: [], dropped: []});
  const by = Object.fromEntries(got.rows.map(r => [r.id, r]));
  const route = C.overlayStyle(by.r002, false), picked = C.overlayStyle(by.r002, true);
  assert.deepStrictEqual([route.colour, route.width, route.alpha, route.dash, route.candidate],
    [C.OVERLAY_STATUS.drawn.colour, 8, 0.35, [], false], 'a saved route: a translucent band of its status\'s colour');
  assert.deepStrictEqual([picked.colour, picked.width], [C.OVERLAY_SELECTED, 10], 'selected: white');
  const st = id => C.overlayStyle(by[id], false);
  assert.deepStrictEqual([st('j1:r002>r003').colour, st('j1:r002>r003').dash, st('j1:r002>r003').candidate],
    [C.OVERLAY_STATUS.alternate.colour, [2, 4], true], 'not checked yet: a candidate, short dashes');
  assert.deepStrictEqual([st('g1:r002>r003').colour, st('g1:r002>r003').dash, st('g1:r002>r003').candidate],
    [C.OVERLAY_STATUS['awaiting a walk'].colour, [9, 4], true], 'checked offline: a candidate, long dashes');
  assert.deepStrictEqual([st('j2:r002>r004').colour, st('j2:r002>r004').dash, st('j2:r002>r004').candidate],
    [C.OVERLAY_STATUS.failed.colour, [], false], 'failed offline: solid red');
  assert.deepStrictEqual([st('j1:r003>r002:0').colour, st('j1:r003>r002:0').dash], [C.OVERLAY_STATUS.generated.colour, []]);
  assert.deepStrictEqual([st('j3:r005>r006').dash, st('j3:r005>r006').candidate], [[2, 4], true], 'a verdict the page does not know: a candidate');
  assert.deepStrictEqual(Object.values(C.OVERLAY_STATUS).map(s => s.colour), ['#34c759', '#0a84ff', '#30d5e8', '#ffd60a', '#ff453a']);
  assert.strictEqual(C.OVERLAY_SELECTED, '#ffffff');
  assert.strictEqual(C.overlayText(by['g1:r002>r003']), 'Validation: awaiting a walk in the game (awaiting a walk)\ngap g1:r002>r003\n' +
    'verdict offline-checked: checked offline: a candidate until it is walked in the game\nin the walk queue as r001\n3 points, from 700 260 40 to 1000 500 50');
  assert.strictEqual(C.overlayText(by.r002), 'Validation: human-drawn route (drawn)\nroute r002\n3 points, from 100 200 30 to 700 260 40');
  assert(C.overlayText(by['j3:r005>r006']).includes('verdict walked twice: as the route network gives it'));
  // drawn: the routes' bands first, then the joins, the selected last; a hit for each of their points on the screen
  const calls = [], ctx = {save() {}, restore() {}, beginPath() {}, moveTo() {}, lineTo() {}, setLineDash(d) { this.dash = d; },
    stroke() { calls.push([this.strokeStyle, this.lineWidth, this.globalAlpha, this.dash.slice()]); }};
  const hits = C.drawOverlay(ctx, got.rows, (x, y) => [x / 2, y / 2], 'g1:r002>r003', 400, 200);
  assert.deepStrictEqual(calls.map(c => c[0]), [C.OVERLAY_STATUS.drawn.colour, C.OVERLAY_STATUS.alternate.colour,
    C.OVERLAY_STATUS.generated.colour, C.OVERLAY_STATUS.failed.colour, C.OVERLAY_STATUS.alternate.colour, C.OVERLAY_SELECTED]);
  assert.deepStrictEqual(calls[calls.length - 1], [C.OVERLAY_SELECTED, 4.5, 0.95, [9, 4]], 'the selected join: white, wider, still dashed');
  assert(hits.every(h => h.r === 5 && h.x >= -20 && h.x <= 420 && h.y >= -20 && h.y <= 220), 'hits on the screen only');
  assert.strictEqual(hits.filter(h => h.row.id === 'r002').length, 3);
  assert.strictEqual(hits.filter(h => h.row.id === 'g1:r002>r003').length, 1, 'its points at 900 300 and 1000 500 lie off the screen');
}
console.log('map ok');
