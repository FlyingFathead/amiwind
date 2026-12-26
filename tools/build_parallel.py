"""Bounded, ordered process work and dependency-aware build scheduling."""
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager
import json
import multiprocessing
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from build_jobs import resolve_jobs
import build_profile
from build_scratch import stage_environment

# One numerical-library thread per worker prevents N workers each starting N
# BLAS/OpenMP threads. Native make and map tools use their explicit job budget.
THREAD_LIMITS = {name: '1' for name in (
    'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
    'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')}


# Scheduler allowance: a running stage's Python pools follow the share the
# scheduler writes to this file (BUILD-SCHEDULER-JOBSHARE-32).
ALLOWANCE_ENV = 'AMIWIND_BUILD_JOBS_FILE'
BUDGET_ENV = 'AMIWIND_BUILD_BUDGET'


def end_process_tree(process, force):
    """End a stage process and everything it started: its process group on POSIX; on Windows the whole tree with
    taskkill /T (WIN-02: terminate() and kill() end the child only, its workers kept running), /F when FORCE, falling
    back to terminate()/kill() when taskkill is not there."""
    try:
        if os.name == 'posix':
            os.killpg(process.pid, signal.SIGKILL if force else signal.SIGTERM)
            return
        try:
            subprocess.run(['taskkill', '/T'] + (['/F'] if force else []) + ['/PID', str(process.pid)],
                           capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            process.kill() if force else process.terminate()
    except ProcessLookupError:
        pass


@contextmanager
def worker_environment():
    previous = {key: os.environ.get(key) for key in THREAD_LIMITS}
    os.environ.update(THREAD_LIMITS)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _pool_worker_init():
    """A pool worker is one of its stage's workers, not the stage: pools a worker
    opens must not follow the stage's allowance (BUILD-NESTED-POOL-ALLOWANCE-33).
    Without the allowance a nested ordered_map(f, items, 1) stays serial and an
    explicit share stays that share, so outer x inner keeps to the budget."""
    os.environ.pop(ALLOWANCE_ENV, None)
    os.environ.pop(BUDGET_ENV, None)
    # A spawned worker inherits the caller's sys.path; when tools/ comes before src/ there,
    # `import mwad` finds the tools/mwad.py launcher instead of the mwad package and the
    # worker dies unpickling its task (TEST-WORKER-SYSPATH-32). The package always wins.
    src = Path(__file__).resolve().parents[1] / 'src'

    def same(entry):
        try:
            return Path(entry or '.').resolve() == src
        except OSError:
            return False
    sys.path[:] = [str(src)] + [entry for entry in sys.path if not same(entry)]


def process_pool(count):
    """The one worker-pool factory of the builder (tests record its size).

    Spawn avoids inherited archive handles and numerical-library thread state.
    """
    return ProcessPoolExecutor(max_workers=count, mp_context=multiprocessing.get_context('spawn'),
                               initializer=_pool_worker_init)


# Pool modes of a stage (BUILD-CHIM-STAGE-SERIAL-TAIL-36): 'stage' (default) keeps ONE worker pool for the whole
# stage (stage_pool), so every ordered_map / completed_map of the stage submits to the same warm workers;
# 'batch' (the method before v0.0.42) starts a pool for every map and stops it at the map's end.
POOL_MODES = ('stage', 'batch')
_STAGE = None


class StagePool:
    """The worker pool of one stage, kept from the stage's start to its end (stage_pool).

    One process_pool of `size` workers (the stage's budget under the scheduler) serves every map of the stage;
    each map still keeps to its own in-flight limit (its jobs, or the stage's live allowance). The pool starts
    again only when it must: a map needs more workers than it has, a worker died (broken pool), or the
    environment changed since it started (workers are spawned with the environment of that moment, e.g. a
    variable the CHIM hull fallback sets between two world builds); each restart is printed with its reason."""

    def __init__(self, size, label):
        self.size, self.label = size, label
        self.pid = os.getpid()
        self.executor = self.env = None
        self.capacity = 0
        self.starts, self.maps, self.tasks = 0, 0, 0
        self.restarts = []

    def executor_for(self, size):
        env = dict(os.environ)
        if self.executor is not None:
            reason = None
            if size > self.capacity:
                reason = 'a map needs %d workers, the pool has %d' % (size, self.capacity)
            elif getattr(self.executor, '_broken', False):
                reason = 'a worker died (broken pool)'
            elif env != self.env:
                changed = sorted(k for k in set(env) | set(self.env) if env.get(k) != self.env.get(k))
                reason = 'environment changed: %s' % ', '.join(changed[:5])
            if reason:
                self.executor.shutdown(wait=True, cancel_futures=True)
                self.executor = None
                self.restarts.append(reason)
                print('[pool] %s: worker pool started again (%s)' % (self.label, reason), flush=True)
        if self.executor is None:
            self.capacity = max(size, self.size)
            self.executor = process_pool(self.capacity)
            self.env = env
            self.starts += 1
        self.maps += 1
        return self.executor

    def recycle(self, reason):
        """Stop the workers at a phase boundary (the next map starts fresh ones), e.g. after a phase whose
        workers grew large: one restart, printed with its reason, instead of one per map."""
        if self.executor is not None:
            self.executor.shutdown(wait=True, cancel_futures=True)
            self.executor = None
            self.restarts.append(reason)
            print('[pool] %s: workers stopped (%s); the next map starts fresh ones' % (self.label, reason), flush=True)

    def summary(self):
        return {'mode': 'stage', 'workers': self.capacity or self.size, 'pool_starts': self.starts,
                'maps': self.maps, 'tasks': self.tasks, 'restarts': list(self.restarts)}

    def close(self):
        if self.executor is not None:
            self.executor.shutdown(wait=True, cancel_futures=True)
            self.executor = None


def active_stage_pool():
    """The stage pool of this process (stage_pool), or None: in a pool worker, in a forked child of the stage
    and outside a stage_pool block it is None, and maps start their own pool as before."""
    stage = _STAGE
    return stage if stage is not None and stage.pid == os.getpid() else None


@contextmanager
def stage_pool(jobs=None, label='stage', mode='stage'):
    """One worker pool for every map of the block (mode 'stage', the default), or none (mode 'batch': each map
    starts and stops its own pool, the method before v0.0.42). Sized as a map of `jobs` workers is: the
    stage's budget under the scheduler (the pool follows its live allowance), else `jobs`. A block inside
    another uses the outer pool. Yields the StagePool or None; at the end prints one line with how often the
    pool started and how many maps and tasks it served."""
    global _STAGE
    if mode not in POOL_MODES:
        raise ValueError('Unknown pool mode %r (choose %s)' % (mode, ' or '.join(POOL_MODES)))
    if mode == 'batch' or active_stage_pool() is not None:
        yield active_stage_pool()
        return
    count = resolve_jobs(jobs)
    size = _throttle(count)[0]
    if size <= 1:
        yield None
        return
    pool = StagePool(size, label)
    _STAGE = pool
    try:
        with worker_environment():
            yield pool
    finally:
        _STAGE = None
        pool.close()
        s = pool.summary()
        print('[pool] %s: one worker pool of %d workers for the whole step: started %d time(s), %d maps, %d tasks%s'
              % (label, s['workers'], s['pool_starts'], s['maps'], s['tasks'],
                 ' (started again: %s)' % '; '.join(s['restarts']) if s['restarts'] else ''), flush=True)


@contextmanager
def _map_pool(size):
    """The executor of one map: the stage pool when one is active (kept running after the map), else a pool of
    `size` workers of its own, stopped at the map's end (the batch method)."""
    stage = active_stage_pool()
    if stage is not None:
        yield stage.executor_for(size)
        return
    with process_pool(size) as pool:
        yield pool


def _count_task():
    stage = active_stage_pool()
    if stage is not None:
        stage.tasks += 1


class Background:
    """One call run beside the caller in a spawned worker (process_pool(1)); result() waits for it.

    For work a stage needs only at its end and that reads nothing the stage writes, such as
    the door catalogue of the game's master file (prepare_doors.door_sources). With one job
    the call runs in the caller when result() first asks for it, as before."""

    def __init__(self, function, *args, jobs=None):
        self._call = (function, args)
        self._pool = self._future = None
        if resolve_jobs(jobs) > 1:
            with worker_environment():
                self._pool = process_pool(1)
                self._future = self._pool.submit(function, *args)

    def result(self):
        try:
            if self._future is None:
                return self._call[0](*self._call[1])
            return self._future.result()
        finally:
            if self._pool is not None:
                self._pool.shutdown(wait=True)
                self._pool = None


def sha256_file(path):
    """Worker: SHA-256 hex digest of one file."""
    import hashlib
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 22), b''):
            digest.update(chunk)
    return digest.hexdigest()


def hash_files(paths, jobs=None):
    """SHA-256 of every path, in input order, hashed by up to `jobs` workers.

    Threads of this process (tools/parallel_hash.py: size batches, largest first; reading and hashing
    release the interpreter lock), the default since BUILD-IMAGE-HASH-UNDERUSED-36. The earlier method,
    one spawned-process task per file, stays selectable: AMIWIND_HASH_METHOD=process. Same digests."""
    paths = list(paths)
    if os.environ.get('AMIWIND_HASH_METHOD') == 'process':
        return list(ordered_map(sha256_file, paths, max(1, min(resolve_jobs(jobs), len(paths) or 1))))
    import parallel_hash
    return parallel_hash.hash_files(paths, live_jobs(resolve_jobs(jobs)))


def _sha256_existing(path):
    return sha256_file(path) if os.path.isfile(path) else None


def hash_existing(paths, jobs=None):
    """Like hash_files, with None for a path that is not a regular file (same methods)."""
    paths = [str(p) for p in paths]
    if os.environ.get('AMIWIND_HASH_METHOD') == 'process':
        return list(ordered_map(_sha256_existing, paths, max(1, min(resolve_jobs(jobs), len(paths) or 1))))
    import parallel_hash
    return parallel_hash.hash_existing(paths, live_jobs(resolve_jobs(jobs)))


def keep_original(path, backup, raw):
    """Keep a staged file's current bytes at `backup` before it is replaced.

    A hard link when possible (same file system): the pass then replaces the
    staged file by renaming its candidate over it, so the linked inode keeps
    the original bytes without writing them again. Callers must replace, never
    rewrite in place, a file they backed up this way. Otherwise a copy of `raw`.
    """
    try:
        os.link(path, backup)
    except OSError:
        Path(backup).write_bytes(raw)


def captured(function, *args):
    """Run function(*args) with this process's stdout and stderr (file descriptors 1
    and 2, so tool subprocesses too) going to a temporary file.

    Returns (result, output text). A pool worker uses it so the caller can print
    each item's output in item order, keeping a stage log readable and in the
    serial order. On an error the output is written to stderr before re-raising.
    """
    import sys
    from build_scratch import scratch_file
    for stream in (sys.stdout, sys.stderr):
        stream.flush()
    with scratch_file() as sink:
        saved = [os.dup(1), os.dup(2)]
        failed = True
        try:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)
            result = function(*args)
            failed = False
        finally:
            for stream in (sys.stdout, sys.stderr):
                stream.flush()
            os.dup2(saved[0], 1)
            os.dup2(saved[1], 2)
            for fd in saved:
                os.close(fd)
            sink.seek(0)
            text = sink.read().decode('utf-8', errors='replace')
            if failed and text:
                sys.stderr.write(text)
                sys.stderr.flush()
    return result, text


def _copy(task):
    import shutil
    shutil.copyfile(*task)


def copy_files(pairs, jobs=None):
    """Copy (source, destination) pairs with up to `jobs` workers (independent files)."""
    pairs = [(str(a), str(b)) for a, b in pairs]
    for _ in ordered_map(_copy, pairs, max(1, min(resolve_jobs(jobs), len(pairs) or 1))):
        pass


