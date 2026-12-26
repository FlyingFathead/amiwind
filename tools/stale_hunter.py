# SPDX-License-Identifier: GPL-3.0-only
"""The stale hunter's public file: docs/bugs/stalemate.json (format aw-stalemate-public-1, described by
docs/bugs/stalemate.schema.json). For every stale register entry (docs/bugs/README.md "Status"): the signals a quick
review reads, the entry's lineage, and the review's judgment with its rationale; the merges, the links and the nebulae
(groups of entries that are one larger problem) with their histories; the runs that made the file.

    python3 tools/stale_hunter.py write --judgments J.json [--signals S.json] [--ref REF] [--register-ref R]
                                        [--version V] [--scope TEXT] [--decisions D.json] [--out FILE]
    python3 tools/stale_hunter.py write [--signals S.json] ...      the computed parts again, the judgments kept
    python3 tools/stale_hunter.py check [--file FILE] [--register-ref R]
    python3 tools/stale_hunter.py nebula-ids [--file FILE] [--register-ref R]   a file written before the ids, in place
    python3 tools/stale_hunter.py applied --entry ID... --what KIND --version V [--target T] [--ticket TEXT]
                                          [--commit SHA] [--note TEXT]      one row of the applied log
    python3 tools/stale_hunter.py applied --fill-commit SHA             the register fold that carries the writes
    python3 tools/stale_hunter.py applied --from-register DIR           the rows the register's own records show
    python3 tools/stale_hunter.py plan [--accepted A.json] [--out FILE]     the ordered plan of tracker writes

NEBULA IDS: a nebula is keyed by its id, NEB- and letters, digits or - (NEBULA_ID; at most 43 characters), the one
form the Dev Tracker's reader, its notes and the schema take. A review names its nebulae as it likes ("lamps");
write puts NEB- before a name that is not an id yet ("NEB-lamps"), in the nebulae and in every judgment that names
one, and check refuses any other key. nebula-ids does the same to a file written before that rule, nothing else.

THE MARK: every judged entry carries "hunted" (stalemate-hunted): when it was judged, the line, the run, the verdict,
the proposal and the maintainer's decision (none until he decides; --decisions, format aw-stalemate-decisions-1). It
says the entry was looked at and what was proposed, nothing more. tools/bug_register.py hunted copies it onto the
register entry, where it counts as a look for the stale rule only. THE APPLIED LOG ("applied") holds what was done in
the trackers from the proposals, one row per write, appended by the applied command after the write. --from-register
DIR reads the rows from the register in DIR (its bugs.json and archive/, as docs/bugs holds them) instead, for every
proposal with a decision, from the records written after the file: a closing as a duplicate of an entry on a
merge-with ('merged', into the entry it names); a closing as fixed on a check proposal whose check passed
('check-passed-closed'); a closing as outdated on a close-outdated ('closed-outdated'); the passing step of a check
(stage confirmed by ..., who CHECK_WHO) on an entry left open ('check-added'); a sighting by CHECK_SIGHTING_WHO on the
version a check ran on, or a return seen at the commit it ran on ('check-failed-kept'). Each row takes its time,
version and target from its record (a record holding only the day gives the day), its decision and proposal from the
mark; a row already in the log is not added again. A closing of another kind, and a write the register keeps no time
for (a link), are said and not added. THE PLAN turns
the agreed proposals into an ordered list of neutral operations for the trackers' own tools: merges (a sighting on the
keeper, or a link when the keeper is fixed, then the duplicate closed), parks (a waiting home with its reason), checks
in batches by the kind of check (nothing is closed before its check passes), and the marks alone for the rest.

WHAT IS COMPUTED (any clone recomputes it, from the register, git history, the release notes and the CHANGELOG):
  signals   tools/stale_signals.py for the stale entries (or --signals, its saved output): the newest look, the days
            and the releases since it, the code it names and whether that code still exists, the commits since
  releases  every version with a line in docs/CHANGELOG.md or a release note (docs/releases/notes), with its date and
            kind; a window of releases is always counted apart: finals, release candidates, dev snapshots
  lineage   per entry, from the register's own rows: filed, sightings, checks, fix steps, reopenings; and when all or
            part of its code is gone, when, why, where and how it went (git: the removing commit, its date, its
            subject, the first release after it, and whether the file was renamed or deleted)
  history   per nebula: age, sightings, fix attempts (and whether the fault came back after each), the releases its
            window spans, and the commits on the line inside that window
WHAT A REVIEW SUPPLIES (--judgments, format aw-stalemate-judgments-1): per entry the verdict, the four scores, the
suggestion in the Dev Tracker's own note tags, at most two alternatives, the rationale, links, a merge with its keeper,
the nebula; the nebulae with title, members, umbrella, rationale and scores; who judged (a role) and when.

check refuses: a shape the schema does not allow (a nebula keyed or named by anything but its id included); an entry,
keeper, link target, nebula member or umbrella that is no register entry; any id in a text that is no register entry (planning items stay private); a merge into an entry that
itself merges, or a loop; an answered entry with anything but the register's own status; a text with a machine detail,
first person wording, an exclamation, or words in double quotes."""
import argparse
import collections
import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import bug_register as br  # noqa: E402
import stale_signals as S  # noqa: E402

FORMAT = 'aw-stalemate-public-1'
JUDGMENTS = 'aw-stalemate-judgments-1'
DECISIONS = 'aw-stalemate-decisions-1'
ACCEPTED = 'aw-stalemate-accepted-1'
PLAN = 'aw-stalemate-plan-1'
APPLIED_WHAT = ('merged', 'parked', 'check-added', 'check-passed-closed', 'check-failed-kept', 'rehomed', 'linked',
                'closed-outdated', 'kept-stale')
DECIDED = ('agreed', 'disagreed', 'changed')
# the proposals carried out by a check, and the roles the checks write in the register: their passing steps as
# CHECK_WHO, their sightings as CHECK_SIGHTING_WHO (read by applied --from-register)
CHECK_PROPOSALS = ('recheck', 'close-fixed-after-check', 'close-outdated')
CHECK_WHO = 'the stale review'
CHECK_SIGHTING_WHO = 'test'
UTC_MINUTE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$')
VERSION_ONLY = re.compile(r'^v\d+\.\d+\.\d+(?:-(?:dev|rc)\d*)?$')
BATCH_SIZE = 50
# the kinds of check a batch holds, in the order they are tried on a check's text: a worker runs one batch at once
CHECK_KINDS = (
    ('test module', re.compile(r'tests/test_\w+\.py|\bRun (?:the )?tests?\b|\bunittest\b|\bself-test\b', re.I)),
    ('build or build log', re.compile(r'\bnext full build\b|\bbuild log\b|\bThe gate\b|\bRead the build\b', re.I)),
    ('macro on the dev image', re.compile(r'\bmacro\b|\.awdbg\b|\bautomated (?:run|session)\b', re.I)),
    ('code read', re.compile(r'^(?:One run of|Read |List the |Compare the |Look for )|'
                             r'\b[\w/.-]+\.(?:c|h|py|json|md|sh|txt)\b(?![^;]*\bin play\b)', re.I)),
    ('session at place rows', re.compile(r'.')),
)
OUT = ROOT / 'docs' / 'bugs' / 'stalemate.json'
SCHEMA = ROOT / 'docs' / 'bugs' / 'stalemate.schema.json'
VERDICTS = ('outdated', 'likely-fixed', 'part-of-bigger', 'still-live', 'needs-a-look', 'answered-by-maintainer')
SUGGESTIONS = ('merge-with', 'close-outdated', 'close-fixed-after-check', 'keep-stale', 'recheck', 'park', 'rehome',
               'link')
