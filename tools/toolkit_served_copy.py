#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Copy a build's outputs into a folder that tools/toolkit_serve.py --served-build serves (standard library and src/).

  toolkit_served_copy.py copy --run RUN --out DIR [--name NAME] [--label TEXT] [--version V] [--commit SHA] [--keep 2]
  toolkit_served_copy.py finish --out DIR --name NAME [--label ...]    finish a NAME.partial left by a stopped copy
  toolkit_served_copy.py list --out DIR [--keep 2]                     the copies, newest first, and the older ones

RUN is a build's run folder (tools/build.py). Copied from it, as the build wrote them:
  image/boot/id1/maps/          -> maps/    (the compiled maps of the image)
  chim-world/chim/              -> chim/    (the CHIM world: world.cwi, frames/), when the build made one
  chim-interiors/chimi/         -> chimi/   (the rooms store: world.cwi, packs, rooms/*.crm), when the build made one
  chim-world/*.json, chim-interiors/*.json -> the copy's top folder (the heap and receipt records)
into DIR/NAME (NAME defaults to the run folder's name). The copy is written as DIR/NAME.partial and renamed when whole;
SERVED-BUILD.json (label, version, run, commit, copied, maps, rooms, world) is written last, so a server never serves
half a copy, and a server given DIR picks the newest finished copy by itself, with no restart. An earlier copy or an
unfinished one of the same name is renamed aside (NAME.old-TIME, NAME.partial.old-TIME), never removed. Nothing is
removed at all: the copies past the newest --keep (2) are listed as ones you may remove yourself. A rename that the
operating system refuses for a moment (a file scanner holding the new folder) is tried again for up to two minutes.
The folders are copied writable (mwad.paths.copy_writable, as mwad.paths.copy_tree copies), so a copy of a read-only
build store can be renamed aside or removed by hand later.
The files are copied side by side (--processes, --threads; DELIVER-TOOLKIT-COPY-38MIN-74): a run holds about 56,000
files and 2,000 folders, and into a folder shared from another operating system (a Windows drive mounted into a
container) each file waits about 30 ms on its round trips (create, write, times, mode), so one file after another took
29 minutes for 2.8 GB at a few per cent of a core. The copy is the same as mwad.paths.copy_tree's (parallel_tree): the
same folders, bytes, modes and modification times, each folder's times and mode set after everything in it.
Exit 0 done, 1 failed, 2 bad options.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
import errno
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mwad.paths import copy_tree, copy_writable  # noqa: E402

MARK = 'SERVED-BUILD.json'           # tools/toolkit_serve.py SERVED_MARK
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,120}$')   # tools/toolkit_serve.py SERVED_NAME
KEEP = 2
PARTS = (('image/boot/id1/maps', 'maps', True), ('chim-world/chim', 'chim', False),
         ('chim-interiors/chimi', 'chimi', False))
RECORDS = ('chim-world', 'chim-interiors')
# the files side by side: PROCESSES processes of THREADS threads each. Measured on a Windows-drive bind mount with 2 KB
# files (the median of a CHIM world store): one after another 21 to 31 ms per file; 16 threads 10.6 ms; 32 threads
# 8.9 ms; 4 processes of 16 threads 5.1 ms (one process is held by its interpreter lock beyond about 16 threads)
PROCESSES = 4
THREADS = 16
BUSY = (errno.EACCES, errno.EBUSY, errno.EPERM)


def stamp(t=None):
    t = time.time() if t is None else t
    return '%s / %s UTC' % (time.strftime('%Y-%m-%d %H:%M %z', time.localtime(t)),
                            time.strftime('%Y-%m-%d %H:%M', time.gmtime(t)))


def copies(out):
    """[(marker time, folder)] of the finished copies in OUT (a SERVED-BUILD.json inside), newest first."""
    found = []
    if Path(out).is_dir():
        for folder in Path(out).iterdir():
            mark = folder / MARK
            if folder.is_dir() and not folder.is_symlink() and mark.is_file():
                found.append((mark.stat().st_mtime, folder))
    return sorted(found, key=lambda item: -item[0])


def older(out, keep=KEEP):
    """The finished copies past the newest KEEP: listed for the operator, never removed here."""
    return [folder for _, folder in copies(out)[max(0, keep):]]


def rename(src, dst, tries=20, pause=6.0, log=print, sleep=time.sleep):
    """Path.rename, tried again while the system refuses it for a moment (a scanner holding a new folder)."""
    for n in range(tries):
        try:
            Path(src).rename(dst)
            return
        except OSError as exc:
            if exc.errno not in BUSY and not isinstance(exc, PermissionError) or n == tries - 1:
                raise
            log('rename of %s waits (%s); try %d of %d' % (Path(src).name, exc.strerror, n + 1, tries))
            sleep(pause)


def count(folder, pattern):
    return sum(1 for _ in Path(folder).glob(pattern)) if Path(folder).is_dir() else 0


def _copy_files(job):
    """Copy JOB's (pairs, threads): each (source, target) by copy_writable, THREADS at a time; the count."""
    pairs, threads = job
    if threads <= 1:
        for source, target in pairs:
            copy_writable(source, target)
    else:
        with ThreadPoolExecutor(threads) as pool:
            for _ in pool.map(lambda pair: copy_writable(*pair), pairs):
                pass
    return len(pairs)


def copy_files(pairs, processes=PROCESSES, threads=THREADS):
    """Copy every (source, target) of PAIRS (the targets' folders exist) on PROCESSES processes of THREADS threads."""
    processes = max(1, min(processes, len(pairs) // max(1, threads)))
    if processes == 1:
        return _copy_files((pairs, threads))
    try:
        with ProcessPoolExecutor(processes) as pool:
            return sum(pool.map(_copy_files, [(pairs[n::processes], threads) for n in range(processes)]))
    except BrokenProcessPool as exc:      # a copy process ended without its answer (out of memory, killed)
        raise OSError('a copy process stopped: %s' % exc) from exc


def tree_plan(source, target):
    """(folders, files) of copying SOURCE to TARGET as mwad.paths.copy_tree copies it: folders [(source, target,
    depth)] with SOURCE itself at depth 0, files [(source, target)]; None when SOURCE holds a symbolic link (copy_tree's
    own walk follows those)."""
    folders, files = [(str(source), str(target), 0)], []
    for folder, names, found in os.walk(source):
        relative = os.path.relpath(folder, source)
        into = str(target) if relative == '.' else os.path.join(str(target), relative)
        depth = 0 if relative == '.' else relative.count(os.sep) + 1
        for name in names + found:
            if os.path.islink(os.path.join(folder, name)):
                return None
        folders += [(os.path.join(folder, name), os.path.join(into, name), depth + 1) for name in sorted(names)]
        files += [(os.path.join(folder, name), os.path.join(into, name)) for name in sorted(found)]
    return folders, files


def parallel_tree(source, target, processes=PROCESSES, threads=THREADS):
    """mwad.paths.copy_tree(SOURCE, TARGET) with its files copied side by side (copy_files): TARGET must be new, as
    there; its folders are made first, a level at a time; each folder's times and mode (shutil.copystat) are set after
    everything inside it, the deepest first, as copy_tree sets them when it leaves a folder. A SOURCE holding a
    symbolic link is copied by copy_tree itself."""
    plan = tree_plan(source, target)
    if plan is None:
        return copy_tree(source, target)
    folders, files = plan
    os.makedirs(target)
    depths = sorted({depth for _, _, depth in folders})
    with ThreadPoolExecutor(threads) as pool:
        for depth in depths[1:]:
            list(pool.map(os.mkdir, [made for _, made, at in folders if at == depth]))
    # no thread of this process is left when copy_files starts its processes
    copy_files(files, processes, threads)
    with ThreadPoolExecutor(threads) as pool:
        for depth in reversed(depths):
            list(pool.map(lambda pair: shutil.copystat(*pair),
                          [(src, made) for src, made, at in folders if at == depth]))
    return target


def copy_run(run, partial, processes=PROCESSES, threads=THREADS):
    """Copy RUN's served parts into PARTIAL; the list of what was copied."""
    run, partial = Path(run), Path(partial)
    done = []
    for source, target, needed in PARTS:
        if (run / source).is_dir():
            parallel_tree(run / source, partial / target, processes, threads)
            done.append(target)
        elif needed:
            raise FileNotFoundError('%s has no %s (not a finished image build)' % (run, source))
        else:
            partial.mkdir(parents=True, exist_ok=True)
    for folder in RECORDS:
        for record in sorted((run / folder).glob('*.json')) if (run / folder).is_dir() else []:
            if record.is_file():
                copy_writable(record, partial / record.name)
                done.append(record.name)
    return done


def finish(out, name, label=None, version=None, run=None, commit=None, log=print, now=None):
    """Rename OUT/NAME.partial to OUT/NAME (an earlier OUT/NAME renamed aside) and write its SERVED-BUILD.json last."""
    out = Path(out)
    partial, final = out / (name + '.partial'), out / name
    now = time.time() if now is None else now
    mark = {'label': label or name, 'version': version, 'run': run, 'commit': commit, 'copied': stamp(now),
            'maps': count(partial / 'maps', '*.bsp') + count(partial / 'maps', '*.chim'),
            'rooms': count(partial / 'chimi' / 'rooms', '*.crm'), 'world': (partial / 'chim' / 'world.cwi').is_file()}
    if final.exists():
        aside = out / ('%s.old-%d' % (name, now))
        rename(final, aside, log=log)
        log('the earlier copy %s is now %s' % (final.name, aside.name))
    rename(partial, final, log=log)
    (final / MARK).write_text(json.dumps(mark, indent=1) + '\n', encoding='utf-8', newline='\n')
    return final, mark


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=('copy', 'finish', 'list'))
    p.add_argument('--run', type=Path, help='copy: the build run folder')
    p.add_argument('--out', type=Path, required=True, help='the folder toolkit_serve.py --served-build is given')
    p.add_argument('--name', help='the copy\'s folder name (default: the run folder\'s name)')
    p.add_argument('--label', help='the build\'s name on the pages (default: NAME)')
    p.add_argument('--version', help='the build\'s version, kept in SERVED-BUILD.json')
    p.add_argument('--commit', help='the build\'s commit, kept in SERVED-BUILD.json')
    p.add_argument('--keep', type=int, default=KEEP, help='list the copies past the newest KEEP (2) as removable')
    p.add_argument('--processes', type=int, default=PROCESSES,
                   help='copy: processes copying files side by side (default %d)' % PROCESSES)
    p.add_argument('--threads', type=int, default=THREADS,
                   help='copy: threads per process (default %d; 1 = one file after another)' % THREADS)
    a = p.parse_args(argv)
    if a.processes < 1 or a.threads < 1:
        p.error('--processes and --threads must be 1 or more')
    say = lambda text: print('[served-copy] ' + text, flush=True)  # noqa: E731
    if a.action == 'list':
        for t, folder in copies(a.out):
            print('%s  %s' % (stamp(t), folder))
        for folder in older(a.out, a.keep):
            print('older than the newest %d (yours to remove; nothing was removed): %s' % (a.keep, folder))
        return 0
    name = a.name or (a.run.name if a.run else '')
    if not NAME.match(name or ''):
        p.error('--name (or the run folder\'s name) must be a plain name: letters, digits, . _ + -')
    a.out.mkdir(parents=True, exist_ok=True)
    partial = a.out / (name + '.partial')
    if a.action == 'copy':
        if not a.run or not a.run.is_dir():
            p.error('copy needs --run RUN, an existing build run folder')
        if partial.exists():
            aside = a.out / ('%s.partial.old-%d' % (name, time.time()))
            rename(partial, aside, log=say)
            say('an unfinished copy %s is now %s' % (partial.name, aside.name))
        say('%s copying %s -> %s (%d process(es) of %d thread(s))' % (stamp(), a.run, partial, a.processes,
                                                                      a.threads))
        began = time.monotonic()
        try:
            copy_run(a.run, partial, a.processes, a.threads)
        except OSError as exc:
            say('FAILED: %s (the unfinished copy stays as %s)' % (exc, partial))
            return 1
        say('%s copied in %.0f s' % (stamp(), time.monotonic() - began))
    elif not partial.is_dir():
        say('finish: there is no %s to finish' % partial)
        return 1
    final, mark = finish(a.out, name, a.label, a.version, a.run.name if a.run else None, a.commit, log=say)
    say('done: %s (%d maps, %d rooms, CHIM world %s)' % (final, mark['maps'], mark['rooms'],
                                                          'yes' if mark['world'] else 'no'))
    for folder in older(a.out, a.keep):
        say('older than the newest %d (yours to remove; nothing was removed): %s' % (a.keep, folder))
    return 0


if __name__ == '__main__':
    sys.exit(main())
