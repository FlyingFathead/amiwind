#!/usr/bin/env python3
"""Run the unittest suite in parallel worker processes, one test module per process.

Discovery is exactly ``python -m unittest discover -s tests -p 'test*.py'``:
the same loader, start directory and pattern, and the same import path
(current directory, then the start directory). Each discovered module then
runs in a fresh interpreter of its own and never shares a process with
another module. The worker reloads the module the way discovery did and
refuses to run if it finds a different set of test IDs.

Longest modules start first, using recorded per-module seconds (the timings
file next to the tests, or --timings) and test counts for modules without a
record. A module whose recorded time exceeds --split-above and that has no
module- or class-level fixtures is split into shards of its own tests, each
shard again in a fresh process, so one long module does not set the wall time.

--shard I/N runs one suite shard of N for parallel CI jobs: whole modules,
spread over the shards by the same estimates, longest first to the lightest
shard. The split is a pure function of the commit, so the N jobs of one CI run
agree on it, and every discovered module lands in exactly one shard (checked
before anything runs).

One merged report follows: tests run, failures, errors, skips (with names and
reasons) and per-module timings. The exit status is nonzero on any failure,
error, unexpected success, crashed or timed-out module, discovery mismatch, or
(with --skip-allowlist) any skip not listed with its exact reason.

The checks of a version's release documents (config/release-document-checks.json,
tools/release_document_checks.py) have two modes. --defer-release-documents runs
the suite without exactly the listed tests and names each one as deferred to the
kit; it is refused (exit status 2) unless this tree's VERSION is a development
snapshot (X.Y.Z-devN): a release candidate or a final runs all of them, whatever
the caller asks. Beside the suite it runs the listed tests on this tree and each
one that does not pass there on a copy whose VERSION (and the Toolkit's version
line) is set back to the previous version, and fails unless every one passes at
one of the two: so only the version text the new version's documents bring is
deferred, never a page that is stale for its data, an invalid tracker file or a
broken link. --only-release-documents runs
only the listed tests and fails when any of them fails, is skipped or does not
run: the check a development snapshot's kit passes before it is made. Either mode
is refused when the list names a test the suite does not have, and neither runs
on one suite shard.
"""
import argparse
import collections
import concurrent.futures
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

DEFAULT_PATTERN = 'test*.py'
TIMINGS_NAME = 'module-timings.json'
FAILING = ('failed', 'error', 'unexpected_success')
HERE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------- discovery
def mirror_unittest_path(start_dir):
    """Import path of ``python -m unittest discover -s START`` in this process.

    ``-m`` puts the current directory first where a script would put its own
    folder; discovery then inserts the top-level directory in front.
    """
    cwd = os.getcwd()
    if sys.path and sys.path[0] in ('', HERE):
        sys.path[0] = cwd
    elif cwd not in sys.path:
        sys.path.insert(0, cwd)
    top = os.path.abspath(start_dir)
    if top not in sys.path:
        sys.path.insert(0, top)
    return top


class _ModuleTaggingLoader(unittest.TestLoader):
    """The stock loader, remembering which module produced each suite."""

    def loadTestsFromModule(self, module, *args, **kwargs):
        suite = super().loadTestsFromModule(module, *args, **kwargs)
        suite._run_tests_module = module
        return suite


def iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_tests(item)
        else:
            yield item


def _has_fixtures(module, tests):
    """Module or class fixtures would run once per shard: never split those."""
    if module is None or hasattr(module, 'setUpModule') or hasattr(module, 'tearDownModule'):
        return True
    base = unittest.TestCase
    return any(getattr(type(test), name).__func__ is not getattr(base, name).__func__
               for test in tests for name in ('setUpClass', 'tearDownClass'))


def discover_modules(start_dir='tests', pattern=DEFAULT_PATTERN):
    """Return ({module: [test ids]}, {modules that may be split}) in discovery order."""
    mirror_unittest_path(start_dir)
    top = _ModuleTaggingLoader().discover(start_dir, pattern=pattern)
    modules, splittable = collections.OrderedDict(), set()
    for suite in top:
        tests = list(iter_tests(suite))
        module = getattr(suite, '_run_tests_module', None)
        if module is not None:
            name = module.__name__
        elif len(tests) == 1 and type(tests[0]).__module__ == 'unittest.loader':
            # Import failures and module-level SkipTest become one synthetic
            # test (unittest.loader._FailedTest / ModuleSkipped) named after the module.
            name = tests[0]._testMethodName
        else:
            raise RuntimeError('cannot attribute a discovered suite to a module: %r' % tests)
        if name in modules:
            raise RuntimeError('module discovered twice: ' + name)
        modules[name] = [test.id() for test in tests]
        if not _has_fixtures(module, tests):
            splittable.add(name)
    return modules, splittable


