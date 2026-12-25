// SPDX-License-Identifier: GPL-3.0-only
// TOOLKIT-HEADER-NOW-RUNNING-76: the Toolkit header's NOW RUNNING panel, its activity dots and its narrow fold (header.js), from
// /api/now documents: those tests/test_toolkit_now.py makes with tools/toolkit_now.py (the file named on the command line), or
// the same four written out here when it is run alone. DOM-free: a small stand-in document keeps the elements and listeners.
const assert = require('assert'), fs = require('fs'), path = require('path');
const kit = path.join(__dirname, '..', 'amiwind-toolkit'), headerPath = path.join(kit, 'header.js');
const NOW = 1800000000, RUN = '2026_12_24_v9.9.9-dev3_full-v9.9.9-dev3-try2_abc1234';

// ---- a stand-in document: elements with attributes, classes, children and listeners; ".class" selectors only ----
function el(tag) {
  const e = {tag, attrs: {}, children: [], parent: null, listeners: {}, innerHTML: '', hidden: false, style: {}, id: '',
    get className() { return this.attrs.class || ''; }, set className(v) { this.attrs.class = String(v); },
    setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    appendChild(c) { c.parent = this; this.children.push(c); return c; },
    remove() { if (this.parent) this.parent.children = this.parent.children.filter(x => x !== this); this.parent = null; },
    querySelector(sel) { return find(this, sel)[0] || null; }, querySelectorAll(sel) { return find(this, sel); },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }};
  const names = () => e.className.split(/\s+/).filter(Boolean);
  e.classList = {contains: c => names().includes(c), add: c => { if (!names().includes(c)) e.className = names().concat(c).join(' '); },
    remove: c => { e.className = names().filter(x => x !== c).join(' '); },
    toggle: (c, on) => { (on === undefined ? !names().includes(c) : on) ? e.classList.add(c) : e.classList.remove(c); }};
  return e;
}
function find(root, sel) {
  const cls = sel.replace(/^\./, ''), out = [];
  (function walk(n) { for (const c of n.children) { if (c.classList.contains(cls)) out.push(c); walk(c); } })(root);
  return out;
}
const docListeners = {};
const doc = {head: el('head'), body: el('body'), hidden: false, createElement: el,
  getElementById(id) { return [this.head, this.body].map(n => n.children.find(c => c.id === id)).find(Boolean) || null; },
  addEventListener(t, f) { (docListeners[t] = docListeners[t] || []).push(f); }, removeEventListener() {}};
global.window = global;
global.document = doc;
const fresh = () => { delete require.cache[require.resolve(headerPath)]; return require(headerPath); };
let H = fresh();

// ---- the documents ----
const iso = e => new Date(e * 1000).toISOString().replace('.000Z', '+00:00');
const build = {run: RUN, status: 'running', link: 'monitor.html?run=' + RUN, version: 'v9.9.9-dev3', kind: 'full', try: 2, stages_total: 4,
  stages_done: 2, running_stages: ['world'], stage: {name: 'world', n: 3, units: {done: 340, total: 1200, unit: 'cells'}}, percent: 41.2,
  started_at: iso(NOW - 3900), started: NOW - 3900, elapsed_s: 3900, left_s: 1500, eta_at: iso(NOW + 1500), quiet_s: 20};
const base = () => ({ok: true, format: 'aw-toolkit-now-1', now: NOW, ttl: 4, sources: {}, builds: [], gates: [], steps: [],
  live: {there: false, writing: 0, stalled: 0, sessions: []}, playtest: {there: false, running: false, run: null}, extra: [], errors: {}});
const builtin = {idle: base(), build: Object.assign(base(), {builds: [build]}),
  busy: Object.assign(base(), {builds: [build],
    gates: [{gate: 4242, link: 'monitor.html', parts: ['stage', 'suite'], phase: 'suite', phase_started: NOW - 130, phase_elapsed_s: 130,
      started: NOW - 400, elapsed_s: 400, since: 'step'}],
    steps: [{kind: 'srcmirror.update', name: 'srcmirror.update', variant: null, started: NOW - 40, elapsed_s: 40, p90_s: 80, link: 'monitor.html'}],
    live: {there: true, writing: 2, stalled: 1, link: 'live.html', sessions: [0, 1].map(i => ({id: 'run-' + i, macro: 'gym/doors-' + i, title: '',
      step: {n: i + 1, of: 9, text: 'open the door'}, age_s: 2, started: NOW - 300}))},
    notes: {there: true, shown: true, awaiting: 3, link: 'tracker.html'}}),
  missing: Object.assign(base(), {errors: {builds: 'no build volume', playtest: 'the playtest folder cannot be read'}})};