def live_jobs(jobs):
    """The workers this stage holds now: under the scheduler its allowance file
    (the share grows when other stages finish), otherwise `jobs` unchanged.

    For choices taken when a pass starts rather than per pool task: map tool
    threads and whether a pass runs serially at all. Pool workers do not see the
    allowance (BUILD-NESTED-POOL-ALLOWANCE-33), so inside them this is `jobs`.
    """
    path = os.environ.get(ALLOWANCE_ENV)
    if not path:
        return jobs
    try:
        return max(1, int(Path(path).read_text().strip()))
    except (OSError, ValueError):
        return jobs


def stage_ceiling(jobs):
    """The most workers a pool of this stage may grow to: under the scheduler the build budget (its live allowance
    file decides how many it holds at each task, _throttle), never less than JOBS; outside it JOBS (resolve_jobs).
    For a stage's own sizing that is taken once (how many walk units to cut, how many workers memory admits): the
    launch --jobs is only the scheduler's share at the moment the stage started (BUILD-CHIM-STAIR-JOBS-AT-LAUNCH-42:
    the v0.0.42 final's stair gate stayed on the 2 workers of its launch while its allowance was 12)."""
    count = resolve_jobs(jobs)
    if not os.environ.get(ALLOWANCE_ENV):
        return count
    try:
        return max(count, int(os.environ.get(BUDGET_ENV, count)))
    except ValueError:
        return count


def _throttle(count):
    """(pool size, in-flight limit function or None) for a pool of `count` workers.

    Outside the scheduler, or when the caller capped `count` below the stage's
    assigned workers (fewer items), the limit is that count. Under the
    scheduler the limit follows the stage's allowance file, so a stage shrinks
    when another stage starts and grows (up to the build budget) when workers
    free up; the pool is sized for the budget and starts workers on demand.
    """
    path = os.environ.get(ALLOWANCE_ENV)
    if not path:
        return count, None
    try:
        assigned = int(os.environ.get('AMIWIND_BUILD_JOBS', count))
        ceiling = max(count, int(os.environ.get(BUDGET_ENV, count)))
    except ValueError:
        return count, None
    capped = count < assigned
    cache = {'at': 0.0, 'value': assigned}

    def limit():
        now = time.monotonic()
        if now - cache['at'] >= .5:
            cache['at'] = now
            try:
                cache['value'] = max(1, int(Path(path).read_text().strip()))
            except (OSError, ValueError):
                pass
        return min(cache['value'], count) if capped else min(cache['value'], ceiling)
    return (count if capped else ceiling), limit


def _running(futures):
    return sum(not future.done() for future in futures)


def _grow_seconds():
    """How long a pool under the scheduler waits for a finished unit before it reads its allowance again: a raised
    allowance (another stage finished) starts more units within this time, never only at the next finish
    (BUILD-CHIM-SERIAL-SECTIONS-44). A function, not a module constant: scheduling only, it is one of the build
    cache's SCHEDULING_UNITS and keys no stage."""
    return 1.0

# Results an ordered map may hold ahead of the one it hands back next, per worker:
# with only two, one slow item at the head left the others idle (world terrain
# ran at 14 of 24 cores; simulated on its 2,532 region times: 994 s with two,
# 921 s with four, 919 s ideal; BUILD-ORDERED-WINDOW-33).
WINDOW = 4


def _timed_call(function, item):
    """Worker: (seconds, result) of one item."""
    started = time.monotonic()
    result = function(item)
    return time.monotonic() - started, result


def ordered_map(function, items, jobs=None, cost=None, timings=None, history=None, key=None):
    """Yield in input order; at most the current limit running.

    Up to WINDOW times the limit are submitted and not yet handed back, so a slow
    item at the head does not idle the other workers. `cost` (item -> number):
    every item is submitted largest first (ties in input order) so the long ones
    do not finish last on a few workers; results still come back in input order,
    held until their turn. `timings` (a list): the seconds each item took in its
    worker are appended in input order (item cost history, build_costs.py).
    `history` (a pool name) with `key` (item -> stable name): largest first by the
    seconds recorded for the items in earlier builds, by default whenever such a
    history exists, and this run's times recorded for the next one
    (build_costs.costed_map; BUILD-CHIM-REGION-FRAMES-TAIL-43).
    Workers return data; the caller alone writes shared archives and indices.
    Spawn avoids inherited archive handles and numerical-library thread state.
    The running map's queued and running units go to the scheduler's supervisor
    (tools/pool_status.py; status only, never the order of results).
    """
    from functools import partial
    if history is not None and cost is None:
        from build_costs import costed_map
        items = list(items)
        yield from costed_map(history, function, items, [(key or str)(item) for item in items], jobs)
        return
    import pool_status
    count = resolve_jobs(jobs)
    size, limit = _throttle(count)
    call = function if timings is None else partial(_timed_call, function)

    def deliver(result):
        if timings is None:
            return result
        seconds, value = result
        timings.append(round(seconds, 3))
        return value
    if size == 1:
        for item in items:
            yield deliver(call(item))
        return
    if cost is not None:
        items = list(items)
        order = iter(sorted(range(len(items)), key=lambda i: -cost(items[i])))
        source = ((index, items[index]) for index in order)
    else:
        source = enumerate(items)
    status = pool_status.watch(getattr(function, '__name__', 'map'), items)
    with worker_environment(), _map_pool(size) as pool:
        pending = {}
        following = 0          # next input index to hand back
        submitted = 0
        exhausted = False
        try:
            while True:
                cap = count if limit is None else limit()
                while (not exhausted and _running(pending.values()) < cap
                       and (cost is not None or submitted - following < WINDOW * cap)):
                    try:
                        index, item = next(source)
                    except StopIteration:
                        exhausted = True
                        if status:
                            status.end_of_input()
                        break
                    pending[index] = pool.submit(call, item)
                    submitted += 1
                    _count_task()
                    if status:
                        status.submit(index, item)
                        pending[index].add_done_callback(lambda _f, i=index: status.finish(i))
                if following in pending and pending[following].done():
                    yield deliver(pending.pop(following).result())
                    following += 1
                    continue
                if not pending:
                    return
                if following in pending and (exhausted or cost is None and submitted - following >= WINDOW * cap):
                    # Nothing more may be submitted: wait for the head itself.
                    yield deliver(pending.pop(following).result())
                    following += 1
                    continue
                wait([f for f in pending.values() if not f.done()], timeout=1, return_when=FIRST_COMPLETED)
        finally:
            for future in pending.values():
                future.cancel()
            if status:
                status.close()


def _by_cost(items, cost):
    """ITEMS largest first by COST (ties in input order) as [(index, item)], or enumerate(items) without a cost."""
    if cost is None:
        return enumerate(items)
    items = list(items)
    return iter([(index, items[index]) for index in sorted(range(len(items)), key=lambda i: -cost(items[i]))])


