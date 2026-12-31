# SPDX-License-Identifier: GPL-3.0-only
"""Opt-in disk-only SFB1 model bodies. IDPO and all mdl_t fields stay directly readable."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from chim import filepack, pack_cache

HEADER = 84
# aw_blockfile.h AW_MODELPACK_MOST: the most true bytes one packed sound or area record may have.
# Do not create an envelope that the engine cannot open.
MAX_BODY = 768 * 1024
# The most bytes, header included, of a model that is packed: what the engine's whole-file model loader takes (model.c
# AW_AliasFile). The streaming loader takes longer ones, but not every model (a grouped skin), and a packed model has no
# third way in: a longer model stays plain.
MAX_MODEL = 512 * 1024


def packed(raw, step):
    if raw[:4] != b'IDPO' or len(raw) <= HEADER:
        return raw
    if raw[HEADER:HEADER+4] == b'SFB1':
        raise ValueError('expected a plain IDPO model, got an already packed body')
    if len(raw) > MAX_MODEL:
        return raw
    return raw[:HEADER] + filepack.pack(raw[HEADER:], step)


def decoded(data, expected):
    if len(data) == expected:
        return data
    if not HEADER < expected <= MAX_MODEL or data[:4] != b'IDPO' or data[HEADER:HEADER+4] != b'SFB1':
        raise ValueError('invalid packed IDPO model')
    return data[:HEADER] + filepack.unpack(data[HEADER:], expected - HEADER)


def is_model(name):
    return name.lower().endswith('.mdl')


def check_rows(report, boot_files, worlds, select=is_model, kind='model'):
    """Bind the packing receipt to the file hashes used by partition readback, including moved actors."""
    if not report:
        return
    want = {row['path']: (row['after'], row['result_sha256']) for row in report['files']}
    for group in [boot_files] + [w['files'] for w in worlds]:
        for f in group:
            if select(f['path']):
                if want.pop(f['path'], None) != (f['bytes'], f['sha256']):
                    raise ValueError(kind + ' readback mismatch: ' + f['path'])
    if want:
        raise ValueError('missing ' + kind + ' on disk: ' + min(want))


def _names(boot, select):
    import os

    def fail(exc):
        raise exc

    names = []
    for folder, dirs, files in os.walk(boot, onerror=fail):
        if any((Path(folder)/d).is_symlink() for d in dirs):
            raise ValueError('linked boot directory')
        for name in files:
            p = Path(folder)/name
            if select(p.relative_to(boot).as_posix()):
                if p.is_symlink() or not p.is_file():
                    raise ValueError('linked or invalid file')
                names.append(p.relative_to(boot).as_posix())
    if len({s.lower() for s in names}) != len(names):
        raise ValueError('duplicate file name on FFS')
    return sorted(names)


def image_models(args, boot, out, jobs):
    return image_files(args, boot, out, jobs, 'model', is_model, packed, decoded, HEADER)


@contextmanager
def image_files(args, boot, out, jobs, kind, select, encode, decode, header=0):
    """Stage only changed files, bind them to readback, then restore the logical payload."""
    step = getattr(args, kind + '_blocks', None)
    if step is None:
        yield None
        return
    boot, out = Path(boot), Path(out)
    if (step not in filepack.STEPS or jobs < 1 or boot.is_symlink() or not boot.is_dir()
            or out.resolve().is_relative_to(boot.resolve())):
        raise ValueError('invalid ' + kind + ' packing settings or paths')
    names = _names(boot, select)
    if not names and kind != 'model':
        raise ValueError('missing ' + kind + ' input')
    folder = Path(tempfile.mkdtemp(dir=out, prefix='.' + kind + '-blocks-'))
    staged = folder/'packed'
    backups = folder/'logical'
    swapped = []

    def copy(name):
        raw = (boot/name).read_bytes()
        stored = encode(raw, step) if kind == 'area' else pack_cache.encode(kind, raw, step, encode)
        if len(stored) == len(raw) and stored != raw:
            raise ValueError('unexpected equal-length rewrite: ' + name)
        if len(stored) != len(raw):
            dest = staged/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as stream:
                stream.write(stored)
            data = dest.read_bytes()
            if data != stored or decode(data, len(raw)) != raw:
                raise ValueError(kind + ' mirror readback mismatch: ' + name)
        return dict(path=name, before=len(raw), after=len(stored),
                    source_sha256=hashlib.sha256(raw).hexdigest(),
                    result_sha256=hashlib.sha256(stored).hexdigest())

    try:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            rows = list(pool.map(copy, names))
        summary = dict(format='SFB1', header_bytes=header, step=step, level=filepack.LEVEL,
                       zstd_version=filepack._library().ZSTD_versionNumber(), count=len(rows),
                       packed=sum(r['before'] != r['after'] for r in rows),
                       before=sum(r['before'] for r in rows), after=sum(r['after'] for r in rows))
        report = folder/(kind + '-blocks.json')
        report.write_text(json.dumps(dict(summary, files=rows), sort_keys=True, separators=(',', ':')) + '\n',
                          encoding='utf-8', newline='\n')
        for row in rows:
            if row['before'] == row['after']:
                continue
            name = row['path']
            original = backups/name
            original.parent.mkdir(parents=True, exist_ok=True)
            path = boot/name
            path.rename(original)
            swapped.append((path, original))
            (staged/name).rename(path)
        yield dict(summary, files=rows, receipt=report.name, sha256=hashlib.sha256(report.read_bytes()).hexdigest())
        report.replace(out/report.name)
    finally:
        # A moved boot unit may already have consumed its copy and removed the parent.
        # If a restore fails, leave all remaining originals outside the payload for recovery.
        for path, original in reversed(swapped):
            path.parent.mkdir(parents=True, exist_ok=True)
            original.replace(path)
        shutil.rmtree(folder)
