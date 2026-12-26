#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Keep a gallery of your own AmiWind stills and clips: the gallery index (docs/GALLERY.md) that the Toolkit's Gallery
page reads (tools/toolkit_serve.py --gallery INDEX --gallery-media DIR). Python standard library only; ffmpeg, when it is
on the PATH, makes the thumbnails.

One entry per still or clip: WHAT it shows, WHO took it (you, a job, a test run), WHERE in the game (map, interior or
exterior, cell, position, camera facing and tilt, the object clicked), WHY (your task and bug IDs), what is going on, a
short description and links (a receipt, a session log, a source line). WHEN is never typed: the time comes from the clock
(or --epoch), the version from --version or the VERSION file of --repo, the commit from --commit or the HEAD of --repo.

  gallery_index.py add --index INDEX --media-root DIR --media FILE --what TEXT --who NAME --where-map MAP ... --why-todo ID
  gallery_index.py add --index INDEX --media-root DIR --form FORM.json     (one entry, or a list, as JSON; '-' = stdin)
      a batch of files taken at different times: {"forms": [...], "auto": [{"epoch": ..., "version": ...}, ...]}, or
      {"forms": [...], "auto": {"version": ..., "commit": ...}}: one for all, each file with its own time
  gallery_index.py import | autofill | item | receipt | digest ...         filling it from what is there and looking it
      up (tools/gallery_intake.py)
  gallery_index.py check --index INDEX --media-root DIR                    every entry against the format
  gallery_index.py list --index INDEX [--item ID] [--who NAME] [--json]    newest first
  gallery_index.py unindexed --index INDEX --media-root DIR [--days N]     stills and clips without an entry
  gallery_index.py export --index INDEX --media-root DIR --out DIR [--page PAGE.md] [--title TEXT]
      the entries marked for publishing: their files under a public name and their public captions, nothing else

An automated run (a test script, a macro) adds its files with --allow-incomplete: a missing WHAT, WHY or description is
then listed in the entry's "incomplete" field (the page shows "description missing") instead of being refused, and a
missing place is recorded as not known. --update replaces the entry of a file that has one (a run made again).

The "public" block of an entry (a clean caption and a publish mark) is what an export of your chosen entries would
carry; everything else in an entry stays where the index is.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor_read  # noqa: E402  (the format's constants and the media path rules, shared with the page's reader)

FORMAT, SCHEMA = monitor_read.GALLERY_FORMAT, monitor_read.GALLERY_SCHEMA
MEDIA_KINDS = monitor_read.MEDIA_KINDS
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$')
ITEM_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$')
SPACES = ('interior', 'exterior')
LOCK_WAIT_S, LOCK_STALE_S = 60.0, 120.0
THUMB_WIDTH = 320
# the typed fields of an entry (flags and form keys); the automatic ones are 'when', 'id', 'kind', 'bytes', 'sha256',
# 'duration_s', 'thumb', 'added_by'
TYPED = ('media', 'what', 'who', 'where', 'why', 'going_on', 'description', 'links', 'run', 'macro', 'result', 'session',
         'public', 'provenance', 'indexed_by', 'was_unindexed', 'auto_filled')
RUN_TEXT = ('run', 'macro', 'result')
AUTOMATIC = ('when', 'id', 'kind', 'bytes', 'sha256', 'duration_s', 'thumb', 'added_by', 'description_composed',
             'first_indexed_by')
# AN AUTO-FILLER (a tool that makes entries for files that had none, from what is on disk: the folder names, the session's
# logs, the times) marks its entries indexed_by "auto-filler", was_unindexed true and auto_filled {tagger, at, sources:
# {field: how it was found}}. It only ever adds (never --update). A written entry put over one later is indexed_by
# "written" and keeps the history: first_indexed_by "auto-filler", was_unindexed and auto_filled.
INDEXED_BY = ('auto-filler', 'written')
WHERE_TEXT = ('map', 'map_file', 'scene', 'space', 'master', 'cell', 'region', 'clicked', 'screen', 'none', 'from')
WHERE_NUM = ('facing', 'tilt')
WHERE_XYZ = ('global', 'local')
BATCH_AUTO = ('epoch', 'stamp', 'version', 'version_from', 'build', 'commit', 'commit_from')
UNKNOWN = 'N/A'   # a field the records do not know, written as such (an import of older files); never composed into text


class Refused(ValueError):
    pass


def stamp(epoch):
    """Local time with its date and offset, and UTC with its date: '2026-12-10 22:25 +0200 / 2026-12-10 20:25 UTC'."""
    return '%s / %s UTC' % (time.strftime('%Y-%m-%d %H:%M %z', time.localtime(epoch)),
                            time.strftime('%Y-%m-%d %H:%M', time.gmtime(epoch)))


def repo_head(repo):
    """The commit checked out in REPO (a clone or a worktree), read from its .git files (no git needed), or None."""
    repo = Path(repo)
    git = repo / '.git'
    try:
        if git.is_file():
            text = git.read_text(encoding='utf-8').strip()
            if not text.startswith('gitdir:'):
                return None
            git = Path(local_path(text[len('gitdir:'):].strip(), repo))
            if not git.is_absolute():
                git = (repo / git).resolve()
        head = (git / 'HEAD').read_text(encoding='utf-8').strip()
        if re.fullmatch(r'[0-9a-f]{40}', head):
            return head
        if not head.startswith('ref:'):
            return None
        ref = head[4:].strip()
        common = git
        if (git / 'commondir').is_file():
            common = (git / (git / 'commondir').read_text(encoding='utf-8').strip()).resolve()
        for base in (git, common):
            if (base / ref).is_file():
                return (base / ref).read_text(encoding='utf-8').strip()
        packed = common / 'packed-refs'
        if packed.is_file():
            for line in packed.read_text(encoding='utf-8').splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[1] == ref:
                    return parts[0]
    except OSError:
        return None
    return None


def local_path(text, near):
    """A path written by another system as this one sees it: a Windows drive path in a .git file read inside a Linux
    container is looked for under /<drive>/ (the usual mount of a drive), when NEAR itself lives there."""
    m = re.match(r'^([A-Za-z]):[\\/](.*)$', text)
    if m and os.name != 'nt' and str(near).startswith('/'):
        return '/%s/%s' % (m.group(1).lower(), m.group(2).replace('\\', '/'))
    return text


def repo_version(repo):
    try:
        return (Path(repo) / 'VERSION').read_text(encoding='utf-8').strip() or None
    except OSError:
        return None


def roots_of(root):
    """{'' : the main media folder, NAME: an extra folder} from a folder, a dict, or a list of DIR / NAME=DIR values."""
    if isinstance(root, dict):
        out = dict(root)
    elif isinstance(root, (list, tuple)):
        main, named = monitor_read.media_roots(root)
        out = dict(named, **({'': main} if main else {}))
    else:
        out = {'': root}
    return {k: _real_root(str(v)) for k, v in out.items() if v}


_REAL_ROOTS = {}


def _real_root(path):
    """A media folder resolved once per run (an import resolves every record against the same folders; on a shared or
    network drive each resolve is a round trip per path part)."""
    if path not in _REAL_ROOTS:
        _REAL_ROOTS[path] = Path(path).resolve()
    return _REAL_ROOTS[path]


