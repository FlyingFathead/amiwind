// SPDX-License-Identifier: GPL-3.0-only
// Run by tests/test_master_completion.py with node (TOOLKIT-EXPANSION-COMPLETION-67): the Toolkit's side of the unified
// readiness count and the completion panel. Arguments: toolkit folder, a tracker doc (JSON) holding `readiness` and
// `completion` as tools/master_completion.py wrote them. Prints one JSON line: the readiness the page counts by itself from
// the same doc without those keys (the Python test compares it with the generator's), then PASS.
const fs = require('fs'), assert = require('assert'), path = require('path');
const kit = process.argv[2], doc = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const EV = require(path.resolve(kit, 'expansion-views.js')), H = require(path.resolve(kit, 'chim-head.js'));
const CP = require(path.resolve(kit, 'completion-panel.js')), IT = require(path.resolve(kit, 'interior-tracker.js'));

// the data's own readiness is used as it is; without it the page counts the same by itself
assert.strictEqual(EV.readiness(doc), doc.readiness, 'the generator\'s readiness is drawn, never recounted');
const bare = Object.assign({}, doc); delete bare.readiness; delete bare.completion;
const counted = EV.readiness(bare);
assert.strictEqual(EV.readiness(null), null);
assert.strictEqual(EV.readyPct(1, 3), 33.3); assert.strictEqual(EV.readyPct(1, 8), 12.5); assert.strictEqual(EV.readyPct(0, 0), 0);

// TRACKER-ROOM-MAPS-NOT-READY-67 (a regression of 19 November 2026): a room map of our own is in the game, so it is ready,
// named as a special interior and never a reason; the old rule counted it not ready. Data written by that rule (format -1)
// is counted again by the current one.
const mapRoom = (name, state) => ({id: name, name, island: 'Vvardenfell', master: 'Morrowind.esm', state, access: 'door', reasons: []});
const two = EV.computeReadiness({cells: {}, interior_rooms: {rooms: [mapRoom('Imperial Prison Ship', 'room_map'),
  mapRoom('Seyda Neen, Census and Excise Office', 'room_map'), mapRoom('Seyda Neen, Arrille\'s Tradehouse', 'on_chim_rooms')]}});
const vv = two.lands.find(l => l.id === 'vvardenfell');
assert.deepStrictEqual([vv.rooms.ready, vv.rooms.total, vv.rooms.percent], [3, 3, 100], 'room maps of our own count ready');
assert.deepStrictEqual(vv.rooms.not_ready, [], 'a room map of our own is not a reason');
assert.deepStrictEqual(vv.rooms.special, ['Imperial Prison Ship', 'Seyda Neen, Census and Excise Office']);
assert(EV.READY_ROOM_STATES.includes('room_map') && EV.SPECIAL_ROOM_STATES.every(s => EV.READY_ROOM_STATES.includes(s)));
const oldRule = Object.assign({}, two, {format: 'aw-land-readiness-1'});
assert.notStrictEqual(EV.readiness({cells: {}, interior_rooms: {rooms: []}, readiness: oldRule}), oldRule, 'old-rule data is counted again');
const vvRow = H.readinessRows({islands: []}, two).find(r => r.id === 'vvardenfell').html;
assert(vvRow.includes(EV.SPECIAL_TEXT + ': Imperial Prison Ship; Seyda Neen, Census and Excise Office'), 'the head row names them: ' + vvRow);
assert(vvRow.includes('not ready: none'), 'and nothing of Vvardenfell is not ready: ' + vvRow);
const vvPanel = CP.panelHtml(null, two, 'vvardenfell');
assert(vvPanel.includes('special interiors (room maps of our own)') && vvPanel.includes('id="cp-vvardenfell-special"'), 'the panel names them');

// the headline (TOOLKIT-COMPLETION-GOTY-73): the Full Morrowind Game of the Year Edition first, drawn from the data's
// all-lands figures, then one row per land in the order of the games with the same three columns, then the build
const rows = H.headRows(doc.headline, null, doc.readiness);
assert.strictEqual(rows.length, 5, 'the Game of the Year row, three lands, the build: ' + rows.length);
assert.strictEqual(H.GOTY_LABEL, 'Full Morrowind Game of the Year Edition (Morrowind + Tribunal + Bloodmoon)');
assert.strictEqual(rows[0].kind, 'goty', 'the Game of the Year row leads');
assert.deepStrictEqual(rows.slice(1, 4).map(r => r.id), ['vvardenfell', 'mournhold', 'solstheim'], 'Morrowind, Tribunal, Bloodmoon');
const fig = x => x.ready.toLocaleString() + ' of ' + x.total.toLocaleString() + ' (' + x.percent.toFixed(1) + ' %)';
for (const l of doc.readiness.lands) {
  const r = rows.find(x => x.id === l.id).html;
  for (const part of ['terrain', 'rooms', 'total']) assert(r.includes(fig(l[part])), l.id + ' ' + part + ': ' + r);
  assert(/open terrain ready <b>.*rooms ready <b>.*total ready <b>/.test(r), 'the same three columns for every land');
}
// the Game of the Year figures are the sums of the three lands, in every column, both as the generator wrote them and as the
// page counts them by itself from older data; the row draws exactly those figures
for (const [what, ready] of [['the data', doc.readiness], ['the page\'s own count', counted]]) {
  assert.strictEqual(ready.lands.length, 3, what + ': three lands');
  for (const part of ['terrain', 'rooms', 'total']) {
    const sum = k => ready.lands.reduce((n, l) => n + l[part][k], 0);
    assert.strictEqual(ready.all[part].ready, sum('ready'), what + ': Game of the Year ' + part + ' ready = the sum of the three lands');
    assert.strictEqual(ready.all[part].total, sum('total'), what + ': Game of the Year ' + part + ' total = the sum of the three lands');
  }
}
assert(rows[0].html.startsWith('<b>' + H.GOTY_LABEL + '</b>: open terrain ready <b>' + fig(doc.readiness.all.terrain) + '</b> · rooms ready <b>' +
  fig(doc.readiness.all.rooms) + '</b> · total ready <b>' + fig(doc.readiness.all.total) + '</b>'), 'the Game of the Year row: ' + rows[0].html);
