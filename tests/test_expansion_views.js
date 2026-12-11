// SPDX-License-Identifier: GPL-3.0-only
// Run by tests/test_cell_progress.py with node: the expansion views of the World map (amiwind-toolkit/expansion-views.js).
// Synthetic cells and rooms only. Argument: toolkit folder.
const assert = require('assert'), path = require('path');
const V = require(path.resolve(process.argv[2], 'expansion-views.js'));

const cell = (x, y, island, state, extra) => ({x, y, island, land: true, chim: Object.assign({state, bucket: 'not_started', converted: false}, extra || {})});
const room = (id, island, state, master, extra) => Object.assign({id, name: id, island, state, master: master || 'Morrowind.esm', reasons: [], batch: null}, extra || {});
const cells = {};
const put = c => { cells[c.x + ',' + c.y] = c; };
put(cell(0, 0, 1, 'complete'));
put(cell(1, 0, 1, 'audits_passed'));
put(cell(2, 0, 1, 'not_in_build', {bucket: 'audits_passed', converted: true}));
put(cell(3, 0, 1, 'not_started'));
put(Object.assign(cell(4, 0, 1, 'sea_in_game'), {land: false, chim: {state: 'sea_in_game', bucket: 'empty_sea'}}));
put(Object.assign(cell(5, 0, 1, 'ocean'), {land: false, chim: {state: 'ocean', bucket: 'ocean'}}));
put(Object.assign(cell(6, 0, 1, 'settled'), {land: false, chim: {state: 'settled', bucket: 'not_started'}}));
put(cell(-23, 20, 2, 'solstheim', {converted: true}));            // the first Solstheim test frame: converted, not in the build
put(cell(-22, 20, 2, 'solstheim'));
put(cell(-21, 20, 2, 'solstheim'));
const doc = {headline: {islands: [{island: 1, name: 'Vvardenfell'}, {island: 2, name: 'Solstheim'}]}, cells,
  interior_rooms: {rooms: [
    room('Balmora, Inn', 'Vvardenfell', 'on_chim_rooms'),
    room('Balmora, Shop', 'Vvardenfell', 'not_started'),
    room('Mournhold, Great Bazaar', 'Mournhold', 'not_started', 'Tribunal.esm', {reasons: ['behaves_exterior']}),
    room('Mournhold, Temple Courtyard', 'Mournhold', 'converted', 'Tribunal.esm', {reasons: ['behaves_exterior']}),
    room('Mournhold, Temple', 'Mournhold', 'not_started', 'Tribunal.esm'),
    room('Mournhold, Hall', 'Mournhold', 'room_map', 'Tribunal.esm'),
    room('Old Mournhold, Test', 'none', 'test_cell', 'Tribunal.esm'),
    room('Raven Rock, Bar', 'Solstheim', 'not_started', 'Bloodmoon.esm')]}};

// cells: settled squares and the open ocean are not counted; sea in the game is done; a converted Solstheim cell is partial
const ext = V.exteriorCounts(doc);
assert.deepStrictEqual(ext.islands.map(i => [i.name, i.done, i.partial, i.missing, i.total]), [['Vvardenfell', 3, 1, 1, 5], ['Solstheim', 0, 1, 2, 3]]);
assert.deepStrictEqual([ext.total.done, ext.total.partial, ext.total.missing, ext.total.total], [3, 2, 3, 8]);
assert.strictEqual(ext.islands[0].rate, 60);