def real_path(p, dirs=None):
    """P resolved (links followed, '..' gone). With DIRS, a dict kept for ONE run of many files (an import), each folder
    is resolved once and only the file itself is looked at again: on a shared or network drive a resolve is a round trip
    per path part. A long-running caller passes none, so a folder changed into a link is never seen stale."""
    if dirs is None or p.name in ('', '.', '..'):
        return p.resolve()
    parent = str(p.parent)
    real = dirs.get(parent)
    if real is None:
        real = dirs[parent] = p.parent.resolve()
    q = real / p.name
    return q.resolve() if q.is_symlink() else q


def resolve_in(target, root, dirs=None):
    """(the path as the index writes it: relative to its folder, '@NAME/' first for an extra folder; the file), for a
    TARGET inside one of the media folders (absolute, or relative to the main one); None when it is in none of them.
    DIRS: real_path's cache for one run."""
    roots = roots_of(root)
    p = Path(target)
    if not p.is_absolute():
        if '' not in roots:
            return None
        p = roots[''] / p
    p = real_path(p, dirs)
    for name in sorted(roots, key=lambda n: (n != '', n)):
        base = roots[name]
        if base in p.parents:
            rel = p.relative_to(base).as_posix()
            return ('@%s/%s' % (name, rel) if name else rel), p
    return None


def media_rel(media, root):
    """MEDIA (absolute, or relative to the main media folder) as the index names it (relative to the media folder that
    holds it); Refused when it is outside every media folder, is not a still or a clip, or does not exist."""
    found = resolve_in(media, root)
    if found is None:
        raise Refused('the media file %s is not inside the media folder %s' % (
            media, ', '.join(str(v) for v in roots_of(root).values())))
    rel, p = found
    if not p.is_file():
        raise Refused('the media file %s does not exist' % p)
    try:
        monitor_read.gallery_parts(rel)
    except monitor_read.Refused:
        # written as Python writes it, so a character that does not show (a carriage return in the name) is seen
        raise Refused("the media path %r has a name the gallery cannot serve (letters, digits, spaces and . _ + = , @ ( ) [ ] ' ~ & -)"
                      % rel)
    if p.suffix.lower() not in MEDIA_KINDS:
        raise Refused('%s is not a still or a clip (%s)' % (rel, ', '.join(sorted(MEDIA_KINDS))))
    return rel, p


def link_of(link, root):
    """A link as stored: {'label', 'path'} for a file inside the media folder (the page shows it), else {'label', 'ref'}."""
    if isinstance(link, str):
        label, sep, target = link.partition('=')
        link = {'label': label.strip(), 'target': target.strip()} if sep else {'label': 'link', 'target': link}
    if not isinstance(link, dict):
        raise Refused('a link is LABEL=TARGET or an object')
    label = str(link.get('label') or 'link')[:120]
    target = link.get('path') or link.get('target') or link.get('ref')
    if not isinstance(target, str) or not target.strip():
        raise Refused('the link %r has no target' % label)
    if link.get('ref') and not link.get('path') and not link.get('target'):
        return {'label': label, 'ref': target[:400]}
    try:
        found = resolve_in(target, root)
        if found and found[1].is_file():
            monitor_read.gallery_parts(found[0])
            return {'label': label, 'path': found[0]}
    except (OSError, ValueError, monitor_read.Refused):
        pass
    return {'label': label, 'ref': target[:400]}


def _xyz(value):
    if isinstance(value, str):
        value = [v for v in re.split(r'[\s,]+', value.strip()) if v]
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise Refused('a position is three numbers x y z')
    try:
        return [round(float(v), 2) for v in value]
    except (TypeError, ValueError):
        raise Refused('a position is three numbers x y z')


def clean_where(where):
    if not isinstance(where, dict):
        raise Refused('where is an object')
    out = {}
    for k, v in where.items():
        if v in (None, '', []):
            continue
        if k in WHERE_XYZ:
            out[k] = _xyz(v)
        elif k in WHERE_NUM:
            try:
                out[k] = round(float(v), 1)
            except (TypeError, ValueError):
                raise Refused('where.%s is a number of degrees' % k)
        elif k in WHERE_TEXT:
            out[k] = str(v)[:400]
        else:
            raise Refused('where has no field %r (fields: %s)' % (k, ', '.join(WHERE_TEXT + WHERE_NUM + WHERE_XYZ)))
    if out.get('space') and out['space'] not in SPACES:
        raise Refused('where.space is interior or exterior')
    return out


def clean_why(why):
    if not isinstance(why, dict):
        raise Refused('why is an object')
    out = {}
    for k in ('todo', 'register'):
        ids = why.get(k) or []
        ids = [x.strip() for x in (ids.split(',') if isinstance(ids, str) else ids) if isinstance(x, str) and x.strip()]
        bad = [x for x in ids if not ITEM_RE.match(x)]
        if bad:
            raise Refused('why.%s: not an ID: %s' % (k, ', '.join(bad)))
        if ids:
            out[k] = ids
    if why.get('note'):
        out['note'] = str(why['note'])[:400]
    unknown = set(why) - {'todo', 'register', 'note'}
    if unknown:
        raise Refused('why has no field %s (fields: todo, register, note)' % ', '.join(sorted(unknown)))
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def thumbnail(ffmpeg, src, dest, kind, at='1'):
    """A small JPEG of a still, or of a clip's frame at AT seconds (its first frame when it is shorter); True when made."""
    if not ffmpeg:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.stem + '.part.jpg')
    for seek in (['-ss', at] if kind == 'clip' else []), []:
        cmd = [ffmpeg, '-loglevel', 'error', '-y'] + seek + ['-i', str(src), '-frames:v', '1', '-vf',
                                                            'scale=%d:-2' % THUMB_WIDTH, '-q:v', '5', str(tmp)]
        try:
            done = subprocess.run(cmd, capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return False
        if done.returncode == 0 and tmp.is_file() and tmp.stat().st_size > 0:
            os.replace(tmp, dest)
            return True
        if kind != 'clip':
            break
    return False


def clip_seconds(ffmpeg, src):
    probe = shutil.which('ffprobe') if ffmpeg else None
    if not probe:
        return None
    try:
        done = subprocess.run([probe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)],
                              capture_output=True, text=True, timeout=60)
        return round(float(done.stdout.strip()), 2) if done.returncode == 0 and done.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _place_words(where):
    if where.get('cell') or where.get('map') or where.get('scene'):
        first = where.get('cell') or where.get('map') or where.get('scene')
        rest = [where[k] for k in ('region',) if where.get(k) and where[k] != first]
        words = ', '.join([first] + rest)
        if where.get('clicked'):
            words += ', at %s' % where['clicked']
        return words
    none = where.get('none') or ''
    return '' if none.startswith(UNKNOWN) else none


