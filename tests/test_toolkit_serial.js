// SPDX-License-Identifier: GPL-3.0-only
'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const script = require.resolve('../amiwind-toolkit/serial.js');
const {viewText, appendChunk, canSend} = require(script);
const html = fs.readFileSync(script.replace(/\.js$/, '.html'), 'utf8');
const malicious = '<img src=x onerror="bad()">';
assert.equal(viewText('start\n' + malicious + '\nend', false, 'ImG'), malicious);
assert.equal(viewText('\x1b[32m', false, ''), '\\x1b[32m');
const evt = '{"utc":"2026-12-29T10:01:02.345678Z","event":"RX","elapsed_ms":3.41,"text":"boot\\n"}';
assert.match(viewText('partial\n'+evt, true, 'rx'), /02\.345678Z  \+3\.410 ms  RX  "boot\\n"/);
let part = appendChunk({text:'x',offset:1},{start:1,offset:4,size:4,text:'abc'});
assert.equal(part.text,'xabc');
assert.equal(appendChunk(part,{start:0,offset:2,size:2,text:'yz'}).text,'yz');
assert.equal(appendChunk(part,{start:4,offset:65540,size:65540,text:'A'.repeat(65536)}).start,4);
const paired = {owner:true,state:'live'};
for (const flag of ['owner','live','token','paused','busy']) {
  assert.equal(canSend(flag!=='live', {...paired,owner:flag!=='owner',busy:flag==='busy'},
    flag==='token'?'':'key', flag==='paused'),false);
}

