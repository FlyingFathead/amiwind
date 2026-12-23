# SPDX-License-Identifier: GPL-3.0-only
"""The pinned OpenBLAS kernel against this processor, before any stage (BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76).

tools/blas_kernel.py pins every build process to OpenBLAS's Haswell kernels and the stages run with one BLAS thread
(build_parallel.THREAD_LIMITS), so a matrix product gives the same bytes on every processor. On a processor with
AVX-512 (measured 22 December 2026, NumPy 2.5.3 with OpenBLAS 0.3.34) that kernel ends the process with a segmentation
fault in a float64 matrix product of 24 or more rows with an inner length of about 320 or more, and in least squares
and symmetric eigenvalue calls of a similar size; near that size, whether it crashes depends on where the arrays lie
in memory. The thread limit is not the cause (the kernel crashes with more threads too). The processor's own kernel
does not crash but rounds differently, so the pin stays, and this module stands guard instead:

- THE ENVELOPE (early check `blas-kernel`, stops the build): every kind of linear algebra call the stages make, at
  the largest size their code implies, each at several memory alignments, in a child process with the stages' own
  environment (the pinned kernel, one thread, the fault handler). A crash there would end a stage hours into the
  build; here it stops the build in its first seconds. The envelope comes from ENVELOPE_SOURCE; where the code does
  not bound a size, the size is a generous guess, and its row says so.
- THE EDGE PROBE (recorded, never stops a build): the smallest sizes known to crash, each in a child process of its
  own. Its verdict goes into the build's log and its report, so a build on an affected processor says so although
  the stages stay below that size.
- THE CRASH REPORT: every stage process runs with Python's fault handler (stage_diagnostics), so a crash in native code
  prints the Python file and line it happened at into the stage's log.
- THE CENSUS (--blas-shape-census LOG, a diagnostic of development builds, refused for release candidates and finals):
  the stages run with tools/blas_shape_census.c preloaded (Linux), which writes the shape of every large float64 call
  to LOG before the call runs, and each process's largest shapes at its end. It measures the envelope on the game data;
  it changes no result and no stage key.

None of this changes a result or a stage key: the stage keys read only the AMIWIND_ settings a stage's code names
(build_cache.stage_environment), and the variables here are not such settings.
"""
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ENTRY = 'BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76'
GUIDE = 'docs/LINUX_BUILD.md, "A stage ends with a segmentation fault"'
SETUP_MODES = ('install_dependencies', 'install_sdk', 'versions')   # build.py NO_CONVERSION_MODES that run before the tools
CHILD_SECONDS = 120

# Every stage process: Python's fault handler (a native crash prints its Python stack into the stage's log).
CRASH_REPORT = {'PYTHONFAULTHANDLER': '1'}

# The census (--blas-shape-census): the library the stages preload and the log it writes. Not AMIWIND_ names: no stage
# key reads them.
CENSUS_OPTION = '--blas-shape-census'
CENSUS_LIBRARY_ENV = 'AW_BLAS_SHAPE_CENSUS_LIBRARY'
CENSUS_LOG_ENV = 'AW_BLAS_SHAPE_LOG'
CENSUS_SOURCE = Path(__file__).resolve().parent / 'blas_shape_census.c'