UNDATED_NOTES = 'REGISTER-STALE-COUNT-UNDATED-NOTES-76'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December')
CHANGELOG_LINE = re.compile(r'^(?:- \[|## )(v\d+\.\d+\.\d+(?:-(?:dev|rc)\d+)?)(?![\w.-])')
DATE_TEXT = re.compile(r'(\d{1,2}) (%s) (\d{4})' % '|'.join(MONTHS))
NOTE_NAME = re.compile(r'^RELEASE-(v\d+\.\d+\.\d+(?:-[a-z]+\d*)?)\.md$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
# a nebula's id: the same pattern as the Dev Tracker's reader (tools/dev_tracker.py) and its notes
# (tools/tracker_notes.py) and the schema's nebula_id
NEBULA_ID = re.compile(r'^NEB-[A-Za-z0-9][A-Za-z0-9-]{0,38}$')
ID = re.compile(r'(?<![A-Za-z0-9-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-\d{2,3}(?![A-Za-z0-9-])')
COMMIT_IN = re.compile(r'\(([0-9a-f]{7,12})\b')
VERSION_IN = re.compile(r'\bv\d+\.\d+\.\d+(?:-[a-z]+\d*)?')
# the plain-text rules every text of the file keeps (the register's own public-text rules hold more); a rule marked
# True is read outside backticks only, since a game string in backticks is the game's own words
TEXT_RULES = (
    ('a machine detail (a drive or a folder outside the repository)',
     re.compile(r'\b[A-Za-z]:[\\/]|(?<![\w.])/(?:home|mnt|Users|vol|tmp|io|work|j)/\w'), False),
    ('first person wording (say what happens)', re.compile(r"\b(?:I|I'm|I've|I'd)\b|(?i:\b(?:we|we're|we've|our|my)\b)"),
     True),
    ('an exclamation (plain statements only)', re.compile(r'!'), True),
    ('words in double quotes (describe it; a game string goes in backticks)', re.compile(r'"[^"\n]{2,}"|\u201c'), True),
    ('a time with a zone offset (dates and UTC times only)', re.compile(r'\b\d{2}:\d{2} [+-]\d{4}\b'), False),
)
BACKTICKS = re.compile(r'`[^`\n]*`')


def git(*args, root=ROOT):
    p = subprocess.run(['git', '-C', str(root)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.stdout.decode('utf-8', 'replace') if p.returncode == 0 else ''


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')


def minute(at):
    """A UTC time to the minute (YYYY-MM-DDTHH:MMZ); seconds are dropped."""
    m = re.match(r'^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})(?::\d{2})?Z$', str(at or ''))
    if not m:
        raise SystemExit('not a UTC time: %r' % at)
    return m.group(1) + 'Z'


# ------------------------------------------------------------------------------------------------------- releases

def vkey(v):
    """The order of a release name (vX.Y.Z, -devN before -rcN before the final); None for no release name."""
    m = re.match(r'^v(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)(\d*))?$', str(v or ''))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), {'dev': 0, 'rc': 1}.get(m.group(4), 2),
            int(m.group(5) or 0))


def kind_of(v):
    return 'dev' if '-dev' in v else 'rc' if '-rc' in v else 'final'


def release_index(ref, root=ROOT):
    """Every version with a line in docs/CHANGELOG.md (its contents list or a heading) or a release note at REF: its
    date (the CHANGELOG line's, else the note's own date line), its kind, and where it is listed."""
    ch = {}
    for line in git('show', '%s:docs/CHANGELOG.md' % ref, root=root).splitlines():
        m = CHANGELOG_LINE.match(line.strip())
        if m:
            d = DATE_TEXT.search(line.split('](')[0])
            date = '%s-%02d-%02d' % (d.group(3), MONTHS.index(d.group(2)) + 1, int(d.group(1))) if d else None
            if ch.get(m.group(1)) is None:
                ch[m.group(1)] = date
    paths = [p for p in S.tree_paths(root, ref) if p.startswith('docs/releases/notes/')]
    blobs = S.Blobs(root)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            rel = S.load_releases(blobs, ref, paths, Path(tmp))
    finally:
        blobs.close()
    notes = {v: d for v, d in (rel.get('dates') or {}).items()}
    rows = []
    for v in set(ch) | set(notes):
        if vkey(v) is None:
            continue
        d = ch.get(v) or notes.get(v)
        rows.append({'version': v, 'date': d, 'kind': kind_of(v), 'in_changelog': v in ch, 'has_note': v in notes})
    rows.sort(key=lambda r: vkey(r['version']))
    return {'source': 'every version with a line in docs/CHANGELOG.md or a release note in docs/releases/notes; the '
                      'date from the CHANGELOG line, else from the note',
            'finals': sum(1 for r in rows if r['kind'] == 'final'),
            'release_candidates': sum(1 for r in rows if r['kind'] == 'rc'),
            'dev_snapshots': sum(1 for r in rows if r['kind'] == 'dev'),
            'versions': rows,
            'changelog_without_note': sorted((v for v in ch if v not in notes), key=vkey),
            'note_without_changelog_line': sorted((v for v in notes if v not in ch), key=vkey)}


def window(index, v_from=None, d_from=None, v_to=None, d_to=None, after=False):
    """The releases from V_FROM (left out when AFTER) to V_TO by version order; an end given by a date only is the
    first release after (AFTER) or on D_FROM, the last on or before D_TO. Counted apart by kind."""
    rows = index['versions']
    lo, hi = vkey(v_from), vkey(v_to)
    if lo is None and d_from and DATE.match(str(d_from)):
        on = [vkey(r['version']) for r in rows if r['date'] and (r['date'] > d_from if after else r['date'] >= d_from)]
        lo, after = (min(on) if on else (10 ** 6,)), False
    if hi is None and d_to and DATE.match(str(d_to)):
        on = [vkey(r['version']) for r in rows if r['date'] and r['date'] <= d_to]
        hi = max(on) if on else None
    sel = [r for r in rows if (lo is None or (vkey(r['version']) > lo if after else vkey(r['version']) >= lo))
           and (hi is None or vkey(r['version']) <= hi)]
    by = collections.defaultdict(list)
    for r in sel:
        by[r['kind']].append(r['version'])
    return {'finals': len(by['final']), 'release_candidates': len(by['rc']), 'dev_snapshots': len(by['dev']),
            'from': sel[0]['version'] if sel else None, 'to': sel[-1]['version'] if sel else None,
            'finals_list': by['final'], 'undated_finals': [r['version'] for r in sel if r['kind'] == 'final'
                                                           and not r['date']]}


def window_text(w):
    def n(k, one):
        return '%d %s%s' % (w[k], one, '' if w[k] == 1 else 's')
    return '%s, %s and %s' % (n('finals', 'final'), n('release_candidates', 'release candidate'),
                              n('dev_snapshots', 'dev snapshot'))


# -------------------------------------------------------------------------------------------------------- lineage

def steps(b):
    out = []
    for s in b.get('closure') or []:
        if not isinstance(s, dict):
            continue
        txt = '%s %s' % (s.get('where') or '', s.get('how') or '')
        c, v = COMMIT_IN.search(txt), VERSION_IN.search(s.get('where') or '')
        out.append({'stage': s.get('stage'), 'when': str(s.get('when') or '')[:10] or None,
                    'commit': c.group(1) if c else None, 'version': v.group(0) if v else None})
    return out


def lineage(b):
    """The entry's own story from the register's rows (no text beyond the register's public fields)."""
    looks = br.looks(b)
    seen = [{'date': str(x.get('at') or '')[:10] or None, 'version': x.get('version'), 'kind': x.get('kind')}
            for x in looks if x.get('seen') is True]
    checks = [{'date': str(x.get('at') or '')[:10] or None, 'version': x.get('version'), 'kind': x.get('kind')}
              for x in looks if x.get('seen') is not True]
    fixes = [s for s in steps(b) if s['stage'] in ('fixed in source', 'shipped')]
    if b.get('fix_commit') and not any(s['commit'] and str(b['fix_commit']).startswith(s['commit']) for s in fixes):
        fixes.append({'stage': 'fix commit recorded', 'when': None, 'commit': str(b['fix_commit'])[:12],
                      'version': b.get('fixed_in')})
    for c in b.get('closed_history') or []:
        if isinstance(c, dict):
            fixes.append({'stage': 'closed before', 'when': str(c.get('at') or '')[:10] or None,
                          'commit': c.get('commit'), 'version': c.get('version')})
    reopen = [{'date': str(r.get('at') or '')[:10] or None, 'version': r.get('version')}
              for r in b.get('reopenings') or [] if isinstance(r, dict)]
    f = b.get('filed') or {}
    found = str(b.get('found_date') or '')[:10]
    return {'filed': {'version': f.get('version') or b.get('found_in'), 'date': found if DATE.match(found) else None},
            'sightings': seen, 'checks': checks, 'fixes': fixes, 'reopenings': reopen, 'gone': None}


class Git:
    """The git questions of the code-gone stories, each asked once."""

    def __init__(self, root, ref):
        self.root, self.ref, self._at, self._tree = root, ref, {}, {}

    def at(self, date):
        if date not in self._at:
            self._at[date] = git('rev-list', '-1', '--before=%sT23:59:59' % date, self.ref, root=self.root).strip() or None
        return self._at[date]

    def tree(self, c):
        if c not in self._tree:
            self._tree[c] = [p for p in git('ls-tree', '-r', '--name-only', c, root=self.root).split('\n') if p]
        return self._tree[c]

    def about(self, sha, index):
        out = git('show', '-s', '--format=%h%x09%cs%x09%s', sha, root=self.root).strip().split('\t', 2)
        if len(out) < 3:
            return None
        after = next((r for r in index['versions'] if r['date'] and r['date'] >= out[1]), None)
        return {'commit': out[0], 'date': out[1], 'subject': out[2][:160],
                'first_release_after': after['version'] if after else None}


def gone_story(e, g, index):
    """When, why, where and how the code an entry names went (only names this history held: exists is False)."""
    date = (e['age']['last_look'] or {}).get('date') or (e['age']['first_noticed'] or {}).get('date')
    look = g.at(str(date)[:10]) if date and DATE.match(str(date)[:10]) else None
    names = []
    for kind in ('files', 'functions', 'cvars', 'commands', 'macros'):
        for x in e['code'].get(kind) or []:
            if x.get('exists') is not False:
                continue
            row = {'name': x['name'], 'kind': kind[:-1]}
            if look and kind == 'files':
                base = x['name'].rsplit('/', 1)[-1]
                held = [p for p in g.tree(look) if p.rsplit('/', 1)[-1] == base]
                d = git('log', g.ref, '--diff-filter=D', '--format=%H', '-1', '--', held[0], root=g.root).strip() \
                    if held else ''
                if d:
                    ns = git('show', '-M', '--name-status', '--format=', d, root=g.root)
                    ren = [ln.split('\t') for ln in ns.split('\n') if ln.startswith('R') and '\t%s\t' % held[0] in ln + '\t']
                    row.update(removed=g.about(d, index), where=held[0],
                               how=('renamed to %s' % ren[0][2]) if ren else 'deleted')
            elif look and kind in ('functions', 'cvars'):
                held = [p.split(':', 1)[-1] for p in git('grep', '-l', '-w', '-F', x['name'], look, root=g.root).split('\n')
                        if p and not p.split(':', 1)[-1].startswith('docs/') and not p.endswith('.md')]
                log = git('log', g.ref, '--format=%H', '-S', x['name'], '%s..%s' % (look, g.ref), '--', *held[:20],
                          root=g.root).split() if held else []
                if log:
                    left = sorted(set(held) & set(g.tree(g.ref)))
                    row.update(removed=g.about(log[0], index), where=', '.join(held[:3]),
                               how=('removed from %s, which still exists' % ', '.join(left[:3])) if left
                               else 'went with its file')
            names.append(row)
    return {'look_date': date, 'names': names} if names else None


# -------------------------------------------------------------------------------------------------------- the file

def register_now(b, rel):
    """The entry in the register the file was written against: its state, whether it is still stale, and its newest
    look, so a row the register has moved on from since the review (closed, or looked at again) shows as such."""
    later = br.releases_without_look(b, rel, hunted=False)     # the review's own marks are not a look at the fault
    ls = sorted(br.looks(b), key=lambda x: str(x.get('at') or ''))
    new = ls[-1] if ls else {}
    stale = b.get('state') == 'open' and len(later) >= br.STALE_RELEASES
    return {'state': b.get('state'), 'stale': stale, 'finals_without_look': len(later),
            'newest_look': {'date': str(new.get('at') or '')[:10] or None, 'version': new.get('version'),
                            'what': br.look_word(new) if new else None}}


def entry_row(e, b, index, rel=None):
    a = e['age']
    ll = a['last_look'] or {}
    w = window(index, v_from=ll.get('version'), d_from=ll.get('date'), after=True)
    affected = vkey(ll.get('version')) is None and bool(ll.get('date')) and bool(w['undated_finals'])
    now = register_now(b, rel or br.releases(finals_only=True))
    return {'title': e['title'], 'area': e.get('area'), 'group': e['group'], 'answered': None,
            'register_now': None if now['stale'] else dict(now, moved_on=True),
            'signals': {'last_look': {'date': ll.get('date'), 'version': ll.get('version'), 'what': ll.get('what')},
                        'days_since_look': a.get('days_since_look'),
                        'since_look': {k: w[k] for k in ('finals', 'release_candidates', 'dev_snapshots', 'from',
                                                         'to')},
                        'register_finals_without_look': a.get('releases_since_look'),
                        'affected_by': [UNDATED_NOTES] if affected else [],
                        'code': {'existing': e['code_counts'].get('existing', 0),
                                 'vanished': e['code_counts'].get('vanished', 0),
                                 'outside_history': e['code_counts'].get('outside', 0)},
                        'commits_since_look': (e.get('commits') or {}).get('count', 0),
                        'page_sha256': (e.get('page') or {}).get('sha256')},
            'lineage': lineage(b), 'judgment': None, 'hunted': None}


def proposal_of(j):
    s = (j or {}).get('suggestion') or {}
    return {'kind': s.get('kind') or 'keep-stale', 'target': s.get('target'), 'check': s.get('check')}


def mark(j, old, line, run, decision=None):
    """The stalemate-hunted mark of a judged entry. The mark of an earlier run is kept while its judgment is the same
    (same time, verdict and proposal); a new judgment is a new mark of this run, with no decision until one is given."""
    at, prop = minute(j['judged']['at']), proposal_of(j)
    if old and old.get('at') == at and old.get('verdict') == j['verdict'] and old.get('proposal') == prop:
        m = dict(old)
    else:
        m = {'at': at, 'line': dict(line), 'run': run, 'verdict': j['verdict'], 'proposal': prop, 'decision': None}
    if decision:
        m['decision'] = {'status': decision['status'], 'at': minute(decision['at']), 'note': decision.get('note')}
    return m


def nebula_id(name):
    """The id of the nebula a review names NAME: NAME itself when it is an id already, else NEB-NAME. A name that makes
    no id (empty, longer than 39, or another character than letters, digits and -) is refused."""
    if isinstance(name, str) and NEBULA_ID.match(name):
        return name
    if isinstance(name, str) and NEBULA_ID.match('NEB-' + name):
        return 'NEB-' + name
    raise SystemExit('nebula %r: a nebula is named with letters, digits and -, at most 39 of them' % (name,))


def with_nebula_ids(nebulae, judgments):
    """NEBULAE (name or id -> nebula) keyed by their ids, in their order; every judgment of JUDGMENTS that names a
    nebula names it by its id (changed in place). Two nebulae that make one id are refused."""
    out = {}
    for k, n in (nebulae or {}).items():
        nid = nebula_id(k)
        if nid in out:
            raise SystemExit('nebulae: %s and another one both make the id %s' % (k, nid))
        out[nid] = n
    for j in judgments:
        if isinstance(j, dict) and j.get('nebula') is not None:
            j['nebula'] = nebula_id(j['nebula'])
    return out


def nebula_history(members, rows, index, root, ref):
    lin = [(m, rows[m]['lineage']) for m in members if m in rows]
    dates = sorted(d for _, l in lin for d in [l['filed']['date']] + [s['date'] for s in l['sightings']
                                                                      if s['kind'] == 'noticed'] if d and DATE.match(d))
    first = dates[0] if dates else None
    vers = [v for _, l in lin for v in [l['filed']['version']] + [s['version'] for s in l['sightings']
                                                                  if s['kind'] == 'noticed'] if vkey(v)]
    first_v = min(vers, key=vkey) if vers else None
    seen = [(s['date'], s['version']) for _, l in lin for s in l['sightings']]
    last = max((d for d, _ in seen if d and DATE.match(d)), default=None)
    seen_v = [v for _, v in seen if vkey(v)]
    last_v = max(seen_v, key=vkey) if seen_v else None
    per_v = collections.Counter(v for _, v in seen if v)
    fixes = []
    for m, l in lin:
        for f in l['fixes']:
            back = any(s['date'] and f['when'] and s['date'] > f['when'] for s in l['sightings']) or bool(l['reopenings'])
            fixes.append(dict(f, member=m, came_back=back))
    today = datetime.date.today().isoformat()
    since = window(index, v_from=first_v, d_from=first)
    span = window(index, v_from=first_v, d_from=first, v_to=last_v, d_to=last)
    keep = ('finals', 'release_candidates', 'dev_snapshots', 'from', 'to')
    commits = None
    if first:
        n = git('rev-list', '--count', '--since=%sT00:00:00' % first, '--until=%sT23:59:59' % (last or today), ref,
                root=root).strip()
        commits = int(n) if n.isdigit() else None
    return {'age': {'first_noticed': first, 'first_version': first_v,
                    'days': (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(first)).days
                    if first else None,
                    'since_first': dict({k: since[k] for k in keep}, text=window_text(since))},
            'sightings': {'total': len(seen), 'per_version': dict(sorted(per_v.items(), key=lambda t: vkey(t[0]) or ())),
                          'last': last, 'last_version': last_v},
            'fixes': fixes,
            'releases': dict({k: span[k] for k in keep}, text=window_text(span), finals_list=span['finals_list']),
            'activity': {'commits': commits, 'from': first, 'to': last or today,
                         'what': 'the commits on the line inside the window, from git'}}


def counts(doc):
    rows = doc['entries']
    judged = [r for r in rows.values() if r['judgment']]
    return {'stale': len(rows), 'answered': sum(1 for r in rows.values() if r['answered']),
            'to_judge': sum(1 for r in rows.values() if not r['answered']),
            'judged': sum(1 for r in judged if r['judgment']['verdict'] != 'answered-by-maintainer'),
            'by_verdict': dict(collections.Counter(r['judgment']['verdict'] for r in judged)),
            'by_suggestion': dict(collections.Counter(r['judgment']['suggestion']['kind'] for r in judged
                                                      if r['judgment'].get('suggestion'))),
            'merges': len(doc['merges']), 'links': sum(len(r['judgment'].get('links') or []) for r in judged),
            'nebulae': len(doc['nebulae']),
            'moved_on': dict(collections.Counter(
                'closed' if r['register_now']['state'] != 'open' else 'looked at again'
                for r in rows.values() if r['register_now'])),
            'affected_by': dict(collections.Counter(x for r in rows.values() for x in r['signals']['affected_by'])),
            'hunted': sum(1 for r in rows.values() if r.get('hunted')),
            'decisions': dict(collections.Counter((r['hunted'].get('decision') or {}).get('status') or 'not asked'
                                                  for r in rows.values() if r.get('hunted'))),
            'applied': dict(collections.Counter(a['what'] for a in doc.get('applied') or []))}


def write(args):
    old = json.loads(Path(args.out).read_text(encoding='utf-8')) if Path(args.out).is_file() else None
    if args.judgments:
        J = json.loads(Path(args.judgments).read_text(encoding='utf-8'))
        if J.get('schema') != JUDGMENTS:
            raise SystemExit('judgments: schema %r, want %r' % (J.get('schema'), JUDGMENTS))
    elif old:
        J = {'rows': {i: r['judgment'] for i, r in old['entries'].items() if r.get('judgment')},
             'nebulae': {k: {x: n.get(x) for x in ('title', 'members', 'umbrella', 'proposed_item', 'rationale',
                                                   'scores')} for k, n in old['nebulae'].items()},
             'merges': old.get('merges') or []}
    else:
        raise SystemExit('no judgments: pass --judgments')
    J['nebulae'] = with_nebula_ids(J.get('nebulae'), (J.get('rows') or {}).values())
    reg_ref = args.register_ref or args.ref
    if args.signals:
        sig = json.loads(Path(args.signals).read_text(encoding='utf-8'))
    else:
        sig = S.collect(ROOT, args.ref, reg_ref, args.ref, (), None)
    index = release_index(args.ref)
    blobs = S.Blobs(ROOT)
    try:
        bugs = {b['id']: b for b in S.load_register(blobs, reg_ref, set(S.tree_paths(ROOT, reg_ref)))}
    finally:
        blobs.close()
    g = Git(ROOT, args.ref)
    rel = br.releases(finals_only=True)
    decisions = {}
    if getattr(args, 'decisions', None):
        D = json.loads(Path(args.decisions).read_text(encoding='utf-8'))
        if D.get('schema') != DECISIONS:
            raise SystemExit('decisions: schema %r, want %r' % (D.get('schema'), DECISIONS))
        for d in D.get('decisions') or []:
            if d.get('status') not in DECIDED:
                raise SystemExit('decisions: status %r is not one of %s' % (d.get('status'), ', '.join(DECIDED)))
            for i in d['entries']:
                decisions[i] = d
    head = git('rev-parse', args.ref).strip()
    line = {'version': args.version, 'commit': head[:12]}
    run = utc_now()
    rows = {}
    for i, e in sorted(sig['entries'].items()):
        if i not in bugs:
            raise SystemExit('%s: in the signals, not in the register at %s' % (i, reg_ref))
        rows[i] = entry_row(e, bugs[i], index, rel)
        if e['code_counts'].get('vanished'):
            rows[i]['lineage']['gone'] = gone_story(e, g, index)
        j = (J.get('rows') or {}).get(i)
        if j and j.get('verdict') == 'answered-by-maintainer':
            rows[i]['answered'] = {'status': str(bugs[i].get('status') or '')[:600]}
            rows[i]['judgment'] = {'verdict': 'answered-by-maintainer', 'judged': j.get('judged')}
        elif j:
            rows[i]['judgment'] = j
            before = ((old or {}).get('entries') or {}).get(i) or {}
            rows[i]['hunted'] = mark(j, before.get('hunted'), line, run, decisions.get(i))
    nebulae = {}
    for k, n in (J.get('nebulae') or {}).items():
        members = [m for m in n['members'] if m in rows]
        nebulae[k] = dict(n, members=members, history=nebula_history(members, rows, index, ROOT, args.ref))
    doc = {'schema': FORMAT,
           'generated': {'by': 'tools/stale_hunter.py write', 'at': run, 'line': line,
                         'register_commit': git('rev-parse', reg_ref).strip()[:12]},
           'rule': {'stale': 'open, and no look at it in the last %d final releases' % br.STALE_RELEASES,
                    'window_finals': br.STALE_RELEASES, 'newest_final': (sig.get('finals') or [None])[-1]},
           'counts': {}, 'releases': index, 'entries': rows, 'nebulae': nebulae,
           'merges': J.get('merges') or [], 'runs': (old or {}).get('runs') or [],
           'applied': (old or {}).get('applied') or []}
    doc['counts'] = counts(doc)
    doc['runs'].append({'at': doc['generated']['at'], 'line': dict(line),
                        'register_commit': doc['generated']['register_commit'],
                        'judged': (J.get('judged') or {}).get('at'),
                        'scope': args.scope or 'all stale entries', 'counts': {k: doc['counts'][k] for k in
                                                                               ('stale', 'answered', 'judged',
                                                                                'merges', 'nebulae')}})
    problems = check_doc(doc, set(bugs))
    if problems:
        for p in problems[:40]:
            print('REFUSED', p)
        raise SystemExit('%d problems: nothing written' % len(problems))
    Path(args.out).write_text(dump(doc), encoding='utf-8', newline='\n')
    print('wrote %s: %d entries, %d judged, %d merges, %d nebulae' % (args.out, len(rows), doc['counts']['judged'],
                                                                      len(doc['merges']), len(nebulae)))
    return 0


def dump(doc):
    """One entry and one nebula per line, so a change shows as the rows it changed."""
    parts = []
    for k, v in doc.items():
        if k in ('entries', 'nebulae'):
            inner = ',\n'.join('  %s: %s' % (json.dumps(i), json.dumps(r, ensure_ascii=False, sort_keys=True,
                                                                        separators=(',', ':')))
                               for i, r in v.items())
            parts.append(' %s: {\n%s\n }' % (json.dumps(k), inner) if v else ' %s: {}' % json.dumps(k))
        elif k in ('runs', 'applied', 'merges'):
            inner = ',\n'.join('  ' + json.dumps(r, ensure_ascii=False, sort_keys=True) for r in v)
            parts.append(' %s: [\n%s\n ]' % (json.dumps(k), inner) if v else ' %s: []' % json.dumps(k))
        elif k == 'releases':
            body = dict(v, versions=None)
            vs = ',\n'.join('   ' + json.dumps(r, ensure_ascii=False) for r in v['versions'])
            head = json.dumps(body, ensure_ascii=False)[:-1].replace('"versions": null', '"versions": [\n%s\n  ]' % vs)
            parts.append(' %s: %s}' % (json.dumps(k), head))
        else:
            parts.append(' %s: %s' % (json.dumps(k), json.dumps(v, ensure_ascii=False)))
    return '{\n' + ',\n'.join(parts) + '\n}\n'


# ---------------------------------------------------------------------------------------------------------- check

def schema_problems(x, s, path='$', defs=None):
    """The subset of JSON Schema the schema file uses: type, enum, required, properties, additionalProperties,
    propertyNames, items, pattern, minimum, maximum, $ref to #/$defs/NAME."""
    defs = defs if defs is not None else s.get('$defs') or {}
    if '$ref' in s:
        s = defs[s['$ref'].rsplit('/', 1)[-1]]
    out = []
    t = s.get('type')
    if t:
        types = t if isinstance(t, list) else [t]
        ok = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None)}
        good = any((isinstance(x, ok[k]) if k in ok else
                    (isinstance(x, int) and not isinstance(x, bool)) if k == 'integer' else
                    (isinstance(x, (int, float)) and not isinstance(x, bool))) for k in types)
        if not good:
            return ['%s: %s, want %s' % (path, type(x).__name__, '/'.join(types))]
    if 'enum' in s and x not in s['enum']:
        out.append('%s: %r is not one of %s' % (path, x, s['enum']))
    if isinstance(x, str) and 'pattern' in s and not re.search(s['pattern'], x):
        out.append('%s: %r does not match %s' % (path, x[:60], s['pattern']))
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        if 'minimum' in s and x < s['minimum'] or 'maximum' in s and x > s['maximum']:
            out.append('%s: %r out of range' % (path, x))
    if isinstance(x, dict):
        for k in s.get('required') or []:
            if k not in x:
                out.append('%s: no %s' % (path, k))
        props = s.get('properties') or {}
        extra = s.get('additionalProperties', True)
        if 'propertyNames' in s:
            for k in x:
                out += ['%s: key %s' % (path, p.split(': ', 1)[-1]) for p in
                        schema_problems(k, s['propertyNames'], path, defs)]
        for k, v in x.items():
            if k in props:
                out += schema_problems(v, props[k], '%s.%s' % (path, k), defs)
            elif extra is False:
                out.append('%s: %s is not allowed' % (path, k))
            elif isinstance(extra, dict):
                out += schema_problems(v, extra, '%s.%s' % (path, k), defs)
    if isinstance(x, list) and 'items' in s:
        for n, v in enumerate(x):
            out += schema_problems(v, s['items'], '%s[%d]' % (path, n), defs)
        if 'maxItems' in s and len(x) > s['maxItems']:
            out.append('%s: %d items, at most %d' % (path, len(x), s['maxItems']))
    return out