def discover(start_dir='tests', pattern=DEFAULT_PATTERN):
    """Return {module name: [test ids]} in discovery order."""
    return discover_modules(start_dir, pattern)[0]


def discover_named_modules(start_dir, names, pattern=DEFAULT_PATTERN):
    """Discover only the modules NAMES, as the full discovery would find them: ({module: [test ids]}, splittable).

    Each module is found by discovery with its own file name, as the suite's PATTERN lists it in START_DIR, as the
    pattern (a file the suite's PATTERN does not match is not part of the suite and is not found); only those files
    are imported. A name that is not found is missing from the result."""
    wanted = set(names)
    stems = {name.rsplit('.', 1)[-1] for name in names}
    modules, splittable = collections.OrderedDict(), set()
    for path in sorted(Path(start_dir).glob(pattern)):
        if not path.is_file() or path.stem not in stems:
            continue
        found, split = discover_modules(start_dir, path.name)
        for name in [name for name in found if name in wanted]:
            modules[name] = found[name]
            if name in split:
                splittable.add(name)
    return collections.OrderedDict((name, modules[name]) for name in names if name in modules), splittable


# ------------------------------------------------- release document checks
RELEASE_DOCUMENT_MODES = ('defer', 'only')


def _release_documents():
    """tools/release_document_checks.py of this runner's own tree (standard library only)."""
    sys.path.insert(0, HERE)
    try:
        import release_document_checks
    finally:
        sys.path.pop(0)
    return release_document_checks


def release_document_plan(mode, modules, root=None):
    """(run_only, record) of a run in MODE ('defer' or 'only') over the discovered MODULES.

    The list and VERSION are read from ROOT, by default this runner's own tree, never from the caller: a 'defer' run
    is refused (release_document_checks.Refused) unless VERSION is a development snapshot, and either mode is refused
    when the list names a test that MODULES do not have. run_only maps a module to the ids to run of it (a module not
    in it runs whole); plan_tasks takes it as is. Callers that plan their own tasks from discover_modules use this
    function exactly as run() does."""
    checks = _release_documents()
    root = Path(root) if root is not None else Path(HERE).parent
    data = checks.load(root)
    return checks.plan(mode, modules, data, checks.read_version(root))


def serial_discovery_ids(start_dir='tests', pattern=DEFAULT_PATTERN):
    """Sorted test IDs exactly as the stock serial loader sees them."""
    mirror_unittest_path(start_dir)
    suite = unittest.TestLoader().discover(start_dir, pattern=pattern)
    return sorted(test.id() for test in iter_tests(suite))


# -------------------------------------------------------------------- worker
class _EventResult(unittest.TextTestResult):
    """Text result that also appends one JSON line per event (crash safe)."""

    def __init__(self, stream, descriptions, verbosity, events=None, **kwargs):
        super().__init__(stream, descriptions, verbosity, **kwargs)
        self._events = events
        self._started = {}

    def _emit(self, **row):
        self._events.write(json.dumps(row) + '\n')
        self._events.flush()

    def _result(self, test, status, detail=None):
        row = dict(event='result', id=test.id(), status=status)
        began = self._started.get(test.id())
        if began is not None:
            row['seconds'] = round(time.monotonic() - began, 4)
        if detail is not None:
            row['detail'] = detail
        self._emit(**row)

    def startTest(self, test):
        super().startTest(test)
        self._started[test.id()] = time.monotonic()
        self._emit(event='start', id=test.id())

    def addSuccess(self, test):
        super().addSuccess(test)
        self._result(test, 'passed')

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._result(test, 'failed', self.failures[-1][1])

    def addError(self, test, err):
        super().addError(test, err)
        self._result(test, 'error', self.errors[-1][1])

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._result(test, 'skipped', str(reason))

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._result(test, 'expected_failure')

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._result(test, 'unexpected_success')

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            failed = issubclass(err[0], test.failureException)
            self._result(subtest, 'failed' if failed else 'error',
                         (self.failures if failed else self.errors)[-1][1])


def _keep(suite, wanted, suite_class):
    """Copy of the suite structure (classes intact) holding only wanted tests."""
    kept = suite_class()
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            child = _keep(item, wanted, suite_class)
            if child.countTestCases():
                kept.addTest(child)
        elif item.id() in wanted:
            kept.addTest(item)
    return kept