# THE ENVELOPE: (name, kind, sizes, where the stages make it). Kinds: gemm64 / gemm32 (M, K, N: an M x K by K x N
# product), gemv64 (M, K: an M x K matrix by a vector), solve (N, right-hand sides), inv (N), pinv (M, N), svd (M, N),
# svd-batched (count, M, N: a stack of small ones, and the products of their factors), lstsq (M, N).
ENVELOPE_SOURCE = 'the code reading of 2026-12-22, census not run'
ENVELOPE = (
    ('points by a 3 x 3 rotation', 'gemm64', (100000, 3, 3),
     'model and placement transforms (prepare_scenery world_bounds, lava, oil_surface, world_estimate_data); '
     'the point count is a guess'),
    ('points by a 4 x 4 matrix', 'gemm64', (100000, 4, 4),
     'homogeneous transforms (lamp_lightmaps, skeletal_actor, creature_tables); the point count is a guess'),
    ('a 4 x 4 transform chain', 'gemm64', (4, 4, 4), 'skeletal_actor, creature_tables, object_movers'),
    ('the heap rings in float32', 'gemm32', (512, 2048, 1024),
     'chim/heap.py _rings and the ring scan (positions by chunks by models or textures); the chunk and model counts '
     'are guesses'),
    ('the heap totals', 'gemv64', (512, 2048), 'chim/heap.py _rings (positions by chunks, by a vector of sizes)'),
    ('a face\'s lightmap samples', 'solve', (3, 4096),
     'chim/lighting.py face_sample_points (3 x 3, a right-hand side per sample); the sample count is a guess'),
    ('a 3 x 3 solve', 'solve', (3, 2), 'mesh_geometry, mold_shell, chim_tree_rally, planar_merge, prepare_census'),
    ('a 4 x 4 inverse', 'inv', (4,), 'skeletal_actor, creature_tables, object_movers, interior_lighting'),
    ('a 3 x 2 pseudo-inverse', 'pinv', (3, 2), 'npc_geometry, prepare_quake, static_lod'),
    ('a point set\'s axes', 'svd', (100000, 3),
     'mesh_geometry, floor_room, outer_hull, outer_reduce, npc_geometry, mesh_seam_check, drawn_collision; the point '
     'count is a guess'),
    ('a plume\'s axes', 'svd', (100000, 2), 'effect_kinds, ghostfence_effects; the point count is a guess'),
    ('3 x 3 rotations by the thousand', 'svd-batched', (1000, 3, 3), 'npc_geometry (the rotations of a pose fit)'),
    ('a point set\'s plane fit', 'lstsq', (100000, 4),
     'mesh_geometry, oil_surface, talk_pack; the point count is a guess'),
)
# THE EDGE PROBE: (name, kind, sizes), the smallest crashing sizes measured on 22 December 2026.
EDGE = (
    ('a float64 product 24 x 384 by 384 x 8', 'gemm64', (24, 384, 8)),
    ('least squares 500 x 40', 'lstsq', (500, 40)),
    ('a symmetric eigenvalue problem 400 x 400', 'eigh', (400,)),
)
# where the arrays start, in bytes past a 64-byte boundary: (first input, second input, output)
ALIGNMENTS = ((0, 0, 0), (8, 16, 32), (16, 32, 8), (32, 8, 16))


# ---------------------------------------------------------------- the stages' environment

def stage_diagnostics(environ=None, census=True):
    """{name: value} every stage process gets beside build_parallel.THREAD_LIMITS: the fault handler, and with
    --blas-shape-census (CENSUS_LIBRARY_ENV in ENVIRON) the census library preloaded. CENSUS False: the handler alone."""
    environ = os.environ if environ is None else environ
    extra = dict(CRASH_REPORT)
    library = environ.get(CENSUS_LIBRARY_ENV) if census else None
    if library:
        extra['LD_PRELOAD'] = ' '.join(part for part in (environ.get('LD_PRELOAD'), library) if part)
    return extra


def probe_environment(environ=None):
    """The environment a stage process runs with (build.py and build_parallel.execute_parallel), without the census
    library: the build process's own (the pinned kernel, tools/blas_kernel.py), one BLAS thread, the fault handler."""
    from build_parallel import THREAD_LIMITS
    base = os.environ if environ is None else environ
    return dict(base, **THREAD_LIMITS, **stage_diagnostics(base, census=False), PYTHONUNBUFFERED='1')


# ---------------------------------------------------------------- the child process

def _placed(np, shape, offset, dtype):
    """A zeroed array of SHAPE that starts OFFSET bytes past a 64-byte boundary."""
    size = int(np.prod(shape)) * np.dtype(dtype).itemsize
    raw = np.zeros(size + 128, np.uint8)
    start = (-raw.ctypes.data) % 64 + offset
    return raw[start:start + size].view(dtype).reshape(shape)


def _filled(np, rng, shape, offset, dtype=None):
    dtype = dtype or np.float64
    out = _placed(np, shape, offset, dtype)
    out[...] = rng.standard_normal(shape)
    return out


