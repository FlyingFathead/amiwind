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
let session = 0, answer = 'dbg status';
const env = {
  location:{protocol:'http:',hostname:'localhost',origin:'http://localhost:8090'},
  document:{getElementById:id=>fields[id],querySelectorAll:()=>[],createElement:element},
  setTimeout(fn,ms){ if (ms!==4500) ticks.push(fn); }, clearTimeout(){}, AbortController,
  async fetch(url, opts) {
    assert(url.startsWith('http://127.0.0.1:2381/'));
    assert.equal(opts.method,'POST');
    const action = url.split('/').pop(), data = JSON.parse(opts.body);
    requests.push({action,data});
    if (action==='connect') Object.assign(status,{state:'live',session:'active'+(session++||'')+'.session',error:'',cancelled:''});
    if (action==='disconnect') Object.assign(status,{state:'closed',cancelled:answer});
    const body = {
      status:{...status,owner:data.token==='token'},
      logs:{logs:[{name:'old.session',mtime:1000,size:8}]},
      read:{start:0,offset:malicious.length,size:malicious.length,text:malicious},
      connect:{token:'token'},command:{queued:true},disconnect:{closing:true,cancelled:answer}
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
  // Without a cancelled command a disconnect only closes.
  fields.code.value='012345abcdef';
  fields.pair.onsubmit(submit);
  await flush();
  answer = '';
  fields.disconnect.onclick();
  await flush();
  assert.match(fields.notice.textContent,/^Closing the PC session\./);
  console.log('Serial console, history, filtering, timing, command gating, cancelled commands and passive viewing passed');
})().catch(err=>{ console.error(err); process.exitCode=1; });
