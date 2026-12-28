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

// The toolbar's seven buttons (the page's own code between its Map tools marks): pointing at a button or reaching it
// with Tab says what it does below the row, without choosing it or touching anything else on the page; leaving it
// says the chosen tool again; a click (or Enter or Space on the focused button) chooses it, one tool and one way of
// showing the names pressed at a time; only the names redraw the map.
{
  const html = fs.readFileSync(path.join(kit, 'map.html'), 'utf8');
  const script = html.match(/\/\/ Map tools begin([\s\S]+?)\/\/ Map tools end/);
  assert(script, 'map tools missing');
  const buttons = Array.from(html.matchAll(/data-tool="(\w+)" aria-label="([^"]+)" data-help="([^"]+)" aria-pressed="(\w+)"/g),
    ([, tool, label, help, pressed]) => ({dataset: {tool, help}, 'aria-label': label, 'aria-pressed': pressed,
      getAttribute(k) { return this[k]; }, setAttribute(k, v) { this[k] = v; }}));
  assert.deepStrictEqual(buttons.map(b => b.dataset.tool), ['look', 'draw', 'assist', 'comment', 'mark', 'beside', 'hover']);
  for (const b of buttons) assert(/^<button type="button" data-tool="/m.test(html.slice(html.lastIndexOf('<button', html.indexOf('data-tool="' + b.dataset.tool + '"')))),
    b.dataset.tool + ' is a button: Tab reaches it, Enter and Space press it');
  const active = () => buttons.filter(b => b['aria-pressed'] === 'true').map(b => b.dataset.tool);
  const ui = {toolicons: {querySelectorAll: () => buttons}, toolname: {}, tooltext: {}, msg: {textContent: 'Save failed'}};
  let redraws = 0, pen = false, crosshair = false;
  const choose = new Function('$', 'cv', 'draw', 'freehand', script[1] + '\nreturn chooseTool;')(
    key => ui[key], {classList: {toggle(k, v) { crosshair = v; }}}, () => redraws++, () => pen);
  assert.deepStrictEqual(active(), ['look', 'beside']);
  for (const b of buttons) {
    b.onpointerenter();                                          // the pointer on it
    assert.deepStrictEqual([ui.toolname.textContent, ui.tooltext.textContent], [b['aria-label'], b.dataset.help]);
    b.onpointerleave();
    assert.deepStrictEqual([ui.toolname.textContent, ui.tooltext.textContent], ['Look', 'Drag to pan. Click a marker to inspect.']);
    b.onfocus();                                                 // Tab onto it, the pointer elsewhere
    assert.deepStrictEqual([ui.toolname.textContent, ui.tooltext.textContent], [b['aria-label'], b.dataset.help], 'focus: ' + b.dataset.tool);
    b.onblur();
    assert.strictEqual(ui.toolname.textContent, 'Look');
    assert.deepStrictEqual(active(), ['look', 'beside'], 'pointing or focusing chooses nothing');
  }
  assert.strictEqual(redraws, 0);
  assert(!crosshair);
  buttons[2].onclick();
  buttons[6].onclick();
  buttons[6].onpointerleave();
  assert.strictEqual(ui.toolname.textContent, 'Assisted');
  assert.deepStrictEqual(active(), ['assist', 'hover']);
  assert(crosshair && redraws === 1);
  pen = true;
  choose('draw');
  assert.match(ui.tooltext.textContent, /Drag to draw/);
  buttons[1].onfocus();
  assert.match(ui.tooltext.textContent, /Drag to draw/, 'the freehand pen changes what Draw says');
  buttons[0].onclick();
  assert(!crosshair);
  assert.deepStrictEqual(active(), ['look', 'hover']);
  assert.strictEqual(ui.msg.textContent, 'Save failed', 'a message on the page stays');
}

// ---- a stray end (MAP-DRAW-STRAY-FIRST-POINT-77): the page finds what map_paths finds, in the same words ----
for (const [pts, want, texts] of fixture.strays) {
  assert.deepStrictEqual(C.strayEnds(pts), want, 'the stray ends of ' + JSON.stringify(pts.slice(0, 2)));
  assert.deepStrictEqual(C.strayEnds(pts).map(C.strayText), texts);
}
// ---- the map's clicks as the page has them (its pointer handlers, a canvas of 1000 x 800 pixels at 0.1 pixel a
// unit): a saved route round the east side of Balmora whose first point was left on Red Mountain. A click while the
// selected path's last point is far off the screen asks before it joins them; a press whose release never reached
// the page draws nothing ----
{
  const html = fs.readFileSync(path.join(kit, 'map.html'), 'utf8');
  const clicks = html.match(/\n((?:\/\/ Map clicks begin\n[\s\S]+?)?cv\.addEventListener\('pointerdown'[\s\S]+?)\n\/\/ moving the map while drawing/);
  const screen = html.match(/\n(const sx = x => [^\n]+\nconst wx = [^\n]+\nconst box = [^\n]+)\n/);
  assert(clicks && screen, 'the map\'s clicks or its screen missing');
  const route = fixture.strays[0][0], xy = p => [p[0], p[1]];
  const make = pen => {
    const on = {}, said = [], form = {mode: {id: 'mode', value: 'draw'}};
    const dialog = id => form[id] || (form[id] = {id, open: false, ls: {}, addEventListener(k, f) { (this.ls[k] = this.ls[k] || []).push(f); },
      showModal() { this.open = true; }, fire(k, e) { for (const f of this.ls[k] || []) f(e); }});
    const ctx = {C, idx: {engine: {walkable_z: 0.7}}, W: 1000, H: 800, view: {x: 0, y: 0, s: 0.1}, mapMode: 'draw', spaceDown: false,
      rightMoved: false, edgeTimer: 0, drag: null, stroke: null, pointer: null, profileData: null, pickingFind: false, paths: [], sel: -1,
      selPt: -1, tip: {style: {}}, said, form, on, undo: [], hit: -1,
      cv: {getBoundingClientRect: () => ({left: 0, top: 0}), setPointerCapture() {}, addEventListener(k, f) { on[k] = f; },
        classList: {add() {}, remove() {}}, style: {}},
      $: id => /dlg$/.test(id) ? dialog(id) : form[id] || (form[id] = {id, textContent: ''}),
      freehand: () => pen, requestAnimationFrame: () => 1, edgePan() {}, statusAt() {}, readout() {}, showTip() {},
      pointTip: () => '', hoverText: () => '', objectTip: () => '', objectUnder: () => null, hitPoint: () => ctx.hit,
      hitSegment: () => -1, hitMarker: () => null, hitPathPoint: () => null, draw() {}, changed() {}, lastZ: () => undefined,
      remember() { ctx.undo.push(JSON.stringify(ctx.paths)); }, unsaved: () => true,
      cellNameOf: () => '', cellRegionOf: k => k === '2,8' ? 'Red Mountain Region' : 'West Gash Region',
      pointAt: (x, y) => ({g: C.gameUnits(x, y, 100), zsrc: 'land'}),
      newPath(kind) {
        ctx.remember();
        ctx.paths.push({name: 'path_' + (ctx.paths.length + 1), title: null, kind: kind || 'manual', points: [], followground: true});
        ctx.sel = ctx.paths.length - 1; ctx.selPt = -1;
      },
      say: (t, tone) => said.push([t, tone || false]), markSpot() {}, openComment() {}, openEntry() {}, placeLine() {},
      openLibraryRoute() {}, centreOn() {}};
    require('vm').runInNewContext(screen[1] + '\n' + clicks[1], ctx);
    ctx.at = p => { ctx.view.x = p[0]; ctx.view.y = p[1]; };           // the view centred on P
    ctx.down = () => on.pointerdown({clientX: 500, clientY: 400, button: 0, buttons: 1, pointerId: 1});
    ctx.up = () => on.pointerup({clientX: 500, clientY: 400, button: 0, buttons: 0});
    ctx.click = () => { ctx.down(); ctx.up(); };                       // at the screen's middle
    ctx.move = (x, buttons) => on.pointermove({clientX: x, clientY: 400, buttons});
    ctx.answer = value => { const d = dialog('fardlg'); if (value !== null) d.fire('submit', {submitter: {value}}); d.open = false; d.fire('close', {}); };
    ctx.drawn = () => Array.from(ctx.paths, p => Array.from(p.points, q => xy(q.g)));   // (arrays of this context)
    ctx.asking = () => !!(form.fardlg && form.fardlg.open);
    return ctx;
  };
  const fails = [];
  const check = (name, f) => { try { f(); } catch (e) { fails.push(name + ': ' + String(e.message).split('\n')[0]); } };
  check('the route: a far point asks, and Start it here moves it', () => {
    const ctx = make(false);
    ctx.at(route[0]); ctx.click();
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[0])]], 'the first click puts point 1');
    ctx.at(route[1]); ctx.click();
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[0])]], 'no straight leg from Red Mountain to Balmora without asking');
    assert(ctx.asking(), 'the page asks');
    assert.match(ctx.form.fartext.textContent, /^Point 1 of path_1 is 90579 units from here, off the screen \((Red Mountain Region|cell 2,8)\)/);
    assert.strictEqual(ctx.form.farhere.textContent, 'Start it here');
    ctx.answer('here');
    for (const p of route.slice(2)) { ctx.at(p); ctx.click(); }
    assert(!ctx.asking());
    assert.deepStrictEqual(ctx.drawn(), [route.slice(1).map(xy)], 'the route as it was meant: its 29 points round Balmora');
    assert.deepStrictEqual(C.strayEnds(ctx.paths[0].points.map(q => q.g)), []);
  });
  check('Join it keeps the far leg; Cancel and Escape add nothing', () => {
    const ctx = make(false);
    ctx.at(route[0]); ctx.click(); ctx.at(route[1]); ctx.click();
    ctx.answer('cancel');
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[0])]]);
    ctx.click(); ctx.answer(null);                                    // Escape: closed, no button
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[0])]]);
    ctx.click(); assert(ctx.asking(), 'asked again');
    ctx.answer('join');
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[0]), xy(route[1])]]);
    ctx.click();
    assert(!ctx.asking(), 'the next point is near its last one: no question');
    assert.strictEqual(ctx.paths[0].points.length, 3);
  });
  check('a far point on the screen asks nothing; a longer path keeps itself and a new one starts here', () => {
    const ctx = make(false);
    ctx.view.s = 0.004;                                               // 250,000 units across: both on the screen
    ctx.at([0, 25000]); ctx.click();
    ctx.at([0, 26000]); ctx.click();
    assert(!ctx.asking());
    ctx.view.s = 0.1;
    ctx.at(route[5]); ctx.click();
    assert(ctx.asking());
    assert.strictEqual(ctx.form.farhere.textContent, 'New path here');
    ctx.answer('here');
    assert.deepStrictEqual(ctx.drawn(), [[[0, 25000], [0, 26000]], [xy(route[5])]]);
    assert.strictEqual(ctx.sel, 1);
  });
  check('a press whose release never came: no line from where it began', () => {
    const ctx = make(true);                                           // the freehand pen
    ctx.at(route[0]); ctx.down();                                     // pressed on Red Mountain, the release lost
    ctx.at(route[1]); ctx.move(560, 0); ctx.move(620, 0);              // the pointer moved, no button held
    assert.strictEqual(ctx.stroke, null, 'no line follows the pointer');
    ctx.click();
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[1])]], 'the next click starts the path where it is');
  });
  check('a press the browser took over ends there', () => {
    const ctx = make(true);
    ctx.at(route[1]); ctx.down();
    assert(ctx.drag);
    if (ctx.on.pointercancel) ctx.on.pointercancel({pointerId: 1});
    assert.strictEqual(ctx.drag, null);
    ctx.at(route[0]); ctx.move(560, 0); ctx.up();
    assert.deepStrictEqual(ctx.drawn(), []);
  });
  check('a point being moved stops when the buttons are up', () => {
    const ctx = make(false);
    ctx.at(route[1]); ctx.click();
    ctx.hit = 0; ctx.down(); ctx.hit = -1;                            // pressed on point 1, the release lost
    ctx.move(700, 0);
    assert.deepStrictEqual(ctx.drawn(), [[xy(route[1])]], 'point 1 stays');
    assert.strictEqual(ctx.drag, null);
  });
  assert.deepStrictEqual(fails, [], 'the map\'s clicks');
}