def _install_env_guard():
    """The suite-wide AMIWIND_* leak guard (tests/env_guard.py) in this worker; one-process discovery gets it from
    tests/test_env_guard.py (TEST-ENV-LEAK-HULL-33)."""
    try:
        import env_guard
    except ImportError:
        return False
    return env_guard.install()


def worker(module, start_dir, pattern, events_path, plan_path):
    """Load one module as discovery does, check its IDs, run (a shard of) it."""
    mirror_unittest_path(start_dir)
    _install_env_guard()
    plan = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    loader = unittest.TestLoader()
    with open(events_path, 'w', encoding='utf-8', newline='\n') as events:
        def emit(**row):
            events.write(json.dumps(row) + '\n')
            events.flush()
        try:
            __import__(module)
            suite = loader.loadTestsFromModule(sys.modules[module], pattern=pattern)
        except unittest.SkipTest as exc:
            suite = unittest.loader._make_skipped_test(module, exc, loader.suiteClass)
        except:  # noqa: E722 - the same bare handler discovery uses for import failures
            suite, message = unittest.loader._make_failed_import_test(module, loader.suiteClass)
            sys.stderr.write(message + '\n')
        ids = sorted(test.id() for test in iter_tests(suite))
        if ids != sorted(plan['module_ids']):
            emit(event='mismatch', loaded=ids, expected=sorted(plan['module_ids']))
            return 3
        if plan['run_ids'] is not None:
            suite = _keep(suite, set(plan['run_ids']), loader.suiteClass)
        emit(event='loaded', count=suite.countTestCases())
        runner = unittest.TextTestRunner(stream=sys.stderr, verbosity=2,
                                         resultclass=lambda *a, **k: _EventResult(*a, events=events, **k))
        result = runner.run(suite)
        emit(event='done', tests_run=result.testsRun)
    return 0


# ---------------------------------------------------------------- scheduling
def load_timings(path):
    if not path:
        return {}
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise ValueError('unreadable timings file %s: %s' % (path, exc)) from None
    modules = data.get('modules', data) if isinstance(data, dict) else {}
    return {str(k): float(v) for k, v in modules.items() if isinstance(v, (int, float))}


def estimates(modules, timings):
    """{module: estimated seconds}: the recorded time, else its test count at the mean recorded rate."""
    known = [(timings[m], len(ids)) for m, ids in modules.items() if m in timings and ids]
    rate = (sum(s for s, _ in known) / max(1, sum(n for _, n in known))) if known else 0.1
    return {module: timings.get(module, len(ids) * rate) for module, ids in modules.items()}


def parse_shard(text):
    """'I/N' (1-based, 1 <= I <= N) -> (I, N)."""
    index, slash, count = str(text).partition('/')
    if not (slash and index.isdigit() and count.isdigit()) or not 1 <= int(index) <= int(count):
        raise ValueError('a shard is I/N with 1 <= I <= N, e.g. 2/6: %r' % (text,))
    return int(index), int(count)


def shard_modules(modules, timings, count):
    """Split the discovered modules into ``count`` disjoint shards of near-equal estimated time.

    Whole modules only (a module never spans two shards, so its fixtures and its
    discovery check stay as they are). Longest first, each module to the shard
    with the least estimated time so far (ties: the lowest shard). The result
    depends only on the module names, their test counts and the timings file,
    all part of the commit, so every shard of one run computes the same split.
    Returns ``count`` lists of module names, each in discovery order.
    """
    if count < 1:
        raise ValueError('the shard count must be at least 1')
    estimate = estimates(modules, timings)
    load, members = [0.0] * count, [set() for _ in range(count)]
    for module in sorted(modules, key=lambda m: (-estimate[m], m)):
        target = min(range(count), key=lambda i: (load[i], i))
        load[target] += estimate[module]
        members[target].add(module)
    shards = [[m for m in modules if m in chosen] for chosen in members]
    check_shards(modules, shards)
    return shards


def check_shards(modules, shards):
    """Every discovered module in exactly one shard, and nothing else; RuntimeError otherwise."""
    seen = collections.Counter(m for shard in shards for m in shard)
    twice = sorted(m for m, n in seen.items() if n > 1)
    missing = sorted(set(modules) - set(seen))
    unknown = sorted(set(seen) - set(modules))
    if twice or missing or unknown:
        raise RuntimeError('shards do not cover the suite exactly once: in two shards %s; in none %s; '
                           'not discovered %s' % (twice, missing, unknown))


