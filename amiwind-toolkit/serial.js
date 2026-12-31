// SPDX-License-Identifier: GPL-3.0-only
// The browser only talks to the local companion. It cannot supply a serial device or network address.
(function () {
'use strict';
const BLOCK = 65536;
const queuedNotice = 'Queued for the bridge. Check the console for a reply from the game.';
function formatTimeline(source) {
  return source.split('\n').map(line => {
    if (!line) return '';
    let row;
    try { row = JSON.parse(line); } catch (_) { return line; } // chunk boundaries
    if (!row || !row.event || !row.utc) return line;
    const {utc, event, elapsed_ms, text, ...rest} = row;
    const extra = Object.entries(rest).map(([k,v]) => k + '=' + JSON.stringify(v)).join(' ');
    return utc + '  +' + Number(elapsed_ms).toFixed(3) + ' ms  ' + event +
      (text == null ? '' : '  ' + JSON.stringify(text)) + (extra ? '  ' + extra : '');
  }).join('\n');
}
function viewText(source, timeline, filter) {
  let s = timeline ? formatTimeline(source) : source;
  s = s.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/g, c => '\\x' + c.charCodeAt(0).toString(16).padStart(2, '0'));
  const term = filter.trim().toLowerCase();
  return term ? s.split('\n').filter(line => line.toLowerCase().includes(term)).join('\n') : s;
}
function appendChunk(old, part) {
  const text = (part.start === old.offset ? old.text + part.text : part.text).slice(-BLOCK);
  return {text, start:part.offset - text.length, offset:part.offset, size:part.size};
}
// Walk a saved capture on line boundaries. Each byte still belongs to a
// page, even when an oversized line has to be shown as raw fragments.
function capturePage({text, start, offset, size}, before) {
  if (before != null) {
    // Earlier can read past the old page when clamped to byte zero.
    if (start < before && before < offset) {
      offset = before;
      text = text.slice(0, offset - start);
    }
    const skip = start ? text.indexOf('\n') + 1 : 0;
    if (skip && skip < text.length) {
      text = text.slice(skip);
      start += skip;
    }
  } else if (offset < size) {
    const end = text.lastIndexOf('\n') + 1;
    if (end) {
      text = text.slice(0, end);
      offset = start + end;
    }
  }
  return {text, start, offset, size};
}
function canSend(live, status, token, paused) {
  return !!(live && status.owner && token && status.state === 'live' && !status.busy && !paused);
}
if (typeof module === 'object' && module.exports) {
  module.exports = {formatTimeline, viewText, appendChunk, canSend};
  return;
}

const $ = id => document.getElementById(id);
const local = location.protocol === 'http:' && ['127.0.0.1','localhost'].includes(location.hostname);
const base = 'http://127.0.0.1:2381/';
let status = {}, token = '', live = true, logName = '', file = null, recent = [], paused = false;
let chunk = {text:'', start:0, offset:0, size:0}, position = -1, version = 0, pending = false, focus = false;
let refreshing = false, lastList = 0, unavailable = false, told = '';
if (local && location.origin !== 'http://localhost:8090') $('example').textContent += ' --origin ' + location.origin;

async function call(action, data = {}) {
  const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 4500);
  try {
    const res = await fetch(base + action, {method:'POST', credentials:'omit', redirect:'error',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(data), signal:controller.signal});
    const result = await res.json();
    if (!res.ok) throw new Error(result.error || 'The host refused the request.');
    return result;
  } finally { clearTimeout(timer); }
}
function notice(message) { $('notice').textContent = message; }
function unsent(text) { return 'Cancelled before send: “' + text + '”. The game did not receive it.'; }
function render() {
  $('log').textContent = viewText(chunk.text, logName.endsWith('.timeline'), $('filter').value);
  $('log').dataset.empty = !logName ? (live ? 'Connect to the game or select a recent log.' : 'Choose a capture or open a local file.') :
    chunk.text ? 'No matching lines.' : 'No output yet.';
  if ($('follow').checked) $('log').scrollTop = $('log').scrollHeight;
  place();
}
function place() {
  $('page').textContent = logName ? chunk.start + '–' + chunk.offset + ' of ' + chunk.size + ' bytes' : '';
  $('previous').disabled = !chunk.start;
  $('next').disabled = chunk.offset >= chunk.size;
  $('tail').disabled = !logName;
}
function controls() {
  const active = ['live','opening','closing'].includes(status.state);
  const owner = !!(status.owner && token);
  const writable = canSend(live, status, token, paused) && !pending;
  $('access').textContent = owner && live ? 'Paired tab' : 'Read only';
  $('live').setAttribute('aria-pressed', live);
  $('recent').setAttribute('aria-pressed', !live);
  $('kind').disabled = !!file || (!live && !logName);
  $('pair').hidden = !live || !status.target || (active && !status.pair);
  $('connect').disabled = pending;
  $('cable').hidden = status.target !== 'Linux tty';
  $('disconnect').hidden = !live || !owner || !active;
  $('disconnect').disabled = pending || status.state === 'closing';
  $('pause').disabled = !logName || !!file;
  $('pause').textContent = paused ? 'Resume view' : 'Pause view';
  $('pause').setAttribute('aria-pressed', paused);
  $('actions').hidden = !live || !owner;
  $('send').disabled = !writable;
  $('text').disabled = !writable;
  $('text').placeholder = writable ? 'Game command, e.g. dbg status' : status.busy && owner && live ? 'Waiting for the game…' : 'Read only';
  for (const button of document.querySelectorAll('[data-command]')) button.disabled = !writable;
  if (focus && writable) { $('text').focus(); focus = false; }
}
function list() {
  $('files').replaceChildren();
  const names = new Set(recent.map(row => row.name));
  for (const row of recent) {
    if (row.name.endsWith('.timeline') && names.has(row.name.replace(/\.timeline$/, '.session'))) continue;
    const button = document.createElement('button'), info = document.createElement('small');
    button.textContent = row.name.replace(/\.(session|timeline)$/, '');
    info.textContent = new Date(row.mtime*1000).toLocaleString() + ' · ' + row.size.toLocaleString() + ' B';
    button.appendChild(info);
    button.setAttribute('aria-pressed', !live && !file && stem(logName) === stem(row.name));
    button.onclick = () => choose(false, row.name);
    $('files').appendChild(button);
  }
  if (!recent.length) $('files').textContent = 'No captures listed.';
}
function stem(name) { return name.replace(/\.(session|timeline)$/, ''); }
function seek(start, follow, before = null) {
  version++;
  position = start;
  chunk = {text:'', start:0, offset:0, size:0, before};
  $('follow').checked = follow;
  paused = false;
  render(); controls();
}
function choose(isLive, name, picked = null) {
  live = isLive;
  file = picked;
  logName = name;
  $('title').textContent = live ? 'Live console' : 'Saved capture';
  $('file').textContent = name;
  $('kind').value = name.endsWith('.timeline') ? 'timeline' : 'session';
  $('text').value = $('code').value = '';
  focus = false;
  notice('');
  seek(-1, true);
  list();
}
async function read() {
  if (!logName || paused || position === null) return;
  const which = version, offset = position;
  let part;
  if (file) {
    const start = offset < 0 ? Math.max(0, file.size - BLOCK) : offset;
    const size = file.size;
    const bytes = await file.slice(start, start + BLOCK).arrayBuffer();
    const text = new TextDecoder('windows-1252').decode(bytes);
    part = {text, start, offset:start + bytes.byteLength, size};
  } else {
    part = await call('read', {name:logName, offset});
  }
  if (which !== version || paused) return;
  const browsingText = logName.endsWith('.session') && (!live || !$('follow').checked);
  if (!chunk.text && (browsingText || logName.endsWith('.timeline'))) {
    part = capturePage(part, offset < 0 ? part.size : chunk.before);
  }
  position = file || !$('follow').checked ? null : part.offset;
  if (!part.text && part.size === chunk.size && part.offset === chunk.offset) return;
  chunk = appendChunk(chunk, part);
  render();
}

