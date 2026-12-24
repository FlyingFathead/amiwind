#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Dev Tracker page (amiwind-toolkit/tracker.html; docs/DEV_TRACKER.md): the bug register as one table,
and the work items a machine may add beside it.

THE BUGS: every entry of the register (docs/bugs/bugs.json and its archives, read by tools/bug_register.py load, the
register's own code: no second parser and no copied list) as one row with its type (Bug, or Regression when its
reopen rows say it came back after a fix), its status (open, unknown, stale, fixed in source, fix shipped, fixed,
closed, since when: bug_register.status_group and status_text), its severity, its feature and family, when it was
first noticed, how many days it is or was open (counted when it is served), how often it was reported, whether it is
PERSISTING (bug_register.is_persisting), when it was last seen, when it was last updated (its newest dated step: a
sighting, a return, a check, a closure step, its Closed record, a judgement or a history line), its newest closure step
when that is newer than its status, how often it came back after a fix, and whether it has a report page. A work
item's type is "TODO, fault" when it names register entries, else "TODO, work". Served by tools/toolkit_serve.py as
/tracker/bugs.json (format aw-dev-tracker-bugs-1), made again only when a register file changes or the day changes.

THE WORK ITEMS (optional, --tracker-todo FILE): a JSON file in the format below, written by a program of your own (a
project's own work list); the server only reads it, again whenever it changes, and serves its rows as
/tracker/todo.json. Without the option there are no work items and the page shows the bugs alone.

  {"format": "aw-dev-tracker-todo-1",
   "written": 1767000000,                     the time the file was written (seconds since 1970), or null
   "items": [{"id": "WORK-ITEM-01",            capital letters, digits and '-' (at most 120 characters)
              "public": "One plain line",      what the table shows as the title
              "title": "The item's own words", optional: shown only when the pointer rests on the title
              "state": "in_progress",          open, in_progress, waiting, done or moved
              "priority": "P0",                P0 (highest) to P3; missing or null is P2
              "owner": "a-worker",             optional: who has it now
              "running": true,                 optional: whether that owner is running now (true, false or null)
              "updated": 1767000000,           optional: when the item was last changed (seconds since 1970)
              "pointed_out": 3,                optional: how often it was asked for (a whole number, 0 or more)
              "register": ["BUG-ID-01"],       optional: the bug entries it names
              "file": "plan.json",             optional: the work list it comes from (a file name, no folders)
              "area": "doors-travel",          optional: its row of docs/complete-game.json
              the rest only for the item's own page (the entry panel), all optional:
              "next": "The next step",         a text, shown as Markdown
              "branch": "v1.2.3-a-worker",     the branch it is on (a text)
              "commit": "0123abc",             its newest commit (a text)
              "commits": ["0123abc gate 7"],   its commits so far (texts, oldest first)
              "gate": 7,                       the gate of its newest commit (a whole number or a short text)
              "shipped_in": ["v1.2.3-dev1"],   the builds that carried it (texts)
              "trace": {"head": "0123abc"}}],  what a program of yours found about it (names to short values)
   "fixes": [{"entry": "BUG-ID-01",            optional: fixes on their way, each for one bug entry or work item
              "stage": "line",                 how far it got: sandbox (a worker has it in hand), line (merged into a
                                               development line), build (in a build of that line) or shipped (in a
                                               published development snapshot, not in a release yet)
              "version": "v1.2.3-dev3",        the development version of that line or build (null for sandbox)
              "workers": ["a-worker"],         optional: who made it (lower-case letters, digits and '-')
              "branch": "v1.2.3-a-worker",     optional: the branch it was made on
              "head": "0123abc",               optional: the commit (7 to 40 hex digits)
              "at": 1767000000,                optional: when it got there (seconds since 1970)
              "building": false}],             optional: true while that build is running
   "spans": [{"entry": "WORK-ITEM-01",         optional: who worked on an entry and for how long, each for one bug
                                               entry or work item; shown only with the maintainer's notes on
              "worker": "a-worker",            lower-case letters, digits and '-'
              "from": 1767000000,              when it started (seconds since 1970)
              "to": 1767090000,                when it ended (null while it runs)
              "state": "ended",                running or ended
              "handbacks": 3,                  optional: how often it handed its work back (a whole number)
              "merged": 2}]}                   optional: how many of its branches a development line holds

An item, a fix or a span that does not fit the format is left out and counted, with its reason, in the answer's
"errors", "fix_errors" or "span_errors".

FIX INBOUND: a recorded fix that is in no release yet. Two sources, never typed on the page: the "fixes" of the
work-item file (a worker's sandbox, a development line, a build, a snapshot), and the register's own closure steps (an
open entry fixed in source, or shipped, in a version whose release the release notes do not name yet).

THE ENTRY PANEL (the eye button of a row): one entry as a document, /tracker/entry/bug/ID.json and
/tracker/entry/todo/ID.json. A register entry: its facts, timeline, persisting block and related entries made by the
register's own functions from its record (bug_register.facts_table, timeline_block: the same rows its report page
shows, also when it has no page), the text of its report page, and for a fixed or closed entry the report beside its
closing (A/B). A work item: its fields. Both: "work", how much it was worked on (WORK SO FAR below). Every text is turned into HTML here by md_html, which escapes all of it and makes
only plain markup (headings, lists, tables, code, emphasis) and links to another entry of the table (#entry=KIND/ID) or
to a web address; nothing in a page or an item can run in the browser.
"""
import datetime
import gzip
import hashlib
import html
import json
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bug_register as br  # noqa: E402  (the register's own loader and status rows)

BUGS_FORMAT = 'aw-dev-tracker-bugs-1'
TODO_FORMAT = 'aw-dev-tracker-todo-1'
# the statuses of both kinds of row, in the order the Status column sorts them; STILL_TO_DO are the ones still to do
STATUSES = (('open', 'Open', 'bug todo'), ('in-progress', 'In progress', 'todo'), ('waiting', 'Waiting', 'todo'),
            ('unknown', 'Unknown', 'bug'), ('stale', 'Stale', 'bug'), ('fixed-in-source', 'Fixed in source', 'bug'),
            ('fix-shipped', 'Fix shipped', 'bug'), ('fixed', 'Fixed', 'bug'), ('done', 'Done', 'todo'),
            ('closed', 'Closed', 'bug'), ('moved', 'Moved', 'todo'))
STILL_TO_DO = ('open', 'in-progress', 'waiting', 'unknown', 'stale')
# the Type column, from typed data only: a register entry is a Regression when it has a reopening (its reopen rows), else
# a Bug; a work item is "TODO, fault" when it names register entries (the intake files a fault with its register id),
# else "TODO, work"
TYPES = (('bug', 'Bug', 'a fault of the register'),
         ('regression', 'Regression', 'a fault of the register that came back after a fix (it has a reopening)'),
         ('todo-fault', 'TODO, fault', 'a work item that names register entries'),
         ('todo-work', 'TODO, work', 'a work item that names no register entry'))
# one priority scale for both: a bug's severity and a work item's P0 to P3; 4 = not set
PRIORITIES = ((0, 'P0', 'critical'), (1, 'P1', 'high'), (2, 'P2', 'medium'), (3, 'P3', 'low'))
SEVERITY_RANK = {sev: rank for rank, _, sev in PRIORITIES}
PRIORITY_RANK = {p: rank for rank, p, _ in PRIORITIES}
NOT_SET = 4
TODO_STATES = {'open': 'open', 'in_progress': 'in-progress', 'waiting': 'waiting', 'done': 'done', 'moved': 'moved'}
ITEM_ID = re.compile(r'^[A-Z0-9][A-Z0-9-]{0,118}[A-Z0-9]$')
FILE_NAME = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.-]{0,119}$')
AREA_KEY = re.compile(r'^[a-z0-9][a-z0-9-]{0,79}$')
TEXT_MAX = 2000
TODO_MAX_BYTES = 64 << 20
TODO_MAX_ITEMS = 20000
ERRORS_SHOWN = 20
# a fix inbound (on its way, in no release yet), by how far it got (the order is the rank: the furthest one is shown):
# its key, its badge, and the words of its place
FIX_STAGES = (('sandbox', 'Fix inbound', "in a worker's sandbox"), ('line', 'Fix inbound', 'in the development line'),
              ('build', 'Fix inbound', 'in a build of the development line'),
              ('shipped', 'Fix inbound', 'shipped in a development snapshot, not in a release yet'))
FIX_RANK = {k: i for i, (k, _, _) in enumerate(FIX_STAGES)}
FIXES_MAX = 20000
VERSION_RE = re.compile(r'^v\d+\.\d+\.\d+(?:-[a-z]+\d*)?$')
WORKER_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,79}$')
BRANCH_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$')
HEAD_RE = re.compile(r'^[0-9a-f]{7,40}$')
# the work-item fields shown only on the item's own page: their checks (a text of at most N characters, a list of such
# texts, a whole number or a short text, names to short values)
DOC_TEXTS = {'next': 50000, 'branch': 200, 'commit': 80}
DOC_LISTS = {'commits': (2000, 400), 'shipped_in': (500, 80)}
TRACE_MAX = 40
SPANS_MAX = 20000
SPAN_STATES = ('running', 'ended')
# what the work rows read out of a closure step's where, a commits line ("0123abc gate 7 branch v1.2.3-a-worker")
SHA_IN = re.compile(r'\(([0-9a-f]{7,40})\)')
LINE_SHA = re.compile(r'^([0-9a-f]{7,40})\b')
GATE_IN = re.compile(r'\bgate (\d+)\b')
BRANCH_IN = re.compile(r'\bbranch ([A-Za-z0-9][A-Za-z0-9._/-]{0,199})')


def _date(text):
    """A YYYY-MM-DD date of TEXT (a date, or a time that starts with one), or None."""
    text = str(text or '')
    if not re.match(r'^\d{4}-\d{2}-\d{2}', text):
        return None
    try:
        return datetime.date.fromisoformat(text[:10])
    except ValueError:
        return None


def _known(text):
    return text if text and text != br.SINCE_UNKNOWN else None


def full_stamp(epoch, zone=None):
    """EPOCH (seconds since 1970) in the project's stamp form, the local time first: '2026-12-23 04:30 +0200 /
    2026-12-23 02:30 UTC'; ZONE a datetime.timezone, else this machine's zone at that moment."""
    utc = datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc)
    local = utc.astimezone(zone) if zone else utc.astimezone()
    return '%s / %s UTC' % (local.strftime('%Y-%m-%d %H:%M %z'), utc.strftime('%Y-%m-%d %H:%M'))


def bug_status(b, rel):
    """(status key of STATUSES, reason kind) of a register entry, from the register's own status rows."""
    kind = br.reason_kind(b, rel)
    group = br.status_group(b, rel)
    if group in ('fixed', 'closed'):
        return group, kind
    if group == 'unknown-stale':                     # "Unknown (stale)": not seen or checked for the register's span
        return 'stale', kind
    if group != 'open':
        return 'unknown', kind
    return {'fixed-in-source': 'fixed-in-source', 'fixed-shipped': 'fix-shipped'}.get(kind, 'open'), kind


def first_seen(b):
    """(date, version) the entry was first noticed: its found date, else the date it was filed."""
    d = _date(_known(b.get('found_date')))
    if not d and isinstance(b.get('filed'), dict):
        d = _date(b['filed'].get('at'))
    return d, _known(b.get('found_in'))


def last_seen(b):
    """(the UTC time or date, version) of the newest look that saw the fault (bug_register.looks), or (None, None)."""
    seen = [x for x in br.looks(b) if x.get('seen') is True]
    if not seen:
        return None, None
    x = seen[-1]
    return br._utc(x.get('at')) or None, _known(x.get('version'))


def dated_steps(b):
    """Every dated step on the entry, oldest first: [{'at': UTC 'YYYY-MM-DD HH:MM' or a date, 'what', 'version'}]. The
    register's own rows only: filed, first noticed, each sighting, return and check (bug_register.looks), each closure
    step, the Closed record, the stored status judgement and each history line."""
    out = []

    def add(at, what, version=None):
        at = br._utc(str(at or '')) if at else ''
        if re.match(r'^\d{4}-\d{2}-\d{2}', at):
            out.append({'at': at[:16], 'what': what, 'version': _known(version)})
    if isinstance(b.get('filed'), dict):
        add(b['filed'].get('at'), 'filed', b['filed'].get('version'))
    for x in br.looks(b):
        if x.get('kind') not in br.CHECK_STAGES:                 # a confirmation is added below, as a closure step
            add(x.get('at'), x.get('kind') or 'a look', x.get('version'))
    for s in br.steps_of(b):
        add(s.get('when'), s.get('stage') or 'a closure step', br._where_version(s.get('where')))
    closed = b.get('closed') if isinstance(b.get('closed'), dict) else {}
    if closed:
        add(closed.get('at'), b.get('state') if b.get('state') in ('fixed', 'closed') else 'closed', closed.get('version'))
    if isinstance(b.get('status_reason'), dict):
        add(b['status_reason'].get('at'), 'status judged', b['status_reason'].get('version'))
    for h in b.get('history') or []:
        if isinstance(h, dict):
            add(h.get('at'), 'noted', h.get('version'))
    return sorted(out, key=lambda x: x['at'])


def newest_step(b, rel):
    """The entry's newest closure step (fixed in source, shipped, a confirmation) when it is as new as its status or
    newer: {'stage', 'version', 'commit', 'at'} from the step's own where and when, else None."""
    best = None
    for s in br.steps_of(b):
        at = br._utc(str(s.get('when') or '')) if s.get('when') else ''
        if re.match(r'^\d{4}-\d{2}-\d{2}', at) and (best is None or at >= best[0]):
            best = (at, s)
    if not best:
        return None
    since = br.status_since(b, rel)[1]
    since = br._utc(str(since))[:10] if since else ''
    if since and best[0][:10] < since:
        return None
    m = re.search(r'\(([0-9a-f]{7,40})\)', str(best[1].get('where') or ''))
    return {'stage': best[1].get('stage'), 'version': br._where_version(best[1].get('where')),
            'commit': m.group(1)[:10] if m else None, 'at': best[0][:16]}


def released(version, rel):
    """Whether VERSION is in a release the notes name: a final release itself, or a dev or rc of a released one."""
    m = re.match(r'^(v\d+\.\d+\.\d+)', str(version or ''))
    return bool(m) and m.group(1) in set((rel or {}).get('finals') or ())


def register_fix(b, rel, status):
    """The fix inbound of the register's own closure steps: an open entry FIXED IN SOURCE (stage line) or SHIPPED (stage
    shipped) in a version that is in no release yet, from its newest such step's where and when; None for anything
    else (a fixed or closed entry, a step without a version, a version already released)."""
    stage, name = {'fixed-in-source': ('line', 'fixed in source'), 'fix-shipped': ('shipped', 'shipped')}.get(status, (None, None))
    steps = br.steps_of(b, name) if stage else []
    if not steps:
        return None
    s = steps[-1]
    version = br._where_version(s.get('where'))
    if not version or not VERSION_RE.match(version) or released(version, rel):
        return None
    m = re.search(r'\(([0-9a-f]{7,40})\)', str(s.get('where') or ''))
    at = br._utc(str(s.get('when') or '')) if s.get('when') else ''
    return {'entry': b['id'], 'stage': stage, 'version': version, 'workers': [], 'branch': None,
            'head': m.group(1)[:10] if m else None, 'at': at[:16] if re.match(r'^\d{4}-\d{2}-\d{2}', at) else None,
            'building': False, 'source': 'register'}


def open_days(b, first, today):
    """(days, until): how many days the entry is open (until None: to TODAY) or was open (until: the date it was fixed
    or closed); (None, None) without a first date."""
    if not first:
        return None, None
    until = None
    if b.get('state') in ('fixed', 'closed'):
        closed = b.get('closed') if isinstance(b.get('closed'), dict) else {}
        until = _date(closed.get('at')) or _date(b.get('fixed_date'))
        if not until:
            return None, None
    return max(0, ((until or today) - first).days), until.isoformat() if until else None


def finish_of(b):
    """How a fixed or closed entry was finished, from its own records, for the small line under its status: {'kind' (its
    Closed record's explanation: fixed, not-a-bug, duplicate, superseded, outdated, not-recorded), 'version' (a fixed
    one: fixed_in, else the closing's version), 'of' (a duplicate's original, or what superseded it), 'at' (the closing's
    UTC time), 'commit', 'gate', 'play' (the version of its newest check in play), 'builds' (every version a shipped
    step names, oldest first)}; None while it is not finished."""
    if b.get('state') not in ('fixed', 'closed'):
        return None
    c = br._closed(b)
    why = c.get('why') if isinstance(c.get('why'), dict) else {}
    kind = why.get('kind') if isinstance(why.get('kind'), str) else 'fixed' if b.get('state') == 'fixed' else br.NOT_RECORDED
    fixed_in = b.get('fixed_in') if b.get('state') == 'fixed' and isinstance(b.get('fixed_in'), str) else None
    play, builds = None, []
    for s in br.steps_of(b):
        v = br._where_version(s.get('where'))
        if br.CHECK_STAGES.get(s.get('stage')) == 'in play' and v:
            play = v
        if s.get('stage') == 'shipped' and v and v not in builds:
            builds.append(v)
    at = br._utc(str(c.get('at') or '')) if c.get('at') else ''
    return {'kind': kind, 'version': _known(fixed_in) or _known(c.get('version')),
            'of': why.get('of') if isinstance(why.get('of'), str) else None, 'at': at[:16] or None,
            'commit': c['commit'][:10] if isinstance(c.get('commit'), str) else None,
            'gate': c['gate'] if isinstance(c.get('gate'), int) and not isinstance(c.get('gate'), bool) else None,
            'play': play, 'builds': builds}


def bug_row(b, rel, features, families, pages, today):
    status, kind = bug_status(b, rel)
    first, found_in = first_seen(b)
    days, until = open_days(b, first, today)
    last, last_in = last_seen(b)
    sev = b.get('severity')
    feature = b.get('feature') if isinstance(b.get('feature'), str) else None
    family = b.get('family') if isinstance(b.get('family'), str) else None
    report = b.get('report') if isinstance(b.get('report'), str) else None
    page = report and report.startswith('bugs/') and (pages / report[len('bugs/'):]).is_file()
    reopened = len([r for r in b.get('reopenings') or [] if isinstance(r, dict)])
    steps = dated_steps(b)
    return {'kind': 'bug', 'type': 'regression' if reopened else 'bug', 'id': b['id'], 'title': b.get('title') or '',
            'status': status,
            'status_text': br.status_text(b, rel), 'reason': br.REASON_KINDS.get(kind, ('', ''))[1],
            'prio': SEVERITY_RANK.get(sev, NOT_SET), 'prio_text': sev or 'not set',
            'area': feature, 'area_text': (features or {}).get(feature, feature) if feature else None,
            'family': family, 'family_text': families.get(family, family) if family else None,
            'first': first.isoformat() if first else None, 'first_in': found_in,
            'age': days, 'age_until': until,
            'reported': len([r for r in b.get('reports') or [] if isinstance(r, dict)]),
            'last': last, 'last_in': last_in, 'checked': br.last_checked_text(b),
            'updated': steps[-1]['at'] if steps else None, 'updated_what': steps[-1]['what'] if steps else None,
            'reopened': reopened, 'came_back': br.came_back(b), 'page': bool(page),
            # PERSISTING as the register's own pages say it (bug_register.is_persisting: open, reported PERSISTING_MIN
            # times or more), the newest closure step when it is newer than the status, and its fix inbound
            'persisting': br.is_persisting(b), 'step': newest_step(b, rel), 'register_fix': register_fix(b, rel, status),
            'finish': finish_of(b)}


# ------------------------------------------------------------------------------- the entry panel's text as HTML
# md_html: Markdown as the register's pages and the work items write it, as HTML that cannot run. All text is escaped
# (a tag in a page shows as text); the entities a page uses are read first, so they show as their characters. Made: the
# headings (one page level lower: the panel's own title is above), paragraphs, lists (nested by their indent), tables,
# quotes, code blocks and code, bold, italic and struck text, the <br> of the register's table cells, and links: to
# another entry of the table (a page's ID.md, or an entry id in the text: #entry=KIND/ID), or to an http(s) address (a
# new tab, no referrer). Any other link shows its text, the address under the pointer. Comments are left out.
MD_MAX = 2 << 20
ENTITY_RE = re.compile(r'&(?:#\d{1,7}|#[xX][0-9a-fA-F]{1,6}|[a-zA-Z][a-zA-Z0-9]{1,15});')
CODE_RE = re.compile(r'(`+)(.+?)(?<!`)\1(?!`)', re.S)
SPAN_RE = re.compile(r'(!?)\[([^\]\n]{0,1000})\]\(\s*<?([^()\s<>]{0,2000})>?(?:\s+"[^"\n]{0,300}")?\s*\)'
                     r'|(https?://[^\s<>()"\'`]+[^\s<>()"\'`.,;:!?])|(<br\s*/?>)', re.I)
WEB_RE = re.compile(r'^https?://[^\s"<>\\`]+$', re.I)
PAGE_LINK_RE = re.compile(r'^(?:\./)?([A-Z][A-Z0-9-]{0,118}[A-Z0-9])\.md(?:#[A-Za-z0-9_.-]*)?$')
ENTRY_ID_RE = re.compile(r'(?<![A-Za-z0-9_-])([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)(?![A-Za-z0-9_-])')
FENCE_RE = re.compile(r'^\s{0,3}(`{3,}|~{3,})')
HEAD_MD_RE = re.compile(r'^\s{0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$')
RULE_RE = re.compile(r'^\s{0,3}([-*_])(?:\s*\1){2,}\s*$')
ITEM_RE = re.compile(r'^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$')
TSEP_RE = re.compile(r'^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$')
ANCHOR_TAG_RE = re.compile(r'<a\s+(?:id|name)="[^"<>]*"\s*>\s*</a>', re.I)


def esc(text):
    return html.escape(str(text), quote=True)


class Links:
    """The entries the panel links to: {id: 'bug' or 'todo'}; a register entry wins over a work item of the same id."""

    def __init__(self, bugs=(), todo=()):
        self.kind = {i: 'todo' for i in todo}
        self.kind.update({i: 'bug' for i in bugs})

    def anchor(self, entry_id, inner=None):
        kind = self.kind.get(entry_id)
        if not kind:
            return None
        ref = '%s/%s' % (kind, entry_id)
        return '<a href="#entry=%s" data-entry="%s">%s</a>' % (ref, ref, inner if inner is not None else entry_id)


def _plain(text, links):
    """Text without code or links: its entities read, all of it escaped, then the emphasis and the entry ids."""
    out = esc(ENTITY_RE.sub(lambda m: html.unescape(m.group(0)), text))
    out = re.sub(r'\*\*(?=\S)(.+?)(?<=\S)\*\*', r'<strong>\1</strong>', out)
    out = re.sub(r'(?<![A-Za-z0-9_])__(?=\S)(.+?)(?<=\S)__(?![A-Za-z0-9_])', r'<strong>\1</strong>', out)
    out = re.sub(r'~~(?=\S)(.+?)(?<=\S)~~', r'<del>\1</del>', out)
    out = re.sub(r'(?<![*A-Za-z0-9])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*A-Za-z0-9])', r'<em>\1</em>', out)
    out = re.sub(r'(?<![A-Za-z0-9_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![A-Za-z0-9_])', r'<em>\1</em>', out)
    if links:
        out = ENTRY_ID_RE.sub(lambda m: links.anchor(m.group(1)) or m.group(0), out)
    return out


def _link(inner, url, links):
    m = PAGE_LINK_RE.match(url)
    if m and links and links.kind.get(m.group(1)):
        return links.anchor(m.group(1), inner)
    if WEB_RE.match(url):
        return '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(url), inner)
    return '<span class="lk" title="%s">%s</span>' % (esc(url), inner)


def _spans(text, links):
    out, at = [], 0
    for m in SPAN_RE.finditer(text):
        out.append(_plain(text[at:m.start()], links))
        at = m.end()
        if m.group(5):
            out.append('<br>')
        elif m.group(4):
            out.append(_link(esc(m.group(4)), m.group(4), None))
        else:
            inner = _plain(m.group(2), None)
            out.append(_link(('picture: ' + inner) if m.group(1) else inner, m.group(3), links))
    out.append(_plain(text[at:], links))
    return ''.join(out)


def md_inline(text, links=None):
    """One line (a paragraph, a list item, a table cell) as HTML."""
    out, at = [], 0
    for m in CODE_RE.finditer(text):
        out.append(_spans(text[at:m.start()], links))
        at = m.end()
        code = m.group(2)
        code = code[1:-1] if len(code) > 2 and code[0] == ' ' and code[-1] == ' ' else code
        out.append((links.anchor(code, '<code>%s</code>' % code) if links and links.kind.get(code) else None)
                   or '<code>%s</code>' % esc(code))
    out.append(_spans(text[at:], links))
    return ''.join(out)


def _lead(line):
    line = line.expandtabs(4)
    return len(line) - len(line.lstrip(' '))


def _breaks(line):
    """A line that starts a block of its own (never the lazy continuation of a list item)."""
    return bool(HEAD_MD_RE.match(line) or FENCE_RE.match(line) or RULE_RE.match(line) or line.lstrip().startswith(('|', '>')))


def _list(lines, i, links):
    first = ITEM_RE.match(lines[i])
    indent, ordered = _lead(lines[i]), first.group(2)[0].isdigit()
    items, n = [], len(lines)
    while i < n:
        m = ITEM_RE.match(lines[i])
        if not m or _lead(lines[i]) != indent or m.group(2)[0].isdigit() != ordered or RULE_RE.match(lines[i]):
            break
        text, sub = [m.group(3)], []
        i += 1
        while i < n:
            line = lines[i]
            if not line.strip():
                j = i
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and _lead(lines[j]) > indent:
                    i = j
                    continue
                break
            lead = _lead(line)
            if ITEM_RE.match(line) and not RULE_RE.match(line):
                if lead <= indent:
                    break
                part, i = _list(lines, i, links)
                sub.append(part)
                continue
            if lead <= indent and (sub or _breaks(line)):
                break
            text.append(line.strip())
            i += 1
        items.append('<li>%s%s</li>' % (md_inline(' '.join(text), links), ''.join(sub)))
    tag = 'ol' if ordered else 'ul'
    return '<%s>%s</%s>' % (tag, ''.join(items), tag), i


def _cells(row):
    row = row.strip()
    row = row[1:] if row.startswith('|') else row
    row = row[:-1] if row.endswith('|') and not row.endswith('\\|') else row
    return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', row)]


def _table(rows, links):
    head = ''.join('<th>%s</th>' % md_inline(c, links) for c in _cells(rows[0]))
    body = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % md_inline(c, links) for c in _cells(r)) for r in rows[1:])
    return '<div class="tw"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (head, body)