def plan_tasks(modules, splittable, timings, jobs, split_above, part_seconds=0, run_only=None):
    """Longest-first list of (module, shard, shards, ids or None, estimate).

    Modules without a record are estimated from their test count at the mean
    recorded rate. Only recorded, fixture-free modules longer than split_above
    seconds are split, into at most ``jobs`` shards of round-robin test IDs.
    ``part_seconds`` (0: off) is a ceiling for the estimate of one part: such a
    module gets as many parts as that needs, more than ``jobs`` when it must
    (the extra parts queue), so that a slow machine keeps every part well under
    the per-module time limit.
    ``run_only`` ({module: [ids]}, from release_document_plan) runs only those
    ids of a module (always as an explicit subset, the worker still checks the
    whole module's IDs) and no task at all for a module mapped to [].
    """
    estimate_of = estimates(modules, timings)
    run_only = run_only or {}
    tasks = []
    for module, ids in modules.items():
        if not ids:
            continue  # Nothing to run; a load failure is itself a (synthetic) test.
        chosen = run_only.get(module)
        if chosen is not None and not chosen:
            continue  # Every test of this module is left out of this run.
        estimate = estimate_of[module]
        if chosen is not None:
            estimate = estimate * len(chosen) / len(ids)
        count = len(ids) if chosen is None else len(chosen)
        shards = 1
        if split_above and module in timings and module in splittable:
            shards = max(1, min(count, jobs, math.ceil(estimate / split_above)))
        if part_seconds and module in timings and module in splittable:
            shards = max(shards, min(count, math.ceil(estimate / part_seconds)))
        ordered = sorted(ids if chosen is None else chosen)
        for shard in range(shards):
            subset = ordered[shard::shards] if (shards > 1 or chosen is not None) else None
            tasks.append((module, shard, shards, subset, estimate / shards))
    tasks.sort(key=lambda t: (-t[4], t[0], t[1]))
    return tasks


# -------------------------------------------------------------------- parent
def read_allowlist(path):
    """Gate format: ``test id | exact skip reason | why it is allowed``."""
    allow = {}
    for number, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        parts = [part.strip() for part in line.split(' | ')]
        if len(parts) != 3 or not all(parts):
            raise ValueError('%s:%d: expected "test id | reason | why"' % (path, number))
        allow[parts[0]] = parts[1]
    return allow


def _run_task(task, module_ids, start_dir, pattern, timeout, scratch, python_flags):
    module, shard, shards, subset, _ = task
    # The worker inherits the caller's environment, TMPDIR included, exactly as
    # a serial run would; only the runner's own files live in scratch.
    folder = Path(tempfile.mkdtemp(prefix='w-', dir=scratch))
    plan, events, log = folder / 'plan.json', folder / 'events.jsonl', folder / 'output.log'
    plan.write_text(json.dumps(dict(module_ids=module_ids, run_ids=subset)),
                    encoding='utf-8', newline='\n')
    command = [sys.executable, *python_flags, os.path.join(HERE, 'run_tests.py'), '--worker', module,
               '--start-dir', os.path.abspath(start_dir), '--pattern', pattern,
               '--events', str(events), '--plan', str(plan)]
    began = time.monotonic()
    timed_out = False
    with log.open('wb') as output:
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        try:
            code = process.wait(timeout=timeout or None)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            code = process.wait()
    seconds = time.monotonic() - began
    rows = []
    if events.is_file():
        for line in events.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass  # A torn last line after a crash; the crash itself is reported.
    text = log.read_text(encoding='utf-8', errors='replace')
    shutil.rmtree(folder, ignore_errors=True)
    expected = len(module_ids) if subset is None else len(subset)
    return dict(module=module, shard=shard, shards=shards, code=code, seconds=seconds,
                rows=rows, log=text, timed_out=timed_out, expected=expected)


def _label(outcome):
    if outcome['shards'] == 1:
        return outcome['module']
    return '%s [shard %d/%d]' % (outcome['module'], outcome['shard'] + 1, outcome['shards'])