function showStatus(s) {
  status = s;
  if (!s.owner) token = '';
  $('target').textContent = s.target || 'Logs only';
  $('state').dataset.state = s.state;
  $('state').textContent = ({idle:'Ready', opening:'Connecting', live:'Live', closing:'Closing',
    closed:'Disconnected', error:'Disconnected'})[s.state];
  $('info').textContent = s.error || (s.state === 'live' ?
    s.owner ? 'Connected. The game decides which commands it accepts.' :
    s.pair ? 'No contact from the paired tab. To take over, enter the new code displayed on the PC.' :
    'Watching the paired session.' :
    s.state === 'opening' ? 'Waiting for the serial handshake.' :
    s.state === 'closing' ? 'Finishing the current request.' :
    !s.target ? 'Select a recent capture or open a file.' :
    'Connect with the code displayed on the PC. Other tabs can watch.');
  if (live && s.session && stem(s.session) !== stem(logName)) {
    choose(true, s.session);
    lastList = 0;
  }
  // Replace only the outstanding queue notice. A cancellation below takes precedence.
  if (live && s.state === 'error' && s.error && $('notice').textContent === queuedNotice) notice(s.error);
  if (live && s.cancelled && told !== s.session) { // once per session, however it ended
    told = s.session;
    notice(unsent(s.cancelled));
  }
  controls();
}

