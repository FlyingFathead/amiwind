# SPDX-License-Identifier: GPL-3.0-only
"""Reuse the same physical SFB1 bytes in preflight and image placement."""
import hashlib
import json
import os
import threading
import uuid
from functools import lru_cache

import pass_cache

# At most one writer for a key in this process. Writers in other processes and
# containers are kept apart by _publish: each has a temporary file of its own.
_locks = [threading.Lock() for _ in range(256)]
_counts_lock = threading.Lock()
_counts = {}


def counts():
    with _counts_lock:
        return {k: v.copy() for k, v in _counts.items()}


def _count(kind, hit):
    with _counts_lock:
        row = _counts.setdefault(kind, dict(hits=0, misses=0))
        row['hits' if hit else 'misses'] += 1


@lru_cache(maxsize=5)
def _sources(kind):
    # Only the encoder code. Disk locations, run, build kind, version label
    # and time do not influence a packed file.
    from chim import filepack as p
    from file_cache import code_identity
    functions = [p._compress, p._filter, p._best_frame, p.pack]
    if kind == 'model':
        from chim import modelpack
        functions.append(modelpack.packed)
    elif kind == 'sound':
        from chim import assetpack
        functions.extend((assetpack.sound, assetpack._wave))
    elif kind == 'area-record':
        from chim import assetpack
        functions.append(assetpack._pack_record)
    return code_identity(*functions)


def _settings(kind, step):
    from chim import filepack as p
    from chim.modelpack import MAX_BODY, MAX_MODEL, HEADER
    limits = {'model': [HEADER, MAX_MODEL], 'sound': MAX_BODY, 'area-record': MAX_BODY}
    return [kind, step, p.FILTERS, p.LEVEL, p._library().ZSTD_versionNumber(),
            1 if kind == 'area-record' else 512, limits.get(kind),
            p.RAW, p.DIFFERENCE, p.HEADER.format, p.ROW.format, p.F.FFS_MAX_PACK]


def _publish(path, data):
    """Give PATH its bytes in one step: written to this writer's own new file, closed, then renamed. The name never
    repeats: a process number does, because two containers on one cache can both be process 1, and then one writer
    empties the file the other is about to rename. A write that fails leaves its .tmp for the cache cleanup
    (tools/build_gc.py), as the other caches' writers do."""
    partial = path.with_name('%s.%s.tmp' % (path.name, uuid.uuid4().hex))
    with open(partial, 'xb') as stream:
        stream.write(data)
    os.replace(partial, path)


class _Cache(pass_cache.PassCache):
    """The pass cache's entries, keys and checks, written by _publish. Only the image step packs files; the writer all
    stages share stays as it is, because its text is part of their keys."""

    def store(self, input_sha256, row, output=None, mesh_rows=None):
        """The bytes first, the record that names them last. Never fails a build."""
        _discard(self, input_sha256)
        meta_path, blob_path = self._paths(input_sha256)
        try:
            meta_path.parent.mkdir(parents=True, exist_ok=True)
            if output is not None:
                _publish(blob_path, output)
            meta = {'format': pass_cache.FORMAT, 'pass': self.name, 'input_sha256': input_sha256,
                    'output_sha256': None if output is None else hashlib.sha256(output).hexdigest(), 'row': row}
            if mesh_rows:
                meta['mesh_rows'] = mesh_rows
            import cache_provenance
            cache_provenance.attach_pass(meta, output, 'image-passes/' + self.name, self.key(input_sha256), self.options, self.sources, self)
            _publish(meta_path, (json.dumps(meta) + '\n').encode('utf-8'))
        except (OSError, TypeError, ValueError):
            pass


def _discard(cache, digest):
    # A failed encoder has no result to store. Release the pass recorder
    # the same way PassCache.store would, without making a negative entry.
    import mesh_tables
    used = pass_cache._RECORDING.pop(cache._slot(digest), None)
    if used is not None:
        mesh_tables.end(used)


def encode(kind, raw, step, make, digest=None):
    """Store only a shorter result, or an explicit, checked unchanged marker."""
    root = pass_cache.folder()
    if root is None:
        return make(raw, step)
    if kind not in ('base', 'store', 'model', 'sound', 'area-record'):
        raise ValueError('invalid SFB1 cache kind')
    cache = _Cache('sfb1', _settings(kind, step), _sources(kind), root)
    if digest is None:
        digest = hashlib.sha256(raw).hexdigest()
    key = cache.key(digest)
    with _locks[int(key[:2], 16)]:
        try:
            try:
                result = cache.load(digest)
            except (OSError, TypeError, KeyError, AttributeError, ValueError):
                result = None
            if result is not None:
                row, blob = result
                if blob is None and row == [key, 'plain', len(raw), digest]:
                    _count(kind, True)
                    return raw
                if blob is not None and 0 < len(blob) < len(raw) and row == [
                        key, 'packed', len(blob), hashlib.sha256(blob).hexdigest()]:
                    _count(kind, True)
                    return blob
            _count(kind, False)
            output = make(raw, step)
            if output == raw:
                cache.store(digest, [key, 'plain', len(raw), digest], mesh_rows={})
            elif 0 < len(output) < len(raw):
                cache.store(digest, [key, 'packed', len(output), hashlib.sha256(output).hexdigest()], output, mesh_rows={})
            else:
                raise ValueError('invalid SFB1 cache output')
            return output
        finally:
            _discard(cache, digest)