def summarise(outcomes, allow=None):
    """Merge worker outcomes into one deterministic report (sorted by ID)."""
    results, problems = [], []
    module_seconds = collections.defaultdict(float)
    tests_run = 0
    for outcome in sorted(outcomes, key=lambda o: (o['module'], o['shard'])):
        module_seconds[outcome['module']] += outcome['seconds']
        rows = outcome['rows']
        started = [r['id'] for r in rows if r.get('event') == 'start']
        finished = {r['id'] for r in rows if r.get('event') == 'result'}
        tests_run += len(started)
        results += [r for r in rows if r.get('event') == 'result']
        done = any(r.get('event') == 'done' for r in rows)
        mismatch = [r for r in rows if r.get('event') == 'mismatch']
        if mismatch:
            loaded, expected = set(mismatch[0]['loaded']), set(mismatch[0]['expected'])
            problems.append(dict(module=_label(outcome), kind='discovery-mismatch',
                                 detail='only in worker: %s; only in discovery: %s' % (
                                     sorted(loaded - expected), sorted(expected - loaded))))
        elif outcome['timed_out'] or outcome['code'] != 0 or not done:
            running = [t for t in started if t not in finished]
            detail = 'exit status %s' % outcome['code']
            if running:
                detail += '; running %s' % running[-1]
            if outcome['expected'] > len(started):
                detail += '; %d of %d tests never started' % (outcome['expected'] - len(started),
                                                               outcome['expected'])
            problems.append(dict(module=_label(outcome), kind='timeout' if outcome['timed_out'] else 'crash',
                                 detail=detail, log_tail=outcome['log'][-4000:]))
    results.sort(key=lambda r: (r['id'], r['status']))
    by = collections.defaultdict(list)
    for row in results:
        by[row['status']].append(row)
    skips = [dict(test=r['id'], reason=r.get('detail', '')) for r in by['skipped']]
    unexpected, unused = [], []
    if allow is not None:
        for row in skips:
            row['allowed'] = allow.get(row['test']) == row['reason']
        unexpected = [row for row in skips if not row['allowed']]
        unused = sorted(set(allow) - {row['test'] for row in skips})
    successful = not problems and not any(by[s] for s in FAILING) and not unexpected
    return dict(
        tests_run=tests_run, passed=len(by['passed']), failures=len(by['failed']),
        errors=len(by['error']), skipped=len(skips), expected_failures=len(by['expected_failure']),
        unexpected_successes=len(by['unexpected_success']), module_problems=problems,
        unexpected_skips=len(unexpected) if allow is not None else None,
        allowlist_unused=unused, skips=skips,
        failed=[dict(test=r['id'], status=r['status'], detail=r.get('detail', ''))
                for s in FAILING for r in by[s]],
        results=[dict(test=r['id'], status=r['status']) for r in results],
        module_seconds={m: round(s, 3) for m, s in sorted(module_seconds.items())},
        successful=successful)


def print_report(report, outcomes, verbose, stream=None):
    write = (stream or sys.stdout).write
    if verbose:
        for outcome in sorted(outcomes, key=lambda o: (o['module'], o['shard'])):
            write('\n===== %s (%.2f s) =====\n%s' % (_label(outcome), outcome['seconds'], outcome['log']))
    for row in report['failed']:
        write('\n%s: %s\n%s\n' % (row['status'].upper().replace('_', ' '), row['test'], row['detail']))
    for problem in report['module_problems']:
        write('\nMODULE %s: %s (%s)\n' % (problem['kind'].upper(), problem['module'], problem['detail']))
        if problem.get('log_tail') and not verbose:
            write(problem['log_tail'] + '\n')
    write('\nSkipped tests (%d):\n' % report['skipped'])
    for row in report['skips']:
        mark = '' if row.get('allowed', True) else 'SKIP-UNEXPECTED '
        write('  %s%s | %s\n' % (mark, row['test'], row['reason']))
    for name in report['allowlist_unused']:
        write('  ALLOW-UNUSED %s\n' % name)
    release = report.get('release_documents')
    if release and release['mode'] == 'defer':
        write('\nDeferred to the kit (%d release document checks of VERSION %s, %s; the kit runs them with '
              '--only-release-documents and is not made unless they pass):\n'
              % (len(release['deferred']), release['version'], release['list']))
        for row in release['deferred']:
            write('DEFERRED-TO-KIT %s | %s\n' % (row['test'], ', '.join(row['documents'])))
        check = release.get('deferred_check')
        if check is not None:
            write('The deferred checks beside the suite (each must pass on this commit or, with only its version '
                  'text set back, at the previous version): %d pass on this commit, %d pass at the previous version %s '
                  'and wait for the documents, %d pass at neither\n'
                  % (len(check['passed']), len(check['passed_at_previous']), check['previous_version'] or '(not needed)',
                     len(check['not_passed'])))
            if check.get('error'):
                write('DEFERRED-CHECK-NOT-RUN %s\n' % check['error'])
            for row in check['not_passed']:
                write('DEFERRED-CHECK-NOT-PASSED %s | on this commit: %s; at the previous version: %s\n'
                      % (row['test'], row['status'], row['previous_status']))
    elif release:
        write('\nRelease document checks (%d listed in %s, VERSION %s):\n'
              % (len(release['listed']), release['list'], release['version']))
        for row in release.get('not_passed', []):
            write('RELEASE-DOCUMENT-CHECK-NOT-PASSED %s | %s\n' % (row['test'], row['status']))
        if not release.get('not_passed'):
            write('every listed release document check passed\n')
    slowest = sorted(report['module_seconds'].items(), key=lambda kv: (-kv[1], kv[0]))
    shown = slowest if verbose else slowest[:15]
    split = {o['module']: o['shards'] for o in outcomes if o['shards'] > 1}
    write('\nModule durations (%s of %d, longest first; split modules summed over shards):\n' % (
        'all' if verbose else 'top %d' % len(shown), len(slowest)))
    for module, seconds in shown:
        write('  %8.2f s  %s%s\n' % (seconds, module,
                                     ' (%d shards)' % split[module] if module in split else ''))
    write('\nRan %d tests in %d modules (%d processes) on %d workers in %.1f s; '
          'sum of process time %.1f s\n' % (
              report['tests_run'], report['modules'], len(outcomes), report['jobs'],
              report['seconds'], sum(o['seconds'] for o in outcomes)))
    parts = ['failures=%d' % report['failures'], 'errors=%d' % report['errors'],
             'skipped=%d' % report['skipped']]
    if report['expected_failures']:
        parts.append('expected failures=%d' % report['expected_failures'])
    if report['unexpected_successes']:
        parts.append('unexpected successes=%d' % report['unexpected_successes'])
    if report['module_problems']:
        parts.append('module problems=%d' % len(report['module_problems']))
    if report['unexpected_skips']:
        parts.append('unexpected skips=%d' % report['unexpected_skips'])
    if release and release['mode'] == 'defer':
        parts.append('deferred to the kit=%d' % len(release['deferred']))
        if release.get('deferred_check', {}).get('not_passed'):
            parts.append('deferred checks passing neither here nor at the previous version=%d'
                         % len(release['deferred_check']['not_passed']))
    elif release:
        parts.append('release document checks not passed=%d' % len(release.get('not_passed', [])))
    write(('OK' if report['successful'] else 'FAILED') + ' (' + ', '.join(parts) + ')\n')
    (stream or sys.stdout).flush()


