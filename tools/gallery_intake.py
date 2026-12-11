#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Filling a gallery index from what is already on disk, and reading it back for one task or bug (docs/GALLERY_INDEX.md,
"Filling it from what is there" and "Looking it up"). Python standard library only. The commands are those of
tools/gallery_index.py:

  import RECORDS.jsonl ...   older stills and clips from records kept beside them: one JSON object per line, each field
                             {"value": ..., "source": where it was read}, "N/A" where no record knows it
  autofill [--write]         an entry for every still and clip without one, from its path, the session's own files beside
                             it, the jobs and builds a hints file names (by folder name and by time) and git; marked
                             indexed_by "auto-filler", every field with how it was found
  item ID                    the stills and clips of a task or bug: the count, then one person's first, each with what it
                             shows, its place and its file
  receipt TEXT               the stills and clips a text (a report, a receipt) names that have no entry (exit 1)
  digest --out DIR           one Markdown page per version: per still or clip what it shows, where and for which IDs, for
                             a plain text search; written only when the index changed
"""
import calendar
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gallery_index  # noqa: E402
import map_files  # noqa: E402
import monitor_read  # noqa: E402

NA = gallery_index.UNKNOWN
MEDIA_SUFFIXES = tuple(monitor_read.MEDIA_KINDS)
ITEM_RE = gallery_index.ITEM_RE
COMMANDS = ('import', 'autofill', 'item', 'receipt', 'digest', 'settings')


def known(v):
    if v is None or v == [] or v == {}:
        return False
    if isinstance(v, str):
        t = v.strip()
        return bool(t) and not t.upper().startswith('N/A')
    return True


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def norm_version(v):
    m = re.match(r'^v?(\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?)', str(v or '').strip())
    return 'v' + m.group(1) if m else None


# ---- the records -------------------------------------------------------------------------------------------------------

def val(rec, k):
    f = rec.get(k)
    return f.get('value') if isinstance(f, dict) else f


def src(rec, k):
    f = rec.get(k)
    return str(f.get('source') or '') if isinstance(f, dict) else ''


def local_epoch(date, clock):
    """DATE and CLOCK (HH:MM:SS) of this machine's local time (the TZ environment variable) as an epoch."""
    return time.mktime(time.strptime(date + ' ' + clock, '%Y-%m-%d %H:%M:%S'))


def parse_when(text):
    """(epoch, how) from a record's time: the file time when one is given (the moment the file was written), else the
    leading date and time (with its offset, or local), else (None, None)."""
    text = str(text or '')
    ft = re.search(r'file time (\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})', text)
    if ft:
        return local_epoch(ft.group(1), ft.group(2)), 'the file time'
    m = re.match(r'^\s*(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)\s*(Z|[+-]\d{2}:?\d{2})?', text)
    if not m:
        return None, None
    clock = m.group(2) if m.group(2).count(':') == 2 else m.group(2) + ':00'
    how = re.search(r'\(([^)]*)\)', text)
    how = how.group(1) if how else 'the recorded time'
    off = m.group(3)
    if not off:
        return local_epoch(m.group(1), clock), how
    utc = calendar.timegm(time.strptime(m.group(1) + ' ' + clock, '%Y-%m-%d %H:%M:%S'))
    if off == 'Z':
        return utc, how
    sign = -1 if off[0] == '-' else 1
    digits = off[1:].replace(':', '')
    return utc - sign * (int(digits[:2]) * 3600 + int(digits[2:]) * 60), how


def parse_where(text):
    """The place fields a record's place text names ('map id X; local XYZ 1 2 3; facing 90; ...'); the parts it gives N/A
    are left out; no map, cell or scene: none."""
    out = {}
    if known(text):
        for part in str(text).split(';'):
            p = part.strip()
            m = re.match(r'^(start map|map id|place|cell|region|local xyz|global xyz|interior/exterior|facing|tilt|clicked object)\s+(.*)$',
                         p, re.I)
            if not m or not known(m.group(2)):
                continue
            key, v = m.group(1).lower(), m.group(2).strip()
            if key == 'start map':
                f = re.match(r'^(.*?)\s*\((.*)\)\s*$', v)
                if not out.get('map'):
                    out['map'] = f.group(1) if f else v
                if f and not out.get('map_file'):
                    out['map_file'] = f.group(2)
                out['from'] = 'the session\'s start map'
            elif key == 'map id':
                out['map'] = v
            elif key in ('place', 'cell'):
                out['cell'] = v
            elif key == 'region':
                out['region'] = v
            elif key in ('local xyz', 'global xyz'):
                nums = re.findall(r'-?\d+(?:\.\d+)?', v)
                if len(nums) == 3:
                    out[key.split()[0]] = ' '.join(nums)
            elif key == 'interior/exterior':
                if v.lower() in ('interior', 'exterior'):
                    out['space'] = v.lower()
            elif key in ('facing', 'tilt'):
                n = re.match(r'^-?\d+(?:\.\d+)?', v)
                if n:
                    out[key] = float(n.group(0))
            elif key == 'clicked object':
                out['clicked'] = v
    if not any(out.get(k) for k in ('map', 'cell', 'scene')):
        out['none'] = 'N/A: no record gives the place'
    return out


def parse_ids(v):
    items = v if isinstance(v, list) else str(v or '').split(',')
    return [x.strip() for x in items if isinstance(x, str) and known(x) and ITEM_RE.match(x.strip())]


def link_list(v):
    items = v if isinstance(v, list) else ([v] if known(v) else [])
    return [str(x) for x in items if known(x)]


