# SPDX-License-Identifier: GPL-3.0-only
"""The builder's toolchain against its reference, checked before anything else (TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76;
docs/BUILD_DEPENDENCIES.md "Toolchain parity").

A build whose Python, packages or programs differ from the ones the game is built with can make another game, or fail
days later: a build with another Pillow made a scene palette without its ramps and stopped in its last stage after 58
hours (BUILD-PALETTE-RAMP-PILLOW-VERSION-75). tools/build-reference.json is the one reference manifest, measured in the
builder Docker image (tools/build_docker.py) the development builds run in:
- the Python minor version;
- the exact version of every Python package the builder imports (tools/build_dependencies.py PACKAGES, whose coverage
  test reads the imports of tools/ and src/);
- the exact version, or the SHA-256 of the program or file, of every outside program and kit the stages call (the ones
  tools/build_dependencies.py program_problems needs);
- the OpenBLAS kernel family NumPy and SciPy compute with (tools/blas_kernel.py);
- for the packages whose results feed the game, the SHA-256 of a few of their operations on made-up inputs (behaviour
  fingerprints): two builds of one version that compute differently differ there.

check() compares the toolchain in use with it right after the dependency check at the start of an image build, its
--check and its --plan (tools/build.py dependencies_first), in a few seconds, and stops the build with every
difference at once, each with its fix. One explicit option, --allow-toolchain-difference, builds on anyway: a
private-test waiver (refused for release candidates and finals, listed in release readiness), the differences written
into build-state.json "toolchain", the image's build.json ("toolchain": "not reference" and "toolchain_differences")
and the build report, and the release check (tools/release_completeness.py) refuses such an image. A build that takes
a stage from a run made on a differing toolchain stops before its first stage (early check toolchain-parity, phase
stored).

  python3 tools/toolchain_parity.py [--tools-dir DIR]    the comparison and its time (exit 1 on a difference)
  python3 tools/toolchain_parity.py --measure            this machine's values in the manifest's form

Standard library at import; each fingerprint imports its own package.
"""
import argparse
from collections import namedtuple
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import time

if str(Path(__file__).resolve().parent) not in sys.path:  # run as a script; never ahead of src/ when imported
    sys.path.append(str(Path(__file__).resolve().parent))
from build_dependencies import RULE, Stop as _DependencyStop  # noqa: E402

MANIFEST = Path(__file__).with_name('build-reference.json')
MANIFEST_NAME = 'tools/build-reference.json'
OPTION = '--allow-toolchain-difference'
GUIDE = 'docs/BUILD_DEPENDENCIES.md, "Toolchain parity"'
NOT_REFERENCE = 'not reference'
STATE_FILE = 'build-state.json'

Difference = namedtuple('Difference', 'kind name reference found fix')

DOCKER = ('or build in the builder Docker image made from this version (python3 tools/run_docker.py; '
          'docs/DOCKER_BUILD.md)')
FIX = {
    'python': 'build with Python %s: the builder Docker image made from this version has it (python3 '
              'tools/run_docker.py; docs/DOCKER_BUILD.md), or make the builder\'s own environment with it '
              '(python%s -m venv TOOLS/venv, then ./build.sh --install-dependencies)',
    'package': 'run ./build.sh --install-dependencies once: it installs the exact versions of '
               'tools/build_dependencies.py into the builder\'s own environment, over any other installed version; '
               + DOCKER,
    'apt': 'install the version Ubuntu 24.04 ships (the system package %s), ' + DOCKER,
    'kit': '%s, ' + DOCKER,
    'machine': 'build on an x86-64 processor with AVX2 and FMA and leave OPENBLAS_CORETYPE unset (the builder sets '
               'it), ' + DOCKER,
    'fingerprint': 'the installed %s computes other results than the reference build of the same version (another '
                   'build of the package or of a library it loads); reinstall it with ./build.sh '
                   '--install-dependencies, ' + DOCKER,
}


class Stop(_DependencyStop):
    """The toolchain differs from the reference: the build stops before anything else, with BLOCK as its message
    (tools/build.py catches it as a dependency stop: the block and the build report's name)."""


def load(path=None):
    """The reference manifest (tools/build-reference.json)."""
    return json.loads(Path(path or MANIFEST).read_text(encoding='utf-8'))


