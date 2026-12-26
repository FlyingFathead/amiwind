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
              "shipped_in": ["v1.2.3-dev1"],   the builds that carried it (texts, oldest first)
              "done_in": {"version": "v1.2.3-dev1",   where the work was made: the development version whose line
                          "commit": "0123abc",        took it (needed), the commit and the gate that passed it, and
                          "gate": 7,                  when (seconds since 1970), each optional; shown under a done
                          "at": 1767000000},          item's status and on its page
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
open entry fixed in source, or shipped, in a version whose release the release notes do not name yet). A fix is inbound
until it ships (FIX_INBOUND: a sandbox, the line, a build); once shipped in a development snapshot it is Fix shipped,
never both: the page shows it as the arrow to its version under the status, and counts and lists it nowhere as inbound.
That follows from the records alone: the register's shipped step turns an entry's status into Fix shipped and its fix
into the shipped one (register_fix).

WHERE IT WAS MADE AND WHERE IT SHIPPED (the two small lines under a Done, Fixed, Closed as fixed, Fixed in source or
Fix shipped status): from the records alone, never typed on the page. A register entry: its newest "fixed in source"
closure step (source_step: the version, commit and gate its where and how name) and the versions its shipped steps
name (a fixed entry without one: its fixed_in, which the register says it shipped in); a finished entry carries them
in "finish", a waiting fix in "made". A work item: its done_in and its shipped_in. A fact that is not recorded is said
so on the page ("version not recorded", "not shipped yet"), never guessed.