def record_to_form(rec, file_name, root, copies_from=(), by='records', dirs=None):
    """(form, auto, epoch, note) for one record; form None and the note when it cannot go in. A record of a file in an
    extra media folder named in COPIES_FROM (pictures received elsewhere and kept in the main folder too) is entered
    under its copy in the main media folder when one of its links names one; the received file is kept as a link. A
    record's own "by" names who wrote it (the entry's provenance); else BY and the record file's name. DIRS: the
    folder cache of one run (gallery_index.real_path)."""
    roots = gallery_index.roots_of(root)
    near = roots.get('') or next(iter(roots.values()), Path('/'))

    def here(p):
        return gallery_index.local_path(str(p), near)
    media = val(rec, 'media')
    if not known(media) or Path(str(media)).suffix.lower() not in MEDIA_SUFFIXES:
        return None, None, None, 'not a still or a clip: %s' % media
    media = given = here(media)
    links = [here(x) for x in link_list(val(rec, 'links'))]
    found = gallery_index.resolve_in(media, roots, dirs)
    if found and found[0].startswith('@') and found[0][1:].split('/', 1)[0] in copies_from:
        for x in links:
            got = gallery_index.resolve_in(x, roots, dirs) if Path(x).suffix.lower() in MEDIA_SUFFIXES else None
            if got and not got[0].startswith('@') and got[1].is_file():
                links = [media] + [y for y in links if y not in (x, media)]
                media = x
                break
    if not Path(media).is_file():
        return None, None, None, 'no such file: %s' % media
    epoch, how = parse_when(val(rec, 'when'))
    if epoch is None or how == 'the file time':
        # the file's own time is read from the file (an absolute time: no zone to guess)
        epoch, how = os.stat(media).st_mtime, 'the file time' if how == 'the file time' else 'the file time, read at the import'
    form = {'media': media, 'who': str(val(rec, 'who')).strip() if known(val(rec, 'who')) else NA}
    if known(val(rec, 'what')):
        form['what'] = str(val(rec, 'what'))
    if known(val(rec, 'description')):
        form['description'] = str(val(rec, 'description'))
    form['where'] = parse_where(val(rec, 'where'))
    ids = parse_ids(val(rec, 'why'))
    if ids:
        form['why'] = {'todo': ids}
    form['links'] = [{'label': Path(x.replace('\\', '/')).name or 'link', 'target': x} for x in links]
    sources = {}
    for k in ('media', 'when', 'version', 'build', 'commit', 'what', 'who', 'where', 'why', 'description', 'links', 'group'):
        s = src(rec, k)
        v = val(rec, k)
        if k in ('when', 'where', 'version', 'why') and known(v):
            s = '%s; as recorded: %s' % (s, v)
        if s:
            sources[k] = s
    if media != given:
        sources['media'] = sources.get('media', '') + '; entered under its kept copy, the received file is a link'
    sources['when'] = '%s; taken: %s' % (sources.get('when', ''), how)
    prov = {'by': str(val(rec, 'by')) if known(val(rec, 'by')) else '%s (%s)' % (by, file_name), 'sources': sources}
    if known(val(rec, 'confidence')):
        prov['confidence'] = str(val(rec, 'confidence'))
    if known(val(rec, 'group')):
        prov['group'] = str(val(rec, 'group'))
    flags = val(rec, 'flags')
    if isinstance(flags, list) and flags:
        prov['flags'] = [str(f) for f in flags]
    form['provenance'] = prov
    auto = {'epoch': round(float(epoch), 3), 'stamp': gallery_index.stamp(epoch)}
    version = val(rec, 'version')
    if known(version):
        nv = norm_version(version)
        paren = re.search(r'\(([^)]*)\)', str(version))
        if nv:
            auto['version'] = nv
            auto['version_from'] = paren.group(1) if paren else src(rec, 'version') or 'the record'
        else:
            auto['version_from'] = 'no version: %s' % version
    if known(val(rec, 'build')):
        auto['build'] = str(val(rec, 'build'))
    if known(val(rec, 'commit')):
        auto['commit'] = str(val(rec, 'commit'))
        auto['commit_from'] = src(rec, 'commit') or 'the record'
    return form, auto, epoch, None


def read_records(files, root, copies_from=(), by='records', dirs=None):
    """([(epoch, form, auto)] newest first, the notes of the records that cannot go in). A file named by two records
    goes in by the first (in the order of FILES and their lines); the others are noted."""
    rows, notes, seen = [], [], {}
    dirs = {} if dirs is None else dirs
    for f in files:
        f = Path(f)
        with open(f, encoding='utf-8') as fh:
            for n, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except ValueError as e:
                    notes.append('%s:%d: not JSON (%s)' % (f.name, n, e))
                    continue
                if not isinstance(rec, dict):
                    notes.append('%s:%d: not a record' % (f.name, n))
                    continue
                form, auto, epoch, note = record_to_form(rec, f.name, root, copies_from, by, dirs)
                if note:
                    notes.append('%s:%d: %s' % (f.name, n, note))
                elif form['media'] in seen:
                    notes.append('%s:%d: %s has a record already (%s)' % (f.name, n, form['media'], seen[form['media']]))
                else:
                    seen[form['media']] = '%s:%d' % (f.name, n)
                    rows.append((epoch, form, auto))
    rows.sort(key=lambda r: -r[0])
    return rows, notes


def _differs(old, form):
    """True when a record says something else than the entry made from it earlier (what, who, why, a written
    description; a description the index composed itself is not the record's)."""
    why = lambda e: sorted(((e.get('why') or {}).get('todo') or []) + ((e.get('why') or {}).get('register') or []))  # noqa: E731
    text = lambda v: str(v or '').strip()[:4000]  # noqa: E731
    desc = '' if old.get('description_composed') else old.get('description')
    return text(old.get('what')) != text(form.get('what')) or text(old.get('who')) != text(form.get('who')) or \
        text(desc) != text(form.get('description')) or why(old) != why(form)