# ---------------------------------------------------------------- behaviour fingerprints

def _noise(count, seed):
    """COUNT bytes of a fixed integer hash sequence: the same on every machine (made-up data)."""
    import numpy as np
    mask = np.uint64(0xffffffff)
    x = (np.arange(count, dtype=np.uint64) * np.uint64(2654435761) + np.uint64(seed)) & mask
    x ^= x >> np.uint64(15)
    x = (x * np.uint64(2246822519)) & mask
    x ^= x >> np.uint64(13)
    x = (x * np.uint64(3266489917)) & mask
    x ^= x >> np.uint64(16)
    return (x >> np.uint64(24)).astype(np.uint8)


def _floats(count, seed, low=-4.0, high=4.0):
    """COUNT float64 values from the fixed sequence (two bytes each), exact on every machine."""
    import numpy as np
    raw = _noise(count * 2, seed).astype(np.float64).reshape(-1, 2)
    return low + (raw[:, 0] * 256 + raw[:, 1]) * ((high - low) / 65535.0)


def _digest(*arrays):
    import numpy as np
    out = hashlib.sha256()
    for array in arrays:
        value = np.ascontiguousarray(array)
        out.update(('%s%s' % (value.dtype.str, value.shape)).encode() + value.tobytes())
    return out.hexdigest()


def numpy_fingerprint():
    """{operation: SHA-256} of NumPy operations the stages use, on made-up inputs: IEEE arithmetic, sorting, rounding,
    casts, reductions, the random generator and the linear algebra (matrix products, eigh, solve: the pinned OpenBLAS
    kernel's results). Left out: the transcendental functions (sin, exp, log), whose code NumPy picks by the
    processor's instruction set."""
    import numpy as np
    a, b, c = _floats(4096, 1), _floats(4096, 2), _floats(4096, 3, 0.5, 9.0)
    ops = {'arithmetic': _digest(a * b + c, a / c, np.sqrt(c), a.astype(np.float32) / c.astype(np.float32),
                                 np.minimum(a, b), np.abs(a) ** 2, np.mod(a, 1.5))}
    m, n = _floats(64 * 48, 4).reshape(64, 48), _floats(48 * 40, 5).reshape(48, 40)
    sym = _floats(64, 6).reshape(8, 8)
    sym = sym @ sym.T + 8 * np.eye(8)
    ops['linear-algebra'] = _digest(m @ n, m.astype(np.float32) @ n.astype(np.float32), np.dot(a, b),
                                    m[:, :3] @ sym[:3, :3], np.linalg.eigh(sym)[0], np.linalg.solve(sym, _floats(8, 7)),
                                    np.linalg.norm(m, axis=1), np.cross(m[:40, :3], n.T[:, :3]))
    keys = (_noise(4096, 8).astype(np.int64) * 4099 + np.arange(4096)) % 100003     # distinct keys: no ties
    grid = np.round(a * 3)
    unique = np.unique(grid, return_inverse=True, return_counts=True)
    ops['sort-unique'] = _digest(np.sort(a), np.argsort(keys), np.argsort(grid, kind='stable'), *unique,
                                 np.searchsorted(np.sort(a), b), np.lexsort((b, grid)))
    ops['round-cast'] = _digest(np.round(a * 100.5), np.rint(a * 7.5), np.floor(a), np.ceil(b),
                                np.clip(a * 40, -128, 127).astype(np.int8), (c * 28.3).astype(np.uint8),
                                np.round(a, 3), (a * 1000).astype(np.int32))
    ops['reductions'] = _digest(np.sum(a), np.mean(b), np.cumsum(a), np.sum(m, axis=0), np.prod(c[:40]), np.var(b),
                                np.interp(a, np.sort(b), c), np.histogram(a, bins=17)[0])
    rng = np.random.default_rng(76)
    ops['random'] = _digest(rng.integers(0, 1 << 30, 256), rng.random(256), rng.permutation(64))
    return ops