THE ENTRY PANEL (the eye button of a row): one entry as a document, /tracker/entry/bug/ID.json and
/tracker/entry/todo/ID.json. A register entry: its facts, timeline, persisting block and related entries made by the
register's own functions from its record (bug_register.facts_table, timeline_block: the same rows its report page
shows, also when it has no page), the text of its report page, and for a fixed or closed entry the report beside its
closing (A/B). A work item: its fields. Both: "work", how much it was worked on (WORK SO FAR below). Every text is turned into HTML here by md_html, which escapes all of it and makes
only plain markup (headings, lists, tables, code, emphasis) and links to another entry of the table (#entry=KIND/ID) or
to a web address; nothing in a page or an item can run in the browser.

THE STALEMATE REVIEW (StalemateFile): the stalemate hunter's results, the register's own public file stalemate.json
beside bugs.json (docs/bugs/stalemate.json, written and checked by tools/stale_hunter.py, its schema
docs/bugs/stalemate.schema.json), read again whenever it changes and served as /tracker/stalemate.json; --stalemate-file
FILE reads another file of the same schema. Without the file the page shows no stalemate column, button or review.
Every Toolkit shows it from a clone alone; the maintainer's answers to it are his notes (--maintainer-dir), apart.

  {"schema": "aw-stalemate-public-1",
   "generated": {"by", "at", "version", "commit"},            when, on which version and commit the file was made
   "rule": {"stale", "window_finals", "newest_final"},          what "stale" means for it
   "counts": {"stale", "answered", "to_judge", "judged", "by_verdict": {}, "by_suggestion": {}, "merges", "links",
              "nebulae", "affected_by": {ID: n}},
   "releases": {"source", "finals", "release_candidates", "dev_snapshots",
                "versions": [{"version", "date", "kind", "in_changelog", "has_note"}],
                "changelog_without_note": [...], "note_without_changelog_line": [...]},
   "entries": {"BUG-ID-01": {"title", "area", "group", "answered": null | {"status"},
       "signals": {"last_look": {"date", "version", "what"}, "days_since_look",
                   "since_look": {"finals", "release_candidates", "dev_snapshots", "from", "to"},
                   "register_finals_without_look", "affected_by": [register ids],
                   "code": {"existing", "vanished", "outside_history"},   vanished: the line held it and removed it;
                                                                         outside_history: the line never held it
                   "commits_since_look"},
       "lineage": {"filed": {"version", "date"}, "sightings": [{"date", "version", "kind"}],
                   "fixes": [{"commit", "version", "stage", "when"}], "reopenings": [...],
                   "gone": null | {"when", "why", "where", "how"}},
       "judgment": null | {"verdict",          outdated, likely-fixed, part-of-bigger, still-live, needs-a-look or
                                               answered-by-maintainer
                           "scores": {"stale", "outdated", "likely_fixed", "bigger_picture"},   each 0 to 100
                           "suggestion": {"kind", "target", "check", "tags", "note"},   merge-with, close-outdated,
                                               close-fixed-after-check, keep-stale, recheck, park or rehome; tags: the
                                               tracker's own (else the note the kind stands for)
                           "alternatives": [{"suggestion", "reason"}], "rationale": [sentences],
                           "evidence": [{"kind", "ref", "note", "state"}],   file (a path), commit (a short sha),
                                               entry (a register id), work (a work item's public line, with its state)
                           "work": [{"work", "state"}],   the work it belongs to: public lines, never a planning id
                           "links": [{"entry", "relation", "reason"}], "merge": null | {"keeper", "reason"},
                           "nebula": id | null, "judged": {"by", "at"}}}},
                   an answered entry ("answered": {"status": the register's own}) has only {"verdict":
                   "answered-by-maintainer", "judged"}
   "nebulae": {"NEB-1": {"title", "members", "umbrella": {"entry", "work", "state"}, "proposed_item", "rationale",
               "scores",
               "history": {"age": {"first_noticed", "first_version", "days",
                                   "since_first": {"finals", "release_candidates", "dev_snapshots"}},
                           "sightings": {"total", "per_version", "last", "last_version"},
                           "fixes": [{"member", "commit", "version", "when", "stage", "came_back"}],
                           "releases": {"from", "to", "finals", "release_candidates", "dev_snapshots", "finals_list"},
                           "activity": {"commits", "from", "to"}}}},
   "merges": [{"entry", "keeper", "reason", "alternative"}],
   "runs": [{"at", "version", "commit", "scope", "counts"}]}

stale_public() is the one place this form becomes the rows the page shows: an entry with a judgment (not answered by the
maintainer) is a card; every other entry keeps its signals, lineage and "affected by" for its row, the answered ones
shown as answered without a button. A piece of evidence a file or a commit that signals.code says the line removed or
never held is marked so (in_line vanished or outside: plain text on the page, never a commit link). An entry affected by
one of STALE_AFFECTED_NOTES carries that note (affected_notes). No planning id is shown or linked: a work item is its
public line and its state. A lineage is served as
{"filed", "timeline" (its events oldest first, each {kind: filed, seen, linked, homed, merged, fixed or reopened,
stamp, version, at (sortable), and what it names}), "counts", "gone"}. An entry or a nebula that does not fit is left
out and counted in "errors"; a tag the tracker does not have is taken out of a draft and said in the entry's
"problems". A suggestion without tags is made into the note its kind stands for (merge-with: Same as and the entry;
close-outdated: Closed; close-fixed-after-check: Fixed and Check in play; keep-stale: Stale; park: Park; rehome: a
request naming the item; recheck: Check in play).
"""
import calendar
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
# a fix of an entry (in no release yet), by how far it got (the order is the rank: the furthest one is shown): its key,
# its label, and the words of its place; a fix is inbound until it ships (FIX_INBOUND), once shipped it is Fix shipped,
# never both (the page's FIX_STAGES and FIX_INBOUND are the same, a test holds them so)
FIX_STAGES = (('sandbox', 'Fix inbound', "in a worker's sandbox"), ('line', 'Fix inbound', 'in the development line'),
              ('build', 'Fix inbound', 'in a build of the development line'),
              ('shipped', 'Fix shipped', 'shipped in a development snapshot, not in a release yet'))
FIX_INBOUND = ('sandbox', 'line', 'build')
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
    """The fix of the register's own closure steps: an open entry FIXED IN SOURCE (stage line, a fix inbound) or SHIPPED
    (stage shipped: Fix shipped, no longer inbound) in a version that is in no release yet, from its newest such step's
    where and when; None for anything else (a fixed or closed entry, a step without a version, a version already
    released)."""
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


STEP_SHA = re.compile(r'\(([0-9a-f]{7,40})\b')


def _utc16(text):
    """TEXT (a register time or date) as UTC 'YYYY-MM-DD HH:MM' or a date alone, or None."""
    at = br._utc(str(text or '')) if text else ''
    return at[:16] if re.match(r'^\d{4}-\d{2}-\d{2}', at) else None


def source_step(b):
    """Where the entry's fix was made: its newest "fixed in source" closure step as {'version' (the version its where
    starts with), 'commit' (the first commit in brackets after it), 'gate' (a "gate N" in its where or how), 'at' (its
    when, UTC)}, a fact the step does not record None; None when the entry has no such step."""
    steps = br.steps_of(b, 'fixed in source')
    if not steps:
        return None
    s = steps[-1]
    where = str(s.get('where') or '')
    v = br._where_version(where)
    m, g = STEP_SHA.search(where), GATE_IN.search(where + ' ' + str(s.get('how') or ''))
    return {'version': v if v and VERSION_RE.match(v) else None, 'commit': m.group(1)[:10] if m else None,
            'gate': int(g.group(1)) if g else None, 'at': _utc16(s.get('when'))}


def shipped_of(b):
    """Every version the entry's shipped steps name, oldest first; a fixed entry without one: its fixed_in (the register
    keeps an entry fixed only with a correction shipped in fixed_in)."""
    builds = []
    for s in br.steps_of(b, 'shipped'):
        v = br._where_version(s.get('where'))
        if v and v not in builds:
            builds.append(v)
    if not builds and b.get('state') == 'fixed' and _known(b.get('fixed_in')) and isinstance(b['fixed_in'], str):
        builds.append(b['fixed_in'])
    return builds


def made_of(b, status):
    """For the lines under a waiting fix's status (fixed in source, fix shipped): {'source': source_step, 'builds':
    shipped_of}; None for any other status (a finished entry has them in finish_of)."""
    if status not in ('fixed-in-source', 'fix-shipped'):
        return None
    return {'source': source_step(b), 'builds': shipped_of(b)}


def finish_of(b):
    """How a fixed or closed entry was finished, from its own records, for the small lines under its status: {'kind'
    (its Closed record's explanation: fixed, not-a-bug, duplicate, superseded, outdated, not-recorded), 'version' (a
    fixed one: fixed_in, else the closing's version), 'of' (a duplicate's original, or what superseded it), 'at' (the
    closing's UTC time), 'commit', 'gate', 'play' (the version of its newest check in play), 'builds' (shipped_of:
    every version a shipped step names, oldest first), 'source' (source_step: where the fix was made)}; None while it
    is not finished."""
    if b.get('state') not in ('fixed', 'closed'):
        return None
    c = br._closed(b)
    why = c.get('why') if isinstance(c.get('why'), dict) else {}
    kind = why.get('kind') if isinstance(why.get('kind'), str) else 'fixed' if b.get('state') == 'fixed' else br.NOT_RECORDED
    fixed_in = b.get('fixed_in') if b.get('state') == 'fixed' and isinstance(b.get('fixed_in'), str) else None
    play = None
    for s in br.steps_of(b):
        v = br._where_version(s.get('where'))
        if br.CHECK_STAGES.get(s.get('stage')) == 'in play' and v:
            play = v
    at = br._utc(str(c.get('at') or '')) if c.get('at') else ''
    return {'kind': kind, 'version': _known(fixed_in) or _known(c.get('version')),
            'of': why.get('of') if isinstance(why.get('of'), str) else None, 'at': at[:16] or None,
            'commit': c['commit'][:10] if isinstance(c.get('commit'), str) else None,
            'gate': c['gate'] if isinstance(c.get('gate'), int) and not isinstance(c.get('gate'), bool) else None,
            'play': play, 'builds': shipped_of(b), 'source': source_step(b)}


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
            'finish': finish_of(b), 'made': made_of(b, status)}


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
            'work': part(lambda: bug_work(b, today)) or [], 'json': pretty_json(b),
            'location': part(lambda: _location(b))}


def _location(b):
    """The entry's Location (tools/map_issues.py entry_location): its place rows and its sightings' places, and
    whether the Map can show it."""
    import map_issues
    return map_issues.entry_location(b)


class BugTable:
    """The rows of one register folder (None: the repository's docs/bugs with its archives; another folder: its
    bugs.json and, when an archive/ folder sits beside it, the frozen archives in it under the register's own file names
    and order, DEV-TRACKER-REGISTER-FOLDER-SKIPS-ARCHIVES-76), made again when a file they come from changes or the day
    changes; the answer is kept as JSON bytes and gzip bytes with its ETag."""

    def __init__(self, folder=None, notes=None):
        self.folder = Path(folder).resolve() if folder else br.DATA.parent
        self.repo = folder is None or self.folder == br.DATA.parent.resolve()
        self.notes = Path(notes) if notes else br.NOTES_DIR
        self.lock = threading.Lock()
        self.kept = (None, None)
        self.records = (None, None)       # the records themselves, read on the first entry asked for (the panel)

    def sources(self):
        files = [self.folder / 'bugs.json', self.families_file(), br.COMPLETE_GAME]
        files += list(br.archive_paths(*self.archives()))
        files += sorted(self.notes.glob('RELEASE-v*.md')) if self.notes.is_dir() else []
        return files

    def families_file(self):
        own = self.folder / 'families.json'
        return own if own.is_file() or self.repo else br.FAMILIES

    def archives(self):
        """(archives, retired archives) as bug_register.load takes them: the register's own ARCHIVES and
        RETIRED_ARCHIVES for the repository; for another folder the same file names, in the same order, under its own
        archive/ when that folder is there, else none (its bugs.json alone)."""
        if self.repo:
            return br.ARCHIVES, br.RETIRED_ARCHIVES
        own = self.folder / 'archive'
        if not own.is_dir():
            return (), ()
        return (tuple((own / path.name, last) for path, last in br.ARCHIVES),
                tuple(own / path.name for path in br.RETIRED_ARCHIVES))

    def load(self):
        """Every entry of the folder, read by the register's own code: bugs.json, then each archive in order."""
        if self.repo:
            return br.load()
        archives, retired = self.archives()
        return br.load(self.folder / 'bugs.json', archives, retired, rotate=bool(archives))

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
        bugs = self.load()
        rel = br.releases(self.notes)
        try:
            families = {f['key']: f.get('title') or f['key'] for f in br.load_families(self.families_file())}
        except (OSError, ValueError, KeyError, TypeError):
            families = {}
        features = br.feature_rows() or {}
        return [bug_row(b, rel, features, families, self.folder, today) for b in bugs
                if isinstance(b, dict) and isinstance(b.get('id'), str)], features, families

    def answer(self, now=None, todo=False, maintainer=False, stalemate=False):
        """(JSON bytes, gzip bytes, ETag) of /tracker/bugs.json; TODO says whether the server has work items, MAINTAINER
        whether it takes the maintainer's notes (else the page is read only), STALEMATE whether it shows the stalemate
        review (/tracker/stalemate.json)."""
        today = datetime.date.fromtimestamp(time.time() if now is None else now)
        key = self.key(today) + (bool(todo), bool(maintainer), bool(stalemate))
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
                       'todo': bool(todo), 'maintainer': bool(maintainer), 'stalemate': bool(stalemate), 'rows': rows}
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
                bugs = [b for b in self.load() if isinstance(b, dict) and isinstance(b.get('id'), str)]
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


def _gate_ok(gate):
    """A gate as the format takes it: a whole number, 0 or more, or a short text."""
    return not isinstance(gate, bool) and (isinstance(gate, int) and gate >= 0 or _text(gate, 80))


DONE_IN_KEYS = ('version', 'commit', 'gate', 'at')


