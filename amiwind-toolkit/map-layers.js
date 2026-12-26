// SPDX-License-Identifier: GPL-3.0-only
// The Map's layer modules (amiwind-toolkit/map.html): each one a file of its own beside the page that registers one
// layer with AwMapCore.registerLayer (amiwind-toolkit/map-core.js); the page loads them in this order after its own
// layers, makes a switch for each, and draws each only while its switch is on. Adding a layer: write
// map-layer-NAME.js, name it here, give it a test (tests/test_toolkit_map.js); docs/TOOLKIT_MAP.md "Adding a layer".
// A module that fails to load is named in the page's message; the other layers still draw.
window.AwMapLayerModules = [
  'map-layer-grid.js',
];