def scipy_fingerprint():
    """{operation: SHA-256} of the SciPy operations the stages use (scipy.spatial cKDTree, ConvexHull, Delaunay,
    HalfspaceIntersection, Rotation; scipy.ndimage; scipy.optimize linprog and nnls), on made-up inputs."""
    import numpy as np
    from scipy import ndimage
    from scipy.optimize import linprog, nnls
    from scipy.spatial import ConvexHull, Delaunay, HalfspaceIntersection, cKDTree
    from scipy.spatial.transform import Rotation
    points = _floats(600, 11).reshape(200, 3)
    tree = cKDTree(points)
    distance, index = tree.query(_floats(90, 12).reshape(30, 3), k=3)
    near = [np.array(sorted(row), np.int64) for row in tree.query_ball_point(points[:5], 1.5)]
    ops = {'kd-tree': _digest(distance, index, np.array([len(row) for row in near]), np.concatenate(near))}
    hull = ConvexHull(points)
    cube = np.array([[1, 0, 0, -1], [-1, 0, 0, -1], [0, 1, 0, -1], [0, -1, 0, -1], [0, 0, 1, -1], [0, 0, -1, -1],
                     [1, 1, 1, -2.5]], float)
    ops['qhull'] = _digest(hull.vertices, hull.simplices, hull.equations, np.array([hull.volume, hull.area]),
                           Delaunay(points[:60, :2]).simplices, HalfspaceIntersection(cube, np.zeros(3)).intersections)
    quats = _floats(80, 13).reshape(20, 4)
    turn = Rotation.from_quat(quats / np.linalg.norm(quats, axis=1)[:, None])
    ops['rotation'] = _digest(turn.as_matrix(), turn.apply(points[:20]), (turn * turn.inv()).as_quat())
    mask = _noise(48 * 48, 14).reshape(48, 48) > 90
    labels, count = ndimage.label(mask)
    ops['ndimage'] = _digest(ndimage.distance_transform_edt(mask), labels, np.array([count]),
                             ndimage.binary_dilation(mask, iterations=2), ndimage.binary_erosion(mask))
    plan = linprog(np.array([-1.0, -2.0, 0.5]), A_ub=np.array([[1.0, 1.0, 1.0], [2.0, -1.0, 0.5], [-1.0, 3.0, 1.0]]),
                   b_ub=np.array([4.0, 3.0, 6.0]), bounds=[(0, 5)] * 3, method='highs')
    weights, residual = nnls(np.abs(_floats(60, 15).reshape(12, 5)), np.abs(_floats(12, 16)))
    ops['optimize'] = _digest(np.round(plan.x, 9), np.array([plan.status]), np.round(weights, 12),
                              np.array([round(float(residual), 12)]))
    return ops


def fast_simplification_fingerprint():
    """{operation: SHA-256} of fast-simplification's simplify (the model reduction) on a made-up closed mesh."""
    import fast_simplification
    import numpy as np
    rows, cols = 24, 32
    # a bumpy sphere from exact table values (cosines and sines rounded to 2**-20), the same input on every machine
    step = np.round(np.cos(np.arange(rows + 1) * (np.pi / rows)) * 2 ** 20) / 2 ** 20
    ring = np.round(np.sin(np.arange(rows + 1) * (np.pi / rows)) * 2 ** 20) / 2 ** 20
    cp = np.round(np.cos(np.arange(cols) * (2 * np.pi / cols)) * 2 ** 20) / 2 ** 20
    sp = np.round(np.sin(np.arange(cols) * (2 * np.pi / cols)) * 2 ** 20) / 2 ** 20
    bump = 1.0 + _noise((rows + 1) * cols, 17).reshape(rows + 1, cols) / 2560.0
    points = np.stack([ring[:, None] * cp[None, :] * bump, ring[:, None] * sp[None, :] * bump,
                       np.repeat(step[:, None], cols, 1) * bump], -1).reshape(-1, 3).astype(np.float32)
    faces = []
    for r in range(rows):
        for k in range(cols):
            p, q = r * cols + k, r * cols + (k + 1) % cols
            faces += [[p, p + cols, q], [q, p + cols, q + cols]]
    out_points, out_faces = fast_simplification.simplify(points, np.array(faces, np.int64), target_reduction=0.6)
    return {'simplify': _digest(np.asarray(out_points), np.asarray(out_faces))}


def pillow_fingerprint():
    """{operation: SHA-256} of the Pillow operations the scene palette passes through (tools/scene_palette_ramps.py)."""
    import scene_palette_ramps
    return dict(scene_palette_ramps.fingerprint()['operations'])