// rooms: in the game = done, converted = partial, the rest = missing; a room no door leads to (the test cell) is a room
// to build, never set aside (ROOMS-SET-ASIDE-NOT-BUILT-67)
const mr = V.mournholdRooms(doc);
assert.strictEqual(mr.length, 5);
const rc = V.roomCounts(mr);
assert.deepStrictEqual([rc.done, rc.partial, rc.missing, rc.total, rc.set_aside], [1, 1, 3, 5, 0]);
assert.deepStrictEqual(mr.filter(V.isDistrict).map(r => r.name).sort(), ['Mournhold, Great Bazaar', 'Mournhold, Temple Courtyard']);
// a district built as open terrain (state district) is a district tile drawn as in the game
const built = room('Mournhold, Godsreach', 'Mournhold', 'district', 'Tribunal.esm');
assert.ok(V.isDistrict(built));
assert.strictEqual(V.roomClass(built), 'done');
assert.strictEqual(V.roomClass(room('Sotha Sil,', 'Mournhold', 'teleport_only', 'Tribunal.esm')), 'missing');

// views: the map view is named after the islands the data holds; Mournhold is offered when Tribunal rooms are there
let v = V.views(doc);
// TOOLKIT-COMPLETION-GOTY-73: the whole Game of the Year edition first (chosen when nothing else was), then the three games
assert.deepStrictEqual(v.map(x => x.id), ['goty', 'vvardenfell', 'solstheim', 'mournhold']);
assert.deepStrictEqual(v.map(x => x.label), ['Full Morrowind GOTY Edition', 'Vvardenfell', 'Solstheim', 'Mournhold']);
assert.strictEqual(v[0].note, 'the whole Game of the Year edition: Morrowind with the Tribunal and Bloodmoon expansions');
assert.strictEqual(v[1].text, 'done 3 · partial 1 · missing 1 of 5 cells');      // Vvardenfell's cells only
assert.ok(v[2].text.startsWith('done 0 · partial 1 · missing 2 of 3 cells · rooms: done 0 · partial 0 · missing 1 of 1'), v[2].text);
assert.ok(v[3].text.includes('of 5 rooms') && !v[3].text.includes('set aside'), v[3].text);
// its figures are the sums of the three games' cells and rooms (each room counted for the game of its master)
{
  const games = V.completion(doc), sum = (part, k) => games.reduce((n, g) => n + g[part][k], 0), g = v[0];
  for (const part of ['cells', 'rooms']) for (const k of ['done', 'partial', 'missing', 'total'])
    assert.strictEqual(g[part][k], sum(part, k), 'GOTY ' + part + ' ' + k + ' = the sum of the three games');
  for (const k of ['done', 'partial', 'missing', 'total']) assert.strictEqual(g.counts[k], games.reduce((n, x) => n + x[k], 0), 'GOTY ' + k);
  assert.deepStrictEqual([g.cells.done, g.cells.partial, g.cells.missing, g.cells.total], [3, 2, 3, 8]);
  assert.deepStrictEqual([g.rooms.done, g.rooms.partial, g.rooms.missing, g.rooms.total], [2, 1, 5, 8]);
  assert.strictEqual(g.text, 'cells: done 3 · partial 2 · missing 3 of 8 · rooms: done 2 · partial 1 · missing 5 of 8');
  assert.deepStrictEqual(V.gotyCounts(doc).counts.total, 16);
  // its pane is the whole map: every island's cells
  assert.ok(V.inPane(cells['0,0'], 'goty') && V.inPane(cells['-23,20'], 'goty'));
  assert.deepStrictEqual(V.paneBounds(doc, 'goty'), [-23, 0, 6, 20]);
}
assert.strictEqual(V.pick(v, 'mournhold'), 'mournhold');
assert.strictEqual(V.pick(v, 'gone'), 'goty');
assert.strictEqual(V.pick(v, null), 'goty');
// each map pane frames and draws its own island
assert.deepStrictEqual(V.paneBounds(doc, 'vvardenfell'), [0, 0, 6, 0]);
assert.deepStrictEqual(V.paneBounds(doc, 'solstheim'), [-23, 20, -21, 20]);
assert.strictEqual(V.paneBounds(doc, 'mournhold'), null);
assert.ok(V.inPane(cells['0,0'], 'vvardenfell') && !V.inPane(cells['0,0'], 'solstheim') && V.inPane(cells['-23,20'], 'solstheim') && !V.inPane(cells['-23,20'], 'vvardenfell'));
assert.deepStrictEqual(V.bloodmoonRooms(doc).map(r => r.name), ['Raven Rock, Bar']);
assert.strictEqual(V.pick([], 'world'), null);

