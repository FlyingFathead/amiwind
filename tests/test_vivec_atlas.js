// SPDX-License-Identifier: GPL-3.0-only
// Run by tests/test_vivec_map.py with node: the Vivec atlas page's own script (amiwind-toolkit/vivec.html) started on a
// made-up atlas under a stand-in page, its example route traced and exported as the page exports it. Arguments: the
// Toolkit folder, the atlas file (aw-vivec-1), and optionally a JSON list of [x, y] places to inspect. Prints
// {text, example, find, places, paint}: the exported .awpoint, the traced route, its FIND, at each place the levels
// offered (getStack), every sample (getStack all) and what a click there shows, and the first pixels as painted.
'use strict';
const vm = require('vm'), fs = require('fs'), path = require('path');
const kit = process.argv[2], data = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const places = process.argv[4] ? JSON.parse(process.argv[4]) : [];
const html = fs.readFileSync(path.join(kit, 'vivec.html'), 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const core = require(path.join(kit, 'map-core.js'));
const painted = [];
const context2d = () => new Proxy({}, {
  get(t, k) {
    if (k in t) return t[k];
    if (k === 'measureText') return s => ({width: String(s).length * 6});
    if (k === 'createImageData') return (w, h) => ({width: w, height: h, data: new Uint8ClampedArray(w * h * 4)});
    if (k === 'putImageData') return im => painted.push(im);
    return () => {};
  },
  set(t, k, v) { t[k] = v; return true; },
});
function element(id, tag = 'div') {
  const kids = [];
  return {id, tag, value: id === 'band' ? '576' : '', checked: id !== 'cells', hidden: false, textContent: '', style: {},
    options: [], children: kids, childElementCount: 0, offsetWidth: 100, offsetHeight: 20,
    append(...xs) { kids.push(...xs); this.childElementCount = kids.length; },
    replaceChildren() { kids.length = 0; this.childElementCount = 0; },
    add(o) { this.options.push(o); }, querySelector() { return kids[0] || null; },
    getContext() { return this.ctx || (this.ctx = context2d()); },
    getBoundingClientRect() { return {width: 1200, height: 800}; },
    setPointerCapture() {}, showModal() {}, close() {}, select() {}};
}
const els = new Map();
const page = {document: {getElementById: id => els.get(id) || els.set(id, element(id)).get(id),
  createElement: tag => element('', tag)}, console, Blob, Response, DecompressionStream, atob,
  URL: {createObjectURL: () => 'blob:', revokeObjectURL() {}}, setTimeout, requestAnimationFrame: fn => setTimeout(fn, 0),
  ResizeObserver: class { observe() {} }, devicePixelRatio: 1, innerHeight: 1000, navigator: {clipboard: {writeText: async () => {}}},
  Option: function (text, value) { return {text, value: String(value)}; }, AwMapCore: core, atlasData: data, places};
page.window = page;
vm.createContext(page);
vm.runInContext(scripts[scripts.length - 1], page);
(async () => {
  await vm.runInContext('startAtlas(atlasData)', page);
  if (!vm.runInContext('window.atlasReady', page)) throw new Error('the atlas did not start');
  const out = vm.runInContext(`(() => {
    const seen = places.map(([x, y]) => {
      const levels = getStack(x, y).map((p) => ({z: p.z, hull: p.hull})),
        all = getStack(x, y, true).map((p) => ({z: p.z, held: p.held, why: p.why}));
      inspect(x, y);
      return {levels, all, name: $('name').textContent, detail: $('detail').textContent, chosen: chosen && chosen.z};
    });
    if ($('example').hidden) throw new Error('no example route traced');
    $('example').onclick();
    return {text: routeText(), example: route.map(p => xyz(p)), find: target, places: seen, source: $('source').textContent};
  })()`, page);
  const atlas = painted.filter(im => im.width === data.width).at(-1);
  out.paint = atlas ? [...atlas.data.slice(0, 16)] : null;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
