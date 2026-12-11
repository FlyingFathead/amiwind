// SPDX-License-Identifier: GPL-3.0-only
// TOOLKIT-HEADLINE-ROWS-INLINE-64: the tracker headline draws one block element per land and one for the build (Firefox ran
// inline spans into one line). DOM-free: the element is a stand-in that keeps the innerHTML it is given.
const assert = require('assert'), path = require('path');
const H = require(path.join(__dirname, '..', 'amiwind-toolkit', 'chim-head.js'));
const headline = {
  eligible_release: 'v0.0.64', in_game_label: 'v0.0.64-dev3 (bf2743fa)', in_game_build: 'run',
  groups: {in_game: 1409, not_in_game: 0, settled: 749, accounted_for: 2158, cells: 2311}, states: {complete_unlit: 13},
  islands: [{island: 1, cells: 1390, done: 1390, percent: 100, complete: 0, terrain_complete: 0, complete_unlit: 13, terrain_complete_unlit: 804, eligible: 1390},
            {island: 2, cells: 144, done: 0, percent: 0}]};
const styles = [];
const doc = {head: {appendChild: s => styles.push(s)}, getElementById: () => null, createElement: () => ({})};
const el = {ownerDocument: doc, innerHTML: '', hidden: true, querySelectorAll: () => [], querySelector: () => null};
H.render(el, headline, [], () => {}, null);
const html = el.innerHTML;
const rows = html.match(/<div class="chimrow"[^>]*>.*?<\/div>/g) || [];
assert.strictEqual(rows.length, 4, 'one row per land (3) and one for the build: ' + rows.length);
assert(/Vvardenfell/.test(rows[0]) && /Solstheim/.test(rows[1]) && /Mournhold/.test(rows[2]) && /In the game/.test(rows[3]));
assert(!/<span class="chimrow/.test(html), 'rows are never inline spans');
assert(/^<div class="chimrows chimtitle">/.test(html), 'the rows sit in one group that stays the page title');
for (const row of rows) assert.strictEqual((row.match(/<div/g) || []).length, 1, 'a row holds no further block');
assert(/\.chimrows \.chimrow\{display:block/.test(H.CSS) && /\.chimrows\{display:block;flex:0 0 100%/.test(H.CSS), 'the layout CSS ships with the script');
// the rule under the four rows: one element at the end of the group, positioned against the headline box so it spans the window
assert(/<div class="chimrule"><\/div><\/div>/.test(html), 'a rule closes the group');
assert(html.indexOf('chimrule') > html.lastIndexOf('class="chimrow"') && html.indexOf('chimrule') < html.indexOf('chimgroups'), 'the rule sits under the rows, before the chips');
assert(/\.chimrows \.chimrule\{position:absolute;left:0;right:0;height:0;border-top:1px solid var\(--line,#345\)\}/.test(H.CSS), 'the rule is window wide and in the page header line colour');
assert(/#chimhead\{position:relative;padding-left:16px;padding-right:16px\}/.test(H.CSS), 'the headline keeps the page header 16px side padding');
assert(styles.length === 1 && /chimrow/.test(styles[0].textContent), 'the CSS is injected into the page');
// land rows: the heading holds the land and its main figure, each other figure is its own indented line; long rows wrap
assert(/Vvardenfell \(main game\): <b>Done: 1,390 of 1,390 \(100\.0 %\)<\/b>/.test(rows[0]) && (rows[0].match(/class="chimdetail"/g) || []).length === 3, 'heading plus three detail lines');
assert(/\.chimrows \.chimdetail\{display:block;margin-left:1\.6em/.test(H.CSS) && /white-space:normal;overflow-wrap:anywhere/.test(H.CSS), 'indented lines, rows wrap');
// the summary under the rows folds as one block, kept in localStorage with every access guarded
assert(/class="chimsumbtn"/.test(html) && /class="chimsummary">/.test(html), 'a fold button and one summary block');
const chimHeadPath = require.resolve(path.join(__dirname, '..', 'amiwind-toolkit', 'chim-head.js'));
const store = {}; global.window = {localStorage: {getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; }}};
delete require.cache[chimHeadPath];
const H2 = require(chimHeadPath);
assert.strictEqual(H2.summaryFolded(), false);
const sum = {hidden: false}, btn = {attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }}, node = {querySelector: s => (s === '.chimsummary' ? sum : btn)};
H2.setSummary(node, true);
assert(sum.hidden === true && btn.attrs['aria-expanded'] === 'false' && store[H2.SUM_KEY] === 'closed', 'folding hides the block and is remembered');
H2.setSummary(node, false);
assert(sum.hidden === false && store[H2.SUM_KEY] === 'open', 'unfolding shows it again');
global.window = {localStorage: {getItem() { throw Error('blocked'); }, setItem() { throw Error('blocked'); }}};
delete require.cache[chimHeadPath];
const H3 = require(chimHeadPath);
assert.strictEqual(H3.summaryFolded(), false, 'blocked storage: the page is fine without it');
H3.setSummary(node, true);
assert.strictEqual(H3.summaryFolded(), true, 'and the choice lasts until reload');

// TOOLKIT-COMPLETION-GOTY-73 (the maintainer, 10 December 2026): with the unified count the Full Morrowind Game of the Year
// Edition row leads, the three lands hang under it as branches; a first visit shows the block folded to that one row with the
// four totals; the arrow at its side unfolds the tree, each land folds on its own, and the browser remembers both
const fig = (r, t) => ({ready: r, total: t, percent: t ? Math.round(1000 * r / t) / 10 : 0});
const land = (id, name, island, t, r) => ({id, name, island, terrain: Object.assign(fig(t, t), {not_ready: []}),
  rooms: Object.assign(fig(r, r), {not_ready: [], as_terrain: [], special: []}), total: fig(t + r, t + r)});
const ready = {definition: 'Ready = in the game on CHIM.', lands: [land('vvardenfell', 'Vvardenfell', 1, 1390, 1131), land('solstheim', 'Solstheim', 2, 150, 101),
  land('mournhold', 'Mournhold', 3, 11, 91)], all: {terrain: fig(1551, 1551), rooms: fig(1323, 1323), total: fig(2874, 2874)}};
const sc = (used, done, run, adaptation, notYet, unused) => ({used, done, run, adaptation, not_yet: notYet, unused});
const scripts = {definition: 'Scripts ready = run or adapted.', lands: {vvardenfell: sc(528, 527, 520, 7, 1, 88), solstheim: sc(310, 310, 310, 0, 0, 26),
  mournhold: sc(236, 236, 236, 0, 0, 19)}, all: sc(1074, 1073, 1066, 7, 1, 133), functions: {full: 167, called: 259, part: 88, none: 4, seen_in_play: 7}};
const treeStore = {};
global.window = {localStorage: {getItem: k => (k in treeStore ? treeStore[k] : null), setItem: (k, v) => { treeStore[k] = v; }}};
delete require.cache[chimHeadPath];
const G = require(chimHeadPath);
assert.deepStrictEqual(G.treeState(), {open: false, lands: {}}, 'a first visit: folded, every land open inside');
const el2 = {ownerDocument: doc, innerHTML: '', hidden: true, querySelectorAll: () => [], querySelector: () => null};
G.render(el2, headline, [], () => {}, null, {readiness: ready, scripts});
const tree = el2.innerHTML;
assert(/<div class="chimtree" data-foldbody="goty" hidden>/.test(tree), 'the tree is hidden on a first visit');
const top = tree.match(/<div class="chimrow chimgotyrow"[^>]*>(.*?)<\/div>/)[1];
assert(/^<button type="button" class="chimfold" data-fold="goty" aria-expanded="false"[^>]*>▸<\/button><b>Full Morrowind Game of the Year Edition \(Morrowind \+ Tribunal \+ Bloodmoon\)<\/b>: open terrain ready <b>1,551 of 1,551 \(100\.0 %\)<\/b> · rooms ready <b>1,323 of 1,323 \(100\.0 %\)<\/b> · total ready <b>2,874 of 2,874 \(100\.0 %\)<\/b> · scripts ready <b>1,073 of 1,074 \(99\.9 %\)<\/b>$/.test(top),
  'folded, the block is one row: the arrow, open terrain, rooms, total and scripts ready: ' + top);
assert(/^<div class="chimrows chimtitle"><div class="chimgoty">/.test(tree) && !/All lands/.test(tree), 'the Game of the Year row is the top row; no all-lands row under the lands');
assert.deepStrictEqual([...tree.matchAll(/<div class="chimbranch" data-land="([^"]+)">/g)].map(m => m[1]), ['vvardenfell', 'mournhold', 'solstheim'], 'the lands as its branches');
for (const id of ['vvardenfell', 'mournhold', 'solstheim']) {
  const b = tree.match(new RegExp('<div class="chimbranch" data-land="' + id + '"><div class="chimrow"[^>]*>(.*?)</div><div class="chimlines" data-foldbody="' + id + '">(.*?)</div></div>'));
  assert(b, id + ': a branch with its row and its lines, open');
  assert(new RegExp('^<button type="button" class="chimfold" data-fold="' + id + '" aria-expanded="true"[^>]*>▾</button>[^<]+: open terrain ready <b>').test(b[1]), id + ': its own arrow and three columns: ' + b[1]);
  assert(/class="chimdetail">not ready: /.test(b[2]) && /scripts ready <b>/.test(b[2]) && /not used in the original game/.test(b[2]), id + ': its lines, each on its own: ' + b[2]);
}
assert(/<div class="chimrow chimgotyrow"[^>]*>.*<\/div><div class="chimtree"[^>]*><div class="chimlines"><span class="chimdetail">scripts: used in the original 1,074 · run 1,066/.test(tree), 'the Game of the Year lines head the tree');
assert(/script functions, effect in play: full <b>167 of 259<\/b>/.test(tree), 'with the functions\' effect in play');
assert(tree.indexOf('In the game:') > tree.lastIndexOf('chimbranch') && tree.indexOf('In the game:') < tree.indexOf('chimrule'), 'the In the game line stays, under the block');
assert(/\.chimrows \.chimbranch::before\{content:"";position:absolute;left:0;top:0;width:1em;height:\.8em;border-left:1px solid #4d6479;border-bottom:1px solid #4d6479\}/.test(G.CSS) &&
  /\.chimrows \.chimbranch:not\(:last-child\)::after\{/.test(G.CSS) && /\.chimrows \.chimtree\[hidden\],\.chimrows \.chimlines\[hidden\]\{display:none!important\}/.test(G.CSS), 'the connecting lines and the fold ship with the script');
// the arrows: the block's unfolds the tree, a land's folds its lines; the button the page draws is wired to it
const body = {hidden: true}, arrow = {attrs: {}, textContent: '', setAttribute(k, v) { this.attrs[k] = v; }};
const box = {querySelector: s => (s === 'button[data-fold="goty"]' ? arrow : s === '[data-foldbody="goty"]' ? body : null)};
G.setTree(box, 'goty', true);
assert(body.hidden === false && arrow.attrs['aria-expanded'] === 'true' && arrow.textContent === '▾', 'the arrow unfolds the tree');
G.setTree(null, 'mournhold', false);
G.setTree(null, 'bad"key', false);
assert.deepStrictEqual(JSON.parse(treeStore[G.TREE_KEY]), {open: true, lands: {mournhold: false}}, 'remembered; a key that is no land id is refused');
delete require.cache[chimHeadPath];
const G2 = require(chimHeadPath);
G2.render(el2, headline, [], () => {}, null, {readiness: ready, scripts});
assert(/<div class="chimtree" data-foldbody="goty">/.test(el2.innerHTML), 'after a reload the block is unfolded as it was left');
assert(/<div class="chimlines" data-foldbody="mournhold" hidden>/.test(el2.innerHTML) && /<div class="chimlines" data-foldbody="vvardenfell">/.test(el2.innerHTML), 'each land keeps its own fold');
const pressed = {attrs: {'data-fold': 'goty', 'aria-expanded': 'true'}, getAttribute(k) { return this.attrs[k]; }, setAttribute(k, v) { this.attrs[k] = v; }};
const el3 = {ownerDocument: doc, innerHTML: '', hidden: true, querySelectorAll: s => (s === 'button[data-fold]' ? [pressed] : []), querySelector: () => null};
G2.render(el3, headline, [], () => {}, null, {readiness: ready, scripts});
pressed.onclick();
assert(G2.treeState().open === false && JSON.parse(treeStore[G2.TREE_KEY]).open === false, 'a press on the drawn arrow folds the block');
global.window = {localStorage: {getItem() { throw Error('blocked'); }, setItem() { throw Error('blocked'); }}};
delete require.cache[chimHeadPath];
const G3 = require(chimHeadPath);
assert.strictEqual(G3.treeState().open, false, 'blocked storage: folded at first');
G3.setTree(null, 'goty', true);
assert.strictEqual(G3.treeState().open, true, 'and the choice lasts until reload');
console.log('PASS chim headline rows: one block element per land and one for the build, layout CSS shipped with chim-head.js; the Game of the Year tree folds and remembers');