FINGERPRINTS = {
    'numpy': numpy_fingerprint,
    'scipy': scipy_fingerprint,
    'Pillow': pillow_fingerprint,
    'fast-simplification': fast_simplification_fingerprint,
}


# ---------------------------------------------------------------- the comparison

def python_differences(reference, version_info=None):
    info = tuple(version_info or sys.version_info)
    found = '%d.%d' % info[:2]
    if found == reference['python_minor']:
        return []
    return [Difference('python', 'Python', reference['python_minor'], '.'.join(str(part) for part in info[:3]),
                       FIX['python'] % (reference['python_minor'], reference['python_minor']))]


def package_differences(reference, version=None):
    version = version or importlib.metadata.version
    out = []
    for name, wanted in reference['packages'].items():
        try:
            found = version(name)
        except Exception:  # noqa: BLE001 - not installed, or its metadata unreadable
            found = None
        if found != wanted:
            out.append(Difference('package', name, wanted, found or 'not installed', FIX['package']))
    return out


def blas_differences(reference, environ=None):
    environ = os.environ if environ is None else environ
    wanted = reference.get('blas_kernel')
    found = environ.get('OPENBLAS_CORETYPE')
    if not wanted or found == wanted:
        return []
    import blas_kernel
    if found:
        why = 'set to %s' % found
    elif not blas_kernel.cpu_supports_pinned():
        why = 'not pinned: this processor (%s) lacks %s' % (platform.machine(),
                                                            ' and '.join(need.upper() for need in blas_kernel.NEEDS))
    else:
        why = 'not pinned'
    return [Difference('machine', 'OpenBLAS kernel (OPENBLAS_CORETYPE)', wanted, why, FIX['machine'])]


def _fix(spec):
    source = str(spec.get('source') or '')
    if source.startswith('apt '):
        return FIX['apt'] % source[len('apt '):]
    if source.startswith('kit '):
        return FIX['kit'] % source[len('kit '):]
    if source.startswith('package '):
        return FIX['package']
    return DOCKER[len('or '):]


def program_differences(reference, args, probe=None, environ=None):
    """[Difference] of the manifest's programs and files, each probed as tools/build_versions.py probes it: its version
    banner, or its SHA-256 where the manifest records one."""
    import build_versions
    probe = probe or build_versions.probe
    values = build_versions.program_values(args, environ)
    out = []
    for name, spec in reference['tools'].items():
        row = probe(name, values.get(name), spec)
        if spec.get('availability_only'):
            same, found = row.get('status') == 'available', row.get('detected')
        elif 'sha256' in spec:
            same = row.get('sha256') == spec['sha256']
            found = 'sha256 ' + row['sha256'] if row.get('sha256') else None
        else:
            same, found = row.get('detected') == spec['version'], row.get('detected')
        if not same:
            wanted = '%s (sha256 %s)' % (spec['version'], spec['sha256']) if 'sha256' in spec else spec['version']
            out.append(Difference('program', name, wanted, found or 'not found (%s)' % values.get(name), _fix(spec)))
    return out


def fingerprint_differences(reference, skip=(), runners=None):
    """[Difference] of the behaviour fingerprints, for every package of the manifest that has them and is not in SKIP
    (a package whose version already differs: the version is its difference)."""
    runners = FINGERPRINTS if runners is None else runners
    out = []
    for name, wanted in (reference.get('fingerprints') or {}).items():
        if name in skip or name not in runners:
            continue
        try:
            found = runners[name]()
        except Exception as error:  # noqa: BLE001 - an operation that does not run is a difference, named
            first = str(error).strip().splitlines()[0][:160] if str(error).strip() else ''
            out.append(Difference('fingerprint', name, 'the reference results',
                                  'does not run (%s: %s)' % (type(error).__name__, first), FIX['fingerprint'] % name))
            continue
        changed = sorted(op for op in set(wanted) | set(found) if wanted.get(op) != found.get(op))
        if changed:
            out.append(Difference('fingerprint', name, 'the reference results',
                                  'other results in %s' % ', '.join(changed), FIX['fingerprint'] % name))
    return out