def texts(x, path='$'):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from texts(v, '%s.%s' % (path, k))
    elif isinstance(x, list):
        for n, v in enumerate(x):
            yield from texts(v, '%s[%d]' % (path, n))
    elif isinstance(x, str):
        yield path, x


def text_problems(path, text, register):
    out = []
    plain = BACKTICKS.sub(' ', text)
    for why, rx, outside in TEXT_RULES:
        m = rx.search(plain if outside else text)
        if m:
            out.append('%s: %s (%s)' % (path, why, m.group(0)))
    for i in sorted(set(ID.findall(text))):
        if i not in register:
            out.append('%s: %s is no register entry (name a register entry or say what changed)' % (path, i))
    return out


def merge_problems(doc):
    """A merge into an entry that itself merges, a loop, a keeper the file does not judge, an entry merged twice."""
    out = []
    into = {}
    for i, r in doc['entries'].items():
        m = (r.get('judgment') or {}).get('merge')
        if m:
            into[i] = m['keeper']
    for i, k in into.items():
        if k == i:
            out.append('%s: merged into itself' % i)
        elif k in into:
            seen, x = {i}, k
            while x in into and x not in seen:
                seen.add(x)
                x = into[x]
            out.append('%s: merged into %s, which itself merges (%s)' % (
                i, k, 'a loop' if x in seen else 'a chain to %s' % x))
    listed = collections.Counter(m['entry'] for m in doc.get('merges') or [])
    for i, n in listed.items():
        if n > 1:
            out.append('%s: listed %d times in merges' % (i, n))
        if into.get(i) is None:
            out.append('%s: in merges but its judgment has no merge' % i)
    for i, k in into.items():
        if not any(m['entry'] == i and m['keeper'] == k for m in doc.get('merges') or []):
            out.append('%s: merges into %s but is not in merges' % (i, k))
    return out


