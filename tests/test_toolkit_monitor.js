// SPDX-License-Identifier: GPL-3.0-only
// The Toolkit Monitor page (amiwind-toolkit/monitor.html) on a sample run, for tests/test_toolkit_monitor.py:
//   node tests/test_toolkit_monitor.js amiwind-toolkit/monitor.html answers.json
// answers.json maps endpoint paths (without the query) to the server's answers. DOM stubbed: no browser claim.
'use strict';
const fs = require('fs'), vm = require('vm');
const [htmlFile, answersFile] = process.argv.slice(2);
const answers = JSON.parse(fs.readFileSync(answersFile, 'utf8'));
const elements = new Map(), requested = [];
function node(tag) {
  return {tag, textContent: '', className: '', value: '', checked: false, hidden: false, style: {}, children: [], title: '',
    scrollTop: 0, clientHeight: 100, get scrollHeight() { return this.textContent.length; }, innerHTML: '',
    get options() { return this.children; },
    append(...c) { this.children.push(...c); if (this.tag === 'select' && !this.value && c[0]) this.value = c[0].value; },
    replaceChildren(...c) { this.children = c; }, setAttribute(k, v) { this[k] = v; }, addEventListener() {}};
}
function element(id) {
  if (!elements.has(id)) {
    const e = node(['run', 'logpick'].includes(id) ? 'select' : 'div');
    // the boxes the page's HTML marks checked
    if (['follow', 'showcores', 'showram', 'showdiskr', 'showdiskw', 'showfiler', 'showfilew'].includes(id)) e.checked = true;
    elements.set(id, e);
  }
  return elements.get(id);
}
const context = vm.createContext({console, JSON, Math, Date, Number, String, Array, Object, Error, Infinity, NaN, Promise,
  URLSearchParams, URL, Float64Array,
  location: {href: 'http://127.0.0.1/amiwind-toolkit/monitor.html', search: ''},
  history: {replaceState() {}},
  document: {hidden: false, getElementById: element, createElement: node, addEventListener() {}},
  window: {}, setTimeout() { return 0; }, clearTimeout() {},
  // an earlier visit saved "follow latest" off: the page must start following anyway
  localStorage: {getItem: () => '{"latest":false,"stage":true}', setItem() {}},
  sessionStorage: {getItem: () => null, setItem() {}},
  fetch: async path => {
    requested.push(path);
    const key = path.split('?')[0], offset = Number((/[?&]offset=(-?\d+)/.exec(path) || [])[1]);
    let body = answers[key] || {ok: false, error: 'not in the sample'};
    // a range read from the end of the sample answers nothing new, as the server does for a log that did not grow
    if (body.ok && Number.isFinite(body.next) && offset >= body.next) body = Object.assign({}, body, {offset, next: offset, text: ''});
    return {json: async () => JSON.parse(JSON.stringify(body))};
  }});