def _blocks(lines, links, shift):
    out, para, i, n = [], [], 0, len(lines)

    def flush():
        if para:
            out.append('<p>%s</p>' % md_inline(' '.join(x.strip() for x in para), links))
            para.clear()
    while i < n:
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        m = FENCE_RE.match(line)
        if m:
            flush()
            fence, body = m.group(1), []
            i += 1
            while i < n and not lines[i].strip().startswith(fence):
                body.append(lines[i])
                i += 1
            i += 1
            out.append('<pre><code>%s</code></pre>' % esc('\n'.join(body)))
            continue
        m = HEAD_MD_RE.match(line)
        if m:
            flush()
            level = min(6, len(m.group(1)) + shift)
            out.append('<h%d>%s</h%d>' % (level, md_inline(m.group(2), links), level))
            i += 1
            continue
        if RULE_RE.match(line):
            flush()
            out.append('<hr>')
            i += 1
            continue
        if line.lstrip().startswith('|') and i + 1 < n and TSEP_RE.match(lines[i + 1]):
            flush()
            rows = [line]
            i += 2
            while i < n and lines[i].lstrip().startswith('|'):
                rows.append(lines[i])
                i += 1
            out.append(_table(rows, links))
            continue
        if line.lstrip().startswith('>'):
            flush()
            quote = []
            while i < n and lines[i].lstrip().startswith('>'):
                quote.append(re.sub(r'^\s*>\s?', '', lines[i]))
                i += 1
            out.append('<blockquote>%s</blockquote>' % _blocks(quote, links, shift))
            continue
        if ITEM_RE.match(line):
            flush()
            part, i = _list(lines, i, links)
            out.append(part)
            continue
        para.append(line)
        i += 1
    flush()
    return '\n'.join(out)