def check_doc(doc, register, schema=None):
    schema = schema if schema is not None else json.loads(SCHEMA.read_text(encoding='utf-8'))
    out = schema_problems(doc, schema)
    if out:
        return out
    rows = doc['entries']
    for i, r in rows.items():
        if i not in register:
            out.append('entries.%s: no register entry' % i)
        j = r.get('judgment')
        if r.get('answered'):
            if not j or j.get('verdict') != 'answered-by-maintainer' or set(j) - {'verdict', 'judged'}:
                out.append('entries.%s: answered: only the register\'s own status and the verdict' % i)
            if r.get('hunted'):
                out.append('entries.%s: answered by the maintainer, so it carries no stalemate-hunted mark' % i)
            continue
        if not j:
            if r.get('hunted'):
                out.append('entries.%s: a stalemate-hunted mark without a judgment' % i)
            continue
        h = r.get('hunted')
        if not h:
            out.append('entries.%s: judged, but no stalemate-hunted mark' % i)
        elif h['verdict'] != j['verdict'] or h['proposal'] != proposal_of(j) or h['at'] != minute(j['judged']['at']):
            out.append('entries.%s: its stalemate-hunted mark is not its judgment (verdict, proposal and time)' % i)
        if j['verdict'] == 'answered-by-maintainer':
            out.append('entries.%s: answered-by-maintainer without the register\'s answer' % i)
        s = j.get('suggestion') or {}
        if s.get('kind') == 'merge-with' and (not j.get('merge') or s.get('target') != j['merge'].get('keeper')):
            out.append('entries.%s: a merge-with suggestion without its merge and keeper' % i)
        if s.get('kind') == 'close-outdated' and not r['lineage'].get('gone'):
            out.append('entries.%s: close-outdated, but no code of it is shown gone' % i)
        for x in [s.get('target')] + [(j.get('merge') or {}).get('keeper')] + \
                 [l['entry'] for l in j.get('links') or []] + \
                 [(a.get('suggestion') or {}).get('target') for a in j.get('alternatives') or []]:
            if x and x not in register:
                out.append('entries.%s: %s is no register entry' % (i, x))
        if j.get('nebula') and j['nebula'] not in doc['nebulae']:
            out.append('entries.%s: nebula %s is not in nebulae' % (i, j['nebula']))
    out += merge_problems(doc)
    for k, n in doc['nebulae'].items():
        for m in n['members']:
            if m not in rows:
                out.append('nebulae.%s: member %s is not a stale entry of the file' % (k, m))
            elif ((rows[m].get('judgment') or {}).get('nebula')) not in (None, k):
                out.append('nebulae.%s: member %s names nebula %s' % (k, m, rows[m]['judgment']['nebula']))
        u = (n.get('umbrella') or {}).get('entry')
        if u and u not in register:
            out.append('nebulae.%s: umbrella %s is no register entry' % (k, u))
    for n, a in enumerate(doc.get('applied') or []):
        if a['entry'] not in rows:
            out.append('applied[%d]: %s is not an entry of the file' % (n, a['entry']))
        if a.get('target') and a['target'] not in register:
            out.append('applied[%d]: %s is no register entry' % (n, a['target']))
    if [a['at'] for a in doc.get('applied') or []] != sorted(a['at'] for a in doc.get('applied') or []):
        out.append('applied: the rows are not in the order they were applied')
    for sect in ('entries', 'nebulae', 'merges', 'applied'):
        for path, t in texts(doc[sect], sect):
            if path.endswith('.title') and path.count('.') == 2 and sect == 'entries':
                continue                                     # the register's own title, checked where it is written
            if '.answered.' in path or '.lineage.' in path:
                continue                                     # the register's own text and git's subjects
            out += text_problems(path, t, register)
    return out