// Run the page with a stub local companion. Cover the in-page transition between the two views.
const fields = {};
function element() {
  return {value:'', dataset:{}, children:[], checked:false, textContent:'',
    setAttribute(k,v){ this[k]=String(v); }, replaceChildren(){ this.children=[]; },
    appendChild(child){ this.children.push(child); }, focus(){}};
}
for (const match of html.matchAll(/ id="([^"]+)"/g)) fields[match[1]] = element();
const requests = [], ticks = [], status = {target:'Emulator 127.0.0.1:1234',state:'idle',session:''};
let session = 0, answer = 'dbg status', running = '', listed = [{name:'old.session',mtime:1000,size:8}];
const env = {
  location:{protocol:'http:',hostname:'localhost',origin:'http://localhost:8090'},
  document:{getElementById:id=>fields[id],querySelectorAll:()=>[],createElement:element},
  setTimeout(fn,ms){ if (ms!==4500) ticks.push(fn); }, clearTimeout(){}, AbortController,
  async fetch(url, opts) {
    assert(url.startsWith('http://127.0.0.1:2381/'));
    assert.equal(opts.method,'POST');
    const action = url.split('/').pop(), data = JSON.parse(opts.body);
    requests.push({action,data});
    if (action==='connect' && !running) Object.assign(status,{state:'live',session:'active'+(session++||'')+'.session',error:'',cancelled:''});
    if (action==='disconnect') Object.assign(status,{state:'closed',cancelled:answer});
    const body = {
      status:{...status,owner:data.token==='token'},
      logs:{logs:listed},
      read:{start:0,offset:malicious.length,size:malicious.length,text:malicious},
      connect:running ? {token:'token',session:running} : {token:'token'},
      command:{queued:true},disconnect:{closing:true,cancelled:answer}
    }[action];
    assert(body);
    return {ok:true,json:async()=>body};
  }
};
const flush = () => new Promise(resolve=>setImmediate(resolve));
const submit = {preventDefault(){}};
(async () => {
  vm.runInNewContext(fs.readFileSync(script,'utf8'),env);
  await flush();
  assert(fields.send.disabled);
  assert.deepEqual(requests.map(r=>r.action),['status','logs']);
  fields.code.value='012345abcdef';
  fields.pair.onsubmit(submit);
  await flush();
  assert.equal(fields.code.value,'');
  assert.equal(fields.send.disabled,false);
  assert.equal(fields.log.textContent,malicious);
  assert.equal(fields.log.innerHTML,undefined);
  fields.recent.onclick();
  await ticks.shift()();
  assert(fields.send.disabled);
  assert.equal(fields.file.textContent,'old.session');
  fields.text.value='dbg status';
  fields.command.onsubmit(submit);
  assert(!requests.some(r=>r.action==='command'));
  fields.live.onclick();
  await ticks.shift()();
  // A command joined to another one is named as such, and is not sent.
  for (const [text,sign] of [['echo a;b',';'],['echo a|b','|'],['dbg status >> x','>>']]) {
    fields.text.value=text;
    fields.command.onsubmit(submit);
    assert(fields.notice.textContent.includes('“'+sign+'”'),text);
  }
  fields.text.value='é';
  fields.command.onsubmit(submit);
  assert.match(fields.notice.textContent,/printable ASCII/);
  assert(!requests.some(r=>r.action==='command'));
  fields.text.value='dbg status';
  fields.command.onsubmit(submit);
  fields.command.onsubmit(submit);
  await flush();
  assert.deepEqual(requests.filter(r=>r.action==='command'),[{action:'command',data:{token:'token',text:'dbg status'}}]);
  assert(requests.filter(r=>r.data.code).every(r=>r.action==='connect'));
  fields.pause.onclick();
  assert(fields.send.disabled);
  fields.pause.onclick();
  // Queued is not sent. A disconnect that cancels the queued command says so, and the next status leaves it there.
  assert.match(fields.notice.textContent,/^Queued for the bridge\./);
  fields.disconnect.onclick();
  await flush();
  assert.match(fields.notice.textContent,/^Cancelled before send: “dbg status”\. The game did not receive it\. Closing/);
  await ticks.shift()();
  assert.equal(fields.state.textContent,'Disconnected');
  assert.match(fields.notice.textContent,/^Cancelled before send: “dbg status”\./);
  // A session that ends by itself says it from the status, once. Its text is shown as text.
  fields.code.value='012345abcdef';
  fields.pair.onsubmit(submit);
  await flush();
  Object.assign(status,{state:'error',error:'Serial session ended (EOFError).',cancelled:'echo '+malicious});
  await ticks.shift()();
  assert.equal(fields.notice.textContent,'Cancelled before send: “echo '+malicious+'”. The game did not receive it.');
  assert.equal(fields.info.textContent,'Serial session ended (EOFError).');
  fields.notice.textContent='later';
  await ticks.shift()();
  assert.equal(fields.notice.textContent,'later');
  // A failed console read can follow acceptance. The command area must stop saying Queued.
  fields.code.value='012345abcdef';
  fields.pair.onsubmit(submit);
  await flush();
  fields.text.value='dbg status';
  fields.command.onsubmit(submit);
  await flush();
  assert.match(fields.notice.textContent,/^Queued for the bridge/);
  const incomplete = 'Command accepted. Console capture incomplete. Do not resend.';
  Object.assign(status,{state:'error',error:incomplete,cancelled:''});
  await ticks.shift()();
  assert.equal(fields.info.textContent,incomplete);
  assert.equal(fields.notice.textContent,incomplete);
  assert(fields.send.disabled);
  fields.notice.textContent='newer notice';
  await ticks.shift()();
  assert.equal(fields.notice.textContent,'newer notice');
  // Without a cancelled command a disconnect only closes.
  fields.code.value='012345abcdef';
  fields.pair.onsubmit(submit);
  await flush();
  answer = '';
  fields.disconnect.onclick();
  await flush();
  assert.match(fields.notice.textContent,/^Closing the PC session\./);
  // Earlier and Later must each reconstruct complete formatted events, even
  // when a fixed 64 KiB boundary would cut through an acknowledgement.
  const rows = Array.from({length:1600}, (_,i) => JSON.stringify({
    utc:'2026-12-29T10:01:02.345678Z', event:i%2 ? 'ACK' : 'ACCEPTED', elapsed_ms:i, seq:i
  })+'\n').join('');
  env.TextDecoder = TextDecoder;
  fields.open.files = [{name:'closed.timeline', size:rows.length, slice(a,b) {
    return {arrayBuffer:async()=>Buffer.from(rows.slice(a,b))};
  }}];
  fields.open.onchange();
  await ticks.shift()();
  for (const earlier of [true,false]) {
    const button = earlier ? fields.previous : fields.next;
    let display = '', count = 0;
    for (;;) {
      assert(++count < 10 && fields.send.disabled);
      const page = fields.log.textContent;
      assert(!page.includes('{"utc"'), 'split event on timeline page');
      display = earlier ? page + display : display + page;
      if (button.disabled) break;
      button.onclick();
      await ticks.shift()();
    }
    assert(count >= 3);
    assert(display === viewText(rows,true,''), 'missing or repeated events');
  }
  // The text transcript also crosses 64 KiB. Earlier used to repeat the
  // beginning of the next page when the first read was clamped to zero.
  const chat = Array.from({length:5000}, (_,i) => 'P1 n=' + i + ' scene=seyda hp=55/55\r\n').join('');
  fields.open.files = [{name:'closed.session',size:chat.length,slice(a,b) {
    return {arrayBuffer:async()=>Buffer.from(chat.slice(a,b))};
  }}];
  fields.open.onchange();
  await ticks.shift()();
  for (const earlier of [true,false]) {
    const button = earlier ? fields.previous : fields.next;
    let full = '', pages = 0;
    for (;;) {
      assert(++pages < 8 && fields.send.disabled);
      const part = fields.log.textContent;
      assert(part.startsWith('P1 n=') && part.endsWith('\r\n'), 'split transcript line');
      full = earlier ? part + full : full + part;
      if (button.disabled) break;
      button.onclick();
      await ticks.shift()();
    }
    assert(pages >= 3 && full === chat, 'missing or repeated transcript text');
  }
  // A second tab watches an active session. Earlier must stop at the
  // first byte already displayed, even if the host supplied a full block.
  let growing = chat;
  const companion = env.fetch;
  env.fetch = async (url, opts) => {
    if (!url.endsWith('/read')) return companion(url, opts);
    const {name,offset} = JSON.parse(opts.body);
    assert.equal(name, status.session);
    const size = growing.length, start = offset < 0 ? Math.max(0, size - 65536) : offset;
    const text = growing.slice(start, start + 65536);
    return {ok:true,json:async()=>({start,offset:start + text.length,size,text})};
  };
  Object.assign(status,{state:'live',session:'watch.session',error:'',cancelled:''});
  await ticks.shift()();
  fields.live.onclick();
  await ticks.shift()();
  assert.equal(fields.log.textContent,chat.slice(-65536));
  let seen = fields.log.textContent;
  growing += 'new event\r\n';
  for (let i=0; !fields.previous.disabled; i++) {
    assert(i < 4 && fields.send.disabled);
    fields.previous.onclick();
    await ticks.shift()();
    seen = fields.log.textContent + seen;
  }
  assert.equal(seen.length,chat.length,'live view repeated earlier text');
  assert(seen === chat);
  assert(!fields.follow.checked);
  fields.tail.onclick();
  await ticks.shift()();
  assert.equal(fields.log.textContent,growing.slice(-65536));
  assert(fields.follow.checked && fields.send.disabled);
  // Paused with Follow on, the view stays where it is, and the size and Later still tell of new output.
  let clock = Date.now();
  env.Date = class extends Date { static now() { return clock; } };
  fields.pause.onclick();
  let still = fields.log.textContent, older = growing.length;
  growing += 'paused event\r\n';
  listed = [{name:'watch.session',mtime:1900,size:growing.length}];
  await ticks.shift()();
  assert(fields.page.textContent.endsWith(' of '+older+' bytes') && fields.next.disabled);
  clock += 10001;
  await ticks.shift()();
  assert(fields.page.textContent.endsWith(' of '+growing.length+' bytes'), fields.page.textContent);
  assert(!fields.next.disabled && fields.follow.checked && fields.log.textContent === still);
  fields.pause.onclick();
  await ticks.shift()();
  assert(fields.log.textContent.endsWith('paused event\r\n') && fields.next.disabled);
  // With Follow off it is the same.
  fields.follow.checked = false;
  fields.follow.onchange();
  still = fields.log.textContent;
  older = growing.length;
  growing += 'newest event\r\n';
  listed = [{name:'watch.session',mtime:2000,size:growing.length}];
  await ticks.shift()();
  assert(fields.page.textContent.endsWith(' of '+older+' bytes') && fields.next.disabled);
  clock += 10001;
  await ticks.shift()();
  assert(fields.page.textContent.endsWith(' of '+growing.length+' bytes'), fields.page.textContent);
  assert(!fields.next.disabled && fields.log.textContent === still);
  fields.next.onclick();
  await ticks.shift()();
  assert.equal(fields.log.textContent,'newest event\r\n');
  // The paired tab was reloaded. The page asks for the new code and goes on with the same session.
  assert(fields.pair.hidden);
  fields.code.value='012345abcdef';
  fields.pair.onsubmit(submit);
  assert(!requests.slice(-1).some(r=>r.action==='connect'));
  Object.assign(status,{pair:true});
  running = 'watch.session';
  await ticks.shift()();
  assert(!fields.pair.hidden && fields.send.disabled);
  assert.match(fields.info.textContent,/^No contact from the paired tab\./);
  fields.code.value='012345abcdef';
  await ticks.shift()();
  assert.equal(fields.code.value,'012345abcdef','a status cleared the code being typed');
  status.pair = false;
  fields.pair.onsubmit(submit);
  await flush();
  assert.equal(fields.notice.textContent,'This tab now controls the running session.');
  assert.equal(fields.file.textContent,'watch.session');
  await ticks.shift()();
  assert(fields.pair.hidden && !fields.send.disabled);
  assert.match(fields.info.textContent,/^Connected\./);
  console.log('Serial console, history, filtering, timing, command gating, cancelled commands and passive viewing passed');
})().catch(err=>{ console.error(err); process.exitCode=1; });