def compose_description(entry):
    """A description in the guide's pattern, from the structured fields: 'WHAT, taken to GOING ON for IDS; PLACE; WHO's
    session.' (docs/GALLERY_INDEX.md "The description"). Never empty."""
    why = entry.get('why') or {}
    ids = (why.get('todo') or []) + (why.get('register') or [])
    head = entry.get('what') or ('A clip' if entry.get('kind') == 'clip' else 'A still')
    purpose = (entry.get('going_on') or '').strip().rstrip('.')
    if purpose and ids:
        head += ', taken to %s for %s' % (purpose[0].lower() + purpose[1:], ', '.join(ids))
    elif purpose:
        head += ', taken to %s' % (purpose[0].lower() + purpose[1:])
    elif ids:
        head += ', taken for %s' % ', '.join(ids)
    parts = [head]
    place = _place_words(entry.get('where') or {})
    if place:
        parts.append(place)
    session = entry.get('session') or {}
    maker = entry.get('who') if entry.get('who') != UNKNOWN else ''
    maker = maker or ''
    if entry.get('run') or session.get('id'):
        run = entry.get('run') or session.get('id')
        parts.append('%s\'s session %s' % (maker, run) if maker else 'session %s' % run)
    elif maker:
        parts.append('taken by %s' % maker)
    return '; '.join(p for p in parts if p) + '.'


def make_entry(form, root, auto, allow_incomplete=False):
    """One entry from FORM (the typed fields) and AUTO (the automatic ones: epoch, stamp, version, build, commit,
    commit_from, added_by); Refused when a required field is missing (or, with ALLOW_INCOMPLETE, listed as incomplete)."""
    if not isinstance(form, dict):
        raise Refused('an entry form is a JSON object')
    typed_auto = sorted(set(form) & set(AUTOMATIC))
    if typed_auto:
        raise Refused('automatic fields are never typed: %s' % ', '.join(typed_auto))
    unknown = sorted(set(form) - set(TYPED))
    if unknown:
        raise Refused('unknown fields: %s (typed fields: %s)' % (', '.join(unknown), ', '.join(TYPED)))
    if not form.get('media'):
        raise Refused('no media file')
    rel, path = media_rel(form['media'], root)
    incomplete = []
    entry = {'media': rel, 'kind': MEDIA_KINDS[path.suffix.lower()]}
    for k in ('what', 'who', 'going_on', 'description') + RUN_TEXT:
        v = form.get(k)
        if isinstance(v, str) and v.strip():
            entry[k] = v.strip()[:4000 if k not in RUN_TEXT else 200]
    if not entry.get('who'):
        raise Refused('no who (the person, job or run that took it)')
    where = clean_where(form.get('where') or {})
    if not any(where.get(k) for k in ('map', 'cell', 'scene', 'none')):
        if not allow_incomplete:
            raise Refused('no where: give the map (or cell or scene), or where.none with the reason it has no place')
        where['none'] = where.get('none') or UNKNOWN + ': no place was recorded for this file'
        incomplete.append('where')
    entry['where'] = where
    why = clean_why(form.get('why') or {})
    if not (why.get('todo') or why.get('register')):
        if not allow_incomplete:
            raise Refused('no why: give at least one task (why.todo) or bug (why.register) ID')
        incomplete.append('why')
    entry['why'] = why
    if not entry.get('what'):
        if not allow_incomplete:
            raise Refused('no what: say what it shows')
        incomplete.append('what')
    entry['links'] = [link_of(x, root) for x in form.get('links') or []]
    session = form.get('session')
    if session:
        if isinstance(session, str):
            session = {'id': session}
        if not isinstance(session, dict) or set(session) - {'id', 'folder'}:
            raise Refused('session is {"id": ..., "folder": ...}')
        out = {}
        if session.get('id'):
            out['id'] = str(session['id'])[:200]
        if session.get('folder'):
            found = resolve_in(session['folder'], root)
            out['folder'] = found[0] if found else str(session['folder'])[:400]
        entry['session'] = out
    public = form.get('public')
    if public:
        if not isinstance(public, dict) or set(public) - {'caption', 'publish'}:
            raise Refused('public is {"caption": ..., "publish": true|false}')
        if public.get('publish') and not str(public.get('caption') or '').strip():
            raise Refused('an entry marked for publishing needs its public caption')
        entry['public'] = {'caption': str(public.get('caption') or '').strip()[:1000], 'publish': public.get('publish') is True}
    provenance = form.get('provenance')
    if provenance:
        if not isinstance(provenance, dict) or set(provenance) - {'by', 'confidence', 'group', 'flags', 'sources'}:
            raise Refused('provenance is {"by", "confidence", "group", "flags": [...], "sources": {field: text}}')
        out = {k: str(provenance[k])[:200] for k in ('by', 'confidence', 'group') if provenance.get(k)}
        flags = provenance.get('flags') or []
        if not isinstance(flags, list):
            raise Refused('provenance.flags is a list')
        if flags:
            out['flags'] = [str(f)[:80] for f in flags][:20]
        sources = provenance.get('sources') or {}
        if not isinstance(sources, dict):
            raise Refused('provenance.sources is an object')
        if sources:
            out['sources'] = {str(k)[:40]: str(v)[:600] for k, v in list(sources.items())[:30]}
        entry['provenance'] = out
    by = form.get('indexed_by')
    if by is not None:
        if by not in INDEXED_BY:
            raise Refused('indexed_by is one of %s' % ', '.join(INDEXED_BY))
        entry['indexed_by'] = by
    if form.get('was_unindexed') is not None:
        if not isinstance(form['was_unindexed'], bool):
            raise Refused('was_unindexed is true or false')
        entry['was_unindexed'] = form['was_unindexed']
    filled = form.get('auto_filled')
    if filled:
        if not isinstance(filled, dict) or set(filled) - {'tagger', 'at', 'sources'} or \
                not isinstance(filled.get('sources') or {}, dict):
            raise Refused('auto_filled is {"tagger": ..., "at": ..., "sources": {field: how it was found}}')
        if by != 'auto-filler':
            raise Refused('auto_filled is written only with indexed_by "auto-filler"')
        out = {k: str(filled[k])[:200] for k in ('tagger', 'at') if filled.get(k)}
        if filled.get('sources'):
            out['sources'] = {str(k)[:40]: str(v)[:300] for k, v in list(filled['sources'].items())[:30]}
        entry['auto_filled'] = out
    if by == 'auto-filler' and not entry.get('auto_filled'):
        raise Refused('an auto-filler entry names its tagger, its run and the source of each field (auto_filled)')
    if not entry.get('description'):
        # the description is the page's main text; without a typed one it is written from the structured fields in the
        # guide's pattern (what it shows, what it was for, where, which job or session made it)
        entry['description'] = compose_description(entry)
        entry['description_composed'] = True
        if not entry.get('what') and 'description' not in incomplete:
            incomplete.append('description')
    if incomplete:
        entry['incomplete'] = incomplete
    now = time.time()
    epoch = float(auto.get('epoch') or now)
    when = {'epoch': round(epoch, 3), 'stamp': auto.get('stamp') or stamp(epoch), 'media_epoch': round(path.stat().st_mtime, 3)}
    if abs(epoch - now) > 1:
        when['added'] = stamp(now)
    for k in ('version', 'version_from', 'build', 'commit', 'commit_from'):
        if auto.get(k):
            when[k] = str(auto[k])[:200]
    entry['when'] = when
    entry['bytes'] = path.stat().st_size
    entry['sha256'] = sha256(path)
    entry['added_by'] = str(auto.get('added_by') or 'gallery_index.py')[:120]
    return entry, path


