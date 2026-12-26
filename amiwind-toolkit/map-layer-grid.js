// SPDX-License-Identifier: GPL-3.0-only
// The Map's cell grid layer (amiwind-toolkit/map-layers.js lists it): the exterior cells' lines, 8192 game units apart
// (the map's index.json cell_units), each cell's grid numbers "x,y" (the game's own cell grid: the HUD's and the
// console's), its name and region on hover; up close every cell is labelled, farther out every 2nd, 4th ... so the
// labels never crowd (AwMapCore.gridCells). Off by default. Its data is the map's own index and names (no file of
// its own).
(function (root) {
  'use strict';
  const C = root.AwMapCore;
  function draw(v) {
    const unit = (v.idx && v.idx.cell_units) || C.CELL;
    if (unit !== C.CELL) throw new Error('the map\'s cells are ' + unit + ' units, the grid draws ' + C.CELL);
    const g = C.gridCells(v.box(), v.ppc()), ctx = v.ctx;
    if (!g.lines.x.length && !g.lines.y.length) return g;
    ctx.save();
    ctx.strokeStyle = 'rgba(255,255,255,.28)'; ctx.lineWidth = 1; ctx.beginPath();
    for (const x of g.lines.x) { ctx.moveTo(Math.round(v.sx(x)) + 0.5, 0); ctx.lineTo(Math.round(v.sx(x)) + 0.5, v.H); }
    for (const y of g.lines.y) { ctx.moveTo(0, Math.round(v.sy(y)) + 0.5); ctx.lineTo(v.W, Math.round(v.sy(y)) + 0.5); }
    ctx.stroke();
    ctx.font = '11px ui-monospace,monospace';
    for (const [cx, cy] of g.labels) {
      const text = cx + ',' + cy, x = v.sx(cx * C.CELL) + 3, y = v.sy((cy + 1) * C.CELL) + 13;
      if (x > v.W || y > v.H + 13 || x < -60 || y < 0) continue;
      const w = ctx.measureText(text).width + 4, k = cx + ',' + cy;
      ctx.fillStyle = 'rgba(10,14,20,.6)'; ctx.fillRect(x - 2, y - 11, w, 14);
      ctx.fillStyle = v.hasLand(k) ? '#edf3fa' : '#9fb3c8'; ctx.fillText(text, x, y);
      const name = v.cellName(k), region = v.cellRegion(k);
      v.hit({x: x - 2 + w / 2, y: y - 4, w, h: 14, kind: 'cell', item: {cell: [cx, cy], x: (cx + 0.5) * C.CELL, y: (cy + 0.5) * C.CELL},
        text: 'cell ' + text + (name ? ' ' + name : '') + (region ? ' (' + region + ')' : '') + (v.hasLand(k) ? '' : '\nno land in this cell')});
    }
    ctx.restore();
    return g;
  }
  C.registerLayer({id: 'grid', label: 'Cell grid', on: false, order: 45,
    title: 'the exterior cells\' lines and their grid numbers; name and region on hover', draw});
})(typeof window !== 'undefined' ? window : globalThis);
