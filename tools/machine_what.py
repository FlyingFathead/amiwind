#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""What each container of the Toolkit Monitor's machine view does, and whether it is still doing anything
(amiwind-toolkit/monitor.html, the Machine panel).

tools/toolkit_serve.py --machine-jobs lists the gates, test sessions, pregates and jobs using the machine by their
container names, and a name alone rarely says what a container is doing. So each listed container also gets:

  what            one plain line: what it does; None when nothing says so (the page then shows "no description")
  source          where `what` came from: 'record', 'label', 'service', 'name' or 'none'
  started         when it started, as its record or its label wrote it (a full stamp), else None
  started_epoch   the same in epoch seconds; the container's own creation time when nothing else says
  started_from    'record', 'label', 'container' or None
  started_by      who started it: its record or its amiwind.started-by label, else what is known for certain (the
                  services entry that keeps it running, the gate run and the branch it gates, the build launcher and
                  its run), else None
  started_by_from 'record', 'label', 'service', 'gate', 'name' or None
  tickets         the tracker ids it works on (a list, maybe empty)
  tickets_from    'record', 'label', 'service', 'branch' (the work items naming the branch a gate gates) or None
  no_ticket       with no tickets: one plain line saying why ("no ticket: a service (NAME)"), never a blank
  brief           the path of its brief as its record names it, else None
  job, purpose    its job (record or amiwind.job label) and its amiwind.purpose label, else None
  branch, base    a worker sandbox's branch and base commit (record, else the amiwind.branch / amiwind.base labels)
  gate            a gate container's {'number', 'part', 'commit', 'branch', 'worktree', 'claimed', 'dirty'} from the
                  gate's own records (--machine-gates DIR), else {'number', 'part'} from its name; None otherwise
  image           the image it runs, as docker lists it
  service         the name of the services-list entry that described it, else None
  idle_limit_minutes  a services entry's own limit for the activity view ("idle_minutes"), else None

Taken from, in this order (a later source fills only what an earlier one left empty):
  1. a job record (--machine-records PREFIX=DIR): a container named PREFIX + JOB has its record at DIR/JOB.json, a JSON
     object with "what", "started", "tickets", "brief", "started_by", "branch", "base" and "no_ticket" (and "container",
     which must then be this container's name). The record wins over the labels: it can change while the container
     runs, a label cannot.
  2. the container's own labels amiwind.what, amiwind.started, amiwind.tickets (space separated), amiwind.no-ticket,
     amiwind.started-by, amiwind.branch and amiwind.base, read with one `docker ps` per refresh together with
     amiwind.job, amiwind.purpose, the image and the container's creation time.
  3. a services list (--machine-services FILE): a JSON object {"services": [{"name", "why", "container", "ticket",
     "idle_minutes"}, ...]}; the entry whose "container" (a name, or a list of names) is this container gives its
     "what" line (else its "why"), its tickets ("ticket" or "tickets") and its idle limit.
  4. the container's name, only for the names the project's own tools give and only for what the name says for
     certain: a gate's number and part (amiwind-gate-PART-N), a pregate check (aw-pregate-*) with its amiwind.purpose
     label, a build's run name (aw-build-RUN), each with the job and purpose labels beside it. A gate's branch and
     gated commit come from the gate's own claim and repository records (--machine-gates DIR: claim-N/owner and
     par-N-repo.out), its tickets from the work items whose "branch" is that branch.
  5. nothing: what is None and source 'none', so the gap shows on the page instead of a made-up line.

The ACTIVITY of a container (Activity) comes from the readings the machine view already takes (--machine-io, one per
container every 15 s): a reading counts as activity when the container used more than ACTIVE_CORES cores or read or
wrote any byte (disk or file) since the reading before it. A container whose last activity is older than its limit,
and that has been watched at least that long, is idle; one watched for less than the limit is "watching", never
guessed at.