// a build without the expansions: no Solstheim cells, no Tribunal rooms: one view, no expansion rate
const plain = {headline: {islands: [{island: 1, name: 'Vvardenfell'}]}, cells: {'0,0': cells['0,0'], '3,0': cells['3,0']},
  interior_rooms: {rooms: [room('Balmora, Inn', 'Vvardenfell', 'on_chim_rooms')]}};
v = V.views(plain);
assert.deepStrictEqual(v.map(x => [x.id, x.label]), [['vvardenfell', 'Vvardenfell']]);
assert.deepStrictEqual(V.completion(plain).map(r => [r.id, r.present]), [['base', true], ['bloodmoon', false], ['tribunal', false]]);
assert.deepStrictEqual(V.views({cells: {}}), []);
assert.deepStrictEqual(V.views(null), []);

// completion per game: cells and rooms together
const comp = V.completion(doc), by = Object.fromEntries(comp.map(r => [r.id, r]));
assert.deepStrictEqual([by.base.done, by.base.partial, by.base.missing, by.base.total], [4, 1, 2, 7]);
assert.deepStrictEqual([by.bloodmoon.done, by.bloodmoon.partial, by.bloodmoon.missing, by.bloodmoon.total, by.bloodmoon.rate], [0, 1, 3, 4, 0]);
assert.deepStrictEqual([by.tribunal.done, by.tribunal.partial, by.tribunal.missing, by.tribunal.total, by.tribunal.rate], [1, 1, 3, 5, 20]);
assert.strictEqual(V.rateText(by.tribunal), 'Mournhold (Tribunal): 20.0 % (1 of 5)');

// the headline's expansion rows read the same numbers as the cards and the completion line (TOOLKIT-DLC-VIEWS-64): rooms in the
// game are counted, never "not started" while the expansion's rooms are in the game
const H = require(path.resolve(process.argv[2], 'chim-head.js'));
const head = {islands: [{island: 1, name: 'Vvardenfell', cells: 5, done: 3, percent: 60}, {island: 2, name: 'Solstheim', cells: 3, done: 0}]};
const strip = s => s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const rows = H.headRows(head, comp).map(r => strip(r.html));
assert.ok(!rows.some(t => /not started/.test(t)), rows.join(' | '));
const solRow = rows.find(t => t.startsWith('Solstheim')), mhRow = rows.find(t => t.startsWith('Mournhold'));
assert.ok(solRow.includes('rooms ' + by.bloodmoon.rooms.done + ' of ' + by.bloodmoon.rooms.total + ' in the game'), solRow);
assert.ok(solRow.includes('cells ' + by.bloodmoon.cells.done + ' of ' + by.bloodmoon.cells.total + ' in the game'), solRow);
assert.ok(solRow.includes('together ' + by.bloodmoon.done + ' of ' + by.bloodmoon.total + ' (' + by.bloodmoon.rate.toFixed(1) + ' %)'), solRow);
assert.ok(mhRow.includes('rooms ' + by.tribunal.rooms.done + ' of ' + by.tribunal.rooms.total + ' in the game (20.0 %)'), mhRow);
assert.ok(mhRow.includes('no exterior cells in the tracker') && !mhRow.includes('set aside'), mhRow);
assert.ok(V.views(doc).find(x => x.id === 'mournhold').text.includes('of ' + by.tribunal.rooms.total + ' rooms'), 'the Mournhold card counts the same rooms');
// without the expansions' figures (an older page) the rows are the headline's own, as before
assert.ok(H.headRows(head).map(r => strip(r.html)).find(t => t.startsWith('Mournhold')).includes('not started'));