def empty_index():
    return {'format': FORMAT, 'schema': SCHEMA, 'entries': []}


def read_index(index):
    index = Path(index)
    if not index.is_file():
        return empty_index()
    data = json.loads(index.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('format') != FORMAT or data.get('schema') != SCHEMA or \
            not isinstance(data.get('entries'), list):
        raise Refused('%s is not a %s index of schema %d' % (index, FORMAT, SCHEMA))
    return data


class Lock:
    """INDEX.lock, made exclusively, held for a whole read-change-write; a lock older than LOCK_STALE_S is taken over."""

    def __init__(self, index):
        self.path = Path(str(index) + '.lock')

    def __enter__(self):
        start = time.time()
        self.path.parent.mkdir(parents=True, exist_ok=True)     # a new gallery: its folder is made by the first add
        while True:
            try:
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, ('%d %f\n' % (os.getpid(), time.time())).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE_S:
                        print('gallery_index: taking over a stale lock %s' % self.path, file=sys.stderr)
                        os.replace(self.path, str(self.path) + '.stale')
                        continue
                except OSError:
                    continue
                if time.time() - start > LOCK_WAIT_S:
                    raise Refused('%s is held by another writer' % self.path)
                time.sleep(0.2)

    def __exit__(self, *exc):
        try:
            os.unlink(self.path)
        except OSError:
            pass


def write_index(index, data):
    index = Path(index)
    index.parent.mkdir(parents=True, exist_ok=True)
    tmp = index.with_name(index.name + '.tmp-%d' % os.getpid())
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, index)


def new_id(epoch, rel):
    return 'g%s-%s' % (time.strftime('%Y%m%dT%H%M%S', time.gmtime(epoch)), hashlib.sha256(
        ('%s %f' % (rel, epoch)).encode()).hexdigest()[:6])


def known_media(index):
    """The media paths INDEX has entries for (an empty set without an index)."""
    return {e.get('media') for e in read_index(index)['entries'] if isinstance(e, dict)}


def add(index, root, forms, auto, allow_incomplete=False, update=False, ffmpeg=None, thumbs=True, skip_existing=False,
        keep_going=False):
    """Add FORMS (a list of typed-field dicts) to INDEX under its lock; [(entry, 'added'|'updated'|'skipped'|'refused')].
    AUTO is one dict of automatic fields for all, or a list with one per form (a batch of files taken at different
    times). Every form is checked before anything is written: one refusal writes nothing, unless KEEP_GOING, which lists
    a refused form as ({'media', 'error'}, 'refused') and adds the others. SKIP_EXISTING leaves a file that has an entry as
    it is (an import run again adds nothing twice)."""
    index = Path(index)
    autos = auto if isinstance(auto, list) else [auto] * len(forms)
    if len(autos) != len(forms):
        raise Refused('one set of automatic fields per form')
    known = known_media(index) if skip_existing else set()
    made, out, todo = [], [], []
    for f, a in zip(forms, autos):
        if skip_existing and isinstance(f, dict) and isinstance(f.get('media'), str):
            try:
                rel = media_rel(f['media'], root)[0]
            except Refused:
                rel = None
            if rel in known:
                out.append(({'media': rel}, 'skipped'))
                continue
        todo.append((f, a))

    def make_one(fa):
        try:
            return make_entry(fa[0], root, fa[1], allow_incomplete), None
        except (Refused, OSError) as e:
            return None, e

    # the files are read (their SHA-256) on every core at once; the entries keep the forms' order
    with concurrent.futures.ThreadPoolExecutor(max(1, min(len(todo), os.cpu_count() or 1))) as pool:
        results = list(pool.map(make_one, todo))
    for (f, _), (got, err) in zip(todo, results):
        if err is None:
            made.append(got)
        elif not keep_going:
            raise err
        else:
            out.append(({'media': f.get('media') if isinstance(f, dict) else None, 'error': str(err)}, 'refused'))
    with Lock(index):
        data = read_index(index)
        by_media = {e.get('media'): i for i, e in enumerate(data['entries']) if isinstance(e, dict)}
        seen = set()
        for entry, _ in list(made):
            if entry['media'] in seen:
                if keep_going:
                    made.remove((entry, _))
                    out.append(({'media': entry['media'], 'error': 'given twice'}, 'refused'))
                    continue
                raise Refused('%s is given twice' % entry['media'])
            seen.add(entry['media'])
            if entry['media'] in by_media and not update:
                if skip_existing:
                    made.remove((entry, _))
                    out.append(({'media': entry['media']}, 'skipped'))
                    continue
                raise Refused('%s has an entry already (%s); --update replaces it' % (
                    entry['media'], data['entries'][by_media[entry['media']]].get('id')))
        for entry, path in made:
            old = by_media.get(entry['media'])
            entry_id = data['entries'][old].get('id') if old is not None else None
            entry_id = entry_id if isinstance(entry_id, str) and ID_RE.match(entry_id) else new_id(entry['when']['epoch'], entry['media'])
            entry = dict({'id': entry_id}, **entry)
            prev = data['entries'][old] if old is not None and isinstance(data['entries'][old], dict) else {}
            if entry.get('indexed_by') == 'auto-filler' and prev and prev.get('indexed_by') != 'auto-filler':
                raise Refused('%s has a written entry (%s): the auto-filler never replaces one' % (entry['media'], entry_id))
            if prev and entry.get('indexed_by') != 'auto-filler' and \
                    'auto-filler' in (prev.get('indexed_by'), prev.get('first_indexed_by')):
                # written over an auto-filled entry: it is written now, and keeps how it was first indexed
                entry['indexed_by'] = 'written'
                entry['first_indexed_by'] = 'auto-filler'
                for k in ('was_unindexed', 'auto_filled'):
                    if k in prev and k not in entry:
                        entry[k] = prev[k]
            if entry['kind'] == 'clip':
                seconds = clip_seconds(ffmpeg, path)
                if seconds is not None:
                    entry['duration_s'] = seconds
            entry['thumb'] = None
            if thumbs and thumbnail(ffmpeg, path, index.parent / 'thumbs' / (entry_id + '.jpg'), entry['kind']):
                entry['thumb'] = 'thumbs/%s.jpg' % entry_id
            if old is None:
                data['entries'].append(entry)
                by_media[entry['media']] = len(data['entries']) - 1
                out.append((entry, 'added'))
            else:
                data['entries'][old] = entry
                out.append((entry, 'updated'))
        if made:
            write_index(index, data)
    return out