// Run the page's sidebar code with a minimal DOM. Resizing must keep the open draft and its layer state.
{
  const html = fs.readFileSync(path.join(kit, 'map.html'), 'utf8');
  const section = html.match(/\/\/ Map sidebar begin([\s\S]+?)\/\/ Map sidebar end/);
  assert(section, 'Map sidebar controls missing');
  assert(/<button id="sidebtn"[^>]*aria-controls="side"[^>]*aria-expanded="true"/.test(html));
  assert(html.indexOf('id="sidebtn"') < html.indexOf('<aside id="side"'));
  const setup = (STORE, open = true) => {
    const btn = {setAttribute(k, v) { this[k] = v; }};
    const draft = {title: 'West planks', points: [1, 2]}, side = {hidden: false, draft, scrollTop: 123};
    const layers = {open, addEventListener(k, fn) { this[k] = fn; }};
    const state = {resizes: 0, profiles: 0, side, btn, layers};
    const cornerread = {classList: {toggle(k, on) { state.corner = on; }}};
    const elements = {side, sidebtn: btn, layersbox: layers, cornerread};
    require('vm').runInNewContext(section[1], {$: id => elements[id], STORE,
      sugClose() {}, resize() { state.resizes++; }, drawProfile() { state.profiles++; }});
    return state;
  };
  const items = new Map();
  const store = {getItem: k => items.get(k), setItem: (k, v) => items.set(k, v)};
  const a = setup(store), draft = a.side.draft;
  assert(!a.side.hidden && !a.corner && a.btn['aria-expanded'] === 'true');
  a.btn.onclick();
  assert(a.side.hidden && a.corner && a.btn['aria-expanded'] === 'false' && /Show/.test(a.btn.title));
  assert.strictEqual(a.resizes, 1);
  assert.strictEqual(a.profiles, 1);
  assert(setup(store).side.hidden, 'remember the folded panel');
  a.btn.onclick();
  assert(!a.side.hidden && !a.corner && !setup(store).side.hidden);
  assert.strictEqual(a.side.draft, draft);
  assert.strictEqual(a.side.scrollTop, 123);
  a.layers.open = false; a.layers.toggle();
  a.btn.onclick(); a.btn.onclick();
  assert(a.corner && !a.layers.open, 'preserve the independent Layers disclosure');
  for (const storage of [null, {getItem() { throw Error('disabled'); }, setItem() { throw Error('full'); }}]) {
    const b = setup(storage);
    b.btn.onclick(); assert(b.side.hidden);
    b.btn.onclick(); assert(!b.side.hidden);
  }
}