assert(!rows.some(r => /All lands/.test(r.html)), 'no separate all-lands row under the lands');
assert(/In the game:/.test(rows[4].html), 'the build row stays last');
assert(rows[1].title === doc.readiness.definition && rows[0].title === doc.readiness.definition, 'the definition is the rows\' help text');
assert(/audits \(open terrain\): Fully approved cells:/.test(rows[1].html), 'the approval and lighting audit figures stay, on their own line');
// drawn: the block holds the Game of the Year row with its arrow, and the three lands as branches, each with its own arrow and lines
const block = H.rowsHtml(doc.headline, null, doc.readiness);
assert(/^<div class="chimrows chimtitle"><div class="chimgoty"><div class="chimrow chimgotyrow"[^>]*><button type="button" class="chimfold" data-fold="goty"/.test(block), 'the arrow sits at the side of the Game of the Year row');
assert.deepStrictEqual([...block.matchAll(/<div class="chimbranch" data-land="([^"]+)">/g)].map(m => m[1]), ['vvardenfell', 'mournhold', 'solstheim'], 'the lands hang under it');
assert(block.indexOf('In the game:') > block.lastIndexOf('chimbranch'), 'the build row stays under the block');
// without readiness the old rows are drawn (older pages)
assert.strictEqual(H.headRows(doc.headline, null, null).length, 4);

// TOOLKIT-PROGRESS-MWSCRIPT-MASTERS-69: the game's scripts in each land's block and the functions' effect in play, from the
// data's own counts (completion.script_summary); the rows above, drawn without them, hold no script line at all
const sum = doc.completion && doc.completion.script_summary;
assert(sum && sum.lands && sum.all && sum.functions, 'the ingest wrote the script summary');
assert(!rows.some(r => /scripts ready/.test(r.html)), 'no script line without the summary');
const srows = H.headRows(doc.headline, null, doc.readiness, sum);
assert.strictEqual(srows.length, 5, 'the same rows, with the scripts in them');
const num = v => v.toLocaleString();
for (const l of doc.readiness.lands) {
  const r = srows.find(x => x.id === l.id).html, s = sum.lands[l.id];
  assert(r.includes('scripts ready <b>' + num(s.done) + ' of ' + num(s.used)), l.id + ' scripts ready: ' + r);
  assert(r.includes('used in the original ' + num(s.used) + ' · run ' + num(s.run) + ' · AmiWind adaptation ' + num(s.adaptation) + ' · not yet ' + num(s.not_yet)), l.id + ': ' + r);
  assert(r.includes('not used in the original game (never runs there either): ' + num(s.unused) + ' · not counted'), l.id + ' unused on its own line: ' + r);
  assert.strictEqual(s.done, s.run + s.adaptation, 'the unused and the open ones are never counted as done');
  assert(/open terrain ready <b>.*rooms ready <b>.*total ready <b>.*scripts ready <b>/.test(r), 'after the land\'s three columns');
}
const allRow = srows[0].html, f = sum.functions;
assert(srows[0].head.includes('scripts ready <b>' + num(sum.all.done) + ' of ' + num(sum.all.used)), 'the Game of the Year row carries scripts ready: ' + srows[0].head);
assert(allRow.includes('scripts: used in the original ' + num(sum.all.used) + ' · run ' + num(sum.all.run)), 'and its script lines under it: ' + allRow);
assert(allRow.includes('script functions, effect in play: full <b>' + num(f.full) + ' of ' + num(f.called) + '</b> · in part ' + num(f.part) + ' · none ' + num(f.none) + ' · seen in play ' + num(f.seen_in_play)), 'the effect in play: ' + allRow);
assert(srows[1].title.includes(sum.definition), 'the scripts\' definition is in the row\'s help text');
assert(/In the game:/.test(srows[4].html), 'the build row stays last');

// the completion panel by part of the game: the whole GOTY edition first and chosen by default (TOOLKIT-COMPLETION-GOTY-73),
// then Morrowind, Tribunal, Bloodmoon; every count a link to its list, the gaps named
const games = CP.masters(doc.completion, doc.readiness);
assert.deepStrictEqual(games.map(g => g.id), ['goty', 'vvardenfell', 'mournhold', 'solstheim']);
const sw = CP.switchHtml(games, games[0].id);
assert(/^<button type="button" data-cp="goty" aria-pressed="true">Full Morrowind GOTY Edition<\/button>/.test(sw), sw.slice(0, 120));
assert(sw.includes('>Morrowind (Vvardenfell)</button>') && sw.indexOf('Morrowind (Vvardenfell)') < sw.indexOf('Tribunal (Mournhold)') &&
  sw.indexOf('Tribunal (Mournhold)') < sw.indexOf('Bloodmoon (Solstheim)'), 'the order of the tabs');
// the GOTY panel: its heading, its figures the sums of the three lands, its not-ready lists the lands' merged
{
  const gp = CP.panelHtml(doc.completion, doc.readiness, 'goty');
  assert(gp.startsWith('<h3>Full GOTY Edition: Morrowind + Tribunal + Bloodmoon</h3>'), gp.slice(0, 80));
  assert(gp.includes('The whole Game of the Year edition: Morrowind with the Tribunal and Bloodmoon expansions.'));
  const g = CP.gotyLand(doc.readiness), lands = doc.readiness.lands;
  for (const part of ['terrain', 'rooms', 'total']) {
    assert.strictEqual(g[part].ready, lands.reduce((n, l) => n + l[part].ready, 0), 'GOTY ' + part + ' ready = the sum');
    assert.strictEqual(g[part].total, lands.reduce((n, l) => n + l[part].total, 0), 'GOTY ' + part + ' total = the sum');
    // and the ingest's own all-lands figure (tools/master_completion.py) says the same
    assert.deepStrictEqual([g[part].ready, g[part].total, g[part].percent], [doc.readiness.all[part].ready, doc.readiness.all[part].total, doc.readiness.all[part].percent], part);
  }
  for (const part of ['terrain', 'rooms']) {
    const notReady = g[part].not_ready.reduce((n, r) => n + r.count, 0), own = lands.reduce((n, l) => n + l[part].not_ready.reduce((m, r) => m + r.count, 0), 0);
    assert.strictEqual(notReady, own, 'GOTY ' + part + ' not ready = the lands\' together');
  }
  const gl = [...gp.matchAll(/data-cplist="([^"]+)"/g)].map(m => m[1]);
  for (const id of gl) assert(gp.includes('<details class="cplist" id="' + id + '">'), 'every GOTY link has its list: ' + id);
  assert(gp.includes('2. Scripts, per game'), 'the scripts per game, never added up');
  // older data with no completion section: the GOTY count still draws
  const og = CP.panelHtml(null, doc.readiness, 'goty');
  assert(og.includes('Rooms (interiors) ready') && og.includes('not measured yet'));
  // one game only: no GOTY tab
  const one = Object.assign({}, doc.readiness, {lands: doc.readiness.lands.filter(l => l.id === 'vvardenfell')});
  assert.deepStrictEqual(CP.masters(null, one).map(x => x.id), ['vvardenfell']);
}
const html = CP.panelHtml(doc.completion, doc.readiness, 'mournhold');
const links = [...html.matchAll(/data-cplist="([^"]+)"/g)].map(m => m[1]);
assert(links.length > 0, 'counts are links');
for (const id of links) assert(html.includes('<details class="cplist" id="' + id + '">'), 'every link has its list: ' + id);
assert(html.includes('not measured yet'), 'what nothing measures says so');
assert(html.includes('MOURNHOLD-STATE-TRACKING-PARITY-67'), 'with the item that will measure it');
const mh = doc.readiness.lands.find(l => l.id === 'mournhold');
assert(html.includes('Districts counted once, as open terrain') === (mh.rooms.as_terrain.length > 0));
// a panel with no completion section (older data) still draws the count and says what is missing
const old = CP.panelHtml(null, doc.readiness, 'mournhold');
assert(old.includes('Rooms (interiors) ready') && old.includes('not measured yet'));

// the room list grouped by land holds the rooms of the land's count, the districts named
const grp = EV.landGrouping(doc.readiness);
const ir = IT.section(doc);
const listed = IT.grouped(ir, ir.rooms, grp);
for (const l of doc.readiness.lands) {
  const g = listed.find(x => x.island === l.name);
  const n = g ? g.rooms : 0;
  assert.strictEqual(n, l.rooms.total + l.rooms.as_terrain.length, l.name + ': the list holds the land\'s rooms and its districts');
}
assert(!listed.some(g => g.island === 'none'), 'no-entrance rooms sit in their land\'s group');
const lh = IT.listHtml(ir, '', {byLand: grp});
if (mh.rooms.as_terrain.length) assert(lh.includes('counted once, as open terrain'), 'the list says why its count differs');

console.log(JSON.stringify(counted));
console.log('PASS completion panel: unified readiness rows, panel links, room list by land');