def select_shard(modules, timings, shard):
    """The discovered modules of suite shard (I, N), in discovery order, and the shard record for the report."""
    index, count = shard
    shards = shard_modules(modules, timings, count)
    estimate = estimates(modules, timings)
    chosen = shards[index - 1]
    record = dict(index=index, count=count, modules=chosen,
                  estimated_seconds=round(sum(estimate[m] for m in chosen), 1),
                  estimated_seconds_all=[round(sum(estimate[m] for m in s), 1) for s in shards])
    return collections.OrderedDict((m, modules[m]) for m in chosen), record


def release_document_modules(mode, start_dir='tests', pattern=DEFAULT_PATTERN):
    """The discovered modules of a run in MODE: the whole suite for None or 'defer', only the listed tests' modules
    for 'only' (each found by the same discovery, so a check never runs against a different set of tests). A mode
    is checked before anything is discovered: an invalid list, or a deferral at a VERSION that is not a development
    snapshot, is refused at once."""
    if mode:
        checks = _release_documents()
        root = Path(HERE).parent
        data = checks.load(root)
        if mode == 'defer':
            reason = checks.deferral_refusal(checks.read_version(root))
            if reason:
                raise checks.Refused(reason)
            checks.previous_version(root)  # The deferred checks need a previous version to be checked at.
        if mode == 'only':
            names = sorted({checks.module_of(test) for test in checks.listed(data)})
            return discover_named_modules(start_dir, names, pattern)
    return discover_modules(start_dir, pattern)


def release_document_deferred_check(jobs=1, root=None):
    """The deferred checks beside the suite (release_document_checks.deferred_check): each must pass on this tree or,
    failing that, on it at the previous version. One worker by default, so the check takes one slot of the suite's
    budget."""
    checks = _release_documents()
    return checks.deferred_check(Path(root) if root is not None else Path(HERE).parent, jobs)


def apply_release_document_deferred_check(report, record):
    """Put the deferred-check RECORD into REPORT's release_documents record; a check that passes neither here nor at
    the previous version fails the run (callers that plan their own tasks use this exactly as run() does)."""
    report['release_documents']['deferred_check'] = record
    if record['not_passed']:
        report['successful'] = False