// ---- Submit all, Save, Commit and Example: each step sends the path as it was when its OK was pressed, waiting for
// the server in turn. While a step waits, a new path drawn (or another picked) moves the page's selection, a point
// added to the same path or its From or To changed changes it, and the dialog can be opened again and its boxes ticked:
// none of that reaches the steps, and a path changed meanwhile stays not saved (kept in this browser for a reload, the
// warning on leaving). Each dialog that sends acts on its own OK only: one confirmed, opened again and cancelled with
// Escape sends nothing more. The page's own code runs here (map.html currentText, its saved state and browser draft,
// the Save button, its From and To fields and picked places, saveNow, the dialogs from Mark spot to Submit all with
// their openers, the saved path opened again) with the real map-core.js, a stub server that answers when the test says
// and dialogs that behave as a browser's ----
const submitAll = (async () => {
  const html = fs.readFileSync(path.join(kit, 'map.html'), 'utf8');
  const fn = name => {
    const m = html.match(new RegExp('\\n(async function ' + name + '\\([\\s\\S]+?\\n\\})\\n'));
    assert(m, name + ' missing');
    return m[1];
  };
  const text = html.match(/\n(function currentText\(p\) \{[^\n]+\})\n/);
  const saved = html.match(/\n(\/\/ saved or not: [\s\S]+?\nwindow\.addEventListener\('pagehide'[^\n]*)\n/);
  const button = html.match(/\n(\$\('saveawpoint'\)\.onclick = async \(\) => \{[\s\S]+?\n\};)\n/);
  // the From and To fields (setEnd) and the places picked from the suggestions (MAP-SAVE-PICKED-PLACES-77): the page's
  // own setEnd, notePick, keepPicks, seedPicks
  const picked = html.match(/\n(function setEnd\(field\) \{[\s\S]+?\nfunction seedPicks\([\s\S]+?\n\})\n/);
  // Mark spot and the comments (with whatever the page puts before them for its dialogs), and the saved path opened
  // again through Commit, Example and Submit all, their openers and their steps, as the page has them
  const marks = html.match(/\n\}\);\n\n((?:\/\/ ---- a dialog that sends[\s\S]+?)?\/\/ ---- Mark spot for an entry[\s\S]+?)\n\/\/ ---- the layers:/);
  const dialogs = html.match(/\n(async function openSaved\([\s\S]+?)\n\$\('copyplace'\)\.onclick/);
  assert(text && saved && button && picked && marks && dialogs, 'the page\'s currentText, saved state, Save button, From and To, ' +
    'picked places or dialogs missing');
  const code = [text[1], saved[1], button[1], picked[1], fn('saveNow'), marks[1], dialogs[1]].join('\n');
  const DECK = 'bridge ref 5 ex_bridge_01 z 40';
  // the server's answers; a save's from and to are the ends its index line holds, the ones sent for a new line
  const answers = {
    '/map-paths/save': body => ({ok: true, how: 'new', id: 'r192', title: 'Beast Stone to Thirsk', folder: 'saved', file: 'saved/beast.awpoint',
      from: body.from || '', to: body.to || '',
      warnings: [], names: [], decks: [{point: 10, deck: DECK}], switches: [{point: 11, ref: 777, id: 'ex_gate', gate: 12}]}),
    '/map-inbox/path': () => ({ok: true, file: 'paths/path-1.awpoint'}),
    '/map-inbox/example': () => ({ok: true, file: 'examples/beast-stone-to-thirsk.awpoint'}),
    '/map-inbox/place': () => ({ok: true, file: 'places/place-1.json'}),
    '/map-inbox/comment': () => ({ok: true, file: 'comments/comment-1.json'})};
  // a page: its paths, a browser store kept across a reload (STORE), the dialogs' forms; hold(url) makes the server's
  // answer to the next POST of URL wait until the test opens it; answer[url] answers for it instead
  const page = (list, store) => {
    const posts = [], said = [], listeners = {}, form = {}, holds = {};
    const el = id => form[id] || (form[id] = {id, value: '', checked: true, textContent: '', style: {}, addEventListener() {}, focus() {}});
    // a dialog as a browser has it: showModal leaves its returnValue as it was. Its OK or Cancel button submits its
    // form (the submit event, which reaches the dialog, with that button as its submitter), then the dialog closes
    // with the button's value as its returnValue and fires close. Escape fires cancel, then closes it with the
    // returnValue as it was and fires close (a second Escape can close it without the cancel event)
    const dialog = id => form[id] || (form[id] = {id, returnValue: '', open: false, on: {},
      addEventListener(k, f) { (this.on[k] = this.on[k] || []).push(f); },
      showModal() { this.open = true; },
      fire(k, e) { return (this.on[k] || []).map(f => f(e)); }});
    const ctx = {
      paths: list, sel: list.length - 1, selPt: -1, mapId: 'test', STORE: store, C, said, posts, form, listeners, answer: {},
      $: id => id === 'newdlg' ? {querySelectorAll: () => [], addEventListener() {}} : /dlg$/.test(id) ? dialog(id) : el(id),
      window: {addEventListener: (k, f) => { listeners[k] = f; }},
      setTimeout: () => 1, clearTimeout() {},
      pathEnds: p => ({from: p.from || '', to: p.to || ''}), stamp: () => '2026-12-28 00:00:00 UTC',
      workedEnds: () => ({from: '', to: '', passes: []}), servedList: [], marking: null, commenting: null,
      nameOf: new Map(), regionOf: new Map(), landAt: () => 40, hoverText: () => '', esc: s => s,
      cellNameOf: () => '', cellRegionOf: k => k === '0,0' ? 'Bitter Coast Region' : '',
      remember() {}, renderSide() {}, draw() {}, changed() {}, refreshServed() {}, loadServed() {}, toast() {}, sugClose() {},
      say: (t, bad) => said.push([t, bad || false]),
      hold(url) { let open; holds[url] = new Promise(r => { open = r; }); return () => open(); }
    };
    ctx.post = async (url, body) => {
      posts.push([url, body]);
      const wait = holds[url];
      delete holds[url];
      if (wait) await wait; else await null;
      if (body.path || body.awpoint) {
        const n = body.path ? body.path.points.length : C.parseAwpoint(body.awpoint).points.length;
        if (!n) throw new Error('a path has at least one point');
      }
      return (ctx.answer[url] || answers[url])(body);
    };
    require('vm').runInNewContext(code, ctx);
    // the dialog's button VALUE ('ok', 'cancel') pressed, and Escape (CANCEL false: closed without the cancel event)
    ctx.press = (id, value) => {
      const d = dialog(id), got = d.fire('submit', {type: 'submit', submitter: {value}});
      d.returnValue = value; d.open = false;
      return Promise.all(got.concat(d.fire('close', {type: 'close'})));
    };
    ctx.escape = (id, cancel) => {
      const d = dialog(id), got = cancel === false ? [] : d.fire('cancel', {type: 'cancel'});
      d.open = false;
      return Promise.all(got.concat(d.fire('close', {type: 'close'})));
    };
    ctx.close = (id, ok) => ctx.press(id, ok === false ? 'cancel' : 'ok');
    ctx.leaving = () => { let stopped = false; listeners.beforeunload({preventDefault() { stopped = true; }}); return stopped; };
    return ctx;
  };
  const memory = () => { const items = new Map(); return {items, getItem: k => items.has(k) ? items.get(k) : null, setItem: (k, v) => items.set(k, v), removeItem: k => items.delete(k)}; };
  const route = (name, n) => ({name, title: '', colour: '#4da3ff', kind: 'manual', note: null, find: null, followground: true,
    points: Array.from({length: n}, (_, k) => ({g: [1000 + 64 * k, 2000 + 32 * k, 0], zsrc: 'land'}))});
  const sent = ([url, body]) => { const p = body.path ? body.path : C.parseAwpoint(body.awpoint); return [url, p.points.length]; };
  const tick = (ctx, save, commit, example) => { ctx.$('allsave').checked = save; ctx.$('allcommit').checked = commit; ctx.$('allexample').checked = example; };
  const fill = ctx => { ctx.$('alltitle').value = 'Beast Stone to Thirsk'; ctx.$('allfrom').value = 'Beast Stone'; ctx.$('allto').value = 'Thirsk'; ctx.$('allnote').value = ''; };
  // each case on its own: every one that fails is named, not only the first
  const failures = [];
  const scenario = async (name, f) => { try { await f(); } catch (e) { failures.push(name + ': ' + String(e.message).split('\n')[0]); } };

  // all three steps of the path OK was pressed for, unchanged meanwhile: three POSTs of its 32 points, the server's deck
  // mark and switch on the path on the page (the commit and the example carry them), saved: no draft, no warning
  await scenario('unchanged while the steps wait', async () => {
    const store = memory(), ctx = page([route('path_1', 32)], store);
    fill(ctx); tick(ctx, true, true, true);
    const open = ctx.hold('/map-paths/save');
    const done = ctx.close('alldlg');
    ctx.paths.push(route('path_2', 0)); ctx.sel = 1;                   // a new path started while the save waits
    open(); await done;
    assert.deepStrictEqual(ctx.posts.map(sent), [['/map-paths/save', 32], ['/map-inbox/path', 32], ['/map-inbox/example', 32]],
      'all three steps carry the path OK was pressed for');
    const live = ctx.paths[0], commit = C.parseAwpoint(ctx.posts[1][1].awpoint);
    // (the page's objects are made in its own context: compared as JSON)
    assert.deepStrictEqual(JSON.parse(JSON.stringify([live.points[9].deck, live.points[10].uses])), [DECK, [{ref: 777}]], 'the save\'s answers on the path');
    assert.deepStrictEqual([commit.decks[9], commit.uses[10]], [DECK, [{ref: 777}]], 'and in the commit');
    assert.strictEqual(ctx.unsaved(live), false);
    assert.strictEqual(ctx.leaving(), false, 'nothing to warn about');
    assert.strictEqual(C.draftStore(store).load(), null, 'nothing kept for a reload');
    assert.deepStrictEqual(ctx.said.pop(), ['Submitted: saved r192; committed paths/path-1.awpoint; example ' + C.exampleName('Beast Stone', 'Thirsk'), false]);
  });
  // a point put in on the same path while the save waits (before the gate's point): the steps still send the 32 points
  // OK was pressed for, with the switch before their point 11; the path on the page keeps its 33 points and none of the
  // server's answers (they belong to other points now), stays not saved, is kept for a reload and warns on leaving
  await scenario('a point put in while the save waits', async () => {
    const store = memory(), ctx = page([route('path_1', 32)], store);
    fill(ctx); tick(ctx, true, true, true);
    const open = ctx.hold('/map-paths/save');
    const done = ctx.close('alldlg');
    ctx.paths[0].points.splice(9, 0, {g: [1500, 2500, 0], zsrc: 'land'});
    open(); await done;
    assert.deepStrictEqual(ctx.posts.map(sent), [['/map-paths/save', 32], ['/map-inbox/path', 32], ['/map-inbox/example', 32]],
      'the same 32 points in every step');
    for (const [, body] of ctx.posts.slice(1)) {
      const got = C.parseAwpoint(body.awpoint);
      assert.deepStrictEqual([got.decks[9], got.uses[10], got.points[9]], [DECK, [{ref: 777}], [1576, 2288, 0]], 'its own point 10 and 11');
    }
    const live = ctx.paths[0];
    assert.strictEqual(live.points.length, 33);
    assert(live.points.every(pt => !pt.deck && !(pt.uses && pt.uses.length)), 'no answer put on the wrong point');
    assert.strictEqual(ctx.unsaved(live), true, 'the newer path is not saved');
    assert.strictEqual(ctx.leaving(), true, 'leaving the page warns');
    const again = page([], store);
    again.restoreOpen();
    assert.deepStrictEqual(again.paths.map(p => [p.name, p.points.length]), [['path_1', 33]], 'a reload brings back the 33 points');
    assert(/not saved yet/.test(ctx.said.find(s => /^saved /.test(s[0]))[0]), 'the save says the newer changes are not saved');
    // taken out again: the 32 points without the server's answers are still not what was saved
    ctx.paths[0].points.splice(9, 1);
    assert.strictEqual(ctx.unsaved(ctx.paths[0]), true);
  });
  // the Save button alone, a point added at the end while it waits: one POST of 32 points, the 33 kept as not saved
  await scenario('Save as .awpoint, a point added while it waits', async () => {
    const store = memory(), ctx = page([route('path_1', 32)], store);
    const open = ctx.hold('/map-paths/save');
    const clicked = ctx.$('saveawpoint').onclick();
    ctx.paths[0].points.push({g: [9000, 9000, 0], zsrc: 'land'});
    open(); await clicked;
    assert.deepStrictEqual(ctx.posts.map(sent), [['/map-paths/save', 32]]);
    assert.strictEqual(ctx.unsaved(ctx.paths[0]), true);
    assert.strictEqual(ctx.leaving(), true);
    const again = page([], store);
    again.restoreOpen();
    assert.deepStrictEqual(again.paths.map(p => p.points.length), [33]);
  });
  // the three choices are read when OK is pressed: Submit all with the save alone for A; while its POST waits the
  // dialog is opened again for B, Commit and Example ticked, and cancelled: exactly one POST, A's save
  await scenario('the choices ticked again while the save waits', async () => {
    const store = memory(), ctx = page([route('path_1', 32)], store);
    fill(ctx); tick(ctx, true, false, false);
    const open = ctx.hold('/map-paths/save');
    const done = ctx.close('alldlg');
    ctx.paths.push(route('path_2', 12)); ctx.sel = 1;
    tick(ctx, true, true, true);
    await ctx.close('alldlg', false);
    open(); await done;
    assert.deepStrictEqual(ctx.posts.map(sent), [['/map-paths/save', 32]], 'exactly one POST');
    assert.deepStrictEqual(ctx.said.pop(), ['Submitted: saved r192', false]);
  });
  // a commit while a point is added: the note goes onto the path at OK, the commit sends the 32 points
  await scenario('Commit path, a point added while it waits', async () => {
    const store = memory(), ctx = page([route('path_1', 32)], store);
    ctx.$('commitnote').value = 'by the river';
    const open = ctx.hold('/map-inbox/path');
    const done = ctx.close('commitdlg');
    ctx.paths[0].points.push({g: [9000, 9000, 0], zsrc: 'land'});
    open(); await done;
    assert.deepStrictEqual([ctx.posts.map(sent), ctx.posts[0][1].note, ctx.paths[0].note], [[['/map-inbox/path', 32]], 'by the river', 'by the river']);
    assert.strictEqual(ctx.unsaved(ctx.paths[0]), true);
  });
  // a step that fails says which step and why, in plain words, and the others still run
  await scenario('an empty path', async () => {
    const ctx = page([route('path_9', 0)], memory());
    ctx.$('alltitle').value = 'Nowhere'; ctx.$('allfrom').value = 'A'; ctx.$('allto').value = 'B';
    tick(ctx, true, true, true);
    await ctx.close('alldlg');
    assert.deepStrictEqual(ctx.posts, [], 'nothing sent for an empty path');
    assert.deepStrictEqual(ctx.said.pop(), ['Nothing submitted. NOT done: the save step failed: the path has no points; ' +
      'the commit step failed: the path has no points; the example step failed: the path has no points', true]);
  });
  // MAP-SAVE-PICKED-PLACES-77: a place picked from the suggestions for From and To goes with the path as that very place
  // (its record in the save's "places", its row in the commit and the example), of two of one name the one picked; one
  // whose text is edited away from it is dropped
  const STONE = {name: 'Beast Stone', kind: 'landmark', region: '', cell: [-25, 20], at: [-200000, 170000, null], interior: false, through: null, how: 'same'};
  const THIRSK = cell => ({name: 'Thirsk', kind: 'place', region: 'Solstheim, Hirstaang Forest', cell, at: [cell[0] * 8192 + 4096, cell[1] * 8192 + 4096, 600], interior: false, through: null});
  await scenario('the places picked in From and To are saved, the picked one of two', async () => {
    const ctx = page([route('path_1', 4)], memory());
    fill(ctx); tick(ctx, true, true, true);
    ctx.notePick(ctx.$('allfrom'), STONE);
    ctx.notePick(ctx.$('allto'), THIRSK([-20, 21]));
    ctx.notePick(ctx.$('allto'), THIRSK([-21, 22]));       // the second Thirsk of the list: the one picked last
    await ctx.close('alldlg');
    const want = [{field: 'from', name: 'Beast Stone', kind: 'landmark', region: null, cell: [-25, 20], at: [-200000, 170000], interior: false, through: null},
      {field: 'to', name: 'Thirsk', kind: 'place', region: 'Solstheim, Hirstaang Forest', cell: [-21, 22], at: [-167936, 184320], interior: false, through: null}];
    assert.deepStrictEqual(JSON.parse(JSON.stringify(ctx.posts[0][1].path.places)), want, 'the save\'s places');
    assert.deepStrictEqual(JSON.parse(JSON.stringify(ctx.paths[0].places)), want, 'on the path');
    for (const [, body] of ctx.posts.slice(1)) assert.deepStrictEqual(C.parseAwpoint(body.awpoint).places, want, 'the commit and the example carry them');
    assert(ctx.posts[2][1].awpoint.includes('# to place: Thirsk; cell -21 22; at -167936 184320; kind place; region Solstheim, Hirstaang Forest\n'));
  });
  await scenario('a picked place whose text is edited away is dropped', async () => {
    const ctx = page([route('path_1', 4)], memory());
    fill(ctx); tick(ctx, true, false, false);
    ctx.notePick(ctx.$('allfrom'), STONE);
    ctx.$('allfrom').value = 'Raven Rock';                   // typed over after the pick
    await ctx.close('alldlg');
    assert.strictEqual(ctx.posts[0][1].path.places, undefined, 'no place for a From that no longer names it');
    assert.strictEqual(ctx.paths[0].places, undefined);
    // the path's own pick stays while From holds it (a bracketed note of his own after it), and goes with a new From
    const p = ctx.paths[0];
    p.from = 'Beast Stone (from the north)'; p.places = [C.pickedPlace('from', STONE)];
    assert.strictEqual(C.pathPlaces(p).length, 1);
    p.from = 'Beasts Stone';
    assert.deepStrictEqual(C.pathPlaces(p), []);
  });
  // MAP-SAME-START-END-REFUSED-77: a loop out from the Ghostgate and back, From and To one place: all three steps are
  // done, the example is around-ghostgate, and the confirmation says it in the look-at tone, never the error colour
  await scenario('a loop with its start and end at one place', async () => {
    const ctx = page([route('path_1', 6)], memory());
    fill(ctx); tick(ctx, true, true, true);
    ctx.$('alltitle').value = ''; ctx.$('allfrom').value = 'Ghostgate'; ctx.$('allto').value = 'Ghostgate';
    await ctx.close('alldlg');
    assert.deepStrictEqual(ctx.posts.map(sent), [['/map-paths/save', 6], ['/map-inbox/path', 6], ['/map-inbox/example', 6]]);
    assert.deepStrictEqual([ctx.posts[2][1].start, ctx.posts[2][1].end], ['Ghostgate', 'Ghostgate']);
    assert.deepStrictEqual(ctx.said.pop(), ['Submitted: saved r192; committed paths/path-1.awpoint; example around-ghostgate (to look at: the start and the end are the same place)', 'look']);
    assert.strictEqual(C.exampleName('Ghostgate', 'ghostgate'), 'around-ghostgate');
    assert.deepStrictEqual([C.exampleTitle('Ghostgate ', 'ghostgate'), C.exampleTitle('Ghostgate', 'Ald-ruhn'), C.exampleTitle('?', '?')],
      ['Around Ghostgate', 'Ghostgate to Ald-ruhn', '? to ?']);
  });

  // MAP-SEA-ROCKS-DRAWN-AT-SEABED-77 (the second review): a path's From and To as typed are part of what is saved. The
  // .awpoint text leaves them out and a save sends them beside it, so the page compares them too, with what the save's
  // answer says its index line holds
  const titled = (from, to) => Object.assign(route('path_1', 4), {title: 'Balmora road'}, from ? {from} : {}, to ? {to} : {});
  // a titled path with no place picked, saved with From Balmora; only its From changed to Seyda Neen while the POST
  // waits: the POST is the old one (From Balmora), the path stays not saved, and a reload brings back Seyda Neen
  await scenario('only From changed while the save waits', async () => {
    const store = memory(), ctx = page([titled('Balmora')], store);
    const open = ctx.hold('/map-paths/save');
    const clicked = ctx.$('saveawpoint').onclick();
    ctx.$('pfrom').value = 'Seyda Neen'; ctx.setEnd('from');          // the From field changed, as the form does
    open(); await clicked;
    assert.deepStrictEqual(ctx.posts.map(([url, body]) => [url, body.from, body.path.from, body.path.title, body.path.points.length]),
      [['/map-paths/save', 'Balmora', 'Balmora', 'Balmora road', 4]], 'the old POST: the path as it was at the click');
    const live = ctx.paths[0];
    assert.deepStrictEqual([live.from, ctx.unsaved(live), ctx.leaving()], ['Seyda Neen', true, true], 'the new From kept, not saved, a warning');
    assert(/not saved yet/.test(ctx.said.find(s => /^saved /.test(s[0]))[0]), 'the save says the newer change is not saved');
    const again = page([], store);
    again.restoreOpen();
    assert.deepStrictEqual(again.paths.map(p => [p.name, p.title, p.from || null, p.points.length]), [['path_1', 'Balmora road', 'Seyda Neen', 4]],
      'a reload brings back the new From');
  });
  // nothing waiting: saved, then only its To typed: not saved, kept for a reload as the page goes away; saved again,
  // the save holds the new To and the path is saved
  await scenario('only To changed after the save', async () => {
    const store = memory(), ctx = page([titled('Balmora')], store);
    await ctx.$('saveawpoint').onclick();
    assert.strictEqual(ctx.unsaved(ctx.paths[0]), false, 'saved');
    ctx.$('pto').value = 'Pelagiad'; ctx.setEnd('to');
    assert.strictEqual(ctx.unsaved(ctx.paths[0]), true, 'a To typed since is not saved');
    ctx.listeners.pagehide();                                       // the page goes away a moment after the change
    const again = page([], store);
    again.restoreOpen();
    assert.deepStrictEqual(again.paths.map(p => [p.from, p.to]), [['Balmora', 'Pelagiad']], 'a reload brings back the To');
    await ctx.$('saveawpoint').onclick();
    assert.deepStrictEqual([ctx.posts[1][1].to, ctx.unsaved(ctx.paths[0])], ['Pelagiad', false], 'saved with it');
  });
  // what the save holds, not what was sent: its answer keeps another From (a line saved before), so the path is not saved
  await scenario('the save holds another From than the one sent', async () => {
    const ctx = page([titled('Seyda Neen')], memory());
    ctx.answer['/map-paths/save'] = body => Object.assign(answers['/map-paths/save'](body), {how: 'unchanged', from: 'Balmora'});
    await ctx.$('saveawpoint').onclick();
    assert.strictEqual(ctx.unsaved(ctx.paths[0]), true, 'not saved: its saved line keeps Balmora');
    assert(/its saved line keeps From Balmora and To \(none\), not the ones sent: not saved yet/.test(ctx.said.pop()[0]));
  });
  // a commit holds no From or To of the path: one with a From typed stays not saved, one without is saved
  await scenario('a commit holds no From or To', async () => {
    const ctx = page([titled('Balmora'), Object.assign(route('path_2', 4), {title: 'Ebonheart road'})], memory());
    for (const k of [0, 1]) { ctx.sel = k; ctx.$('commit').onclick(); await ctx.close('commitdlg'); }
    assert.deepStrictEqual([ctx.posts.length].concat(ctx.paths.map(p => ctx.unsaved(p))), [2, true, false]);
  });
  // a saved path opened again from the saved folder keeps the From it was saved with (its index line; the file leaves
  // it out), not the place worked out at that end, and is saved
  await scenario('a saved path opened again keeps its typed ends', async () => {
    const ctx = page([], memory());
    const file = C.awpointText(Object.assign(route('balmora_road', 4), {title: 'Balmora road'}));
    ctx.fetch = async () => ({ok: true, text: async () => file});
    ctx.loadText = (name, t) => { ctx.paths.push(C.awpointPath(t, 'x')); ctx.sel = ctx.paths.length - 1; };
    ctx.servedList.push({file: 'balmora_road.awpoint', from: 'Balmora', to: 'Pelagiad'});
    ctx.workedEnds = () => ({from: 'Pelagiad', to: 'Pelagiad', passes: []});      // the places at its two ends
    await ctx.openSaved('saved/balmora_road.awpoint');
    const p = ctx.paths[0];
    assert.deepStrictEqual([p.name, p.from, p.to, ctx.unsaved(p)], ['balmora_road', 'Balmora', undefined, false]);
  });

  // each dialog that sends, confirmed for one path, then opened again for another, filled in and cancelled with Escape
  // (the dialog keeps the earlier OK as its returnValue), and once more closed by a second Escape without the cancel
  // event, and by its Cancel button: exactly the POSTs of the first OK
  const dialogCase = async (name, id, open, fillIn, want) => scenario('Escape after an OK: ' + name, async () => {
    const ctx = page([route('path_1', 6), route('path_2', 4)], memory());
    ctx.sel = 0; open(ctx); fillIn(ctx, 0); await ctx.press(id, 'ok');
    const first = ctx.posts.map(([url]) => url);
    assert.deepStrictEqual(first, want, 'the OK sends');
    ctx.sel = 1;
    for (const shut of [c => c.escape(id), c => c.escape(id, false), c => c.press(id, 'cancel')]) {
      open(ctx); fillIn(ctx, 1); await shut(ctx);
    }
    assert.deepStrictEqual(ctx.posts.map(([url]) => url), first, 'a cancelled dialog sends nothing');
  });
  const allFill = (ctx, k) => {
    ctx.$('alltitle').value = k ? 'Ald-ruhn road' : 'Beast Stone to Thirsk'; ctx.$('allfrom').value = k ? 'Ald-ruhn' : 'Beast Stone';
    ctx.$('allto').value = k ? 'Ghostgate' : 'Thirsk'; tick(ctx, true, true, true);
  };
  await dialogCase('Submit all', 'alldlg', c => c.$('submitall').onclick(), allFill, ['/map-paths/save', '/map-inbox/path', '/map-inbox/example']);
  await dialogCase('Commit path', 'commitdlg', c => c.$('commit').onclick(), (c, k) => { c.$('commitnote').value = k ? 'the other one' : 'by the river'; }, ['/map-inbox/path']);
  await dialogCase('Save as an example', 'exdlg', c => c.$('example').onclick(), (c, k) => {
    c.$('exfrom').value = k ? 'Ald-ruhn' : 'Balmora'; c.$('exto').value = k ? 'Ghostgate' : 'Pelagiad'; c.$('extitle').value = '';
  }, ['/map-inbox/example']);
  await dialogCase('Propose this place', 'markdlg', c => c.markSpot(1000 + 500 * c.sel, 2000), (c, k) => { c.$('markpick').value = k ? 'MAPTEST-OTHER-77' : 'MAPTEST-NONE-77'; }, ['/map-inbox/place']);
  // the toolbar's buttons, run in the same page: switching tools and the names back and forth keeps a path that is not
  // saved (its points, its From, not saved, kept by this browser for a reload) and a saved one saved
  await scenario('switching tools keeps the edits', async () => {
    const store = memory(), ctx = page([Object.assign(route('path_1', 4), {title: 'Saved road'}), route('path_2', 3)], store);
    ctx.sel = 0; await ctx.$('saveawpoint').onclick();
    ctx.sel = 1; ctx.$('pfrom').value = 'Pelagiad'; ctx.setEnd('from');
    const tools = html.match(/\/\/ Map tools begin([\s\S]+?)\/\/ Map tools end/);
    assert(tools, 'map tools missing');
    const buttons = ['look', 'draw', 'assist', 'comment', 'mark', 'beside', 'hover'].map(tool => ({dataset: {tool, help: tool},
      getAttribute() { return tool; }, setAttribute(k, v) { this[k] = v; }}));
    ctx.form.toolicons = {querySelectorAll: () => buttons};
    ctx.cv = {classList: {toggle() {}}}; ctx.freehand = () => false;
    require('vm').runInContext(tools[1], ctx);
    const before = JSON.stringify(ctx.paths);
    for (const b of buttons.concat(buttons.slice().reverse())) { b.onfocus(); b.onclick(); b.onblur(); }
    assert.strictEqual(JSON.stringify(ctx.paths), before, 'the paths as they were');
    assert.deepStrictEqual([ctx.unsaved(ctx.paths[0]), ctx.unsaved(ctx.paths[1]), ctx.leaving()], [false, true, true]);
    ctx.listeners.pagehide();
    const again = page([], store);
    again.restoreOpen();
    assert.deepStrictEqual(again.paths.map(p => [p.name, p.from || null, p.points.length]), [['path_2', 'Pelagiad', 3]],
      'the path not saved comes back after a reload');
    // the message says which path a click goes on from, and where its last point is (MAP-DRAW-STRAY-FIRST-POINT-77)
    assert.match(again.said.pop()[0], /^restored 1 unsaved path kept by this browser.*; path_2 is selected, its last point in Bitter Coast Region: a click on the map goes on from there/);
  });
  await dialogCase('Leave the comment', 'commentdlg', c => c.openComment(null, 1000 + 500 * c.sel, 2000), (c, k) => { c.$('commenttext').value = k ? 'not this one' : 'a ramp here'; }, ['/map-inbox/comment']);
  assert.deepStrictEqual(failures, [], 'Submit all cases failed:\n' + failures.join('\n'));
})().then(() => console.log('submit all ok'), e => { console.error(e.message); process.exitCode = 1; });

// ---- Retire (MAP-PATH-PICK-AND-RETIRE-77): the page's own code between its Map retire marks. A click within 8
// pixels of a drawn line in Look picks the path (a saved one by its file, a committed one while the Inbox layer is on;
// one never saved says it has no file); Retire asks with the reason and acts on its OK alone; the copy open here goes
// with the file unless it has changes; a refusal changes nothing; Put back (the bar, and the Retired paths list)
// undoes it and opens the copy again ----
(async () => {
  const html = fs.readFileSync(path.join(kit, 'map.html'), 'utf8');
  const block = html.match(/\/\/ Map retire begins([\s\S]+?)\/\/ Map retire ends/);
  assert(block, 'the Retire code missing');
  for (const id of ['pickbar', 'picktext', 'pickretire', 'pickback', 'pickdrop', 'retireserved', 'retiredlg', 'retirewhat',
    'retiremore', 'retirewhy', 'retiredlist', 'retiredinfo'])
    assert(html.includes('id="' + id + '"'), id + ' missing');
  assert(/<input id="retirewhy"[^>]*required/.test(html), 'a reason is needed');
  assert(/\n {2}drawPick\(\);\n/.test(html.match(/\nfunction drawNow\(\) \{[\s\S]+?\n\}\n/)[0]), 'the pick is drawn');
  assert(html.includes("if (mode === 'look') { const hit = pathHit(px, py); if (hit || picked) pickPath(hit); return; }"), 'a click in Look picks');
  const failures = [];
  const scenario = async (name, f) => { try { await f(); } catch (e) { failures.push(name + ': ' + String(e.message).split('\n')[0]); } };
  const plain = v => JSON.parse(JSON.stringify(v));                    // the page's own objects, compared as data
  const loop = Array.from({length: 6}, (_, k) => ({g: [1000 + 100 * k, 2000, 0]}));     // on the screen: x 100 to 150, y -200
  const page = (opts = {}) => {
    const form = {}, posts = [], said = [], toasts = [], calls = [];
    const el = id => form[id] || (form[id] = {id, hidden: false, value: '', textContent: '', innerHTML: '', focus() {},
      querySelectorAll() { return (this.buttons = Array.from(String(this.innerHTML).matchAll(/data-k="(\d+)"/g), m => ({dataset: {k: m[1]}}))); }});
    const dialog = id => form[id] || (form[id] = {id, open: false, on: {}, addEventListener(k, f) { (this.on[k] = this.on[k] || []).push(f); },
      showModal() { this.open = true; }, fire(k, e) { return (this.on[k] || []).map(f => f(e)); }});
    form.served = {value: 'balmora_loop.awpoint'};
    const ctx = {
      paths: [{name: 'balmora_loop', title: 'Balmora loop', kind: 'manual', points: loop},
        {name: 'path_2', title: null, kind: 'manual', points: [{g: [5000, 5000, 0]}, {g: [5600, 5000, 0]}]}],
      sel: 1, selPt: -1, form, posts, said, toasts, calls,
      servedList: [{id: 'r001', file: 'balmora_loop.awpoint', title: 'Balmora loop', retired: null},
        {id: 'r000', file: 'old.awpoint', title: 'Old road', retired: {moved: 'retired/old.awpoint', at: '2026-12-27 10:00:00 UTC', why: 'wrong'}}],
      inbox: {items: [{kind: 'paths', file: 'path-20261228-050000.awpoint', title: null, points: [[9000, 9000, 0], [9500, 9000, 0]]}],
        retired: [{kind: 'examples', file: 'a-to-b.awpoint', moved: 'a-to-b.awpoint', at: '2026-12-28 01:00:00 UTC', why: 'twice'}]},
      layerOn: {on: id => id !== 'inbox' || opts.inbox !== false},
      sx: x => x / 10, sy: y => -y / 10, line: (pts, colour, width) => calls.push(['line', pts.length, colour, width]),
      savedStem: f => String(f).replace(/\.[^.]*$/, ''), unsaved: p => !!opts.changed && p.name === 'balmora_loop',
      remember() { calls.push(['remember']); }, changed() { calls.push(['changed']); }, draw() {}, esc: s => String(s),
      refreshServed: async () => { calls.push(['refreshServed']); }, loadServed: w => { calls.push(['loadServed', w]); },
      openSaved: async f => { calls.push(['openSaved', f]); },
      say: (t, tone) => { said.push([t, tone || false]); }, toast: (t, bad) => { toasts.push([t, !!bad]); },
      onOk: (id, act) => dialog(id).addEventListener('submit', e => e.submitter && e.submitter.value === 'ok' ? act() : undefined),
      $: id => /dlg$/.test(id) ? dialog(id) : el(id),
      post: async (url, body) => {
        posts.push([url, body]);
        if (opts.refuse) throw new Error(opts.refuse);
        return url === '/map-paths/retire' ? {ok: true, kind: body.kind, file: body.file, moved: body.kind + '/retired/' + body.file,
          id: body.kind === 'saved' ? 'r001' : null, title: null} : {ok: true, kind: body.kind, file: body.kind + '/' + body.file, id: null};
      }};
    require('vm').runInNewContext(block[1] + '\nthis.state = () => ({picked, retiring, lastRetired});', ctx);
    // the dialog's button VALUE pressed: its form submitted with that button, then the dialog closes
    ctx.press = value => {
      const d = dialog('retiredlg'), got = d.fire('submit', {submitter: {value}});
      d.open = false;
      return Promise.all(got.concat(d.fire('close', {})));
    };
    ctx.last = () => said[said.length - 1];
    return ctx;
  };
  await scenario('a click near a line picks it', async () => {
    const c = page();
    const hit = c.pathHit(125, -195);
    assert.deepStrictEqual([hit.kind, hit.file, hit.id, hit.open], ['saved', 'balmora_loop.awpoint', 'r001', 0]);
    assert.strictEqual(c.pathHit(125, -192).file, 'balmora_loop.awpoint', '8 pixels off still picks');
    assert.strictEqual(c.pathHit(125, -191), null, 'more than 8 pixels off: nothing');
    c.pickPath(hit);
    assert.deepStrictEqual([c.form.pickbar.hidden, c.form.picktext.textContent, c.form.pickretire.hidden, c.form.pickback.hidden, c.sel],
      [false, 'Picked: r001 Balmora loop (saved/balmora_loop.awpoint)', false, true, 0]);
    c.drawPick();
    assert.deepStrictEqual(plain(c.calls.filter(x => x[0] === 'line')), [['line', 6, '#ffffff', 5]], 'drawn white over it');
    const inbox = c.pathHit(925, -900);
    assert.deepStrictEqual([inbox.kind, inbox.file, inbox.open], ['paths', 'path-20261228-050000.awpoint', -1]);
    assert.strictEqual(page({inbox: false}).pathHit(925, -900), null, 'the Inbox layer off: its paths are not on the map');
    const fresh = c.pathHit(530, -500);
    assert.deepStrictEqual([fresh.kind, fresh.file, fresh.title], [null, null, 'path_2']);
    c.pickPath(fresh);
    assert(c.form.pickretire.hidden, 'nothing to retire');
    assert.deepStrictEqual(c.last(), ['path_2 is not saved: there is no file to retire', 'look']);
    c.form.pickretire.onclick();
    assert(!c.form.retiredlg.open, 'no question without a file');
    c.pickPath(null);
    assert(c.form.pickbar.hidden && c.state().picked === null, 'a click on nothing lets it go');
  });
  await scenario('Retire asks with its reason, acts on its OK alone, and Put back undoes it', async () => {
    const c = page(), d = () => c.form.retiredlg;
    c.pickPath(c.pathHit(125, -200));
    c.form.pickretire.onclick();
    assert(d().open);
    assert.strictEqual(c.form.retirewhat.textContent, 'r001 Balmora loop (saved/balmora_loop.awpoint)');
    assert.match(c.form.retiremore.textContent, /into saved\/retired\/ .*nothing is deleted, and Put back brings it home/);
    c.form.retirewhy.value = 'a stray first point';
    await c.press('cancel');
    c.form.pickretire.onclick();
    assert.strictEqual(c.form.retirewhy.value, '', 'asked afresh');
    c.form.retirewhy.value = '   ';
    await c.press('ok');
    assert.deepStrictEqual(c.last(), ['say why it is retired: the reason is kept with it', true]);
    c.form.pickretire.onclick(); c.form.retirewhy.value = 'a stray first point';
    d().open = false; d().fire('close', {});                         // Escape
    await c.press('ok');                                             // an OK left over from before: nothing to send
    assert.deepStrictEqual(c.posts, [], 'Cancel, Escape and no reason send nothing');
    c.form.pickretire.onclick(); c.form.retirewhy.value = 'a stray first point';
    await c.press('ok');
    assert.deepStrictEqual(plain(c.posts), [['/map-paths/retire', {kind: 'saved', file: 'balmora_loop.awpoint', why: 'a stray first point'}]]);
    assert.deepStrictEqual(Array.from(c.paths, p => p.name), ['path_2'], 'its copy open here went with it');
    assert(c.calls.some(x => x[0] === 'remember'), 'the page\'s Undo brings the copy back too');
    assert.deepStrictEqual([c.sel, c.form.pickbar.hidden, c.form.picktext.textContent, c.form.pickback.hidden, c.form.pickretire.hidden],
      [0, false, 'Retired: r001 Balmora loop (saved/balmora_loop.awpoint)', false, true]);
    assert.deepStrictEqual(c.last(), ['retired r001 Balmora loop (saved/balmora_loop.awpoint): moved to saved/retired/balmora_loop.awpoint. Put back brings it home.', 'look']);
    assert(c.calls.some(x => x[0] === 'refreshServed') && c.calls.some(x => x[0] === 'loadServed' && x[1] === 'inbox'), 'the lists read again');
    await c.form.pickback.onclick();
    assert.deepStrictEqual(plain(c.posts[1]), ['/map-paths/put-back', {kind: 'saved', file: 'balmora_loop.awpoint'}]);
    assert(c.form.pickbar.hidden, 'the bar goes');
    assert.deepStrictEqual(plain(c.calls.filter(x => x[0] === 'openSaved')), [['openSaved', 'balmora_loop.awpoint']], 'opened here again');
    assert.deepStrictEqual(c.last(), ['put back r001 Balmora loop (saved/balmora_loop.awpoint): saved/balmora_loop.awpoint is where it was', 'look']);
  });
  await scenario('a copy with changes stays open; a refusal changes nothing', async () => {
    const c = page({changed: true});
    c.pickPath(c.pathHit(125, -200)); c.form.pickretire.onclick(); c.form.retirewhy.value = 'redrawn';
    await c.press('ok');
    assert.deepStrictEqual(Array.from(c.paths, p => p.name), ['balmora_loop', 'path_2']);
    assert.match(c.last()[0], /; its copy here has changes since it was saved and stays open\. Put back brings it home\.$/);
    assert.strictEqual(c.state().lastRetired.reopen, false, 'Put back opens no second copy');
    const r = page({refuse: 'a file of that name is in the folder again'});
    r.pickPath(r.pathHit(125, -200)); r.form.pickretire.onclick(); r.form.retirewhy.value = 'x';
    await r.press('ok');
    assert.deepStrictEqual(Array.from(r.paths, p => p.name), ['balmora_loop', 'path_2']);
    assert.deepStrictEqual(r.last(), ['not retired: a file of that name is in the folder again', true]);
    assert.deepStrictEqual([r.form.pickbar.hidden, r.form.pickback.hidden, r.state().lastRetired], [false, true, null], 'still picked, nothing to put back');
  });
  await scenario('the Retired paths list and the Retire beside Load', async () => {
    const c = page();
    c.renderRetired();
    assert.match(c.form.retiredinfo.textContent, /^2 retired/);
    assert.deepStrictEqual(Array.from(c.form.retiredlist.innerHTML.matchAll(/<div title="([^"]+)">([^<]+) <button/g), m => [m[1], m[2]]),
      [['retired 2026-12-28 01:00:00 UTC: twice', 'a-to-b.awpoint (examples/a-to-b.awpoint)'],
        ['retired 2026-12-27 10:00:00 UTC: wrong', 'r000 Old road (saved/old.awpoint)']], 'the newest first, each with when and why');
    await c.form.retiredlist.buttons[1].onclick();
    assert.deepStrictEqual(plain(c.posts), [['/map-paths/put-back', {kind: 'saved', file: 'old.awpoint'}]]);
    assert(!c.calls.some(x => x[0] === 'openSaved'), 'not open before: not opened');
    c.form.served.value = 'old.awpoint'; c.form.retireserved.onclick();
    assert(!c.form.retiredlg.open, 'a retired one is not offered');
    c.form.served.value = 'balmora_loop.awpoint'; c.form.retireserved.onclick();
    assert(c.form.retiredlg.open);
    assert.strictEqual(c.form.retirewhat.textContent, 'r001 Balmora loop (saved/balmora_loop.awpoint)');
    const none = page();
    none.servedList = []; none.inbox = null; none.renderRetired();
    assert.deepStrictEqual([none.form.retiredinfo.textContent, none.form.retiredlist.innerHTML], ['', 'None retired.']);
  });
  assert.deepStrictEqual(failures, [], 'Retire cases failed:\n' + failures.join('\n'));
})().then(() => console.log('retire ok'), e => { console.error(e.message); process.exitCode = 1; });

// ---- the Live walk (SERIAL-LOG-STREAM-77; docs/EXPERIMENTAL-SERIAL.md "Live walk on the Toolkit map"): the page's own
// reader and poll on a file handle and a clock of the test's. The session and build of the first sample read stay
// pinned until Live walk is chosen again; a newest sample that goes back stops the walk; a sample changed within the
// same millisecond is drawn; every sample more than five seconds from the clock is dropped ----
(async () => {
  const html = fs.readFileSync(path.join(kit, 'map.html'), 'utf8');
  const block = html.match(/(\/\/ A player-selected, append-only position file[\s\S]+?)\n\/\/ ---- runs \(trail\.json/);
  assert(block, 'the Live walk code missing');
  const failures = [];
  const scenario = async (name, f) => { try { await f(); } catch (e) { failures.push(name + ': ' + String(e.message).split('\n')[0]); } };
  const sample = (fields = {}) => JSON.stringify(Object.assign({format: 'aw-live-position-1', session: 'a', build: 'X',
    time_ms: 9999, ticks: 100, global: [1, 3, 4], heading: 90, scene: 'ext'}, fields)) + '\n';
  const settle = () => new Promise(r => setImmediate(r));
  const page = () => {
    const el = {liveWalk: {textContent: 'Live walk'}, liveStatus: {textContent: ''}};
    const c = {text: '', clock: 10000, timers: [], draws: 0, el};
    c.handle = {getFile: async () => { const t = c.text; return {size: t.length, slice: s => ({text: async () => t.slice(s)})}; }};
    const box = {$: id => el[id], view: {s: 1}, draw: () => { c.draws++; }, centreOn: () => { c.draws++; },
      sx: x => x, sy: y => y, ctx: new Proxy({}, {get: () => () => {}, set: () => true}),
      window: {showOpenFilePicker: async () => [c.handle]}, Date: {now: () => c.clock},
      setTimeout: f => c.timers.push(f), clearTimeout: () => {}};
    require('vm').runInNewContext(block[1] + '\nthis.trail = () => liveTrail;', box);
    c.choose = async () => { await el.liveWalk.onclick(); await settle(); await settle(); };
    c.poll = async () => { const f = c.timers.shift(); assert(f, 'no read waiting: ' + el.liveStatus.textContent); f(); await settle(); await settle(); };
    c.globals = () => JSON.parse(JSON.stringify(box.trail().map(p => p.global)));
    c.stopped = () => /^Live walk stopped/.test(el.liveStatus.textContent) && el.liveWalk.textContent === 'Live walk' && !box.trail().length;
    return c;
  };
  await scenario('a replaced session stops the walk until Live walk is chosen again', async () => {
    const c = page();
    c.text = sample();                                                     // session a, ticks 100, 9999 ms
    await c.choose();
    assert.deepStrictEqual(c.globals(), [[1, 3, 4]]);
    c.text = sample({session: 'b', ticks: 1, time_ms: 10000, global: [7, 8, 9]});   // the file now holds session b
    await c.poll();
    assert(c.stopped(), 'it followed the other session: ' + c.el.liveStatus.textContent);
    assert(/Session changed/.test(c.el.liveStatus.textContent), c.el.liveStatus.textContent);
    assert.strictEqual(c.timers.length, 0, 'it reads on after the stop');
    await c.choose();                                                      // chosen again: b is followed
    assert.deepStrictEqual(c.globals(), [[7, 8, 9]]);
    assert(!c.stopped(), c.el.liveStatus.textContent);
  });
  await scenario('another build of the session stops it', async () => {
    const c = page();
    c.text = sample(); await c.choose();
    c.text = sample({build: 'Y', ticks: 101, time_ms: 10000}); await c.poll();
    assert(c.stopped(), 'it followed the other build: ' + c.el.liveStatus.textContent);
  });
  await scenario('two sessions in one read stop it', async () => {
    const c = page();
    c.text = sample() + sample({session: 'b', ticks: 1, time_ms: 10000}); await c.choose();
    assert(c.stopped(), c.el.liveStatus.textContent);
  });
  await scenario('a sample changed within the same millisecond is drawn', async () => {
    const c = page();
    c.text = sample({session: 'b', ticks: 1, time_ms: 10000, global: [1, 3, 4]}); await c.choose();
    const drawn = c.draws;
    c.text = sample({session: 'b', ticks: 2, time_ms: 10000, global: [2, 3, 4]}); await c.poll();
    assert.deepStrictEqual(c.globals(), [[2, 3, 4]], 'the trail kept the sample before');
    assert(/2 3 4/.test(c.el.liveStatus.textContent), c.el.liveStatus.textContent);
    assert(c.draws > drawn, 'not drawn again');
    const again = c.draws; await c.poll();                                 // nothing new: not drawn again
    assert.strictEqual(c.draws, again, 'drawn again with nothing new');
  });
  await scenario('a newest sample that goes back stops it', async () => {
    const c = page();
    c.text = sample({ticks: 5, time_ms: 9000}); await c.choose();
    c.text = sample({ticks: 3, time_ms: 9500, global: [5, 5, 5]}); await c.poll();
    assert(c.stopped(), 'it went back in ticks and was followed: ' + c.el.liveStatus.textContent);
    const d = page();
    d.text = sample({ticks: 5, time_ms: 9000}); await d.choose();
    d.text = sample({ticks: 6, time_ms: 8000, global: [5, 5, 5]}); await d.poll();
    assert(d.stopped(), 'it went back in time and was followed: ' + d.el.liveStatus.textContent);
  });
  await scenario('every sample over five seconds from the clock is dropped', async () => {
    const c = page();
    c.text = sample({ticks: 1, time_ms: 1000, global: [0, 0, 0]}) + sample({ticks: 2, time_ms: 9800, global: [10, 0, 0]});
    await c.choose();
    assert.deepStrictEqual(c.globals(), [[10, 0, 0]], 'a point 9000 ms old kept');
    c.text += sample({ticks: 3, time_ms: 10000, global: [20, 0, 0]});
    c.clock = 15000; await c.poll();                                       // 9800 is 5200 ms old now, 10000 is 5000
    assert.deepStrictEqual(c.globals(), [[20, 0, 0]]);
  });
  await scenario('a row ahead of the clock is flagged and shows nothing of its own', async () => {
    // the review's case: the clock at 10000 ms, a fresh row (ticks 100, 9999 ms, x 10, HP 90), then one 5001 ms ahead
    // (ticks 101, 15001 ms, x 11, HP 3): the trail, the marker and every value of the status are the fresh row's, and
    // the row ahead is said as clock skew; at 15000 ms (5000 ahead, within) both are in and the newest is shown
    const c = page();
    c.text = sample({ticks: 100, time_ms: 9999, global: [10, 0, 0], health: 90}) +
      sample({ticks: 101, time_ms: 15001, global: [11, 0, 0], health: 3});
    await c.choose();
    const shown = c.el.liveStatus.textContent;
    assert.deepStrictEqual(c.globals(), [[10, 0, 0]], 'the row ahead drawn');
    assert(/10 0 0/.test(shown) && /HP 90/.test(shown), 'the status is not the drawn row: ' + shown);
    assert(!/11 0 0/.test(shown) && !/HP 3\b/.test(shown), 'the status shows the row ahead: ' + shown);
    assert(/clock skew/.test(shown), 'the row ahead not said: ' + shown);
    const d = page();
    d.text = sample({ticks: 100, time_ms: 9999, global: [10, 0, 0], health: 90}) +
      sample({ticks: 101, time_ms: 15000, global: [11, 0, 0], health: 3});
    await d.choose();
    assert.deepStrictEqual(d.globals(), [[10, 0, 0], [11, 0, 0]]);
    assert(/11 0 0/.test(d.el.liveStatus.textContent) && /HP 3\b/.test(d.el.liveStatus.textContent) &&
      !/clock skew/.test(d.el.liveStatus.textContent), d.el.liveStatus.textContent);
    const e = page();                                                      // the row ahead alone: no position shown
    e.text = sample({ticks: 101, time_ms: 15001, global: [11, 0, 0], health: 3}); await e.choose();
    assert.deepStrictEqual(e.globals(), []);
    assert(/ahead of this clock/.test(e.el.liveStatus.textContent) && !/11 0 0|HP 3\b/.test(e.el.liveStatus.textContent),
      e.el.liveStatus.textContent);
    const f = page();                                                      // rows on both sides of both bounds
    f.text = [[1, 4999, 1, 50], [2, 5000, 2, 60], [3, 15000, 3, 70], [4, 15001, 4, 80]]
      .map(([ticks, time_ms, x, health]) => sample({ticks, time_ms, global: [x, 0, 0], health})).join('');
    await f.choose();
    assert.deepStrictEqual(f.globals(), [[2, 0, 0], [3, 0, 0]], '5000 ms back and ahead are in, 5001 is not');
    const fs_ = f.el.liveStatus.textContent;
    assert(/3 0 0/.test(fs_) && /HP 70/.test(fs_) && /clock skew/.test(fs_) && !/4 0 0|HP 80/.test(fs_), fs_);
    // the guards still hold after a row ahead: the file now holding another session stops the walk; in another walk a
    // newest row before the row ahead (in ticks) stops it too
    f.text = sample({session: 'b', ticks: 5, time_ms: 10000}); await f.poll();
    assert(f.stopped() && /Session changed/.test(f.el.liveStatus.textContent), f.el.liveStatus.textContent);
    const g = page();
    g.text = sample({ticks: 100, time_ms: 9999}) + sample({ticks: 101, time_ms: 15001}); await g.choose();
    g.text = sample({ticks: 99, time_ms: 10000}); await g.poll();
    assert(g.stopped() && /Went back/.test(g.el.liveStatus.textContent), g.el.liveStatus.textContent);
  });
  await scenario('the health the serial writer sends is shown as it is, never made up', async () => {
    // fixture.live: position files written by tools/aw_serial_run.py's own state() and sample() from a guest's state
    // replies (health "CURRENT MAXIMUM", each to one decimal or ?), read by the page's pollLive and liveRead at 10000 ms
    const live = fixture.live, dot = ' \u00b7 ';
    if (!live) { console.log('live walk: no serial writer fixture (Linux only)'); return; }
    const shown = async text => { const c = page(); c.text = text; await c.choose(); return c.el.liveStatus.textContent; };
    assert.match(live.mixed, /"health":"90\.0 100\.0"/, 'not the writer\'s health');
    assert.strictEqual(await shown(live.mixed), ['a', 'ext', '10 0 0', 'HP 90.0/100.0',
      'clock skew: 1 newer sample ahead of this clock left out'].join(dot), 'the fresh row with its HP, none of the row ahead');
    assert.strictEqual(await shown(live.zero), ['a', 'ext', '12 0 0', 'HP 0.0/100.0'].join(dot));
    assert.strictEqual(await shown(live.unknown_maximum), ['a', 'ext', '13 0 0', 'HP 90.0/?'].join(dot), 'the maximum made up');
    assert.strictEqual(await shown(live.unknown), ['a', 'ext', '14 0 0'].join(dot), 'an HP made up');
    assert.strictEqual(await shown(live.none), ['a', 'ext', '15 0 0'].join(dot), 'an HP made up');
    assert.strictEqual(await shown(live.ahead), 'a' + dot + 'clock skew: the newest sample is 5001 ms ahead of this clock',
      'something of the row ahead shown');
    assert.strictEqual(await shown(sample({ticks: 1, time_ms: 10000, global: [1, 0, 0], health: 0})),
      ['a', 'ext', '1 0 0', 'HP 0'].join(dot), 'a plain numeric zero, as older files have it');
  });
  await scenario('a file of stale samples only shows none and says so', async () => {
    const c = page();
    c.text = sample({time_ms: 1000}); await c.choose();
    assert.deepStrictEqual(c.globals(), []);
    assert(/stale/.test(c.el.liveStatus.textContent), c.el.liveStatus.textContent);
    assert(!c.stopped() && c.timers.length === 1, 'it stopped reading');
    c.text += sample({ticks: 101, time_ms: 9990}); await c.poll();
    assert.deepStrictEqual(c.globals(), [[1, 3, 4]]);
  });
  assert.deepStrictEqual(failures, [], 'Live walk cases failed:\n' + failures.join('\n'));
})().then(() => console.log('live walk ok'), e => { console.error(e.message); process.exitCode = 1; });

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
  for (const k of ['title', 'name', 'colour', 'note', 'points', 'notes', 'nodes', 'decks', 'point_comments', 'find', 'followground', 'head', 'uses', 'places'])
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
// the library's names as map_paths.example_name makes them, a loop's around-PLACE included (MAP-SAME-START-END-REFUSED-77)
if (fixture.example_names) {
  assert(fixture.example_names.some(([a, b, , same]) => same) && fixture.example_names.some(([a, b, , same]) => !same));
  for (const [a, b, name, same] of fixture.example_names) {
    assert.strictEqual(C.exampleName(a, b), name, 'the page names the example ' + JSON.stringify([a, b]) + ' as the server does');
    assert.strictEqual(C.samePlace(a, b), same, 'one place: ' + JSON.stringify([a, b]));
    assert(/^[A-Za-z0-9_-]{1,39}$/.test(name), name);
  }
}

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

// A sheet's rectangular mesh joins its neighbours without a grid. Keep individual picks and the rocks above it.
{
  const draws = [], ctx = {beginPath() { this.parts = 0; }, moveTo() { this.parts++; }, lineTo() {}, closePath() {},
    fill() { draws.push(['fill', this.fillStyle, this.parts]); }, stroke() { draws.push(['stroke', this.strokeStyle]); },
    fillRect() { draws.push(['rect', this.fillStyle]); }, setLineDash() {}};
  function piece(id, ref, x) {
    return {kind: 'ground', id, ref, top: 4, bottom: -4, box: [x, 0, x + 256, 512],
      poly: [[x, 0], [x + 256, 0], [x + 256, 512], [x, 512]]};
  }
  const ice = piece('Terrain_BM_icelayer_09', 8399306, 0), next = piece('terrain_bm_icelayer_01', 2, 256);
  const scum = piece('terrain_bc_scum_01', 208301, 512), chunk = piece('terrain_bm_icechunk_01', 4, 768);
  const rock = {...piece('terrain_rock_01', 5, 0), kind: 'rock', top: 2};
  ice.hit = ice.poly.slice();
  const flat = [ice, next, scum, chunk];
  assert.strictEqual(C.drawObjects(ctx, [rock, ...flat, piece('rug_01', 6, 9000)], (x, y) => [x, y],
    [0, 0, 1024, 512], 1, {edge: true}), 5);
  assert.deepStrictEqual(draws, [['fill', ice.style.fill, 2], ['fill', scum.style.fill, 1], ['fill', chunk.style.fill, 1],
    ['fill', rock.style.fill, 1], ['stroke', rock.style.edge]], 'one tint per material, edges only on the rock');
  assert.strictEqual(new Set(flat.map(o => o.style.fill)).size, 3);
  for (const o of [...flat, ...['furn_mist_01', 'furn_rug_01', 'barnacle_01'].map(id => piece(id, 9, 0))]) {
    const style = C.objectStyle(o), alpha = Number(style.fill.split(',').pop().slice(0, -1));
    assert(style.fill.startsWith('rgba(') && alpha > 0 && alpha < 0.5 && !style.edge, o.id);
  }
  assert.strictEqual(ice.style.label, 'Ice sheet');
  assert.strictEqual(scum.style.label, 'Swamp scum on the water');
  assert.strictEqual(C.objectAt(flat, 100, 100).ref, 8399306);
  assert.strictEqual(C.objectAt(flat, 300, 100).ref, 2);
  assert.deepStrictEqual(C.crossings([[1, 100, 4], [1000, 100, 4]], flat), []);
  // a rock standing in the water is drawn by its squares in the solids pass, over the ground's tint: a scum sheet over
  // the water around a sea stack never hides it
  draws.length = 0;
  const stack = {kind: 'rock', id: 'terrain_rock_bc_09', ref: 7, top: 300, bottom: -400, box: [512, 0, 544, 32],
    poly: [[512, 0], [544, 0], [544, 32], [512, 32]], band: C.bandField([512, 0, 16, 2, 2, 0, 0, 2, 0, 1, 0, 2, 0])};
  assert.strictEqual(C.drawObjects(ctx, [stack, scum], (x, y) => [x, y], [0, 0, 1024, 512], 1, {edge: true}), 2);
  assert.deepStrictEqual(draws, [['fill', scum.style.fill, 1], ['rect', stack.style.fill], ['rect', stack.style.fill]]);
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
  for (const [name, points] of Object.entries(fx.paths)) {
    assert.deepStrictEqual(C.crossings(points, rows), fx.hits[name], 'the crossing check agrees: ' + name);
    assert.deepStrictEqual(C.crossings(points, rows, {index: false}), fx.hits[name], 'testing every object agrees: ' + name);
  }
  // the index keeps the answer: a seeded world of rocks, buildings, doors, lava, ground and open kinds, on and across
  // the index's squares (2048 units), one object larger than its wide limit, one without a box, a leg across most of
  // the map, a leg of no length, the same list asked again (the index kept) and grown (built again)
  {
    let seed = 7;
    const rand = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
    const kinds = ['rock', 'building', 'door', 'lava', 'ground', 'tree', 'switch', 'other', 'rock', 'building'];
    const world = [];
    for (let i = 0; i < 3000; i++) {
      const x = -20000 + rand() * 40000, y = -20000 + rand() * 40000, w = 8 + rand() * (rand() < 0.05 ? 6000 : 500), h = 8 + rand() * 500;
      const kind = kinds[Math.floor(rand() * kinds.length)];
      const poly = [[x, y], [x + w, y], [x + w * 0.8, y + h], [x, y + h * 0.7]];
      const o = {kind, id: kind + '_' + i, ref: i + 1, top: Math.round(rand() * 900 - 100), bottom: Math.round(-300 + rand() * 250), poly,
        box: [x, y, x + w, y + h], hit: poly, hitbox: [x, y, x + w, y + h], solid: rand() < 0.9, gate: false, title: null};
      if (rand() < 0.15) { const hx = x + w / 3, hy = y + h / 3; o.hit = [[hx, hy], [hx + w / 4, hy], [hx + w / 4, hy + h / 4], [hx, hy + h / 4]]; o.hitbox = [hx, hy, hx + w / 4, hy + h / 4]; }
      if (rand() < 0.05) { o.box[0] = Math.floor(o.box[0] / 2048) * 2048; o.poly[0][0] = o.box[0]; }       // on a square's edge
      world.push(o);
    }
    const huge = {kind: 'rock', id: 'huge', ref: 9001, top: 900, bottom: -500, poly: [[-200000, -50], [200000, -50], [200000, 50], [-200000, 50]],
      box: [-200000, -50, 200000, 50], hit: null, hitbox: null, solid: true, title: null};
    huge.hit = huge.poly;
    const odd = {kind: 'building', id: 'no_box', ref: 9002, top: 400, bottom: 0, poly: [[100, 100], [300, 100], [300, 300]], box: [NaN, 100, 300, 300], hit: null, hitbox: null, solid: true};
    odd.hit = odd.poly;
    const objs = world.concat([huge]);
    let found = 0;
    for (let p = 0; p < 60; p++) {
      const pts = [];
      let px = -18000 + rand() * 36000, py = -18000 + rand() * 36000;
      for (let k = 0; k < 2 + Math.floor(rand() * 20); k++) {
        pts.push([Math.round(px), Math.round(py), Math.round(rand() * 600 - 200)]);
        if (rand() < 0.1) pts.push(pts[pts.length - 1].slice());                      // a leg of no length
        px += (rand() - 0.5) * (rand() < 0.1 ? 30000 : 3000); py += (rand() - 0.5) * 3000;
      }
      const want = C.crossings(pts, objs, {index: false}), got = C.crossings(pts, objs);
      assert.deepStrictEqual(got, want, 'the index changes nothing: path ' + p);
      found += want.length;
    }
    assert(found > 100, 'the seeded paths do run into objects: ' + found);
    const across = [[-150000, 0, 0], [150000, 10, 0]];                                // a leg over more squares than the index walks
    assert.deepStrictEqual(C.crossings(across, objs), C.crossings(across, objs, {index: false}));
    const short = [[150, 50, 50], [250, 350, 50]];
    assert.deepStrictEqual(C.crossings(short, [odd]), C.crossings(short, [odd], {index: false}), 'an object whose box is not numbers');
    assert.strictEqual(C.crossings(short, [odd]).length, 1, 'tested on every leg, as before');
    const grown = objs.slice(0, 1000);
    const pts = [[-20000, -20000, 0], [20000, 20000, 0], [-20000, 20000, 0]];
    const first = C.crossings(pts, grown);
    assert.deepStrictEqual(C.crossings(pts, grown), first, 'asked again');
    grown.push(...objs.slice(1000));
    assert.deepStrictEqual(C.crossings(pts, grown), C.crossings(pts, grown, {index: false}), 'a list grown since: its index built again');
    // a leg reads only the objects near it: 50,000 objects far off a path of 98 points, each read of an object's kind
    // counted; the first check reads each once (the index), the next ones none (testing every object reads each
    // several times on every leg, millions in all)
    let reads = 0;
    const far = [];
    for (let i = 0; i < 50000; i++) {
      const x = 60000 + (i % 250) * 800, y = -100000 + Math.floor(i / 250) * 1000, o = {id: 'rock_' + i, ref: i + 1, top: 600, bottom: -50,
        poly: [[x, y], [x + 300, y], [x + 300, y + 300], [x, y + 300]], box: [x, y, x + 300, y + 300], hitbox: [x, y, x + 300, y + 300], solid: true};
      o.hit = o.poly;
      Object.defineProperty(o, 'kind', {get() { reads++; return 'rock'; }});
      far.push(o);
    }
    const walk = Array.from({length: 98}, (_, k) => [k * 300, (k % 5) * 120, 100]);
    assert.deepStrictEqual(C.crossings(walk, far), []);
    assert.strictEqual(reads, far.length, 'the index reads each object once');
    reads = 0;
    assert.deepStrictEqual(C.crossings(walk, far), []);
    assert.strictEqual(reads, 0, 'the next check reads no object off the way');
    walk[40][1] += 900;                                                            // a point dragged: the same list
    assert.deepStrictEqual(C.crossings(walk, far), []);
    assert.strictEqual(reads, 0);
  }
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
  // an object whose collision reaches past its drawn shape is drawn while only its collision is on the screen, and
  // picked there
  const wide = Object.assign({}, tent, {poly: [[32950, 350], [33050, 350], [33050, 450], [32950, 450]], box: [32950, 350, 33050, 450],
    hit: [[32800, 200], [33200, 200], [33200, 600], [32800, 600]], hitbox: [32800, 200, 33200, 600], style: null});
  assert.strictEqual(C.drawObjects(dctx, [wide], (x, y) => [x / 4, y / 4], [32700, 0, 32900, 1000], 4, {edge: true}), 1,
    'its collision on the screen: drawn');
  assert.strictEqual(C.objectAt([wide], 32820, 220), wide, 'picked where its collision reaches past its drawn shape');
  assert.strictEqual(C.objectAt([wide], 32700, 220), null);
  // a rock standing in the water (tools/game_map.py sea_band): its squares at the water line, drawn and picked; its
  // foot on the land under the water in the seabed layer only, faint and dashed
  assert.strictEqual(C.SWIM_DEPTH, 66.5);
  const stack = rows.find(o => o.id === 'terrain_rock_t_sea');
  assert(stack.band && stack.band.runs.length > 0 && stack.band.runs.every(r => r[3] === 300), 'the stack carries its squares, each run its cell\'s water');
  assert.strictEqual(rows.find(o => o.id === 'terrain_rock_t_01').band, null, 'a rock on the land carries none');
  assert(!rows.some(o => o.id === 'terrain_rock_t_reef'), 'a reef under the swimmer\'s reach is not among the objects');
  const squares = [], bctx = {fillRect: (x, y, w, h) => squares.push([x, y, w, h]), beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, fill() {}, stroke() {}};
  assert.strictEqual(C.drawObjects(bctx, [stack], (x, y) => [x / 4, -y / 4], [40000, 0, 44000, 1000], 4, {edge: true}), 1);
  assert.strictEqual(squares.length, stack.band.runs.length, 'a square of the screen per run');
  assert(squares.every(([x, y, w, h]) => w >= 1 && h >= 1 && Number.isFinite(x) && Number.isFinite(y)));
  assert.strictEqual(C.objectAt([stack], 42000, 400), stack);
  assert.strictEqual(C.objectAt([stack], 42000, 560), null, 'over its foot: nothing picked');
  assert(C.bandHolds(stack.band, 42000, 400) && !C.bandHolds(stack.band, 42150, 400));
  const bed = C.objectRows(fx.seabed), seabedOps = [];
  assert.deepStrictEqual(bed.map(o => [o.kind, o.ref]), [['seabed', 128], ['seabed', 129], ['seabed', 130]]);
  const sctx = {save() {}, restore() {}, beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, lineWidth: 0,
    setLineDash(d) { seabedOps.push(['dash', d]); }, fill() { seabedOps.push(['fill', this.fillStyle]); }, stroke() { seabedOps.push(['stroke', this.strokeStyle]); }};
  assert.strictEqual(C.drawSeabed(sctx, bed, (x, y) => [x / 4, -y / 4], [40000, 0, 46000, 1000], 4), 2);
  assert.deepStrictEqual(seabedOps.slice(0, 3), [['dash', [4, 4]], ['fill', C.SEABED_STYLE.fill], ['stroke', C.SEABED_STYLE.edge]]);
  assert.deepStrictEqual(C.crossings(fx.paths['swum past the sea stack, over its foot'], bed), [],
    'the seabed rows, kind seabed, are no wall: nothing in the way (they are never given to the check)');
  // a rock across two cells of different water: each run carries its own cell's water, and a swim at the lake's
  // surface on its side of the line runs into it both ways; by one water for the whole rock it passed
  const across = rows.find(o => o.id === 'terrain_rock_t_xcell');
  assert.deepStrictEqual([...new Set(across.band.runs.map(r => r[3]))].sort((p, q) => p - q), [0, 150]);
  for (const name of ['swum into the box across two cells', 'swum into the box across two cells, back']) {
    assert.deepStrictEqual(C.crossings(fx.paths[name], rows).map(h => [h.ref, h.why, h.inside]), [[130, 'runs into', 288]], name);
  }
  const oneWater = Object.assign({}, across, {band: Object.assign({}, across.band, {runs: across.band.runs.map(r => [r[0], r[1], r[2], 0])})});
  assert.deepStrictEqual(C.crossings(fx.paths['swum into the box across two cells'], [oneWater]), [], 'by the reference\'s water alone: missed');
  // a point on any side of a square is held, its north and east sides alike (map_paths.band_holds)
  const strip = C.bandField([0, 0, 16, 4, 1, 0, 0, 4, 0]);
  for (const [x, y] of [[32, 16], [32, 0], [0, 8], [64, 8], [64, 16], [0, 0]]) assert(C.bandHolds(strip, x, y), 'on its side: ' + x + ' ' + y);
  assert(!C.bandHolds(strip, 64.5, 8) && !C.bandHolds(strip, 32, 16.5) && !C.bandHolds(strip, -0.5, 8));
  // a run crossed squarely counts from INSIDE_MIN on: one square, 16 units, is in the way; 10 units in it are not
  const fin = {kind: 'rock', id: 'fin', ref: 7, top: 100, bottom: -300, gate: false, deck: false, stair: false, solid: true,
    box: [0, 0, 16, 64], hitbox: [0, 0, 16, 64], poly: [[0, 0], [16, 0], [16, 64], [0, 64]], band: C.bandField([0, 0, 16, 1, 4, 0, 0, 1, 0, 1, 0, 1, 0, 2, 0, 1, 0, 3, 0, 1, 0])};
  assert.deepStrictEqual(C.crossings([[-100, 24, 0], [100, 24, 0]], [fin]).map(h => h.inside), [16]);
  assert.deepStrictEqual(C.crossings([[-100, 24, 0], [10, 24, 0]], [fin]), []);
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
  // the names beside the index (map_paths.place_extras): the regions' own names, the islands, the named landmarks; and
  // the lookups on the index with them, a qualified field and a title's first word read as map_paths reads them
  const X = P.extras, rows2 = C.placeIndexRows(X.value);
  assert.deepStrictEqual(J(C.placeExtras(rows2, X.places)), X.extras, 'placeExtras as map_paths.place_extras');
  assert.deepStrictEqual(J(C.placeExtras(rows2, null)), X.bare);
  assert.deepStrictEqual(J(C.placeExtras(C.placesFromMarkers(P.markers), P.markers)), X.markers);
  const index2 = C.placeIndex(C.withPlaceExtras(rows2, X.places));
  assert.strictEqual(index2.rows.length, rows2.length + X.extras.length);
  for (const [t, want] of X.checks) assert.deepStrictEqual(J(index2.check(t)), want, 'the check of ' + JSON.stringify(t));
  for (const [t, want] of X.titles) assert.deepStrictEqual(J(index2.title(t)), want, 'the title ' + JSON.stringify(t));
  for (const [args, want] of X.lines) assert.deepStrictEqual(index2.lines(...args), want, 'the lines of ' + JSON.stringify(args));
  // his r231 (MAP-PLACE-CHECK-FLAGS-LANDMARKS-77): a place and a note of his own in brackets, the title's first word, a
  // place picked from the suggestions never said (the fourth argument), misspellings still said
  if (X.r231) {
    const index3 = C.placeIndex(C.placeIndexRows(X.r231.value));
    for (const [t, want] of X.r231.checks) assert.deepStrictEqual(J(index3.check(t)), want, 'the check of ' + JSON.stringify(t));
    for (const [args, want] of X.r231.lines) assert.deepStrictEqual(index3.lines(...args.map(a => a === null ? undefined : a)), want, 'the lines of ' + JSON.stringify(args));
  }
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
  // MAP-WALKED-PART-SHOWN-GREEN-77: what a failed walk covered in a green shade, up to where it stopped: waypoints 1 to
  // N - 1, then on to the X; the rest from the X on through waypoint N in red dashes
  const J = o => JSON.parse(JSON.stringify(o)), long = Array.from({length: 33}, (_, k) => [1000 * k, 500 * (k % 2), 0]);
  const at3 = Object.assign({}, failed, {point: 3, of: 33, at: [1600, 200, 0]});
  const strokesOf = ops => ops.map((o, i) => [o, i]).filter(([o]) => o[0] === 'stroke').map(([o, i]) => {
    let k = i - 1; const pts = [];
    while (k >= 0 && (ops[k][0] === 'line' || ops[k][0] === 'move')) { pts.unshift([ops[k][1], ops[k][2]]); if (ops[k][0] === 'move') break; k--; }
    return [o[1], o[3], pts];
  });
  assert.deepStrictEqual(J(C.walkSplit(at3, long)), {walked: [long[0], long[1], [1600, 200, 0]], rest: [[1600, 200, 0]].concat(long.slice(2))});
  r = rec(); C.drawWalk(r.ctx, at3, long, to, 2.5, {line: true});
  let got = strokesOf(r.ops);
  assert.deepStrictEqual(got[0], [C.WALKED, 'solid', [to(0, 0), to(1000, 500), to(1600, 200)]], 'waypoints 1 and 2, then the X: green');
  assert.deepStrictEqual(got[1], [C.LEGEND.failed, 'dashed', [to(1600, 200)].concat(long.slice(2).map(g => to(g[0], g[1])))],
    'from the X through waypoint 3 to the end: red dashes');
  assert.strictEqual(got.filter(s => s[0] === C.WALKED).length, 1);
  assert.notStrictEqual(C.WALKED, C.LEGEND.verified, 'a shade of its own beside the verified green');
  // at waypoint 1: nothing walked, no green; the whole route red dashes as before
  const at1 = Object.assign({}, at3, {point: 1});
  assert.deepStrictEqual(J(C.walkSplit(at1, long)).walked, []);
  r = rec(); C.drawWalk(r.ctx, at1, long, to, 2.5, {line: true});
  got = strokesOf(r.ops);
  assert(!got.some(s => s[0] === C.WALKED), 'a failure at waypoint 1: no green');
  assert.deepStrictEqual(got[0], [C.LEGEND.failed, 'dashed', long.map(g => to(g[0], g[1]))]);
  // a walk of an earlier file, a passed and a helped walk, a waypoint the route does not have: not split
  for (const [why, m] of [['an earlier file', Object.assign({}, at3, {dashes: false, dim: true})], ['passed', passed], ['helped', helped],
    ['waypoint 64 of a 33-point route', Object.assign({}, at3, {point: 64})], ['no waypoint', Object.assign({}, at3, {point: null})]]) {
    assert.strictEqual(C.walkSplit(m, long), null, why);
    r = rec(); C.drawWalk(r.ctx, m, long, to, 2.5);
    assert(!strokesOf(r.ops).some(s => s[0] === C.WALKED), why + ': no green');
  }
  // without the place it stopped: waypoints 1 to N - 1 green, the rest on from waypoint N - 1
  assert.deepStrictEqual(J(C.walkSplit(Object.assign({}, at3, {at: null}), long)), {walked: [long[0], long[1]], rest: long.slice(1)});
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

// ---- a leg whose height changes across a rock standing in the water: judged place by place (map_paths.band_kept),
// the same units whichever way it is walked and however it is split, as map_paths gives them ----
{
  const cl = fixture.climb, rows = C.objectRows({format: cl.format, objects: [cl.row]});
  assert(rows.length === 1 && rows[0].band, 'the row carries its squares');
  for (const [name, points] of Object.entries(cl.legs)) {
    const got = C.crossings(points, rows);
    assert.deepStrictEqual(JSON.parse(JSON.stringify(got)), cl.hits[name], 'as map_paths.crossings: ' + name);
    assert.deepStrictEqual(got.map(h => [h.leg, h.at, h.inside]), cl.expect[name], name);
  }
  const tall = [Object.assign({}, rows[0], {top: 300})];
  assert.deepStrictEqual(C.crossings([[0, 8, 200], [160, 8, 400]], tall).map(h => [h.at, h.inside]), [[[0, 8], 53]]);
  assert.deepStrictEqual(C.crossings([[160, 8, 400], [0, 8, 200]], tall).map(h => [h.at, h.inside]), [[[53, 8], 53]]);
  assert.deepStrictEqual(C.zWindow(0, 80, 0, 1, -34, 34, false), [0, 0.425]);
  assert.strictEqual(C.zWindow(40, 0, 0, 1, -34, 34, false), null);
  assert.strictEqual(C.zWindow(-24, 0, 0, 1, -Infinity, -24, true), null, 'its top a step over');
  assert.deepStrictEqual(C.bandKept([0, 8, 0], [160, 8, 80], rows[0].band, 0, 1, 10, -200), [[0, 0.425]]);
}
console.log('map ok');
