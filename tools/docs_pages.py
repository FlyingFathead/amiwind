#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The kind of every public page, and the check that keeps a page which says what the project is now from going stale.

config/docs-pages.json lists every public page (README.md and every Markdown page under docs/, the per-entry bug pages
and the per-version release notes as two groups of globs) once, with its kind:

  generated  written whole by a tool from data; the named test compares it with a fresh render, so it cannot fall behind
  current    hand-written, says what the project is today; its Last updated line may not name a version older than the
             previous release (the release before the newest one), and a sentence that names the newest or latest
             release must name the newest one
  reference  hand-written, says how something works; kept by the change that touches its subject
  history    a record of an earlier state; frozen; says so at its top, or sits in one of the folders of records

A listed path beats a glob; a page must match exactly one entry. An entry may name `tool`, a script of the repository
that writes the page (generated) or a block of it (any other kind).

Commands (run from the repository root, or pass --root):
  check            the schema, every page listed once, every listed page present, every tool and test present, every
                   current page's Last updated line, every history page's marker; exit 1 on a problem
  report           the counts by kind and every hand-written page with its version and how many releases behind it is
  inventory [OUT]  the same as a Markdown table (to OUT, or to the screen)

The release list is read from the repository: docs/releases/notes/RELEASE-vX.Y.Z.md, final releases only. Nothing here
names a version. Standard library only.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
CONFIG = 'config/docs-pages.json'
SCHEMA = 1
KINDS = ('generated', 'current', 'reference', 'history')
RELEASE_NOTE = re.compile(r'^RELEASE-v(\d+)\.(\d+)\.(\d+)\.md$')
LAST_UPDATED = re.compile(r'^_Last updated with AmiWind v?(\d+)\.(\d+)\.(\d+)(?:-[\w.]+)?\b[^\n]*_\s*$', re.M)
NEWEST_CLAIM = re.compile(r'\b(?:latest|newest) release(?:\s+is|:)?[\s*_\[]{0,6}v(\d+)\.(\d+)\.(\d+)\b', re.I)
HISTORY_WORDS = re.compile(r'histor|superseded|archive|kept as|frozen|record of', re.I)
HEAD_LINES = 40


def public_pages(root):
    """Every public page: README.md and every Markdown file under docs/, as paths with forward slashes."""
    root = Path(root)
    found = []
    if (root / 'README.md').is_file():
        found.append('README.md')
    docs = root / 'docs'
    for folder, dirs, files in os.walk(docs):
        dirs[:] = sorted(d for d in dirs if d not in ('.git', '__pycache__'))
        for name in sorted(files):
            if name.endswith('.md'):
                found.append(Path(folder, name).relative_to(root).as_posix())
    return sorted(found)


def releases(root):
    """The final releases, oldest first, as (major, minor, patch)."""
    notes = Path(root) / 'docs' / 'releases' / 'notes'
    out = []
    if notes.is_dir():
        for p in notes.iterdir():
            m = RELEASE_NOTE.match(p.name)
            if m:
                out.append(tuple(int(x) for x in m.groups()))
    return sorted(out)


def load(root):
    return json.loads((Path(root) / CONFIG).read_text(encoding='utf-8'))


def glob_match(pattern, path):
    """A glob where ** crosses folders and * and ? stay inside one."""
    regex = ''
    i = 0
    while i < len(pattern):
        if pattern.startswith('**/', i):
            regex += '(?:.*/)?'
            i += 3
        elif pattern.startswith('**', i):
            regex += '.*'
            i += 2
        elif pattern[i] == '*':
            regex += '[^/]*'
            i += 1
        elif pattern[i] == '?':
            regex += '[^/]'
            i += 1
        else:
            regex += re.escape(pattern[i])
            i += 1
    return re.fullmatch(regex, path) is not None