def import_records(index, root, files, copies_from=(), by='records', over_auto=False, refresh=False, batch=500,
                   first_batch=100, limit=None, max_minutes=None, log=None, say=print, added_by='gallery_index.py import'):
    """Add the stills and clips of record FILES, newest first, in batches (the newest show on the page at once). A file
    that has an entry is left as it is (an import run again adds nothing twice), except: OVER_AUTO, an entry the
    auto-filler made is written over by the record (it keeps how it was first indexed); REFRESH, an entry made from the
    same records whose record now says something else (what, who, why, description) is written again. A run stops after
    the batch that passes MAX_MINUTES and the next run goes on. Every refusal goes to LOG. Returns the counts."""
    dirs = {}                       # each folder resolved once in this run (gallery_index.real_path)
    rows, notes = read_records(files, root, copies_from, by, dirs)
    roots = gallery_index.roots_of(root)
    try:
        entries = {e.get('media'): e for e in gallery_index.read_index(index)['entries'] if isinstance(e, dict)}
    except (gallery_index.Refused, ValueError, OSError):
        entries = {}
    new, again = [], []
    for epoch, form, auto in rows:
        found = gallery_index.resolve_in(form['media'], roots, dirs)
        old = entries.get(found[0]) if found else None
        if old is None:
            new.append((epoch, form, auto))
        elif (over_auto and old.get('indexed_by') == 'auto-filler') or (
                refresh and (old.get('provenance') or {}).get('by') == form['provenance']['by'] and _differs(old, form)):
            again.append((epoch, form, auto))
    counts = {'records': len(rows), 'not_sent': len(notes), 'had_entry': len(rows) - len(new) - len(again),
              'added': 0, 'written_again': 0, 'skipped': 0, 'refused': 0, 'stopped': False}
    say('gallery import: %d records, %d of them already in the index (left as they are), %d to write again, %d new' % (
        len(rows), counts['had_entry'], len(again), len(new)))
    out = open(log, 'w', encoding='utf-8', newline='\n') if log else None
    try:
        if out:
            out.write('gallery import %s: %d records from %d files, %d not sent\n' % (
                gallery_index.stamp(time.time()), len(rows), len(files), len(notes)))
            for n in notes:
                out.write('NOT SENT %s\n' % n)
        deadline = time.time() + max_minutes * 60 if max_minutes else None
        for update, todo in ((True, again), (False, new[:limit] if limit else new)):
            i, size = 0, first_batch
            while i < len(todo):
                chunk = todo[i:i + size]
                autos = [dict(r[2], added_by=added_by) for r in chunk]
                done = gallery_index.add(index, roots, [r[1] for r in chunk], autos, allow_incomplete=True, update=update,
                                         thumbs=False, skip_existing=not update, keep_going=True)
                for entry, how in done:
                    key = {'added': 'added', 'updated': 'written_again', 'skipped': 'skipped', 'refused': 'refused'}[how]
                    counts[key] += 1
                    if how == 'refused' and out:
                        out.write('GALLERY REFUSED %s: %s\n' % (entry.get('media'), entry.get('error')))
                i += len(chunk)
                size = batch
                say('gallery import: %d of %d %s, added %d, written again %d, skipped %d, refused %d (%s)' % (
                    i, len(todo), 'written again' if update else 'sent', counts['added'], counts['written_again'],
                    counts['skipped'], counts['refused'], gallery_index.stamp(time.time())))
                if deadline and time.time() > deadline and i < len(todo):
                    counts['stopped'] = True
                    say('gallery import: STOPPED after %d of %d (max %g minutes): run it again to go on' % (
                        i, len(todo), max_minutes))
                    return counts
        if out:
            out.write('done %s: %s\n' % (gallery_index.stamp(time.time()), json.dumps(counts)))
    finally:
        if out:
            out.close()
    return counts


# ---- the auto-filler ---------------------------------------------------------------------------------------------------
# DETERMINISTIC: no look at the pictures. Everything it writes comes from the file's path, the session's own files beside
# it, the hints (the jobs and builds that ran, by name and by time) and git; every field says how it was found
# (auto_filled.sources). It only adds entries for files that have none and marks them indexed_by "auto-filler",
# was_unindexed true, with the tagger and the run's stamp. WHO, in this order, each marked: the path (a folder the hints
# name, a job folder), the session (its SESSION-REPORT.json), the time (the jobs and builds of the hints that ran when the
# file was written: one = "inferred from the time", several = "one of"), git (a file in a repository); none = unknown,
# naming the steps tried. A session is read from its structured records only (the report, the places record, the
# script), never from a log: a fact the auto-filler needs is written into a record by the session tool that knows it.

TAGGER = 'gallery_index.py auto-filler 1'
VERSION_PART = re.compile(r'^v(\d+\.\d+\.\d+(?:-[a-z]+\d*)?)$')
BUILD_PART = re.compile(r'^\d{4}_\d\d_\d\d_v(\d+\.\d+\.\d+(?:-[a-z]+\d+)?)_.*_([0-9a-f]{7,12})$')
IMAGE_BUILD = re.compile(r'(\d{4}_\d\d_\d\d_v(\d+\.\d+\.\d+(?:-[a-z]+\d+)?)_[^/]*_([0-9a-f]{7,12}))(?:/|$)')
GATE_PART = re.compile(r'(?:^|[-_])(?:g|gate-?)?(\d{4,5})$')
ITEM_IDS = re.compile(r'\b[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2}\b')
PLACES_FILE = 'session-places.json'    # a session's commands, places and shots, written by its session tool
PLACES_FORMAT = 'amiwind-session-places'
SESSION_FILES = ('SESSION-REPORT.json', PLACES_FILE, 'session.txt', 'script.txt')
TIME_LIST = 6                       # names listed in a "one of" who; the rest counted


TOWN_FRAME = '-chim'                # a town's CHIM frame map is named <town>-chim (tools/map_files.py town_map_present)


def map_name(path):
    """The map's name from its file: the stem by tools/map_files.py (maps/vf0853.chim -> vf0853), and a town's CHIM
    frame map names its town (maps/seyda-chim.chim -> seyda)."""
    stem = map_files.map_stem(path)
    return stem[:-len(TOWN_FRAME)] if stem.endswith(TOWN_FRAME) else stem


def _local(v):
    """[x, y, z] as numbers from a list of three, else None."""
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        return None
    try:
        return [float(x) for x in v]
    except (TypeError, ValueError):
        return None


def _key(name):
    return str(name or '').strip().lower().replace('-', '_')


class Hints:
    """Who took a file, from a hints file (JSON, all parts optional):
    {"folders": {FOLDER or "@NAME": WHO},       the files under a first folder (or an extra media folder) are WHO's
     "jobs": [{"name", "who", "keys": [...], "since", "until", "items": [...], "version", "source"}],
     "builds": [{"since", "until", "who", "run"}]}
    A job folder of a path (the folder after a version folder: v0.0.73/<job>/...) is looked up by the jobs' keys (with and
    without a two-digit end); a job with a "who" names it, one without (a written plan) gives its items; times are epochs."""

    def __init__(self, data=None):
        data = data if isinstance(data, dict) else {}
        self.folders = {str(k): str(v) for k, v in (data.get('folders') or {}).items() if known(v)}
        self.jobs, self.by_key = [], {}
        for j in data.get('jobs') or []:
            if not isinstance(j, dict):
                continue
            job = {'name': str(j.get('name') or j.get('who') or '?')[:80], 'who': str(j['who'])[:120] if known(j.get('who')) else None,
                   'since': float(j['since']) if isinstance(j.get('since'), (int, float)) else None,
                   'until': float(j['until']) if isinstance(j.get('until'), (int, float)) else None,
                   'items': [x for x in j.get('items') or [] if isinstance(x, str) and ITEM_RE.match(x)][:20],
                   'version': str(j.get('version') or '') or None, 'source': str(j.get('source') or '')[:200]}
            self.jobs.append(job)
            for k in {_key(x) for x in list(j.get('keys') or []) + [j.get('name')] if x}:
                self.by_key.setdefault(k, []).append(job)
        self.builds = [(float(b['since']), float(b['until']), str(b.get('who') or '?'), str(b.get('run') or ''))
                       for b in data.get('builds') or []
                       if isinstance(b, dict) and isinstance(b.get('since'), (int, float)) and isinstance(b.get('until'), (int, float))]

    @classmethod
    def read(cls, path):
        if not path:
            return cls()
        data = _json(path)
        if not isinstance(data, dict):
            raise gallery_index.Refused('the hints file %s is not a JSON object' % path)
        return cls(data)

    def for_folder(self, folder, version):
        """(who, items, [sources], where the items were read) for a job FOLDER (gallery73 -> the jobs keyed gallery73 or gallery), the written plan of
        the path's version when there are several; None when no job has that name."""
        key = _key(folder)
        cands = self.by_key.get(key) or self.by_key.get(re.sub(r'\d{2}$', '', key)) or []
        if not cands:
            return None
        named = [j for j in cands if j['who']]
        plans = [j for j in cands if not j['who']]
        base = re.sub(r'^v|-.*$', '', version or '')
        plans = [j for j in plans if (j['version'] or '').lstrip('v') == base] or plans
        ledger = named[0] if named else None
        plan = plans[-1] if plans else None
        who = ledger['who'] if ledger else folder
        if ledger and ledger['items']:
            items, items_from = ledger['items'], ledger['source'] or 'the hints'
        else:
            items, items_from = (plan['items'], plan['source'] or 'the hints') if plan else ([], None)
        sources = [x for x in ((ledger or {}).get('source'), (plan or {}).get('source')) if x]
        return who, items, sources, items_from

    def at_time(self, t):
        """The jobs (by name) and builds (by who started them) that ran at T."""
        names = [j['name'] for j in self.jobs
                 if j['since'] is not None and j['until'] is not None and j['since'] <= t <= j['until']]
        names += ['build %s' % b[2] for b in self.builds if b[0] <= t <= b[1]]
        return list(dict.fromkeys(names))