def _release_document_outcome(report, record):
    """In 'only' mode every listed test must pass: a failed, skipped or never-run check fails the run."""
    if record['mode'] != 'only':
        return
    status = _release_documents().statuses(report['results'])
    bad = [dict(test=row['test'], status=status.get(row['test'], 'not run')) for row in record['listed']
           if status.get(row['test']) != 'passed']
    record['not_passed'] = bad
    if bad:
        report['successful'] = False


def run(start_dir='tests', pattern=DEFAULT_PATTERN, jobs=1, timings=None, split_above=0,
        module_timeout=0, allowlist=None, progress=None, shard=None, part_seconds=0, release_documents=None):
    """Discover, run in parallel and return (report, outcomes).

    ``timings`` is a path; None reads the timings file in start_dir when present.
    ``shard`` is (I, N): run only suite shard I of N (shard_modules); None runs everything.
    ``release_documents`` is None, 'defer' or 'only' (release_document_plan; refused with
    release_document_checks.Refused before anything runs).
    """
    if jobs < 1:
        raise ValueError('jobs must be at least 1')
    if release_documents not in (None,) + RELEASE_DOCUMENT_MODES:
        raise ValueError('release_documents is None, defer or only, not %r' % (release_documents,))
    if release_documents and shard is not None:
        raise ValueError('the release document modes run on a whole suite, never on one suite shard')
    began = time.monotonic()
    allow = read_allowlist(allowlist) if allowlist else None
    modules, splittable = release_document_modules(release_documents, start_dir, pattern)
    run_only, release_record = None, None
    if release_documents:
        run_only, release_record = release_document_plan(release_documents, modules)
    if timings is None:
        timings = os.path.join(start_dir, TIMINGS_NAME)
    recorded = load_timings(timings)
    shard_record = None
    if shard is not None:
        modules, shard_record = select_shard(modules, recorded, shard)
        if allow is not None:
            # A skip allowlist names tests of the whole suite: in one shard only that shard's entries apply.
            ids = {i for module_ids in modules.values() for i in module_ids}
            allow = {test: reason for test, reason in allow.items() if test in ids}
    tasks = plan_tasks(modules, splittable, recorded, jobs, split_above, part_seconds, run_only)
    python_flags = ['-B'] if sys.dont_write_bytecode else []
    outcomes = []
    scratch = tempfile.mkdtemp(prefix='amiwind-tests-')
    deferred = deferred_record = None
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            if release_documents == 'defer':
                # The deferred checks take one slot beside the suite.
                deferred = pool.submit(release_document_deferred_check, 1)
            futures = [pool.submit(_run_task, task, modules[task[0]], start_dir, pattern,
                                   module_timeout, scratch, python_flags) for task in tasks]
            for future in concurrent.futures.as_completed(futures):
                outcomes.append(future.result())
                if progress:
                    progress(len(outcomes), len(tasks), outcomes[-1])
            deferred_record = deferred.result() if deferred is not None else None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report = summarise(outcomes, allow)
    report.update(jobs=jobs, seconds=round(time.monotonic() - began, 3), modules=len(modules),
                  discovered=sum(len(ids) for ids in modules.values()), processes=len(tasks),
                  split={t[0]: t[2] for t in tasks if t[2] > 1})
    if shard_record is not None:
        report['shard'] = shard_record
    if release_record is not None:
        _release_document_outcome(report, release_record)
        report['release_documents'] = release_record
        if deferred_record is not None:
            apply_release_document_deferred_check(report, deferred_record)
    return report, outcomes


def write_timings(path, report):
    timings = load_timings(path)
    timings.update(report['module_seconds'])
    Path(path).write_text(json.dumps(dict(modules=dict(sorted(timings.items()))), indent=1) + '\n',
                          encoding='utf-8', newline='\n')