def fill_thumbs(index, root, ffmpeg, limit=None, jobs=None, every=200):
    """Make the missing thumbnails, newest entries first (LIMIT at most), JOBS at once (default: every core), recorded in
    the index under the lock every EVERY thumbnails and at the end; the number made. A thumbnail left by a run that
    stopped before recording it is recorded, not made again."""
    if not ffmpeg:
        return 0
    rows = [e for e in listing(index) if not e.get('thumb') and e.get('id') and e.get('media')]
    rows = rows[:limit] if limit else rows

    def one(e):
        try:
            path = media_rel(e['media'], root)[1]
        except (Refused, OSError):
            return None
        dest = Path(index).parent / 'thumbs' / (e['id'] + '.jpg')
        if dest.is_file() and dest.stat().st_size > 0:
            return e['id']
        return e['id'] if thumbnail(ffmpeg, path, dest, e.get('kind')) else None

    def record(ids):
        want = set(ids)
        with Lock(index):
            data = read_index(index)
            for entry in data['entries']:
                if isinstance(entry, dict) and entry.get('id') in want:
                    entry['thumb'] = 'thumbs/%s.jpg' % entry['id']
            write_index(index, data)

    made, pending = 0, []
    with concurrent.futures.ThreadPoolExecutor(max(1, jobs or os.cpu_count() or 1)) as pool:
        for got in pool.map(one, rows):
            if got:
                pending.append(got)
                made += 1
            if len(pending) >= every:
                record(pending)
                pending = []
    if pending:
        record(pending)
    return made


# ---- the posters: one cached preview picture per still and clip (TOOLKIT-PROGRESS-GALLERY-73) ---------------------------
# The Gallery page shows only pictures in its table, never a live video (a page with hundreds of video players decodes a
# frame only for the rows on screen and drops it again when they scroll away). Each still and clip gets a small JPEG in
# the index's thumbs folder, named by monitor_read.poster_name (its path, size and time), which the server sends with a
# long cache time; a file without one shows a placeholder until it is made.

def poster(ffmpeg, src, dest, kind):
    """A poster for SRC at DEST: a still scaled to THUMB_WIDTH (with Pillow when it is installed, else ffmpeg), a clip's
    frame at half a second (its first frame when it is shorter); True when made."""
    if kind == 'still':
        try:
            from PIL import Image  # optional: the standard route is ffmpeg
        except ImportError:
            Image = None
        if Image is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.stem + '.part.jpg')
            try:
                with Image.open(src) as im:
                    im.thumbnail((THUMB_WIDTH, THUMB_WIDTH * 8))
                    im.convert('RGB').save(tmp, 'JPEG', quality=80)
                os.replace(tmp, dest)
                return True
            except Exception:  # noqa: BLE001 - a picture Pillow cannot read goes to ffmpeg
                pass
    return thumbnail(ffmpeg, src, dest, kind, at='0.5')


_SCANS = {}


def scan_media(root):
    """{media path: (file, bytes, time)} of every still and clip under the media folders. One scan per folder for the
    life of the process: a second call (a --watch round) lists again only the folders that changed, one stat per
    folder (monitor_read.MediaScan)."""
    files = {}
    for name, folder in roots_of(root).items():
        if not folder.is_dir():
            continue
        scan = _SCANS.setdefault(str(folder), monitor_read.MediaScan(folder))
        for rel, size, mtime in scan.files():
            files[('@%s/' % name if name else '') + rel] = (folder / rel, size, mtime)
    return files


def posters_key(index, files):
    """What a watching posters run compares between its rounds: the index file's size and write time, the thumbs
    folder's write time (a poster made or moved out changes it) and every still and clip's path, size and time. The same
    key as the last round = nothing new to make, so the round is left out: the rule of the Toolkit server's own preview
    thread (toolkit_serve posters_round). Without it a watching run planned and checked every file of the gallery on
    every round (28,659 files, about 82 s a round, for no new poster; GALLERY-POSTERS-FULL-RESCAN-77)."""
    def stat(path):
        try:
            st = Path(path).stat()
        except OSError:
            return None
        return (st.st_size, st.st_mtime_ns)
    return (stat(index), stat(Path(index).parent / 'thumbs'),
            hash(frozenset((rel, size, mtime) for rel, (_, size, mtime) in files.items())))


def poster_plan(index, root, days=monitor_read.UNINDEXED_DAYS, now=None, files=None):
    """[(poster name, file, kind, media path)] for every still and clip under the media folders, in the order the page
    shows them first: the files without an entry changed in the last DAYS days (newest first), the entries (newest
    first), then every other file (newest first). FILES ({media path: (file, bytes, time)}) is a scan made already (the
    Toolkit server's own, which it keeps for the page, or a watching run's, scan_media): the folders are then not listed
    again."""
    now = time.time() if now is None else now
    if files is None:
        files = scan_media(root)
    try:
        entries = sorted((e for e in listing(index) if isinstance(e.get('media'), str)),
                         key=lambda e: -float(((e.get('when') or {}).get('epoch')) or 0))
    except (Refused, OSError, ValueError):
        entries = []
    known = {e['media'] for e in entries}
    since = now - days * 86400
    loose = sorted((r for r in files if r not in known), key=lambda r: -files[r][2])
    order = [r for r in loose if files[r][2] >= since] + [e['media'] for e in entries] + \
        [r for r in loose if files[r][2] < since]
    plan, seen = [], set()
    for rel in order:
        if rel in seen or rel not in files:
            continue
        seen.add(rel)
        path, size, mtime = files[rel]
        kind = monitor_read.MEDIA_KINDS.get(path.suffix.lower())
        if kind:
            plan.append((monitor_read.poster_name(rel, size, mtime), path, kind, rel))
    return plan


def read_failed_posters(folder):
    """{poster name: {"media", "kind"}} of the files no poster could be made of (monitor_read.POSTERS_FAILED)."""
    try:
        data = json.loads((Path(folder) / monitor_read.POSTERS_FAILED).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if monitor_read.POSTER_NAME.match(k) and isinstance(v, dict)} \
        if isinstance(data, dict) else {}


def fill_posters(index, root, ffmpeg, limit=None, jobs=None, report=None, days=monitor_read.UNINDEXED_DAYS, skip=(),
                 retry=False, files=None):
    """Make the missing posters in the page's order (LIMIT at most), JOBS at once (default: every core), leaving out the
    names in SKIP and, unless RETRY, the ones that failed before (the thumbs folder's POSTERS_FAILED list, which a file
    leaves when it is changed: its poster name changes with its size and time); (made, already there, failed
    [(media path, kind, poster name)]). Every failure is kept in that list for the page ("cannot be read"); a name made
    since leaves it. REPORT(done, total, made) is called every 200 files. FILES: a scan made already (poster_plan)."""
    folder = Path(index).parent / 'thumbs'
    folder.mkdir(parents=True, exist_ok=True)
    have = {e.name for e in os.scandir(folder)}
    before = read_failed_posters(folder)
    plan = poster_plan(index, root, days, files=files)
    todo = [p for p in plan if p[0] not in have and p[0] not in skip and (retry or p[0] not in before)]
    todo = todo[:limit] if limit else todo
    made, failed = 0, []

    def one(p):
        return p, poster(ffmpeg, p[1], folder / p[0], p[2])
    with concurrent.futures.ThreadPoolExecutor(max(1, jobs or os.cpu_count() or 1)) as pool:
        for n, (p, ok) in enumerate(pool.map(one, todo), 1):
            if ok:
                made += 1
            else:
                failed.append((p[3], p[2], p[0]))
            if report and n % 200 == 0:
                report(n, len(todo), made)
    now_have = {e.name for e in os.scandir(folder)}
    planned = {p[0] for p in plan}
    after = {k: v for k, v in before.items() if k not in now_have and k in planned}
    after.update({name: {'media': rel, 'kind': kind} for rel, kind, name in failed})
    if after != before:
        tmp = folder / (monitor_read.POSTERS_FAILED + '.part')
        tmp.write_text(json.dumps(after, indent=1, sort_keys=True), encoding='utf-8', newline='\n')
        os.replace(tmp, folder / monitor_read.POSTERS_FAILED)
    return made, sum(1 for p in plan if p[0] in have), failed