def completed_map(function, items, jobs=None, cost=None):
    """Yield independent work as it finishes, with a bounded submission window.

    Refill freed slots before handing results to the caller. A slow early task
    must not prevent later tasks from being submitted or reported. Callers must
    restore stable key order before exporting catalogues or shared receipts.
    Existing order-dependent conversion stages continue to use ordered_map.
    `cost` (item -> number): submitted largest first (BUILD-CHIM-REGION-FRAMES-TAIL-43).
    Many small units go out in guided chunks, one pool task each (BUILD-POOL-TINY-UNITS-48, _chunk_size); each unit
    still runs `function(item)` and yields its own result.
    A worker lost while the map runs (a broken pool, mostly the kernel's out-of-memory killer) no longer ends the map
    (BUILD-OOM-DEGRADE-NOT-DIE-54): the units not handed back yet go out again in a fresh pool with half the units in
    flight, at most _pool_loss_retries() times, each with one [pool] WARNING line (_pool_lost); one more loss ends the map
    with its error, as before. A unit is handed back once: only units whose results never came back run again.
    """
    import pool_status
    from concurrent.futures.process import BrokenProcessPool
    count = resolve_jobs(jobs)
    size, limit = _throttle(count)
    if size == 1:
        yield from map(function, (item for _, item in _by_cost(items, cost)))
        return
    status = pool_status.watch(getattr(function, '__name__', 'map'), items)
    try:
        total = len(items)
    except TypeError:
        total = None
    items = _by_cost(items, cost)
    # In a pool of its own (exactly `size` workers) two tasks per worker are kept in flight, so a worker never
    # waits for its next task. In the stage's shared pool, which may hold more workers than this map asked for,
    # every submitted task runs at once: there the map keeps to `count` tasks in flight, as it asked
    # (CHIM-STAIR-GATE-POOL-BROKEN-42: 11 walk workers asked, 22 frame walks ran at once in a 24-worker pool
    # and the container ran out of memory).
    stage = active_stage_pool()
    # BUILD-POOL-TINY-UNITS-48: many small units go out in chunks (_chunk_size), one task per chunk
    chunks = _chunk_plan(total)
    again, losses, cut = [], 0, None     # units sent out again after a lost worker; the in-flight cap since then
    try:
        while True:
            lost = None
            with worker_environment(), _map_pool(size) as pool:
                pending = set()
                window = count if stage is not None and stage.capacity > size else 2 * count

                def room():
                    allowed = window if limit is None else limit()
                    return allowed if cut is None else max(1, min(allowed, cut))

                def refill():
                    while len(pending) < room():
                        cap = room()
                        batch = []
                        for _ in range(_chunk_size(chunks, cap)):
                            try:
                                batch.append(again.pop(0) if again else next(items))
                            except StopIteration:
                                break
                        if not batch:
                            if status:
                                status.end_of_input()
                            return
                        pending.add(_submit_chunk(pool, function, batch, status, chunks))

                # Results come back to the caller one at a time; between two of them the finished tasks are collected
                # and freed workers get their next unit before the caller's work on the result runs (a caller that
                # stores each unit, unit_store.run_each, took the whole batch of finished units in one go while the
                # pool sat with queued units and free workers: BUILD-IMAGE-QUEUE-STALL-62, 4 queued / 0 running)
                ready = []
                try:
                    refill()
                    while pending or ready:
                        # under the scheduler a short wait, so a raised allowance starts more units at once, not only
                        # when a unit finishes (maintainer 2026-10-19: pools follow the live allowance continuously);
                        # with results still to hand back, only what has finished by now
                        done, pending = wait(pending, timeout=0 if ready else (None if limit is None
                                                                               else _grow_seconds()),
                                             return_when=FIRST_COMPLETED)
                        results, error = [], None
                        for future in done:
                            values, failed = _chunk_results(future)
                            results += values
                            if isinstance(failed, BrokenProcessPool):
                                lost = lost or failed
                                again.extend(future._aw_batch[len(values):])
                            else:
                                error = error or failed
                        if lost is not None and error is None:
                            # every task still out died with the pool, or finished just before it: keep what came back
                            for future in pending:
                                values, failed = _chunk_results(future) if future.done() else ([], lost)
                                results += values
                                if failed is not None:
                                    again.extend(future._aw_batch[len(values):])
                            pending = set()
                            if chunks['left'] is not None:
                                chunks['left'] += len(again)
                            flight = room()
                        if error is None and lost is None:
                            refill()
                        ready.extend(results)
                        if error is not None:
                            yield from ready
                            raise error
                        if lost is not None:
                            yield from ready      # nothing is out any more: hand back the rest, then a fresh pool
                            break
                        if ready:
                            yield ready.pop(0)
                finally:
                    for future in pending:
                        future.cancel()
            if lost is None:
                return
            if losses >= _pool_loss_retries():
                raise lost
            losses += 1
            cut = max(1, flight // 2)
            _pool_lost(getattr(function, '__name__', 'map'), lost, len(again), flight, cut, losses)
    finally:
        if status:
            status.close()
        _chunk_report(chunks, getattr(function, '__name__', 'map'))


def _pool_loss_retries():
    """How often completed_map sends a lost worker's units out again (at half the units in flight each time) before the
    map ends with the broken pool's error (BUILD-OOM-DEGRADE-NOT-DIE-54: 24 -> 12 -> 6, then a clean failure)."""
    return 2


def _oom_kills():
    """The container's out-of-memory kills so far (cgroup v2 memory.events oom_kill), or None: a machine without a
    container counts them only in the kernel log."""
    try:
        for line in Path('/sys/fs/cgroup/memory.events').read_text().splitlines():
            if line.startswith('oom_kill '):
                return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return None


def _pool_lost(label, error, units, flight, cut, loss):
    """The one loud line of a lost worker in completed_map (no silent retry): what was lost, what goes out again at
    how many units in flight, the memory now and the out-of-memory kills. Returns the line."""
    try:
        from resource_plan import build_memory
        limit, used, cache = build_memory()
        memory = ('%.1f of %.1f GiB in use' % ((used - cache) / 2.0 ** 30, limit / 2.0 ** 30)
                  if limit and used is not None else 'memory unknown')
    except Exception:              # the warning itself must never end the map
        memory = 'memory unknown'
    kills = _oom_kills()
    line = ('[pool] WARNING: RAM exhausted? %s lost a worker (%s: %s); %d unit(s) go out again with %d in flight '
            '(was %d), retry %d of %d; %s; out-of-memory kills: %s (BUILD-OOM-DEGRADE-NOT-DIE-54)' % (
                label, type(error).__name__, str(error).split('\n')[0][:120], units, cut, flight, loss,
                _pool_loss_retries(), memory, 'not counted outside a container (see the kernel log: dmesg)'
                if kills is None else kills))
    print(line, flush=True)
    return line


def _indexed_call(function, pair):
    """Pool worker of in_order_map: (index, FUNCTION(item)) of one (index, item) pair."""
    return pair[0], function(pair[1])


def in_order_map(function, items, jobs=None, cost=None):
    """completed_map with its results handed back in input order: what ordered_map yields, scheduled as
    completed_map schedules (a bounded window, guided chunks of small units: BUILD-POOL-TINY-UNITS-48). A result that
    finishes early is held until the ones before it are back. ordered_map with a COST keeps every finished but not
    yet handed back unit in its pending table and counts the running ones over the whole table before each
    submission: with 1,351 frames or 3,000 encoding batches the parent spent most of its time in that count
    (BUILD-STATS-SERIAL-36: the CHIM stats ran at 1.4 cores). Scheduling only: every unit runs FUNCTION(item) once
    and its own result is yielded at its place."""
    from functools import partial
    items = list(items)
    call = partial(_indexed_call, function)
    call.__name__ = getattr(function, '__name__', 'map')           # the supervisor's label (pool_status)
    weight = None if cost is None else (lambda pair: cost(pair[1]))
    held, following = {}, 0
    for index, value in completed_map(call, list(enumerate(items)), jobs, cost=weight):
        held[index] = value
        while following in held:
            yield held.pop(following)
            following += 1


def spread_map(function, items, jobs=None, cost=None, spread=None):
    """completed_map whose units may take more than one core each: the idle cores of a map's tail go to the units
    still to start (ROOM-BATCH-CORES-49: the room batches ran their last rooms on one core each while the rest of the
    stage's share sat idle).

    SPREAD(item, offered) -> (task, cores): the task handed to FUNCTION and the cores it will use (1 <= cores <=
    offered; a unit with too little work to split takes 1). A unit is offered more than one core only when fewer
    units are left to start than cores are free (the tail); then the free cores are shared among them by COST (largest
    first, as the units are handed out). The units in flight keep to the stage's live allowance counted in cores, so
    the stage never runs more than its share. Without SPREAD it is completed_map. Scheduling only: every unit gets the
    same FUNCTION and its results are yielded as they finish; a unit's output must not depend on its cores."""
    import pool_status
    if spread is None:
        yield from completed_map(function, items, jobs, cost=cost)
        return
    count = resolve_jobs(jobs)
    size, limit = _throttle(count)
    items = list(items)
    if size == 1:
        for _, item in _by_cost(items, cost):
            yield function(spread(item, 1)[0])
        return
    status = pool_status.watch(getattr(function, '__name__', 'map'), items)
    weight = (lambda item: max(0.0, float(cost(item)))) if cost is not None else (lambda item: 1.0)
    order = list(_by_cost(items, cost))
    left_weight = [0.0] * (len(order) + 1)
    for at in range(len(order) - 1, -1, -1):
        left_weight[at] = left_weight[at + 1] + weight(order[at][1])
    with worker_environment(), _map_pool(size) as pool:
        pending = {}              # future -> cores
        state = {'next': 0}

        def refill():
            cap = count if limit is None else limit()
            while state['next'] < len(order):
                busy = sum(pending.values())
                free = cap - busy
                if free < 1:
                    return
                at = state['next']
                index, item = order[at]
                left = len(order) - at
                offered = 1
                if left < free:
                    share = weight(item) / left_weight[at] if left_weight[at] > 0 else 1.0 / left
                    offered = max(1, min(free - (left - 1), int(free * share)))
                task, cores = spread(item, offered)
                cores = max(1, min(int(cores), offered))
                state['next'] += 1
                pending[_submit(pool, function, index, task, status)] = cores
            if status:
                status.end_of_input()

        ready = []    # handed back one at a time, freed cores refilled between two (BUILD-IMAGE-QUEUE-STALL-62)
        try:
            refill()
            while pending or ready:
                done, _ = wait(list(pending), timeout=0 if ready else (None if limit is None else _grow_seconds()),
                               return_when=FIRST_COMPLETED)
                for future in done:
                    pending.pop(future)
                    ready.append(future.result())
                refill()
                if ready:
                    yield ready.pop(0)
        finally:
            for future in pending:
                future.cancel()
            if status:
                status.close()


def growing_map(function, queue, jobs=None):
    """Yield (item, result) as each unit finishes, while the caller adds units (CHIM-LONG-UNITS-SIDE-BY-SIDE-67).

    QUEUE: the caller's list of (order key, item) pairs; whenever a worker is free the unit with the lowest key starts
    (ties: the order they were added). The map takes the pairs at its start and after every result it hands back,
    emptying the list as it takes them, so a unit that only a finished unit can name (a CHIM area hands back the stair
    collision units it needs; once they are stored, the area again) joins the running pool at once instead of waiting
    for the map's end, and a long unit found late still starts before the short ones queued. At most the current limit
    running (_throttle: under the scheduler the stage's live allowance); the map ends when nothing is queued or running
    once the caller has taken the last result. A unit's error ends the map with that error. Scheduling only
    (build_cache.SCHEDULING_UNITS): every unit runs FUNCTION(item) once and its own result is handed back with it."""
    import heapq
    import itertools
    import pool_status
    count = resolve_jobs(jobs)
    size, limit = _throttle(count)
    heap, added = [], itertools.count()

    def take():
        for key, item in queue:
            heapq.heappush(heap, (key, next(added), item))
        taken = len(queue)
        queue.clear()
        return taken

    if size == 1:
        while take() or heap:
            item = heapq.heappop(heap)[2]
            yield item, function(item)
        return
    status = pool_status.watch(getattr(function, '__name__', 'map'), [])
    with worker_environment(), _map_pool(size) as pool:
        pending, ready = {}, []        # future -> (number, item); finished, not handed back yet
        try:
            while True:
                taken = take()
                if status and taken:
                    status.total += taken
                cap = count if limit is None else limit()
                while heap and len(pending) < cap:
                    _, number, item = heapq.heappop(heap)
                    pending[_submit(pool, function, number, item, status)] = (number, item)
                if ready:
                    item, future = ready.pop(0)
                    yield item, future.result()
                    continue
                if not pending:
                    return
                # under the scheduler a short wait, so a raised allowance starts more units at once
                done, _ = wait(list(pending), timeout=None if limit is None else _grow_seconds(),
                               return_when=FIRST_COMPLETED)
                for future in sorted(done, key=lambda f: pending[f][0]):
                    ready.append((pending.pop(future)[1], future))
        finally:
            for future in pending:
                future.cancel()
            if status:
                status.close()


def _submit(pool, function, index, item, status):
    """One task of a completed or governed map, counted for the stage pool and shown to the supervisor."""
    _watch_idle_workers(pool)
    future = pool.submit(function, item)
    _count_task()
    if status:
        status.submit(index, item)
        future.add_done_callback(lambda _f: status.finish(index))
    return future


# Idle workers end when a stage's allowance falls (BUILD-POOL-MEMORY-PEAK-48). A pool's worker processes stay alive
# between units and keep the memory they reached (Python does not hand freed heap back, and module memos stay), so a
# cut of the allowance stopped new units but freed nothing: the v0.0.48-dev2 build held chim and chim-room-batches at
# one worker each for over ten minutes at 42 of 44 GiB, 41 GiB of it the two parents and their idle ~0.75 GiB
# workers. Under the scheduler a watcher thread per worker pool ends the idle workers above the allowance once the
# pool has held more of them than allowed for _trim_after_seconds(); a running unit is never stopped, and new workers
# start on demand when the allowance grows again. Scheduling only (build_cache.SCHEDULING_UNITS): which process runs a
# unit never changes what it returns.

def _trim_after_seconds():
    """How long a pool may hold more live workers than its allowance before the idle ones end: longer than a
    rebalance between two stage starts, short against a memory cut that lasts minutes."""
    return 20.0


def _trim_poll_seconds():
    return 2.0


def _watch_stage_pool():
    """The idle-worker watcher of the running stage pool (called for every unit an ordered map submits, through the
    supervisor's status, tools/pool_status.py: ordered_map's own text keys every stage, so it is not edited)."""
    stage = active_stage_pool()
    if stage is not None and stage.executor is not None:
        _watch_idle_workers(stage.executor)


def _watch_idle_workers(pool):
    """Start, once per worker pool and only under the scheduler (its allowance file), the thread that ends the pool's
    idle workers above the stage's allowance (_trim_idle_loop)."""
    path = os.environ.get(ALLOWANCE_ENV)
    if not path or getattr(pool, '_aw_idle_watch', None) is not None or not _can_retire(pool):
        return
    import threading
    import weakref
    watcher = threading.Thread(target=_trim_idle_loop, args=(weakref.ref(pool), path), daemon=True,
                               name='aw-idle-workers')
    pool._aw_idle_watch = watcher
    watcher.start()


def _can_retire(pool):
    """Whether POOL is a process pool whose idle workers _retire_idle can end: the worker loop and executor fields of
    Python 3.11 and later (3.12 in the builder images); anything else keeps its workers, as before."""
    import concurrent.futures.process as process
    return (sys.version_info >= (3, 11) and isinstance(pool, ProcessPoolExecutor)
            and hasattr(process, '_sendback_result') and hasattr(pool, '_idle_worker_semaphore')
            and isinstance(getattr(pool, '_processes', None), dict)
            and isinstance(getattr(pool, '_pending_work_items', None), dict))


def _trim_idle_loop(reference, path):
    """Watcher thread of one worker pool: every _trim_poll_seconds() it compares the pool's live worker processes with
    the stage's allowance (the scheduler's file at PATH) and its units in flight; when the pool has held more workers
    than both for _trim_after_seconds(), it ends the idle ones (_retire_idle) and says so. Ends with the pool."""
    over_since = None
    while True:
        time.sleep(_trim_poll_seconds())
        pool = reference()
        if pool is None or getattr(pool, '_shutdown_thread', False) or getattr(pool, '_broken', False):
            return
        try:
            allowed = max(1, int(Path(path).read_text().strip()))
        except (OSError, ValueError):
            del pool
            continue
        processes, work = pool._processes, pool._pending_work_items
        if processes is None or work is None:
            return
        live, busy = len(processes), len(work)
        keep = max(allowed, busy)
        now = time.monotonic()
        if live <= keep:
            over_since = None
        elif over_since is None:
            over_since = now
        elif now - over_since >= _trim_after_seconds():
            ended = _retire_idle(pool, live - keep)
            if ended:
                print('[pool] %d idle worker process(es) ended: %d alive for an allowance of %d with %d unit(s) in '
                      'flight; their memory goes back to the machine, new workers start when the allowance grows '
                      '(BUILD-POOL-MEMORY-PEAK-48)' % (ended, live, allowed, busy), flush=True)
            over_since = None
        del pool


def _retire_idle(pool, count):
    """End COUNT idle worker processes of POOL: each takes one _retire_worker task (only an idle worker reads the
    pool's call queue), hands back its result marked as a worker exit (the way a worker of max_tasks_per_child leaves)
    and exits; the pool removes it and starts a new one only when it needs one. Returns the tasks submitted."""
    semaphore = pool._idle_worker_semaphore

    def settle(future):
        # the pool counts idle workers on a semaphore: the exit path takes one more than it gave, so the exit of a
        # retired worker gives it back here (this callback runs before the pool's own count, in its manager thread)
        if not future.cancelled() and future.exception() is None and future.result() is True:
            semaphore.release()
    ended = 0
    for _ in range(int(count)):
        try:
            future = pool.submit(_retire_worker)
        except RuntimeError:           # shut down or broken meanwhile
            break
        future.add_done_callback(settle)
        ended += 1
    return ended


def _retire_worker():
    """Pool worker task of _retire_idle: hand back this task's result as a worker exit and end this process. Returns
    False (the worker stays) when the caller is not the Python 3.11+ worker loop it expects."""
    import concurrent.futures.process as process
    names = sys._getframe(1).f_locals
    call_item, results = names.get('call_item'), names.get('result_queue')
    if call_item is None or results is None or not hasattr(call_item, 'work_id'):
        return False
    process._sendback_result(results, call_item.work_id, result=True, exit_pid=os.getpid())
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


# Chunks of small units (BUILD-POOL-TINY-UNITS-48). A pool task costs the parent its pickling (one feeder thread for
# the whole pool) and a round trip; with units of a tenth of a second, or units that each carry the same large input,
# the parent could not keep the pool fed: the v0.0.48-dev2 chim stage ran 579 queued units of 0.1 s at 3.75 of 24
# cores and the heap gate's 1,392 position slices (each pickled with its whole frame's arrays) at 4.5 of 24.
# completed_map now hands out guided chunks: after the first wave of single units has measured the unit time, each
# task takes up to the units left divided by _chunks_per_worker() tasks per worker, and no more than
# _chunk_seconds() of work, so chunks shrink to single units in the tail. One task pickles its chunk at once (a frame's
# arrays shared by its slices go once). Every unit still runs FUNCTION(item) and yields its own result as before; a
# unit's failure ends the map as before, after the results of the units before it in its chunk.
# AMIWIND_POOL_CHUNKS=off keeps one task per unit (the method before v0.0.48). Scheduling only
# (build_cache.SCHEDULING_UNITS; the variable is in build_cache.IGNORED_ENV).

def _chunks_on():
    return os.environ.get('AMIWIND_POOL_CHUNKS', 'on') != 'off'


def _chunks_per_worker():
    """Guided chunking: a chunk takes the units left divided by this many tasks per worker."""
    return 4


def _chunk_seconds():
    """The most measured work one chunk takes (seconds), so a chunk of slow units stays short (and a lowered
    allowance still takes effect within seconds). Measured on the v0.0.48-dev2 world: units of about 1 s (the zone
    walk's routes) gain nothing from chunks and lose in the tail at a 10 s cap (74 s -> 84 s); the heap gate's 0.1 s
    slices gain at any cap."""
    return 2.0


def _chunk_plan(total):
    """The chunk state of one map of TOTAL units (None: a generator of unknown length, never chunked)."""
    return {'on': _chunks_on(), 'left': total, 'units': 0, 'seconds': 0.0, 'chunks': 0, 'chunked': 0, 'largest': 1}


def _chunk_size(state, cap):
    """Units in the next task: 1 until the first wave of CAP single units has measured the unit time, then the guided
    share of the units left, capped by _chunk_seconds() of measured work."""
    if not state['on'] or state['left'] is None or state['units'] < max(1, cap):
        return 1
    guided = -(-state['left'] // (_chunks_per_worker() * max(1, cap)))
    per_unit = state['seconds'] / state['units']
    by_time = int(_chunk_seconds() / per_unit) if per_unit > 0 else guided
    return max(1, min(guided, by_time))


def _submit_chunk(pool, function, batch, status, state):
    """One task of completed_map: a single unit (_submit, as before) or a chunk of units (_chunk_call)."""
    if state['left'] is not None:
        state['left'] -= len(batch)
    started = time.monotonic()
    if len(batch) == 1:
        index, item = batch[0]
        future = _submit(pool, function, index, item, status)
        future._aw_chunk = None
    else:
        _watch_idle_workers(pool)
        future = pool.submit(_chunk_call, function, [item for _, item in batch])
        _count_task()
        future._aw_chunk = len(batch)
        state['chunks'] += 1
        state['chunked'] += len(batch)
        state['largest'] = max(state['largest'], len(batch))
        if status:
            first, count = batch[0][0], len(batch)
            status.submit_many(first, batch[0][1], count)
            future.add_done_callback(lambda _f: status.finish_many(first, count))
    future._aw_batch = batch                       # sent out again if its worker is lost (completed_map)

    def timed(_future, units=len(batch)):
        state['units'] += units
        state['seconds'] += time.monotonic() - started
    future.add_done_callback(timed)
    return future


def _chunk_call(function, items):
    """Pool worker: FUNCTION over a chunk of ITEMS, in order: [('ok', result) ...], ending at the first failure with
    ('error', exception, traceback text)."""
    out = []
    for item in items:
        try:
            out.append(('ok', function(item)))
        except BaseException as error:
            import traceback
            out.append(('error', error, traceback.format_exc()))
            break
    return out


def _chunk_results(future):
    """(results, error or None) of one finished task of completed_map, a single unit or a chunk."""
    try:
        value = future.result()
    except BaseException as error:
        return [], error
    if getattr(future, '_aw_chunk', None) is None:
        return [value], None
    values = []
    for outcome in value:
        if outcome[0] == 'ok':
            values.append(outcome[1])
            continue
        error = outcome[1]
        from concurrent.futures.process import _RemoteTraceback
        error.__cause__ = _RemoteTraceback(outcome[2])
        return values, error
    return values, None


def _chunk_report(state, label):
    """One line when a map handed out chunks (no silent scheduling)."""
    if state['chunks']:
        print('[pool] %s: %d small units went out in %d chunks of up to %d (about %.2f s a unit), the rest one by one '
              '(BUILD-POOL-TINY-UNITS-48)' % (label, state['chunked'], state['chunks'], state['largest'],
                                              state['seconds'] / max(1, state['units'])), flush=True)


def governed_map(function, items, jobs=None, unit_mib=None, label='pool', cost=None, item_mib=None):
    """completed_map whose units in flight follow the container's memory and CPU quota while it runs
    (tools/resource_plan.py MemoryGovernor, fixlist A9): at most `jobs` (and the stage's allowance), and no more units
    of about UNIT_MIB each than the memory holds now, re-read every 30 s between tasks. A throttled map grows back
    when memory frees up (another container stopped, a raised lease) and stops handing out units when memory gets
    tight; a running unit is never stopped. Every change is printed with its reason. A new function of its own, so
    the stages that use completed_map keep their keys.

    ITEM_MIB (item -> MiB): each unit is admitted at its own size (BUILD-CHIM-SERIAL-SECTIONS-44): units start while
    the memory room holds them beside the units in flight, largest first; a larger unit at the head that does not fit
    yet keeps its room reserved, so smaller units fill only what is left over and the head starts when enough frees
    up. The count still follows the live allowance (grows when the scheduler raises it). Without ITEM_MIB every unit
    counts as UNIT_MIB (the method before v0.0.44)."""
    count = resolve_jobs(jobs)
    size, limit = _throttle(count)
    from resource_plan import governor_for
    # under the scheduler the pool is sized for the budget and follows the live allowance (_throttle): the memory
    # governor plans for that ceiling, not the launch count, or it never lets the pool grow past it
    # (BUILD-CHIM-STAIR-JOBS-AT-LAUNCH-42)
    governor = governor_for(size if limit is not None else count, unit_mib, label)
    if size == 1 or governor is None:
        yield from completed_map(function, items, jobs, **({'cost': cost} if cost is not None else {}))
        return
    import pool_status
    status = pool_status.watch(label, items)
    items = _by_cost(items, cost)
    stage = active_stage_pool()
    if item_mib is not None:
        yield from _sized_map(function, list(items), size, limit, governor, item_mib, status, stage, label)
        return
    with worker_environment(), _map_pool(size) as pool:
        pending = set()

        def refill():
            while True:
                cap = governor.limit(len(pending))
                if limit is not None:
                    cap = min(cap, limit())
                if len(pending) >= cap:
                    return
                try:
                    index, item = next(items)
                except StopIteration:
                    if status:
                        status.end_of_input()
                    return
                pending.add(_submit(pool, function, index, item, status))

        try:
            refill()
            while pending:
                # a short wait: a raised allowance or freed memory starts more units at once, not at the next finish
                done, pending = wait(pending, timeout=max(0.05, min(governor.interval, _grow_seconds())),
                                     return_when=FIRST_COMPLETED)
                results = [future.result() for future in done]
                refill()
                yield from results
        finally:
            for future in pending:
                future.cancel()
            if status:
                status.close()
    if stage is not None and governor.changes:
        print('[pool] %s: %d worker change(s) while it ran' % (label, len(governor.changes)), flush=True)


def _sized_map(function, queue, size, limit, governor, item_mib, status, stage, label):
    """governed_map with a size per unit (item_mib): QUEUE [(index, item)] largest first."""
    queue = [(index, item, float(item_mib(item))) for index, item in queue]
    if status and not queue:
        status.end_of_input()
    started = {'units': 0, 'peak': 0, 'held': 0}
    with worker_environment(), _map_pool(size) as pool:
        pending = {}

        def refill():
            while queue:
                cap = size if limit is None else min(size, limit())
                if len(pending) >= cap:
                    return
                flight = sum(pending.values())
                head = queue[0][2]
                pick = None
                for k, (_, _, mib) in enumerate(queue):
                    # the head first; a smaller unit only in the room left beside the head's reservation
                    if governor.admits(flight, mib, len(pending), 0.0 if k == 0 else head):
                        pick = k
                        break
                if pick is None:
                    started['held'] += 1
                    return
                index, item, mib = queue.pop(pick)
                pending[_submit(pool, function, index, item, status)] = mib
                started['units'] += 1
                started['peak'] = max(started['peak'], len(pending))
                if not queue and status:
                    status.end_of_input()

        try:
            refill()
            while pending:
                done, _ = wait(list(pending), timeout=max(0.05, min(governor.interval, _grow_seconds())),
                               return_when=FIRST_COMPLETED)
                results = []
                for future in done:
                    pending.pop(future)
                    results.append(future.result())
                refill()
                yield from results
        finally:
            for future in pending:
                future.cancel()
            if status:
                status.close()
    print('[pool] %s: %d units sized one by one, up to %d at once (of %d workers)%s' % (
        label, started['units'], started['peak'], size,
        '; a larger unit waited for memory %d time(s)' % started['held'] if started['held'] else ''), flush=True)


# Scene stages copy or mutate their predecessor's tree. Keep that chain ordered;
# only independent branches may overlap. Image assembly waits for every branch.
DEPENDENCIES = {
    'setup': (), 'terrain': ('setup',), 'scenery': ('terrain',),
    'scene': ('scenery',), 'bsp': ('scene',), 'npcs': ('bsp',),
    'hands': ('npcs',), 'interior': ('hands',),
    'dialogue-lookup': (), 'intro': ('interior',),
    'census': ('intro',), 'area': ('census',), 'balmora': ('area',),
    'balmora-interiors': ('balmora',), 'door-audio': ('balmora-interiors',), 'character': ('door-audio',),
    'reading': ('character',), 'opening-references': ('reading',),
    'world-survey': (), 'world-ui': ('opening-references', 'world-survey'),
    'npc-gallery': ('census',),
    'actor-contact': ('world-ui',), 'world-terrain': ('actor-contact', 'npc-gallery'),
    'world-scenery-assets': (),
    # Seam-tear gate over every mesh the static converters reduce (MESH-LOD-OPEN-SEAMS-33).
    'seam-audit': (),
    'world-scenery': ('world-terrain', 'world-scenery-assets'),
    # Census rewrites intro-scene/id1/gfx/palette.lmp (BUILD-PALETTE-RACE-32).
    'world-flora-assets': ('census',),
    'world-flora': ('world-terrain', 'world-scenery', 'world-flora-assets'),
    'hand-catalog': ('census',),
    'harvest': ('census',),
    # The CHIM world (--builder chim) reads the census palette too.
    'chim': ('census',),
    # The tracker data of the CHIM world (BUILD/toolkit), its own stage (BUILD-CHIM-KEY-UNDERDECLARED-35).
    'cell-progress': ('chim',),
    'media': (), 'music': (), 'engine': (),
    # The compiled game scripts index the media catalogue's files and the soundtrack's tracks (no audio copied).
    'mwscript': ('media', 'music'),
    # The focus table (FOCUS-BOX-58): the game data only.
    'focus': (),
    # The book texts (BOOK-READER-58): the game data only.
    'books': (),
    # The items index (ITEMS-INDEX-57): the game data only; a build output, no stage reads it.
    'items-index': (),
    # The Toolkit Map (tools/game_map.py stage, docs/TOOLKIT_MAP.md): the game data only; a build output for the
    # Toolkit, no stage reads it, and it never fails the build.
    'game-map': (),
    # The class questions (CHARGEN-CENSUS-57): the install's Morrowind.ini only.
    'chargen': (),
    # The item model table (ITEM-WORLD-MODELS-58): the game data and the census palette.
    'item-models': ('census',),
    # The player bodies (tools/player_view_stage.py, BUILD-RISKY-STAGES-FIRST-63): the game data and the census palette.
    'player-view': ('census',),
    'image': ('world-terrain', 'world-scenery', 'npc-gallery', 'music', 'media', 'engine', 'dialogue-lookup'),
    'dry-run-image': ('engine',),
}


# BUILD-RISKY-STAGES-FIRST-63: the stages most likely to fail a build late (the bakes whose rules change most) start
# first among the stages ready at the same moment, so a failure shows in minutes, not after the world. The player
# view depends on no world stage (DEPENDENCIES): it starts right after the census, beside the world.
RISK_FIRST = ('player-view', 'actor-library')
# Stages that build the world (a risky stage that needs none of them must never wait for one).
WORLD_STAGES = ('world-terrain', 'world-scenery', 'world-flora', 'chim', 'cell-progress', 'chim-room-batches',
                'chim-interiors')
WORLD_PREFIXES = ('chim-town-', 'chim-rooms-')


# BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72: a stage that reads only named files of some of its dependencies starts
# before them when this build takes them from an earlier run: on copies of those files out of their reuse plan
# (RUN/profile/reuse-plan.json: the earlier run's file, its SHA-256 checked; the folder of the copies is laid out as the
# run). The v0.0.72-dev7 build's actor library waited 28.7 minutes for the CHIM towns, reused on the condition that the
# CHIM world wrote the same files again, while it reads only their residents.json. Its result is HELD: it is not passed
# (no stage after it starts), its output record is not reusable and its build-state status is 'held', until each of
# those dependencies has passed in this build. Then the files the dependency wrote are compared with the copies the
# stage was given: the same bytes (or absent both times) release it; any difference runs it again on the dependency's
# own files, its first output moved aside to RUN/profile/early-superseded/<stage>-<attempt>/ (never deleted). The
# dependencies' reuse condition is checked as before (build_cache.apply_stage). Read by the scheduler
# (execute_parallel, early_plan) and by the reader (tools/actor_library.py town_cast: ENV names the folder of the copies).
#   from:  the dependencies whose files may come early (a name prefix); every other dependency must have passed
#   files: the files of each such dependency the stage reads (relative to the dependency's folder in the run)
#   env:   the variable that names the folder of the copies, set for that stage alone
#   out:   the stage's output folder in the run (what is moved aside when it must run again)
#   firm_checks: the checks right after the stage (tools/build_preflight.py EARLY_CHECKS, after:<stage>) whose verdict
#          those files cannot change: their problems stop the build on the held result at once
#   firm_kinds: {check: model kind}: a check that judges models of several kinds (its verdicts in
#          RUN/<rows>/<stage>.json); its problems stop the build at once when a model of that kind fails it
# For the actor library: the creature models (creature-library.json, id1/progs/c_*) come from the master alone
# (tools/actor_library.py plan(): the creature meshes, their scales and corpses; the towns' residents and cast choose
# only the NPC records, tests/test_build_early_reads.py), so the whole-model and outdoor-creature checks, and the
# outer-hull check on a creature model, judge what the towns' files cannot change. The other problems (an NPC model)
# wait for the towns: the same files stop the build with them, other files run the stage again and judge its new output.
EARLY_READS = {
    'actor-library': {'from': 'chim-town-', 'files': ['residents.json'], 'env': 'AMIWIND_EARLY_INPUTS',
                      'out': 'actor-library', 'firm_checks': ['whole-models', 'outdoor-creature-models'],
                      'firm_kinds': {'actor-outer-hull': ['outer-hull', 'creature']}},
}


def after_problems(name, run, metadata=None):
    """[problem] of the checks registered to run the moment stage NAME has passed in this build (tools/build_preflight.py
    EARLY_CHECKS, phase after:NAME), each starting with its check's name; [] for a stage this build took from an earlier
    run (its stored output was checked before the first stage, phase stored)."""
    reused = ((metadata or {}).get('stage_cache') or {}).get('reused') or {}
    if name in reused:
        return []
    import build_preflight
    return build_preflight.after_stage_problems(name, run, log=lambda line: print(line, flush=True))


def checks_failed(name, problems):
    """The text a build stops with when the checks after NAME found PROBLEMS."""
    return '%s passed, but the checks after it found %d problem(s):\n  %s' % (name, len(problems), '\n  '.join(problems))


def after_stage_checks(name, run, metadata=None):
    """The checks registered to run the moment stage NAME has passed in this build (tools/build_preflight.py
    EARLY_CHECKS, phase after:NAME; BUILD-IMAGE-CHECKS-EARLY-66), on its output, before the stages after it. A stage
    this build took from an earlier run is not checked here: its stored output was checked before the first stage
    (phase stored). Raises RuntimeError naming every problem; the stage stays passed, so a build again after the fix
    takes its output and checks it before its first stage."""
    problems = after_problems(name, run, metadata)
    if problems:
        raise RuntimeError(checks_failed(name, problems))


def early_files(name, dependency):
    """The run-relative files of DEPENDENCY that the early reader NAME reads (EARLY_READS)."""
    return ['%s/%s' % (dependency, file) for file in EARLY_READS[name]['files']]


def early_plan(name, dependencies, passed, run, metadata, plans):
    """(plan, why) of starting stage NAME before some of its dependencies (EARLY_READS): plan {'waiting': [the
    dependencies not passed yet], 'files': {run-relative file: {'source', 'sha256', 'pool'}}}, every file of every early
    dependency: a passed one's own file in the run (its SHA-256 taken when it is copied), a reused one's stored file of
    its reuse plan PLANS (the earlier run's, its recorded SHA-256), None for a file the dependency does not write. None
    and the reason when NAME cannot start yet: another dependency has not passed, every early dependency has passed
    (it is plainly ready), or one of them runs in this build (no reuse plan, or its reuse was refused: its files are
    new). Reads only; nothing is copied (copy_early_inputs)."""
    spec = EARLY_READS.get(name)
    if spec is None:
        return None, 'not an early reader'
    reused = ((metadata or {}).get('stage_cache') or {}).get('reused') or {}
    if name in reused:
        # its reuse step checks the stages before it that run in this build (build_cache.apply_stage): it waits
        return None, 'taken from an earlier run'
    deps = list(dependencies.get(name) or ())
    early = [d for d in deps if d.startswith(spec['from'])]
    others = [d for d in deps if d not in early and d not in passed]
    if others:
        return None, 'waits for ' + ', '.join(others)
    waiting = [d for d in early if d not in passed]
    if not waiting:
        return None, 'every dependency has passed'
    fallback = Path(run) / 'profile' / 'reuse-fallback'
    files = {}
    for dep in early:
        plan = None
        if dep not in passed:
            plan = (plans or {}).get(dep)
            if dep not in reused or not isinstance(plan, dict) or not plan.get('from') or 'files' not in plan:
                return None, '%s runs in this build (no reuse plan)' % dep
            if (fallback / f'{dep}.txt').is_file():
                return None, '%s runs again in this build (its reuse was refused)' % dep
        for relative in early_files(name, dep):
            if plan is None:
                path = Path(run) / relative
                files[relative] = {'source': str(path) if path.is_file() else None, 'sha256': None, 'pool': None}
                continue
            row = plan['files'].get(relative)
            files[relative] = ({'source': None, 'sha256': None, 'pool': None} if row is None else
                               {'source': str(Path(plan['from']) / relative), 'sha256': row['sha256'],
                                'pool': plan.get('pool') if plan.get('mode') == 'pool' else None})
    return {'waiting': waiting, 'files': files}, ''


def copy_early_inputs(plan, folder):
    """Copy the files of PLAN (early_plan) into FOLDER, laid out as the run, read-only, each one's SHA-256 checked
    against its record (the earlier run's file, else the storage pool's object of that SHA-256); {run-relative file:
    SHA-256, or None for a file the dependency does not write}. Raises OSError or ValueError when a copy is missing or
    differs from its record (the stage then waits for its dependencies as before)."""
    import build_cache
    given = {}
    for relative, row in sorted(plan['files'].items()):
        if row['source'] is None:
            given[relative] = None
            continue
        target = Path(folder) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = row['sha256'] or build_cache.sha256_file(row['source'])
        sources = [Path(row['source'])]
        if row.get('pool'):
            import storage_pool
            sources.append(Path(storage_pool.object_path(row['pool'], digest)))
        for at, source in enumerate(sources):
            try:
                os.replace(build_cache._copy_verified(source, target, digest, 0o444, False), target)
                break
            except (OSError, ValueError):
                if at == len(sources) - 1:
                    raise
        given[relative] = digest
    return given


def run_digest(run, relative):
    """The SHA-256 of RUN/RELATIVE, or None when there is no such file."""
    import build_cache
    path = Path(run) / relative
    return build_cache.sha256_file(path) if path.is_file() else None


def firm_problems(name, run, problems):
    """The PROBLEMS of the checks right after the held early result of NAME that the files it started on cannot change
    (EARLY_READS firm_checks; firm_kinds: the check's verdict record names a failing or worse model of that kind):
    they stop the build at once. A problem of any other check or model waits for the files to be confirmed."""
    spec = EARLY_READS[name]
    firm = []
    for problem in problems:
        check = problem.split(': ', 1)[0]
        if check in spec.get('firm_checks', ()):
            firm.append(problem)
        elif check in spec.get('firm_kinds', {}) and firm_models(name, run, *spec['firm_kinds'][check]):
            firm.append(problem)
    return firm


def firm_models(name, run, rows, kind):
    """The models of KIND that the stop of the verdict record RUN/ROWS/<NAME>.json names (tools/actor_hull_check.py
    judge): those worse than their baseline row, and in mode fail also those failing the check; sorted. A model that
    fails the check in another mode is not what stops the build (the v0.0.72-dev7 record lists 77 baselined creature
    models as failing while its stop named one worse model): it is left out, and so is everything when there is no
    record (the problem then waits for the files to be confirmed, never the other way round)."""
    try:
        record = json.loads((Path(run) / rows / ('%s.json' % name)).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    models = record.get('models') or {}
    bad = {key for key, row in models.items() if isinstance(row, dict) and row.get('verdict') == 'worse'}
    if record.get('mode') == 'fail':
        bad |= set(record.get('failing') or ())
    return sorted(key for key in bad if (models.get(key) or {}).get('kind') == kind)


def risk_first(ready, new=()):
    """READY [(position, (name, command))] in start order: NEW WORK FIRST (NEW-WORK-FIRST-66: NEW, the stages the
    resource plan found with no history, the new content of a build, whose failure would otherwise show hours in),
    then the RISK_FIRST stages, then the rest in plan order. Scheduling only: no stage's key or output changes."""
    new = set(new or ())
    return sorted(ready, key=lambda item: (item[1][0] not in new, item[1][0] not in RISK_FIRST, item[0]))


def world_stage(name):
    return name in WORLD_STAGES or name.startswith(WORLD_PREFIXES) or name == 'image'


def plan_skipped(metadata):
    """Stages a quick test build leaves out on purpose (the build receipt's
    excluded_content.skipped_stages, written by tools/build.py from
    tools/build_exclusions.py). This module never imports that table: stage code
    stays free of it, so the stage fingerprints do not depend on it."""
    return set(((metadata or {}).get('excluded_content') or {}).get('skipped_stages') or ())


def stage_dependencies(steps, skipped=()):
    """{stage: (stages it waits for)}. skipped: stages the plan leaves out on purpose
    (plan_skipped); they are no one's dependency."""
    names = [name for name, _ in steps]
    commands = {name: [str(part) for part in command] for name, command in steps}
    if len(set(names)) != len(names):
        raise ValueError('Build stage names must be unique')
    result = {}
    # Extra town imports (town-<id>: shipped towns by default, --extra-town
    # towns on request) extend the ordered scene chain after Balmora's
    # interiors; the chain continues from the last of them.
    towns = [name for name in names if name.startswith('town-')]
    # An AmiWind "MiniWind" Playtester Build (its image step says --miniwind) leaves
    # stages out (tools/miniwind.py): Balmora follows the census and the image waits
    # only for the stages the plan has.
    miniwind = any(name == 'image' and '--miniwind' in map(str, command) for name, command in steps)

    def passed_on(dep):
        # A stage a MiniWind scope leaves out of the ordered scene chain (the exterior
        # scope: balmora-interiors, door-audio) passes its own predecessors on.
        if dep in names or dep not in DEPENDENCIES:
            return (dep,)
        return tuple(d for parent in DEPENDENCIES[dep] for d in passed_on(parent))
    skipped = set(skipped) - set(names)
    for index, name in enumerate(names):
        deps = DEPENDENCIES.get(name, tuple(names[index - 1:index]))
        # Quick test builds (--exclude): a stage the plan skips is no one's dependency.
        deps = tuple(d for d in deps if d not in skipped)
        if name.startswith('chim-town-'):
            # A CHIM town (tools/chim_town.py) reads the CHIM world and the census palette; Seyda Neen also reads
            # the scene chain's complete town, which the area and opening-references stages finish last: their scene
            # entity list (SCENE/seyda-entities.json, BUILD-SEYDA-ENTITY-BUS-48; no .bsp is read).
            deps = ('chim', 'census', *(d for d in (('area', 'opening-references') if name == 'chim-town-seyda' else ())
                                        if d in names))
        # A CHIM town's legacy chain stage is not built (CHIM-LEGACY-CHAIN-33): the ordered
        # scene chain continues from its predecessor.
        deps = tuple(dict.fromkeys(d for dep in deps for d in
                                   (passed_on(dep) if dep == 'balmora' and dep not in names else (dep,))))
        if miniwind:
            # The plan's table only (pure data): stage code must not import tools/miniwind.py
            # (BUILD-MINIWIND-STAGE-CLOSURE-33).
            from miniwind_plan import DEPENDENCY_OVERRIDES, IMAGE_AFTER, omitted
            deps = DEPENDENCY_OVERRIDES.get(name, deps)
            if name == 'image':
                deps = (*(d for d in deps if not omitted(d)), *IMAGE_AFTER)
            else:
                deps = tuple(dict.fromkeys(d for dep in deps for d in passed_on(dep)))
        # An area build's reference closure (--exclude-unreferenced): its readers wait for it.
        if '--reference-closure' in commands[name] and 'reference-closure' in names:
            deps = (*deps, 'reference-closure')
        if name == 'door-audio' and towns:
            deps = (towns[-1],)
        # The sole optional branch requires an explicit builder opt-out.
        if "npc-gallery" not in names:
            deps = tuple(d for d in deps if d != "npc-gallery")
        if name == 'image' and 'world-flora' in names:
            deps = (*deps, 'world-flora')
        if name == 'image' and 'hand-catalog' in names:
            deps = (*deps, 'hand-catalog')
        if name == 'image' and 'harvest' in names:
            deps = (*deps, 'harvest')
        if name == 'image' and 'mwscript' in names:
            deps = (*deps, 'mwscript')
        if name == 'image' and 'focus' in names:
            deps = (*deps, 'focus')
        if name == 'image' and 'books' in names:
            deps = (*deps, 'books')
        if name == 'image' and 'chargen' in names:
            deps = (*deps, 'chargen')
        if name == 'image' and 'item-models' in names:
            deps = (*deps, 'item-models')
        # the actor library (--chim-actor-table on only) reads the census palette and the CHIM towns' residents
        if name == 'actor-library':
            deps = ('census', *(n for n in names if n.startswith('chim-town-')))
        if name == 'image' and 'actor-library' in names:
            deps = (*deps, 'actor-library')
        # the method copies of the A/B gallery (--actor-methods, test builds only; tools/actor_methods.py): the actor
        # library's output and its plan's inputs (the census palette, the CHIM towns' cast), and the resident stages
        # its command names (--residents RUN/<folder>: the stages that write the folder's residents,
        # actor_methods.RESIDENT_STAGES; imported here, not at the top, as this function is the planner's alone, so no
        # stage's key reaches the edit); the image installs it
        if name == 'actor-methods':
            from actor_methods import RESIDENT_STAGES
            waits = {stage for at, part in enumerate(commands[name][1:], 1) if commands[name][at - 1] == '--residents'
                     for stage in RESIDENT_STAGES.get(Path(part).name, (Path(part).name,))}
            deps = tuple(n for n in names if n in ('census', 'actor-library') or n.startswith('chim-town-')
                         or n in waits)
        if name == 'image' and 'actor-methods' in names:
            deps = (*deps, 'actor-methods')
        if name == 'image' and 'player-view' in names:
            deps = (*deps, 'player-view')
        # the talk pack (tools/talk_pack.py, NPC-TALK-MOUTH-STILL-69): the game data only; the image copies its file.
        # Here, not in DEPENDENCIES: this function is the planner's alone, so no stage's key reaches the edit.
        if name == 'talk':
            deps = ()
        if name == 'image' and 'talk' in names:
            deps = (*deps, 'talk')
        if name == 'image' and 'chim' in names:
            # the image installs every CHIM town's stage output and its rooms (BUILD-CHIM-ROOMS-IMAGE-RACE-36: the
            # image ran beside chim-rooms-vivec_city and read its record before it existed)
            deps = (*deps, 'chim', *(n for n in names if n.startswith(('chim-town-', 'chim-rooms-'))))
        # CHIM rooms (tools/chim/interior.py) read every room stage's work folders and the census palette; the image
        # installs them over the final room maps
        # interior rooms by batch (tools/chim_room_batches.py): the census palette and the scene chain's hand timings
        if name == 'chim-room-batches':
            # it reads the census palette and colormap and the hands stage's report (intro-scene/scene-ready.json,
            # written by the intro stage and by no later stage), never a scene map: the hand timings no longer come
            # out of seyda.bsp (BUILD-SEYDA-BSP-CARRIER-48), so it no longer waits for the stages that rewrite the
            # scene maps (BUILD-ROOM-BATCHES-SCENE-RACE-48's wait on area .. opening-references)
            deps = tuple(n for n in names if n == 'census')
        if name == 'chim-interiors':
            # and the harvest step's output: the rooms leave its plants out (CHIM-ROOM-HARVEST-DOUBLE-48)
            deps = tuple(n for n in names if n in ('census', 'area', 'interior', 'balmora-interiors', 'chim-room-batches',
                                                   'harvest')
                         or n.startswith(('town-', 'chim-rooms-')))
        if name == 'image' and 'chim-interiors' in names:
            deps = (*deps, 'chim-interiors')
        if name == 'image' and 'chim-room-batches' in names:
            deps = (*deps, 'chim-room-batches')
        # the CHIM world leaves out the harvest placements and adds the town flora (payload parity)
        if name == 'chim':
            deps = (*deps, *(d for d in ('harvest', 'world-flora-assets', 'world-survey') if d in names))
        # the module tribunal-mournhold (tools/build.py tribunal_mournhold_commands, MOURNHOLD-EXTERIOR-CELLS-66): its
        # data folder waits for nothing; its world reads that folder and the census palette; the image installs the
        # world and, with the scripts, reads the folder's receipt (--presented-receipt: the districts' doors, arrivals,
        # jail markers and PositionCell moves). No other stage waits for the module, and it waits for no world stage.
        if name == 'tribunal-mournhold-data':
            deps = ()
        if name == 'tribunal-mournhold':
            deps = tuple(d for d in ('census', 'tribunal-mournhold-data') if d in names)
        # (and the focus table and the placed item list: a district's placed things keyed outdoors, tools/build.py
        # TRIBUNAL_MOURNHOLD_READERS)
        if name in ('image', 'mwscript', 'focus', 'item-models') and 'tribunal-mournhold-data' in names:
            deps = (*deps, 'tribunal-mournhold-data')
        if name == 'image' and 'tribunal-mournhold' in names:
            deps = (*deps, 'tribunal-mournhold')
        # the tracker data counts the districts' world with the base world (TRACKERS-MOURNHOLD-NOT-COUNTED-67)
        if name == 'cell-progress':
            deps = (*deps, *(d for d in ('tribunal-mournhold-data', 'tribunal-mournhold') if d in names))
        # the module bloodmoon-solstheim (tools/bloodmoon_solstheim_module.py), the same shape: its data folder waits
        # for nothing; its world reads that folder and the census palette; the image installs the world and reads the
        # folder's master for the land's region names; the tracker data counts the world. No other stage waits for
        # the module, and it waits for no world stage.
        if name == 'bloodmoon-solstheim-data':
            deps = ()
        if name == 'bloodmoon-solstheim':
            deps = tuple(d for d in ('census', 'bloodmoon-solstheim-data') if d in names)
        # its second world, the recordless open sea of the map's box (SOL-SEA-CROSSING-68): the same inputs; the image
        # installs it after Solstheim's world (its frame maps are numbered on), so the image waits for both
        if name == 'bloodmoon-solstheim-sea':
            deps = tuple(d for d in ('census', 'bloodmoon-solstheim-data') if d in names)
        if name in ('image', 'cell-progress'):
            deps = (*deps, *(d for d in ('bloodmoon-solstheim-data', 'bloodmoon-solstheim', 'bloodmoon-solstheim-sea')
                             if d in names))
        # --chim-sol-test (tools/build.py chim_sol_test_commands, test images only): the image installs the test world
        # run/chim-sol and its tree copies as the store chimsol (--chim-sol-world, --chim-sol-alt), so it waits for those
        # stages (BUILD-CHIM-SOL-TEST-IMAGE-NO-WAIT-68: a resume whose other stages were all reused started the image
        # before chim-sol, which then had no glacier world to install)
        if name == 'image':
            deps = (*deps, *(d for d in ('chim-sol-data', 'chim-sol-trees', 'chim-sol', 'chim-sol-star') if d in names))
        if name == 'image' and 'seam-audit' in names:
            deps = (*deps, 'seam-audit')
        missing = set(deps) - set(names)
        if missing:
            raise ValueError(f'{name}: missing dependencies {sorted(missing)}')
        result[name] = deps
    return result


def budget_command(command, jobs):
    command = list(command)
    if '--jobs' in command:
        command[command.index('--jobs') + 1] = str(jobs)
    return command


def create_run(run, metadata):
    """Make the new run folder (refused when it exists: one run per name) and write the files the plan prepared
    for it before any stage (metadata '_run_files': {name: text}, e.g. world-manifest.json; never in a receipt)."""
    # the start-up's own status folder (tools/build_stall.py, status/) may already be there; anything else is refused
    if run.exists() and any(p.name != 'status' for p in run.iterdir()):
        raise FileExistsError(f'build run already exists: {run}')
    run.mkdir(parents=True, exist_ok=True)
    (run / 'logs').mkdir()
    for name, text in sorted(metadata.pop('_run_files', {}).items()):
        (run / name).write_text(text, encoding='utf-8', newline='\n')


def plan_argument_problems(steps):
    """[problem] of a stage plan whose commands cannot be written to build-state.json: an argument that is not a
    string (a Path appended to a command outside the builder's tool() helper), or a command that does not serialize.
    The build writes its plan to build-state.json when the first stage starts; a Path there stopped a build minutes
    in, after its stages had started (BUILD-NPCLOD-PATH-ARG-34, seen again with the module tribunal-mournhold's
    receipt option). [] for a plan of strings."""
    problems = []
    for name, command in steps:
        for index, part in enumerate(command):
            if not isinstance(part, str):
                problems.append('stage %s: argument %d (%r, after %r) is a %s, not a string'
                                % (name, index, str(part), str(command[index - 1]) if index else '', type(part).__name__))
    if not problems:
        try:
            json.dumps([[name, list(command)] for name, command in steps])
        except (TypeError, ValueError) as exc:
            problems.append('the stage plan does not serialize: %s' % exc)
    return problems


def state_text(receipt):
    """The text of build-state.json. A value that is not JSON (a path object in a record) is written as its text,
    never refused: the save that records a build's end must not fail, or the run's state reads "running" for a build
    that has ended (a build stopped by exactly such a save kept that state, and the stall watcher took it for a
    build at idle; BUILD-NPCLOD-PATH-ARG-34). The plan's own arguments are checked strictly before the first stage
    (require_plan_arguments)."""
    return json.dumps(receipt, indent=2, default=str) + '\n'


def require_plan_arguments(steps):
    """Stop before the first stage when the plan cannot be written to build-state.json (plan_argument_problems)."""
    problems = plan_argument_problems(steps)
    if problems:
        raise ValueError('The stage plan cannot be recorded (every command argument must be a string; '
                         'BUILD-NPCLOD-PATH-ARG-34):\n  ' + '\n  '.join(problems[:20]))


def execute_parallel(steps, run, metadata, root):
    require_plan_arguments(steps)
    dependencies = stage_dependencies(steps, plan_skipped(metadata))
    budget = int(metadata['compiler_jobs'])
    create_run(run, metadata)
    receipt = {**metadata, 'status': 'running', 'scheduler': 'bounded-dependencies-v1',
               'worker_budget': budget, 'steps': []}
    pending = list(enumerate(steps, 1))
    active = {}
    passed = set()
    start = time.monotonic()
    heartbeat = start

    def save():
        temporary = run / 'build-state.tmp'
        temporary.write_text(state_text(receipt))
        temporary.replace(run / 'build-state.json')

    def drain(state):
        # Separate logs stay authoritative; prefixes keep concurrent output legible.
        chunk = state['reader'].read(16384)
        if chunk:
            for line in chunk.splitlines():
                print(f"[{state['entry']['name']}] {line}", flush=True)

    def stop_children():
        for state in active.values():
            process = state['process']
            if process.poll() is None:
                end_process_tree(process, force=False)
        for state in active.values():
            process = state['process']
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                end_process_tree(process, force=True)
                process.wait()
            state['entry'].update(status='cancelled', elapsed_seconds=round(time.monotonic() - state['start'], 3))
            profile.finished(state['entry']['name'], state['entry'])
            drain(state)
            state['reader'].close()
            state['writer'].close()

    print(f'Parallel build: {budget} total workers; shared scene writes remain ordered.', flush=True)
    save()
    allowances = run / 'jobs'
    allowances.mkdir()

    def held(state):
        return state['allowance'] if state['parallel'] else 1

    def rebalance(waiting, incoming=0):
        """Share the budget again: serial stages hold one worker, running pooled
        stages split the rest evenly, leaving one worker for each ready stage
        still waiting (BUILD-SCHEDULER-JOBSHARE-32). Pools inside a stage follow
        its allowance file at their next task; tool threads keep their start value.

        `incoming` pooled stages about to start are counted in the split: the
        running stages shrink first and the shares of the incoming ones are
        returned, so a stage starts with its fair share instead of the one
        worker left free at that moment (BUILD-STAGE-START-SHARE-33: its map
        tool threads and pool decisions are taken from that start value)."""
        pooled = [s for s in active.values() if s['parallel']]
        count = len(pooled) + incoming
        if not count:
            return []
        serial = len(active) - len(pooled)
        share = max(count, guard.effective_budget() - serial - waiting)
        base, extra = divmod(share, count)
        values = [base + (1 if index < extra else 0) for index in range(count)]
        ordered = sorted(pooled, key=lambda s: s['start'])
        if not incoming:
            # the free-core checker: a stage with nothing queued keeps what it runs, the rest goes to the stages
            # with queued units (stage_watch.lend_shares, BUILD-STAGE-ALLOWANCE-STUCK-43)
            lent = lend_shares({s['entry']['name']: v for v, s in zip(values, ordered)}, watch.demand)
            values = [lent[s['entry']['name']] for s in ordered]
        for value, state in zip(values, ordered):
            state['share'] = value
            value = guard.cap(state['entry']['name'], value)   # memory guard (SchedulerGuard)
            if value != state['allowance']:
                state['allowance'] = value
                temporary = state['allowance_file'].with_suffix('.tmp')
                temporary.write_text(f'{value}\n')
                temporary.replace(state['allowance_file'])
                state['entry']['workers_now'] = value
                state['entry'].setdefault('worker_changes', []).append(
                    [round(time.monotonic() - start, 3), value])
        return values[len(pooled):]
    profile = build_profile.start(run, steps, metadata, dependencies)
    from resource_plan import SchedulerGuard   # key-neutral module (build_cache.INSTRUMENTATION_MODULES)
    guard = SchedulerGuard(budget, metadata.get('resource_plan_units'), parents=metadata.get('resource_plan_parents'))
    from resource_plan import alone_hold, tail_stages, TAIL_SECONDS
    alone_stages = list(metadata.get('resource_plan_alone') or ())
    heavy_stages = list(metadata.get('resource_plan_heavy') or ())
    alone_said = [()]
    tail_since, tail_said = {}, [()]
    # live supervisor (key-neutral modules): free cores to queued work, underuse named (BUILD-STAGE-ALLOWANCE-STUCK-43)
    from stage_watch import StageWatch, lend_shares
    import build_digest
    watch = StageWatch(run)

    def digest():
        try:
            build_digest.update(run, receipt, watch, now_seconds=time.monotonic() - start)
        except Exception as exc:          # the summary never fails a build
            print('[summary] not updated: %s' % exc, flush=True)

    # Early readers (EARLY_READS, BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72): {stage: its row while it is early: 'item',
    # 'folder' of the copies, 'given' {file: SHA-256 or None}, 'waiting' (dependencies not confirmed yet), 'state'
    # (ready, running, held, failed), 'failure' (the stop it holds), 'entry'}; NO_EARLY: stages that wait as before.
    early, no_early, plans_read = {}, set(), []

    def reuse_plans():
        if not plans_read:
            import build_cache
            try:
                plans_read.append(json.loads((run / 'profile' / build_cache.PLAN_NAME).read_text()))
            except (OSError, ValueError):
                plans_read.append({})
        return plans_read[0]

    def start_early(item):
        """True when ITEM's stage may start now on stored copies of its early dependencies' files (copied here)."""
        name = item[1][0]
        if name not in EARLY_READS or name in no_early:
            return False
        if name in early:
            return early[name]['state'] == 'ready'    # copied, not started yet (no room at that moment)
        plan, _ = early_plan(name, dependencies, passed, run, metadata, reuse_plans())
        if plan is None:
            return False
        folder = run / 'profile' / 'early-inputs' / name
        try:
            given = copy_early_inputs(plan, folder)
        except (OSError, ValueError) as exc:
            no_early.add(name)
            print(f"Scheduler: {name} waits for {', '.join(plan['waiting'])}: their stored files are not usable "
                  f"({exc})", flush=True)
            return False
        early[name] = {'item': item, 'folder': folder, 'given': given, 'waiting': set(plan['waiting']),
                       'state': 'ready', 'failure': None, 'entry': None}
        return True

    def hold_result(name, state, code):
        """An early stage ended while dependencies it started early on have not passed: its result is held."""
        row, entry = early[name], state['entry']
        waiting = ', '.join(sorted(row['waiting']))
        if code:
            row.update(state='failed', failure=f"{name} failed. Earlier results are retained. Read {entry['log']}; "
                                               'use a new --name after fixing the problem.')
            print(f'Scheduler: {name} failed on the stored files of {waiting}; the failure stops the build when they '
                  'pass with the same files, other files run it again on them', flush=True)
            save()
            return
        row['state'] = entry['status'] = 'held'
        print(f"Completed {name} on the stored files of {waiting}: {entry['elapsed_seconds']:.1f}s; held (no stage "
              'after it starts) until they pass with the same files', flush=True)
        save()
        problems = after_problems(name, run, metadata)
        if problems:
            firm = firm_problems(name, run, problems)
            if firm:
                raise RuntimeError(checks_failed(name, problems) + '\n  (%d of them cannot depend on the files of %s '
                                   'it started on: the build stops now)' % (len(firm), waiting))
            row['failure'] = checks_failed(name, problems)
            print(f'Scheduler: the checks after {name} found {len(problems)} problem(s) that the files of {waiting} '
                  'can change; they stop the build when those pass with the same files', flush=True)

    def release(name):
        """Every dependency NAME started early on has passed with the files it was given."""
        row = early.pop(name)
        if row['failure']:
            raise RuntimeError(row['failure'] + f'\n  (judged once its early files were confirmed: {name} started on '
                                                'the same files its dependencies wrote)')
        entry = row['entry']
        entry['status'] = 'passed'
        entry.pop('early_held', None)
        entry['early_released_seconds'] = round(time.monotonic() - start, 3)
        profile.release(name)
        passed.add(name)
        print(f'Released {name}: the stages it started early on wrote the same files', flush=True)
        save()

    def supersede(name, reason):
        """NAME started on files a dependency then wrote otherwise: its run ends (or its result is dropped), its output
        and log are moved aside (RUN/profile/early-superseded/<stage>-<attempt>/, never deleted) and it waits for its
        dependencies as before."""
        import build_cache
        row = early.pop(name)
        entry, spec = row['entry'], EARLY_READS[name]
        state = active.pop(name, None)
        if state is not None:
            process = state['process']
            if process.poll() is None:
                end_process_tree(process, force=False)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    end_process_tree(process, force=True)
                    process.wait()
            drain(state)
            state['reader'].close()
            state['writer'].close()
            guard.untrack(name)
            guard.at = None
            watch.finished(name)
            entry.update(status='superseded', elapsed_seconds=round(time.monotonic() - state['start'], 3))
            profile.finished(name, entry)
        else:
            entry['status'] = 'superseded'
        manifest = build_cache.load_manifest(run, name) or {}
        outside = [path for field in ('files', 'links', 'deleted') for path in (manifest.get(field) or ())
                   if not path.startswith(spec['out'] + '/')]
        if outside:
            raise RuntimeError(f'{name} must run again ({reason}), but its first run changed files outside '
                               f"{spec['out']} ({', '.join(outside[:3])}): start a new build")
        attempt = 1 + sum(1 for e in receipt.get('early_superseded', ()) if e.get('name') == name)
        folder = run / 'profile' / 'early-superseded' / f'{name}-{attempt}'
        folder.mkdir(parents=True)
        log = Path(entry['log'])
        # its output, its log and its read trace (appended to by every process of a run: the next run starts its own)
        reads = build_profile.reads_path(run / 'profile' / 'stages' / f'{row["item"][0]:02}-{name}.json')
        for source in (run / spec['out'], log, reads):
            if source.exists():
                os.replace(source, folder / source.name)
        profile.forget(name, folder)
        entry.update(superseded=reason, moved_to=str(folder), log=str(folder / log.name))
        (folder / 'early-inputs.json').write_text(json.dumps({'stage': name, 'given': row['given'], 'reason': reason},
                                                             indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                                  newline='\n')
        receipt['steps'].remove(entry)
        receipt.setdefault('early_superseded', []).append(entry)
        pending.append(row['item'])
        pending.sort(key=lambda item: item[0])
        no_early.add(name)
        print(f'Scheduler: {name} runs again: {reason}; its first output is in {folder}', flush=True)
        save()

    def confirm_early(dependency):
        """DEPENDENCY has passed: each early stage that started on stored copies of its files is compared with them."""
        for name, row in list(early.items()):
            if dependency not in row['waiting']:
                continue
            if row['state'] == 'ready':
                # copied but not started yet: planned again (start_early), with this dependency's own files
                early.pop(name)
                continue
            changed = [relative for relative in early_files(name, dependency)
                       if run_digest(run, relative) != row['given'].get(relative)]
            if changed:
                supersede(name, f"{dependency} wrote {', '.join(changed)} other than the stored copy it started on")
                continue
            row['waiting'].discard(dependency)
            if row['entry'] is not None:
                row['entry']['early_waiting'] = sorted(row['waiting'])
            print(f"Scheduler: {dependency} wrote the same {', '.join(EARLY_READS[name]['files'])} {name} started on",
                  flush=True)
            if not row['waiting'] and row['state'] in ('held', 'failed'):
                release(name)
    try:
        while pending or active:
            ready_names = {item[1][0] for item in pending if set(dependencies[item[1][0]]) <= passed}
            ready = risk_first([item for item in pending if item[1][0] in ready_names
                                or (EARLY_READS and start_early(item))], metadata.get('resource_plan_new'))
            if alone_stages:
                # BUILD-CHIM-POOL-MEMORY-THROTTLE-59: a stage the plan runs alone gets the memory without the other
                # memory-heavy stages; they wait and run at full width after it
                # a running heavy stage down to its last one or two units (its pools' live status, never its plan
                # estimate) no longer keeps the alone stage waiting (resource_plan.tail_stages)
                tail = tail_stages({n: watch.demand.get(n) for n, s in active.items() if s['parallel']},
                                   tail_since, time.monotonic())
                waiting = [item[1][0] for item in ready if item[1][0] in alone_stages]
                released = tuple(sorted(n for n in tail if n in heavy_stages and n not in alone_stages)) \
                    if waiting else ()
                if released and released != tail_said[0]:
                    print('Scheduler: %s %s down to one or two running units with none queued for %d s or more: %s '
                          'no longer waits for %s' % (', '.join(released), 'is' if len(released) == 1 else 'are',
                                                      TAIL_SECONDS, ', '.join(waiting),
                                                      'it' if len(released) == 1 else 'them'), flush=True)
                tail_said[0] = released
                hold, order = alone_hold([item[1][0] for item in ready], list(active), alone_stages, heavy_stages,
                                         tail)
                by_name = {item[1][0]: item for item in ready}
                ready = [by_name[n] for n in order if n not in hold]
                said = tuple(sorted(hold))
                if hold and said != alone_said[0]:
                    print('Scheduler: runs alone (resource plan): %s; holding %s until it is done'
                          % (', '.join(n for n in alone_stages if n in active or n in by_name), ', '.join(said)),
                          flush=True)
                alone_said[0] = said
            pooled_now = {n: s['allowance'] for n, s in active.items() if s['parallel']}
            if pooled_now:
                guard.tick(pooled_now, {n: s.get('share', s['allowance']) for n, s in active.items() if s['parallel']})
                if watch.due():
                    watch.sample({n: (s['allowance'], s.get('share', s['allowance']))
                                  for n, s in active.items() if s['parallel']})
            rebalance(len(ready))
            for item in ready:
                number, (name, original) = item
                # Reserve a slot for each other ready branch before handing the
                # remainder to a parallel stage. Never exceed the global budget.
                others = ready[ready.index(item) + 1:]
                serial = sum('--jobs' not in command for _, (_, command) in others)
                parallel = sum('--jobs' in command for _, (_, command) in others)
                if '--jobs' in original:
                    # A pooled stage takes its even share at once: running pooled
                    # stages shrink before it starts (BUILD-STAGE-START-SHARE-33).
                    running_serial = sum(not s['parallel'] for s in active.values())
                    running_pooled = len(active) - running_serial
                    # The other ready branches get a reserved worker only while the budget has room for
                    # them: with more ready branches than workers, stages start one per free worker
                    # instead of every branch waiting for room that never comes (BUILD-SCHEDULER-LOWBUDGET-33:
                    # first nothing started, then one stage at a time). Large budgets are unchanged.
                    if len(active) + 1 > budget:
                        break
                    room = budget - len(active) - 1
                    serial, parallel = min(serial, room), min(parallel, max(0, room - min(serial, room)))
                    if budget - running_serial - serial < running_pooled + 1 + parallel:
                        break
                    jobs = rebalance(serial, 1 + parallel)[0]
                else:
                    if budget - sum(held(s) for s in active.values()) < 1:
                        break
                    jobs = 1
                if '--jobs' in original:
                    # BUILD-SCHEDULER-MEMORY-STARVED-42: say before it starts when its workers will not fit
                    guard.start_check(name, jobs, running=list(active))
                command = budget_command(original, jobs)
                log = run / 'logs' / f'{number:02}-{name}.log'
                entry = {'name': name, 'command': command, 'status': 'running',
                         'log': str(log), 'jobs': jobs, 'dependencies': list(dependencies[name]),
                         'started_seconds': round(time.monotonic() - start, 3)}
                receipt['steps'].append(entry)
                pending.remove(item)
                writer = log.open('w')
                pooled_stage = '--jobs' in original
                allowance_file = allowances / f'{number:02}-{name}'
                allowance_file.write_text(f'{jobs}\n')
                limits = {ALLOWANCE_ENV: str(allowance_file), BUDGET_ENV: str(budget)} if pooled_stage else {}
                # the fault handler and the census when asked (tools/blas_crash_check.py): no stage key reads them
                from blas_crash_check import stage_diagnostics
                environment = dict(os.environ, **THREAD_LIMITS, **limits, **stage_diagnostics(),
                                   **stage_environment(run), PYTHONUNBUFFERED='1', AMIWIND_BUILD_JOBS=str(jobs))
                for row in EARLY_READS.values():
                    environment.pop(row['env'], None)     # the early copies: for an early reader's own run alone
                if name in early:
                    row = early[name]
                    environment[EARLY_READS[name]['env']] = str(row['folder'])
                    row.update(state='running', entry=entry)
                    entry['early_inputs'] = {relative: digest_ and digest_[:16] for relative, digest_ in
                                             sorted(row['given'].items())}
                    entry['early_waiting'] = sorted(row['waiting'])
                    print(f"Scheduler: {name} starts before {', '.join(sorted(row['waiting']))} on the stored copies "
                          f"of their {', '.join(EARLY_READS[name]['files'])} ({row['folder']}); it is held until they "
                          'pass with the same files (BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72)', flush=True)
                try:
                    process = subprocess.Popen(profile.command(number, name, command, jobs), cwd=root, stdout=writer, stderr=subprocess.STDOUT,
                        env=environment, start_new_session=os.name == 'posix')
                except OSError as exc:
                    writer.close()
                    entry['status'] = 'failed'
                    raise RuntimeError(f'{name} failed to start. Read {log}.') from exc
                profile.started(name, process.pid)
                if pooled_stage:
                    guard.track(name, process.pid)
                    watch.started(name, process.pid, allowance_file, time.monotonic())
                active[name] = {'process': process, 'writer': writer, 'reader': log.open(errors='replace'),
                                'entry': entry, 'start': time.monotonic(), 'parallel': pooled_stage,
                                'allowance': jobs, 'allowance_file': allowance_file}
                title = name + " (pre-baking in-game character models...)" if name == "npc-gallery" else name
                print(f'Build [{number}/{len(steps)}]: {title}, {jobs} worker(s). Log: {log}', flush=True)
                save()
            for name, state in list(active.items()):
                if active.get(name) is not state:
                    continue        # an early stage ended on the way (supersede): it waits for its dependencies again
                drain(state)
                code = state['process'].poll()
                if code is None:
                    continue
                # Exhaust the log after exit, including bursts larger than one read.
                while state['reader'].tell() < Path(state['entry']['log']).stat().st_size:
                    drain(state)
                state['reader'].close()
                state['writer'].close()
                del active[name]
                state['entry'].update(status='passed' if code == 0 else 'failed',
                                      returncode=code, elapsed_seconds=round(time.monotonic() - state['start'], 3))
                guard.untrack(name)
                guard.at = None           # the memory a finished stage held is free now: look again at once
                watch.finished(name)
                seen = watch.summary(name)
                if seen:
                    state['entry']['cores'] = seen
                held_early = name in early and early[name]['waiting']
                if held_early and not code:
                    # its output record is not reusable until its early files are confirmed (Recorder.after)
                    state['entry']['early_held'] = sorted(early[name]['waiting'])
                profile.finished(name, state['entry'])
                save()
                digest()
                if held_early:
                    hold_result(name, state, code)
                    continue
                early.pop(name, None)
                if code:
                    raise RuntimeError(f"{name} failed. Earlier results are retained. Read {state['entry']['log']}; use a new --name after fixing the problem.")
                passed.add(name)
                print(f"Completed {name}: {state['entry']['elapsed_seconds']:.1f}s", flush=True)
                after_stage_checks(name, run, metadata)
                confirm_early(name)
            if not active and pending and not any(set(dependencies[n]) <= passed for _, (n, _) in pending):
                raise ValueError('Build dependency cycle')
            if time.monotonic() - heartbeat >= 15:
                # the live worker count of each stage (its allowance now), not its start share (fixlist B9)
                print('Building: ' + ', '.join(f"{n} ({held(s)} workers)" for n, s in active.items()), flush=True)
                heartbeat = time.monotonic()
            if active:
                time.sleep(.1)
        if early:
            raise RuntimeError('Stages still held at the end of the build, their early files never confirmed: '
                               + ', '.join(sorted(early)))
    except BaseException as exc:
        stop_children()
        receipt['status'] = 'cancelled' if isinstance(exc, KeyboardInterrupt) else 'failed'
        receipt['not_started'] = [name for _, (name, _) in pending]
        receipt['elapsed_seconds'] = round(time.monotonic() - start, 3)
        if watch.occurrences:
            receipt['stage_underused'] = watch.occurrences
        save()
        digest()
        profile.close(receipt)
        if receipt['status'] == 'failed':
            # the failure details beside the logs, FAILURE.md and failure.json (BUILD-FAILURE-NO-DETAILS-66;
            # tools/build_failure.py never raises)
            try:
                import build_failure
                build_failure.write(run, exc)
            except ImportError:
                pass
        raise
    if guard.changes:
        receipt['scheduler_guard_changes'] = guard.changes
    if guard.alarms:
        receipt['scheduler_alarms'] = guard.alarms
    if watch.occurrences:
        # warnings, never a failure (the maintainer, 18 October 2026); listed in the build summary
        receipt['stage_underused'] = watch.occurrences
    receipt.update(status='passed', elapsed_seconds=round(time.monotonic() - start, 3))
    save()
    digest()
    profile.close(receipt)