def _worker_main(argv):
    parser = argparse.ArgumentParser(add_help=False)
    for name in ('--worker', '--start-dir', '--pattern', '--events', '--plan'):
        parser.add_argument(name, required=True)
    args = parser.parse_args(argv)
    return worker(args.worker, args.start_dir, args.pattern, args.events, args.plan)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    # Every worker computes with the builder's one BLAS kernel family (TESTS-HEAD-REDUCER-BYTES-CI-45);
    # the workers inherit it, and none of them has imported NumPy yet.
    sys.path.insert(0, HERE)
    import blas_kernel
    blas_kernel.pin()
    del sys.path[0]
    if argv[:1] == ['--worker']:
        # Nothing beyond the standard library is imported before the tests.
        return _worker_main(argv)
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('-s', '--start-dir', default='tests')
    parser.add_argument('-p', '--pattern', default=DEFAULT_PATTERN)
    parser.add_argument('-v', '--verbose', action='store_true',
                        help="Print every module's full output and all module durations")
    parser.add_argument('--skip-allowlist', type=Path,
                        help='Fail on any skip not listed here with its exact reason')
    parser.add_argument('--timings', type=Path,
                        help='Recorded per-module seconds for scheduling (default: %s in the start '
                             'directory, when present)' % TIMINGS_NAME)
    parser.add_argument('--record-timings', type=Path,
                        help="Merge this run's per-module seconds into this file")
    parser.add_argument('--split-above', type=float, default=10.0, metavar='SECONDS',
                        help='Split recorded, fixture-free modules longer than this (0: never; default 10)')
    parser.add_argument('--part-seconds', type=float, default=0, metavar='SECONDS',
                        help='Ceiling for the recorded time of one part of a split module: more parts than '
                             'jobs when needed, so a slow machine keeps each part far below --module-timeout '
                             '(default 0: off)')
    parser.add_argument('--json', type=Path, help='Write the merged report as JSON')
    parser.add_argument('--module-timeout', type=float, default=0, metavar='SECONDS',
                        help='Kill a worker process after this long (default: no limit)')
    parser.add_argument('--list', action='store_true', help='Print discovered test IDs and exit')
    parser.add_argument('--shard', metavar='I/N',
                        help='Run only suite shard I of N: whole modules, balanced by the recorded timings; '
                             'shards 1..N together run every module exactly once (with --list: list its IDs)')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--defer-release-documents', action='store_const', const='defer', dest='release_documents',
                      help="A development snapshot's build gate: run without the checks of the version's release "
                           'documents (config/release-document-checks.json), naming each one as deferred to the kit, '
                           'and require each of them to pass on this commit or at the previous version; refused '
                           'unless VERSION is X.Y.Z-devN (with --list: list what would run)')
    mode.add_argument('--only-release-documents', action='store_const', const='only', dest='release_documents',
                      help="The kit's check: run only those checks; any of them failing, skipped or not run fails "
                           'the run (with --list: list them)')
    sys.path.insert(1, HERE)
    try:
        from build_jobs import add_jobs, resolve_jobs
    finally:
        sys.path.pop(1)
    add_jobs(parser)
    args = parser.parse_args(argv)
    if args.split_above < 0 or args.part_seconds < 0:
        parser.error('--split-above and --part-seconds must not be negative')
    shard = None
    if args.shard is not None:
        try:
            shard = parse_shard(args.shard)
        except ValueError as exc:
            parser.error(str(exc))
    if shard is not None and args.release_documents:
        parser.error('--defer-release-documents and --only-release-documents run on a whole suite, never on one '
                     'suite shard')
    refused = _release_documents().Refused
    if args.list:
        try:
            modules, _ = release_document_modules(args.release_documents, args.start_dir, args.pattern)
            run_only = release_document_plan(args.release_documents, modules)[0] if args.release_documents else {}
        except refused as exc:
            print('run_tests.py: refused: %s' % exc, file=sys.stderr)
            return 2
        if shard is not None:
            timings = args.timings or os.path.join(args.start_dir, TIMINGS_NAME)
            modules = select_shard(modules, load_timings(timings), shard)[0]
        for module, ids in modules.items():
            for test in (ids if run_only.get(module) is None else run_only[module]):
                print(test)
        return 0
    jobs = resolve_jobs(args.jobs)

    def progress(done, total, outcome):
        bad = any(r.get('event') == 'result' and r['status'] in FAILING for r in outcome['rows'])
        state = 'ok' if outcome['code'] == 0 and not bad else 'FAIL'
        print('[%3d/%d] %-4s %7.2f s  %s' % (done, total, state, outcome['seconds'], _label(outcome)),
              flush=True)

    try:
        report, outcomes = run(args.start_dir, args.pattern, jobs, args.timings, args.split_above,
                               args.module_timeout, args.skip_allowlist, progress, shard, args.part_seconds,
                               args.release_documents)
    except refused as exc:
        print('run_tests.py: refused: %s' % exc, file=sys.stderr)
        return 2
    print_report(report, outcomes, args.verbose)
    if shard is not None:
        record = report['shard']
        print('Suite shard %d/%d: %d of the discovered modules, %d tests; estimated %.1f s of the shards\' %s s '
              '(every module in exactly one shard: checked)' % (
                  record['index'], record['count'], len(record['modules']), report['discovered'],
                  record['estimated_seconds'], record['estimated_seconds_all']))
    if args.json:
        args.json.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    if args.record_timings:
        write_timings(args.record_timings, report)
    return 0 if report['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