def problems_schema(doc):
    out = []
    if doc.get('schema') != SCHEMA:
        out.append('%s: schema must be %d' % (CONFIG, SCHEMA))
    if not isinstance(doc.get('entries'), list) or not doc.get('entries'):
        return out + ['%s: entries must be a non-empty list' % CONFIG]
    for i, e in enumerate(doc['entries']):
        name = e.get('path') or e.get('glob') or 'entry %d' % i
        if ('path' in e) == ('glob' in e):
            out.append('%s: an entry has exactly one of path and glob' % name)
        if e.get('kind') not in KINDS:
            out.append('%s: kind must be one of %s' % (name, ', '.join(KINDS)))
        extra = set(e) - {'path', 'glob', 'kind', 'tool', 'command', 'check', 'about', 'group'}
        if extra:
            out.append('%s: unknown field %s' % (name, ', '.join(sorted(extra))))
        if e.get('kind') == 'generated':
            if not e.get('tool'):
                out.append('%s: a generated page names the tool that writes it' % name)
            if not e.get('check'):
                out.append('%s: a generated page names the test module that compares it with a fresh render' % name)
        if e.get('kind') in ('current', 'history') and e.get('check'):
            out.append('%s: only a generated page names a check' % name)
    for folder in doc.get('frozen_folders', []):
        if not folder.endswith('/'):
            out.append('frozen folder %s must end with a slash' % folder)
    return out


def entry_of(doc, page):
    """(entry, problem): the one entry of a page; a listed path beats globs."""
    exact = [e for e in doc['entries'] if e.get('path') == page]
    if len(exact) > 1:
        return None, '%s: listed %d times' % (page, len(exact))
    if exact:
        return exact[0], None
    hits = [e for e in doc['entries'] if 'glob' in e and glob_match(e['glob'], page)]
    if len(hits) > 1:
        return None, '%s: matched by %d globs (%s)' % (page, len(hits), ', '.join(e['glob'] for e in hits))
    if hits:
        return hits[0], None
    return None, None


def top_of(text):
    """The top of a page: its first lines, and the lines after the contents list when the page has one."""
    lines = text.splitlines()
    n = HEAD_LINES
    for i, line in enumerate(lines):
        if line.strip() == '<!-- contents end -->':
            n = max(n, i + 1 + 8)
            break
    return '\n'.join(lines[:n])


def version_of(text):
    m = LAST_UPDATED.search(text[:4000])
    return tuple(int(x) for x in m.groups()) if m else None


def behind(version, rels):
    """How many final releases are newer than the version a page names."""
    return sum(1 for r in rels if r > version)


def check(root=ROOT):
    root = Path(root)
    try:
        doc = load(root)
    except (OSError, ValueError) as err:
        return ['%s: cannot be read: %s' % (CONFIG, err)]
    out = problems_schema(doc)
    if out:
        return out
    pages = public_pages(root)
    rels = releases(root)
    previous = rels[-2] if len(rels) >= 2 else None
    used = set()
    for page in pages:
        entry, problem = entry_of(doc, page)
        if problem:
            out.append(problem)
            continue
        if entry is None:
            out.append('%s: a public page that is in no entry of %s: add it with its kind' % (page, CONFIG))
            continue
        used.add(id(entry))
        text = (root / page).read_text(encoding='utf-8', errors='replace')
        kind = entry['kind']
        if kind == 'current':
            v = version_of(text)
            if v is None:
                out.append('%s: a current page carries a "Last updated with AmiWind vX" line under its title' % page)
            elif previous and v < previous:
                out.append('%s: a current page, last updated with v%s, is behind the previous release v%s: bring it '
                           'up to date, or, if it only says how something works, list it as reference'
                           % (page, '.'.join(map(str, v)), '.'.join(map(str, previous))))
            elif rels:
                for m in NEWEST_CLAIM.finditer(text):
                    named = tuple(int(x) for x in m.groups())
                    if named != rels[-1]:
                        out.append('%s: a current page that names v%s as the newest release, which is v%s (%s)'
                                   % (page, '.'.join(map(str, named)), '.'.join(map(str, rels[-1])),
                                      ' '.join(m.group(0).split())))
                        break
        elif kind == 'history':
            frozen = any(page.startswith(f) for f in doc.get('frozen_folders', []))
            head = top_of(text)
            if not frozen and not HISTORY_WORDS.search(head):
                out.append('%s: a history page says so at its top (or sits in %s)'
                           % (page, ', '.join(doc.get('frozen_folders', []))))
    for e in doc['entries']:
        if 'path' in e and not (root / e['path']).is_file():
            out.append('%s: listed in %s but not a page of the repository' % (e['path'], CONFIG))
        elif 'glob' in e and id(e) not in used:
            out.append('%s: a glob that matches no page' % e['glob'])
        if e.get('tool') and not (root / e['tool']).is_file():
            out.append('%s: names the tool %s, which does not exist' % (e.get('path') or e.get('glob'), e['tool']))
        if e.get('check') and not (root / 'tests' / ('%s.py' % e['check'])).is_file():
            out.append('%s: names the test tests/%s.py, which does not exist' % (e.get('path') or e.get('glob'), e['check']))
    return out