Read only and bounded: one fixed `docker ps` (an argument list made here, never from a request), the record of a
listed container only (its job name checked against a strict pattern, the file inside DIR and at most RECORD_MAX
bytes), the one services file, a gate's two small records and its worktree's HEAD; each file is read again only when
its time or size changes. Standard library only.
"""
import json
import re
import subprocess
import threading
from datetime import datetime
from pathlib import Path

LABEL_KEYS = ('amiwind.started', 'amiwind.tickets', 'amiwind.no-ticket', 'amiwind.started-by', 'amiwind.branch',
              'amiwind.base', 'amiwind.job', 'amiwind.purpose', 'amiwind.what')
# name, creation time, image, the labels; the description last, so a tab inside it stays in it
PS_FORMAT = '\t'.join(['{{.Names}}', '{{.CreatedAt}}', '{{.Image}}'] + ['{{.Label "%s"}}' % k for k in LABEL_KEYS])
DOCKER_TIMEOUT = 10
RECORD_MAX = 1 << 20           # a job record bigger than this is not read
SERVICES_MAX = 4 << 20         # nor a services list bigger than this
GATE_FILE_MAX = 4096           # the bytes of a gate record or a HEAD file read (the first line is all that is used)
WHAT_MAX = 1000                # the longest line passed on; a longer one is cut and ends with an ellipsis
SHORT_MAX = 300                # a stamp, a path, a job or purpose label
TICKETS_MAX = 20
IDLE_MINUTES_MAX = 7 * 24 * 60  # the longest idle limit a services entry may give (a week)
ACTIVE_CORES = 0.05            # more cores than this in a reading's window is activity; so is any byte read or written
RATE_KEYS = ('disk_read_bps', 'disk_write_bps', 'file_read_bps', 'file_write_bps')
PREFIX = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,60}$')
JOB = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$')
TICKET = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$')
COMMIT = re.compile(r'^[0-9a-f]{4,40}$')
BRANCH = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$')
# a full stamp ("2026-12-26 00:49 +0200 / 2026-12-25 22:49 UTC"), docker's CreatedAt ("2026-12-25 22:49:12 +0000 UTC")
STAMP = re.compile(r'(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)(?::(\d\d))?(?:\.\d+)? ?([+-]\d\d:?\d\d)(?![0-9])')
STAMP_UTC = re.compile(r'(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)(?::(\d\d))? ?(?:UTC|Z)\b')
# the names the project's own tools give (tools/aw_service.py, the gate and the pregate)
GATE = re.compile(r'^amiwind-gate-(?:stage-(\d{1,7})-([A-Za-z0-9_.-]{1,60})|([a-z]{2,20})-(\d{1,7})(?:-([A-Za-z0-9_.-]{1,60}))?)$')
PREGATE = re.compile(r'^aw-pregate-(?:([a-z][a-z0-9]{0,30})-)?\d{1,10}$')
BUILD = re.compile(r'^aw-build-(.{1,120})$')
# a build run's name (docs/BUILD_NAMES: YYYY_MM_DD_vX.Y.Z[-suffix]_<purpose>[-tryN]_<gitshort>)
RUN_NAME = re.compile(r'^\d{4}_\d{2}_\d{2}_(v\d+\.\d+\.\d+(?:-[A-Za-z0-9]+)?)_(.+)_([0-9a-f]{6,40})$')
# a gate's own records: par-N-repo.out's first line and claim-N/owner
GATE_REPO = re.compile(r'^gate (\d{1,7}) repo (.{1,400}?) head ([0-9a-f]{4,40}) dirty (\d{1,7})\s*$')
GATE_CLAIM = re.compile(r'^gate (\d{1,7}) claimed (\d{4}-\d\d-\d\d \d\d:\d\d(?::\d\d)? [+-]\d{4})\b')


def line(value, most=WHAT_MAX):
    """VALUE as one plain line (control characters and runs of spaces made one space), cut to MOST characters with an
    ellipsis; None for anything that is not a non-empty string."""
    if not isinstance(value, str):
        return None
    text = ' '.join(re.sub(r'[\x00-\x1f\x7f]', ' ', value).split())
    if not text:
        return None
    return text if len(text) <= most else text[:most - 1].rstrip() + '\u2026'


def tickets_of(value):
    """The tracker ids in VALUE (a list, or one space separated string): each a strict id, at most TICKETS_MAX, in
    order, no repeats."""
    items = value.split() if isinstance(value, str) else value if isinstance(value, list) else []
    out = []
    for t in items:
        if isinstance(t, str) and TICKET.match(t.strip()) and t.strip() not in out:
            out.append(t.strip())
    return out[:TICKETS_MAX]


def commit_of(value):
    return value.strip().lower() if isinstance(value, str) and COMMIT.match(value.strip().lower()) else None


def branch_of(value):
    return value.strip() if isinstance(value, str) and BRANCH.match(value.strip()) and '..' not in value else None


def stamp_epoch(text):
    """Epoch seconds of the first full stamp in TEXT (a time with its zone offset, or a UTC time), or None."""
    if not isinstance(text, str):
        return None
    for pattern, zone in ((STAMP, None), (STAMP_UTC, '+0000')):
        m = pattern.search(text)
        if not m:
            continue
        try:
            when = datetime.strptime('%s %s:%s %s' % (m.group(1), m.group(2), m.group(3) or '00',
                                                      (zone or m.group(4)).replace(':', '')), '%Y-%m-%d %H:%M:%S %z')
        except ValueError:
            continue
        return round(when.timestamp(), 1)
    return None


def container_labels(docker, run=subprocess.run, timeout=DOCKER_TIMEOUT):
    """{name: {'created_epoch', 'image', 'started', 'tickets', 'no_ticket', 'started_by', 'branch', 'base', 'job',
    'purpose', 'what'}} of the running containers, from one `docker ps` that only lists; None when docker cannot be
    asked (the descriptions then come from the files only)."""
    try:
        out = run([docker, 'ps', '--no-trunc', '--format', PS_FORMAT], capture_output=True, text=True, encoding='utf-8',
                  errors='replace', timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    found = {}
    for raw in (out.stdout or '').splitlines():
        cells = raw.split('\t', len(LABEL_KEYS) + 2)
        if len(cells) != len(LABEL_KEYS) + 3 or not cells[0].strip():
            continue
        (name, created, image, started, tickets, no_ticket, started_by, branch, base, job, purpose,
         what) = (c.strip() for c in cells)
        found[name] = {'created_epoch': stamp_epoch(created), 'image': line(image, SHORT_MAX),
                       'started': line(started, SHORT_MAX), 'tickets': tickets_of(tickets),
                       'no_ticket': line(no_ticket, SHORT_MAX), 'started_by': line(started_by, SHORT_MAX),
                       'branch': branch_of(branch), 'base': commit_of(base), 'job': line(job, SHORT_MAX),
                       'purpose': line(purpose, SHORT_MAX), 'what': line(what)}
    return found


class Records:
    """The job records of --machine-records PREFIX=DIR: the container PREFIX + JOB has its record at DIR/JOB.json."""

    def __init__(self, prefix, folder):
        if not PREFIX.match(prefix or ''):
            raise ValueError('the container name prefix is letters, digits and . _ - (for example aw-wk-)')
        self.prefix, self.folder = prefix, Path(folder)
        self.kept, self.lock = {}, threading.Lock()

    def job_of(self, name):
        """The job a container NAME is the sandbox of, or None (another name, or a job name of other characters)."""
        if not isinstance(name, str) or not name.startswith(self.prefix):
            return None
        job = name[len(self.prefix):]
        return job if JOB.match(job) else None

    def get(self, name):
        """The record's fields for container NAME (record_fields), or None when it has no readable record of its own.
        'has' names the fields the record holds (so an empty one still wins)."""
        job = self.job_of(name)
        if job is None:
            return None
        path = self.folder / (job + '.json')
        try:
            st = path.stat()
        except OSError:
            return None
        if st.st_size > RECORD_MAX:
            return None
        key = (st.st_mtime_ns, st.st_size)
        with self.lock:
            kept = self.kept.get(job)
            if kept and kept[0] == key:
                return kept[1]
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError, UnicodeDecodeError):
            raw = None
        rec = record_fields(raw, name, job)
        with self.lock:
            self.kept[job] = (key, rec)
        return rec

    def keep_only(self, names):
        """Forget the records of the containers no longer listed (the kept set stays as small as the list)."""
        jobs = {self.job_of(n) for n in names}
        with self.lock:
            for job in [j for j in self.kept if j not in jobs]:
                del self.kept[job]


def record_fields(raw, name, job):
    """The fields of one job record RAW for container NAME, or None when RAW is not a record of that container."""
    if not isinstance(raw, dict) or raw.get('container') not in (None, name):
        return None
    has = {k for k in ('what', 'started', 'tickets', 'brief', 'started_by', 'branch', 'base', 'no_ticket') if k in raw}
    return {'job': line(raw.get('job'), SHORT_MAX) or job, 'what': line(raw.get('what')),
            'started': line(raw.get('started'), SHORT_MAX), 'tickets': tickets_of(raw.get('tickets')),
            'brief': line(raw.get('brief'), SHORT_MAX), 'started_by': line(raw.get('started_by'), SHORT_MAX),
            'branch': branch_of(raw.get('branch')), 'base': commit_of(raw.get('base')),
            'no_ticket': line(raw.get('no_ticket'), SHORT_MAX), 'has': sorted(has)}


class Services:
    """--machine-services FILE: {container name: {'name', 'what', 'tickets', 'idle_minutes'}}, read again when the file
    changes."""

    def __init__(self, path):
        self.path = Path(path)
        self.kept, self.lock = (None, {}), threading.Lock()

    def lookup(self):
        try:
            st = self.path.stat()
        except OSError:
            return {}
        key = (st.st_mtime_ns, st.st_size)
        with self.lock:
            if self.kept[0] == key:
                return self.kept[1]
        found = {}
        if st.st_size <= SERVICES_MAX:
            try:
                doc = json.loads(self.path.read_text(encoding='utf-8'))
            except (OSError, ValueError, UnicodeDecodeError):
                doc = None
            for s in (doc.get('services') if isinstance(doc, dict) and isinstance(doc.get('services'), list) else []):
                if not isinstance(s, dict):
                    continue
                names = s.get('container')
                names = [names] if isinstance(names, str) else names if isinstance(names, list) else []
                said = line(s.get('what')) or line(s.get('why'))
                idle = s.get('idle_minutes')
                entry = {'name': line(s.get('name'), SHORT_MAX), 'what': said,
                         'tickets': tickets_of(s.get('tickets') if 'tickets' in s else s.get('ticket')),
                         'idle_minutes': idle if isinstance(idle, (int, float)) and not isinstance(idle, bool)
                         and 1 <= idle <= IDLE_MINUTES_MAX else None}
                for n in names:
                    if isinstance(n, str) and n.strip():
                        found.setdefault(n.strip(), entry)
        with self.lock:
            self.kept = (key, found)
        return found

    def get(self, name):
        return self.lookup().get(name)


def read_head(path, most=GATE_FILE_MAX):
    """The first line of the small file PATH, or None."""
    try:
        with open(path, 'rb') as f:
            data = f.read(most)
    except OSError:
        return None
    text = data.decode('utf-8', 'replace').splitlines()
    return text[0].strip() if text else None


def worktree_branch(repo):
    """The branch checked out in the clone or worktree REPO, from its .git (a folder, or a worktree's "gitdir:" file)
    and that HEAD's "ref: refs/heads/BRANCH"; None for a detached head or anything unreadable."""
    try:
        dot = Path(repo) / '.git'
        if dot.is_file():
            gitdir = read_head(dot) or ''
            if not gitdir.startswith('gitdir:'):
                return None
            head = Path(gitdir[7:].strip())
            head = head if head.is_absolute() else Path(repo) / head
            head = head / 'HEAD'
        else:
            head = dot / 'HEAD'
        ref = read_head(head) or ''
    except (OSError, ValueError):
        return None
    return branch_of(ref[16:]) if ref.startswith('ref: refs/heads/') else None


class Gates:
    """--machine-gates DIR: a gate's own records, the folder the gate writes (claim-N/owner, par-N-repo.out). get(N)
    gives {'commit', 'branch', 'worktree', 'claimed', 'dirty'} or None, read again when its repo record changes."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.kept, self.lock = {}, threading.Lock()

    def get(self, number):
        if not isinstance(number, str) or not number.isdigit() or len(number) > 7:
            return None
        repo_out = self.folder / ('par-%s-repo.out' % number)
        try:
            st = repo_out.stat()
        except OSError:
            st = None
        key = (st.st_mtime_ns, st.st_size) if st else None
        with self.lock:
            kept = self.kept.get(number)
            if kept and kept[0] == key:
                return kept[1]
        found = None
        claim = GATE_CLAIM.match(read_head(self.folder / ('claim-%s' % number) / 'owner') or '')
        repo = GATE_REPO.match(read_head(repo_out) or '') if st else None
        if (claim and claim.group(1) == number) or (repo and repo.group(1) == number):
            found = {'commit': None, 'branch': None, 'worktree': None, 'dirty': None,
                     'claimed': claim.group(2) if claim and claim.group(1) == number else None}
            if repo and repo.group(1) == number:
                path = repo.group(2).strip()
                found.update(commit=repo.group(3), dirty=int(repo.group(4)), branch=worktree_branch(path),
                             worktree=line(re.split(r'[\\/]', path.rstrip('\\/'))[-1], SHORT_MAX))
        with self.lock:
            self.kept[number] = (key, found)
            for n in [n for n in self.kept if n != number][:-50]:    # a few gates at once; never a growing table
                del self.kept[n]
        return found


def name_line(name, labels):
    """A line from what the container's NAME says for certain (the project's own names) and its job and purpose
    LABELS, or None: never a guess about a name of another kind."""
    labels = labels or {}
    g = GATE.match(name)
    if g:
        number, part, extra = gate_parts(g)
        said = 'Gate %s: its %s part' % (number, part) + (' (%s)' % extra if extra else '')
    elif PREGATE.match(name):
        check = PREGATE.match(name).group(1)
        said = 'A pregate check' + (' (%s)' % check if check else '')
    elif BUILD.match(name):
        run = BUILD.match(name).group(1)
        r = RUN_NAME.match(run)
        said = 'Build run %s' % run + (' (version %s, purpose %s)' % (r.group(1), r.group(2)) if r else '')
    else:
        return None
    extra = ['%s %s' % (k, labels[k]) for k in ('job', 'purpose') if labels.get(k)]
    return said + (', ' + ', '.join(extra) if extra else '') + '.'


def gate_parts(match):
    """(number, part, extra) of a GATE name match."""
    return (match.group(1), 'stage', match.group(2)) if match.group(1) else (match.group(4), match.group(3), match.group(5))


def describe(name, labels=None, records=None, services=None, gates=None, branch_tickets=None):
    """The description fields of container NAME (the module's header) from LABELS (container_labels: the whole map, or
    None when docker could not be asked), RECORDS (a Records, or None), SERVICES (a Services, or None), GATES (a Gates,
    or None) and BRANCH_TICKETS (a function: branch -> the ids of the work items naming it, or None)."""
    lab = (labels or {}).get(name) or {}
    out = {'what': None, 'source': 'none', 'started': None, 'started_epoch': None, 'started_from': None,
           'started_by': None, 'started_by_from': None, 'tickets': [], 'tickets_from': None, 'no_ticket': None,
           'brief': None, 'job': lab.get('job'), 'purpose': lab.get('purpose'), 'branch': None, 'base': None,
           'gate': None, 'image': lab.get('image'), 'service': None, 'idle_limit_minutes': None}
    rec = records.get(name) if records is not None else None
    has = set(rec['has']) if rec else set()
    no_ticket = None
    if rec:
        out['job'] = rec['job']
        out['brief'] = rec['brief']
        if rec['what']:
            out['what'], out['source'] = rec['what'], 'record'
        if rec['started']:
            out['started'], out['started_from'] = rec['started'], 'record'
        if rec['started_by']:
            out['started_by'], out['started_by_from'] = rec['started_by'], 'record'
        if 'tickets' in has:
            out['tickets'], out['tickets_from'] = rec['tickets'], 'record'
        out['branch'], out['base'] = rec['branch'], rec['base']
        no_ticket = rec['no_ticket']
    if out['what'] is None and lab.get('what'):
        out['what'], out['source'] = lab['what'], 'label'
    if out['started'] is None and lab.get('started'):
        out['started'], out['started_from'] = lab['started'], 'label'
    if out['started_by'] is None and lab.get('started_by'):
        out['started_by'], out['started_by_from'] = lab['started_by'], 'label'
    if 'tickets' not in has and lab.get('tickets'):
        out['tickets'], out['tickets_from'] = list(lab['tickets']), 'label'
    for k in ('branch', 'base'):
        if out[k] is None and lab.get(k):
            out[k] = lab[k]
    no_ticket = no_ticket or lab.get('no_ticket')
    hit = services.get(name) if services is not None else None
    if hit:
        out['service'] = hit['name']
        out['idle_limit_minutes'] = hit['idle_minutes']
        if out['what'] is None and hit['what']:
            out['what'], out['source'] = hit['what'], 'service'
        if out['started_by'] is None:
            out['started_by'], out['started_by_from'] = 'the service %s of the services list' % (hit['name'] or name), 'service'
        if not out['tickets'] and hit['tickets']:
            out['tickets'], out['tickets_from'] = list(hit['tickets']), 'service'
    g = GATE.match(name)
    if g:
        number, part, _ = gate_parts(g)
        out['gate'] = dict({'number': int(number), 'part': part, 'commit': None, 'branch': None, 'worktree': None,
                            'claimed': None, 'dirty': None}, **((gates.get(number) or {}) if gates is not None else {}))
        branch = out['gate']['branch']
        if out['started_by'] is None:
            out['started_by'] = 'gate run %s' % number + (' of branch %s' % branch if branch else '')
            out['started_by_from'] = 'gate'
        if not out['tickets'] and branch and branch_tickets is not None:
            try:
                found = tickets_of(list(branch_tickets(branch) or []))
            except Exception:  # noqa: BLE001 - the work items unreadable: no tickets from them, said below
                found = []
            if found:
                out['tickets'], out['tickets_from'] = found, 'branch'
    elif out['started_by'] is None and BUILD.match(name):
        out['started_by'], out['started_by_from'] = 'the build launcher, run %s' % BUILD.match(name).group(1), 'name'
    elif out['started_by'] is None and PREGATE.match(name):
        out['started_by'], out['started_by_from'] = 'a pregate run', 'name'
    if out['what'] is None:
        said = name_line(name, lab)
        if said:
            out['what'], out['source'] = said, 'name'
    if not out['tickets']:
        out['no_ticket'] = no_ticket_line(name, out, no_ticket, records, gates, branch_tickets)
    if out['started'] is not None:
        out['started_epoch'] = stamp_epoch(out['started'])
    if out['started_epoch'] is None and lab.get('created_epoch') is not None:
        out['started_epoch'] = lab['created_epoch']
        if out['started_from'] is None:
            out['started_from'] = 'container'
    return out


def no_ticket_line(name, out, said, records, gates, branch_tickets):
    """Why container NAME works on no ticket, in plain words: what its start said (--no-ticket), else what it is."""
    if said:
        return 'no ticket: ' + said
    if out['service']:
        return 'no ticket: a service (%s)' % out['service']
    if out['gate'] is not None:
        if gates is None:
            return 'no ticket: a gate (its records are not read here)'
        branch = out['gate']['branch']
        if not branch:
            return 'no ticket: the branch this gate gates is not known'
        if branch_tickets is None:
            return 'no ticket: the work items are not read here (branch %s)' % branch
        return 'no ticket: no work item names its branch %s' % branch
    if PREGATE.match(name):
        return 'no ticket: a pregate check'
    if BUILD.match(name):
        return 'no ticket: a build run'
    if records is not None and records.job_of(name) is not None:
        return 'no ticket: none was recorded when it started'
    return 'no ticket: nothing names one'


class Describer:
    """The machine view's descriptions: add() fills every job of a machine.json document (toolkit_serve.machine_jobs)
    with describe()'s fields, with one `docker ps` per call. RECORDS, SERVICES, GATES and BRANCH_TICKETS are optional
    (None: not used)."""

    def __init__(self, docker='docker', records=None, services=None, run=subprocess.run, gates=None,
                 branch_tickets=None):
        self.docker, self.records, self.services, self.run = docker, records, services, run
        self.gates, self.branch_tickets = gates, branch_tickets

    def add(self, doc):
        if not isinstance(doc, dict) or not doc.get('ok') or not isinstance(doc.get('jobs'), list):
            return doc
        labels = container_labels(self.docker, self.run)
        names = [j.get('name') for j in doc['jobs'] if isinstance(j, dict)]
        if self.records is not None:
            self.records.keep_only(names)
        for j in doc['jobs']:
            if isinstance(j, dict) and isinstance(j.get('name'), str):
                j.update(describe(j['name'], labels, self.records, self.services, self.gates, self.branch_tickets))
        doc['described'] = {'labels': labels is not None, 'records': self.records is not None,
                            'services': self.services is not None, 'gates': self.gates is not None,
                            'work_items': self.branch_tickets is not None}
        return doc


def records_option(value):
    """--machine-records PREFIX=DIR as a Records; ValueError with the reason for a bad value."""
    prefix, sep, folder = (value or '').partition('=')
    if not sep or not folder:
        raise ValueError('--machine-records wants PREFIX=DIR (the container name prefix, then the records folder)')
    if not Path(folder).is_dir():
        raise ValueError('--machine-records wants an existing folder: %s' % folder)
    return Records(prefix, Path(folder).resolve())


def todo_branch_tickets(items):
    """branch -> the ids of the work ITEMS ({id: item}, as dev_tracker.TodoFile.read gives them) whose "branch" is that
    branch: the open ones first, then the rest, at most TICKETS_MAX."""
    by = {}
    for item_id, item in (items or {}).items():
        b = item.get('branch') if isinstance(item, dict) else None
        if isinstance(b, str) and b.strip() and TICKET.match(str(item_id)):
            by.setdefault(b.strip(), []).append((item.get('state') == 'done', str(item_id)))
    return lambda branch: [i for _, i in sorted(by.get(branch, []))][:TICKETS_MAX]


# ------------------------------------------------------------------------------------------------- activity
class Activity:
    """When each container last did something, from the machine view's readings (toolkit_serve.MachineIo: one per
    container every 15 s, each [epoch, cores, memory, disk read, disk write, file read, file write] since the reading
    before it). A reading is activity when its cores are over ACTIVE_CORES or any of its four rates is over 0 bytes."""

    def __init__(self):
        self.seen, self.lock = {}, threading.Lock()

    def observe(self, name, row):
        """Take one reading ROW of container NAME."""
        if not isinstance(row, (list, tuple)) or len(row) < 7 or not isinstance(row[0], (int, float)):
            return
        what = active_in(row)
        with self.lock:
            entry = self.seen.setdefault(name, {'since': row[0], 'last': None, 'what': None})
            if what:
                entry['last'], entry['what'] = row[0], what

    def forget(self, name):
        with self.lock:
            self.seen.pop(name, None)

    def get(self, name):
        with self.lock:
            entry = self.seen.get(name)
            return dict(entry, what=dict(entry['what']) if entry['what'] else None) if entry else None


def active_in(row):
    """What one reading ROW counts as activity: {'cores': c} when over ACTIVE_CORES, and each of its four rates that is
    over 0 bytes (any one is enough); None for an idle reading."""
    found = {}
    cores = row[1]
    if isinstance(cores, (int, float)) and cores > ACTIVE_CORES:
        found['cores'] = round(cores, 3)
    for key, value in zip(RATE_KEYS, row[3:7]):
        if isinstance(value, (int, float)) and value > 0:
            found[key] = value
    return found or None


def activity_view(entry, now, limit_s, limit_from):
    """The page's view of one container's activity ENTRY (Activity.get) at NOW with its idle limit LIMIT_S seconds:
    {'state': 'active' | 'watching' | 'idle', 'since', 'last', 'what', 'quiet_s', 'watching_s', 'limit_s',
    'limit_from'}; None when it has not been read yet. 'watching' = watched for less than the limit with no activity
    seen: no verdict yet."""
    if not entry:
        return None
    since, last = entry['since'], entry['last']
    watching = max(0.0, now - since)
    quiet = max(0.0, now - (last if last is not None else since))
    if last is not None and quiet < limit_s:
        state = 'active'
    elif watching < limit_s:
        state = 'watching'
    else:
        state = 'idle'
    return {'state': state, 'since': round(since, 1), 'last': round(last, 1) if last is not None else None,
            'what': entry['what'], 'quiet_s': round(quiet), 'watching_s': round(watching), 'limit_s': round(limit_s),
            'limit_from': limit_from}


def add_activity(doc, activity, now, limit_minutes, limit_from):
    """Put activity_view on every job of a machine.json DOC from ACTIVITY (an Activity), each with its services entry's
    own limit (idle_limit_minutes, from describe) or else LIMIT_MINUTES (from LIMIT_FROM: 'option', 'settings' or
    'default')."""
    for j in doc.get('jobs') or []:
        if not isinstance(j, dict):
            continue
        own = j.get('idle_limit_minutes')
        minutes, source = (own, 'services') if own else (limit_minutes, limit_from)
        j['activity'] = activity_view(activity.get(j.get('name')), now, minutes * 60.0, source)
    doc['idle_limit'] = {'minutes': limit_minutes, 'from': limit_from}
    return doc