def differences(args, reference=None, version=None, version_info=None, probe=None, runners=None, environ=None):
    """([Difference], {what: how many were checked}) of the toolchain in use against the manifest."""
    reference = load() if reference is None else reference
    found = python_differences(reference, version_info)
    packages = package_differences(reference, version)
    found += packages
    found += program_differences(reference, args, probe, environ)
    found += blas_differences(reference, environ)
    found += fingerprint_differences(reference, {row.name for row in packages}, runners)
    counts = {'python': 1, 'packages': len(reference['packages']), 'programs': len(reference['tools']),
              'blas_kernel': 1 if reference.get('blas_kernel') else 0,
              'fingerprints': sum(len(ops) for ops in (reference.get('fingerprints') or {}).values())}
    return found, counts


def record(found, counts, seconds, allowed=False):
    """The toolchain record of a build: build-state.json "toolchain"; the image's build.json and the build report
    take theirs from it."""
    return {'status': NOT_REFERENCE if found else 'reference', 'manifest': MANIFEST_NAME, 'checked': counts,
            'seconds': round(seconds, 3), 'allowed_by': OPTION if found and allowed else None,
            'differences': [{'kind': row.kind, 'name': row.name, 'reference': row.reference, 'found': row.found}
                            for row in found]}


def difference_lines(rows):
    return ['  - %s %s: %s; the reference is %s' % (row['kind'], row['name'], row['found'], row['reference'])
            for row in rows]


def block(found, seconds):
    """The one message of a toolchain stop: every difference, then each fix once."""
    out = [RULE, 'BUILD TOOLCHAIN DIFFERS FROM THE REFERENCE: the build stopped before it read the game data; nothing '
                 'was built (%d difference(s), checked in %.1f s against %s).' % (len(found), seconds, MANIFEST_NAME),
           'A build on another toolchain can make another game, or fail days later. Every difference:']
    out += difference_lines(record(found, {}, 0)['differences'])
    out += ['', 'To fix them:']
    fixes = []
    for row in found:
        text = '%s: %s' % (row.name, row.fix) if row.kind == 'program' else row.fix
        if text not in fixes:
            fixes.append(text)
    out += ['  - ' + text for text in fixes]
    out += ['Then run the same command again. A development build may go on with %s (a private-test waiver: the image '
            'then says "toolchain: not reference" and no release takes it). Help: %s' % (OPTION, GUIDE), RULE]
    return '\n'.join(out)


def check(args, log=print, **given):
    """The build's toolchain record; raises Stop with every difference unless ARGS.allow_toolchain_difference.
    GIVEN: the hooks of differences() (tests)."""
    began = time.monotonic()
    found, counts = differences(args, **given)
    seconds = time.monotonic() - began
    allowed = bool(getattr(args, 'allow_toolchain_difference', False))
    result = record(found, counts, seconds, allowed)
    if found and not allowed:
        args.toolchain_record = result          # the build report of the stopped build names the differences
        raise Stop(block(found, seconds), found)
    for line in report_lines(result):
        log(line)
    return result


def image_record(result):
    """{"toolchain": "reference" | "not reference", "toolchain_differences": [...]} for the image's build.json."""
    if not result:
        return None
    return {'toolchain': result['status'],
            'toolchain_differences': ['%s %s: %s (reference %s)' % (row['kind'], row['name'], row['found'],
                                                                    row['reference'])
                                      for row in result['differences']]}


def image_problems(build):
    """[problem] of an image's build.json for a release (tools/release_completeness.py): an image made on a toolchain
    that differs from the reference, or with no toolchain record (made before this check: unverified)."""
    status = (build or {}).get('toolchain')
    if status == 'reference':
        return []
    if status is None:
        return ['the image has no toolchain record (made before the toolchain check): unverified, rebuild it']
    rows = (build or {}).get('toolchain_differences') or []
    return ['the image was made on a toolchain that is %s (%s): %d difference(s)%s' % (
        status, OPTION, len(rows), ': ' + '; '.join(rows[:6]) if rows else '')]


def report_lines(result):
    """The lines of the build's start and its build report (tools/build_report.py)."""
    if not result:
        return ['Toolchain: not checked (no image build start)']
    checked = result.get('checked') or {}
    if result['status'] == 'reference':
        return ['Toolchain: the reference (%s): Python, %d packages, %d programs, the BLAS kernel and %d behaviour '
                'fingerprints match (%.1f s)' % (result['manifest'], checked.get('packages', 0),
                                                 checked.get('programs', 0), checked.get('fingerprints', 0),
                                                 result['seconds'])]
    return (['Toolchain: NOT REFERENCE (%s): %d difference(s); the image says "toolchain: not reference" and the '
             'release check refuses it' % (result.get('allowed_by') or 'stopped', len(result['differences']))]
            + difference_lines(result['differences']))