def check(args):
    doc = json.loads(Path(args.file).read_text(encoding='utf-8'))
    ref = args.register_ref
    if ref:
        blobs = S.Blobs(ROOT)
        try:
            register = {b['id'] for b in S.load_register(blobs, ref, set(S.tree_paths(ROOT, ref)))}
        finally:
            blobs.close()
    else:
        register = {b['id'] for b in br.load()}
    problems = check_doc(doc, register)
    for p in problems[:60]:
        print(p)
    print('%s: %d entries, %d nebulae, %d merges, %d problems' % (args.file, len(doc['entries']), len(doc['nebulae']),
                                                                  len(doc['merges']), len(problems)))
    return 1 if problems else 0


def nebula_ids(args):
    """A file written before the nebula ids, keyed by them in place: its nebulae and every judgment that names one;
    nothing else changes (no new run, no new signals). A file whose nebulae have their ids already is left as it is."""
    path = Path(args.file)
    text = path.read_text(encoding='utf-8')
    doc = json.loads(text)
    before = list(doc.get('nebulae') or {})
    doc['nebulae'] = with_nebula_ids(doc.get('nebulae'), [r.get('judgment') for r in (doc.get('entries') or {}).values()
                                                          if isinstance(r, dict)])
    problems = check_doc(doc, set(register_ids(args.register_ref)))
    if problems:
        for p in problems[:40]:
            print('REFUSED', p)
        raise SystemExit('%d problems: nothing written' % len(problems))
    new = dump(doc)
    if new == text:
        print('%s: its %d nebulae have their ids already' % (path, len(before)))
        return 0
    path.write_text(new, encoding='utf-8', newline='\n')
    print('%s: %d of %d nebulae keyed by their ids' % (path, sum(1 for k in before if k not in doc['nebulae']),
                                                      len(before)))
    return 0