def check(index, root):
    """Every problem of INDEX: the format, each entry's required fields and media, duplicate IDs and media."""
    problems = []
    try:
        data = read_index(index)
    except (Refused, ValueError, OSError) as e:
        return ['the index: %s' % e]
    reader = reader_of(index, root)
    ids, media = {}, {}
    for n, e in enumerate(data['entries']):
        row = reader.row(e, n)
        name = row.get('id') or '#%d' % n
        if row.get('error'):
            problems.append('%s: %s' % (name, row['error']))
        if not isinstance(e, dict):
            continue
        if not isinstance(e.get('id'), str) or not ID_RE.match(e['id']):
            problems.append('%s: no valid id' % name)
        if e.get('id') in ids:
            problems.append('%s: the id is used twice' % name)
        ids[e.get('id')] = n
        if e.get('media') in media:
            problems.append('%s: %s has two entries' % (name, e.get('media')))
        media[e.get('media')] = n
        if isinstance(e.get('public'), dict) and e['public'].get('publish') and not e['public'].get('caption'):
            problems.append('%s: marked for publishing without a public caption' % name)
    return problems


def listing(index, item=None, who=None):
    data = read_index(index)
    rows = [e for e in data['entries'] if isinstance(e, dict)]
    if item:
        rows = [e for e in rows if item in ((e.get('why') or {}).get('todo') or []) + ((e.get('why') or {}).get('register') or [])]
    if who:
        rows = [e for e in rows if e.get('who') == who]
    rows.sort(key=lambda e: -float(((e.get('when') or {}).get('epoch')) or 0))
    return rows


def reader_of(index, root):
    roots = roots_of(root)
    return monitor_read.Gallery(index, roots.get(''), {k: v for k, v in roots.items() if k})


def unindexed(index, root, days):
    """The stills and clips of the main media folder without an entry (the page's "Unindexed" rows)."""
    main = roots_of(root).get('')
    if main is None:
        raise Refused('unindexed needs the main media folder')
    files = monitor_read.MediaScan(main).files()
    return reader_of(index, root).unindexed(files, known_media(index), days)


EXPORT_FORMAT = 'amiwind-gallery-export'
EXPORT_MANIFEST = 'gallery-export.json'
EXPORT_START, EXPORT_END = '<!-- gallery export start -->', '<!-- gallery export end -->'


def export_name(entry, prefix='amiwind'):
    """An exported file's public name: PREFIX-v<version>-<the caption's first words>-<6 hex digits of the entry id>.ext.
    Nothing of the private path travels."""
    version = str((entry.get('when') or {}).get('version') or 'unknown').lstrip('v')
    words = re.sub(r'[^a-z0-9]+', '-', entry['public']['caption'].lower()).strip('-')[:48].strip('-') or 'still'
    version = re.sub(r'[^A-Za-z0-9.-]+', '-', version)
    key = str(entry.get('id') or entry.get('media') or '')
    return '%s-v%s-%s-%s%s' % (prefix, version, words, hashlib.sha1(key.encode('utf-8')).hexdigest()[:6],
                               Path(str(entry.get('media') or '')).suffix.lower())


def export(index, root, out, page=None, title=None, prefix='amiwind'):
    """THE PUBLIC SIDE OF A PRIVATE GALLERY: the entries marked for publishing (public.publish true, with a caption) are
    copied into OUT under a public name (export_name), with OUT/gallery-export.json (format amiwind-gallery-export: per
    file its caption, kind, version, size and SHA-256, nothing else of the entry) and, with PAGE, a Markdown section of
    their captions and pictures between the export markers (written again on every export; the rest of the page is kept).
    A file already there with the same content is left; one with other content is refused, never overwritten.
    Returns [(entry id, public name, 'copied' or 'same')], newest first."""
    g = reader_of(index, root)
    picked = [e for e in read_index(index)['entries']
              if isinstance(e, dict) and isinstance(e.get('public'), dict) and e['public'].get('publish') is True]
    for e in picked:
        if not str(e['public'].get('caption') or '').strip():
            raise Refused('%s: marked for publishing without a public caption' % e.get('id'))
    picked.sort(key=lambda e: -float(((e.get('when') or {}).get('epoch')) or 0))
    out = Path(out)
    plan = []
    for e in picked:
        src = g.media_file(str(e.get('media') or ''))
        dest = out / export_name(e, prefix)
        if dest.exists() and sha256(dest) != sha256(src):
            raise Refused('%s is there with other content: not overwritten (nothing was copied)' % dest)
        plan.append((e, src, dest))
    out.mkdir(parents=True, exist_ok=True)
    done, manifest = [], []
    for e, src, dest in plan:
        how = 'same' if dest.exists() else 'copied'
        if how == 'copied':
            tmp = dest.with_name(dest.name + '.part')
            shutil.copyfile(src, tmp)
            os.replace(tmp, dest)
        done.append((e.get('id'), dest.name, how))
        manifest.append({'file': dest.name, 'kind': e.get('kind'), 'caption': e['public']['caption'].strip(),
                         'version': (e.get('when') or {}).get('version'), 'bytes': dest.stat().st_size,
                         'sha256': sha256(dest)})
    tmp = out / (EXPORT_MANIFEST + '.part')
    tmp.write_text(json.dumps({'format': EXPORT_FORMAT, 'schema': 1, 'files': manifest}, indent=1) + '\n',
                   encoding='utf-8', newline='\n')
    os.replace(tmp, out / EXPORT_MANIFEST)
    if page:
        page = Path(page)
        lines = [EXPORT_START, '## %s' % (title or 'From the gallery'), '']
        for m in manifest:
            link = os.path.relpath(out / m['file'], page.parent).replace(os.sep, '/')
            caption = m['caption'].replace('\n', ' ')
            if m['kind'] == 'clip':
                lines += ['[%s (video)](%s)' % (caption.replace(']', ')'), link), '']
            else:
                lines += ['![%s](%s)' % (caption.replace(']', ')'), link), '', caption, '']
        lines.append(EXPORT_END)
        text = page.read_text(encoding='utf-8') if page.is_file() else ''
        section = '\n'.join(lines)
        if EXPORT_START in text and EXPORT_END in text:
            head, rest = text.split(EXPORT_START, 1)
            text = head + section + rest.split(EXPORT_END, 1)[1]
        else:
            text = (text.rstrip('\n') + '\n\n' if text.strip() else '') + section + '\n'
        tmp = page.with_name(page.name + '.part')
        tmp.write_text(text, encoding='utf-8', newline='\n')
        os.replace(tmp, page)
    return done


