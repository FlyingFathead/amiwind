# Build time estimate

_Last updated with AmiWind v0.0.76 (24 December 2026)._

How long a build will take, worked out from what its plan rebuilds, and checked against what happened.
`tools/build_eta.py` (standard library only) reads the build's console log; the Toolkit Monitor serves the same
estimates ([AMIWIND_TOOLKIT.md](AMIWIND_TOOLKIT.md), `--build-eta-history`).

## Contents

- [Why not the sum of the stages](#why-not-the-sum-of-the-stages)
- [The first estimate](#the-first-estimate)
- [The running estimate](#the-running-estimate)
- [The check](#the-check)
- [The history](#the-history)
- [Commands](#commands)
- [Limits](#limits)

## Why not the sum of the stages

A build that reuses almost everything and a build that bakes twenty thousand units after a palette change share
the same stage list; what decides their time is what each one rebuilds. Adding up every stage's usual time gives
the same number for both, and adding up the rebuilt stages still counts stages that run side by side as if they ran
one after another. The estimate starts from the plan the builder prints before any stage runs.

## The first estimate

Before the first stage, the builder prints its stage plan and its resource plan. For each stage the plan says:

- **reused** (from an earlier run): timed at its own reuse time;
- **reused only if** the stages before it write the same files again: when one of those stages is rebuilt
  because its own sources changed, the stage is expected to run again (its low end stays the reuse time);
  otherwise it is expected to be reused (its high end is a run with every unit from the cache);
- **rebuilt**, with how many units it bakes (the rest come from the unit caches) and how many workers it may use.

A rebuilt stage is timed from its own history, keyed by the units it bakes:

- the processor time it took in its recent runs that baked no units (or only a handful): its own work;
- plus the processor time per unit baked, measured on its runs that baked many units (at least 20 or 2 % of the
  units it holds, whichever is more), times the units this build bakes;
- run at the speed (cores) the stage reached in those runs, never more than the build's workers.

A stage with no runs that baked units, but units to bake now, gets an estimate from its runs without them and a
high end of at least three times that, and says so.

When the CHIM stage is made again, the stage plan also names its visibility units
(`tools/chim_visibility_forecast.py`, the `chim_visibility` field of the plan record): how many the frames hold (64 a
frame), whether their code key is the one the last run used, and their cost from that run's own record (the
processor time per unit made, or the unit lines of its log), bounded by all of them being made on the build's
workers. It is a forecast, not a stop: which units a ground change re-keys is known only once the stage has the new
ground, so the line gives the upper bound and its price.

The stages are then placed on the plan's lanes: a stage starts when the stages it waits for have passed (the
dependencies the builder recorded), and the stages running at the same time share the build's workers in
proportion to what each can use. The longest chain is the build's stage time; the build's own time before and
after its stages (setup, checks, packing) is added from its recent full builds.

Each estimate has a middle (the median of each stage's 12 newest runs), a low and a high end (the fastest and the
slowest of its 24 newest runs, and the same for the time around the stages), and an id: eight hexadecimal digits
from the run, the kind of estimate, the stage clock and the three totals. The same log and history always give the
same id.

## The running estimate

While the build runs, the estimate is worked out again from its log:

- a stage that has passed counts with its real time;
- a running stage's remaining part comes from its progress lines (the units, rooms or frames it has done of the
  planned ones, the `[eta]` lines) as well as from its history: the further it is, the more its own recent speed
  decides; that speed is taken over the newest third of the stage's time, at most its newest half hour, so a
  change in what the machine gives the build (other work starting or stopping, a new share of the cores) shows
  within half an hour; a stage that counts twice, in two phases, is judged by the counter it reported last;
- the CHIM stage's visibility rows phase counts the chunks of the frames whose rows are done (a frame adds its
  chunks when its rows are made, labelled with the frames done), so its pace is the frames done and their size;
  before the v0.0.76 line the phase had no counter and the record took the last unit line of the log, one frame's
  units (`[2/32]`), for the whole stage's progress: in the v0.0.76-dev3 build it forecast 30 hours at one point and
  half an hour at another, while the phase's region frames took 5 h 25 min;
- a running stage past its estimate without progress lines gets a share of the time it has run so far, so the
  estimate moves on instead of claiming it is about to end;
- the stages still to come from the model, on the same lanes.

## The check

When a build has ended, `score` compares its first estimate, and the running estimate at 25, 50 and 75 % of its
real stage time, with its real time (the log's `Elapsed` line): the error in seconds and per cent, and whether the
real time lies between the low and high ends. The Monitor shows the error of each finished build beside its
estimate.

## The history

`history` collects, for every run folder (and the performance database, [PERF_DATABASE.md](PERF_DATABASE.md),
whose `stage-units` metrics come from the same files):

- `build-state.json`: each stage's time, processor time, cores, workers, whether it was reused, and the
  dependencies between stages;
- `RESOURCE-PLAN.json`: the units each stage baked and held;
- `build-progress.json`: when the stages began.

It keeps the newest 24 runs of each stage and each way it ran (reused or rebuilt), and every run that baked units.
An estimate only uses the builds that began before the build it estimates.

## Commands

```bash
python3 tools/build_eta.py history --runs WORKSPACE/build [--db PERF_DB] [--before RUN] --out history.json
python3 tools/build_eta.py estimate --log RUN.console.log --history history.json [--first] [--clock S] [--now EPOCH] [--json]
python3 tools/build_eta.py score --log RUN.console.log --history history.json [--json]
```

`estimate --first` gives the first estimate (the plan alone); without it, the estimate at the end of the log so
far, and with `--now` the time left.

## Limits

- The stage times move with the machine's load: a build that shares the machine with tests or another build runs
  its small stages up to twice their usual time. The spread holds what the history holds; a busier machine than any
  in the history lands above the high end.
- Only a running stage with progress lines follows a change of speed during the build. A stage without them, and
  every stage still to come, is timed from its history, which was recorded under the machine's earlier load.
- A stage that has never baked units in the history has no per-unit cost; its estimate says so and its high end is
  wide.
- The estimate reads the log the builder prints; a build without a stage plan in its log gets no estimate.