def md_html(text, links=None, shift=2):
    """TEXT (Markdown) as HTML that cannot run; LINKS (Links) the entries it may link to; SHIFT the heading levels down."""
    text = str(text or '')[:MD_MAX].replace('\r\n', '\n').replace('\r', '\n')
    text = ANCHOR_TAG_RE.sub('', re.sub(r'<!--.*?-->', '', text, flags=re.S))
    return _blocks(text.split('\n'), links, shift)


# --------------------------------------------------------------------------------------------- an entry as a document
# the facts that are the tools' to write, never a reviewer's (a lock beside them): the times and dates, the versions,
# the closing, the commits; and the facts a reviewer may suggest a change to (their field name)
LOCKED_FACTS = ('Last checked', 'Status reason', 'Filed', 'Closed', 'Reopened', 'First noticed', 'Persists in', 'Fix commit',
                'Regression window', 'Planning item', 'Playtest version', 'From commit', 'CHIM engine version')
FACT_FIELDS = {'Status': 'status', 'Where': 'where', 'Map': 'map', 'Coordinates': 'coordinates', 'Reproduction': 'reproduction',
               'Duplicate of': 'duplicate_of', 'Severity': 'severity', 'Family': 'family', 'Feature': 'feature'}
PAGE_BLOCKS = ((br.FACTS_BEGIN, br.FACTS_END), (br.CAT_BEGIN, br.CAT_END), (br.PERS_BEGIN, br.PERS_END),
               (br.TIMELINE_BEGIN, br.TIMELINE_END), ('<!-- contents start -->', '<!-- contents end -->'))


