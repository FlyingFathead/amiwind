#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The checks of a version's release documents, which a development snapshot's build gate defers to its kit.

A version commit (VERSION, the emulator presets, their release-file entries and the Toolkit's version line) is
followed by the version's documents: its release notes, the changelog, README, the roadmap, the releases index, the
MWScript tracker measured for that version and the progress pages. A handful of tests read exactly those documents.
config/release-document-checks.json lists them by test id, each with the documents it reads. The list was measured,
never guessed: the whole suite ran on a version commit without its documents and on the same line with them, and the
list holds exactly the tests that failed on the first and passed on the second.

What the list is for: a development snapshot (VERSION X.Y.Z-devN) may be built before its documents are written. Its
build gate runs the suite without the listed tests (tools/run_tests.py --defer-release-documents), naming each one as
deferred to the kit, and its kit is made only after the listed tests pass on the kit's own head
(tools/run_tests.py --only-release-documents). A release candidate or a final has no such deferral: the runner reads
VERSION itself and refuses it, whatever the caller asks.

What keeps the deferral from hiding anything else: beside the suite, the deferred tests run on the tree itself and,
each one that does not pass there, on a copy of the tree whose VERSION and Toolkit version line are set back to the
previous version (the newest earlier version with its emulator preset in the tree); every one must pass at one of the
two. So the documents may differ from a passing state only by the version text the new version's documents bring; a
page that is stale for its data, an invalid tracker file or a broken link fails the build gate as before.

The list cannot rot: `check` refuses a list whose schema is wrong, a listed test the suite no longer has, and, with
--prove, a listed test that does not fail on a no-documents fixture of this tree (a version commit to the next
development snapshot, without its documents), because such a test does not check the documents.

Commands:
  check [--prove] [--jobs N]   the schema, every listed test in the suite, (--prove) every listed test fails without
                               the documents (N workers for the proof; default: the suite runner's own)
  deferred-check [--jobs N]    what a deferral runs beside the suite: every listed test passes on this tree or, with
                               the version text set back, at the previous version (exit 1 when one passes at neither)
  list                         the listed test ids, one per line
  fixture DEST [--version V]   write the no-documents fixture of this tree to DEST (a version commit to V, by default
                               the next development snapshot) and print its VERSION

Standard library only, with the builder's own helpers beside it (build_jobs.py for --jobs, build_scratch.py for the
fixture's scratch folder: never the system temp directory); the suite runner imports it for its deferral.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
LIST_PATH = Path('config') / 'release-document-checks.json'
SCHEMA = 1
DEVELOPMENT = re.compile(r'^(\d+)\.(\d+)\.(\d+)-dev(\d+)$')
RELEASE = re.compile(r'^(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?$')
TEST_ID = re.compile(r'^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*){2,}$')
DOCUMENT = re.compile(r'^(?!/)(?!.*(?:^|/)\.\.(?:/|$))[\w.{}/-]+$')
# The fixture leaves out what is never source: version control, caches and the build outputs the repository ignores.
SKIP_ANYWHERE = frozenset(('.git', '__pycache__', '.pytest_cache'))
SKIP_TOP = frozenset(('build', 'dist', 'out', 'toolchains', 'sdk', '.bug_register', '.venv'))
SKIP_PATHS = frozenset(('engine/aga/build', 'engine/aga/obj', 'engine/aga/obj-nofpu'))
PRESETS = Path('resources') / 'emulators'
TOOLKIT_VERSION = Path('amiwind-toolkit') / 'aw-version.js'
RELEASE_FILES = Path('tools') / 'release-files.json'


class Refused(Exception):
    """A deferral or a list the rules do not allow; the message says why."""


# ------------------------------------------------------------------ the version
def read_version(root=ROOT):
    """VERSION of ROOT, stripped; Refused when it cannot be read."""
    try:
        return (Path(root) / 'VERSION').read_text(encoding='utf-8').strip()
    except OSError as exc:
        raise Refused('VERSION could not be read: %s' % exc) from None


def is_development_snapshot(version):
    """True only for X.Y.Z-devN: a release candidate (-rcN), a final or anything else is not."""
    return bool(DEVELOPMENT.match(str(version)))


def next_development_version(version):
    """The version a next version commit would carry: X.Y.Z-dev(N+1) after a snapshot, X.Y.(Z+1)-dev1 after a release
    candidate or a final."""
    found = DEVELOPMENT.match(version)
    if found:
        major, minor, patch, dev = (int(x) for x in found.groups())
        return '%d.%d.%d-dev%d' % (major, minor, patch, dev + 1)
    found = RELEASE.match(version)
    if found:
        major, minor, patch = (int(x) for x in found.groups()[:3])
        return '%d.%d.%d-dev1' % (major, minor, patch + 1)
    raise Refused('VERSION %r is not a version of the form X.Y.Z, X.Y.Z-rcN or X.Y.Z-devN' % (version,))


def deferral_refusal(version):
    """None when a build gate may defer the listed checks at VERSION, else the reason it may not."""
    if is_development_snapshot(version):
        return None
    return ('VERSION %s is not a development snapshot (X.Y.Z-devN): a release candidate or a final runs every '
            'release document check in its gate; nothing is deferred' % (version or '(empty)'))


def version_key(version):
    """A sortable key of a version (a snapshot before its candidates before its final), or None."""
    found = DEVELOPMENT.match(version)
    if found:
        major, minor, patch, dev = (int(x) for x in found.groups())
        return (major, minor, patch, 0, dev)
    found = RELEASE.match(version)
    if found:
        major, minor, patch = (int(x) for x in found.groups()[:3])
        candidate = found.group(4)
        return (major, minor, patch, 1, int(candidate)) if candidate else (major, minor, patch, 2, 0)
    return None


def previous_version(root=ROOT):
    """The version before ROOT's VERSION: the newest earlier version that has its emulator preset in the tree (every
    version commit adds one). Refused when there is none."""
    root = Path(root)
    current = read_version(root)
    key = version_key(current)
    if key is None:
        raise Refused('VERSION %r is not a version of the form X.Y.Z, X.Y.Z-rcN or X.Y.Z-devN' % (current,))
    found = []
    for preset in (root / PRESETS).glob('AmiWind-v*-FS-UAE.fs-uae'):
        version = preset.name[len('AmiWind-v'):-len('-FS-UAE.fs-uae')]
        other = version_key(version)
        if other is not None and other < key:
            found.append((other, version))
    if not found:
        raise Refused('no version before %s has its emulator preset in %s: the deferred checks have no previous '
                      "version's documents to be checked against" % (current, PRESETS.as_posix()))
    return max(found)[1]


# --------------------------------------------------------------------- the list
def validate(data):
    """The problems of the list DATA against its schema ([] when it is valid)."""
    if not isinstance(data, dict):
        return ['the list is not a JSON object']
    problems = []
    if data.get('schema') != SCHEMA:
        problems.append('schema must be %d, not %r' % (SCHEMA, data.get('schema')))
    for key in ('title', 'about'):
        if not isinstance(data.get(key), str) or not data.get(key).strip():
            problems.append('%s must be a non-empty text' % key)
    measured = data.get('measured')
    if not isinstance(measured, dict):
        problems.append('measured must be an object (how the list was found)')
    else:
        for key in ('without_documents', 'with_documents', 'how', 'date'):
            if not isinstance(measured.get(key), str) or not measured.get(key).strip():
                problems.append('measured.%s must be a non-empty text' % key)
        extra = set(measured) - {'without_documents', 'with_documents', 'how', 'date'}
        if extra:
            problems.append('measured: unknown keys %s' % ', '.join(sorted(extra)))
    known = set(data) - {'schema', 'title', 'about', 'measured', 'checks'}
    if known:
        problems.append('unknown keys: %s' % ', '.join(sorted(known)))
    checks = data.get('checks')
    if not isinstance(checks, list) or not checks:
        problems.append('checks must be a non-empty list')
        return problems
    seen = []
    for number, row in enumerate(checks, 1):
        where = 'checks[%d]' % number
        if not isinstance(row, dict):
            problems.append('%s is not an object' % where)
            continue
        extra = set(row) - {'test', 'documents', 'reads'}
        if extra:
            problems.append('%s: unknown keys %s' % (where, ', '.join(sorted(extra))))
        test = row.get('test')
        if not isinstance(test, str) or not TEST_ID.match(test):
            problems.append('%s: test must be a test id module.Class.method, not %r' % (where, test))
            continue
        where = '%s (%s)' % (where, test)
        if test in seen:
            problems.append('%s: listed twice' % where)
        seen.append(test)
        documents = row.get('documents')
        if not isinstance(documents, list) or not documents:
            problems.append('%s: documents must be a non-empty list of repository paths' % where)
        else:
            for doc in documents:
                if not isinstance(doc, str) or not DOCUMENT.match(doc):
                    problems.append('%s: %r is not a repository path (relative, no ..)' % (where, doc))
            if len(set(map(str, documents))) != len(documents):
                problems.append('%s: a document is named twice' % where)
        if not isinstance(row.get('reads'), str) or not row.get('reads').strip():
            problems.append('%s: reads must say in one line what the test checks in those documents' % where)
    if seen != sorted(seen):
        problems.append('checks must be sorted by test id')
    return problems


def load(root=ROOT):
    """The validated list of ROOT; Refused with every problem when it is missing or invalid."""
    path = Path(root) / LIST_PATH
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise Refused('%s could not be read: %s' % (LIST_PATH.as_posix(), exc)) from None
    problems = validate(data)
    if problems:
        raise Refused('%s is not valid: %s' % (LIST_PATH.as_posix(), '; '.join(problems)))
    return data


def listed(data):
    """The listed test ids, in list order."""
    return [row['test'] for row in data['checks']]


def documents_of(data):
    """{test id: [documents]}."""
    return {row['test']: list(row['documents']) for row in data['checks']}


def module_of(test_id):
    """The module of a test id module.Class.method (a package module keeps its dots)."""
    return test_id.rsplit('.', 2)[0]


# ------------------------------------------------------------- the deferral plan
def plan(mode, modules, data, version):
    """What a suite run in MODE ('defer' or 'only') runs of the discovered MODULES ({module: [test ids]}).

    Returns (run_only, record). run_only maps a module to the test ids of it to run; a module not in run_only runs
    whole, and a module mapped to [] does not run. Refused for a listed test the suite does not have (in either mode)
    and, in 'defer' mode, for a VERSION that is not a development snapshot."""
    if mode not in ('defer', 'only'):
        raise Refused('unknown release document mode %r' % (mode,))
    if mode == 'defer':
        reason = deferral_refusal(version)
        if reason:
            raise Refused(reason)
    ids = listed(data)
    present = {test for tests in modules.values() for test in tests}
    missing = [test for test in ids if test not in present]
    if missing:
        raise Refused('%s names tests the suite does not have (renamed or removed: update the list with the '
                      'experiment that found them): %s' % (LIST_PATH.as_posix(), ', '.join(missing)))
    wanted = set(ids)
    documents = documents_of(data)
    run_only = {}
    for module, tests in modules.items():
        hit = [test for test in tests if test in wanted]
        if mode == 'defer':
            if hit:
                run_only[module] = [test for test in tests if test not in wanted]
        else:
            run_only[module] = hit
    rows = [dict(test=test, documents=documents[test]) for test in sorted(ids)]
    record = dict(mode=mode, version=version, list=LIST_PATH.as_posix(), checks=len(ids))
    record['deferred' if mode == 'defer' else 'listed'] = rows
    return run_only, record


# --------------------------------------------------------- the no-documents fixture
def _source_files(root):
    root = Path(root)
    for folder, dirs, files in os.walk(root):
        rel = Path(folder).relative_to(root)
        keep = []
        for name in sorted(dirs):
            path = (rel / name).as_posix()
            if name in SKIP_ANYWHERE or (rel == Path('.') and name in SKIP_TOP) or path in SKIP_PATHS:
                continue
            keep.append(name)
        dirs[:] = keep
        for name in sorted(files):
            if name.endswith(('.pyc', '.pyo')):
                continue
            yield rel / name


def _copy(source, target):
    """A copy, never a link: a test that writes into its fixture never reaches the source tree."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _write_new(path, text):
    """Write TEXT to PATH as a new file (written beside it, then moved over it)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.new-%d' % os.getpid())
    temporary.write_text(text, encoding='utf-8', newline='')
    os.replace(temporary, path)


def make_fixture(root, dest, version=None, presets=True):
    """DEST as a version commit of ROOT's tree to VERSION (default: the next development snapshot) without its
    documents, as a development snapshot's version commit is made: VERSION, the Toolkit's version line, the two
    emulator presets of the new version (copies of the current ones with the version replaced) and their release-file
    entries right after the current ones. Without PRESETS only VERSION and the Toolkit's version line change (the
    previous-version fixture: that version's presets are already in the tree). Every file is a copy (about the size
    of the source tree, without version control and build outputs), so ROOT is never touched. Returns the fixture's
    VERSION."""
    root, dest = Path(root), Path(dest)
    old = read_version(root)
    new = version or next_development_version(old)
    if new == old:
        raise Refused('the fixture needs a VERSION other than %s' % old)
    for rel in _source_files(root):
        _copy(root / rel, dest / rel)
    raw = (root / 'VERSION').read_text(encoding='utf-8')
    _write_new(dest / 'VERSION', raw.replace(old, new, 1) if old in raw else new + '\n')
    toolkit = root / TOOLKIT_VERSION
    if toolkit.is_file():
        _write_new(dest / TOOLKIT_VERSION, toolkit.read_text(encoding='utf-8').replace("'%s'" % old, "'%s'" % new))
    added = {}
    preset_dir = root / PRESETS
    if presets and preset_dir.is_dir():
        for preset in sorted(preset_dir.glob('AmiWind-v%s-*' % old)):
            name = preset.name.replace('AmiWind-v%s-' % old, 'AmiWind-v%s-' % new, 1)
            _write_new(dest / PRESETS / name, preset.read_text(encoding='utf-8').replace(old, new))
            added[(PRESETS / preset.name).as_posix()] = (PRESETS / name).as_posix()
    release_files = root / RELEASE_FILES
    if added and release_files.is_file():
        lines = release_files.read_text(encoding='utf-8').split('\n')
        out = []
        for line in lines:
            out.append(line)
            entry = line.strip().rstrip(',')
            if entry.startswith('"') and entry.endswith('"') and entry[1:-1] in added:
                out.append(line.replace(entry[1:-1], added[entry[1:-1]]))
        _write_new(dest / RELEASE_FILES, '\n'.join(out))
    return new


_RANK = {'error': 4, 'failed': 4, 'unexpected_success': 4, 'skipped': 2, 'expected_failure': 1, 'passed': 0}


def statuses(results):
    """{test id: status} of a runner report's result rows: a failed subtest row ("id (params)") counts for its test,
    and a test's worst row wins (a failure or error over a skip over a pass)."""
    out = {}
    for row in results:
        test = row['test'].split(' ', 1)[0]
        status = row['status']
        if test not in out or _RANK.get(status, 3) > _RANK.get(out[test], 3):
            out[test] = status
    return out


def _scratch(prefix):
    """A fresh scratch folder of the builder's own (tools/build_scratch.py: AMIWIND_SCRATCH, else out/scratch in this
    checkout, never the system temp directory), removed when the block ends."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import build_scratch
    finally:
        sys.path.pop(0)
    return build_scratch.scratch_dir(prefix=prefix, keep_on_failure=False)


def run_listed(tree, jobs=None, timeout=1800):
    """Run the listed tests of TREE through TREE's own runner (--only-release-documents, JOBS workers; None: the
    runner's default), in a process of its own. Returns {test: status}; a listed test that did not run is 'not run'.
    Refused when the runner wrote no report."""
    tree = Path(tree)
    data = load(tree)
    with _scratch('release-docs-report-') as scratch:
        report_path = Path(scratch) / 'report.json'
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(str(tree / n) for n in ('src', 'tools', 'tests')),
                   PYTHONDONTWRITEBYTECODE='1')
        command = [sys.executable, '-B', str(tree / 'tools' / 'run_tests.py'), '-s', str(tree / 'tests'),
                   '--only-release-documents', '--json', str(report_path)]
        if jobs is not None:
            command += ['--jobs', str(jobs)]
        result = subprocess.run(command, cwd=tree, env=env, capture_output=True, text=True, timeout=timeout)
        if not report_path.is_file():
            raise Refused('the listed tests did not run at VERSION %s (exit %d): %s'
                          % (read_version(tree), result.returncode, (result.stdout + result.stderr)[-2000:]))
        report = json.loads(report_path.read_text(encoding='utf-8'))
    found = statuses(report.get('results', []))
    return {test: found.get(test, 'not run') for test in listed(data)}


def run_listed_on_fixture(root, version, presets, jobs=None, timeout=1800):
    """run_listed on a fixture of ROOT's tree at VERSION (make_fixture with PRESETS), made in a scratch folder."""
    with _scratch('release-docs-fixture-') as scratch:
        fixture = Path(scratch) / 'tree'
        make_fixture(root, fixture, version, presets=presets)
        return run_listed(fixture, jobs, timeout)


def prove(root=ROOT, jobs=None, timeout=1800):
    """Run the listed tests on a no-documents fixture of ROOT: the next development snapshot's version commit without
    its documents. Returns (fixture version, {test: status}, the tests that did not fail there). A listed test that
    passes, skips or does not run without the documents is not a documents check."""
    version = next_development_version(read_version(root))
    status = run_listed_on_fixture(root, version, True, jobs, timeout)
    return version, status, [test for test, state in status.items() if state not in ('failed', 'error')]


def deferred_check(root=ROOT, jobs=None, timeout=1800):
    """What makes a deferral safe. The deferred checks run beside the suite: first on ROOT itself, then each one that
    does not pass there on a fixture of ROOT whose VERSION is the previous version (previous_version; only VERSION and
    the Toolkit's version line change). Every check must pass at one of the two. A check that passes only at the
    previous version differs from a passing state by the version text alone, which the new version's documents bring;
    a page that is stale for its data, an invalid tracker file or a broken link passes at neither and fails the gate.

    Returns {version, passed (at ROOT), previous_version, passed_at_previous (the ones that wait for the documents),
    not_passed: [{test, status, previous_status}]} and 'error' when a run could not be made (its checks are then not
    passed)."""
    root = Path(root)
    tests = listed(load(root))
    record = dict(version=read_version(root), passed=[], previous_version=None, passed_at_previous=[], not_passed=[])
    try:
        now = run_listed(root, jobs, timeout)
    except (Refused, OSError, subprocess.SubprocessError) as exc:
        now, record['error'] = {test: 'not run' for test in tests}, str(exc)
    record['passed'] = [test for test in tests if now[test] == 'passed']
    pending = [test for test in tests if now[test] != 'passed']
    before = {}
    if pending and 'error' not in record:
        try:
            record['previous_version'] = previous_version(root)
            before = run_listed_on_fixture(root, record['previous_version'], False, jobs, timeout)
        except (Refused, OSError, subprocess.SubprocessError) as exc:
            record['error'] = str(exc)
    record['passed_at_previous'] = [test for test in pending if before.get(test) == 'passed']
    record['not_passed'] = [dict(test=test, status=now[test], previous_status=before.get(test, 'not run'))
                            for test in pending if before.get(test) != 'passed']
    return record


# ------------------------------------------------------------------- the checks
_DISCOVER = ('import json, sys; sys.path.insert(0, sys.argv[1]); import run_tests; '
             'print(json.dumps(run_tests.discover_named_modules(sys.argv[2], json.loads(sys.argv[3]))[0]))')


def missing_tests(root=ROOT, data=None, timeout=600):
    """The listed tests that the suite of ROOT does not have. The listed modules are discovered by ROOT's own runner,
    as a suite run finds them, in a process of its own (the test modules never enter the caller's process)."""
    root = Path(root)
    data = data or load(root)
    names = sorted({module_of(test) for test in listed(data)})
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(str(root / n) for n in ('src', 'tools', 'tests')),
               PYTHONDONTWRITEBYTECODE='1')
    result = subprocess.run([sys.executable, '-B', '-c', _DISCOVER, str(root / 'tools'), str(root / 'tests'),
                             json.dumps(names)], cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise Refused('the listed test modules could not be discovered: %s' % (result.stdout + result.stderr)[-2000:])
    modules = json.loads(result.stdout.strip().splitlines()[-1])
    present = {test for tests in modules.values() for test in tests}
    return [test for test in listed(data) if test not in present]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check', help='the schema, every listed test in the suite, (--prove) every listed test '
                                         'fails without the documents')
    check.add_argument('--prove', action='store_true')
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from build_jobs import add_jobs
    finally:
        sys.path.pop(0)
    add_jobs(check)
    deferred = sub.add_parser('deferred-check', help='the check a deferral runs beside the suite: every listed test '
                                                     'passes on this tree or at the previous version')
    add_jobs(deferred)
    sub.add_parser('list', help='print the listed test ids')
    fixture = sub.add_parser('fixture', help='write the no-documents fixture of this tree')
    fixture.add_argument('dest', type=Path)
    fixture.add_argument('--version')
    args = parser.parse_args(argv)
    try:
        if args.command == 'list':
            for test in listed(load()):
                print(test)
            return 0
        if args.command == 'deferred-check':
            record = deferred_check(ROOT, args.jobs)
            print('VERSION %s: %d pass on this tree, %d pass at the previous version %s, %d pass at neither'
                  % (record['version'], len(record['passed']), len(record['passed_at_previous']),
                     record['previous_version'] or '(not needed)', len(record['not_passed'])))
            if record.get('error'):
                print('NOT RUN %s' % record['error'])
            for row in record['not_passed']:
                print('NOT PASSED %s | on this tree: %s; at the previous version: %s'
                      % (row['test'], row['status'], row['previous_status']))
            return 1 if record['not_passed'] else 0
        if args.command == 'fixture':
            print(make_fixture(ROOT, args.dest, args.version))
            return 0
        data = load()
        print('release document checks: %d listed in %s (schema %d)' % (len(data['checks']), LIST_PATH.as_posix(),
                                                                         SCHEMA), flush=True)
        missing = missing_tests(ROOT, data)
        for test in missing:
            print('MISSING %s' % test)
        if missing:
            print('FAILED: %d listed tests are not in the suite' % len(missing))
            return 1
        print('every listed test is in the suite', flush=True)
        if args.prove:
            version, status, passing = prove(ROOT, args.jobs)
            for test in listed(data):
                print('%-9s %s' % (status.get(test, 'not run'), test))
            if passing:
                print('FAILED: %d listed tests do not fail on the no-documents fixture (VERSION %s): they are not '
                      'documents checks' % (len(passing), version))
                return 1
            print('every listed test fails on the no-documents fixture (VERSION %s)' % version)
        return 0
    except Refused as exc:
        print('refused: %s' % exc, file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