const html = fs.readFileSync(htmlFile, 'utf8');
vm.runInContext(html.split(/<script>\s*/)[1].split('</script>')[0], context);
setTimeout(async () => {
  const followLatestAtLoad = element('followlatest').checked;
  const facts = element('facts').children.map(c => c.textContent).join(' | ');
  const out = {status: element('status').textContent, facts, stages: element('stages').children.length,
    log: vm.runInContext('S.log', context), text: element('log').textContent,
    methods: requested.length, results: element('results').children.length,
    timeline: element('timelinenote').textContent, chart: element('timelinechart').innerHTML};
  // red stretches: under 2.5 cores held 30 s or more
  out.red = JSON.parse(vm.runInContext('JSON.stringify(redStretches([[0,1],[10,2],[40,1],[50,5],[60,2],[70,2],[80,6],[90,1],[100,1],[130,1]],2.5,30))', context));
  // the overall progress bar (percent and expected finish), then the finished and the missing-progress states
  out.overall = {hidden: element('overall').hidden, width: element('overallfill').style.width, text: element('overalltext').textContent,
    now: element('overallbar')['aria-valuenow']};
  vm.runInContext('renderOverall({status:"passed",counts:{passed:3,total:4}})', context);
  out.overallDone = {width: element('overallfill').style.width, cls: element('overallfill').className, text: element('overalltext').textContent};
  vm.runInContext('renderOverall(null)', context);
  out.overallNone = element('overall').hidden;
  // a failed run: the failed stage, its exit and its error line under the progress line, with the link to FAILURE.md;
  // hidden while the run is not failed; without the failure record the failed stages of the progress file are named
  out.failureRunning = element('failbox').hidden;
  vm.runInContext('S.failure = {run: S.run, source: "build", record: {stage: "chim", error: "ValueError: x is not in the subpath of /owned",' +
    ' failed_stages: [{name: "chim", number: 27, returncode: 1}]}}; renderFailure({status: "failed", stages: []})', context);
  out.failure = {hidden: element('failbox').hidden, what: element('failwhat').textContent, href: element('faillink').href};
  vm.runInContext('S.failure = null; renderFailure({status: "failed", stages: [{name: "rooms", status: "failed"}]})', context);
  out.failureBare = element('failwhat').textContent;
  vm.runInContext('renderFailure({status: "passed", stages: []})', context);
  out.failurePassed = element('failbox').hidden;
  // a result row of a build whose stages passed and whose perf guard failed: its own amber state, sections on hover
  out.perfCell = JSON.parse(vm.runInContext('JSON.stringify((c => ({text: c.textContent, cls: c.className, title: c.title}))(resultStatusCell({outcome:"passed-perf-guard-failed",status:"failed",perf_failing:["fog 12 %","draw 9 %"]})))', context));
  out.failedCell = JSON.parse(vm.runInContext('JSON.stringify((c => ({text: c.textContent, cls: c.className}))(resultStatusCell({status:"failed"})))', context));
  // the machine view
  vm.runInContext('renderMachine({ok:true,jobs:[{name:"amiwind-gate-5320",kind:"gate",cpu_pct:350,cores:3.5,mem:"1GiB"},{name:"aw-pregate-x",kind:"pregate",cpu_pct:100,cores:1,mem:"2GiB"}],cores_used:4.5,machine_cores:24})', context);
  out.machine = {hidden: element('machine').hidden, note: element('machinenote').textContent, rows: element('machinejobs').children[0].children.length};
  vm.runInContext('renderMachine({ok:false})', context);
  out.machineOff = element('machine').hidden;
  // the machine's own CPU percent beside the jobs' share (TOOLKIT-MACHINE-CPU-TOTAL-77)
  const cpuNote = extra => { vm.runInContext('renderMachine(Object.assign({ok:true,jobs:[{name:"aw-a",kind:"job",cpu_pct:1110,cores:11.1}],cores_used:11.1,machine_cores:24},' + extra + '))', context); return element('machinenote').textContent; };
  out.cpuNotes = {
    old: cpuNote('{}'),
    measuring: cpuNote('{vm_cpu_percent:null}'),
    vm: cpuNote('{vm_cpu_percent:52.4}'),
    fresh: cpuNote('{vm_cpu_percent:52.4,hwinfo:{percent:61.3,age_seconds:3.2,stale:false}}'),
    stale: cpuNote('{vm_cpu_percent:52.4,hwinfo:{percent:61.3,age_seconds:600,stale:true}}'),
    missing: cpuNote('{hwinfo:{error:"sensor log not readable"}}')
  };
  // the timeline's two checkboxes: each line shows or hides by its box (both on by default)
  const bars = '[{name:"chim",status:"passed",start:0,end:200}]', mem = '[[0,1],[100,2],[200,3]]', cores = '[[0,4],[100,5],[200,6]]';
  const draw = () => { vm.runInContext('renderTimeline(' + bars + ',{cores:' + cores + ',memory:' + mem + ',memLimit:4,now:200,label:"t"})', context);
    const h = element('timelinechart').innerHTML; return {cores: h.includes('stroke="#8bd5ff"'), ram: h.includes('stroke="#ffb454"')}; };
  out.linesBoth = draw();
  element('showcores').checked = false; out.linesNoCores = draw();
  element('showcores').checked = true; element('showram').checked = false; out.linesNoRam = draw();
  element('showcores').checked = false; out.linesNone = draw();
  element('showcores').checked = true; element('showram').checked = true;
  // TOOLKIT-DISK-IO-MONITOR-76: the live run at load (build-progress.json with `io`): the rates line and the gathered rates
  out.ioLine = element('ioline').textContent;
  out.liveIo = JSON.parse(vm.runInContext('JSON.stringify(S.liveIo)', context));
  // one strip per measure, stacked on the same time axis, each with its own scale and label, from a finished run's timeline
  const ioTl = '{disk_source:"cgroup",disk_read_bps:[[0,null],[100,4e6],[200,4e6]],disk_write_bps:[[0,null],[100,0],[200,1e6]],' +
    'file_read_bps:[[0,0],[100,9e7],[200,1e7]],file_write_bps:[[0,0],[100,1e3],[200,1e3]]}';
  const ioBars = '[{name:"chim",status:"passed",start:0,end:200,cores:5,io:{rchar:9e8,wchar:8e6,read_bytes:5e6,write_bytes:7e6,io_source:"proc",' +
    'io_peak:{file_read_bps:[100,9e7]}}},{name:"image",status:"passed",start:100,end:200}]';
  const drawIo = (o) => { vm.runInContext('renderTimeline(' + ioBars + ',{cores:' + cores + ',memory:' + mem + ',memLimit:4,now:200,label:"t"' + (o || ',io:' + ioTl) + '})', context);
    return element('timelinechart').innerHTML; };
  const colours = {cores: '#8bd5ff', memory: '#ffb454', disk_read_bps: '#5fd08a', disk_write_bps: '#e07aa8', file_read_bps: '#b48cff', file_write_bps: '#d4d46a'};
  const strokes = h => Object.fromEntries(Object.entries(colours).map(([k, c]) => [k, h.includes('stroke="' + c + '"')]));
  let h = drawIo();
  out.strips = {strokes: strokes(h), order: JSON.parse(vm.runInContext('JSON.stringify(S.tlGeom.bands.map(b => b.key))', context)),
    bands: JSON.parse(vm.runInContext('JSON.stringify(S.tlGeom.bands)', context)), marked: h.split('not recorded in this build').length - 1,
    width: Number(/<svg width="(\d+)"/.exec(h)[1]), labels: ['Disk read (scale 5.0 MB/s)', 'File read (scale 100.0 MB/s)', 'peak 90.0 MB/s at 1 min 40 s', 'Cores used (max'].filter(t => h.includes(t))};
  out.stageDetail = vm.runInContext('stageDetail(0)', context);
  out.stageDetailText = element('timelinedetail').textContent;
  out.stageDetailOther = vm.runInContext('stageDetail(1)', context);
  out.ioHover = vm.runInContext('hoverAt(4 + (S.tlGeom.W - 8) * 150 / 200)', context);
  element('showfiler').checked = false; out.noFileRead = strokes(drawIo()); element('showfiler').checked = true;
  // an old profile without I/O: Cores and Memory as before, each I/O strip marked
  h = drawIo(',io:null');
  out.oldProfile = {strokes: strokes(h), marked: h.split('not recorded in this build').length - 1, detail: vm.runInContext('stageDetail(1)', context)};
  // a phone's width: the chart fits the panel
  element('timelinechart').clientWidth = 340; out.phoneWidth = Number(/<svg width="(\d+)"/.exec(drawIo())[1]); delete element('timelinechart').clientWidth;
  // the machine view with read and write per container, and one container's own strips (a job without a build profile)
  vm.runInContext('renderMachine({ok:true,io:true,io_every:15,jobs:[{name:"aw-kitcheck",kind:"job",cpu_pct:13,cores:0.13,mem:"1GiB",' +
    'io:{file_read_bps:4e6,file_write_bps:0,disk_read_bps:0,disk_write_bps:1e4,age_seconds:3}},{name:"aw-x",kind:"job",cpu_pct:1,cores:0.01}],cores_used:0.14,machine_cores:24,' +
    'io_cost:{reads:12,seconds_per_read:0.0634}})', context);
  const mt = element('machinejobs').children[0];
  out.machineIo = {note: element('machinenote').textContent, head: mt.children[0].children.map(c => c.textContent), row: mt.children[1].children.map(c => c.textContent),
    unread: mt.children[2].children.map(c => c.textContent), pick: mt.children[1].className};
  out.machineJob = vm.runInContext('renderMachineJob({ok:true,name:"aw-kitcheck",kind:"job",io_every:15,readings:[[1000,0.1,1073741824,null,null,null,null],' +
    '[1015,0.13,1610612736,0,10000,4000000,0],[1030,0.12,1610612736,0,0,4000000,0]]})', context);
  out.machineJobHead = element('machinechart').children[0].textContent;
  // what each job does (CONTAINER-DESCRIPTION-IN-TOOLKIT-77): a cut-off line under each name (its tickets as Dev Tracker
  // links first, or why it has none, then the description), the activity column with an idle row in red and the Dev
  // Tracker's warning triangle beside its name, and a row click opens its facts above its strips: from a record, a
  // label, a gate (its branch and gated commit), a services entry, two idle sandboxes, nothing, and an older server that
  // sends no description fields
  const t0 = Date.now() / 1000;
  const act = (state, since, last, what, quiet, watching, limit, from) => '{state:"' + state + '",since:' + (t0 - since) + ',last:' +
    (last == null ? 'null' : t0 - last) + ',what:' + what + ',quiet_s:' + quiet + ',watching_s:' + watching + ',limit_s:' + limit + ',limit_from:"' + from + '"}';
  vm.runInContext('renderMachine({ok:true,io:true,io_every:15,jobs:[' +
    '{name:"aw-wk-job1",kind:"job",cpu_pct:12,cores:0.12,mem:"1GiB",what:"Shows what each container does",source:"record",' +
    'started:"2026-12-26 00:49 +0200 / 2026-12-25 22:49 UTC",started_epoch:' + (t0 - 3700) + ',started_from:"record",' +
    'started_by:"the coordinator",branch:"v0.0.77-job1",base:"9d28cf69538a8a4e7ff02c8c0c543b3a97f3304f",image:"amiwind-gate-node:002-upd",' +
    'tickets:["A-TODO-77","A-BUG-77","NOT-KNOWN-77"],ticket_kinds:{"A-TODO-77":"todo","A-BUG-77":"bug","NOT-KNOWN-77":null},' +
    'brief:"briefs/job1.md",job:"job1",purpose:"worker-sandbox",service:null,activity:' + act('active', 3700, 5, '{cores:0.4}', 5, 3700, 1800, 'default') + '},' +
    '{name:"aw-wk-job2",kind:"job",cpu_pct:1,cores:0.01,what:"The line on its label",source:"label",started:null,started_epoch:null,tickets:[],' +
    'no_ticket:"no ticket: a scratch probe",job:"job2",purpose:null},' +
    '{name:"amiwind-gate-suite-77",kind:"gate",cpu_pct:300,cores:3,what:"Gate 77: its suite part.",source:"name",started:null,' +
    'started_epoch:' + (t0 - 90) + ',started_from:"container",started_by:"gate run 77 of branch v0.0.77-x",image:"amiwind-gate-node:002",' +
    'gate:{number:77,part:"suite",commit:"96d01a1738",branch:"v0.0.77-x",worktree:"x",claimed:"2026-12-26 01:29:17 +0200",dirty:0},' +
    'tickets:["POSTER-SKIP-77"],ticket_kinds:{"POSTER-SKIP-77":"todo"},activity:' + act('watching', 600, null, 'null', 600, 600, 1800, 'settings') + '},' +
    '{name:"aw-gallery-posters",kind:"job",cpu_pct:1,cores:0.01,what:"Makes the preview pictures",source:"service",service:"gallery_posters",' +
    'started_by:"the service gallery_posters of the services list",job:"gallery73",purpose:"gallery-posters",tickets:["TOOLKIT-PROGRESS-GALLERY-73"],' +
    'ticket_kinds:{"TOOLKIT-PROGRESS-GALLERY-73":"todo"},activity:' + act('watching', 600, null, 'null', 600, 600, 86400, 'services') + '},' +
    '{name:"aw-wk-machinecpu77",kind:"job",cpu_pct:0,cores:0,what:"Shows the whole computer\'s CPU",source:"record",tickets:["MACHINE-CPU-77"],' +
    'ticket_kinds:{"MACHINE-CPU-77":"todo"},activity:' + act('idle', 3600, 2520, '{file_read_bps:2048}', 2520, 3600, 1800, 'default') + '},' +
    '{name:"aw-wk-staleclose77",kind:"job",cpu_pct:0,cores:0,what:"Closes the stale tracker entries",source:"label",tickets:[],no_ticket:"no ticket: none was recorded when it started",' +
    'activity:' + act('idle', 1900, null, 'null', 1900, 1900, 1800, 'default') + '},' +
    '{name:"aw-odd",kind:"job",cpu_pct:1,cores:0.01,what:null,source:"none",tickets:[],no_ticket:"no ticket: nothing names one",activity:null},' +
    '{name:"aw-old",kind:"job",cpu_pct:1,cores:0.01}],cores_used:3.15,machine_cores:24})', context);
  const textOf = n => n.children.length ? n.children.map(textOf).join('') : n.textContent;
  const linksOf = n => [...(n.tag === 'a' ? [{text: n.textContent, href: n.href, target: n.target, rel: n.rel}] : []), ...n.children.flatMap(linksOf)];
  out.whatHead = element('machinejobs').children[0].children[0].children.map(c => c.textContent);
  out.whatRows = element('machinejobs').children[0].children.slice(1).map(tr => {
    const n = tr.children[0], lineDiv = n.children.find(c => /^mwhat/.test(c.className)), tri = n.children.find(c => c.className === 'itri');
    return {name: n.textContent, cls: tr.className, title: tr.title, nameTitle: n.title, line: textOf(lineDiv), lineLinks: linksOf(lineDiv),
      triangle: tri ? {title: tri.title, svg: tri.innerHTML} : null, act: tr.children[6].textContent, actCls: tr.children[6].className,
      actTitle: tr.children[6].title, cells: tr.children.length};
  });
  out.whatBoxAtStart = element('machinewhat').hidden;
  const factsOf = () => Object.fromEntries(element('machinewhat').children.map(r => [r.children[0].textContent, textOf(r.children[1])]));
  out.whatBox = {};
  for (const name of ['aw-wk-job1', 'aw-wk-job2', 'amiwind-gate-suite-77', 'aw-gallery-posters', 'aw-wk-machinecpu77', 'aw-odd', 'aw-old']) {
    await vm.runInContext('pickMachineJob(' + JSON.stringify(name) + ')', context);
    out.whatBox[name] = {hidden: element('machinewhat').hidden, facts: factsOf(), links: linksOf(element('machinewhat')),
      boxCls: element('machinewhat').className, picked: element('machinejobs').children[0].children.filter(tr => / picked/.test(tr.className)).length};
  }
  await vm.runInContext('pickMachineJob("aw-old")', context);       // the same row again closes the box
  out.whatBoxClosed = element('machinewhat').hidden;
  // without --machine-io: no activity column, the facts say so, and a row click asks for no readings
  const before = requested.filter(p => p.startsWith('/monitor/machine/')).length;
  vm.runInContext('renderMachine({ok:true,jobs:[{name:"aw-wk-solo",kind:"job",cpu_pct:1,cores:0.01,what:"Alone",source:"label",tickets:[],' +
    'no_ticket:"no ticket: nothing names one"}],cores_used:0.01,machine_cores:24})', context);
  await vm.runInContext('pickMachineJob("aw-wk-solo")', context);
  out.noIo = {head: element('machinejobs').children[0].children[0].children.map(c => c.textContent), facts: factsOf(),
    fetched: requested.filter(p => p.startsWith('/monitor/machine/')).length - before};
  await vm.runInContext('pickMachineJob("aw-wk-solo")', context);
  // a finished-run timeline with a red stretch: select it, then fullscreen on and off (the overlay fallback)
  vm.runInContext('renderTimeline([{name:"chim",status:"passed",start:0,end:200}],{cores:[[0,1],[10,1],[60,1],[70,9],[200,9]],now:200,label:"t"})', context);
  out.redLine = element('timelinechart').innerHTML.includes('stroke="#ff4040"');
  out.sel = JSON.parse(vm.runInContext('JSON.stringify(selectStretch(0))', context));
  out.detail = element('timelinedetail').textContent;
  out.highlight = element('timelinechart').innerHTML.includes('#ffe28a');
  out.full1 = vm.runInContext('toggleFullscreen()', context);
  out.fullClass = element('timeline').className;
  out.full2 = vm.runInContext('toggleFullscreen()', context);
  out.fullClassAfter = element('timeline').className;
  out.hover = vm.runInContext('S.tlGeom ? hoverAt(4 + (S.tlGeom.W - 8) * 30 / 200) : ""', context);
  // a finished run: Started at and Ended at rows; "failed" counted from its stage list (one failed, one cancelled)
  vm.runInContext('renderProgress({run:"r",status:"failed",started_at:"2026-11-13T20:00:00+02:00",ended_at:"2026-11-13T20:00:56+02:00",' +
    'elapsed_seconds:56,counts:{passed:1,running:0,pending:0,failed:2,total:3},stages:[{name:"a",status:"passed"},' +
    '{name:"world-survey",status:"failed"},{name:"b",status:"cancelled"}]})', context);
  out.finished = element('facts').children.map(c => c.textContent).join(' | ');
  // no build running: what runs now leads (summary line, Machine panel first, "Last build: ..." header)
  vm.runInContext('renderMachine({ok:true,jobs:[{name:"amiwind-gate-smoke-10690",kind:"gate",cpu_pct:120,cores:1.2,mem:"1GiB"},' +
    '{name:"aw-a",kind:"test",cpu_pct:50,cores:0.5},{name:"aw-b",kind:"test",cpu_pct:50,cores:0.5}],cores_used:2.2,machine_cores:24})', context);
  out.idleLayout = {now: element('nowline').textContent, order: element('machine').style.order, title: element('progresstitle').textContent};
  // a build running: the build stays first
  vm.runInContext('renderProgress({run:"r",status:"running",started_at:"2026-11-13T20:00:00+02:00",elapsed_seconds:5,counts:{total:1},stages:[{name:"a",status:"running"}]})', context);
  out.busyLayout = {now: element('nowline').textContent, order: element('machine').style.order, title: element('progresstitle').textContent};
  // the stall banner (on by default)
  vm.runInContext('renderStall([{run:"r1",mtime:Date.now()/1000,stall:{state:"stalled",since:600,reason:"chim: no progress"}},{run:"r2",stall:{state:"ok"}}])', context);
  out.banner = {hidden: element('stallbanner').hidden, text: element('stallbanner').textContent};
  vm.runInContext('renderStall([])', context);
  out.bannerOff = element('stallbanner').hidden;
  // the run list read again: a new run is marked, the selection stays
  answers['/monitor/runs.json'] = {ok: true, runs: [{run: '2026_10_11_v0.0.36-dev3_miniwind-vivec-stage-a_abc1234', mtime: 9e9, progress: false},
    ...(answers['/monitor/runs.json'].runs || [])]};
  await vm.runInContext('refreshRuns()', context);
  out.followLatestAtLoad = followLatestAtLoad;
  out.runOptions = element('run').options.map(o => o.textContent);
  out.runValue = element('run').value;
  process.stdout.write(JSON.stringify(out) + '\n');
}, 300);
