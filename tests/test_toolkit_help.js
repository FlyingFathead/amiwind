// SPDX-License-Identifier: GPL-3.0-only
// TOOLKIT-HELP-BUTTON-INERT-64: the round "?" in the Toolkit header is a button that opens a help panel for its page; Escape or a
// click outside closes it. DOM-free: a small stand-in document that keeps the listeners and the panel.
const assert = require('assert'), fs = require('fs'), path = require('path');
const kit = path.join(__dirname, '..', 'amiwind-toolkit');
const listeners = {};
const mk = tag => ({tag, attrs: {}, children: [], className: '', style: {}, innerHTML: '', contains(x) { return x === this || this.children.includes(x); },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; }, remove() { this.removed = true; }, focus() { this.focused = true; },
  appendChild(c) { this.children.push(c); return c; }, querySelector() { return {onclick: null}; }});
global.window = global;
const doc = {head: mk('head'), body: mk('body'), createElement: mk, getElementById: () => null,
  addEventListener(t, f) { (listeners[t] = listeners[t] || []).push(f); }, removeEventListener(t, f) { listeners[t] = (listeners[t] || []).filter(x => x !== f); }};
global.document = doc;
const H = require(path.join(kit, 'header.js'));
// every page key has its help, and a docs file that exists
for (const [subtitle, key] of Object.entries(H.KEYS)) {
  const h = H.HELP[key];
  assert(h && h[0] && h[1] && h[2].length, 'help for ' + subtitle);
  assert(fs.existsSync(path.join(__dirname, '..', 'docs', h[3])), 'docs page ' + h[3]);
}
// the markup holds a real button
assert(/<button type="button" class="awnote"[^>]*aria-label="Help for this page"[^>]*>\?<\/button>/.test(H.markup('World Map')), 'the ? is a button');
assert(!/<span class="awnote"/.test(H.markup('World Map')), 'no inert span');
// open, close with Escape
const anchor = mk('button');
const panel = H.help('inspector', anchor);
assert(panel && panel.className === 'awhelp' && /POLYCOUNT_INSPECTOR\.md/.test(panel.innerHTML) && anchor.getAttribute('aria-expanded') === 'true');
assert(listeners.keydown && listeners.keydown.length === 1 && listeners.mousedown.length === 1);
listeners.keydown[0]({key: 'Escape', preventDefault() {}});
assert(panel.removed && anchor.getAttribute('aria-expanded') === 'false' && !(listeners.keydown || []).length, 'Escape closes it');
// open, close with a click outside; a click on the button itself toggles
const p2 = H.help('world', anchor);
listeners.mousedown[0]({target: p2});
assert(!p2.removed, 'a click inside stays');
listeners.mousedown[0]({target: mk('div')});
assert(p2.removed, 'a click outside closes it');
const p3 = H.help('monitor', anchor);
assert(H.help('monitor', anchor) === null && p3.removed, 'the second press on the button closes it');
// every page has a help target
const need = {'index.html': 'id="helpbtn"', 'world-map.html': "AmiWindToolkitHeader.mount('World Map')", 'map-inspector.html': 'data-subtitle="3D Map Inspector"',
  'serial.html': "AmiWindToolkitHeader.mount('Serial')",
  'monitor.html': "AmiWindToolkitHeader.mount('Build Monitor')", 'mesh-compare.html': "AmiWindToolkitHeader.mount('Mesh Compare')", 'seam-check.html': 'data-subtitle="Seam Check"',
  'gallery.html': "AmiWindToolkitHeader.mount('Gallery')", 'live.html': "AmiWindToolkitHeader.mount('Live Feed')", 'game.html': "AmiWindToolkitHeader.mount('Game')",
  'faces.html': "AmiWindToolkitHeader.mount('Faces')", 'playtest.html': "AmiWindToolkitHeader.mount('Playtest')",
  'tracker.html': "AmiWindToolkitHeader.mount('Dev Tracker')", 'map.html': "AmiWindToolkitHeader.mount('Map')",
  'vivec.html': "AmiWindToolkitHeader.mount('Vivec Atlas')"};