def pretty_json(value):
    """The JSON text an entry is copied and saved as: indented, its keys in their order, the same bytes every time."""
    return json.dumps(value, indent=2, ensure_ascii=False) + '\n'


def page_text(raw):
    """The hand-written text of a report page: the page without its title line and its generated blocks (they are made
    from the record instead) and without the contents list."""
    lines = raw.decode('utf-8-sig', 'replace').replace('\r\n', '\n').split('\n')      # a byte-order mark is no text
    for begin, end in PAGE_BLOCKS:
        lines, _ = br._strip_block(lines, begin, end)
    hand = br._hand_fact_table(lines)
    if hand:
        lines = lines[:hand[0]] + lines[hand[1]:]
    if lines and lines[0].startswith('# '):
        lines = lines[1:]
    return '\n'.join(lines).strip('\n')


def fact_rows(b, by_id, families, rel, links):
    """The facts table of the entry's page, made by the register's own facts_table: [{label, html, field, lock}]."""
    out = []
    for line in br.facts_table(b, by_id, families, rel).split('\n'):
        if not line.startswith('| ') or not line.endswith(' |') or line in ('| Fact | Value |', '| --- | --- |'):
            continue
        label, _, value = line[2:-2].partition(' | ')
        out.append({'label': label, 'html': md_inline(value, links), 'field': FACT_FIELDS.get(label),
                    'lock': label in LOCKED_FACTS})
    return out