def register_ids(ref=None):
    if ref:
        blobs = S.Blobs(ROOT)
        try:
            return {b['id']: b for b in S.load_register(blobs, ref, set(S.tree_paths(ROOT, ref)))}
        finally:
            blobs.close()
    return {b['id']: b for b in br.load()}


def public_ticket(text, register):
    """A ticket line as the public file keeps it: every id-shaped word that is no register entry (a work item, a
    private record) becomes 'a work item'."""
    if text is None:
        return None
    return ID.sub(lambda m: m.group(0) if m.group(0) in register else 'a work item', text.strip())


def register_in(folder):
    """{id: entry} of the register in FOLDER, held as docs/bugs holds it: bugs.json, then every archive bug_register
    names, under archive/ (each id once, the first kept)."""
    folder = Path(folder)
    if not (folder / 'bugs.json').is_file():
        raise SystemExit('%s: no bugs.json' % folder)
    files = [folder / 'bugs.json']
    for p in br.archive_paths(br.ARCHIVES, br.RETIRED_ARCHIVES):
        try:
            files.append(folder / Path(p).relative_to(br.DATA.parent))
        except ValueError:
            continue
    out = {}
    for f in files:
        if f.is_file():
            for b in json.loads(f.read_text(encoding='utf-8')):
                if isinstance(b, dict) and isinstance(b.get('id'), str):
                    out.setdefault(b['id'], b)
    return out


def utc_of(at):
    """A register time as the applied log keeps it: 'YYYY-MM-DDTHH:MMZ', or the date alone when the record holds only
    the day; None for none."""
    u = br._utc(str(at or ''))
    if re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$', u):
        return u.replace(' ', 'T') + 'Z'
    return u if DATE.match(u) else None


def written_after(at, gen, own=False):
    """Whether a record of time AT (utc_of's form) was written after the file made at GEN (the same form): a later
    time, or a later day; a record of GEN's own day that holds only the day counts only when OWN (a step the review's
    own checks wrote, which cannot come before the review that asked for them)."""
    if not at or not gen:
        return False
    if len(at) == 10:
        return at > gen[:10] or (own and at == gen[:10])
    return at > gen


def check_line(step):
    """(version, commit) of the line a check step names in its where, as 'v0.0.76-dev4 line (ea09ba170)'."""
    where = str(step.get('where') or '')
    m = COMMIT_IN.search(where)
    return br._where_version(where), (m.group(1) if m else None)


def same_commit(a, b):
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def applied_key(a):
    return a.get('entry'), a.get('what'), a.get('target'), a.get('at')