for (const [file, needle] of Object.entries(need)) assert(fs.readFileSync(path.join(kit, file), 'utf8').includes(needle), file + ' has its help target: ' + needle);
// every page reaches every other page (the maintainer, 10 December 2026): each .html of the Toolkit mounts the header (above),
// the header's list of pages names each of them, and the main page has a button for each tab
const pages = fs.readdirSync(kit).filter(f => f.endsWith('.html'));
for (const file of pages) assert(need[file], file + ' carries the shared header and its list of pages');
const index = fs.readFileSync(path.join(kit, 'index.html'), 'utf8');
const listed = new Set(H.PAGES.map(p => p[1].split('#')[0]));
// a page the main page shows in its frame is listed by that page's tabs: World and Local are both world-map.html there, and
// the list opens them on the main page (index.html#world, index.html#local), as a page that is a tab of it
const framed = {'world-map.html': ['world', 'local']};
for (const [file, keys] of Object.entries(framed)) {
  assert(index.includes("frame.src = '" + file + "'"), 'the main page shows ' + file + ' in its frame');
  for (const key of keys) assert(H.PAGES.some(p => p[1] === 'index.html#' + key && p[2] === key), 'the list opens ' + file + ' as index.html#' + key);
  listed.add(file);
}
for (const file of pages) assert(listed.has(file), file + ' is in the header\'s list of pages');
for (const [label, href, key] of H.PAGES) {
  assert(fs.existsSync(path.join(kit, href.split('#')[0])), href + ' exists');
  if (key) assert(index.includes('id="tab-' + key + '"'), 'the main page has a button for ' + label);
}
const links = H.nav('gallery', '?served=1');
for (const [label, href] of H.PAGES) {
  const hash = href.indexOf('#'), want = hash < 0 ? href + '?served=1' : href.slice(0, hash) + '?served=1' + href.slice(hash);
  assert(links.includes('href="' + want + '"'), 'the list links ' + label + ' (' + want + ')');
}
assert(/href="gallery\.html\?served=1" aria-current="page"/.test(links), 'the open page is marked');
// a narrow window: the list folds behind the three-line menu button, on every page and on the main page (one script: header.js)
assert(/^<button type="button" class="awburger" aria-label="Toolkit pages" aria-expanded="false"[^>]*>&#9776;<\/button><span class="awlinks">/.test(links), 'the menu button leads the list');
const narrow = new RegExp('@media \\(max-width:' + H.NARROW + 'px\\)\\{\\.awburger\\{display:inline-block\\}\\.awfold:not\\(\\.awopen\\) \\.awlinks\\{display:none!important\\}');
assert(narrow.test(H.BURGER_CSS), 'at a narrow width the menu button shows and the list folds');
assert(/\.awburger\{display:none;/.test(H.BURGER_CSS), 'at a wide width the menu button is hidden');
assert(/id="navburger"/.test(index) && /class="awlinks"/.test(index) && /AmiWindToolkitHeader\.burger\(document\.getElementById\('pages'\), document\.getElementById\('navburger'\)\)/.test(index), 'the main page folds its buttons the same way');
{
  // the button opens and closes the list: a stand-in box and button that keep their classes, attributes and listeners
  const own = {}, box = {cls: new Set(), classList: {add(c) { box.cls.add(c); }, toggle(c, on) { if (on) box.cls.add(c); else box.cls.delete(c); }, contains(c) { return box.cls.has(c); }},
    addEventListener(t, f) { own['box-' + t] = f; }, contains(x) { return x === btn || x === box; }};
  const btn = {attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(t, f) { own['btn-' + t] = f; }};
  H.burger(box, btn);
  assert(box.cls.has('awfold'), 'the box folds');
  own['btn-click']({stopPropagation() {}});
  assert(box.cls.has('awopen') && btn.attrs['aria-expanded'] === 'true', 'the button opens the list');
  own['btn-click']({stopPropagation() {}});
  assert(!box.cls.has('awopen') && btn.attrs['aria-expanded'] === 'false', 'a second press closes it');
}
assert(/<button role="tab" id="tab-monitor"[^>]*>Build Monitor<\/button>/.test(index) && /id="tab-live"[^>]*>Live Feed</.test(index), 'Build Monitor and Live Feed buttons');
assert(H.PAGES[1][0] === 'Game' && /class="awlinks">\s*<button role="tab" id="tab-game"/.test(index), 'Game comes first, in the list and on the main page');
// the Map sits between the 3D Inspector and the Build Monitor, in the list and on the main page (the world views together)
{
  const at = k => H.PAGES.findIndex(p => p[2] === k);
  assert(at('serial') === at('monitor') + 1 && H.KEYS.Serial === 'serial' && H.HELP.serial[3] === 'EXPERIMENTAL-SERIAL.md');
  assert(/id="tab-monitor"[^>]*>Build Monitor<\/button>\s*<button role="tab" id="tab-serial"[^>]*>Serial<\/button>/.test(index),
    'Serial follows Build Monitor');
  assert(index.includes('id="serial"') && index.includes("serial: [serialFrame, 'serial.html']"), 'Serial loads on demand');
  assert(at('map') === at('inspector') + 1 && at('monitor') === at('map') + 1, 'the list has Map between 3D Inspector and Build Monitor');
  assert(/id="tab-inspector"[^>]*>3D Inspector<\/button>\s*<button role="tab" id="tab-map"[^>]*>Map<\/button>\s*<button role="tab" id="tab-monitor"/.test(index),
    'the main page has Map between 3D Inspector and Build Monitor');
}
console.log('PASS toolkit help: a real button on every page, one help panel per page, Escape and outside click close it');