async function update() {
  if (refreshing) return;
  refreshing = true;
  try {
    if (local) {
      const sent = token;
      try {
        const s = await call('status', {token:sent});
        if (sent !== token || pending) return;
        if (unavailable) { unavailable = false; lastList = 0; }
        showStatus(s);
      } catch (_) {
        unavailable = true;
        status = {};
        $('state').textContent = 'Host offline';
        $('state').dataset.state = 'error';
        $('target').textContent = '';
        $('info').textContent = 'Start the serial helper or open a local file.';
        controls();
      }
      if (!unavailable && Date.now() - lastList > 10000) {
        recent = (await call('logs')).logs;
        lastList = Date.now();
        list();
        // A reader who paused or does not follow stays where they are, and learns that there is more.
        const row = !file && (paused || position === null) && recent.find(row => row.name === logName);
        if (row && row.size > chunk.size) { chunk.size = row.size; place(); }
      }
    }
    if (file || (local && !unavailable && status.state !== 'opening')) await read();
  } catch (e) { notice(e.message); }
  finally { refreshing = false; }
}

async function act(action, body) {
  if (pending) return;
  pending = true;
  controls();
  try {
    const result = await call(action, body);
    if (action === 'connect') {
      token = result.token;
      status = {state:'opening', owner:true, target:status.target};
      choose(true, result.session || '');
      notice(result.session ? 'This tab now controls the running session.' : 'Pairing accepted. Waiting for the game.');
    } else if (action === 'disconnect') {
      token = '';
      if (result.cancelled) told = status.session;
      status = {state:'closing'};
      notice((result.cancelled ? unsent(result.cancelled) + ' ' : '') +
        'Closing the PC session. Use aw_serial_debug 0 on the Amiga to close its port.');
    } else {
      status.busy = true;
      $('text').value = '';
      focus = true;
      notice(queuedNotice);
    }
  } catch (e) {
    notice(e.name === 'AbortError' || e instanceof TypeError ?
      'Delivery unknown. Check the transcript before trying again.' : e.message);
  } finally { pending = false; controls(); update(); }
}

$('pair').onsubmit = e => {
  e.preventDefault();
  const code = $('code').value;
  $('code').value = '';
  if (live && !$('pair').hidden) act('connect', {code});
};
$('disconnect').onclick = () => { if (token) act('disconnect', {token}); };
function send(text) {
  if (!canSend(live, status, token, paused) || pending) return;
  const separator = text.match(/[;|]|>>/);
  if (separator) {
    notice('Send one command at a time. The link does not accept “' + separator[0] + '”.');
    return;
  }
  if (!text.trim() || !/^[ -~]{1,255}$/.test(text)) {
    notice('Enter one printable ASCII command of 1 to 255 characters.');
    return;
  }
  act('command', {token, text});
}
$('command').onsubmit = e => { e.preventDefault(); send($('text').value); };
for (const button of document.querySelectorAll('[data-command]')) button.onclick = () => send(button.dataset.command);
$('live').onclick = () => choose(true, status.session || '');
$('recent').onclick = () => choose(false, recent.length ? recent[0].name : file ? file.name : '', recent.length ? null : file);
$('refresh').onclick = () => { lastList = 0; update(); };
$('open').onchange = () => {
  const picked = $('open').files[0];
  if (picked) choose(false, picked.name, picked);
  $('open').value = '';
};
$('kind').onchange = () => {
  if (!file && logName) choose(live, stem(logName) + '.' + $('kind').value);
};
$('previous').onclick = () => seek(Math.max(0, chunk.start - BLOCK), false, chunk.start);
$('next').onclick = () => seek(chunk.offset, false);
$('tail').onclick = () => seek(-1, true);
$('filter').oninput = render;
$('pause').onclick = () => { paused = !paused; controls(); };
$('follow').onchange = () => {
  if ($('follow').checked) seek(-1, true);
  else { version++; position = null; }
};
if (!local) {
  $('state').textContent = 'Local files';
  $('info').textContent = 'For live access, open the Toolkit via localhost or 127.0.0.1 on the host PC.';
  $('refresh').disabled = true;
  $('setup').open = true;
}
choose(local, '');
async function tick() {
  await update();
  setTimeout(tick, document.hidden ? 3000 : unavailable ? 2000 :
    status.state === 'live' || status.state === 'opening' || file ? 300 : 900);
}
tick();
})();