class Session:
    """What a session folder's own records say: its report (SESSION-REPORT.json: tag, job, map, result, image), its
    places record (session-places.json: the console commands, the "in play" places, the shots and other places, in the
    order they happened; docs/GALLERY_INDEX.md) and its script (script.txt, the first comment line). No log is read."""

    def __init__(self, folder):
        self.folder = folder
        self.report = _json(folder / 'SESSION-REPORT.json') or {}
        if not isinstance(self.report, dict):
            self.report = {}
        self.script_head = ''
        try:
            for line in (folder / 'script.txt').read_text(encoding='utf-8', errors='replace').splitlines()[:3]:
                if line.startswith('#'):
                    self.script_head = line.lstrip('# ').strip()
                    break
        except OSError:
            pass
        self.shots, self.first_play, self.last_place = {}, None, None
        record = _json(folder / PLACES_FILE)
        events = record.get('events') if isinstance(record, dict) and record.get('format') == PLACES_FORMAT else None
        events = [e for e in events if isinstance(e, dict)] if isinstance(events, list) else []
        self.places = PLACES_FILE if events else None
        cmd, current = None, None
        for e in events:
            kind, clock = e.get('kind'), str(e.get('at') or '?')
            if kind == 'command':
                cmd = str(e.get('command') or '').strip() or None
                continue
            local = _local(e.get('local'))
            if local is None:
                continue
            map_file = str(e.get('map_file') or '') or None
            name = str(e.get('map') or '') or (map_name(map_file) if map_file else None)
            if kind == 'in play':
                current = (name, map_file)
                place = {'clock': clock, 'map': name, 'map_file': map_file, 'local': local, 'cmd': cmd, 'line': 'in play'}
                self.first_play = self.first_play or place
                self.last_place = place
            elif kind == 'shot' and e.get('name'):
                shot = str(e['name'])
                self.shots[shot] = {'clock': clock, 'local': local, 'map': name or (current[0] if current else None),
                                    'map_file': map_file or (current[1] if current else None), 'cmd': cmd,
                                    'line': 'shot %s' % shot}
                self.last_place = self.shots[shot]
            elif kind == 'place':
                self.last_place = {'clock': clock, 'map': name, 'map_file': map_file, 'local': local, 'cmd': cmd,
                                   'line': 'the last place'}
        self.start_map = self.report.get('map') if isinstance(self.report.get('map'), str) else None

    def place_of(self, stem):
        """(where, how) for the shot named STEM."""
        def where_of(p, how):
            w = {'local': p['local'], 'from': how}
            if p.get('map'):
                w['map'] = p['map']
            if p.get('map_file'):
                w['map_file'] = p['map_file']
            return w, how
        if stem in self.shots:
            p = self.shots[stem]
            return where_of(p, 'from the session: %s, the shot "%s" at %s%s' % (
                self.places, stem, p['clock'], ', after the console command "%s"' % p['cmd'] if p.get('cmd') else ''))
        if stem == 'map1' and self.first_play:
            p = self.first_play
            return where_of(p, 'from the session: %s, the first "in play" place at %s (map1 is taken there)' % (
                self.places, p['clock']))
        if stem == 'menu':
            how = 'from the session: menu.png is the session\'s still of the start menu'
            return {'scene': 'the start menu', 'from': how}, how
        if stem in ('final', 'saw-missing') and self.last_place:
            p = self.last_place
            return where_of(p, 'from the session: %s, the last place it names before %s (%s at %s)' % (
                self.places, stem, p['line'], p['clock']))
        if self.start_map:
            how = 'from the session: its start map (the shot\'s own place is not in its places record)'
            return {'map': self.start_map, 'from': how}, how
        return None, None


def session_folder(path, top, cache):
    """The nearest folder above PATH (up to TOP) holding a session's files, read once; None when there is none."""
    d = path.parent
    seen = []
    while True:
        if d in cache:
            found = cache[d]
            break
        seen.append(d)
        found = None
        if any((d / n).is_file() for n in SESSION_FILES):
            found = Session(d)
            break
        if d == top or top not in d.parents:
            break
        d = d.parent
    for s in seen:
        cache[s] = found
    return found