def ab_rows(b, by_id, rel, links):
    """A fixed or closed entry's report (A) beside its closing (B), row by row: [{label, a, b, changed, attention}]; a
    row needs attention when its closing lacks something (the maintainer's approval, the explanation, the commit of a
    fix) or when the fault was seen again after it."""
    c = br._closed(b) or {}
    why = c.get('why') if isinstance(c.get('why'), dict) else {}
    closed_at = br._utc(str(c.get('at') or '')) if c.get('at') else ''
    reports = [r for r in b.get('reports') or [] if isinstance(r, dict)]
    after = [r for r in reports if closed_at and br._utc(str(r.get('at') or '')) > closed_at]
    who = b.get('reported_by')
    rows = []

    def row(label, a, z, attention=False):
        rows.append({'label': label, 'a': md_inline(a, links), 'b': md_inline(z, links), 'changed': a != z,
                     'attention': bool(attention)})
    row('Status', 'Open (as reported)', br.status_text(b, rel))
    row('When', br.first_noticed(b), '%s, %s' % (br.record_when(c.get('at')),
                                                 'in %s' % c['version'] if _known(c.get('version')) else 'version not recorded'))
    row('By', br.REPORTER_SHOWN.get(who, who) if who and who != 'unknown' else 'not recorded', br.role_text(c.get('by')))
    row('Explanation', '-', br.why_text(why, by_id), not why.get('kind') or why.get('kind') == br.NOT_RECORDED)
    approval = dict(br.APPROVALS).get(c.get('approved'), dict(br.APPROVALS)[br.NOT_RECORDED])
    row('Approval', '-', 'closed by the maintainer' if c.get('by') == 'maintainer' else approval,
        c.get('by') != 'maintainer' and c.get('approved') != 'yes')
    made = ', '.join(x for x in ((br.short(c['commit']) if c.get('commit') else ''), ('gate %s' % c['gate'] if c.get('gate') else '')) if x)
    row('Commit and gate', '-', made or 'not recorded', why.get('kind') == 'fixed' and not c.get('commit'))
    row('Sightings', '%d before the closing' % (len(reports) - len(after)), '%d after the closing' % len(after), after)
    for label, key in (('Reproduction', 'reproduction'), ('Severity', 'severity'), ('Where', 'where')):
        value = str(b.get(key) or 'not recorded')
        row(label, value, value)
    return rows


# WORK SO FAR: how much an entry was worked on, counted from its own records, never guessed. Each row is {'key',
# 'label', 'text', 'why'}: a text of None is shown as "no record" (WHY says which record is missing); "none" is a record
# that holds nothing yet. The server adds the gallery's rows (the stills and clips that name the entry, the scripted
# play runs among them) and, with the maintainer's notes on, the workers' spans of the work-item file.
def _many(count, one, many=None):
    return '%d %s' % (count, one if count == 1 else many or one + 's')


def _when(at, version=None):
    """A record's own time (UTC, or its date alone) and version: '2026-12-05 10:00 UTC, in v0.0.72-dev5'."""
    t = br._utc(str(at)) if at else ''
    t = (t[:16] + ' UTC' if re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}', t) else t[:10]) \
        if re.match(r'^\d{4}-\d{2}-\d{2}', t) else ''
    v = _known(version)
    if v and not t:
        return 'no time recorded, in %s' % v
    return ', '.join(x for x in (t, 'in %s' % v if v else '') if x) or 'when not recorded'


def _distinct(values):
    return list(dict.fromkeys(v for v in values if v))


def _row(key, label, text, why=None):
    return {'key': key, 'label': label, 'text': text, 'why': why if text is None else None}


def bug_work(b, today=None):
    """The work rows of one register entry, from its record: filed, seen (first notice, sightings, returns), checked
    without seeing it, came back, fixed in source, shipped, closed, the commits and gates named, its own history notes
    and how long it is (or was) open."""
    rows = []
    filed = b.get('filed') if isinstance(b.get('filed'), dict) else {}
    rows.append(_row('filed', 'Filed', _when(filed.get('at'), filed.get('version')) if filed else None,
                     'the entry has no filed record'))
    looks = br.looks(b)
    seen = [x for x in looks if x.get('seen') is True]
    rows.append(_row('seen', 'Seen', None if not seen else 'once: ' + _when(seen[0]['at'], seen[0]['version'])
                     if len(seen) == 1 else '%s: first %s; the newest %s' % (
                         _many(len(seen), 'time'), _when(seen[0]['at'], seen[0]['version']),
                         _when(seen[-1]['at'], seen[-1]['version'])), 'no notice or sighting is recorded'))
    checks = [x for x in looks if x.get('seen') is False]
    rows.append(_row('checks', 'Checked, not seen', '%s; the newest %s: %s' % (
        _many(len(checks), 'time'), _when(checks[-1]['at'], checks[-1]['version']), br.look_word(checks[-1]))
        if checks else 'none'))
    back = [r for r in b.get('reopenings') or [] if isinstance(r, dict)]
    rows.append(_row('back', 'Came back', '%s; the newest %s' % (_many(len(back), 'time'), _when(back[-1].get('at'), back[-1].get('version')))
                     if back else 'none'))
    steps = br.steps_of(b)
    for key, label, stage in (('source', 'Fixed in source', 'fixed in source'), ('shipped', 'Shipped', 'shipped')):
        got = [s for s in steps if s.get('stage') == stage]
        rows.append(_row(key, label, '%s: %s' % (_many(len(got), 'time'), ', '.join(
            _distinct(_when(s.get('when'), br._where_version(s.get('where'))) for s in got))) if got else 'none'))
    closings = [c for c in b.get('closed_history') or [] if isinstance(c, dict)] + \
        ([b['closed']] if isinstance(b.get('closed'), dict) else [])
    words = []
    for c in closings:
        why = c.get('why') if isinstance(c.get('why'), dict) else {}
        words.append(_when(c.get('at'), c.get('version')) + (' (%s)' % why['kind'] if isinstance(why.get('kind'), str) else ''))
    rows.append(_row('closed', 'Closed', '%s: %s' % (_many(len(closings), 'time'), '; '.join(words)) if closings else 'none'))
    named = [m.group(1) for m in (SHA_IN.search(str(s.get('where') or '')) for s in steps) if m]
    named += [c['commit'] for c in closings if isinstance(c.get('commit'), str) and HEAD_RE.match(c['commit'])]
    named += [b['fix_commit']] if isinstance(b.get('fix_commit'), str) and HEAD_RE.match(b['fix_commit']) else []
    named += [w['closed_commit'] for w in (r.get('window') for r in back) if isinstance(w, dict)
              and isinstance(w.get('closed_commit'), str) and HEAD_RE.match(w['closed_commit'])]
    commits = _distinct(x[:7] for x in named)
    rows.append(_row('commits', 'Commits named', '%d: %s' % (len(commits), ', '.join(commits)) if commits else None,
                     'no commit is recorded on the entry'))
    gates = _distinct(str(c['gate']) for c in closings if isinstance(c.get('gate'), int) and not isinstance(c.get('gate'), bool))
    rows.append(_row('gates', 'Gates', ', '.join(gates) if gates else None, 'no gate is recorded on the entry'))
    notes = [h for h in b.get('history') or [] if isinstance(h, dict)]
    rows.append(_row('notes', 'Noted in the record', '%s; the newest %s' % (_many(len(notes), 'note'), _when(notes[-1].get('at'), notes[-1].get('version')))
                     if notes else 'none'))
    first = first_seen(b)[0]
    days, until = open_days(b, first, today or datetime.date.today())
    rows.append(_row('open', 'Open for', None if days is None else
                     ('was open %s, until %s' % (_many(days, 'day'), until) if until else _many(days, 'day')),
                     'no first date, or no closing date, is recorded'))
    return rows


def todo_work(it):
    """The work rows of one work item, from the file: its commits, the gates and branches they name, and the builds
    that carried it."""
    lines = [x for x in it.get('commits') or [] if isinstance(x, str)]
    shas = _distinct([m.group(1)[:7] for m in (LINE_SHA.match(x) for x in lines) if m])
    newest = shas[-1] if shas else (it['commit'][:7] if isinstance(it.get('commit'), str) and it['commit'] else None)
    gate = it.get('gate')
    gates = _distinct([m.group(1) for x in lines for m in GATE_IN.finditer(x)] +
                      ([str(gate)] if gate is not None and not isinstance(gate, bool) else []))
    branches = _distinct([m.group(1) for x in lines for m in BRANCH_IN.finditer(x)] +
                         ([it['branch']] if isinstance(it.get('branch'), str) else []))
    shipped = [x for x in it.get('shipped_in') or [] if isinstance(x, str)]
    return [_row('commits', 'Commits', ('%d, the newest %s' % (len(lines), newest) if newest else _many(len(lines), 'commit'))
                 if lines else None, 'the item records no commit'),
            _row('gates', 'Gates', ', '.join(gates) if gates else None, 'the item records no gate'),
            _row('branches', 'Branches', ', '.join(branches) if branches else None, 'the item records no branch'),
            _row('shipped', 'Shipped in', '%s: %s' % (_many(len(shipped), 'build'), ', '.join(shipped)) if shipped else 'none')]