def _operation(np, kind, sizes, alignment, rng):
    first, second, third = alignment
    if kind in ('gemm64', 'gemm32'):
        dtype = np.float64 if kind == 'gemm64' else np.float32
        m, k, n = sizes
        np.matmul(_filled(np, rng, (m, k), first, dtype), _filled(np, rng, (k, n), second, dtype),
                  out=_placed(np, (m, n), third, dtype))
    elif kind == 'gemv64':
        m, k = sizes
        np.matmul(_filled(np, rng, (m, k), first), _filled(np, rng, (k,), second),
                  out=_placed(np, (m,), third, np.float64))
    elif kind == 'solve':
        n, right = sizes
        a = _filled(np, rng, (n, n), first)
        a *= 0.1
        a += np.eye(n)
        np.linalg.solve(a, _filled(np, rng, (n, right), second))
    elif kind == 'inv':
        n, = sizes
        a = _filled(np, rng, (n, n), first)
        a *= 0.1
        a += np.eye(n)
        np.linalg.inv(a)
    elif kind == 'pinv':
        np.linalg.pinv(_filled(np, rng, tuple(sizes), first))
    elif kind == 'svd':
        points = _filled(np, rng, tuple(sizes), first)
        np.linalg.svd(points - points.mean(axis=0), full_matrices=False)
    elif kind == 'svd-batched':
        left, _, right = np.linalg.svd(_filled(np, rng, tuple(sizes), first))
        np.matmul(left, right)
    elif kind == 'lstsq':
        m, n = sizes
        np.linalg.lstsq(_filled(np, rng, (m, n), first), _filled(np, rng, (m,), second), rcond=None)
    elif kind == 'eigh':
        n, = sizes
        a = _filled(np, rng, (n, n), first)
        np.linalg.eigh(a + a.T)
    elif kind == 'native-crash':                 # the tests' stand-in for a crashing kernel: a real one in native code
        import ctypes
        ctypes.string_at(0)
    else:
        raise ValueError('unknown operation kind %r' % kind)


def _child(argv):
    """python3 blas_crash_check.py --run OPERATIONS_JSON ALIGNMENTS_JSON: each operation at each alignment, a 'begin'
    line before and an 'end' line after it, 'all done' at the end."""
    import numpy as np
    operations, alignments = json.loads(argv[1]), json.loads(argv[2])
    rng = np.random.default_rng(76)
    for name, kind, sizes in operations:
        for alignment in alignments:
            label = '%s @%s' % (name, '/'.join(str(v) for v in alignment))
            print('begin ' + label, flush=True)
            _operation(np, kind, sizes, alignment, rng)
            print('end ' + label, flush=True)
    print('all done', flush=True)
    return 0


# ---------------------------------------------------------------- the parent

def _ended_by(returncode):
    """'signal 11 (SIGSEGV)' / 'an access violation' for a process a crash ended, else None."""
    if returncode is None:
        return None
    if returncode < 0:
        try:
            import signal
            return 'signal %d (%s)' % (-returncode, signal.Signals(-returncode).name)
        except (ValueError, AttributeError):
            return 'signal %d' % -returncode
    if returncode in (0xC0000005, -1073741819):
        return 'an access violation'
    if returncode > 128 and returncode - 128 in (4, 6, 7, 8, 11):   # a shell's 128 + signal
        return 'signal %d' % (returncode - 128)
    return None


def _unfinished(stdout):
    begun = None
    for line in (stdout or '').splitlines():
        if line.startswith('begin '):
            begun = line[len('begin '):]
        elif line.startswith('end ') and line[len('end '):] == begun:
            begun = None
    return begun