def git_added(path):
    """(commit, author, date) of the commit that added PATH, when it lies in a git checkout and git answers; else None."""
    path = Path(path)
    repo = next((d for d in path.parents if (d / '.git').exists()), None)
    if repo is None:
        return None
    try:
        done = subprocess.run(['git', '-C', str(repo), 'log', '--diff-filter=A', '-1', '--format=%h%x09%an%x09%aI', '--',
                               path.relative_to(repo).as_posix()], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    parts = done.stdout.strip().split('\t')
    return tuple(parts) if done.returncode == 0 and len(parts) == 3 else None


def autofill_form(rel, path, mtime, hints, cache, top, git=True, tagger=TAGGER):
    """(form, auto, the kind of the who source) for one file without an entry: what the path, the session, the time and
    git say about it."""
    sources, tried = {}, []
    form = {'media': str(path), 'indexed_by': 'auto-filler', 'was_unindexed': True}
    auto = {'epoch': round(mtime, 3), 'stamp': gallery_index.stamp(mtime)}
    sources['when'] = 'from the file: its time'
    parts = rel.split('/')
    folders = parts[:-1]
    stem = os.path.splitext(parts[-1])[0]
    who = who_src = None
    # 1. THE PATH
    version, job = None, None
    for i, p in enumerate(folders):
        m = VERSION_PART.match(p)
        if m and not version:
            version = 'v' + m.group(1)
            auto.update(version=version, version_from='from the path: the folder %s' % p)
            sources['version'] = 'from the path: the folder %s' % p
            if i + 1 < len(folders):
                job = folders[i + 1]
        b = BUILD_PART.match(p)
        if b:
            auto.update(build=p, commit=b.group(2), commit_from='from the path: the build run %s' % p)
            sources['commit'] = 'from the path: the build run %s' % p
            if not version:
                auto.update(version='v' + b.group(1), version_from='from the path: the build run %s' % p)
                sources['version'] = 'from the path: the build run %s' % p
        g = GATE_PART.search(p)
        if g and i > 0 and not b:
            sources['gate'] = 'from the path: the folder %s (gate %s)' % (p, g.group(1))
    first = folders[0] if folders else ''
    if first in hints.folders:
        who, who_src = hints.folders[first], 'from the path: the folder %s' % first
    elif job:
        found = hints.for_folder(job, version)
        if found:
            who, items, how, items_from = found
            who_src = 'from the path: the job folder %s (%s)' % (job, ', '.join(how) or 'the hints')
            if items:
                form['why'] = {'todo': items[:10]}
                sources['why'] = 'from the path: the job %s, %s' % (job, items_from)
    tried.append('the path')
    # 2. THE SESSION
    sess = session_folder(path, top, cache) if not rel.startswith('@') else None
    if sess:
        rep = sess.report
        run = rep.get('tag') or sess.folder.name
        form['run'] = str(run)
        form['session'] = {'id': str(run), 'folder': str(sess.folder)}
        sources['run'] = 'from the session: %s' % ('SESSION-REPORT.json' if rep.get('tag') else 'the folder name')
        if not who and isinstance(rep.get('job'), str) and rep['job']:
            who, who_src = rep['job'], 'from the session: SESSION-REPORT.json names the job'
        if sess.script_head:
            form['going_on'] = sess.script_head[:600]
            sources['going_on'] = 'from the session: the first line of script.txt'
            ids = list(dict.fromkeys(ITEM_IDS.findall(sess.script_head)))
            if ids and not form.get('why'):
                form['why'] = {'todo': ids[:10]}
                sources['why'] = 'from the session: the first line of script.txt'
        if isinstance(rep.get('result'), str) and rep['result']:
            form['result'] = 'PASS' if ' PASS' in rep['result'] or rep['result'].startswith('PASS') else \
                'FAIL' if 'FAIL' in rep['result'] else rep['result'][:60]
            sources['result'] = 'from the session: SESSION-REPORT.json'
        image = rep.get('image') if isinstance(rep.get('image'), str) else ''
        ib = IMAGE_BUILD.search(image)
        if ib and 'commit' not in auto:
            auto.update(build=ib.group(1), commit=ib.group(3), commit_from='from the session: the image %s' % ib.group(1))
            sources['commit'] = 'from the session: the image\'s build run %s' % ib.group(1)
            if 'version' not in auto:
                auto.update(version='v' + ib.group(2), version_from='from the session: the image %s' % ib.group(1))
                sources['version'] = 'from the session: the image\'s build run'
        where, how = sess.place_of(stem)
        if where:
            form['where'] = where
            sources['where'] = how
        links = []
        for label, f in (('report', sess.folder / 'SESSION-REPORT.json'), ('places', sess.folder / PLACES_FILE),
                         ('script', sess.folder / 'script.txt'), ('session', sess.folder / 'session.txt')):
            if f.is_file():
                links.append('%s=%s' % (label, f))
        if links:
            form['links'] = links
    tried.append('the session' + ('' if sess else ' (none beside the file)'))
    # 3. THE TIME
    if not who:
        names = hints.at_time(mtime)
        if len(names) == 1:
            who, who_src = names[0], 'inferred from the time: the only job or build that ran when the file was written'
        elif names:
            who = 'one of: ' + ', '.join(names[:TIME_LIST]) + (' and %d more' % (len(names) - TIME_LIST) if len(names) > TIME_LIST else '')
            who_src = 'inferred from the time: %d jobs or builds ran when the file was written' % len(names)
        tried.append('the time' + ('' if names else ' (no job or build of the hints ran then)'))
    # 4. GIT
    if not who and git:
        added = git_added(path)
        if added:
            who, who_src = added[1], 'from git: added in commit %s on %s' % (added[0], added[2][:10])
            auto.setdefault('commit', added[0])
            auto.setdefault('commit_from', 'from git: the commit that added the file')
        tried.append('git' + ('' if added else ' (not in a repository, or no commit added it)'))
    if who:
        form['who'] = who
        sources['who'] = who_src
    else:
        form['who'] = NA
        sources['who'] = 'unknown: tried %s' % ', '.join(tried)
    form['auto_filled'] = {'tagger': tagger, 'at': None, 'sources': sources}
    kind = ('one of (from the time)' if who.startswith('one of:') else who_src.split(':')[0]) if who else 'unknown'
    return form, auto, kind


def unindexed_files(index, root, days, now):
    """[(media path, file, time, recent)] of every still and clip of the media folders without an entry, newest first
    (the folders listed as the page lists them: tools/monitor_read.py MediaScan)."""
    have = gallery_index.known_media(index)
    out = []
    for name, folder in gallery_index.roots_of(root).items():
        if not folder.is_dir():
            continue
        for rel, _size, mtime in monitor_read.MediaScan(folder).files():
            r = ('@%s/' % name if name else '') + rel
            if r not in have:
                out.append((r, folder / rel, mtime, mtime >= now - days * 86400))
    out.sort(key=lambda r: -r[2])
    return out


def autofill(index, root, hints=None, write=False, days=monitor_read.UNINDEXED_DAYS, limit=None, batch=1000, git=True,
             skip=(), tagger=TAGGER, report=None, say=print, now=None):
    """The auto-filler over the files without an entry: counts per who source for the recent (DAYS) and the older files,
    the fields it could not fill; with WRITE the entries go in (only ever added). SKIP: files left to an import (their
    records). The report (a dict) is written to REPORT when given; (report, the forms)."""
    now = time.time() if now is None else now
    run_stamp = gallery_index.stamp(now)
    hints = hints if isinstance(hints, Hints) else Hints(hints)
    roots = gallery_index.roots_of(root)
    files = unindexed_files(index, roots, days, now)
    skip = {str(Path(s)) for s in skip}
    cache, forms, autos = {}, [], []
    tally = {True: {}, False: {}}
    empty = {True: {}, False: {}}
    left = {True: 0, False: 0}
    for rel, path, mtime, recent in files[:limit] if limit else files:
        if str(path) in skip:
            left[recent] += 1
            continue
        top = roots.get('') if not rel.startswith('@') else path.parent
        form, auto, kind = autofill_form(rel, path, mtime, hints, cache, top or path.parent, git=git, tagger=tagger)
        form['auto_filled']['at'] = run_stamp
        tally[recent][kind] = tally[recent].get(kind, 0) + 1
        for field in ('who', 'where', 'why', 'version', 'commit', 'going_on', 'run'):
            have = auto.get(field) if field in ('version', 'commit') else form.get(field) not in (None, NA, {}, [])
            if not have:
                empty[recent][field] = empty[recent].get(field, 0) + 1
        forms.append(form)
        autos.append(dict(auto, added_by=tagger))
    rep = {'stamp': run_stamp, 'tagger': tagger, 'days': days, 'written': False,
           'unindexed': {'recent': sum(1 for f in files if f[3]), 'older': sum(1 for f in files if not f[3])},
           'left_to_the_import': {'recent': left[True], 'older': left[False]},
           'who_by_source': {'recent': tally[True], 'older': tally[False]},
           'fields_left_empty': {'recent': empty[True], 'older': empty[False]}}
    if write and forms:
        added = refused = 0
        for i in range(0, len(forms), batch):
            done = gallery_index.add(index, roots, forms[i:i + batch], autos[i:i + batch], allow_incomplete=True,
                                     thumbs=False, skip_existing=True, keep_going=True)
            added += sum(1 for _e, how in done if how == 'added')
            refused += sum(1 for _e, how in done if how == 'refused')
            say('gallery autofill: %d of %d sent, added %d, refused %d (%s)' % (
                min(i + batch, len(forms)), len(forms), added, refused, gallery_index.stamp(time.time())))
        rep.update(written=True, added=added, refused=refused)
    if report:
        Path(report).write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding='utf-8', newline='\n')
    return rep, forms


