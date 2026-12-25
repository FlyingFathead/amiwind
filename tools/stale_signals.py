# SPDX-License-Identifier: GPL-3.0-only
"""The signals of the register's stale entries: one cheap pass, the same for every entry, that a quick review of each
stale entry reads before it proposes anything (docs/bugs/README.md "Status"). Read only: it writes nothing but --out.

    python3 tools/stale_signals.py --ref REF --out signals.json
    python3 tools/stale_signals.py --ref LINE --register-ref HEAD --todo WORKLIST.json ... --out signals.json
    python3 tools/stale_signals.py --ids ID,ID --out -            (some entries; - prints the JSON)

THE ENTRIES: every register entry (docs/bugs/bugs.json and its archives, read at --register-ref) whose status group
is unknown-stale (tools/bug_register.py status_group, with the release notes read at --notes-ref): open, and nobody
has seen or checked it in the last STALE_RELEASES releases. --group names another group, --ids some entries.

PER ENTRY (format aw-stale-signals-1):
  age       first noticed, last seen (persists_in), the newest look (bug_register looks) and the releases since it
  code      the code names its text mentions: files, functions and other identifiers, cvars, console commands (dbg
            words), record ids and macro names, each with whether it still exists at --ref: a file by the tree's
            paths, an identifier by git grep outside the register and the Markdown pages, a command by the debug
            command list, a macro by the macro library. A name --ref lacks is VANISHED (exists false) only when this
            history held it: a file some commit deleted, an identifier or command the code held at the entry's
            newest look. Otherwise it was never in this history (exists null, counted as outside: another
            project's source, a private tool, a build output, a branch never merged), and a name that looks like a
            game record id is a record (game data, never counted as code).
  commits   the commits on --ref since the newest look that touched the files it names or the files its identifiers
            are in: the count and the newest few (one git log for the whole run; history_complete says whether the
            history reaches back to the look)
  similar   other entries of any state, archives included, scored: the title words in common (Jaccard of
            bug_register.title_words), the rarer code names in common, the same map or cell
  links     the register's own links, related list, duplicate_of and todo field; with --todo (the work list files),
            the work items whose register list names it, with their state, and which of them are umbrella items
  macros    the library entries whose register or todo row names it, and those of its feature
  page      the report page at --register-ref: whether it exists, its size and its SHA-256

Every kind of question is one git call for the whole register (ls-tree, grep, log, cat-file), so the pass takes
minutes, and the phases print as they go."""
import argparse
import collections
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import bug_register as br

ROOT = Path(__file__).resolve().parents[1]
FORMAT = 'aw-stale-signals-1'
GROUP = 'unknown-stale'
PHASES = 7

# the code names an entry's text mentions
EXTS = ('c', 'h', 'cpp', 'hpp', 'py', 'json', 'js', 'mjs', 'html', 'css', 'sh', 'txt', 'cfg', 's', 'asm', 'qc', 'mk',
        'toml', 'yaml', 'yml', 'awdbg', 'session', 'stack', 'md', 'csv', 'ini', 'lua')
FILE_RE = re.compile(r'(?<![\w/.:-])((?:[\w-]+/)*[A-Za-z_][\w-]*(?:\.[\w-]+)*\.(?:%s))(?![\w-])' % '|'.join(EXTS))
IDENT_RE = re.compile(r'(?<![\w.$/:-])([A-Za-z_][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+)(?![\w-])')
CALL_RE = re.compile(r'(?<![\w.$/:-])([A-Za-z_]\w{2,})\(\)')
CAMEL_RE = re.compile(r'(?<![\w.$/:-])((?:[A-Z][a-z0-9]+|[a-z][a-z0-9]+)(?:[A-Z][a-z0-9]+)+)(?![\w-])')
COMMAND_RE = re.compile(r'\b(?:dbg|dbgmode) ([a-z][a-z0-9_]*)')
MACRO_TYPES = ('gym', 'mechanics', 'sweep', 'quests', 'routes', 'regression', 'smoke')
MACRO_RE = re.compile(r'(?<![\w/.-])((?:%s)/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*)(?![\w.])' % '|'.join(MACRO_TYPES))
MACRO_EXTS = ('.awdbg', '.session', '.stack')
# a register or work item id inside a text (bug_register.ID_RE is anchored: it checks one id)
ID_IN_TEXT = re.compile(r'(?<![A-Za-z0-9-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{2,3}(?![A-Za-z0-9-])')
# product and project words written in camel case: names, never code
CAMEL_STOP = frozenset(('AmiWind', 'MiniWind', 'AmiQuake', 'WinUAE', 'PiStorm', 'GitHub', 'PowerShell', 'JavaScript',
                        'YouTube', 'MacOS', 'BloodMoon', 'DevTracker', 'McKay'))