def done_in_of(i, v):
    """The work item I's done_in V ({version, commit, gate, at}: where the work was made) as the rows carry it
    ({'version', 'commit' (its first 10 digits), 'gate', 'at' (UTC 'YYYY-MM-DD HH:MM')}, a missing one None), None
    without one, or raises ValueError with the reason it does not fit."""
    if v is None:
        return None
    if not isinstance(v, dict) or not all(k in DONE_IN_KEYS for k in v):
        raise ValueError('%s: done_in is {"version", "commit", "gate", "at"}' % i)
    ver, c, g, at = v.get('version'), v.get('commit'), v.get('gate'), v.get('at')
    if not isinstance(ver, str) or not VERSION_RE.match(ver):
        raise ValueError('%s: done_in names the version it was made in, like v1.2.3-dev4' % i)
    if c is not None and (not isinstance(c, str) or not HEAD_RE.match(c)):
        raise ValueError('%s: done_in commit is a commit of 7 to 40 hex digits' % i)
    if g is not None and not _gate_ok(g):
        raise ValueError('%s: done_in gate is a whole number or a short text' % i)
    if at is not None and (isinstance(at, bool) or not isinstance(at, (int, float)) or at < 0):
        raise ValueError('%s: done_in at is seconds since 1970' % i)
    return {'version': ver, 'commit': c[:10] if c else None, 'gate': g,
            'at': datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') if at is not None else None}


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
    if gate is not None and not _gate_ok(gate):
        raise ValueError('%s: gate is a whole number or a short text' % i)
    done_in = done_in_of(i, it.get('done_in'))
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
            # a done item: the delivered builds that hold it (shipped_in, the first one first), its commit and gate, when
            # it was last changed (its done stamp at the latest) and where it was made (done_in), for the small lines
            # under its status
            'finish': {'kind': 'done', 'builds': list(it.get('shipped_in') or []), 'at': when,
                       'commit': it['commit'][:10] if isinstance(it.get('commit'), str) else None,
                       'gate': gate, 'source': done_in} if it['state'] == 'done' else None}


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
               ('done_in', 'Done in'), ('shipped_in', 'Shipped in'), ('trace', 'Trace'), ('updated', 'Updated'),
               ('pointed_out', 'Pointed out'), ('file', 'Work list'), ('area', 'Area'))
TODO_LOCKED = ('branch', 'commit', 'gate', 'commits', 'register', 'done_in', 'shipped_in', 'trace', 'updated', 'pointed_out')
TODO_EDITS = {'public': 'title', 'state': 'status', 'priority': 'priority'}


def done_in_text(d):
    """A done_in as its panel shows it: 'v1.2.3-dev4 (commit 0123abc, gate 7, 2026-12-15 21:29 UTC)'."""
    more = ['commit ' + d['commit'] if d.get('commit') else '', 'gate %s' % d['gate'] if d.get('gate') is not None else '',
            d['at'] + ' UTC' if d.get('at') else '']
    more = [x for x in more if x]
    return d['version'] + (' (%s)' % ', '.join(more) if more else '')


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
             'done_in': lambda v: esc(done_in_text(done_in_of(row['id'], v))),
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


# ---- THE STALEMATE REVIEW (the register's stalemate.json, or --stalemate-file FILE; the format in the header above) ----
STALE_FORMAT = 'aw-stalemate-public-1'
STALE_NAME = 'stalemate.json'
STALE_MAX_BYTES = 64 << 20
# the verdicts: its id, the badge's short words, the review's words, what it says, the score that leads it (None: the
# highest of the four); the same ids as tools/tracker_notes.py STALE_VERDICTS
STALE_VERDICTS = (('outdated', 'outdated', 'Outdated', 'the system it describes was replaced or rewritten', 'outdated'),
                  ('likely-fixed', 'likely fixed', 'Likely fixed', 'later work very probably fixed it', 'likely_fixed'),
                  ('part-of-bigger', 'part of bigger', 'Part of a bigger item', 'it is one case of a larger item',
                   'bigger_picture'),
                  ('still-live', 'still live', 'Still live', 'it very probably still happens', None),
                  ('needs-a-look', 'needs a look', 'Needs a look', 'the signals do not settle it', None),
                  ('answered-by-maintainer', 'answered', 'Answered by the maintainer',
                   'the maintainer already answered it: not judged again', None))
ANSWERED = 'answered-by-maintainer'
STALE_SCORES = (('stale', 'Stale', 'nothing new about it for a long time'),
                ('outdated', 'Outdated', 'the system it describes was replaced or rewritten'),
                ('likely_fixed', 'Likely fixed', 'later work very probably fixed it'),
                ('bigger_picture', 'Bigger picture', 'it is one case of a larger item'))
# the suggestions: the kind and its heading's words (the target or the check follows them)
STALE_ACTIONS = (('merge-with', 'Merge with'), ('close-outdated', 'Close as outdated'),
                 ('close-fixed-after-check', 'Close as fixed, after the check'), ('keep-stale', 'Keep as stale'),
                 ('rehome', 'Rehome under'), ('recheck', 'Recheck with'), ('park', 'Park it'))
STALE_EVIDENCE = ('commit', 'file', 'entry', 'work', 'still', 'log')
# what being affected by one of these register entries means for an entry's numbers: the note its row and card carry
STALE_AFFECTED_NOTES = {'REGISTER-STALE-COUNT-UNDATED-NOTES-76':
                        'its age may be overstated'}
STALE_RUN_STATES = ('requested', 'done')
STALE_SCOPES = ('unassessed', 'all-stale', 'ticked')
NEBULA_ID = re.compile(r'^NEB-[A-Za-z0-9][A-Za-z0-9-]{0,38}$')
NOTE_REF = re.compile(r'^MN-\d{8}-\d{3,6}$')
STALE_DRAFT_KINDS = ('comment', 'request')
STALE_PRIORITIES = ('P0', 'P1', 'P2', 'P3')


def _stext(v, most=8000):
    return v.strip()[:most] if isinstance(v, str) else ''


def _sline(v, most=300):
    return ' '.join(v.split())[:most] if isinstance(v, str) else ''