def from_register(doc, bugs):
    """The rows of the applied log that the register's own records (BUGS: {id: entry}) show for the file's proposals
    with a decision, oldest first (the rules: the module's text), and what was found and not made a row, one plain
    line each: (rows, said)."""
    gen = utc_of(doc['generated']['at'])
    marked = [(i, r['hunted'], bugs.get(i)) for i, r in sorted(doc['entries'].items())
              if (r.get('hunted') or {}).get('decision') and r['hunted'].get('proposal')]

    def passing(h, b):
        if h['proposal'].get('kind') not in CHECK_PROPOSALS or b is None:
            return []
        return [s for s in b.get('closure') or [] if isinstance(s, dict) and s.get('who') == CHECK_WHO and
                str(s.get('stage') or '').startswith('confirmed') and written_after(utc_of(s.get('when')), gen, True)]
    lines = {check_line(s) for _, h, b in marked for s in passing(h, b)}
    versions = {v for v, _ in lines if v}
    rows, said, keys = [], [], set()
    for i, h, b in marked:
        if b is None:
            said.append('%s: not in the register; left out' % i)
            continue
        p, status = dict(h['proposal']), h['decision'].get('status')
        kind = p.get('kind')

        def add(at, version, what, target, note):
            if not VERSION_ONLY.match(str(version or '')):
                said.append('%s: %s at %s names no version; left out' % (i, what, at))
                return
            row = {'at': at, 'version': version, 'entry': i, 'what': what, 'target': target, 'ticket': None,
                   'commit': None, 'decision': {'status': status, 'asks': None}, 'proposal': p, 'note': note}
            if applied_key(row) not in keys:
                keys.add(applied_key(row))
                rows.append(row)
        passed = passing(h, b)
        c = b.get('closed') if isinstance(b.get('closed'), dict) else {}
        why = c.get('why') if isinstance(c.get('why'), dict) else {}
        closed_at, closing = utc_of(c.get('at')), None
        if c and written_after(closed_at, gen):
            if kind == 'merge-with' and why.get('kind') == 'duplicate' and why.get('of'):
                closing = 'merged'
                add(closed_at, c.get('version'), closing, why['of'], 'From the register: closed as a duplicate of %s.%s' % (
                    why['of'], '' if why['of'] == p.get('target') else ' The proposal named %s.' % p.get('target')))
            elif kind in CHECK_PROPOSALS and why.get('kind') == 'fixed' and passed:
                closing = 'check-passed-closed'
                add(closed_at, c.get('version'), closing, None,
                    'From the register: the check passed (%s on %s) and the entry was closed as fixed.' % (
                        passed[-1].get('stage'), check_line(passed[-1])[0] or 'the line'))
            elif kind == 'close-outdated' and why.get('kind') == 'outdated':
                closing = 'closed-outdated'
                add(closed_at, c.get('version'), closing, None, 'From the register: closed as outdated.')
            else:
                said.append('%s: closed as %s at %s, which is not its proposal (%s); left out' % (
                    i, why.get('kind') or 'something', closed_at, kind))
        if closing not in ('check-passed-closed', 'closed-outdated'):
            for s in passed:
                v = check_line(s)[0]
                add(utc_of(s.get('when')), v, 'check-added', None,
                    'From the register: the check passed (%s on %s) and was recorded on the entry.' % (
                        s.get('stage'), v or 'the line'))
        if kind in CHECK_PROPOSALS:
            back = set()
            for x in b.get('reopenings') or []:
                at = utc_of((x or {}).get('at')) if isinstance(x, dict) else None
                if written_after(at, gen) and any(same_commit(str(x.get('seen_in') or ''), cm) for _, cm in lines):
                    back.add(at)
                    add(at, x.get('version'), 'check-failed-kept', None,
                        'From the register: the check saw it again on %s.' % x.get('version'))
            for x in b.get('reports') or []:
                at = utc_of((x or {}).get('at')) if isinstance(x, dict) else None
                if isinstance(x, dict) and x.get('who') == CHECK_SIGHTING_WHO and x.get('version') in versions and \
                        written_after(at, gen) and at not in back:
                    add(at, x.get('version'), 'check-failed-kept', None,
                        'From the register: the check saw it again on %s.' % x.get('version'))
        links = b.get('links') if isinstance(b.get('links'), dict) else {}
        if kind == 'merge-with' and closing != 'merged' and p.get('target') in links:
            said.append('%s: linked with %s in the register, which keeps no time for a link; left out' % (
                i, p['target']))
    rows.sort(key=lambda a: (a['at'], a['entry'], a['what']))
    return rows, said


def applied(args):
    """Append one row to the applied log (or fill the commit of the rows that wait for one, or add the rows the
    register's own records show), then check the file."""
    path = Path(args.file)
    doc = json.loads(path.read_text(encoding='utf-8'))
    bugs = register_in(args.from_register) if args.from_register else register_ids(args.register_ref)
    rows = doc.setdefault('applied', [])
    if args.from_register:
        new, said = from_register(doc, bugs)
        have = {applied_key(a) for a in rows}
        add = [a for a in new if applied_key(a) not in have]
        rows.extend(add)
        rows.sort(key=lambda a: a['at'])
        for line in said:
            print('LEFT OUT', line)
        what = 'from the register: %d new rows (%s), %d already in the log' % (
            len(add), ', '.join('%s %d' % kv for kv in sorted(collections.Counter(a['what'] for a in add).items())) or
            'none', len(new) - len(add))
    elif args.fill_commit:
        if not re.match(r'^[0-9a-f]{7,40}$', args.fill_commit):
            raise SystemExit('--fill-commit: a commit id')
        n = 0
        for a in rows:
            if a['commit'] is None:
                a['commit'] = args.fill_commit[:12]
                n += 1
        what = 'filled the commit of %d rows' % n
    else:
        if not (args.entry and args.what and args.version):
            raise SystemExit('applied: --entry, --what and --version (or --fill-commit, or --from-register)')
        if args.commit and not re.match(r'^[0-9a-f]{7,40}$', args.commit):
            raise SystemExit('--commit: a commit id')
        at = utc_now()
        for i in args.entry:
            e = doc['entries'].get(i)
            if e is None:
                raise SystemExit('applied: %s is not an entry of %s' % (i, path))
            h = e.get('hunted') or {}
            rows.append({'at': at, 'version': args.version, 'entry': i, 'what': args.what,
                         'target': args.target, 'ticket': public_ticket(args.ticket, bugs),
                         'commit': args.commit[:12] if args.commit else None,
                         'decision': {'status': (h.get('decision') or {}).get('status'), 'asks': None},
                         'proposal': dict(h.get('proposal') or proposal_of(e.get('judgment'))),
                         'note': args.note})
        what = 'applied %s: %s' % (args.what, ', '.join(args.entry) if len(args.entry) <= 5 else
                                   '%d entries' % len(args.entry))
    doc['counts'] = counts(doc)
    problems = check_doc(doc, set(bugs))
    if problems:
        for p in problems[:40]:
            print('REFUSED', p)
        raise SystemExit('%d problems: nothing written' % len(problems))
    path.write_text(dump(doc), encoding='utf-8', newline='\n')
    print('%s (%d rows in the applied log)' % (what, len(rows)))
    return 0


def check_kind(text):
    for kind, rx in CHECK_KINDS:
        if rx.search(text or ''):
            return kind
    return CHECK_KINDS[-1][0]


def fix_on_record(b):
    return bool(b.get('fix_commit')) or b.get('state') == 'fixed' or \
        any(isinstance(s, dict) and s.get('stage') == 'fixed in source' for s in b.get('closure') or [])