def run_operations(operations, alignments, environ=None, timeout=CHILD_SECONDS, runner=subprocess.run):
    """Run OPERATIONS [(name, kind, sizes)] at ALIGNMENTS in one child process with the stages' environment.
    {'status': 'ok' | 'crashed' | 'failed' | 'timeout', 'operation': the one that did not end (or None),
    'returncode', 'ended_by', 'detail'}."""
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--run',
               json.dumps([[name, kind, list(sizes)] for name, kind, sizes in operations]),
               json.dumps([list(alignment) for alignment in alignments])]
    try:
        done = runner(command, env=probe_environment(environ), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode('utf-8', 'replace') if isinstance(exc.stdout, bytes) else (exc.stdout or '')
        return {'status': 'timeout', 'operation': _unfinished(out), 'returncode': None, 'ended_by': None,
                'detail': 'still running after %d s' % timeout}
    ended_by = _ended_by(done.returncode)
    if done.returncode == 0 and 'all done' in (done.stdout or '').splitlines():
        status = 'ok'
    else:
        status = 'crashed' if ended_by else 'failed'
    lines = [line.strip() for line in (done.stderr or '').splitlines() if line.strip()]
    return {'status': status, 'operation': _unfinished(done.stdout), 'returncode': done.returncode,
            'ended_by': ended_by, 'detail': lines[-1][:300] if lines and status != 'ok' else ''}


def _processor():
    try:
        with open('/proc/cpuinfo', encoding='utf-8', errors='replace') as cpuinfo:
            for line in cpuinfo:
                if line.startswith('model name'):
                    return line.split(':', 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine() or 'unknown'


def check(log=print, environ=None, envelope=ENVELOPE, edge=EDGE, alignments=ALIGNMENTS, runner=subprocess.run):
    """The envelope and the edge probe in the stages' environment. (record, [problem]): a problem only when an
    envelope operation does not run to its end; the edge probe is recorded and never a problem."""
    began = time.monotonic()
    env = probe_environment(environ)
    kernel = env.get('OPENBLAS_CORETYPE') or 'not pinned'
    threads = env.get('OPENBLAS_NUM_THREADS') or 'not limited'
    where = {name: place for name, _, _, place in envelope}
    found = run_operations([(name, kind, sizes) for name, kind, sizes, _ in envelope], alignments, environ,
                           runner=runner)
    record = {'kernel': kernel, 'threads': threads, 'processor': _processor(), 'entry': ENTRY,
              'envelope': dict(found, source=ENVELOPE_SOURCE, operations=len(envelope), alignments=len(alignments)),
              'edge': []}
    problems = []
    setting = 'the pinned OpenBLAS kernel %s and %s BLAS thread%s, as every stage runs' % (
        kernel, threads, '' if threads == '1' else 's')
    if found['status'] == 'ok':
        log('  the stages\' linear algebra envelope: %d operations at %d memory alignments ran to their end with %s '
            '(envelope from %s)' % (len(envelope), len(alignments), setting, ENVELOPE_SOURCE))
    else:
        operation = (found['operation'] or 'its start').rsplit(' @', 1)[0]
        how = {'crashed': 'crashed with %s' % found['ended_by'], 'timeout': 'did not end (%s)' % found['detail'],
               'failed': 'failed (exit %s: %s)' % (found['returncode'], found['detail'] or '-')}[found['status']]
        problems.append(
            'the stages\' linear algebra %s on this processor (%s) with %s, in %s%s: a stage that makes it would end '
            'the same way hours into the build (envelope from %s). The pin keeps every processor\'s results the same '
            'bytes and is not loosened; report it with this log (%s; %s)'
            % (how, record['processor'], setting, operation,
               ' (%s)' % where[operation] if operation in where else '', ENVELOPE_SOURCE, ENTRY, GUIDE))
    for name, kind, sizes in edge:
        result = run_operations([(name, kind, sizes)], ((0, 0, 0),), environ, runner=runner)
        record['edge'].append({'name': name, 'status': result['status'], 'ended_by': result['ended_by'],
                               'returncode': result['returncode']})
    record['seconds'] = round(time.monotonic() - began, 3)
    for line in edge_lines(record):
        log('  ' + line)
    return record, problems


def edge_lines(record):
    rows = (record or {}).get('edge') or []
    if not rows:
        return []
    bad = [row for row in rows if row['status'] != 'ok']
    if not bad:
        return ['edge probe (recorded, never stops a build): none of the %d sizes known to crash the pinned kernel '
                'crashes on this processor' % len(rows)]
    below = ((record.get('envelope') or {}).get('status') == 'ok')
    return ['edge probe (recorded, never stops a build): %s; on this processor the pinned kernel %s crashes at sizes '
            'like these (in float64 products from about 24 rows and an inner length of 320)%s (%s)'
            % ('; '.join('%s: %s' % (row['name'], row['ended_by'] or row['status']) for row in bad),
               record.get('kernel'), ', which the stages\' envelope stays below' if below else '', ENTRY)]


def early(context):
    """Early check `blas-kernel` (phase inputs): the envelope stops the build when an operation in it does not run to
    its end in the stages' environment; the edge probe is recorded (context.args.blas_kernel_check, the build report).
    Not run in a setup mode (--install-dependencies, --install-sdk, --versions): those run before NumPy is installed."""
    args = context.args
    if args is not None and any(getattr(args, mode, False) for mode in SETUP_MODES):
        context.log('  not run in a setup mode: NumPy, which it measures, is not installed yet; the build runs it')
        return []
    record, problems = check(log=context.log)
    if args is not None:
        args.blas_kernel_check = record
    return problems


def report_lines(record, census=None):
    """The build report's lines: the kernel, the envelope's verdict, the edge probe, the census."""
    if not record:
        lines = ['OpenBLAS kernel: not checked in this build (the early check blas-kernel did not run).']
    else:
        envelope = record.get('envelope') or {}
        verdict = 'ran to its end' if envelope.get('status') == 'ok' else '%s in %s' % (
            envelope.get('status'), envelope.get('operation'))
        lines = ['OpenBLAS kernel: %s, %s BLAS thread(s) per stage process, on %s. The stages\' linear algebra '
                 'envelope (%s operations at %s alignments, from %s): %s.'
                 % (record.get('kernel'), record.get('threads'), record.get('processor'), envelope.get('operations'),
                    envelope.get('alignments'), envelope.get('source'), verdict)]
        lines += [line[0].upper() + line[1:] + '.' for line in edge_lines(record)]
    if census:
        lines.append('BLAS shape census: on (%s); the shapes are in %s.' % (CENSUS_OPTION, census.get('log')))
    return lines


# ---------------------------------------------------------------- the census

def start_census(args, version, log=print, runner=subprocess.run):
    """--blas-shape-census LOG: refused for a release candidate or final (project_version); compiles the census
    library beside LOG with the C compiler (CC, else cc) and sets CENSUS_LIBRARY_ENV and CENSUS_LOG_ENV in this
    process's environment, so stage_diagnostics preloads it into every stage. Nothing in a check, plan or dry run.
    The record ({'log', 'library'}) or None."""
    target = getattr(args, 'blas_shape_census', None)
    if not target:
        return None
    from project_version import require_private_test_version
    require_private_test_version(version, [CENSUS_OPTION])
    if not sys.platform.startswith('linux'):
        raise ValueError('%s needs Linux: the census library is preloaded into the stages with LD_PRELOAD'
                         % CENSUS_OPTION)
    if any(getattr(args, mode, False) for mode in ('check', 'plan', 'dry_run')):
        log('BLAS shape census: not started in a check, plan or dry run')
        return None
    path = Path(target).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    library = path.with_name(path.name + '.so')
    compiler = os.environ.get('CC') or 'cc'
    command = [compiler, '-shared', '-fPIC', '-O2', '-o', str(library), str(CENSUS_SOURCE), '-ldl']
    try:
        done = runner(command, capture_output=True, text=True)
    except OSError as exc:
        raise ValueError('%s: the census library was not compiled (%s: %s)' % (CENSUS_OPTION, compiler, exc)) from exc
    if done.returncode != 0:
        raise ValueError('%s: the census library was not compiled (%s, exit %s): %s'
                         % (CENSUS_OPTION, ' '.join(command), done.returncode, (done.stderr or '').strip()[-500:]))
    os.environ[CENSUS_LIBRARY_ENV] = str(library)
    os.environ[CENSUS_LOG_ENV] = str(path)
    record = {'log': str(path), 'library': str(library)}
    args.blas_census_record = record
    log('BLAS shape census: every stage runs with %s preloaded and writes its large float64 shapes to %s (a '
        'diagnostic of development builds: no result and no stage key changes)' % (library, path))
    return record


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--run':
        sys.exit(_child(sys.argv[1:]))
    sys.exit('usage: blas_crash_check.py --run OPERATIONS_JSON ALIGNMENTS_JSON (the early check blas-kernel runs it)')