// the Mournhold screen: districts first, then the rooms by state; every room is a tile, none overlaps, all inside the width
const L = V.mournholdLayout(mr, 400);
assert.strictEqual(L.tiles.length, 5);
assert.strictEqual(L.tiles.filter(t => t.district).length, 2);
for (const t of L.tiles) assert.ok(t.x >= 0 && t.x + t.w <= L.width && t.y + t.h <= L.height, t.room.name);
for (let i = 0; i < L.tiles.length; i++) for (let j = i + 1; j < L.tiles.length; j++) {
  const a = L.tiles[i], b = L.tiles[j];
  assert.ok(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y, 'tiles overlap');
}
const t0 = L.tiles[0];
assert.strictEqual(V.hit(L, t0.x + 1, t0.y + 1), t0);
assert.strictEqual(V.hit(L, -5, -5), null);
// many rooms wrap onto rows of the width
const many = Array.from({length: 103}, (_, i) => room('R' + i, 'Mournhold', i % 2 ? 'converted' : 'not_started', 'Tribunal.esm'));
const LM = V.mournholdLayout(many, 400);
assert.strictEqual(LM.tiles.length, 103);
assert.ok(LM.tiles.every(t => t.x + t.w <= 400), 'rooms wrap inside the width');
assert.ok(!('districts' in LM.heads), 'no district heading without districts');

// Mournhold's presented cells (island 3, MOURNHOLD-EXTERIOR-CELLS-66): counted as Mournhold's cells beside its rooms, never as
// Vvardenfell's, and drawn in neither map pane
const withCells = Object.assign({}, doc, {cells: Object.assign({}, cells, {
  '4,-30': cell(4, -30, 3, 'audits_passed', {bucket: 'audits_passed', converted: true}),
  '5,-30': cell(5, -30, 3, 'not_in_build', {bucket: 'audits_passed', converted: true}),
  '0,-30': cell(0, -30, 3, 'not_started')})});
const ext3 = V.exteriorCounts(withCells);
assert.deepStrictEqual(ext3.islands.map(i => [i.name, i.done, i.partial, i.missing, i.total]),
  [['Vvardenfell', 3, 1, 1, 5], ['Solstheim', 0, 1, 2, 3], ['Mournhold', 1, 1, 1, 3]]);
const by3 = Object.fromEntries(V.completion(withCells).map(r => [r.id, r]));
assert.deepStrictEqual([by3.base.done, by3.base.partial, by3.base.missing, by3.base.total], [4, 1, 2, 7]);      // as before
assert.deepStrictEqual([by3.tribunal.cells.done, by3.tribunal.cells.partial, by3.tribunal.cells.missing, by3.tribunal.cells.total], [1, 1, 1, 3]);
assert.deepStrictEqual([by3.tribunal.done, by3.tribunal.total], [2, 8]);
const mv = V.views(withCells).find(x => x.id === 'mournhold');
assert.ok(mv.text.endsWith('cells: done 1 · partial 1 · missing 1 of 3'), mv.text);
assert.deepStrictEqual([mv.cells.done, mv.cells.total], [1, 3]);
assert.ok(!V.inPane(withCells.cells['4,-30'], 'vvardenfell') && !V.inPane(withCells.cells['4,-30'], 'solstheim'));
assert.deepStrictEqual(V.paneBounds(withCells, 'vvardenfell'), [0, 0, 6, 0]);
// the cells alone (no Tribunal rooms in the data) still offer the Mournhold card
const cellsOnly = {headline: doc.headline, cells: {'4,-30': withCells.cells['4,-30']}, interior_rooms: {rooms: []}};
assert.deepStrictEqual(V.views(cellsOnly).map(x => x.id), ['mournhold']);
assert.deepStrictEqual(V.completion(cellsOnly).map(r => [r.id, r.present]), [['base', false], ['bloodmoon', false], ['tribunal', true]]);
console.log('expansion views ok');