def plan(args):
    """The ordered plan of tracker writes for the agreed proposals (or those --accepted names): neutral operations the
    trackers' own tools carry out, never a write of this tool. Entries the register has moved on from are left out."""
    doc = json.loads(Path(args.file).read_text(encoding='utf-8'))
    bugs = register_ids(args.register_ref)
    take = None
    if args.accepted:
        A = json.loads(Path(args.accepted).read_text(encoding='utf-8'))
        if A.get('schema') != ACCEPTED:
            raise SystemExit('accepted: schema %r, want %r' % (A.get('schema'), ACCEPTED))
        take = set(A.get('entries') or [])
    steps, skipped, batches = [], [], collections.defaultdict(list)
    marks = [i for i, r in sorted(doc['entries'].items()) if r.get('hunted')]
    steps.append({'op': 'copy-marks', 'entries': len(marks),
                  'how': 'tools/bug_register.py hunted --from docs/bugs/stalemate.json, then tools/bug_register.py '
                         'render: every judged entry gets its stalemate-hunted record'})
    order = {'merge-with': 0, 'park': 1, 'close-fixed-after-check': 2, 'recheck': 2, 'close-outdated': 2, 'link': 3,
             'rehome': 3, 'keep-stale': 4}
    for i in sorted(marks, key=lambda x: (order.get(doc['entries'][x]['hunted']['proposal']['kind'], 9), x)):
        r = doc['entries'][i]
        h = r['hunted']
        p = h['proposal']
        b = bugs.get(i)
        agreed = (h.get('decision') or {}).get('status') == 'agreed'
        if (take is not None and i not in take) or (take is None and not agreed):
            continue
        if b is None or b.get('state') != 'open':
            skipped.append({'entry': i, 'why': 'not open in the register now (%s)' % (b or {}).get('state', 'gone')})
            continue
        base = {'entry': i, 'title': r['title'], 'proposal': p, 'verdict': h['verdict']}
        if p['kind'] == 'merge-with':
            k = bugs.get(p['target']) or {}
            flags = []
            if fix_on_record(b):
                flags.append('the entry has a fix on record: a duplicate closing is refused for it; close it the way '
                             'its fix is closed, after its check, and name the keeper there')
            writes = []
            if k.get('state') == 'open':
                writes.append({'do': 'sighting', 'on': p['target'], 'carrying': i,
                               'public': 'The same fault was also filed as %s: %s' % (i, r['title'])})
            else:
                writes.append({'do': 'link', 'kind': 'variant', 'a': i, 'b': p['target'],
                               'why': 'the keeper is %s, so a sighting on it would count as its return' %
                                      k.get('state', 'not in the register')})
            writes.append({'do': 'close', 'entry': i, 'kind': 'duplicate', 'of': p['target'],
                           'why': 'A duplicate of %s: %s' % (p['target'], (doc_merge(doc, i) or {}).get('reason', ''))})
            steps.append(dict(base, op='merge', keeper=p['target'], keeper_state=k.get('state'), writes=writes,
                              flags=flags))
        elif p['kind'] == 'park':
            steps.append(dict(base, op='park', writes=[{'do': 'wait', 'entry': i,
                                                        'waiting_on': p.get('check') or
                                                        (r['judgment'].get('suggestion') or {}).get('note')}]))
        elif p['kind'] in ('recheck', 'close-fixed-after-check', 'close-outdated'):
            batches[check_kind(p.get('check'))].append(dict(base, check=p.get('check'),
                                                            on_pass='close as fixed' if p['kind'] ==
                                                            'close-fixed-after-check' else
                                                            'close as outdated' if p['kind'] == 'close-outdated'
                                                            else 'record the check (a look), keep it open',
                                                            on_fail='a sighting on the entry; it stays open'))
        elif p['kind'] in ('link', 'rehome'):
            steps.append(dict(base, op=p['kind'], target=p.get('target')))
        else:
            steps.append(dict(base, op='mark-only'))
    names = collections.Counter()
    for kind, _ in CHECK_KINDS:
        rows = batches.get(kind) or []
        for n in range(0, len(rows), BATCH_SIZE):
            names[kind] += 1
            steps.append({'op': 'check-batch', 'kind': kind, 'batch': '%s %d' % (kind, names[kind]),
                          'entries': rows[n:n + BATCH_SIZE],
                          'rule': 'nothing is closed before its check passes; a failed check is a sighting'})
    out = {'schema': PLAN, 'file': doc['generated'], 'made': utc_now(), 'steps': steps, 'skipped': skipped,
           'counts': {'merges': sum(1 for s in steps if s['op'] == 'merge'),
                      'parks': sum(1 for s in steps if s['op'] == 'park'),
                      'checks': {k: len(batches.get(k) or []) for k, _ in CHECK_KINDS},
                      'batches': dict(names), 'mark_only': sum(1 for s in steps if s['op'] == 'mark-only'),
                      'skipped': len(skipped)}}
    text = json.dumps(out, ensure_ascii=False, indent=1) + '\n'
    if args.out:
        Path(args.out).write_text(text, encoding='utf-8', newline='\n')
        print('wrote %s: %s' % (args.out, json.dumps(out['counts'])))
    else:
        sys.stdout.write(text)
    return 0


def doc_merge(doc, i):
    return next((m for m in doc.get('merges') or [] if m['entry'] == i), None)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    w = sub.add_parser('write', help='write the public file')
    w.add_argument('--judgments', help='the review\'s judgments (%s); default: those already in the file' % JUDGMENTS)
    w.add_argument('--signals', help='tools/stale_signals.py output to use instead of a new pass')
    w.add_argument('--ref', default='HEAD', help='the code, notes and CHANGELOG the entries are judged against')
    w.add_argument('--register-ref', help='where the register is read (default --ref)')
    w.add_argument('--version', required=True, help='the version being made (vX.Y.Z-devN)')
    w.add_argument('--scope', help='what this run judged (one line)')
    w.add_argument('--decisions', help='the maintainer\'s decisions on the proposals (%s)' % DECISIONS)
    w.add_argument('--out', default=str(OUT))
    c = sub.add_parser('check', help='check the public file')
    c.add_argument('--file', default=str(OUT))
    c.add_argument('--register-ref', help='where the register is read (default: the working tree)')
    n = sub.add_parser('nebula-ids', help='key the nebulae of a file written before the ids by their ids, in place')
    n.add_argument('--file', default=str(OUT))
    n.add_argument('--register-ref', help='where the register is read (default: the working tree)')
    p = sub.add_parser('applied', help='append one row to the applied log, after the tracker write it records')
    p.add_argument('--entry', nargs='+', help='the entry (or the entries of one batch) the write was for')
    p.add_argument('--what', choices=APPLIED_WHAT)
    p.add_argument('--version', help='the version being made (vX.Y.Z-devN)')
    p.add_argument('--target', help='the keeper, link target or new home (a register entry), if any')
    p.add_argument('--ticket', help='the intake\'s ticket line; ids that are no register entry become "a work item"')
    p.add_argument('--commit', help='the register commit that carries the write, when known')
    p.add_argument('--note', help='one plain line')
    p.add_argument('--fill-commit', help='set this commit on every row that has none yet')
    p.add_argument('--from-register', metavar='DIR', help='add the rows the register in DIR (bugs.json and archive/, '
                   'as docs/bugs holds them) shows for the proposals, each once; DIR is also the register checked')
    p.add_argument('--file', default=str(OUT))
    p.add_argument('--register-ref', help='where the register is read (default: the working tree)')
    q = sub.add_parser('plan', help='the ordered plan of tracker writes for the agreed proposals')
    q.add_argument('--accepted', help='only these entries (%s, {"entries": [...]})' % ACCEPTED)
    q.add_argument('--file', default=str(OUT))
    q.add_argument('--register-ref', help='where the register is read (default: the working tree)')
    q.add_argument('--out', help='write the plan here (default: print it)')
    a = ap.parse_args(argv)
    return {'write': write, 'check': check, 'nebula-ids': nebula_ids, 'applied': applied, 'plan': plan}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