def span_text(spans, now=None):
    """The words of the workers' spans of one entry (span_row), oldest first: who, from when to when (or still
    running) and for how long, how often handed back and merged; 'none' for none."""
    now = time.time() if now is None else now

    def utc(epoch):
        return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

    def took(seconds):
        h = int(max(0, seconds) // 3600)
        return 'under an hour' if h < 1 else '%d h' % h if h < 24 else '%d d %d h' % (h // 24, h % 24)
    out = []
    for s in spans or ():
        end = s['to'] if s['to'] is not None else now
        words = '%s: %s to %s (%s)' % (s['worker'], utc(s['from']), utc(s['to']) if s['to'] is not None else
                                        'now, still running' if s['state'] == 'running' else 'an end not recorded',
                                        took(end - s['from']))
        more = [_many(s['handbacks'], 'hand-back') if s['handbacks'] else 'no hand-back yet' if s['handbacks'] == 0 else '',
                '%d merged' % s['merged'] if s['merged'] else '']
        out.append(words + (', ' + ', '.join(x for x in more if x) if any(more) else ''))
    return '; '.join(out) if out else 'none'


def bug_entry(b, bugs, by_id, families, rel, raw, links, today=None):
    """The entry panel's document of one register entry (RAW: the bytes of its report page, or None; TODAY the date
    its open days count to, else today)."""
    def part(make):
        try:
            return make()
        except (KeyError, TypeError, ValueError, AttributeError):
            return None
    facts = part(lambda: fact_rows(b, by_id, families, rel, links))
    shown = br.steps_of(b) or b.get('history') or b.get('reports') or b.get('reopenings')
    timeline = part(lambda: md_html('\n'.join(x for x in br.timeline_block(b, by_id).split('\n') if x != '## Timeline'),
                                    links)) if shown else None
    same = part(lambda: br.category_section(b, bugs, by_id, families)) if b.get('family') in families else None
    category, count = None, 0
    if same and br.CAT_HEADING in same:
        rest = same.split(br.CAT_HEADING, 1)[1]
        count = len([x for x in rest.split('\n') if x.startswith('- ')])
        category = md_html(rest, links)
    related = part(lambda: md_html('\n'.join(br.links_section(b, by_id)), links))
    return {'ok': True, 'kind': 'bug', 'id': b['id'], 'title': b.get('title') or '', 'state': b.get('state'),
            'facts': facts or [], 'facts_error': facts is None,
            'persisting': part(lambda: md_html(br.persisting_block(b), links)) if br.reported_often(b) else None,
            'timeline': timeline, 'related': related or None, 'category': category, 'category_count': count,
            'page': raw is not None, 'text': md_html(page_text(raw), links) if raw is not None else None,
            'ab': part(lambda: ab_rows(b, by_id, rel, links)) if b.get('state') in ('fixed', 'closed') else None,
            'earlier': [md_inline(br.closing_text(c, by_id), links) for c in b.get('closed_history') or [] if isinstance(c, dict)],
            'work': part(lambda: bug_work(b, today)) or [], 'json': pretty_json(b)}


class BugTable:
    """The rows of one register folder (None: the repository's docs/bugs with its archives), made again when a file
    they come from changes or the day changes; the answer is kept as JSON bytes and gzip bytes with its ETag."""

    def __init__(self, folder=None, notes=None):
        self.folder = Path(folder).resolve() if folder else br.DATA.parent
        self.repo = folder is None or self.folder == br.DATA.parent.resolve()
        self.notes = Path(notes) if notes else br.NOTES_DIR
        self.lock = threading.Lock()
        self.kept = (None, None)
        self.records = (None, None)       # the records themselves, read on the first entry asked for (the panel)

    def sources(self):
        files = [self.folder / 'bugs.json', self.families_file(), br.COMPLETE_GAME]
        if self.repo:
            files += list(br.archive_paths(br.ARCHIVES, br.RETIRED_ARCHIVES))
        files += sorted(self.notes.glob('RELEASE-v*.md')) if self.notes.is_dir() else []
        return files

    def families_file(self):
        own = self.folder / 'families.json'
        return own if own.is_file() or self.repo else br.FAMILIES

    def key(self, today):
        out = [today.isoformat()]
        for p in self.sources():
            try:
                st = p.stat()
                out.append((str(p), st.st_mtime_ns, st.st_size))
            except OSError:
                out.append((str(p), None))
        return tuple(out)

    def rows(self, today):
        bugs = br.load() if self.repo else br.load(self.folder / 'bugs.json', rotate=False)
        rel = br.releases(self.notes)
        try:
            families = {f['key']: f.get('title') or f['key'] for f in br.load_families(self.families_file())}
        except (OSError, ValueError, KeyError, TypeError):
            families = {}
        features = br.feature_rows() or {}
        return [bug_row(b, rel, features, families, self.folder, today) for b in bugs
                if isinstance(b, dict) and isinstance(b.get('id'), str)], features, families

    def answer(self, now=None, todo=False, maintainer=False):
        """(JSON bytes, gzip bytes, ETag) of /tracker/bugs.json; TODO says whether the server has work items, MAINTAINER
        whether it takes the maintainer's notes (else the page is read only)."""
        today = datetime.date.fromtimestamp(time.time() if now is None else now)
        key = self.key(today) + (bool(todo), bool(maintainer))
        with self.lock:
            if self.kept[0] != key:
                rows, features, families = self.rows(today)
                areas = sorted({r['area'] for r in rows if r['area']})
                fams = sorted({r['family'] for r in rows if r['family']})
                doc = {'ok': True, 'format': BUGS_FORMAT, 'today': today.isoformat(), 'count': len(rows),
                       'register': 'the repository register' if self.repo else 'the register in ' + self.folder.name,
                       'statuses': [list(s) for s in STATUSES], 'still_to_do': list(STILL_TO_DO),
                       'types': [list(t) for t in TYPES], 'persisting_min': br.PERSISTING_MIN,
                       'priorities': [list(p) for p in PRIORITIES],
                       'areas': [[k, features.get(k, k)] for k in areas], 'families': [[k, families.get(k, k)] for k in fams],
                       'todo': bool(todo), 'maintainer': bool(maintainer), 'rows': rows}
                body = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
                etag = '"bugs-%s"' % hashlib.sha256(body).hexdigest()[:20]
                self.kept = (key, (body, gzip.compress(body, compresslevel=5), etag))
            return self.kept[1]

    def page(self, bug_id):
        """The report page of BUG_ID (its bytes), or None: only an id of the register's own form whose page exists."""
        if not br.ID_RE.match(bug_id or ''):
            return None
        f = self.folder / (bug_id + '.md')
        return f.read_bytes() if f.is_file() else None

    def loaded(self, now=None):
        """The records for the entry panel: {'bugs', 'by_id', 'families' (key: the family), 'rel'}, read again when a
        file they come from changes or the day changes."""
        key = self.key(datetime.date.fromtimestamp(time.time() if now is None else now))
        with self.lock:
            if self.records[0] != key:
                bugs = [b for b in (br.load() if self.repo else br.load(self.folder / 'bugs.json', rotate=False))
                        if isinstance(b, dict) and isinstance(b.get('id'), str)]
                try:
                    families = {f['key']: f for f in br.load_families(self.families_file())
                                if isinstance(f, dict) and isinstance(f.get('key'), str)}
                except (OSError, ValueError, KeyError, TypeError):
                    families = {}
                self.records = (key, {'bugs': bugs, 'by_id': {b['id']: b for b in bugs}, 'families': families,
                                      'rel': br.releases(self.notes)})
            return self.records[1]

    def ids(self):
        return set(self.loaded()['by_id'])

    def entry(self, bug_id, links):
        """The entry panel's document of BUG_ID (bug_entry), or None for an id the register does not have."""
        data = self.loaded()
        b = data['by_id'].get(bug_id)
        if b is None:
            return None
        report = b.get('report') if isinstance(b.get('report'), str) else ''
        raw = self.page(bug_id) if report == 'bugs/%s.md' % bug_id else None
        return bug_entry(b, data['bugs'], data['by_id'], data['families'], data['rel'], raw, links)


def _text(v, most=TEXT_MAX):
    return isinstance(v, str) and len(v) <= most


def todo_row(it):
    """The table row of one work item of the file, or raises ValueError with the reason it does not fit."""
    if not isinstance(it, dict):
        raise ValueError('an item is not an object')
    i = it.get('id')
    if not isinstance(i, str) or not ITEM_ID.match(i):
        raise ValueError('id %r: capital letters, digits and - only' % (i,))
    if not _text(it.get('public')) or not it['public'].strip():
        raise ValueError('%s: no public line' % i)
    if it.get('title') is not None and not _text(it['title']):
        raise ValueError('%s: title is not a text' % i)
    if it.get('state') not in TODO_STATES:
        raise ValueError('%s: state %r is not one of %s' % (i, it.get('state'), ', '.join(TODO_STATES)))
    prio = it.get('priority')
    if prio is not None and prio not in PRIORITY_RANK:
        raise ValueError('%s: priority %r is not one of P0 to P3' % (i, prio))
    if it.get('owner') is not None and not _text(it['owner'], 200):
        raise ValueError('%s: owner is not a text' % i)
    if it.get('running') not in (None, True, False):
        raise ValueError('%s: running is true, false or null' % i)
    upd = it.get('updated')
    if upd is not None and (isinstance(upd, bool) or not isinstance(upd, (int, float)) or upd < 0):
        raise ValueError('%s: updated is seconds since 1970' % i)
    pointed = it.get('pointed_out', 0)
    if pointed is None:
        pointed = 0
    if isinstance(pointed, bool) or not isinstance(pointed, int) or pointed < 0:
        raise ValueError('%s: pointed_out is a whole number, 0 or more' % i)
    reg = it.get('register') or []
    if not isinstance(reg, list) or not all(isinstance(x, str) and br.ID_RE.match(x) for x in reg):
        raise ValueError('%s: register is a list of bug ids' % i)
    f = it.get('file')
    if f is not None and (not isinstance(f, str) or not FILE_NAME.match(f)):
        raise ValueError('%s: file is a file name without folders' % i)
    area = it.get('area')
    if area is not None and (not isinstance(area, str) or not AREA_KEY.match(area)):
        raise ValueError('%s: area is a row key of docs/complete-game.json' % i)
    for key, most in DOC_TEXTS.items():
        if it.get(key) is not None and not _text(it[key], most):
            raise ValueError('%s: %s is a text of at most %d characters' % (i, key, most))
    for key, (count, most) in DOC_LISTS.items():
        v = it.get(key)
        if v is not None and (not isinstance(v, list) or len(v) > count or not all(_text(x, most) for x in v)):
            raise ValueError('%s: %s is a list of texts' % (i, key))
    gate = it.get('gate')
    if gate is not None and (isinstance(gate, bool) or not (isinstance(gate, int) and gate >= 0 or _text(gate, 80))):
        raise ValueError('%s: gate is a whole number or a short text' % i)
    trace = it.get('trace')
    if trace is not None and (not isinstance(trace, dict) or len(trace) > TRACE_MAX or not all(
            isinstance(k, str) and re.match(r'^[a-z][a-z0-9_]{0,59}$', k) and (v is None or isinstance(v, (bool, int, float))
                                                                             or _text(v, 400)) for k, v in trace.items())):
        raise ValueError('%s: trace is names (lower-case) to short values' % i)
    when = datetime.datetime.fromtimestamp(upd, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') if upd else None
    return {'kind': 'todo', 'type': 'todo-fault' if reg else 'todo-work', 'id': i, 'title': it['public'].strip(),
            'detail': it.get('title') or None,
            'status': TODO_STATES[it['state']], 'status_text': TODO_STATES[it['state']].replace('-', ' ').capitalize(),
            'prio': PRIORITY_RANK.get(prio or 'P2'), 'prio_text': prio or 'P2', 'area': area, 'area_text': None,
            'owner': it.get('owner') or None, 'running': it.get('running'), 'last': None, 'updated': when,
            'updated_what': 'changed' if when else None, 'pointed': pointed, 'links': list(reg), 'file': f,
            # a done item: the delivered builds that hold it (shipped_in, the first one first), its commit and gate, and
            # when it was last changed (its done stamp at the latest), for the small line under its status
            'finish': {'kind': 'done', 'builds': list(it.get('shipped_in') or []), 'at': when,
                       'commit': it['commit'][:10] if isinstance(it.get('commit'), str) else None,
                       'gate': gate} if it['state'] == 'done' else None}


def fix_row(f):
    """One fix of the file as served, or raises ValueError with the reason it does not fit."""
    if not isinstance(f, dict):
        raise ValueError('a fix is not an object')
    e = f.get('entry')
    if not isinstance(e, str) or not ITEM_ID.match(e):
        raise ValueError('fix for %r: the entry is an id of capital letters, digits and -' % (e,))
    if f.get('stage') not in FIX_RANK:
        raise ValueError('fix for %s: stage %r is not one of %s' % (e, f.get('stage'), ', '.join(FIX_RANK)))
    v = f.get('version')
    if v is not None and (not isinstance(v, str) or not VERSION_RE.match(v)):
        raise ValueError('fix for %s: version %r is not like v1.2.3-dev4' % (e, v))
    if f['stage'] != 'sandbox' and v is None:
        raise ValueError('fix for %s: a %s fix names its version' % (e, f['stage']))
    workers = f.get('workers') or []
    if not isinstance(workers, list) or len(workers) > 20 or not all(isinstance(w, str) and WORKER_RE.match(w) for w in workers):
        raise ValueError('fix for %s: workers is a list of names (lower-case letters, digits and -)' % e)
    b, h = f.get('branch'), f.get('head')
    if b is not None and (not isinstance(b, str) or not BRANCH_RE.match(b)):
        raise ValueError('fix for %s: branch is a branch name' % e)
    if h is not None and (not isinstance(h, str) or not HEAD_RE.match(h)):
        raise ValueError('fix for %s: head is a commit of 7 to 40 hex digits' % e)
    at = f.get('at')
    if at is not None and (isinstance(at, bool) or not isinstance(at, (int, float)) or at < 0):
        raise ValueError('fix for %s: at is seconds since 1970' % e)
    if f.get('building') not in (None, True, False):
        raise ValueError('fix for %s: building is true or false' % e)
    return {'entry': e, 'stage': f['stage'], 'version': v, 'workers': list(dict.fromkeys(workers)), 'branch': b,
            'head': h[:10] if h else None,
            'at': datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') if at else None,
            'building': bool(f.get('building'))}


def fixes_of(raw_fixes):
    """{entry: [fix, ...] the furthest first}, the errors: the fixes of the file, each checked by fix_row."""
    out, errors = {}, []
    if raw_fixes is None:
        return out, errors
    if not isinstance(raw_fixes, list):
        return out, ['fixes is a list']
    for f in raw_fixes[:FIXES_MAX]:
        try:
            row = fix_row(f)
        except ValueError as e:
            errors.append(str(e))
            continue
        out.setdefault(row['entry'], []).append(row)
    for rows in out.values():
        rows.sort(key=lambda x: (-FIX_RANK[x['stage']], br._version_key(x['version'] or ''), x['at'] or ''))
    if len(raw_fixes) > FIXES_MAX:
        errors.append('only the first %d fixes are read' % FIXES_MAX)
    return out, errors


def _seconds(v):
    return v is not None and not isinstance(v, bool) and isinstance(v, (int, float)) and v >= 0


def span_row(s):
    """One span of the file as kept (a worker on one entry, from when to when), or raises ValueError with the reason
    it does not fit."""
    if not isinstance(s, dict):
        raise ValueError('a span is not an object')
    e = s.get('entry')
    if not isinstance(e, str) or not ITEM_ID.match(e):
        raise ValueError('span for %r: the entry is an id of capital letters, digits and -' % (e,))
    w = s.get('worker')
    if not isinstance(w, str) or not WORKER_RE.match(w):
        raise ValueError('span for %s: the worker is a name (lower-case letters, digits and -)' % e)
    if not _seconds(s.get('from')):
        raise ValueError('span for %s: from is seconds since 1970' % e)
    to = s.get('to')
    if to is not None and (not _seconds(to) or to < s['from']):
        raise ValueError('span for %s: to is seconds since 1970, not before from, or null' % e)
    if s.get('state') not in SPAN_STATES:
        raise ValueError('span for %s: state %r is not one of %s' % (e, s.get('state'), ', '.join(SPAN_STATES)))
    out = {'entry': e, 'worker': w, 'from': s['from'], 'to': to, 'state': s['state']}
    for key in ('handbacks', 'merged'):
        v = s.get(key)
        if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0):
            raise ValueError('span for %s: %s is a whole number, 0 or more' % (e, key))
        out[key] = v
    return out


def spans_of(raw_spans):
    """{entry: [span, ...] oldest first}, the errors: the spans of the file, each checked by span_row."""
    out, errors = {}, []
    if raw_spans is None:
        return out, errors
    if not isinstance(raw_spans, list):
        return out, ['spans is a list']
    for s in raw_spans[:SPANS_MAX]:
        try:
            row = span_row(s)
        except ValueError as e:
            errors.append(str(e))
            continue
        out.setdefault(row['entry'], []).append(row)
    for rows in out.values():
        rows.sort(key=lambda x: (x['from'], x['worker']))
    if len(raw_spans) > SPANS_MAX:
        errors.append('only the first %d spans are read' % SPANS_MAX)
    return out, errors


# a work item's page: its fields in this order, with their names; the ones that are the tools' to write (a lock), and
# the ones a reviewer may suggest a change to (their field name)
TODO_FIELDS = (('public', 'Public line'), ('title', 'Title'), ('state', 'State'), ('priority', 'Priority'), ('owner', 'Owner'),
               ('branch', 'Branch'), ('commit', 'Commit'), ('gate', 'Gate'), ('commits', 'Commits'), ('register', 'Bugs named'),
               ('shipped_in', 'Shipped in'), ('trace', 'Trace'), ('updated', 'Updated'), ('pointed_out', 'Pointed out'),
               ('file', 'Work list'), ('area', 'Area'))
TODO_LOCKED = ('branch', 'commit', 'gate', 'commits', 'register', 'shipped_in', 'trace', 'updated', 'pointed_out')
TODO_EDITS = {'public': 'title', 'state': 'status', 'priority': 'priority'}


def todo_entry(it, links, features=None):
    """The entry panel's document of one work item IT (as the file has it; todo_row has checked it)."""
    row = todo_row(it)
    shown = {'public': lambda v: md_inline(v, links), 'title': lambda v: md_inline(v, links),
             'state': lambda v: esc(row['status_text']), 'priority': lambda v: esc(row['prio_text']),
             'owner': lambda v: esc(v) + (' (running)' if it.get('running') is True else ' (not running)'
                                         if it.get('running') is False else ''),
             'commits': lambda v: '<ul>%s</ul>' % ''.join('<li>%s</li>' % md_inline(x, links) for x in v),
             'register': lambda v: ' '.join(links.anchor(x) or esc(x) for x in v) if links else esc(' '.join(v)),
             'shipped_in': lambda v: esc(', '.join(v)),
             'trace': lambda v: '<br>'.join('%s: %s' % (esc(k), esc('' if x is None else x)) for k, x in v.items()),
             'updated': lambda v: esc(full_stamp(v) if v else 'not recorded'),
             'pointed_out': lambda v: esc(v),
             'area': lambda v: esc((features or {}).get(v, v))}
    facts = []
    for key, label in TODO_FIELDS:
        v = it.get(key)
        if v is None or v == '' or v == [] or v == {}:
            continue
        facts.append({'label': label, 'html': shown.get(key, lambda x: esc(x))(v), 'field': TODO_EDITS.get(key),
                      'lock': key in TODO_LOCKED, 'key': key})
    return {'ok': True, 'kind': 'todo', 'id': row['id'], 'title': row['title'], 'state': row['status'], 'facts': facts,
            'next': md_html(it['next'], links) if it.get('next') else None, 'work': todo_work(it), 'json': pretty_json(it)}


def todo_doc(raw, features=None):
    """The answer of /tracker/todo.json from the bytes RAW of the file: {'ok', 'format', 'written', 'count', 'rows',
    'errors', 'fixes', 'fix_stages', 'fix_errors'}, or {'ok': False, 'error'} when it is no such file."""
    return todo_read(raw, features)[0]


def todo_read(raw, features=None):
    """(the answer of todo_doc, {id: the item as the file has it} of the items it shows, {entry: its spans}). The
    spans are not in the answer: only the entry panel shows them, and only with the maintainer's notes on."""
    try:
        doc = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError) as e:
        return {'ok': False, 'error': 'the work-item file is not JSON (%s)' % e}, {}, {}
    if not isinstance(doc, dict) or doc.get('format') != TODO_FORMAT or not isinstance(doc.get('items'), list):
        return {'ok': False, 'error': 'the work-item file is not in the format %s' % TODO_FORMAT}, {}, {}
    written = doc.get('written')
    if isinstance(written, bool) or not isinstance(written, (int, float)):
        written = None
    rows, errors, items = [], [], {}
    for it in doc['items'][:TODO_MAX_ITEMS]:
        try:
            row = todo_row(it)
        except ValueError as e:
            errors.append(str(e))
            continue
        if row['id'] in items:
            errors.append('%s: listed twice' % row['id'])
            continue
        items[row['id']] = it
        if row['area'] and features:
            row['area_text'] = features.get(row['area'], row['area'])
        rows.append(row)
    if len(doc['items']) > TODO_MAX_ITEMS:
        errors.append('only the first %d items are read' % TODO_MAX_ITEMS)
    fixes, fix_errors = fixes_of(doc.get('fixes'))
    spans, span_errors = spans_of(doc.get('spans'))
    return {'ok': True, 'format': TODO_FORMAT, 'written': written, 'count': len(rows), 'rows': rows,
            'errors': errors[:ERRORS_SHOWN], 'left_out': len(errors),
            'fixes': fixes, 'fix_stages': [list(s) for s in FIX_STAGES], 'fix_errors': fix_errors[:ERRORS_SHOWN],
            'fixes_left_out': len(fix_errors), 'span_errors': span_errors[:ERRORS_SHOWN],
            'spans_left_out': len(span_errors)}, items, spans


class TodoFile:
    """--tracker-todo FILE: read again whenever its write time or size changes."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.kept = (None, None, {}, {})

    def answer(self):
        """(the answer, HTTP status): a file that is missing or too big is said so, never guessed."""
        return self.read()[:2]

    def read(self):
        """(the answer, HTTP status, {id: the item as the file has it})."""
        try:
            st = self.path.stat()
        except OSError:
            return {'ok': False, 'error': 'the work-item file is not there yet'}, 200, {}
        if st.st_size > TODO_MAX_BYTES:
            return {'ok': False, 'error': 'the work-item file is bigger than %d MB' % (TODO_MAX_BYTES >> 20)}, 200, {}
        key = (st.st_mtime_ns, st.st_size)
        with self.lock:
            if self.kept[0] != key:
                try:
                    raw = self.path.read_bytes()
                except OSError as e:
                    return {'ok': False, 'error': 'the work-item file cannot be read (%s)' % e.strerror}, 200, {}
                self.kept = (key,) + todo_read(raw, br.feature_rows())
            return self.kept[1], 200, self.kept[2]

    def ids(self):
        return set(self.read()[2])

    def spans(self, entry_id):
        """The workers' spans of ENTRY_ID (a work item or a bug entry), oldest first; None when the file cannot be
        read (no record, never "none")."""
        doc = self.read()[0]
        if not doc.get('ok'):
            return None
        with self.lock:
            return list(self.kept[3].get(entry_id, []))

    def entry(self, item_id, links):
        """The entry panel's document of the work item ITEM_ID (todo_entry), or None for an id the file does not show."""
        it = self.read()[2].get(item_id)
        return todo_entry(it, links, br.feature_rows()) if it is not None else None