# ---------------------------------------------------------------- the early check: stages taken from other runs

def stored(context):
    """Phase stored: a stage this build takes from a run made on a toolchain that differs from the reference. Its
    output is another toolchain's, which a stage key does not always tell (a package build of the same version), so a
    build on the reference toolchain stops. A run made before this check has no record: named, not stopped."""
    own = getattr(context.args, 'toolchain_record', None) or {}
    if own.get('status') == NOT_REFERENCE:
        context.log('  this build itself is on a toolchain that is not the reference: stored stages are not checked')
        return []
    problems, unrecorded, by_run = [], [], {}
    for stage, folder in sorted(context.reused.items()):
        by_run.setdefault(Path(folder), []).append(stage)
    for folder, stages in sorted(by_run.items()):
        try:
            state = json.loads((folder / STATE_FILE).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            state = {}
        recorded = state.get('toolchain') if isinstance(state, dict) else None
        if not recorded:
            unrecorded.append(folder.name)
            continue
        if recorded.get('status') == NOT_REFERENCE:
            names = ['%s %s' % (row.get('kind'), row.get('name')) for row in recorded.get('differences') or ()]
            problems.append('%d stage(s) taken from %s (%s), a run made on a toolchain that is not the reference (%s): '
                            'build them again on this one (leave that run out of --reuse-from, or --rebuild-stage '
                            'each)' % (len(stages), folder.name, ', '.join(stages[:8]) + (' ...' if len(stages) > 8
                                                                                           else ''),
                                       ', '.join(names[:6]) or 'its differences'))
    if unrecorded:
        context.log('  stored stages from run(s) made before the toolchain check (no record; their package versions '
                    'are in their stage keys): %s' % ', '.join(unrecorded[:8]))
    return problems


# ---------------------------------------------------------------- command line

def _version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _measure(args):
    """This machine's values in the manifest's form (for a new manifest, measured in the builder Docker image)."""
    import build_versions
    reference = load()
    values = build_versions.program_values(args)
    tools = {}
    for name, spec in reference['tools'].items():
        row = build_versions.probe(name, values.get(name), spec)
        tools[name] = {'detected': row.get('detected'), 'sha256': row.get('sha256'), 'path': row.get('path')}
    fingerprints = {}
    for name, run in FINGERPRINTS.items():
        try:
            fingerprints[name] = run()
        except Exception as error:  # noqa: BLE001
            fingerprints[name] = 'does not run: %s: %s' % (type(error).__name__, error)
    return {'python': platform.python_version(), 'machine': platform.machine(),
            'packages': {name: _version(name) for name in reference['packages']}, 'tools': tools,
            'blas_kernel': os.environ.get('OPENBLAS_CORETYPE'), 'fingerprints': fingerprints}


def parser():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--tools-dir', type=Path, default=Path(__file__).resolve().parents[2] / 'amiwind-tools',
                   help='the builder\'s tools folder (default: ../amiwind-tools, as tools/build.py)')
    for name in ('--sdk', '--vasm', '--quake-tools', '--fallback-font'):
        p.add_argument(name, type=Path)
    p.add_argument('--qcc')
    p.add_argument('--xdftool', default='xdftool')
    p.add_argument('--rdbtool', default='rdbtool')
    p.add_argument('--ffmpeg', default='ffmpeg')
    p.add_argument('--json', action='store_true', help='print the record as JSON')
    p.add_argument('--measure', action='store_true', help='print this machine\'s values in the manifest\'s form')
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    import blas_kernel
    blas_kernel.pin()           # as tools/build.py does before NumPy loads
    if args.measure:
        print(json.dumps(_measure(args), indent=1, sort_keys=True))
        return 0
    began = time.monotonic()
    found, counts = differences(args)
    result = record(found, counts, time.monotonic() - began)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        print('\n'.join(report_lines(result)))
        print('checked in %.2f s (Python %s, %s)' % (result['seconds'], platform.python_version(), sys.executable))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