# a name the code does not have is a game record id when it ends in a number or starts as the game's records do
RECORD_PREFIXES = tuple(p + '_' for p in (
    'ex', 'in', 'furn', 'flora', 'contain', 'light', 'misc', 'act', 'active', 'terrain', 'door', 'bm', 't', 'de', 'com',
    'ingred', 'sc', 'bk', 'p', 'potion', 'chitin', 'iron', 'steel', 'glass', 'daedric', 'ebony', 'dwrv', 'dwemer',
    'imperial', 'netch', 'bonemold', 'orcish', 'nordic', 'silver', 'templar', 'common', 'expensive', 'extravagant',
    'exquisite', 'apparatus', 'repair', 'probe', 'pick', 'key', 'gold', 'ab', 'tr', 'mh', 'cell', 'sound', 'fx', 'vfx',
    'hlaalu', 'redoran', 'telvanni', 'velothi', 'indoril', 'daedra', 'cave', 'mine', 'tomb'))
RECORD_END_RE = re.compile(r'_\d+[a-z]?$')
MIN_NAME = 5
TOKEN_RE = re.compile(rb'[A-Za-z_][A-Za-z0-9_]*')
CODE_MAX = 8 << 20
# a name more entries share than this is too common to relate them by
SHARED_MAX = 12
HISTORY_KEEP = 2000
SIMILAR_MIN, SIMILAR_KEEP = 0.15, 8
# a duplicate candidate: this much of the title words in common, or the lower share with a rarer code name in common
DUPLICATE_WORDS, DUPLICATE_WORDS_SHARED = 0.5, 0.3
# the groups that look like one problem: pairs scoring at least CLUSTER_EDGE, parts of at most CLUSTER_MAX entries
CLUSTER_EDGE, CLUSTER_MAX = 0.35, 25
NEWEST_COMMITS = 3
CVAR_RE = re.compile(r'^(?:aw|r|cl|sv|gl|vid|snd|s|chim|scr|host|v|in|m|sys|con|dbg)_[a-z0-9_]+$')
# the work list's family homes: one item per register family for the entries no other item names
FAMILY_HOME_RE = re.compile(r'^REGISTER-HOMES-')
# a work item is an umbrella when its register list is long or its id names a sweep, a parity pass or a ladder
UMBRELLA_MIN = 6
UMBRELLA_RE = re.compile(r'(?:^|-)(?:SWEEP|PARITY|LADDER|UMBRELLA|MSQ|AUDIT|CENSUS)(?:-|$)')