# ---- looking it up -----------------------------------------------------------------------------------------------------

def entry_ids(e):
    why = e.get('why') if isinstance(e.get('why'), dict) else {}
    out = []
    for k in ('todo', 'register'):
        v = why.get(k)
        out += v if isinstance(v, list) else [v] if isinstance(v, str) else []
    return out


def _epoch(e):
    try:
        return float((e.get('when') or {}).get('epoch') or 0)
    except (TypeError, ValueError, AttributeError):
        return 0.0


def _entries(index):
    try:
        return [e for e in gallery_index.read_index(index)['entries'] if isinstance(e, dict)]
    except (gallery_index.Refused, ValueError, OSError):
        return []


def place_row(e):
    """The entry's place as one row: map, interior or exterior, master, cell, region, scene, local and global XYZ, facing
    and tilt, the clicked object, the screen, where it was read; or why there is none."""
    w = e.get('where') if isinstance(e.get('where'), dict) else {}
    if not w or (w.get('none') and len(w) == 1):
        return 'place: %s' % (w.get('none') or 'not recorded')
    parts = []
    for key, label in (('map', 'map'), ('space', ''), ('master', ''), ('cell', 'cell'), ('region', 'region'),
                       ('scene', 'scene'), ('local', 'local'), ('global', 'global'), ('facing', 'facing'),
                       ('tilt', 'tilt'), ('clicked', 'clicked'), ('screen', 'screen'), ('from', 'read from')):
        v = w.get(key)
        if v not in (None, '', [], {}):
            parts.append(('%s %s' % (label, v)) if label else str(v))
    return 'place: ' + (', '.join(parts) or 'not recorded')


def file_of(media, root):
    """The file an entry's media path names, in the main media folder or an extra one (@NAME/...)."""
    roots = gallery_index.roots_of(root)
    media = str(media or '')
    if media.startswith('@') and '/' in media:
        name, rest = media[1:].split('/', 1)
        return (roots.get(name) or Path('@' + name)) / rest
    return (roots.get('') or Path('.')) / media


def item_lines(index, root, item, few=3, first_who=None, page=None):
    """The stills and clips of a task or bug ITEM (named in an entry's why), newest first: the count and the newest, then
    up to FEW of FIRST_WHO's (marked FIRST, say the maintainer's own pictures) and up to FEW others, each with its stamp,
    kind, what it shows, its place row, who and its file."""
    mine = sorted((e for e in _entries(index) if item in entry_ids(e)), key=lambda e: -_epoch(e))
    link = ('; ' + page % item) if page else ''
    if not mine:
        return ['GALLERY: no still or clip names %s' % item]
    stills = sum(e.get('kind') == 'still' for e in mine)
    lines = ['GALLERY: %d (%d stills, %d clips), newest %s %s%s' % (
        len(mine), stills, len(mine) - stills, (mine[0].get('when') or {}).get('stamp', '?'), mine[0].get('media'), link)]
    first = [e for e in mine if first_who and str(e.get('who') or '').strip().lower() == first_who.strip().lower()][:few]
    rest = [e for e in mine if e not in first][:few]
    for e in first + rest:
        what = ' '.join(str(e.get('what') or 'what it shows: not written').split())
        lines.append('  %s %s %s | %s | %s | who %s | file %s' % (
            'FIRST' if e in first else '     ', (e.get('when') or {}).get('stamp', '?'), e.get('kind', '?'), what[:160],
            place_row(e), e.get('who') or '?', file_of(e.get('media'), root).as_posix()))
    return lines


FOLDER_LIMIT = 5000        # a folder named in a text with more files than this is not walked (said, never refused)


def _named_re(prefix):
    parts = [re.escape(p) for p in re.split(r'[\\/]+', str(prefix).strip('\\/')) if p]
    # the name starts the text, follows a space, quote, bracket or separator, or is the end of a longer path
    return re.compile(r'(?:^|(?<=[\s"\'`(\[{<=:,;\\/]))[\\/]?' + r'[\\/]+'.join(parts) +
                      r'[\\/]+([^\s"\'`<>|()\[\]{},;*?]+)', re.IGNORECASE) if parts else None