def file_autos(forms, common, root):
    """One auto object per form from one for all (COMMON: version, version_from, build, commit, commit_from): each with
    its file's own time (when it was written; now when the file cannot be read)."""
    if set(common) - set(BATCH_AUTO):
        raise Refused('an auto object holds only %s' % ', '.join(BATCH_AUTO))
    shared = {k: v for k, v in common.items() if k not in ('epoch', 'stamp') and v not in (None, '')}
    out = []
    for f in forms:
        found = resolve_in(f.get('media'), root) if isinstance(f, dict) and isinstance(f.get('media'), str) else None
        try:
            t = found[1].stat().st_mtime if found else time.time()
        except OSError:
            t = time.time()
        out.append(dict(shared, epoch=round(t, 3), stamp=stamp(t)))
    return out


def form_from_flags(a):
    where = {k: getattr(a, 'where_' + k) for k in WHERE_TEXT + WHERE_NUM + WHERE_XYZ if getattr(a, 'where_' + k, None) is not None}
    form = {'media': a.media, 'what': a.what, 'who': a.who, 'going_on': a.going_on, 'description': a.description,
            'run': a.run, 'macro': a.macro, 'result': a.result, 'where': where,
            'why': {'todo': a.why_todo or [], 'register': a.why_register or [], 'note': a.why_note},
            'links': a.link or []}
    if a.session_id or a.session_folder:
        form['session'] = {k: v for k, v in (('id', a.session_id), ('folder', a.session_folder)) if v}
    if a.public_caption or a.publish:
        form['public'] = {'caption': a.public_caption or '', 'publish': bool(a.publish)}
    form['why'] = {k: v for k, v in form['why'].items() if v}
    return {k: v for k, v in form.items() if v not in (None, '', [], {})}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    ad = sub.add_parser('add', help='add stills and clips')
    ad.add_argument('--index', required=True, type=Path)
    ad.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR',
                    help='the folder every still and clip must be inside; repeat as NAME=DIR for extra folders '
                         '(their files are named @NAME/... in the index; the server takes the same --gallery-media)')
    ad.add_argument('--form', help='a JSON file (or - for stdin) with one entry\'s typed fields, or a list of them')
    ad.add_argument('--media', help='the still or clip (inside --media-root)')
    ad.add_argument('--what', help='what it shows (the feature, the action)')
    ad.add_argument('--who', help='who took it: you, a job, a test run')
    ad.add_argument('--going-on', help='what is going on, one or two lines')
    ad.add_argument('--description', help='a short description')
    ad.add_argument('--run', help='the id of the automated run that took it')
    ad.add_argument('--macro', help='the id of the macro or script that run played')
    ad.add_argument('--result', help='the run\'s result as the run states it (pass, fail, ...)')
    ad.add_argument('--session-id', help='the session it came from')
    ad.add_argument('--session-folder', help='the session\'s folder (inside --media-root: its files are linked)')
    for k in WHERE_TEXT:
        ad.add_argument('--where-' + k.replace('_', '-'), dest='where_' + k)
    for k in WHERE_NUM:
        ad.add_argument('--where-' + k, dest='where_' + k, type=float, help='degrees')
    for k in WHERE_XYZ:
        ad.add_argument('--where-' + k, dest='where_' + k, help='"x y z"')
    ad.add_argument('--why-todo', action='append', help='a task ID (repeat for more)')
    ad.add_argument('--why-register', action='append', help='a bug ID (repeat for more)')
    ad.add_argument('--why-note')
    ad.add_argument('--link', action='append', help='LABEL=FILE or LABEL=reference (repeat for more)')
    ad.add_argument('--public-caption', help='the clean caption an export would carry')
    ad.add_argument('--publish', action='store_true', help='mark the entry for an export (needs --public-caption)')
    ad.add_argument('--allow-incomplete', action='store_true',
                    help='an automated run: list a missing what, why, place or description as incomplete instead of refusing')
    ad.add_argument('--update', action='store_true', help='replace the entry of a file that has one')
    ad.add_argument('--skip-existing', action='store_true', help='leave a file that has an entry as it is (no refusal)')
    ad.add_argument('--keep-going', action='store_true', help='with --form: list a refused entry and add the others')
    ad.add_argument('--epoch', type=float, help='the time of the entry (default: now)')
    ad.add_argument('--stamp', help='the time as text (default: local and UTC from the clock)')
    ad.add_argument('--version', help='the AmiWind version shown (default: the VERSION file of --repo)')
    ad.add_argument('--build', help='the build it was taken on')
    ad.add_argument('--commit', help='the commit (default: the HEAD of --repo)')
    ad.add_argument('--commit-from', help='where the commit was read')
    ad.add_argument('--repo', type=Path, help='a checkout: its VERSION file and its HEAD fill --version and --commit')
    ad.add_argument('--added-by', default='gallery_index.py add')
    ad.add_argument('--ffmpeg', default=None, help='ffmpeg for the thumbnails (default: ffmpeg on the PATH)')
    ad.add_argument('--no-thumbs', action='store_true')
    ck = sub.add_parser('check', help='check every entry against the format')
    ck.add_argument('--index', required=True, type=Path)
    ck.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR')
    ls = sub.add_parser('list', help='the entries, newest first')
    ls.add_argument('--index', required=True, type=Path)
    ls.add_argument('--item')
    ls.add_argument('--who')
    ls.add_argument('--json', action='store_true')
    th = sub.add_parser('thumbs', help='make the missing thumbnails, newest entries first')
    th.add_argument('--index', required=True, type=Path)
    th.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR')
    th.add_argument('--limit', type=int)
    th.add_argument('--jobs', type=int, help='thumbnails made at once (default: every core)')
    th.add_argument('--ffmpeg', default=None)
    po = sub.add_parser('posters', help='make the missing preview pictures of every still and clip, in the page\'s order')
    po.add_argument('--index', required=True, type=Path)
    po.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR')
    po.add_argument('--limit', type=int)
    po.add_argument('--jobs', type=int, help='posters made at once (default: every core)')
    po.add_argument('--ffmpeg', default=None)
    po.add_argument('--watch', type=float, metavar='SECONDS', help='look again every SECONDS for new files (until stopped)')
    po.add_argument('--retry-failed', action='store_true', help='try the files no poster could be made of again')
    un = sub.add_parser('unindexed', help='stills and clips without an entry')
    un.add_argument('--index', required=True, type=Path)
    un.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR')
    un.add_argument('--days', type=float, default=monitor_read.UNINDEXED_DAYS)
    un.add_argument('--json', action='store_true')
    ex = sub.add_parser('export', help='copy the entries marked for publishing, with their public captions only')
    ex.add_argument('--index', required=True, type=Path)
    ex.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR')
    ex.add_argument('--out', required=True, type=Path, help='the folder the files and gallery-export.json go into')
    ex.add_argument('--page', type=Path, help='a Markdown page: its export section is written again (the rest is kept)')
    ex.add_argument('--title', help='the heading of that section (default "From the gallery")')
    ex.add_argument('--prefix', default='amiwind', help='the start of every exported file name')
    # run as a script, this module is __main__: tools/gallery_intake.py's own "import gallery_index" is given this same
    # module, so a refusal it raises is the Refused caught below (never a second copy of the module and its classes)
    sys.modules.setdefault('gallery_index', sys.modules[__name__])
    import gallery_intake       # import, autofill, item, receipt, digest (tools/gallery_intake.py)
    gallery_intake.add_commands(sub)
    a = p.parse_args(argv)
    try:
        if a.cmd in gallery_intake.COMMANDS:
            return gallery_intake.run(a)
        if a.cmd == 'add':
            autos = None
            if a.form:
                raw = sys.stdin.read() if a.form == '-' else Path(a.form).read_text(encoding='utf-8')
                forms = json.loads(raw)
                if isinstance(forms, dict) and 'forms' in forms:
                    # a batch of files taken at different times: {"forms": [...], "auto": [...]}, one object of automatic
                    # fields (epoch, stamp, version, version_from, build, commit, commit_from) per form, over the flags
                    autos, forms = forms.get('auto'), forms['forms']
                    if isinstance(autos, dict) and isinstance(forms, list):
                        # one auto object for all (a session's files: its image's version and commit): each file then
                        # takes its own time, the moment it was written
                        autos = file_autos(forms, autos, a.media_root)
                    if not isinstance(forms, list) or not isinstance(autos, list) or len(autos) != len(forms):
                        raise Refused('a batch is {"forms": [...], "auto": [...]} with one auto object per form, or one '
                                      'for all')
                    for x in autos:
                        if not isinstance(x, dict) or set(x) - set(BATCH_AUTO):
                            raise Refused('an auto object holds only %s' % ', '.join(BATCH_AUTO))
                forms = forms if isinstance(forms, list) else [forms]
                if a.media:
                    raise Refused('give --form or --media, not both')
            else:
                if not a.media:
                    raise Refused('give --media FILE (or --form)')
                forms = [form_from_flags(a)]
            auto = {'epoch': a.epoch, 'stamp': a.stamp, 'version': a.version or (repo_version(a.repo) if a.repo else None),
                    'build': a.build, 'commit': a.commit or (repo_head(a.repo) if a.repo else None),
                    'commit_from': a.commit_from or ('the HEAD of %s' % a.repo.name if a.repo and not a.commit else None),
                    'added_by': a.added_by}
            if autos is not None:
                auto = [dict(auto, **{k: v for k, v in x.items() if v not in (None, '')}) for x in autos]
            ffmpeg = a.ffmpeg or shutil.which('ffmpeg')
            if not ffmpeg and not a.no_thumbs:
                print('note: no ffmpeg on the PATH: no thumbnails (the page shows the files themselves)', flush=True)
            done = add(a.index, a.media_root, forms, auto, a.allow_incomplete, a.update, ffmpeg, not a.no_thumbs,
                       a.skip_existing, a.keep_going)
            for entry, how in done:
                if how == 'skipped':
                    print('GALLERY SKIPPED %s (has an entry)' % entry['media'])
                    continue
                if how == 'refused':
                    print('GALLERY REFUSED %s: %s' % (entry.get('media'), entry.get('error')))
                    continue
                print('GALLERY %s %s %s %s%s%s' % (how.upper(), entry['id'], entry['kind'], entry['media'],
                                                    ' thumb' if entry.get('thumb') else '',
                                                    ' INCOMPLETE ' + ','.join(entry['incomplete']) if entry.get('incomplete') else ''))
            return 0
        if a.cmd == 'check':
            problems = check(a.index, a.media_root)
            for line in problems:
                print('PROBLEM ' + line)
            n = len(read_index(a.index)['entries']) if a.index.is_file() else 0
            print('gallery check: %d entries, %d problems' % (n, len(problems)))
            return 1 if problems else 0
        if a.cmd == 'list':
            rows = listing(a.index, a.item, a.who)
            if a.json:
                print(json.dumps(rows, indent=1))
            else:
                for e in rows:
                    w = e.get('when') or {}
                    print('%s  %s  %-5s  %s  %s  [%s]' % (w.get('stamp', '?'), e.get('id'), e.get('kind'), e.get('media'),
                                                         e.get('what') or '(no what)', ','.join(
                                                             ((e.get('why') or {}).get('todo') or []) +
                                                             ((e.get('why') or {}).get('register') or []))))
                print('%d entries' % len(rows))
            return 0
        if a.cmd == 'thumbs':
            ffmpeg = a.ffmpeg or shutil.which('ffmpeg')
            if not ffmpeg:
                raise Refused('no ffmpeg on the PATH')
            print('gallery thumbs: %d made' % fill_thumbs(a.index, a.media_root, ffmpeg, a.limit, a.jobs))
            return 0
        if a.cmd == 'posters':
            ffmpeg = a.ffmpeg or shutil.which('ffmpeg')
            if not ffmpeg:
                raise Refused('no ffmpeg on the PATH')
            retry = a.retry_failed
            last = None                 # the key after the last round (posters_key): unchanged = the round is left out
            while True:
                t0 = time.time()
                files = scan_media(a.media_root)
                if a.watch and last is not None and posters_key(a.index, files) == last:
                    time.sleep(a.watch)
                    continue
                made, there, failed = fill_posters(a.index, a.media_root, ffmpeg, a.limit, a.jobs, lambda n, total, m: print(
                    'gallery posters: %d of %d done, %d made' % (n, total, m), flush=True), retry=retry, files=files)
                print('gallery posters: %d made, %d were there, %d failed (%.0f s)' % (made, there, len(failed), time.time() - t0),
                      flush=True)
                for rel, kind, name in failed:
                    print('POSTER FAILED %s %s' % (kind, rel), flush=True)
                retry = False           # a watching run tries a failed file again only when it changes
                if not a.watch:
                    return 1 if failed and not made and not there else 0
                last = posters_key(a.index, files)   # taken after the round, so its own posters do not start another
                time.sleep(a.watch)
        if a.cmd == 'unindexed':
            u = unindexed(a.index, a.media_root, a.days)
            if a.json:
                print(json.dumps(u, indent=1))
            else:
                for f in u['files']:
                    print('UNINDEXED %s %s %s' % (stamp(f['mtime']), f['kind'], f['media']))
                print('%d unindexed in the last %g days (%d older)' % (u['total'], u['days'], u['older']))
            return 0
        if a.cmd == 'export':
            if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,30}', a.prefix):
                raise Refused('--prefix is lower-case letters, digits and -')
            done = export(a.index, a.media_root, a.out, a.page, a.title, a.prefix)
            for entry_id, name, how in done:
                print('EXPORTED %s %s (%s)' % (entry_id, name, how))
            print('gallery export: %d files (%d copied) into %s' % (len(done), sum(h == 'copied' for _, _, h in done), a.out))
            return 0
    except (Refused, ValueError, OSError) as e:
        print('REFUSED: %s' % e, file=sys.stderr)
        return 2
    return 2


if __name__ == '__main__':
    sys.exit(main())
