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
  for (const k of ['title', 'name', 'colour', 'note', 'points', 'notes', 'nodes', 'point_comments', 'find', 'followground', 'head', 'uses'])
    assert.deepStrictEqual(got[k], c.parsed[k], c.path.name + ': ' + k);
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
  const deck = C.deckAt(5000, 5000, rows);
  assert.strictEqual(deck.id, 'ex_t_bridge_02');
  assert.strictEqual(C.deckAt(1000, 1000, rows), null, 'a house is no deck');
  const onDeck = C.placePoint(5000, 5000, 0, 0, true, true, deck), offDeck = C.placePoint(5000, 5000, 0, 0, false, true, deck);
  assert.deepStrictEqual([onDeck.g, onDeck.zsrc], [[5000, 5000, 320], 'world'], 'follow ground takes the deck, its height from the world');
  assert.strictEqual(offDeck.zsrc, 'own', 'follow ground off: its own height');
  for (const [name, points] of Object.entries(fx.paths))
    assert.deepStrictEqual(C.crossings(points, rows), fx.hits[name], 'the crossing check agrees: ' + name);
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
console.log('map ok');