def named_media(text, root, names=()):
    """(the stills and clips of the main media folder that TEXT names, as its media paths; notes on what was named but
    not read: a missing file, a folder too large to walk). A name is the main folder's own path, or one of NAMES (the
    other ways a text writes it, 'clips/' or a path as another system sees it), then the file or folder; a pattern
    (shots/*.png) names no one file."""
    main = gallery_index.roots_of(root).get('')
    if main is None:
        raise gallery_index.Refused('a receipt is read against the main media folder')
    found, notes = [], []
    text = str(text or '')
    for prefix in list(dict.fromkeys([main.as_posix()] + [str(n) for n in names])):
        rx = _named_re(prefix)
        if rx is None:
            continue
        for m in rx.finditer(text):
            if text[m.end():m.end() + 1] in ('*', '?'):
                continue
            rel = m.group(1).replace('\\', '/').strip('/').rstrip('.:')
            if not rel or '..' in rel.split('/'):
                continue
            p = main / rel
            if rel.lower().endswith(MEDIA_SUFFIXES):
                if p.is_file():
                    found.append(rel)
                else:
                    notes.append('%s is named but not there' % rel)
            elif p.is_dir():
                files = []
                for dirpath, _dirs, fnames in os.walk(p):
                    files += [os.path.join(dirpath, n) for n in fnames if n.lower().endswith(MEDIA_SUFFIXES)]
                    if len(files) > FOLDER_LIMIT:
                        break
                if len(files) > FOLDER_LIMIT:
                    notes.append('%s holds over %d stills and clips: not walked' % (rel, FOLDER_LIMIT))
                    continue
                found += [Path(f).relative_to(main).as_posix() for f in files]
    return list(dict.fromkeys(found)), list(dict.fromkeys(notes))


def receipt(index, root, text, names=()):
    """(the stills and clips TEXT names that have no entry, the notes of named_media)."""
    named, notes = named_media(text, root, names)
    have = {str(e.get('media')).replace('\\', '/') for e in _entries(index) if isinstance(e.get('media'), str)}
    return [n for n in named if n not in have], notes


DIGEST_HEAD = '_digest.md'
DIGEST_EVERY_S = 600.0
DIGEST_VERSION = re.compile(r'^made from the index version (\S+) at (\d+)', re.M)


def digest_version_of(e):
    """The version page an entry goes on: its version, else a version folder its path starts with, else no-version."""
    v = str((e.get('when') or {}).get('version') or '').strip()
    if not v:
        first = str(e.get('media') or '').split('/', 1)[0]
        v = first if re.match(r'^v?\d+\.\d+\.\d+', first) else 'no-version'
    v = v if v.startswith(('v', 'no-')) else 'v' + v
    return re.sub(r'[^A-Za-z0-9._-]', '_', v)[:60]


def digest(index, out, every=DIGEST_EVERY_S, now=None, force=False, page=None, made_by='tools/gallery_index.py digest'):
    """One Markdown page per version under OUT, one row per still or clip: its file, kind and day, then what it shows,
    its place and the IDs it is for (only what is known; never the provenance or the sources), grouped by folder; and
    OUT/_digest.md with the index version it was made from. Made only when the index changed (its size and time), at
    most every EVERY seconds (unless FORCE); a page is written only when its text changed; nothing is removed.
    (the pages written, or None when nothing was due; the reason)."""
    index, out = Path(index), Path(out)
    now = time.time() if now is None else now
    try:
        st = index.stat()
    except OSError as e:
        return None, 'no gallery index (%s)' % e
    version = '%d-%d' % (st.st_size, st.st_mtime_ns)
    head = out / DIGEST_HEAD
    try:
        m = DIGEST_VERSION.search(head.read_text(encoding='utf-8'))
    except OSError:
        m = None
    if m and not force:
        if m.group(1) == version:
            return None, 'the index has not changed since the last digest'
        if now - int(m.group(2)) < every:
            return None, 'the last digest is under %d s old' % every
    groups = {}
    for e in _entries(index):
        groups.setdefault(digest_version_of(e), []).append(e)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for ver, rows in sorted(groups.items()):
        rows.sort(key=lambda e: str(e.get('media') or ''))
        lines = ['# The gallery: the stills and clips of %s' % ver, '',
                 'What each still or clip shows, where, and the items it is for%s. Made by %s; never edited by hand.' % (
                     ' (the page: %s)' % (page % '') if page else '', made_by), '']
        folder_of = None
        for e in rows:
            media = str(e.get('media') or '?')
            parts = media.split('/')
            folder = '/'.join(parts[1:3]) if len(parts) > 3 else (parts[0] if parts else '?')
            if folder != folder_of:
                lines += ['', '## %s' % folder, '']
                folder_of = folder
            ids = entry_ids(e)
            what = ' '.join(str(e.get('what') or '').split())
            what = '' if what.upper().startswith('N/A') else what[:300]
            place = place_row(e)
            place = '' if place.startswith('place: N/A') or place == 'place: not recorded' else place
            row = ' | '.join(x for x in (what, place, ('for ' + ', '.join(ids)) if ids else '') if x)
            lines.append('- %s (%s, %s)%s' % (media, e.get('kind', '?'), str((e.get('when') or {}).get('stamp') or '?')[:10],
                                              (': ' + row) if row else ''))
        text = '\n'.join(lines) + '\n'
        target = out / ('%s.md' % ver)
        try:
            same = target.read_text(encoding='utf-8') == text
        except OSError:
            same = False
        if not same:
            tmp = target.with_name(target.name + '.part')
            tmp.write_text(text, encoding='utf-8', newline='\n')
            os.replace(tmp, target)
            written.append(target.name)
    tmp = head.with_name(head.name + '.part')
    tmp.write_text('# The gallery digest\n\nmade from the index version %s at %d (%d entries in %d version pages)\n'
                   % (version, int(now), sum(len(v) for v in groups.values()), len(groups)), encoding='utf-8', newline='\n')
    os.replace(tmp, head)
    return written, 'made'


# ---- the Toolkit's settings file ---------------------------------------------------------------------------------------

def write_settings(index, media, settings=None):
    """The settings command: the gallery's location (the index FILE and its media folders, DIR or NAME=DIR) kept in the
    Toolkit's settings file SETTINGS (default ~/.amiwind-toolkit/settings.json), checked as the server checks it; the
    file's other keys stay as they were, and it is written whole or not at all. A Toolkit server started without
    --gallery reads the file again when it changes (tools/toolkit_serve.py Handler.follow_settings) and serves that
    gallery: the server itself never writes the file, every endpoint of it is read only. A settings file that cannot be
    read is left as it is (monitor_read.Refused). Returns (the settings file, the index)."""
    import toolkit_serve
    path = Path(settings).expanduser() if settings else toolkit_serve.default_settings()
    media = [str(m).strip() for m in media or [] if str(m).strip()]
    g, _files = toolkit_serve.gallery_choice(index, media)
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise monitor_read.Refused('the settings file cannot be read, so it is left as it is: %s (%s)' % (path, e))
        if not isinstance(data, dict):
            raise monitor_read.Refused('the settings file is not a JSON object, so it is left as it is: %s' % path)
    data['gallery'] = {'index': str(g.index), 'media': media}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    os.replace(tmp, path)
    return path, g.index