def rows(root=ROOT):
    """(page, kind, tool, version or None, releases behind or None, pages) for every public page; a group of pages
    (the bug pages, the release notes) is one row."""
    root = Path(root)
    doc = load(root)
    rels = releases(root)
    out = []
    groups = {}
    for page in public_pages(root):
        entry, _ = entry_of(doc, page)
        if entry is None:
            out.append((page, 'unlisted', None, None, None, 1))
        elif entry.get('group'):
            groups[id(entry)] = (entry, groups.get(id(entry), (entry, 0))[1] + 1)
        else:
            v = version_of((root / page).read_text(encoding='utf-8', errors='replace'))
            out.append((page, entry['kind'], entry.get('tool'), v, behind(v, rels) if v else None, 1))
    for entry, count in groups.values():
        out.append(('%s (%d pages: %s)' % (entry['glob'], count, entry['group']), entry['kind'], entry.get('tool'), None, None, count))
    return sorted(out)


def fmt(v):
    return 'v' + '.'.join(map(str, v)) if v else 'none'


def report(root=ROOT):
    root = Path(root)
    rs = rows(root)
    rels = releases(root)
    lines = ['public pages: %d' % sum(r[5] for r in rs)]
    for kind in KINDS + ('unlisted',):
        lines.append('  %-10s %d' % (kind, sum(r[5] for r in rs if r[1] == kind)))
    lines.append('newest release: %s; previous: %s' % (fmt(rels[-1]) if rels else 'none',
                                                       fmt(rels[-2]) if len(rels) > 1 else 'none'))
    for kind in ('current', 'reference'):
        lines.append('')
        lines.append('%s pages, newest line first:' % kind)
        sel = sorted((r for r in rs if r[1] == kind), key=lambda r: (r[3] is None, r[3] and tuple(-x for x in r[3]), r[0]))
        for page, _, tool, v, b, _n in sel:
            lines.append('  %-52s %-9s %s' % (page, fmt(v), 'no line' if v is None else '%d releases behind' % b))
    return '\n'.join(lines) + '\n'


def inventory(root=ROOT):
    root = Path(root)
    rs = rows(root)
    rels = releases(root)
    out = ['# Public page inventory', '',
           'Generated by `tools/docs_pages.py inventory` from `%s`. Newest release %s.' % (CONFIG, fmt(rels[-1]) if rels else 'none'),
           '', '| Kind | Pages |', '| --- | --- |']
    for kind in KINDS:
        out.append('| %s | %d |' % (kind, sum(r[5] for r in rs if r[1] == kind)))
    out += ['', '| Page | Kind | Tool | Last updated | Releases behind |', '| --- | --- | --- | --- | --- |']
    for page, kind, tool, v, b, _n in rs:
        out.append('| %s | %s | %s | %s | %s |' % (page, kind, tool or '', fmt(v) if v else '', b if b is not None else ''))
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('command', choices=('check', 'report', 'inventory'))
    ap.add_argument('out', nargs='?')
    ap.add_argument('--root', default=str(ROOT))
    args = ap.parse_args(argv)
    if args.command == 'check':
        problems = check(args.root)
        for p in problems:
            print('docs pages: ' + p)
        print('docs pages: %s' % ('%d problems' % len(problems) if problems else 'ok'))
        return 1 if problems else 0
    text = report(args.root) if args.command == 'report' else inventory(args.root)
    if args.out:
        Path(args.out).write_text(text, encoding='utf-8', newline='\n')
    else:
        sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