const given = process.argv[2] ? JSON.parse(fs.readFileSync(process.argv[2], 'utf8')) : null;
const S = given || builtin;
for (const k of ['idle', 'build', 'busy', 'missing']) assert(S[k] && S[k].format === 'aw-toolkit-now-1', 'sample ' + k);

// ---- times as the Build Monitor writes them ----
assert.strictEqual(H.nowSpan(3900), '1 h 5 min');
assert.strictEqual(H.nowSpan(184), '3 min 4 s');
assert.strictEqual(H.nowSpan(12), '12 s');
assert.strictEqual(H.nowSpan(undefined), '');
const utc = new Date(NOW * 1000).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
assert(new RegExp('^\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d [+-]\\d{4} / ' + utc + '$').test(H.nowStamp(NOW)), 'a full stamp: ' + H.nowStamp(NOW));

// ---- nothing running: one quiet line, no dots ----
let lines = H.nowLines(S.idle);
assert.deepStrictEqual(lines.map(l => [l.kind, l.text]), [['idle', 'Idle']]);
assert(/^Nothing runs now/.test(lines[0].title));
let html = H.nowPanel(S.idle, '?served=1');
assert(/^<span class="awnowi awnowidle" title="Nothing runs now[^"]*">Idle<\/span>$/.test(html), html);
assert(!/Now running/.test(html), 'no heading when idle');
assert.deepStrictEqual(H.nowDots(S.idle), {});

// ---- one build: its version and kind, how much is done, started at, elapsed, time left; a link to its run ----
lines = H.nowLines(S.build);
assert.strictEqual(lines.length, 1);
assert.strictEqual(lines[0].text, 'Now building v9.9.9-dev3 full: stage 3 of 4 (world: 340 of 1200 cells), 2 of 4 stages done, 41.2 %');
assert.strictEqual(lines[0].detail, 'started ' + H.nowStamp(NOW - 3900) + ', elapsed 1 h 5 min, about 25 min 0 s left');
assert.strictEqual(lines[0].href, 'monitor.html?run=' + RUN);
assert.strictEqual(lines[0].page, 'monitor');
html = H.nowPanel(S.build, '?served=1');
assert(html.startsWith('<span class="awnowh">Now running</span><a class="awnowi" href="monitor.html?run=' + RUN + '&amp;served=1" data-page="monitor"'), html);
assert(/<i class="awnowlive" aria-hidden="true"><\/i>Now building v9\.9\.9-dev3 full/.test(html));
assert(/<small>started \d{4}-\d\d-\d\d \d\d:\d\d [+-]\d{4} \/ [^<]+ UTC, elapsed 1 h 5 min, about 25 min 0 s left<\/small>/.test(html), html);
assert(!/served=1/.test(H.nowPanel(S.build, '')), 'served=1 only when the page has it');
const unnamed = Object.assign(base(), {builds: [Object.assign({}, build, {stage: {name: '', n: 2}, percent: undefined})]});
assert.strictEqual(H.nowLines(unnamed)[0].text, 'Now building v9.9.9-dev3 full: stage 2 of 4, 2 of 4 stages done');
let dots = H.nowDots(S.build);
assert.deepStrictEqual(Object.keys(dots), ['monitor']);
assert(/^build v9\.9\.9-dev3 full running, stage 3 of 4/.test(dots.monitor), dots.monitor);