# ---- the commands ------------------------------------------------------------------------------------------------------

def add_commands(sub):
    """The commands of this module on tools/gallery_index.py's command line."""
    def common(q, media=True):
        q.add_argument('--index', required=True, type=Path)
        if media:
            q.add_argument('--media-root', required=True, action='append', metavar='[NAME=]DIR')
    im = sub.add_parser('import', help='older stills and clips from record files (JSON lines, every field {value, source})')
    common(im)
    im.add_argument('records', nargs='+', type=Path, help='record files')
    im.add_argument('--copies-from', action='append', default=[], metavar='NAME',
                    help='an extra media folder of received files: a record linking a copy in the main folder goes in '
                         'under the copy')
    im.add_argument('--by', default='records', help='who wrote the records (each entry\'s provenance; default "records")')
    im.add_argument('--over-auto', action='store_true', help='a record is written over an entry the auto-filler made')
    im.add_argument('--refresh', action='store_true',
                    help='an entry made from the same records is written again when its record now says something else')
    im.add_argument('--batch', type=int, default=500)
    im.add_argument('--first-batch', type=int, default=100, help='the first batch (the newest files show at once)')
    im.add_argument('--limit', type=int)
    im.add_argument('--max-minutes', type=float, help='stop after the batch that passes this many minutes (exit 3)')
    im.add_argument('--log', type=Path, help='a file for the refusals and the counts')
    im.add_argument('--added-by', default='gallery_index.py import')
    af = sub.add_parser('autofill', help='an entry for every still and clip without one, from its path, session, time, git')
    common(af)
    af.add_argument('--hints', type=Path, help='a JSON file naming who works in which folders and when (see the docs)')
    af.add_argument('--write', action='store_true', help='add the entries (without it: only the counts)')
    af.add_argument('--days', type=float, default=monitor_read.UNINDEXED_DAYS, help='files of the last DAYS count as recent')
    af.add_argument('--limit', type=int)
    af.add_argument('--batch', type=int, default=1000)
    af.add_argument('--no-git', action='store_true')
    af.add_argument('--skip-records', action='append', default=[], type=Path, metavar='RECORDS.jsonl',
                    help='leave the files these record files name to an import')
    af.add_argument('--report', type=Path, help='write the counts there as JSON')
    af.add_argument('--sample', type=int, default=0, help='print the first N entries it would write')
    af.add_argument('--tagger', default=TAGGER)
    it = sub.add_parser('item', help='the stills and clips of a task or bug ID')
    common(it)
    it.add_argument('ids', nargs='+')
    it.add_argument('--few', type=int, default=3)
    it.add_argument('--first-who', help='whose stills come first (marked FIRST)')
    it.add_argument('--page', help='the page address with %%s for the ID')
    rc = sub.add_parser('receipt', help='the stills and clips a text names that have no entry (exit 1 if any)')
    common(rc)
    rc.add_argument('text', help='the text, or - for stdin')
    rc.add_argument('--names', action='append', default=[], metavar='PREFIX',
                    help='another way a text writes the main media folder (repeat for more)')
    dg = sub.add_parser('digest', help='one Markdown page per version for a text search; only when the index changed')
    common(dg, media=False)
    dg.add_argument('--out', required=True, type=Path)
    dg.add_argument('--every', type=float, default=DIGEST_EVERY_S, help='at most every this many seconds')
    dg.add_argument('--force', action='store_true')
    dg.add_argument('--page', help='the page address with %%s for an ID')
    st = sub.add_parser('settings', help='set the gallery a Toolkit server started without --gallery serves (its '
                                         'settings file; the server reads it again when it changes)')
    common(st, media=False)
    st.add_argument('--media-root', action='append', default=[], metavar='[NAME=]DIR',
                    help='the folder of the stills and clips (a full path; repeat as NAME=DIR for more)')
    st.add_argument('--settings', type=Path, metavar='FILE', help='the settings file (default ~/.amiwind-toolkit/settings.json)')


def run(a):
    """One command of add_commands; the exit code."""
    say = lambda line: print(line, flush=True)  # noqa: E731
    if a.cmd == 'import':
        counts = import_records(a.index, a.media_root, a.records, tuple(a.copies_from), a.by, a.over_auto, a.refresh,
                                max(1, a.batch), max(1, a.first_batch), a.limit, a.max_minutes, a.log, say, a.added_by)
        say('gallery import: %s' % json.dumps(counts))
        return 3 if counts['stopped'] else 0
    if a.cmd == 'autofill':
        skip = set()
        if a.skip_records:
            rows, _ = read_records(a.skip_records, a.media_root)
            skip = {r[1]['media'] for r in rows}
        rep, forms = autofill(a.index, a.media_root, Hints.read(a.hints), a.write, a.days, a.limit, max(1, a.batch),
                              not a.no_git, skip, a.tagger, a.report, say)
        for form in forms[:a.sample]:
            print(json.dumps(form, ensure_ascii=False))
        print(json.dumps(rep, indent=1, ensure_ascii=False))
        return 0
    if a.cmd == 'item':
        for item in a.ids:
            print(item)
            for line in item_lines(a.index, a.media_root, item, a.few, a.first_who, a.page):
                print('  ' + line)
        return 0
    if a.cmd == 'receipt':
        text = sys.stdin.read() if a.text == '-' else a.text
        missing, notes = receipt(a.index, a.media_root, text, a.names)
        for n in notes:
            print('NOTE %s' % n)
        for m in missing:
            print('NO ENTRY %s' % m)
        print('gallery receipt: %d named without an entry' % len(missing))
        return 1 if missing else 0
    if a.cmd == 'digest':
        written, why = digest(a.index, a.out, a.every, force=a.force, page=a.page)
        print('gallery digest: %s%s' % (why, ': %d page(s) written' % len(written) if written else ''))
        return 0
    if a.cmd == 'settings':
        try:
            path, index = write_settings(a.index, a.media_root, a.settings)
        except monitor_read.Refused as e:
            print('gallery settings: REFUSED: %s' % e)
            return 1
        print('gallery settings: the gallery %s is kept in %s (a running Toolkit serves it within seconds)' % (index, path))
        return 0
    return 2