def _sscore(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100


def _sint(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def action_draft(action, reason=''):
    """The note an action kind ({kind, target, check, area}) stands for, in the tracker's own tags: merge-with is Same
    as and the entry, close-outdated Closed, close-fixed-after-check Fixed and Check in play with the check,
    keep-stale Stale, rehome a request naming the item (Wrong area when an area is named), recheck Check in play with
    the check, park Park. REASON is the text (a status tag needs one)."""
    kind, target, check = action.get('kind'), _sline(action.get('target'), 120), _sline(action.get('check'))
    reason = _stext(reason)

    def said(head, why=''):
        """HEAD, then WHY after a colon, as one sentence."""
        line = head.strip().rstrip('.') + (': ' + why.strip().rstrip('.') if why.strip() else '')
        return line + '.' if line else ''
    out = {'kind': 'comment', 'tags': [], 'same_as': None, 'related_to': [], 'area': None, 'priority': None, 'text': reason}
    if kind == 'merge-with':
        out.update({'tags': ['same-as'], 'same_as': target if ITEM_ID.match(target) else None,
                    'text': said('The same fault as ' + target, reason)})
    elif kind == 'close-outdated':
        out.update({'tags': ['closed'], 'text': said('Outdated', reason or 'the system it describes was replaced')})
    elif kind == 'close-fixed-after-check':
        out.update({'tags': ['fixed', 'check-in-play'],
                    'text': said('Very probably fixed', reason) + (' ' + said('The check', check) if check else '')})
    elif kind == 'keep-stale':
        out.update({'tags': ['stale'], 'text': said('Kept as stale', reason)})
    elif kind == 'rehome':
        area = action.get('area') if isinstance(action.get('area'), str) and AREA_KEY.match(action['area']) else None
        out.update({'kind': 'request', 'tags': ['wrong-area'] if area else [], 'area': area,
                    'text': said(('Rehome under ' + target if ITEM_ID.match(target) else 'Rehome under the work: ' + target)
                                 if target else 'Rehome it', reason)})
    elif kind == 'recheck':
        out.update({'tags': ['check-in-play'], 'text': said('Recheck with ' + check if check else 'Recheck it', reason)})
    elif kind == 'park':
        out.update({'tags': ['park'], 'text': said('Parked', reason)})
    return out


def stale_draft(d, tag_ids, problems, where):
    """A note draft of an assessment (its recommend, or an alternative) as the page shows it, or None: the kind (comment
    or request), the tags the tracker has (any other is taken out and said in PROBLEMS), the entry it is the same as or
    related to, the area, the priority, the text, and an alternative's reason. A draft given as an action kind is made
    into the note it stands for (action_draft), its action kept beside it."""
    if not isinstance(d, dict):
        problems.append('%s is not a note draft: left out' % where)
        return None
    action = None
    if d.get('kind') in dict(STALE_ACTIONS):
        action = {'kind': d['kind'], 'target': _sline(d.get('target'), 120) or None, 'check': _sline(d.get('check')) or None}
        made = action_draft(dict(action, area=d.get('area')), d.get('text') or d.get('reason') or '')
        d = dict(made, reason=d.get('reason'))
    kind = d.get('kind')
    if kind not in STALE_DRAFT_KINDS:
        problems.append('%s: the note kind %r is not one of comment, request; taken as a comment' % (where, kind))
        kind = 'comment'
    tags = []
    for t in d.get('tags') or []:
        if not isinstance(t, str) or t in tags:
            continue
        if tag_ids is not None and t not in tag_ids:
            problems.append('%s: the tag %r is not one of the tracker\'s tags: taken out' % (where, t))
            continue
        tags.append(t)
    same_as = d.get('same_as') if isinstance(d.get('same_as'), str) and ITEM_ID.match(d['same_as']) else None
    related = [x for x in (d.get('related_to') or []) if isinstance(x, str) and ITEM_ID.match(x)][:20]
    out = {'kind': kind, 'tags': tags, 'same_as': same_as, 'related_to': list(dict.fromkeys(related)),
           'area': d.get('area') if isinstance(d.get('area'), str) and AREA_KEY.match(d['area']) else None,
           'priority': d.get('priority') if d.get('priority') in STALE_PRIORITIES else None, 'text': _stext(d.get('text'))}
    if 'same-as' in tags and not same_as:
        problems.append('%s: Same as without the entry it is the same as' % where)
    if d.get('reason') is not None:
        out['reason'] = _sline(d.get('reason'))
    if action:
        out['action'] = action
    return out


LINEAGE_KINDS = ('filed', 'seen', 'linked', 'homed', 'merged', 'fixed', 'reopened')
LINEAGE_MAX = 300
SHA = re.compile(r'^[0-9a-f]{7,40}$')
MERGE_WORDS = ('merged', 'merged-into', 'merged-from', 'same-as', 'duplicate', 'duplicate-of')


IN_LINE = ('present', 'vanished', 'outside')


def in_line(x, problems=None):
    """Whether a name of the evidence (a file, an identifier, a commit) is in the line's code: 'present' (there at the
    line head), 'vanished' (the line held it and removed it), 'outside' (the line's history never held it: a reference
    source, a tool of another place, a branch never merged), or None when not said. Only 'vanished' is code that went;
    an outside name is never a commit of this code, never linked as one."""
    v = x.get('in_line')
    if v is None or v in IN_LINE:
        return v
    if problems is not None:
        problems.append('in_line %r is not one of %s: not said' % (v, ', '.join(IN_LINE)))
    return None


def stamp_at(stamp):
    """The sortable UTC part of a stamp or a time as "2026-12-24 00:37" (a full stamp's UTC half, "... / 2026-12-24
    00:37 UTC"; an ISO time, "2026-12-24T00:37:00Z"), a date alone as itself, else the text."""
    if not isinstance(stamp, str):
        return ''
    m = re.search(r'(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::\d{2})?)?', stamp.rsplit('/', 1)[-1])
    return m.group(1) + (' ' + m.group(2) if m.group(2) else '') if m else stamp.strip()[:40]


def stale_lineage(given, problems):
    """An assessment's lineage as the card's strip shows it, or None: how it was filed and as what ({id, kind, area,
    title, version, role, stamp}), and one timeline of its events oldest first (filed, seen, linked, homed, merged,
    fixed, reopened), each with its stamp, version and what it names (an entry, a commit and its gate and the builds that
    carried it, a reopening's window), and how many of each kind."""
    if given is None:
        return None
    if not isinstance(given, dict):
        problems.append('the lineage is not an object: left out')
        return None
    f = given.get('filed') if isinstance(given.get('filed'), dict) else {}
    filed = {'id': f.get('id') if isinstance(f.get('id'), str) and ITEM_ID.match(f['id']) else None,
             'kind': _sline(f.get('kind'), 40) or None, 'area': _sline(f.get('area'), 80) or None,
             'title': _sline(f.get('title'), 300) or None, 'version': _sline(f.get('version'), 40) or None,
             'role': _sline(f.get('role'), 80) or None, 'stamp': _sline(f.get('stamp'), 80) or None}
    events = []

    def event(kind, x, **more):
        e = {'kind': kind, 'stamp': _sline(x.get('stamp'), 80) or None, 'version': _sline(x.get('version'), 40) or None}
        e.update({k: v for k, v in more.items() if v not in (None, '', [])})
        e['at'] = stamp_at(e['stamp'])
        events.append(e)

    def listed(key):
        v = given.get(key)
        if v is None:
            return []
        if not isinstance(v, list):
            problems.append('the lineage\'s %s is not a list: left out' % key)
            return []
        out = [x for x in v[:LINEAGE_MAX] if isinstance(x, dict)]
        if len(out) < len(v[:LINEAGE_MAX]):
            problems.append('a part of the lineage\'s %s that is not an object: left out' % key)
        return out

    def entry_of(x, key='entry'):
        v = x.get(key)
        return v if isinstance(v, str) and ITEM_ID.match(v) else None
    if filed['stamp'] or filed['version']:
        event('filed', filed, entry=filed['id'], note=filed['title'])
    for x in listed('sightings'):
        event('seen', x, note=_sline(x.get('note'), 300))
    for x in listed('links'):
        rel = _sline(x.get('relation'), 120)
        event('merged' if rel.lower() in MERGE_WORDS else 'linked', x, entry=entry_of(x), note=rel)
    for x in listed('merges'):
        event('merged', x, entry=entry_of(x), note=_sline(x.get('note'), 300))
    for x in listed('homes'):
        event('homed', x, entry=entry_of(x, 'item') or entry_of(x), note=_sline(x.get('note'), 300))
    for x in listed('fixes'):
        commit = x.get('commit') if isinstance(x.get('commit'), str) and SHA.match(x['commit']) else None
        gate = x.get('gate') if isinstance(x.get('gate'), int) and not isinstance(x.get('gate'), bool) else None
        shipped = [_sline(s, 40) for s in x.get('shipped_in') or [] if isinstance(s, str)][:40] \
            if isinstance(x.get('shipped_in'), list) else []
        event('fixed', x, commit=commit, gate=gate, shipped_in=shipped, note=_sline(x.get('note'), 300), in_line=in_line(x, problems))
    for x in listed('reopens'):
        event('reopened', x, window=_sline(x.get('window'), 300), note=_sline(x.get('note'), 300))
    order = sorted(range(len(events)), key=lambda i: (0, events[i]['at'], i) if events[i]['at'] else (1, '', i))
    events = [events[i] for i in order][:LINEAGE_MAX]
    return {'filed': filed, 'timeline': events, 'counts': {k: sum(1 for e in events if e['kind'] == k) for k in LINEAGE_KINDS}}


def _sdict(v):
    return v if isinstance(v, dict) else {}


def _slist(v, most=LINEAGE_MAX):
    return v[:most] if isinstance(v, list) else []


def _sid(v):
    return v if isinstance(v, str) and ITEM_ID.match(v) else None


def _ssha(v):
    return v if isinstance(v, str) and SHA.match(v) else None


def _scount(v):
    """A count given as a number or as the list it counts, else None."""
    return len(v) if isinstance(v, list) else _sint(v)


def _snames(v, most=200):
    """The names of a list (strings, or objects naming one by id, entry, item, name, ref, file or version), else []."""
    out = []
    for x in _slist(v, most):
        if isinstance(x, dict):
            x = next((x[k] for k in ('id', 'entry', 'item', 'name', 'ref', 'file', 'version') if isinstance(x.get(k), str)), None)
        if isinstance(x, (str, int)) and not isinstance(x, bool) and _sline(str(x), 300):
            out.append(_sline(str(x), 300))
    return out


def _sflat(v, most=600):
    """A value as one plain line: a text, the items of a list, or an object's fields as "key: value"."""
    if isinstance(v, dict):
        return _sline('; '.join('%s: %s' % (k, _sflat(x, most)) for k, x in v.items() if _sflat(x, most)), most)
    if isinstance(v, list):
        return _sline(', '.join(_sflat(x, most) for x in v if _sflat(x, most)), most)
    if isinstance(v, bool) or v is None:
        return ''
    return _sline(str(v), most)


def stale_kinds(given):
    """How many finals, release candidates and dev snapshots, or None: {finals, release_candidates, dev_snapshots}."""
    if not isinstance(given, dict):
        return None
    return {k: _scount(given.get(k)) for k in ('finals', 'release_candidates', 'dev_snapshots')}


def stale_history(given):
    """A nebula's history as its card's block shows it, or None: how long it has lingered (since its first member was
    noticed: when, in which version, the days, and the finals, release candidates and dev snapshots since), its
    sightings (in total, per version, the last one), every fix attempt (its member, commit, version, when, the stage it
    shipped in, and whether a member came back after it, in which version when it says), the releases it spans (from,
    to, how many of each kind, the finals by name) and the activity on it (a count of commits, from, to)."""
    if not isinstance(given, dict):
        return None
    age, seen, rel, act = (_sdict(given.get(k)) for k in ('age', 'sightings', 'releases', 'activity'))
    fixes = []
    for x in _slist(given.get('fixes')):
        if not isinstance(x, dict):
            continue
        back = x.get('came_back')
        fixes.append({'entry': _sid(x.get('member')) or _sid(x.get('entry')), 'commit': _ssha(x.get('commit')),
                      'version': _sline(x.get('version'), 40) or None, 'stamp': _sline(x.get('when'), 80) or None,
                      'at': stamp_at(x.get('when')), 'stage': _sline(x.get('stage'), 40) or None,
                      'came_back': back is True or bool(isinstance(back, str) and back.strip()),
                      'came_back_in': (_sline(back, 40) or None) if isinstance(back, str) else None, 'in_line': in_line(x)})
    fixes.sort(key=lambda e: (0, e['at']) if e['at'] else (1, ''))
    per = _sdict(seen.get('per_version'))
    releases = None
    if rel:
        releases = dict(stale_kinds(rel), **{'from': _sline(rel.get('from'), 40) or None, 'to': _sline(rel.get('to'), 40) or None,
                                             'finals_list': _snames(rel.get('finals_list'), 100)})
    activity = {'commits': _scount(act.get('commits')), 'from': _sflat(act.get('from'), 80) or None,
                'to': _sflat(act.get('to'), 80) or None} if act else None
    return {'first_filed': _sline(age.get('first_noticed'), 80) or None, 'first_version': _sline(age.get('first_version'), 40) or None,
            'age_days': _sint(age.get('days')), 'since_first': stale_kinds(age.get('since_first')),
            'sightings': _scount(seen.get('total')),
            'per_version': {str(k)[:40]: v for k, v in list(per.items())[:LINEAGE_MAX] if _sint(v) is not None},
            'last_seen': _sline(seen.get('last'), 80) or None, 'last_version': _sline(seen.get('last_version'), 40) or None,
            'fixes': fixes, 'releases': releases, 'activity': activity}


def stale_signals(given):
    """The signals of an entry as its card and its row show them (the public file's "signals"): its last look (when, in
    which version, what it was), the days since, the finals, release candidates and dev snapshots since (from, to; each
    apart, never summed), the finals the register has without a look at it, what it is affected by (register ids), the
    code it names (there, removed, never in this code's history: each a count and the names), the commits since the
    look, and the work over it where the file gives it (its public lines and their state, never a planning id)."""
    s = _sdict(given)
    last, code = _sdict(s.get('last_look')), _sdict(s.get('code'))
    since = s.get('since_look')

    def names_and_count(v):
        if isinstance(v, list):
            return {'n': len(v), 'names': _snames(v, 60)}
        return {'n': _sint(v), 'names': []} if _sint(v) is not None else None
    return {'last_look': {'date': _sline(last.get('date'), 80) or None, 'version': _sline(last.get('version'), 40) or None,
                          'what': _sflat(last.get('what'), 300) or None} if last else None,
            'days_since_look': _sint(s.get('days_since_look')),
            'since_look': dict(stale_kinds(since), **{'from': _sline(since.get('from'), 40) or None,
                                                      'to': _sline(since.get('to'), 40) or None}) if isinstance(since, dict) else None,
            'register_finals_without_look': _scount(s.get('register_finals_without_look')),
            'affected_by': _snames(s.get('affected_by'), 40),
            'code': {k: names_and_count(code.get(k)) for k in ('existing', 'vanished', 'outside_history')} if code else None,
            'commits_since_look': _scount(s.get('commits_since_look')), 'work': stale_work(s.get('work'))}


def stale_work(given):
    """The work an entry belongs to, as [{work: its public line, state}] (from [{work, state}], [line, state] or a
    line); a planning id is never one of them."""
    out = []
    for w in _slist(given, 40):
        line, state = (w.get('work'), w.get('state')) if isinstance(w, dict) else (w[0], w[1] if len(w) > 1 else None) \
            if isinstance(w, list) and w else (w, None)
        line = _sline(line, 300) if isinstance(line, str) else ''
        if line:
            out.append({'work': line, 'state': _sline(state, 40) or None if isinstance(state, str) else None})
    return out


def stale_umbrella(given):
    """A nebula's umbrella as {entry: a register id or None, work: a work item's public line or None, state}, or None."""
    if isinstance(given, str):
        given = {'entry': given} if ITEM_ID.match(given) else {'work': given}
    if not isinstance(given, dict):
        return None
    out = {'entry': _sid(given.get('entry')), 'work': _sline(given.get('work'), 300) or None,
           'state': _sline(given.get('state'), 40) or None}
    return out if out['entry'] or out['work'] else None


def affected_notes(ids):
    """The notes of STALE_AFFECTED_NOTES the entries IDS bring: [{entry, note}]."""
    return [{'entry': i, 'note': STALE_AFFECTED_NOTES[i]} for i in ids if i in STALE_AFFECTED_NOTES]


def stale_line(x):
    """(version, commit) a record of the file names: in its 'line' ({version, commit}, as the stalemate hunter writes
    it), or flat ('version', 'commit'); None for what it does not name."""
    x = _sdict(x)
    ln = _sdict(x.get('line'))
    return (_sline(ln.get('version'), 40) or _sline(x.get('version'), 40) or None,
            _ssha(ln.get('commit')) or _ssha(x.get('commit')))


def stale_decision(d):
    """The maintainer's decision on a proposal: {status, asks, note}, or None while there is none (null, or no
    status)."""
    if isinstance(d, str) and _sline(d):
        return {'status': _sline(d, 80), 'asks': None, 'note': None}
    if not isinstance(d, dict) or not _sline(d.get('status')):
        return None
    return {'status': _sline(d.get('status'), 80), 'asks': _sline(d.get('asks'), 80) or None,
            'note': _sline(d.get('note'), 300) or None, 'at': _sline(d.get('at'), 80) or None}


def stale_proposal(p):
    """A proposal {kind, target, check} as plain lines, or None without its kind."""
    p = _sdict(p)
    if not _sline(p.get('kind')):
        return None
    return {'kind': _sline(p.get('kind'), 60), 'target': _sline(p.get('target'), 300) or None,
            'check': _sline(p.get('check'), 300) or None}


def stale_hunted(e, line=(None, None)):
    """The stalemate-hunted mark of entry E: what the stalemate hunter wrote ("hunted": {at, line {version, commit},
    run, verdict, proposal {kind, target, check}, decision: null or {status, asks, note}}), else the same made from its
    judgment (judged.at, the file's LINE, the verdict, the suggestion; the decision: the maintainer's answer when the
    entry has one); None when it was not judged. 'given': the file wrote the mark itself. It records a look and a
    proposal, never a fix: the page always shows the entry's own status beside it."""
    h, j = e.get('hunted'), e.get('judgment')
    if isinstance(h, dict):
        (version, commit), given = stale_line(h), True
        at, run, verdict, proposal, decision = h.get('at') or h.get('stamp'), h.get('run'), h.get('verdict'), h.get('proposal'), h.get('decision')
    elif isinstance(j, dict):
        (version, commit), given = line, False
        a = e.get('answered')
        at, run, verdict, proposal = _sdict(j.get('judged')).get('at'), None, j.get('verdict'), j.get('suggestion')
        decision = {'status': _sline(a.get('status'), 80) or 'answered'} if isinstance(a, dict) else None
    else:
        return None
    return {'at': _sline(at, 80) or None, 'version': version, 'commit': commit, 'run': _sline(run, 80) or None,
            'verdict': _sline(verdict, 60) or None, 'proposal': stale_proposal(proposal),
            'decision': stale_decision(decision), 'given': given}


# what was done on a proposal of the stalemate hunter ("applied"[].what): its id and the History tab's words
STALE_APPLIED = (('merged', 'merged into'), ('parked', 'parked'), ('check-added', 'a check step added'),
                 ('check-passed-closed', 'check passed, closed'), ('check-failed-kept', 'check failed, kept open'),
                 ('rehomed', 'rehomed under'), ('linked', 'linked with'), ('closed-outdated', 'closed as outdated'),
                 ('kept-stale', 'kept as stale'))


def stale_applied(given):
    """The actions taken on the hunter's proposals ("applied": [{at, version, entry, what, target, ticket, commit,
    decision {status, asks, note}, proposal {kind, target, check}, note}], appended when a plan row is carried out),
    newest first; a row without its entry is left out. A WHAT of none of STALE_APPLIED is kept as written."""
    out = []
    for x in _slist(given, 5000):
        if not isinstance(x, dict) or not _sid(x.get('entry')):
            continue
        version, commit = stale_line(x)
        t = x.get('ticket')
        ticket = '; '.join(_sline(y, 300) for y in t if _sline(y)) if isinstance(t, list) else _sline(t, 600)
        at = x.get('at') or x.get('stamp')
        out.append({'at': _sline(at, 80) or None, 'epoch': utc_epoch(at), 'version': version, 'commit': commit,
                    'entry': x['entry'], 'what': _sline(x.get('what'), 60) or None, 'target': _sline(x.get('target'), 300) or None,
                    'ticket': ticket or None, 'decision': stale_decision(x.get('decision')),
                    'proposal': stale_proposal(x.get('proposal')), 'note': _sline(x.get('note'), 600) or None})
    out.sort(key=lambda r: -(r['epoch'] or 0))
    return out


def public_lineage(eid, e, given):
    """The public file's lineage of entry EID (E: its entry) in the form stale_lineage reads: filed (the version and
    date, with the entry's own title and area), every sighting (its kind as the note), every fix (its stage as the
    note) and every reopening (a version, or {date, version, window})."""
    if not isinstance(given, dict):
        return given
    f = _sdict(given.get('filed'))
    reopens = []
    for x in _slist(given.get('reopenings')):
        if isinstance(x, str):
            reopens.append({'version': x})
        elif isinstance(x, dict):
            reopens.append({'stamp': x.get('date') or x.get('when') or x.get('at'), 'version': x.get('version'),
                            'window': x.get('window') if isinstance(x.get('window'), str) else _sflat(x.get('window')),
                            'note': x.get('note') or x.get('kind')})
    return {'filed': {'id': eid, 'area': e.get('area'), 'title': e.get('title'), 'version': f.get('version'),
                      'stamp': f.get('date')},
            'sightings': [{'stamp': x.get('date'), 'version': x.get('version'), 'note': x.get('kind')}
                          for x in _slist(given.get('sightings')) if isinstance(x, dict)],
            'fixes': [{'commit': x.get('commit'), 'version': x.get('version'), 'stamp': x.get('when'), 'note': x.get('stage'),
                       'in_line': x.get('in_line')} for x in _slist(given.get('fixes')) if isinstance(x, dict)],
            'reopens': reopens}


def stale_gone(given):
    """The four answers on code that went (when, why, where, how), each one plain line, or None."""
    if not isinstance(given, dict):
        return None
    out = {k: _sflat(given.get(k)) or None for k in ('when', 'why', 'where', 'how')}
    return out if any(out.values()) else None


def stale_entry(eid, x, tag_ids):
    """(the row of one assessment, or None, the reason it is left out)."""
    if not isinstance(eid, str) or not ITEM_ID.match(eid):
        return None, 'id %r: capital letters, digits and - only' % (eid,)
    if not isinstance(x, dict):
        return None, '%s: not an object' % eid
    s = x.get('scores')
    if not isinstance(s, dict) or not all(_sscore(s.get(k)) for k, _, _ in STALE_SCORES):
        return None, '%s: the four scores (stale, outdated, likely_fixed, bigger_picture, each 0 to 100) are needed' % eid
    verdicts = {v[0]: v for v in STALE_VERDICTS}
    if x.get('verdict') not in verdicts:
        return None, '%s: verdict %r is not one of %s' % (eid, x.get('verdict'), ', '.join(verdicts))
    a = x.get('action')
    if not isinstance(a, dict) or a.get('kind') not in dict(STALE_ACTIONS):
        return None, '%s: action.kind is one of %s' % (eid, ', '.join(dict(STALE_ACTIONS)))
    action = {'kind': a['kind'], 'target': _sline(a.get('target'), 120) or None, 'check': _sline(a.get('check')) or None}
    if action['kind'] in ('merge-with', 'rehome') and not action['target']:
        return None, '%s: %s names its target' % (eid, action['kind'])
    reasoning = _stext(x.get('reasoning'))
    if not reasoning:
        return None, '%s: the reasoning is needed' % eid
    assessed = _sline(x.get('assessed'), 80)
    if not assessed:
        return None, '%s: the stamp it was assessed at (assessed) is needed' % eid
    problems = []
    scores = {k: int(round(s[k])) for k, _, _ in STALE_SCORES}
    lead_key = verdicts[x['verdict']][4] or max((k for k, _, _ in STALE_SCORES), key=lambda k: scores[k])
    if isinstance(x.get('recommend'), dict):
        recommend = stale_draft(x['recommend'], tag_ids, problems, 'the recommended note')
    else:
        recommend = stale_draft(dict(action, reason=None, text=reasoning), tag_ids, problems, 'the recommended note')
        recommend.pop('action', None)
    alts = x.get('alternatives') if isinstance(x.get('alternatives'), list) else []
    if len(alts) > 2:
        problems.append('%d alternatives: the first two are shown' % len(alts))
    alternatives = [d for d in (stale_draft(alt, tag_ids, problems, 'alternative %d' % (i + 1))
                                for i, alt in enumerate(alts[:2])) if d is not None]
    evidence = []
    for e in (x.get('evidence') if isinstance(x.get('evidence'), list) else [])[:40]:
        if isinstance(e, dict) and e.get('kind') in STALE_EVIDENCE and _sline(e.get('ref')):
            evidence.append({'kind': e['kind'], 'ref': _sline(e.get('ref'), 300), 'note': _sline(e.get('note'), 600),
                             'state': _sline(e.get('state'), 60) or None, 'in_line': in_line(e, problems)})
        else:
            problems.append('a piece of evidence that is not {kind (%s), ref, note}: left out' % ', '.join(STALE_EVIDENCE))
    links = []
    for li in (x.get('links') if isinstance(x.get('links'), list) else [])[:20]:
        if isinstance(li, dict) and isinstance(li.get('entry'), str) and ITEM_ID.match(li['entry']) and li['entry'] != eid:
            links.append({'entry': li['entry'], 'relation': _sline(li.get('relation'), 200), 'reason': _sline(li.get('reason'), 600)})
        else:
            problems.append('a link that is not {entry (another id), relation, reason}: left out')
    lineage = stale_lineage(x.get('lineage'), problems)
    return {'id': eid, 'scores': scores, 'lead': [lead_key, scores[lead_key]], 'verdict': x['verdict'], 'action': action,
            'recommend': recommend, 'alternatives': alternatives, 'reasoning': reasoning, 'evidence': evidence,
            'links': links, 'lineage': lineage, 'assessed': assessed, 'nebula': None, 'problems': problems}, None


def stale_nebula(nid, x):
    """(the row of one nebula, or None, the reason it is left out): at least two members."""
    if not isinstance(nid, str) or not NEBULA_ID.match(nid):
        return None, 'nebula %r: NEB- and letters, digits or -' % (nid,)
    if not isinstance(x, dict):
        return None, '%s: not an object' % nid
    members = [m for m in (x.get('members') or []) if isinstance(m, str) and ITEM_ID.match(m)] \
        if isinstance(x.get('members'), list) else []
    members = list(dict.fromkeys(members))
    if len(members) < 2:
        return None, '%s: a nebula has two members or more' % nid
    umbrella = stale_umbrella(x.get('umbrella'))
    p = x.get('proposed_item')
    proposed = {'title': _sline(p.get('title'), 200), 'public': _sline(p.get('public'), 300)} \
        if isinstance(p, dict) and _sline(p.get('title')) else {'title': _sline(p, 200), 'public': ''} if _sline(p) else None
    title = _sline(x.get('title'), 200)
    if not title:
        return None, '%s: its title is needed' % nid
    s = x.get('scores') if isinstance(x.get('scores'), dict) else {}
    return {'id': nid, 'title': title, 'members': members, 'umbrella': umbrella, 'proposed_item': proposed,
            'rationale': stale_rationale(x.get('rationale')),
            'scores': {k: int(round(s[k])) for k, _, _ in STALE_SCORES if _sscore(s.get(k))},
            'history': stale_history(x.get('history'))}, None


def stale_rationale(v):
    """A rationale given as its sentences (a list) or as a text, as one text."""
    if isinstance(v, list):
        return _stext(' '.join(_sline(x, 2000) for x in v if isinstance(x, str)))
    return _stext(v)


def stale_public_entry(eid, e, line=(None, None)):
    """One entry of the public file: (its assessment in the form stale_entry reads, or None when there is nothing to
    answer: no judgment, or the maintainer answered it already; what its row keeps either way: title, area, group, his
    answer's status, the signals, the lineage with what went, "affected by", who judged it, the merge it suggests, its
    stalemate-hunted mark (stale_hunted; LINE: the file's version and commit))."""
    problems = []
    signals = stale_signals(e.get('signals'))
    lineage = stale_lineage(public_lineage(eid, e, e.get('lineage')), problems)
    gone = stale_gone(_sdict(e.get('lineage')).get('gone'))
    answered = e.get('answered')
    j = e.get('judgment')
    keep = {'id': eid, 'title': _sline(e.get('title')) or None, 'area': _sline(e.get('area'), 80) or None,
            'group': _sline(e.get('group'), 80) or None,
            'answered': {'status': _sline(answered.get('status'), 80) or None} if isinstance(answered, dict) else None,
            'signals': signals, 'lineage': lineage, 'gone': gone, 'affected_by': signals['affected_by'],
            'affected_notes': affected_notes(signals['affected_by']),
            'work': stale_work(j.get('work')) if isinstance(j, dict) else [],
            'hunted': stale_hunted(e, line),
            'judged_by': None, 'judged_at': None, 'merge': None, 'lineage_problems': problems}
    if isinstance(j, dict):
        keep.update(judged_by=_sline(_sdict(j.get('judged')).get('by'), 80) or None,
                    judged_at=_sline(_sdict(j.get('judged')).get('at'), 80) or None)
    if not isinstance(j, dict) or j.get('verdict') == ANSWERED or keep['answered']:
        if keep['answered'] is None and isinstance(j, dict) and j.get('verdict') == ANSWERED:
            keep['answered'] = {'status': None}
        return None, keep
    s = _sdict(j.get('suggestion'))
    reasoning = stale_rationale(j.get('rationale'))

    def draft(sg, reason=None):
        """A suggestion as a note draft: its tags when it names them (the tracker's own), else its kind."""
        sg = _sdict(sg)
        note = _stext(sg.get('note'))
        tags = sg.get('tags')
        if isinstance(tags, list) and tags:
            d = {'kind': 'request' if sg.get('kind') == 'rehome' else 'comment', 'tags': tags,
                 'text': note or (reasoning if reason is None else reason),
                 'same_as': sg.get('same_as') or (sg.get('target') if 'same-as' in tags else None),
                 'related_to': sg.get('related_to') or ([sg['target']] if 'related-to' in tags and sg.get('target') else []),
                 'area': sg.get('area'), 'priority': sg.get('priority')}
        else:
            d = {'kind': sg.get('kind'), 'target': sg.get('target'), 'check': sg.get('check'), 'area': sg.get('area'),
                 'text': note or (reasoning if reason is None else '')}
        if reason is not None:
            d['reason'] = reason
        return d
    # a file or a commit the line removed, or never held: marked so (signals.code), unless the evidence says itself
    code = signals['code'] or {}
    gone_names = {n: w for k, w in (('vanished', 'vanished'), ('outside_history', 'outside'))
                  for n in ((code.get(k) or {}).get('names') or [])}
    evidence = []
    for x in _slist(j.get('evidence'), 40):
        if isinstance(x, dict) and x.get('in_line') is None and x.get('kind') in ('file', 'commit') and x.get('ref') in gone_names:
            x = dict(x, in_line=gone_names[x['ref']])
        evidence.append(x)
    merge = _sdict(j.get('merge'))
    keep.update(merge={'keeper': _sid(merge.get('keeper')), 'reason': _sline(merge.get('reason'), 600)} if _sid(merge.get('keeper')) else None,
                nebula_given=j.get('nebula') if isinstance(j.get('nebula'), str) else None)
    return {'scores': j.get('scores'), 'verdict': j.get('verdict'),
            'action': {'kind': s.get('kind'), 'target': s.get('target'), 'check': s.get('check')}, 'recommend': draft(s),
            'alternatives': [draft(a.get('suggestion'), _sline(a.get('reason'))) for a in _slist(j.get('alternatives')) if isinstance(a, dict)],
            'reasoning': reasoning, 'evidence': evidence, 'links': j.get('links'),
            'assessed': _sdict(j.get('judged')).get('at')}, keep


def stalemate_read(raw, tag_ids=None):
    """The answer of /tracker/stalemate.json from the public file's bytes RAW (stale_public); TAG_IDS: the tags the
    tracker has (a draft's other tags are taken out), None to keep every tag."""
    try:
        doc = json.loads(raw.decode('utf-8-sig'))
    except (ValueError, UnicodeDecodeError) as e:
        return {'ok': False, 'error': 'the stalemate file is not JSON (%s)' % e}
    if not isinstance(doc, dict) or doc.get('schema') != STALE_FORMAT:
        return {'ok': False, 'error': 'the stalemate file is not of the schema %s' % STALE_FORMAT}
    return stale_public(doc, tag_ids)


def stale_public(doc, tag_ids=None):
    """THE ONE PLACE the public file's form (DOC, aw-stalemate-public-1: the header of this module) becomes what the
    page shows: the cards ('entries': every entry with a judgment to answer, as stale_entry makes it, with its signals,
    lineage and what went), the other entries ('others': no judgment, or answered by the maintainer already: their
    signals, lineage and "affected by" for their row), the nebulae, the merges, the run records (newest first), the
    header (generated, rule, counts) and the release record; what does not fit is left out and said in 'errors'."""
    given = doc.get('entries')
    if isinstance(given, list):                           # a list of rows with their id, as well as a map by id
        given = {r.get('id'): r for r in given if isinstance(r, dict)}
    if not isinstance(given, dict):
        return {'ok': False, 'error': 'the stalemate file holds no entries'}
    merges = []
    for m in _slist(doc.get('merges'), 2000):
        if isinstance(m, dict) and _sid(m.get('entry')) and _sid(m.get('keeper')) and m['entry'] != m['keeper']:
            merges.append({'entry': m['entry'], 'keeper': m['keeper'], 'reason': _sline(m.get('reason'), 600),
                           'alternative': _sflat(m.get('alternative'))})
    merge_of = {m['entry']: m for m in merges}
    rows, others, errors = {}, {}, []
    g, rule, counts, rel = (_sdict(doc.get(k)) for k in ('generated', 'rule', 'counts', 'releases'))
    line = stale_line(g)
    for eid, e in given.items():
        if not isinstance(eid, str) or not ITEM_ID.match(eid) or not isinstance(e, dict):
            errors.append('entry %r: an id of capital letters, digits and -, and an object' % (eid,))
            continue
        x, keep = stale_public_entry(eid, e, line)
        if x is None:
            others[eid] = keep
            continue
        row, why = stale_entry(eid, x, tag_ids)
        if row is None:
            errors.append(why)
            others[eid] = keep
            continue
        row['problems'] = keep.pop('lineage_problems') + row['problems']
        row.update(keep)
        if row['merge'] is None and eid in merge_of:
            row['merge'] = {'keeper': merge_of[eid]['keeper'], 'reason': merge_of[eid]['reason']}
        rows[eid] = row
    for k in others.values():
        k.pop('lineage_problems', None)
    nebulae = {}
    for nid, x in (doc.get('nebulae') or {}).items() if isinstance(doc.get('nebulae'), dict) else ():
        neb, why = stale_nebula(nid, x)
        if neb is None:
            errors.append(why)
            continue
        nebulae[nid] = neb
        for m in neb['members']:
            if m in rows and rows[m]['nebula'] is None:
                rows[m]['nebula'] = nid
    for r in rows.values():
        given_neb = r.pop('nebula_given', None)
        if r['nebula'] is None and given_neb in nebulae:
            r['nebula'] = given_neb
    versions = [{'version': _sline(v.get('version'), 40), 'date': _sline(v.get('date'), 40) or None, 'kind': _sline(v.get('kind'), 40) or None,
                 'in_changelog': v.get('in_changelog') is True, 'has_note': v.get('has_note') is True}
                for v in _slist(rel.get('versions'), 2000) if isinstance(v, dict) and _sline(v.get('version'))]
    return {'ok': True, 'schema': STALE_FORMAT,
            'generated': {'by': _sline(g.get('by'), 120) or None, 'at': _sline(g.get('at'), 80) or None,
                          'version': line[0], 'commit': line[1], 'register_commit': _ssha(g.get('register_commit'))},
            'rule': {'stale': _sline(rule.get('stale'), 300) or None, 'window_finals': _sint(rule.get('window_finals')),
                     'newest_final': _sline(rule.get('newest_final'), 40) or None},
            'counts': stale_counts(counts),
            'releases': dict(stale_kinds(rel) or {}, source=_sflat(rel.get('source'), 200) or None, versions=versions,
                             changelog_without_note=_snames(rel.get('changelog_without_note'), 500),
                             note_without_changelog_line=_snames(rel.get('note_without_changelog_line'), 500)) if rel else None,
            'count': len(rows), 'entries': rows, 'others': others, 'nebulae': nebulae, 'merges': merges,
            'runs': stale_run_rows(doc.get('runs')), 'commit_url': None,
            'applied': stale_applied(doc.get('applied')), 'applied_kinds': [list(a) for a in STALE_APPLIED],
            'errors': errors[:ERRORS_SHOWN], 'left_out': len(errors),
            'with_problems': sum(1 for r in rows.values() if r['problems']),
            'verdicts': [list(v) for v in STALE_VERDICTS], 'scores': [list(s) for s in STALE_SCORES],
            'actions': [list(a) for a in STALE_ACTIONS]}


def stale_counts(given):
    """The file's counts: a number each, or an object of numbers (by verdict, by suggestion, affected by an id)."""
    out = {}
    for k, v in list(given.items())[:60]:
        if _sint(v) is not None:
            out[str(k)[:60]] = v
        elif isinstance(v, dict):
            out[str(k)[:60]] = {str(a)[:120]: n for a, n in list(v.items())[:500] if _sint(n) is not None}
    return out


def utc_epoch(text):
    """The UTC seconds of a stamp or time ("... / 2026-12-24 00:37 UTC", "2026-12-24T00:37:00Z", "2026-12-24"), or None."""
    if not isinstance(text, str):
        return None
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?', text.rsplit('/', 1)[-1])
    if not m:
        return None
    try:
        return calendar.timegm(tuple(int(x or 0) for x in m.groups()) + (0, 0, 0))
    except (ValueError, OverflowError):
        return None


def stale_run_rows(given):
    """The run records of the public file ("runs": [{at, version, commit, scope, counts}], a request note's id when it
    names one) as the review shows them, newest first, each a done run: when, on which version and commit, the scope,
    the counts."""
    out = []
    for r in _slist(given, 500):
        if not isinstance(r, dict):
            continue
        req = r.get('request')
        version, commit = stale_line(r)
        out.append({'request': req if isinstance(req, str) and NOTE_REF.match(req) else None, 'state': 'done',
                    'at': _sline(r.get('at'), 80) or None, 'epoch': utc_epoch(r.get('at')),
                    'version': version, 'commit': commit, 'judged': _sline(r.get('judged'), 80) or None,
                    'scope': r.get('scope') if r.get('scope') in STALE_SCOPES else (_sline(r.get('scope'), 60) or None),
                    'counts': stale_counts(_sdict(r.get('counts')))})
    out.sort(key=lambda r: -(r['epoch'] or 0))
    return out


def stale_runs(requests, runs):
    """The runs as the review shows them, newest first, and the one open now: every run request of the maintainer's
    (REQUESTS, from his notes, oldest first: {id, stamp, epoch, scope, ids}) with the run record of the public file
    (RUNS, stale_run_rows) that took it up (the one naming it, else the first one after it), 'requested' while there is
    none; and the records no request of his asked for. 'open' is the newest run still requested, None when none is."""
    runs = sorted(runs, key=lambda r: r.get('epoch') or 0)
    taken, rows = set(), []
    named = {r['request']: i for i, r in enumerate(runs) if r.get('request')}
    for q in requests:
        i = named.get(q['id'])
        if i is None and q.get('epoch') is not None:
            i = next((k for k, r in enumerate(runs) if k not in taken and not r.get('request') and r.get('epoch') is not None
                      and r['epoch'] >= q['epoch']), None)
        row = {'request': q['id'], 'requested': q.get('stamp'), 'epoch': q.get('epoch'), 'scope': q.get('scope'),
               'entries': len(q.get('ids') or []) or None, 'state': 'requested'}
        if i is not None:
            taken.add(i)
            row.update({k: v for k, v in runs[i].items() if v not in (None, {}) and k != 'request'})
            row['scope'] = q.get('scope') or runs[i].get('scope')
        rows.append(row)
    rows += [dict(r) for k, r in enumerate(runs) if k not in taken]
    rows.sort(key=lambda r: -(r.get('epoch') or 0))
    return {'rows': rows[:20], 'open': next((r for r in rows if r['state'] == 'requested'), None)}


def stale_default(folder=None):
    """The stalemate file of a register folder (None: the repository's docs/bugs): its stalemate.json."""
    return (Path(folder).resolve() if folder else br.DATA.parent) / STALE_NAME


class StalemateFile:
    """The stalemate file (the register's stalemate.json, or --stalemate-file FILE), read again whenever its write
    time or size changes; the answer made once per version (JSON, gzip, ETag)."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.kept = (None, None, None)

    @staticmethod
    def _key(path):
        try:
            st = path.stat()
        except OSError:
            return None
        return st.st_mtime_ns, st.st_size

    def present(self):
        """Whether the file is there (the page shows the review only then)."""
        return self._key(self.path) is not None

    def read(self, tag_ids=None):
        """The answer as a dict (stalemate_read); {'ok': False, 'error'} while the file is missing or too big."""
        return self._made(tag_ids)[0]

    def _made(self, tag_ids):
        key = self._key(self.path)
        if key is None:
            doc = {'ok': False, 'error': 'the register has no stalemate file'}
        elif key[1] > STALE_MAX_BYTES:
            doc = {'ok': False, 'error': 'the stalemate file is bigger than %d MB' % (STALE_MAX_BYTES >> 20)}
        else:
            doc = None
        full = (key, tuple(sorted(tag_ids)) if tag_ids is not None else None)
        with self.lock:
            if self.kept[0] != full:
                if doc is None:
                    try:
                        doc = stalemate_read(self.path.read_bytes(), tag_ids)
                    except OSError as e:
                        doc = {'ok': False, 'error': 'the stalemate file cannot be read (%s)' % e.strerror}
                body = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
                etag = '"stalemate-%s"' % hashlib.sha256(body).hexdigest()[:20]
                self.kept = (full, doc, (body, gzip.compress(body, compresslevel=5), etag))
            return self.kept[1], self.kept[2]

    def answer(self, tag_ids=None):
        """(JSON bytes, gzip bytes, ETag) of /tracker/stalemate.json."""
        return self._made(tag_ids)[1]

    def assessment(self, entry_id, tag_ids=None):
        doc = self.read(tag_ids)
        return (doc.get('entries') or {}).get(entry_id) if doc.get('ok') else None

    def nebula(self, nebula_id, tag_ids=None):
        doc = self.read(tag_ids)
        return (doc.get('nebulae') or {}).get(nebula_id) if doc.get('ok') else None

    def runs(self, tag_ids=None):
        """The run records of the file, newest first; none while it cannot be read."""
        doc = self.read(tag_ids)
        return doc.get('runs') or [] if doc.get('ok') else []