// ---- a build, a gate, an open step and live sessions at once ----
lines = H.nowLines(S.busy);
assert.deepStrictEqual(lines.map(l => l.kind), ['build', 'gate', 'step', 'live']);
assert.strictEqual(lines[1].text, 'Gate 4242 running: suite');
assert(/^started .+, elapsed 6 min 40 s, suite for 2 min 10 s$/.test(lines[1].detail), lines[1].detail);
assert.strictEqual(lines[2].text, 'Running srcmirror.update');
assert(/elapsed 40 s, usually 1 min 20 s$/.test(lines[2].detail), lines[2].detail);
assert.strictEqual(lines[3].text, 'Live feed: 2 sessions writing, 1 stalled');
assert.strictEqual(lines[3].detail, 'gym/doors-0 step 1 of 9: open the door; gym/doors-1 step 2 of 9: open the door');
assert.strictEqual(lines[3].href, 'live.html');
html = H.nowPanel(S.busy, '?served=1');
assert.strictEqual((html.match(/<a class="awnowi/g) || []).length, 4);
assert(/href="live\.html\?served=1" data-page="live"/.test(html));
assert(/and 2 more<\/span>$/.test(H.nowPanel(S.busy, '', 2)), 'the lines past the shown ones are counted');
dots = H.nowDots(S.busy);
assert.deepStrictEqual(Object.keys(dots).sort(), ['live', 'monitor', 'tracker']);
assert(/build v9\.9\.9-dev3 full running/.test(dots.monitor) && /gate 4242 running \(suite\)/.test(dots.monitor), dots.monitor);
assert.strictEqual(dots.live, '2 sessions writing to the live folder');
assert.strictEqual(dots.tracker, '3 maintainer notes not yet answered');
assert(!H.nowDots(Object.assign({}, S.busy, {notes: {there: true, shown: false, awaiting: 0}})).tracker, 'no notes dot for a browser that may not read them');

// ---- the sources missing or failing: still a document, so the quiet line; no dots ----
assert.deepStrictEqual(H.nowLines(S.missing).map(l => l.kind), ['idle']);
assert.deepStrictEqual(H.nowDots(S.missing), {});
// not a document at all: nothing
for (const bad of [null, {}, {ok: false}, {ok: true, format: 'other'}]) {
  assert.deepStrictEqual(H.nowLines(bad), []);
  assert.strictEqual(H.nowPanel(bad), '');
  assert.deepStrictEqual(H.nowDots(bad), {});
}

// ---- a playtest, a stalled live session, the operator's own lines; everything is escaped ----
const more = Object.assign(base(), {
  live: {there: true, writing: 0, stalled: 2, sessions: []},
  playtest: {there: true, running: true, link: 'playtest.html', run: {id: 'pt-1', play: 'The opening', build: 'v9.9.9-dev3', state: 'running',
    step: {n: 4, of: 12, text: 'talk to the clerk'}, started: NOW - 125, elapsed_s: 125}},
  extra: [{kind: 'chain', text: 'Dev chain v9.9.9-dev4: step 3 of 7', page: 'monitor', link: 'monitor.html', elapsed_s: 65},
    {kind: 'route', text: 'Stick <b>route</b>', link: 'playtest.html'}, {kind: 'note', text: 'A note of my own'}]});
lines = H.nowLines(more);
assert.deepStrictEqual(lines.map(l => l.kind), ['live', 'playtest', 'extra', 'extra', 'extra']);
assert(lines[0].warn && lines[0].text === 'Live feed: 2 sessions stalled', 'a stalled session is shown, amber, and lights no dot');
assert.strictEqual(lines[1].text, 'Playtest running: The opening');
assert(/^build v9\.9\.9-dev3, step 4 of 12: talk to the clerk, started .+, elapsed 2 min 5 s$/.test(lines[1].detail), lines[1].detail);
assert.strictEqual(lines[2].detail, 'for 1 min 5 s');
assert.strictEqual(lines[3].page, 'playtest', 'an extra line without a page lights the page its link opens');
assert.strictEqual(lines[4].href, null);
html = H.nowPanel(more, '', 10);
assert(/Stick &lt;b&gt;route&lt;\/b&gt;/.test(html) && !/<b>route/.test(html), 'text is escaped');
assert(/<span class="awnowi awnowwarn" title="Live feed|<a class="awnowi awnowwarn" href="live\.html"/.test(html), 'the stalled line is amber');
assert(/<span class="awnowi" title="A note of my own"><i class="awnowlive" aria-hidden="true"><\/i>A note of my own<\/span>/.test(html), html);
dots = H.nowDots(more);
assert.deepStrictEqual(Object.keys(dots).sort(), ['monitor', 'playtest']);
assert.strictEqual(dots.playtest, 'playtest running: The opening; Stick <b>route</b>');
const old = Object.assign(base(), {extra: [{kind: 'chain', text: 'Dev chain'}], extra_file: {there: true, age_s: 900, left_out: 0, stale: true}});
lines = H.nowLines(old);
assert(lines[0].warn && lines[0].detail === 'not updated for 15 min 0 s', 'the lines of a file not written for a while are amber: ' + lines[0].detail);
const hostile = Object.assign(base(), {builds: [Object.assign({}, build, {version: '<img src=x onerror=1>', link: 'monitor.html?run="><x'})]});
html = H.nowPanel(hostile, '');
assert(!/<img/.test(html) && !/"><x/.test(html), 'markup in a build name or link is escaped: ' + html);

// ---- the dots: a title and an aria-label, never colour alone; gone again when nothing is active ----
const hostMon = el('a'), hostLive = el('a'), hostBare = el('button');
hostMon.setAttribute('title', 'Build Monitor');
const hosts = {monitor: hostMon, live: hostLive, tracker: hostBare};
H.paintDots(k => hosts[k] || null, {monitor: 'build x running', tracker: '1 maintainer note not yet answered'}, ['monitor', 'live', 'tracker', 'playtest']);
let dot = hostMon.querySelector('.awdot');
assert(dot && dot.getAttribute('role') === 'img', 'a dot');
assert.strictEqual(dot.getAttribute('title'), 'Now active: build x running');
assert.strictEqual(dot.getAttribute('aria-label'), 'now active: build x running');
assert(hostMon.classList.contains('awhasdot'));
assert.strictEqual(hostMon.getAttribute('title'), 'Build Monitor · Now active: build x running');
assert.strictEqual(hostBare.getAttribute('title'), 'Now active: 1 maintainer note not yet answered');
assert(!hostLive.querySelector('.awdot') && !hostLive.classList.contains('awhasdot'), 'no dot where nothing is active');
H.paintDots(k => hosts[k] || null, {monitor: 'gate 7 running'}, ['monitor', 'tracker']);
assert.strictEqual(hostMon.querySelectorAll('.awdot').length, 1, 'one dot, its text updated');
assert.strictEqual(hostMon.querySelector('.awdot').getAttribute('title'), 'Now active: gate 7 running');
assert(!hostBare.querySelector('.awdot') && hostBare.getAttribute('title') === null, 'the dot goes and the title it had is back');
H.paintDots(k => hosts[k] || null, {}, ['monitor']);
assert(!hostMon.querySelector('.awdot') && hostMon.getAttribute('title') === 'Build Monitor');

// ---- the narrow fold: no panel in the logo row below NARROW, its copy in the opened menu; nothing wider than a phone ----
const css = H.NOW_CSS;
assert(css.includes('@media (max-width:' + H.NARROW + 'px){.awnow.awinbar{display:none!important}'), 'the panel leaves the logo row');
assert(css.includes('.awnowmenu{display:none!important}') && css.includes('.awfold.awopen .awnowmenu:not([hidden]){display:flex!important'), 'its copy shows in the open menu');
assert(/\.awnow\{margin-left:auto;[^}]*min-width:0;max-width:min\(600px,50vw\)/.test(css), 'at the right of the logo row, never wider than half the window');
assert(/\.awnow \.awnowi\{[^}]*white-space:nowrap;overflow:hidden;text-overflow:ellipsis/.test(css), 'long lines are cut, not scrolled');
assert(!/(?:^|[;{])(?:min-)?width:\d{3,}px/.test(css), 'no fixed width that a phone would scroll');
assert(css.includes('.awnow[hidden]{display:none!important}'));

// ---- the poller: once per window, every NOW_MS, slower while hidden, backs off without an answer, stops on a 404 ----
const timers = [];
const realSet = global.setTimeout, realClear = global.clearTimeout;
global.setTimeout = (fn, ms) => { const t = {fn, ms}; timers.push(t); return t; };
global.clearTimeout = t => { const i = timers.indexOf(t); if (i >= 0) timers.splice(i, 1); };
const answers = [];
global.fetch = async url => { assert.strictEqual(url, '/api/now'); const a = answers.shift(); if (a instanceof Error) throw a; return a; };
const ok = d => ({status: 200, ok: true, json: async () => d});
(async () => {
  global.location = {protocol: 'file:', search: ''};
  H = fresh();
  assert.strictEqual(H.now({bar: el('div')}), null, 'a page opened from a file asks nothing');
  global.location = {protocol: 'http:', search: '?served=1'};
  H = fresh();
  const bar = el('div'), fold = el('nav'), burgerBtn = el('button'), tabs = {};
  for (const k of ['monitor', 'live', 'playtest', 'tracker']) tabs[k] = el('button');
  fold.className = 'awfold';
  const picked = [];
  const c = H.now({bar, fold, burger: burgerBtn, dotFor: k => tabs[k] || null, pick: k => { picked.push(k); return true; }});
  assert(c && H.now({bar: el('div')}) === c, 'once per window');
  assert(doc.getElementById('aw-now-css'), 'its style is added once');
  assert(bar.children[0] === c.panel && c.panel.classList.contains('awinbar') && c.panel.hidden, 'the panel at the end of the logo row, hidden until it has an answer');
  assert(fold.children[0] === c.menu && c.menu.classList.contains('awnowmenu'), 'its copy in the folding menu');
  assert.strictEqual(c.panel.getAttribute('aria-label'), 'Now running');
  assert.strictEqual(timers.length, 1);
  answers.push(ok(S.busy));
  await timers.shift().fn();
  assert(!c.panel.hidden && /Now building v9\.9\.9-dev3 full/.test(c.panel.innerHTML) && c.menu.innerHTML === c.panel.innerHTML);
  assert(/&amp;served=1/.test(c.panel.innerHTML), 'its links keep ?served=1');
  assert(tabs.monitor.querySelector('.awdot') && tabs.live.querySelector('.awdot') && tabs.tracker.querySelector('.awdot') && !tabs.playtest.querySelector('.awdot'));
  assert(/^now active: .*gate 4242.*2 sessions writing.*3 maintainer notes/.test(burgerBtn.querySelector('.awdot').getAttribute('aria-label')), 'the menu button carries every dot');
  assert.deepStrictEqual(timers.map(t => t.ms), [H.NOW_MS]);
  // a click on a line: the main page opens the tab; a click with a modifier key keeps the link
  const link = {getAttribute: k => k === 'data-page' ? 'monitor' : null};
  let prevented = 0;
  const click = extra => c.panel.listeners.click[0](Object.assign({target: {closest: () => link}, button: 0, preventDefault() { prevented += 1; }}, extra));
  click({});
  click({ctrlKey: true});
  assert.deepStrictEqual(picked, ['monitor']);
  assert.strictEqual(prevented, 1);
  // no answer: the last one stays, marked; the next ask waits longer
  answers.push(new Error('connection refused'));
  await timers.shift().fn();
  assert(c.panel.classList.contains('awnowstale') && /^No answer from the server/.test(c.panel.getAttribute('title')));
  assert.deepStrictEqual(timers.map(t => t.ms), [H.NOW_MS * 2]);
  // the answer is back, and now nothing runs; the tab is hidden: asked less often
  answers.push(ok(S.idle));
  doc.hidden = true;
  await timers.shift().fn();
  assert(!c.panel.classList.contains('awnowstale') && /Idle/.test(c.panel.innerHTML));
  assert(!tabs.monitor.querySelector('.awdot') && !burgerBtn.querySelector('.awdot'), 'the dots go when nothing is active');
  assert.deepStrictEqual(timers.map(t => t.ms), [H.NOW_HIDDEN_MS]);
  doc.hidden = false;
  docListeners.visibilitychange.forEach(f => f());
  assert.deepStrictEqual(timers.map(t => t.ms), [0], 'shown again: asked at once');
  // a server without /api/now: the panel and the dots go, and it asks no more
  answers.push(ok(S.busy));
  await timers.shift().fn();
  answers.push({status: 404, ok: false, json: async () => ({})});
  await timers.shift().fn();
  assert(c.panel.hidden && c.panel.innerHTML === '' && c.menu.hidden, 'gone on a 404');
  assert(!tabs.monitor.querySelector('.awdot') && !burgerBtn.querySelector('.awdot'));
  assert.strictEqual(timers.length, 0, 'no more asks');
  // an answer that is not this Toolkit's: the same
  H = fresh();
  const c2 = H.now({bar: el('div')});
  answers.push(ok({ok: true, format: 'something-else'}));
  await timers.shift().fn();
  assert(c2.panel.hidden && timers.length === 0);
  global.setTimeout = realSet; global.clearTimeout = realClear;

  // ---- the wiring: the header starts it for a page opened on its own; the main page for its own buttons; nobody else asks ----
  const header = fs.readFileSync(headerPath, 'utf8'), index = fs.readFileSync(path.join(kit, 'index.html'), 'utf8');
  assert(/now\(\{bar, fold: links, burger: links\.querySelector\('\.awburger'\), dotFor: linkFor, onSize: size\}\)/.test(header), 'mount starts it');
  assert(header.indexOf("if (root.parent !== root || !root.document) return false;") < header.indexOf('now({bar, fold: links'), 'an embedded page does not');
  assert(/AmiWindToolkitHeader\.now\(\{bar: document\.getElementById\('pages'\)\.parentNode, fold: document\.getElementById\('pages'\),\s*burger: document\.getElementById\('navburger'\), dotFor: k => document\.getElementById\('tab-' \+ k\)/.test(index), 'the main page starts it');
  for (const k of H.DOT_PAGES) assert(index.includes('id="tab-' + k + '"') && H.PAGES.some(p => p[2] === k), 'a button for ' + k);
  for (const name of fs.readdirSync(kit).filter(n => /\.(html|js)$/.test(n) && n !== 'header.js'))
    assert(!fs.readFileSync(path.join(kit, name), 'utf8').includes('/api/now'), name + ' does not ask on its own');
  console.log('PASS toolkit now' + (given ? ' (the server\'s documents)' : ' (its own documents)'));
})().catch(e => { console.error(e); process.exit(1); });