def say(text):
    print(text, flush=True)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def git(root, *args, check=True):
    p = subprocess.run(['git', '-C', str(root)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and p.returncode:
        raise SystemExit('git %s: %s' % (' '.join(args[:3]), p.stderr.decode('utf-8', 'replace').strip()))
    return p.stdout.decode('utf-8', 'replace')


class Blobs:
    """git cat-file --batch: the bytes of REF:PATH, one process for the whole run."""

    def __init__(self, root):
        self.proc = subprocess.Popen(['git', '-C', str(root), 'cat-file', '--batch'], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def get(self, spec):
        self.proc.stdin.write(spec.encode('utf-8') + b'\n')
        self.proc.stdin.flush()
        head = self.proc.stdout.readline().split()
        if len(head) != 3:
            return None
        data = self.proc.stdout.read(int(head[2]))
        self.proc.stdout.read(1)
        return data if head[1] == b'blob' else None

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()
        self.proc.stdout.close()


def tree_paths(root, ref):
    return [p for p in git(root, 'ls-tree', '-r', '--name-only', '-z', ref).split('\0') if p]


def load_register(blobs, ref, paths):
    """The register at REF: bugs.json, then every archive bug_register names that the tree has (each id once)."""
    raw = blobs.get('%s:docs/bugs/bugs.json' % ref)
    if raw is None:
        raise SystemExit('%s has no docs/bugs/bugs.json' % ref)
    bugs, seen = [], set()
    files = [('docs/bugs/bugs.json', False)]
    for p in [a for a, _ in br.ARCHIVES] + list(br.RETIRED_ARCHIVES):
        rel = Path(p).relative_to(br.ROOT).as_posix()
        if rel in paths:
            files.append((rel, True))
    for rel, archived in files:
        data = raw if rel == 'docs/bugs/bugs.json' else blobs.get('%s:%s' % (ref, rel))
        for b in json.loads(data.decode('utf-8')):
            if isinstance(b, dict) and isinstance(b.get('id'), str) and b['id'] not in seen:
                seen.add(b['id'])
                bugs.append(dict(b, archived=archived))
    return bugs


def load_releases(blobs, ref, paths, folder):
    """bug_register.releases of the release notes at REF (the first lines of each written into FOLDER)."""
    for p in paths:
        if p.startswith('docs/releases/notes/') and br.NOTE_NAME_RE.match(p.rsplit('/', 1)[1]):
            data = blobs.get('%s:%s' % (ref, p)) or b''
            (Path(folder) / p.rsplit('/', 1)[1]).write_bytes(data[:16384])
    return br.releases(Path(folder))


def entry_text(b):
    """The text the entry itself holds (title, status, where, reproduction, severity reason, its sightings, closure
    steps, returns and link reasons; a history line only when it is about this entry alone)."""
    parts = [str(b.get(k) or '') for k in ('title', 'status', 'where', 'reproduction', 'severity_reason')]
    for r in b.get('reports') or []:
        if isinstance(r, dict):
            parts.append(str(r.get('note') or ''))
    for s in b.get('closure') or []:
        if isinstance(s, dict):
            parts += [str(s.get(k) or '') for k in ('where', 'how', 'why')]
    for r in b.get('reopenings') or []:
        if isinstance(r, dict):
            parts += [str(r.get(k) or '') for k in ('what', 'cause')]
    for v in (b.get('links') or {}).values():
        if isinstance(v, dict):
            parts.append(str(v.get('why') or ''))
    lc = b.get('last_checked')
    if isinstance(lc, dict):
        parts.append(str(lc.get('note') or ''))
    for h in b.get('history') or []:
        note = str(h.get('note') or '') if isinstance(h, dict) else ''
        others = set(ID_IN_TEXT.findall(note)) - {b['id']}
        if b['id'] in note and len(others) <= 1:
            parts.append(note[:HISTORY_KEEP])
    return '\n'.join(parts)


def code_names(text):
    """{kind: [names]} of TEXT: files, identifiers (functions, cvars, constants, record ids: told apart later),
    commands and macros, each once, in the order met."""
    out = collections.OrderedDict((k, []) for k in ('files', 'identifiers', 'commands', 'macros'))

    def add(kind, name):
        if name not in out[kind]:
            out[kind].append(name)
    for m in FILE_RE.finditer(text):
        name = m.group(1)
        if not name.startswith(('bugs/', 'docs/bugs/')) and not re.match(r'^v\d', name):
            add('files', name)
    stems = {Path(f).stem for f in out['files']} | {Path(f).name for f in out['files']}
    for m in MACRO_RE.finditer(text):
        add('macros', m.group(1))
    for rx in (IDENT_RE, CALL_RE, CAMEL_RE):
        for m in rx.finditer(text):
            name = m.group(1)
            if len(name) >= MIN_NAME and name not in stems and name not in CAMEL_STOP and not name.isdigit():
                add('identifiers', name)
    for m in COMMAND_RE.finditer(text):
        add('commands', m.group(1))
    return out


def code_files(root, ref):
    """[(path, bytes)] of REF's files a code name is looked up in: everything but the register, the Markdown pages and
    files over CODE_MAX bytes."""
    out = []
    for rec in git(root, 'ls-tree', '-r', '-l', '-z', ref).split('\0'):
        meta, _, path = rec.partition('\t')
        parts = meta.split()
        if len(parts) == 4 and parts[1] == 'blob' and parts[3].isdigit():
            if not path.startswith('docs/bugs/') and not path.endswith('.md') and int(parts[3]) <= CODE_MAX:
                out.append((path, int(parts[3])))
    return out


def find_names(blobs, ref, files, names):
    """{name: Counter(path)} of the NAMES that FILES at REF hold as whole words (a word: letters, digits and the
    underscore, as git grep -w counts them), binary files left out; each file read once."""
    found = collections.defaultdict(collections.Counter)
    want = {n.encode('utf-8') for n in names}
    if not want:
        return found
    for path, _ in files:
        data = blobs.get('%s:%s' % (ref, path)) or b''
        if b'\0' in data[:8192]:
            continue
        for tok in set(TOKEN_RE.findall(data)) & want:
            found[tok.decode('utf-8')][path] += 1
    return found


def deleted_paths(root, ref):
    """{base name: [paths]} of every file a commit of REF's history deleted (a move counts as a deletion)."""
    out = collections.defaultdict(list)
    for p in git(root, 'log', ref, '--diff-filter=D', '--no-renames', '--name-only', '--format=').splitlines():
        if p.strip():
            out[p.rsplit('/', 1)[-1]].append(p)
    return out


def names_at(root, blobs, commit, ref, names):
    """The NAMES that the code at COMMIT held (looked up in the files that changed between COMMIT and REF: a name
    gone from REF went with one of them)."""
    changed = [p for p in git(root, 'diff', '--no-renames', '--name-only', commit, ref, check=False).splitlines()
               if p and not p.startswith('docs/bugs/') and not p.endswith('.md')]
    return set(find_names(blobs, commit, [(p, 0) for p in changed], names))


def commit_log(root, ref, since):
    """([(sha, date, subject, files, ids named in the message)] newest first, the oldest date the history holds,
    shallow) of REF since SINCE."""
    args = ['log', ref, '--no-renames', '--format=%x1e%h%x09%cs%x09%s%x1f%b%x1f', '--name-only']
    if since:
        args.insert(2, '--since=%s' % since)
    out = []
    for rec in git(root, *args).split('\x1e'):
        head, _, rest = rec.partition('\x1f')
        body, _, names = rest.partition('\x1f')
        head = head.strip('\n')
        if not head:
            continue
        sha, date, subject = (head.split('\t', 2) + ['', ''])[:3]
        files = [x for x in names.split('\n') if x]
        out.append((sha, date, subject, files, set(ID_IN_TEXT.findall(subject + '\n' + body))))
    roots = [x.split() for x in git(root, 'log', ref, '--max-parents=0', '--format=%H %cs', check=False).splitlines()]
    roots = [x for x in roots if len(x) == 2]
    # a shallow clone's boundary commits look like roots: REF's history is cut when one of its roots is one of them
    cut = git(root, 'rev-parse', '--git-path', 'shallow', check=False).strip()
    cut_path = Path(cut) if Path(cut).is_absolute() else Path(root) / cut
    boundary = set(cut_path.read_text().split()) if cut and cut_path.is_file() else set()
    shallow = any(h in boundary for h, _ in roots)
    dates = [c[1] for c in out] + [d for _, d in roots]
    return out, (min(dates) if dates else None), shallow


def macro_rows(blobs, ref, paths):
    """{name: {feature, register, todo}} of the macro library at REF, from each file's header lines."""
    rows = {}
    for p in paths:
        if p.startswith('tests/macros/') and p.endswith(MACRO_EXTS):
            name = p[len('tests/macros/'):].rsplit('.', 1)[0]
            head = (blobs.get('%s:%s' % (ref, p)) or b'')[:4096].decode('utf-8', 'replace')
            row = {'feature': None, 'register': [], 'todo': []}
            for line in head.split('\n'):
                m = re.match(r'^#%\s*([a-z-]+):\s*(.*)$', line)
                if m and m.group(1) == 'feature':
                    row['feature'] = m.group(2).strip()
                elif m and m.group(1) in ('register', 'todo'):
                    row[m.group(1)] = [x.strip() for x in m.group(2).split(',') if x.strip() and x.strip() != 'none']
            rows[name] = row
    return rows


def debug_words(blobs, ref):
    """The debug words of config/debug-commands.txt at REF (its second column)."""
    words = set()
    for line in (blobs.get('%s:config/debug-commands.txt' % ref) or b'').decode('utf-8', 'replace').split('\n'):
        cols = line.split('|')
        if len(cols) > 2 and not line.startswith('#'):
            words.update(w for w in re.split(r'[\s,/]+', cols[1]) if w)
    return words


def load_work_items(files):
    """{item id: (file name, item)} of the work list files (the newest file's copy of an item wins; a copy marked
    moved never replaces a live one)."""
    items = {}
    for f in sorted(files, key=lambda p: Path(p).name):
        data = json.loads(Path(f).read_text(encoding='utf-8'))
        for it in (data.get('items') if isinstance(data, dict) else data) or []:
            if not isinstance(it, dict) or not isinstance(it.get('id'), str):
                continue
            if it.get('state') == 'moved' and it['id'] in items:
                continue
            items[it['id']] = (Path(f).name, it)
    return items


def item_register(it):
    reg = it.get('register') or []
    return [x for x in (reg if isinstance(reg, list) else [reg]) if isinstance(x, str) and br.ID_RE.match(x)]


def umbrella(item_id, it):
    return len(item_register(it)) >= UMBRELLA_MIN or bool(UMBRELLA_RE.search(item_id))


def look_date(x):
    at = br._utc(x.get('at')) if x else ''
    return at[:10] or None


def place_keys(b):
    keys = set()
    m = b.get('map')
    if isinstance(m, dict) and m.get('id'):
        keys.add('map:' + str(m['id']))
    c = b.get('coordinates')
    for one in (c if isinstance(c, list) else [c]):
        if isinstance(one, dict) and one.get('cell'):
            keys.add('cell:' + str(one['cell']).casefold())
    return keys


def resolve_file(name, by_base, top):
    """(exists: True | False | None for a path outside the tree, the matching paths)."""
    base = name.rsplit('/', 1)[-1]
    hits = [p for p in by_base.get(base, []) if '/' not in name or p == name or p.endswith('/' + name)]
    if hits:
        return True, hits
    if '/' in name and name.split('/', 1)[0] not in top:
        return None, []
    return False, []


def record_like(name):
    low = name.casefold()
    return name == low and (bool(RECORD_END_RE.search(low)) or low.startswith(RECORD_PREFIXES))


class Context:
    """What the whole run reads once and every entry's signals use."""


def collect(root=ROOT, ref='HEAD', register_ref=None, notes_ref=None, todo_files=(), ids=None, group=GROUP,
            today=None):
    """The signals document (FORMAT) of the entries in GROUP (or IDS)."""
    t0 = time.time()
    c = Context()
    c.register_ref, notes_ref = register_ref or ref, notes_ref or ref
    c.blobs = Blobs(root)
    try:
        say('=== PHASE 1/%d: the register at %s, the release notes at %s ===' % (PHASES, c.register_ref, notes_ref))
        reg_paths = set(tree_paths(root, c.register_ref))
        bugs = load_register(c.blobs, c.register_ref, reg_paths)
        with tempfile.TemporaryDirectory() as notes:
            c.rel = load_releases(c.blobs, notes_ref, tree_paths(root, notes_ref) if notes_ref != c.register_ref
                                  else reg_paths, notes)
            c.groups = {b['id']: br.status_group(b, c.rel) for b in bugs}
        chosen = sorted(i for i in c.groups if (i in ids if ids else c.groups[i] == group))
        say('  %d entries, %d in %s; finals to %s' % (len(bugs), len(chosen), ', '.join(ids) if ids else group,
                                                         (c.rel['finals'] or ['none'])[-1]))
        c.by_id = {b['id']: b for b in bugs}

        say('=== PHASE 2/%d: the code names of every entry ===' % PHASES)
        c.names = {b['id']: code_names(entry_text(b)) for b in bugs}
        say('  %d names in all' % sum(len(v) for n in c.names.values() for v in n.values()))

        say('=== PHASE 3/%d: what the tree at %s still has ===' % (PHASES, ref))
        paths = tree_paths(root, ref)
        c.by_base = collections.defaultdict(list)
        for p in paths:
            c.by_base[p.rsplit('/', 1)[-1]].append(p)
        c.top = {p.split('/', 1)[0] for p in paths}
        idents = {x for i in chosen for x in c.names[i]['identifiers']}
        files = code_files(root, ref)
        c.hits = find_names(c.blobs, ref, files, idents)
        say('  %d identifiers asked, %d found in %d files of the code (%.1f s)' % (len(idents), len(c.hits), len(files),
                                                                              time.time() - t0))
        c.deleted = deleted_paths(root, ref)
        c.macros = macro_rows(c.blobs, ref, paths)
        c.words = debug_words(c.blobs, ref)
        version = (c.blobs.get('%s:VERSION' % ref) or b'').decode('utf-8', 'replace').strip()

        say('=== PHASE 4/%d: the commits since each look ===' % PHASES)
        c.last = {}
        for i in chosen:
            ls = br.looks(c.by_id[i])
            c.last[i] = ls[-1] if ls else None
        dates = [d for d in (look_date(x) for x in c.last.values()) if d]
        c.log, c.oldest, c.shallow = commit_log(root, ref, min(dates) if dates else None)
        c.touched, c.named_in = collections.defaultdict(list), collections.defaultdict(list)
        for n, one in enumerate(c.log):
            for f in one[3]:
                c.touched[f].append(n)
            # a commit that names the entry counts only when it changed more than the documents (the register's own
            # commits name every entry they file a step on)
            if any(not f.startswith('docs/') and not f.endswith('.md') for f in one[3]):
                for x in one[4]:
                    c.named_in[x].append(n)
        say('  %d commits since %s (history from %s%s)' % (len(c.log), min(dates) if dates else 'the start', c.oldest,
                                                             ', cut by a shallow clone' if c.shallow else ''))
        # a name the line head lacks counts as gone only when the code held it at the entry's last look; else it was
        # never in this history (another project's code, a private tool, a build output, a branch never merged)
        c.at_look, want, look_commit = {}, collections.defaultdict(set), {}
        for i in chosen:
            miss = [n for n in c.names[i]['identifiers'] if n not in c.hits and not record_like(n)]
            words = [n for n in c.names[i]['commands'] if n not in c.words]
            d = look_date(c.last[i])
            if (miss or words) and d:
                if d not in look_commit:
                    look_commit[d] = git(root, 'rev-list', '-1', '--before=%sT23:59:59Z' % d, ref).strip() or None
                if look_commit[d]:
                    want[look_commit[d]].update(miss)
                    c.at_look[i] = look_commit[d]
        held = {lc: names_at(root, c.blobs, lc, ref, names) | {'dbg ' + w for w in debug_words(c.blobs, lc)}
                for lc, names in want.items()}
        c.at_look = {i: held[lc] for i, lc in c.at_look.items()}
        say('  %d names the line head lacks, %d of them held at the last look (%d look commits)' % (
            sum(len(v) for v in want.values()), sum(len(v) for v in held.values()), len(want)))

        say('=== PHASE 5/%d: similar entries ===' % PHASES)
        c.title_words = {i: br.title_words(b.get('title')) for i, b in c.by_id.items()}
        c.by_word = collections.defaultdict(set)
        for i, w in c.title_words.items():
            for x in w:
                c.by_word[x].add(i)
        c.named_by = collections.defaultdict(set)
        for i, n in c.names.items():
            for x in n['files'] + n['identifiers']:
                c.named_by[x].add(i)
        c.places = {i: place_keys(b) for i, b in c.by_id.items()}
        c.by_place = collections.defaultdict(set)
        for i, k in c.places.items():
            for x in k:
                c.by_place[x].add(i)

        say('=== PHASE 6/%d: the work items and macros ===' % PHASES)
        c.items = load_work_items(todo_files) if todo_files else {}
        c.homes = collections.defaultdict(list)
        for item_id, (_, it) in c.items.items():
            for x in item_register(it):
                c.homes[x].append(item_id)
        say('  %d work items from %d files, %d macros' % (len(c.items), len(todo_files), len(c.macros)))

        say('=== PHASE 7/%d: the signals of %d entries ===' % (PHASES, len(chosen)))
        c.today = today or utc_now().date().isoformat()
        out, tick = {}, time.time()
        for n, i in enumerate(chosen, 1):
            out[i] = entry_signals(c, c.by_id[i])
            if time.time() - tick > 5 or n == len(chosen):
                tick = time.time()
                say('  %d / %d entries (%.0f s)' % (n, len(chosen), time.time() - t0))
    finally:
        c.blobs.close()
    clusters = cluster(out)
    counts = {'groups': dict(collections.Counter(c.groups.values())),
              'with_vanished_code': sum(1 for e in out.values() if e['code_counts']['vanished']),
              'all_code_vanished': sum(1 for e in out.values() if e['code_counts']['vanished']
                                       and not e['code_counts']['existing']),
              'with_names_outside_history': sum(1 for e in out.values() if e['code_counts']['outside']),
              'without_code_names': sum(1 for e in out.values() if not e['code_counts']['named']),
              'with_duplicate_candidates': sum(1 for e in out.values() if e['duplicates']),
              'with_commits_since_look': sum(1 for e in out.values() if e['commits']['count']),
              'named_in_commits_since_look': sum(1 for e in out.values() if e['commits']['naming_entry']),
              'with_work_items': sum(1 for e in out.values() if e['todo']),
              'with_umbrella': sum(1 for e in out.values() if e['umbrellas']),
              'in_clusters': sum(len(x['members']) for x in clusters)}
    return {'format': FORMAT, 'written': utc_now().strftime('%Y-%m-%dT%H:%MZ'),
            'ref': ref, 'ref_commit': git(root, 'rev-parse', ref).strip(),
            'register_ref': c.register_ref, 'register_commit': git(root, 'rev-parse', c.register_ref).strip(),
            'notes_ref': notes_ref, 'version': version, 'finals': c.rel['finals'][-(br.STALE_RELEASES + 2):],
            'stale_releases': br.STALE_RELEASES, 'group': None if ids else group, 'count': len(out),
            'history': {'from': c.oldest, 'shallow': c.shallow, 'commits': len(c.log)}, 'counts': counts,
            'seconds': round(time.time() - t0, 1), 'clusters': clusters, 'entries': out}


def cluster(entries):
    """The groups of entries that look like faces of one problem: the connected parts of the graph whose edges are the
    similar pairs scoring CLUSTER_EDGE or more (either side one of ENTRIES), raised for a part over CLUSTER_MAX until
    it falls apart into parts of at most that size; [{members, edges: [[a, b, score]], words}], biggest first."""
    edges = {}
    for i, e in entries.items():
        for s in e['similar']:
            if s['score'] >= CLUSTER_EDGE:
                key = tuple(sorted((i, s['id'])))
                edges[key] = max(edges.get(key, 0), s['score'])

    def parts(es):
        adj = collections.defaultdict(set)
        for a, b in es:
            adj[a].add(b)
            adj[b].add(a)
        seen, out = set(), []
        for start in sorted(adj):
            if start in seen:
                continue
            todo, part = [start], set()
            while todo:
                x = todo.pop()
                if x not in part:
                    part.add(x)
                    todo.extend(adj[x] - part)
            seen |= part
            out.append(part)
        return out
    result, queue = [], [(set(edges), CLUSTER_EDGE)]
    while queue:
        es, line = queue.pop()
        for part in parts(es):
            inner = {k for k in es if k[0] in part and k[1] in part}
            if len(part) > CLUSTER_MAX and line < 1:
                queue.append(({k for k in inner if edges[k] >= line + 0.05}, line + 0.05))
            elif len(part) >= 2:
                result.append({'members': sorted(part), 'edges': [[a, b, edges[(a, b)]] for a, b in sorted(inner)]})
    result.sort(key=lambda x: (-len(x['members']), x['members']))
    return result


def entry_signals(c, b):
    i = b['id']
    names = c.names[i]
    code = {'files': [], 'functions': [], 'cvars': [], 'records': [], 'commands': [], 'macros': []}
    paths = set()
    for name in names['files']:
        exists, where = resolve_file(name, c.by_base, c.top)
        row = {'name': name, 'exists': exists, 'paths': where[:3]}
        if not exists:
            gone = [p for p in c.deleted.get(name.rsplit('/', 1)[-1], []) if '/' not in name or p.endswith(name)]
            row.update(exists=False if gone else None, history='deleted' if gone else 'never in this history',
                       paths=gone[:3])
        code['files'].append(row)
        if exists and len(where) <= 3:
            paths.update(where)
    for name in names['identifiers']:
        found = c.hits.get(name)
        if found:
            kind = 'cvars' if CVAR_RE.match(name) else 'functions'
            files = [p for p, _ in found.most_common()]
            code_only = [p for p in files if not p.startswith('tests/')] or files
            code[kind].append({'name': name, 'exists': True, 'files': len(files), 'paths': code_only[:3]})
            if len(code_only) <= 3:
                paths.update(code_only)
        elif record_like(name):
            code['records'].append({'name': name, 'exists': None})
        else:
            held = name in c.at_look.get(i, ())
            code['cvars' if CVAR_RE.match(name) else 'functions'].append(
                {'name': name, 'exists': False if held else None, 'files': 0, 'paths': [],
                 'history': 'removed since the last look' if held else 'not in the code at the last look'})
    for name in names['commands']:
        there = name in c.words
        code['commands'].append({'name': 'dbg ' + name, 'exists': True if there else False if
                                 'dbg ' + name in c.at_look.get(i, ()) else None})
    for name in names['macros']:
        there = name in c.macros
        gone = not there and any(p.startswith('tests/macros/%s.' % name) for p in
                                 c.deleted.get(name.rsplit('/', 1)[-1] + '.awdbg', []) +
                                 c.deleted.get(name.rsplit('/', 1)[-1] + '.session', []) +
                                 c.deleted.get(name.rsplit('/', 1)[-1] + '.stack', []))
        code['macros'].append({'name': name, 'exists': True if there else False if gone else None})
    every = [x for k in ('files', 'functions', 'cvars', 'commands', 'macros') for x in code[k]]
    counts = {'named': sum(len(v) for v in code.values()), 'existing': sum(1 for x in every if x['exists']),
              'vanished': sum(1 for x in every if x['exists'] is False),
              'outside': sum(1 for x in every if x['exists'] is None), 'records': len(code['records'])}

    last = c.last[i]
    since = look_date(last)
    after = (lambda n: not since or c.log[n][1] >= since)
    picked = sorted({n for p in paths for n in c.touched.get(p, ()) if after(n)})
    per_file = {p: sum(1 for n in c.touched.get(p, ()) if after(n)) for p in sorted(paths)}
    naming = [n for n in c.named_in.get(i, ()) if after(n)]

    def rows(ns):
        return [{'commit': c.log[n][0], 'date': c.log[n][1], 'subject': c.log[n][2][:160]} for n in ns]
    commits = {'since': since, 'count': len(picked), 'per_file': dict(list(per_file.items())[:12]),
               'newest': rows(picked[:NEWEST_COMMITS]), 'naming_entry': rows(naming[:NEWEST_COMMITS + 2]),
               'naming_entry_count': len(naming),
               'history_complete': bool(not c.shallow or (since and c.oldest and c.oldest <= since))}

    mine = c.title_words[i]
    cand = set()
    for w in mine:
        cand |= c.by_word[w]
    shared = collections.defaultdict(list)
    for x in names['files'] + names['identifiers']:
        if len(c.named_by[x]) <= SHARED_MAX:
            for o in c.named_by[x]:
                shared[o].append(x)
    near = collections.defaultdict(list)
    for k in c.places[i]:
        for o in c.by_place[k]:
            near[o].append(k)
    similar = []
    for o in cand | set(shared) | set(near):
        if o == i:
            continue
        ob = c.by_id[o]
        other = c.title_words[o]
        j = len(mine & other) / len(mine | other) if mine and other else 0.0
        same_feature = bool(b.get('feature')) and ob.get('feature') == b.get('feature')
        s = round(0.55 * j + 0.25 * min(1.0, len(shared.get(o, ())) / 2) + 0.1 * bool(near.get(o))
                  + 0.1 * same_feature, 3)
        if s >= SIMILAR_MIN:
            similar.append({'id': o, 'state': ob.get('state'), 'group': c.groups[o], 'archived': ob['archived'],
                            'words': round(j, 3), 'shared': sorted(set(shared.get(o, ())))[:5],
                            'place': sorted(set(near.get(o, ()))), 'same_feature': same_feature, 'score': s,
                            'title': str(ob.get('title'))[:200], 'found_in': ob.get('found_in'),
                            'feature': ob.get('feature')})
    similar.sort(key=lambda x: (-x['score'], x['id']))
    similar = similar[:SIMILAR_KEEP]
    duplicates = [x['id'] for x in similar if x['words'] >= DUPLICATE_WORDS
                  or (x['words'] >= DUPLICATE_WORDS_SHARED and x['shared'])]

    todo = []
    for item_id in sorted(set(c.homes.get(i, [])) | {t for t in (b.get('todo') or []) if t in c.items}):
        fname, it = c.items[item_id]
        kind = 'family-home' if FAMILY_HOME_RE.match(item_id) else 'umbrella' if umbrella(item_id, it) else 'item'
        todo.append({'id': item_id, 'state': it.get('state'), 'priority': it.get('priority'), 'area': it.get('area'),
                     'file': fname, 'register_count': len(item_register(it)), 'kind': kind,
                     'public': str(it.get('public') or '')[:240]})
    macro_naming = sorted(n for n, r in c.macros.items() if i in r['register'] or any(t['id'] in r['todo'] for t in todo
                                                                                      if t['kind'] == 'item'))
    same_feature = sorted(n for n, r in c.macros.items() if b.get('feature') and r['feature'] == b.get('feature'))

    report = b.get('report') if isinstance(b.get('report'), str) else None
    page = {'path': 'docs/' + report if report else None, 'exists': False, 'bytes': 0, 'sha256': None}
    if report:
        data = c.blobs.get('%s:docs/%s' % (c.register_ref, report))
        if data is not None:
            page.update(exists=True, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

    ls_rel = br.releases_without_look(b, c.rel)
    st = br.stale_since(b, c.rel)
    persists = b.get('persists_in') if isinstance(b.get('persists_in'), list) else []
    days = None
    if since:
        try:
            days = (datetime.date.fromisoformat(c.today) - datetime.date.fromisoformat(since)).days
        except ValueError:
            days = None
    links = [{'id': k, 'kind': v.get('kind'), 'why': v.get('why')} for k, v in sorted((b.get('links') or {}).items())
             if isinstance(v, dict)]
    return {
        'id': i, 'title': b.get('title'), 'state': b.get('state'), 'group': c.groups[i], 'archived': b['archived'],
        'family': b.get('family'), 'area': b.get('feature'), 'severity': b.get('severity'),
        'platform': b.get('platform'), 'reported_by': b.get('reported_by'), 'where': b.get('where'),
        'status_text': str(b.get('status') or '')[:600], 'tags': b.get('tags') or [],
        'age': {'first_noticed': {'date': b.get('found_date'), 'version': b.get('found_in')},
                'last_seen_version': persists[-1] if persists else None,
                'last_look': {'date': since, 'version': last.get('version') if last else None,
                              'what': br.look_word(last) if last else None},
                'releases_since_look': len(ls_rel), 'releases': ls_rel[-6:],
                'stale_since': {'date': st[0], 'version': st[1]} if st else None, 'days_since_look': days,
                'sightings': len(b.get('reports') or []), 'returns': len(b.get('reopenings') or [])},
        'code': code, 'code_counts': counts, 'commits': commits,
        'similar': similar, 'duplicates': duplicates,
        'register_links': links, 'related': b.get('related') or [], 'duplicate_of': b.get('duplicate_of'),
        'closure_stages': [s.get('stage') for s in b.get('closure') or [] if isinstance(s, dict)],
        'fix_commit': b.get('fix_commit'), 'fixed_in': b.get('fixed_in'),
        'todo': todo, 'umbrellas': [t['id'] for t in todo if t['kind'] == 'umbrella'],
        'macros': {'naming': macro_naming, 'same_feature': same_feature[:6], 'same_feature_count': len(same_feature)},
        'map': b.get('map'), 'place': sorted(c.places[i]),
        'page': page,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--root', default=str(ROOT), help='the repository (default: this one)')
    ap.add_argument('--ref', default='HEAD', help='the code the entries are judged against (default HEAD)')
    ap.add_argument('--register-ref', help='where the register and its pages are read (default: --ref)')
    ap.add_argument('--notes-ref', help='where the release notes are read, which decide the staleness (default: --ref)')
    ap.add_argument('--todo', nargs='*', default=[], help='work list files (JSON with items holding register lists)')
    ap.add_argument('--ids', help='comma-separated entry ids instead of the group')
    ap.add_argument('--group', default=GROUP, choices=br.STATUS_GROUPS)
    ap.add_argument('--today', help='the day the ages are counted to (YYYY-MM-DD; default today, UTC)')
    ap.add_argument('--out', default='-', help='the JSON file to write (- prints it)')
    a = ap.parse_args(argv)
    ids = [x.strip() for x in a.ids.split(',') if x.strip()] if a.ids else None
    doc = collect(a.root, a.ref, a.register_ref, a.notes_ref, a.todo, ids, a.group, a.today)
    text = json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=False) + '\n'
    if a.out == '-':
        sys.stdout.write(text)
    else:
        Path(a.out).write_text(text, encoding='utf-8', newline='\n')
        c = doc['counts']
        say('wrote %s: %d entries, %d with vanished code names (%d all vanished), %d naming code this history never '
            'held, %d with duplicate candidates, %d with commits since the look, %d without code names (%.0f s)'
            % (a.out, doc['count'], c['with_vanished_code'], c['all_code_vanished'], c['with_names_outside_history'],
               c['with_duplicate_candidates'], c['with_commits_since_look'], c['without_code_names'], doc['seconds']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
