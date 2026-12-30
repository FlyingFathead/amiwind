# aw: the master builder command line

_Last updated with AmiWind v0.0.78-dev1 (30 December 2026)._

<!-- contents start -->
## Contents

- [Config](#config)
- [Leases](#leases)
  - [Core leases](#core-leases)
- [Gates](#gates)
- [Entry check](#entry-check)
- [Request and result forms](#request-and-result-forms)
- [Build requests](#build-requests)
- [Broadcast](#broadcast)
- [Perf database step](#perf-database-step)
- [Stall fallback](#stall-fallback)

<!-- contents end -->

`tools/aw.py` is the first part of the master builder: one owner of the shared build
state (gate numbers, worktrees, run names, results) so that several workers on one machine
never pick the same gate number, never share a worktree by accident and never read a red
gate as green. Python 3.10 or newer, standard library only, no game data.

    python3 tools/aw.py [--config FILE] enter
    python3 tools/aw.py [--config FILE] gate --repo PATH [--commit C] [--reason R] [--range NAME] [--number N]
    python3 tools/aw.py [--config FILE] status [--json]
    python3 tools/aw.py [--config FILE] lease gate|worktree|run-name|renew|release|list ...
    python3 tools/aw.py [--config FILE] submit REQUEST.json [--dry-run]
    python3 tools/aw.py [--config FILE] request --kind build|gate|... --repo PATH --commit C --purpose P --reason R ...
    python3 tools/aw.py [--config FILE] announce --kind builder-bug|builder-update --ids ID,... --summary TEXT [--hold]
    python3 tools/aw.py [--config FILE] inbox [--job NAME] [--all]
    python3 tools/aw.py [--config FILE] reply MSG_ID --none | --proposal TEXT | --commit REPO:SHA | --defer TEXT
    python3 tools/aw.py [--config FILE] publish --commit SHA --contains TEXT [--repo PATH] [--fixes ID,...]
                                        [--closes MSG_ID,...] [--dry-run] [--json]
    python3 tools/aw.py [--config FILE] publish --resume [--commit SHA] [--json]
    python3 tools/aw.py [--config FILE] sync-version

## Config

All locations come from a JSON config file, given with `--config FILE` or the environment
variable `AMIWIND_AW_CONFIG`; the tool holds no paths of its own. Relative paths are read
relative to the config file.

    {"schema": "aw-config-1",
     "state_dir": "aw-state",
     "working_version_file": "WORKING_VERSION.json",
     "integration_ref": "integration/latest",
     "gate": {"command": ["bash", "/path/to/gate-runner.sh", "{number}"],
              "out_dir": "/path/to/gate-folder",
              "ranges": {"team-a": [100, 119], "team-b": [120, 139]},
              "default_range": "team-a",
              "env": {}},
     "lease_ttl_s": {"gate": 21600, "worktree": 86400, "run-name": 86400},
     "lock_stale_s": 300,
     "integration_head_file": "integration-head.txt",
     "build": {"image": "amiwind-builder:TAG", "user": "1000:1000",
               "volume": "build-volume", "mount": "/vol",
               "inputs_volume": "game-data-volume", "inputs_mount": "/owned",
               "workspace": "/vol/ws", "source_dir": "{mount}/src/{series}-{commit}",
               "tools_dir": "/opt/amiwind-tools", "cpus": 24, "memory": "44g", "jobs": 24,
               "check_cpus": 4, "check_reuse_minutes": 30, "container_prefix": "aw",
               "recipes_dir": "{mount}/src/recipes", "save_recipe": true,
               "default_flags": [["--chim-native-towns", "on"], ["--live-logs"]],
               "trials_log": "trials/TRIALS.jsonl",
               "ingest": {"image": "IMAGE", "mounts": ["/host/notes:/c"],
                          "command": ["python3", "/c/ingest.py", "{run_dir}", "--label", "{run_name}"]}},
     "broadcast": {"merge_queue_file": "merge-queue.md", "reply_within_min": 30,
                   "pool_working_version_files": ["/vol/WORKING_VERSION.json"],
                   "publishers": ["coordinator"], "auto_join": true},
     "perf_db": {"command": ["bash", "/path/to/perf-db-wrapper.sh", "post", "--kind", "{kind}",
                             "--run", "{run_name}", "--result", "{result}", "--run-dir", "{run_dir}"],
                 "timeout_s": 900}}

`integration_head_file` is the publisher's note of the integration head: its newest `PUBLISHED (...): <hash>`
line and the `CONTAINS ...` lines under it. `build` is needed only for build requests (see below);
`recipes_dir` is where a request's build recipe is staged in the build volume (default
`{mount}/src/recipes`) and `save_recipe` (default true) lets every passed build check in its recipe.
`broadcast` switches the builder broadcast on (see "Broadcast"); `perf_db` adds the
[perf database step](#perf-database-step).

`state_dir` holds the lease register (`aw-state.json`), its lock file, the result files
(`results/`), console logs (`logs/`), the trial log (`aw-trials.jsonl`, one JSON line
per request, result, lease, renewal, release and broken stale lock), the record of the
last publish attempt (`aw-publication.json`), the record of the last finished publication
(`aw-published.json`) and the publication lock (`aw-publication.lock`; see "Broadcast").

## Leases

The register is one JSON file, rewritten atomically and only while holding an exclusive
lock file (created with `O_EXCL`; held for milliseconds). A lock older than `lock_stale_s`
seconds is moved aside, logged, and taken over.

- **gate**: the lowest number of the requested range that was never leased before and has
  no outputs in the gate folder (`par-N-*`, `preflight-N`, `suite-N`, `engine-N`,
  `source-N`). A number is spent once leased, even after release. An exhausted range is
  refused (exit 3).
- **worktree**: one holder per path; another requester is refused until the lease is
  released or has expired.
- **run-name**: `YYYY_MM_DD_vX.Y.Z[-suffix]_<purpose>[-<reason>][-tryN]_<gitshort>` from
  the host date, the repository's `VERSION` and its `HEAD`; a name already handed out gets
  `-try2`, `-try3`, ...

`aw lease renew ID` extends a lease by its time-to-live, `aw lease release ID` ends it,
`aw lease list [--all]` shows the register.

**Finished jobs** leave the register on their own, so a broadcast's acknowledgements can
complete: `aw lease done` (with the job's `--requester` or `AW_REQUESTER`) ends every lease
the job holds (its core lease gives the cores back to the running builds), and every listing,
broadcast and status ends the worktree lease of a job whose worktree is gone, or whose HEAD is
merged into the integration ref with a clean worktree and no lease renewal or commit for
`lease_idle_s.worktree` seconds (default 2 h). Each such end is logged in the trial log with its
reason, and the lease keeps it (`expired_because`). In the same way a core lease ends when its
build container is gone (the build was killed and its request with it), once the lease is older
than the 10 minutes a build needs to start its container; a container the host cannot be asked
about is never judged (AW-LEASE-DEAD-CONTAINER-54: two killed builds held 32 GB and kept the
v0.0.54-dev2 build queued). Every new core lease and every listing checks first.

### Core leases

The machine has a fixed number of threads and a fixed amount of memory, and every build the
master builder starts gets a **core lease** that holds both: no oversubscription, ever (the sum
of the core leases never exceeds the host's threads, the sum of the memory leases never exceeds
the containers' memory less a host reserve).

- **Host**: `build.host_threads` in the config (default: the host's CPU count). Each running
  gate holds `build.gate_cores` (default 4); each build gets at least `build.min_cores`
  (default 2). A build that cannot get its minimum is refused (`core lease: no cores free`);
  submit it again when a build has ended.
- **Priority**: `options.priority` of the request (`aw request --priority`), else `release`
  for purposes starting with `release` or `rcN`, else `dev`. Release-critical outranks dev,
  dev outranks optional or experimental builds (weights 3 : 2 : 1).
- **Memory**: each build leases what it asks for (`options.memory`, else `build.memory`) out of
  `build.host_memory_gib` (the memory Docker's machine has) less `build.memory_reserve_gib`
  (default 4) and `build.gate_memory_gib` (default 6) for each running gate. Memory is never
  squeezed: a build whose memory does not fit waits.
  The default `build.memory` is sized down so that a build fits beside one running gate; an
  explicit `--memory` that fits only while no gate runs is kept, with a note. A request for more
  than the host leases at all is refused at once ("can never fit"), never queued. A waiting request
  reads the config again at every poll, so a changed lease size or gate reserve reaches it
  (AW-LEASE-MEMORY-DEADLOCK-36).
- **Queue**: a build that does not fit (cores or memory) waits in the queue instead of starting,
  checked every `build.queue_poll_s` (default 30 s) for up to `build.queue_timeout_s` (default
  6 h; then it is refused). The queue goes by priority, then by arrival: a request never starts
  while an earlier one of the same or a higher priority still waits. A waiting request marks its
  place as seen at every check; a place not seen for 30 minutes belongs to a request that is gone
  (stopped while it waited) and is dropped, so it cannot hold every later build back.
- **Plan**: every build gets its minimum, then one core at a time goes to the build with the
  fewest cores per priority weight, never more than it asked for (`options.cpus` or
  `options.jobs`, else `build.cpus`). The build runs with `--jobs`, `docker --cpus` and
  `docker --memory` equal to its lease.
- **Rebalance**: when a build starts, the running builds whose share moved are resized with
  `docker update --cpus`; when a build ends, its cores go back to the builds still running the
  same way, and so do gates: when a gate starts the running builds make room, when it ends they
  grow back (AW-LEASE-NO-GROW-36). Their worker pools keep the size they started with; only the
  CPU quota follows (resizing the pools through the builder's jobs file is the open repair).
- **Result and status**: the build result's `cores` block names the priority, the cores
  wanted and leased, the host and the rebalances; `aw status` lists every core lease and the
  machine totals (`core leases: N of 24 threads to K build(s), G held by gates, F free`;
  `memory leases: M of H GiB (R reserved for the host), F free; queued: Q`) and the queue.
- Since `--jobs` is the lease, the builder's own underuse verdicts and the
  [perf guard](BUILD_PROFILE.md#perf-guard) judge each section against the cores the build
  actually had, not against the whole machine.

## Gates

`aw gate` checks the request first (checkout `HEAD` is `--commit` if given, no uncommitted
files unless `--allow-dirty`, `VERSION` equals the working version unless
`--accept-version-mismatch REASON`, `HEAD` contains the integration head), leases a gate
number and a run name, runs the configured gate command with `REPO=<repo>` in its
environment, and then judges the gate from its output files, not from the command's exit
status. The gate passes only when every step line says `-exit=0` (preflight, suite, host
parity Linux and Windows, engine), the suite receipt says `successful` with tests run and
no failures or errors, and the engine build has no compiler warnings. A missing step
counts as failed.

The result is written as `results/<run name>.json` in the `aw-result-1` form and `aw gate`
exits 0 (passed), 1 (failed), 2 (refused) or 3 (no gate number available). Both leases are
released when the gate ends.

## Entry check

`aw enter` runs the entry check of the source tree it belongs to (`tools/entry_check.py`):
`VERSION` against the working version, the integration head (the configured git ref and
the working-version record) contained in `HEAD`, every builder module loaded from this
tree, and no `PYTHONPATH` entry pointing into another builder tree. Exit 0 = ok, 1 =
refused.

## Request and result forms

`config/schemas/aw-request-1.json` and `config/schemas/aw-result-1.json` (JSON Schema)
describe the request (kind `gate`, `build`, `miniwind`, `chimport-region` or `smoke`;
repository, commit, purpose, full version, reason, requester, host time
`YYYY-MM-DD HH:MM:SS +ZZZZ`) and the result (status `passed`, `failed` or `refused`;
numbers, steps, failed steps, artifacts, logs, timings, reuse summary, lease ids). `aw`
validates every document against them before writing it. Gates and builds run; see
"Build requests" for the other kinds.

## Build requests

`aw submit REQUEST.json` hands the build server one request in the `aw-request-1` form;
`aw request --kind ... --repo ... --commit ... --purpose ... --reason ...` writes the request
from its options and submits it (`--write-only` only writes it). The answer is
`results/<run name>.json` in the `aw-result-1` form; the exit code is 0 (passed), 1
(failed) or 2 (refused). A request that does not match the form is refused with every
reason and nothing runs. Every request, result and trial line carries the host time, the
full version, the commit, the requester and the reason.

    {"schema": "aw-request-1", "id": "req-...", "kind": "build", "repo": "/path/to/checkout",
     "commit": "dd757fa", "purpose": "full", "version": "v0.0.36-dev3", "reason": "sea ring",
     "requester": "worker-a", "time": "2026-10-10 18:00:00 +0300",
     "options": {"flags": ["--no-npc-gallery", "--chim-regions", "@/vol/in/cells.csv"],
                 "reuse_from": "/vol/ws/build/2026_10_10_v0.0.36-dev2_full_642c1ea",
                 "inputs": [{"path": "/vol/in/cells.csv", "sha256": "...", "role": "cells"}]},
     "override": {"reason": "...", "allow": ["version-mismatch"]}}

The options of each kind are in the schema's `$defs`. Kind `gate` runs `aw gate`; kind
`build` is described here; `smoke` has a fixed request form and is refused as not implemented
yet.

Kind `chimport-region` measures CHIMport cells (docs/chim/CHIMPORT.md), new cells of an
expansion's land included: `aw request --kind chimport-region --purpose NAME --cells "x,y x,y ..."
[--masters Morrowind.esm,Tribunal.esm,Bloodmoon.esm] [--workers N] [--cell-jobs N]`. It takes the
checks of a build (version, entry check, published integration head, build holds), a run name
and a core lease, exports the commit's source, runs `tools/chimport.py run --dry-run` as the
check (seconds), then the run itself (`--no-world`: the cells alone) in a named container with
the masters in AMIWIND_MASTERS. The result lists the run's tracker result files
(`RUN/tracker/result-NNNN.json`), which `tools/cell_progress.py result --file` stores. Config:
`build.chimport.palette`, `build.chimport.qbsp`, `build.chimport.sdk`, `build.chimport.cell_jobs`.

Kind `miniwind` is a MiniWind build of one test spot through the same path as kind `build`
(every check below, the run name, the storage pool, the result, the trial line and the perf
ingest). `options.preset` names a preset recipe `config/recipes/miniwind/PRESET.json` of the
requested commit (a commit from before the recipes: a row of its `config/miniwind-presets.json`;
an unknown name is refused with the list); the server hands the builder
`--miniwind-preset PRESET`, which builds from that recipe, records the recipe's SHA-256 in the
result (`recipe.requested`) (and `--miniwind-description` from `options.description`), so the
flags may not name `--miniwind`, `--miniwind-preset`, `--miniwind-description` or a preset
alias. Other MiniWind options go in the flags, for example `--miniwind-town vivec_arena`. The
purpose is `miniwind-<scene>`; `--purpose miniwind` becomes `miniwind-PRESET`:

    aw request --kind miniwind --repo <checkout> --commit <gated head> --purpose miniwind --preset vivec-arena-pit --reason "arena on CHIM" --reuse-from /vol/ws8/build/<run>

A build request is checked first, in this order; any failure refuses it before the build:

1. **Commit and version:** the commit exists in the repository; the request's version is
   that commit's `VERSION`; it equals the working version (unless `override.allow`
   names `version-mismatch`; the builder then gets `--accept-version-mismatch` with the
   reason).
2. **Builder head:** the commit contains the integration head (the configured git ref,
   the working-version record and the published head). A request from an older builder
   is refused as `STALE BUILDER` with the merge command; `aw status` shows the published
   head and what it contains.
3. **Options:** options the server sets itself (`--name`, `--workspace`, `--reuse-from`,
   `--reuse-mode`, `--storage-pool`, `--developer-mode`, `--data-files`, `--tools-dir`,
   `--jobs`, `--source-commit`, `--accept-rebuild`, `--accept-version-mismatch`,
   `--any-run-name`) are refused; say them in the request instead. Retired options
   (`--legacy-area`, `--chim-native-towns off`) are refused unless `override.allow` names
   `retired-flags` - an A/B test of a historical regression: the run name then carries
   `ab-regression`. The config's `default_flags` are added when the request does not name
   that option. A byte-order mark in front of the first flag (flags or a request file
   written by an editor or shell that starts a file with one) is removed, and the result
   says so; a mark anywhere else is refused, naming the flag that holds it. `--reuse-all-available` and `--allow-rebuild STAGE:REASON` go in the
   request's flags: the builder then takes each stage from the newest earlier run of the
   workspace that holds it, the request's `reuse_from` run first (docs/BUILD_CACHE.md
   "Reuse every earlier run"). The project's development and release builds add
   `--reuse-all-available` by default for a commit whose builder has it.
4. **Run name:** `YYYY_MM_DD_vX.Y.Z[-suffix]_<purpose>-<reason>_<git>`; a name already in
   the register or in the workspace's build folder gets `-try2`, `-try3`, ...
5. **Source:** the commit (never a working tree) is exported with `git archive` into the
   build volume once per commit and its `VERSION` read back.
6. **Input files:** every file in `options.inputs` is hashed in the build volume and must
   match its SHA-256; the result records them.
7. **Developer-mode check:** the build command itself with `--check`: the builder's own
   entry block (version, imports, run name) and its reuse preflight, computed in the
   build's own environment, plus the build preflight (cache ownership, game data), with
   no stage run. With a reuse source the check also runs the build's own first-minute reuse stop and fails with its
   `STOP` lines (exit code 6; [reuse every earlier run](BUILD_CACHE.md#reuse-every-earlier-run)), and then the
   builder's early checks of the stored outputs the build reuses (`EARLY_CHECKS` in `tools/build_preflight.py`, phase
   `stored`; the same exit with every problem they list). A reuse preflight with rebuilds the source diff does not explain ("keys
   too broad") or with unexpected rebuilds is refused unless `override.allow` names
   `unexplained-rebuilds` (the builder then gets `--accept-rebuild`). The source diff
   against the reuse source's commit (the hash at the end of its run name, or
   `options.reuse_from_commit`) is recorded with the result. A check that fails says why:
   its own error line first (an `Error:` line, or the builder's command line refusing an
   option), then the last 40 lines of the check's own output, in the result's refusals and
   notes, in the step's `output_tail`, in the server's output, and in two files beside the
   build logs that the result's `logs` names: `RUN.FAILURE.md` (the refused check's page,
   in the form of a failed build's `FAILURE.md`) and `RUN.console.log`, which the Toolkit
   Monitor's console view reads.
   **One check per build:** a check that passed is kept beside its whole output as
   `RUN.check.json`, under a key of exactly what it checks: the full commit, the earlier build
   (`reuse_from`), the build flags, the check command itself (image, mounts, source and every
   builder option; the request id and the check container's cores are left out, they change
   nothing it finds), the runs in the workspace's build folder (the earlier builds
   `--reuse-all-available` plans from) and the builder settings of aw's own environment (the
   `AMIWIND_*` variables set where aw runs, such as the mesh seam stop or the NPC body check,
   which plan other stage keys; aw's own `AMIWIND_AW_*` settings are left out). The next request with the same key, at most
   `build.check_reuse_minutes` minutes later (default 30; 0 runs every check), takes it instead
   of running it again: the starter's check of a build (a check-only request) and the build
   request after it no longer both run the same check (BUILD-CHECK-ONE-CORE-66). The result's `check` step
   then names the request whose check it took (`taken_from`) and its notes say so; anything
   different (another flag, earlier build, commit, or a run finished in the workspace since)
   runs the check again and the notes say which part differed. A refused check is never kept.
   The build itself still plans every stage at its start, so a change in between (a unit
   another build baked) shows in its first minute, never later. Every `check` step records its
   `seconds` and its `check_key`.

Then the build runs in the configured image with `--pull never`, no network, the build
user, `PYTHONPATH` from the exported source, `--developer-mode`, `--storage-pool on` and,
with a reuse source, `--reuse-mode pool`. Afterwards the server reads the run's
`build-state.json` (status, stages reused and rebuilt, failed stage), appends one line
to the configured trial log, runs the configured perf ingest and writes the result. After
a build that passed, and only then, it marks the run's stair-walk records as checked
(`tools/stair_records.py promote --run RUN --request ID`), so later builds may reuse them
(release candidates and finals reuse only checked records; development builds also reuse a CHIM frame walk that
passed in a build that failed later, docs/BUILD_PROFILE.md);
the result's `stair_walk` counts the records marked and the maps and frames the build
reused and walked; `aw status` shows those counts with each recent build. The step `perf-guard` reads the
verdict the builder's perf guard wrote (`tools/perf_guard.py show RUN --json`, result field `perf_guard`): a failed
guard fails the result (failed stage `perf-guard`; the build's stages passed, so its stair walks are still marked),
and `aw status` shows the verdict and the waivers ([Perf guard](BUILD_PROFILE.md#perf-guard)). The step
`ide-cylinders` runs `tools/ide_cylinders.py check RUN/image --json` on the built image, the same IDE cylinder rule as
the builder's [image layout gate](STORAGE.md#the-image-layout-gate): a drive file that is not whole cylinders of 16 heads
x 63 sectors fails the result (failed stage `ide-cylinders`); a build without an image passes with that said, and a
builder older than the check passes with that said. A run whose CHIM heap reports
(`chim*/chim-heap.json`) hold frames over the memory budget lists every one of them in the result field
`over_budget`, worst first, with how many bytes each is over; `aw submit` and `aw status` print them. Hashed stair walks
are mandatory: once the published builder head has the records layer (`tools/stair_records.py`),
a build of a commit without it is refused until the published builder is merged, and
`--stair-walk-cache full` (every map and frame walked again) is refused unless the request
carries `override.allow` `stair-walk-full` with a reason; such a run is a regression or
beta test, and its name says `regression-beta-test`. Like the perf ingest, the marking never fails a build that passed; when it
fails, its step says why and the records stay candidates. Every build also gets its request
id (`AMIWIND_AW_REQUEST`), which its stair-walk records carry.
`--dry-run` (or `options.dry_run`) checks the request and prints every command without
running any of them; no run name is spent.

**Build recipes** ([BUILD_RECIPES.md](BUILD_RECIPES.md)): `aw request --kind build --recipe FILE`
sends a recipe instead of (or next to) `--flags`. The request carries the recipe's text byte
for byte with its SHA-256 (`options.recipe`); its input files become declared inputs (step 6),
so they must be paths in the build volume. The server refuses a recipe that sets a retired
option (as for flags, unless `override.allow` names `retired-flags`), a recipe input with a
relative path, and a commit whose builder has no recipes. The recipe is staged into
`recipes_dir` as `<run name>.json` (its SHA-256 checked there) and given to the builder with
`--recipe`; flags sent with it win over the recipe, and the builder prints and records each
difference. Every build of a builder with recipes also gets `--save-recipe
<run folder>/build-recipe.json` (never the `--check` step, which writes nothing); after a
passed build the server fills in `checked_with` (AmiWind and CHIM version, the commit, the run,
the host time and the SHA-256 of the result file) and writes the verified recipe next to the
result as `results/<run name>.recipe.json`; the result's `recipe` field names it and the recipe
the request carried.

## Broadcast

The master builder also tells every worker about the builder itself: when a builder error is
found, every worker is asked for its own fix or proposal before one shared fix is chosen, and
when a new builder head is published, every worker is told to merge it at its next checkpoint.
The address list is the set of active worktree leases: each holder is one worker. With a
`broadcast` section in the config, `aw gate` and `aw request` take or renew the lease of the
worktree they run on (`"auto_join": false` turns that off; `aw lease worktree PATH` works
always). Messages use the `aw-message-1` form (`config/schemas/aw-message-1.json`: id, kind,
host time, version, integration head, bug IDs, summary, hold, reply-by time, sender); the
register `aw-broadcast.json` in the state folder holds every message once with each
recipient's read time and replies, and each recipient gets a copy in `inbox/<job>/`.

- **Call for fixes:** `aw announce --kind builder-bug --ids BUILD-X-36,BUILD-Y-36 --summary
  "..." --hold` sends one message to every lease holder except the sender, with a reply-by
  time (`--reply-within MINUTES`, default `broadcast.reply_within_min` or 30). Kind
  `builder-update` announces a planned builder change and asks for merge requests and ideas.
  With `--hold`, every build request (`aw request --kind build`) is refused until the call
  closes; gates are still allowed. A build that must run anyway names `build-hold` in
  `override.allow` with a reason, which the result records.
- **Inbox:** `aw inbox` (the job name from `--job` or `AW_REQUESTER`) prints the unread
  messages and marks them read; `--all` also shows the read ones; open build holds are
  always listed. Workers run it at every checkpoint.
- **Reply:** `aw reply msg-3 --none` (no fix from this job), `--proposal "TEXT"`,
  `--commit REPO:SHA` (a fix commit; it must resolve in that checkout) or `--defer "why;
  when"`. The answer is recorded under the message and, when `broadcast.merge_queue_file` is
  set, one line is appended to that file: host time, version, job, message, answer.
- **Publish:** `aw publish --commit SHA --contains "what it brings"` (only the requesters in
  `broadcast.publishers`, when that list is set) runs in four steps.
  1. **Checks, writing nothing.** The checkout's own git admin folder is found from its two
     pointers (below) before the first git command, and every git command of the publish
     names that folder (`git --git-dir=...`): the commit lookup, the gate ids, the branch tip,
     the ancestry checks and the move of the integration ref. A hex commit id must name
     exactly one object of that repository and that object must be a commit; an ambiguous
     or unknown id is refused ("give more digits"). The commit must have passed a gate: the
     newest passed gate result of that commit in the trial log, whose file must still have
     the SHA-256 recorded when the gate wrote it, with no failures, no engine warnings and
     no uncommitted files (`--gate-result FILE --gate-sha256 HEX` names one explicitly).
     Every commit and head id in that result must resolve, in the same repository, to
     exactly one object, the published commit (a unique short id such as a 7-digit receipt
     counts; an ambiguous one does not), and the version the gate ran on must be the
     commit's `VERSION` (each compared after removing at most one leading `v`). The commit
     must contain the published integration head and the integration ref (a publish only
     moves forward). The record, the head note entry and the copies are derived and checked
     here (below), and the build volume is asked, in one read-only container, whether every
     copy can be written there.
  2. **Staging.** The record and the head note as they will be are written beside their
     places (`<file>.aw-staged`) and read back, and the publication record
     `aw-publication.json` in the state folder (form `aw-publication-1`: the commit, the
     gate, the checkout, its admin folder, the exact record bytes and their SHA-256, the head
     note entry, the copies and the state) is saved. A failure here moves nothing and puts
     nothing in service (a staged file may be left beside its place; it is never read as the
     record).
  3. **The integration ref** moves (compare-and-swap). When `update-ref` gives no answer (a
     refusal, a failure or a timeout), the ref is read again: at the commit, the publish goes
     on; elsewhere, the attempt is abandoned; unreadable, the attempt is held as `ref-unknown`
     (nothing else is published meanwhile) until `--resume` can read it. From here on every
     failure is caught and named; none escapes as an error.
  4. **Into service, then the announcement.** The record is put in place and read back
     (SHA-256 and schema), then the same bytes go to every
     `broadcast.pool_working_version_files` copy in the build volume (one container per file,
     `--pull never`, no network, the build user; each copy read back by its SHA-256), and
     only then the `PUBLISHED (aw gate N PASSED)` entry with its `CONTAINS` line goes on top
     of the integration head note: the head note names a commit only once its record and
     copies are verified. Then one `new-builder` message for every lease holder is recorded
     (pending, under one message id): the new head, what it contains, the proposals received
     (or "no fix proposals came in: well, here is the new version"), and how to merge it or
     reply. Each holder's inbox file is written and read back before its delivery is recorded
     (an undelivered message is not in that holder's `aw inbox`). Only when every holder has
     it are the calls whose bug IDs are all in `--fixes` or named in `--contains`, and the
     calls named in `--closes`, closed and their holds lifted, and the publication recorded
     as finished (`aw-published.json` in the state folder: the commit, version, line,
     worktree and record SHA-256 of the last finished publication, kept apart from the
     attempts). A publish that closes a `builder-bug` or held call, or is given
     `--hold-level`, is a hold-level builder fix.
  Publish, `--resume` and `aw sync-version` hold one publication lock
  (`aw-publication.lock`, apart from the register's own lock) from their first check to
  their last write; another one waits `broadcast.publication_lock_wait_s` (default 30) and
  is then refused, writing nothing. The publication record of an attempt is never
  overwritten by another attempt.
- **A publish that fails after the ref moved:** when the record cannot be written or does
  not read back as written, a copy cannot be written, reads back other bytes or is cut off,
  or the head note cannot be written, the publish reports failed (exit 1, a `PARTIAL UPDATE`
  line naming what and why, and `NOT FINISHED`). Nothing is announced: no `new-builder`
  message, no call closed, no hold lifted. A holder whose inbox file could not be written is
  named (`INCOMPLETE ANNOUNCEMENT`); the message stays pending, no call is closed and no hold
  lifted, and a resume delivers only the missing files. When only the record of the finished
  publication cannot be written, the failure says what was done (the message, to whom, the
  calls closed and the holds left), and a resume of that announced publication is read only
  apart from that record. The announcement is saved with the attempt when it goes out, and
  that copy is the reference. The resume checks that the working-version record reads back
  byte for byte; that the newest `PUBLISHED` entry of the head note, read with the same
  parser `aw status` and `aw sync-version` use, is the line the publication wrote, with its
  commit, `VERSION` and gate; that the register holds exactly one message under the
  announced id and one `new-builder` message of this commit and gate, equal to the saved
  announcement (the message, posted, the attempt, every holder's worktree and delivery
  stamp; a holder's later read or reply is not compared, and a job that was never sent it
  but answered later with `aw reply` is kept and not counted as a holder); that each holder's inbox file is
  the whole message as it was delivered; and that the calls it closed are the ones recorded,
  each closed by it and no longer held. Then it writes that record alone. Missing, unreadable
  or different evidence is refused and nothing is recreated: no copy, inbox file, register
  change or message is written again, the record of the finished publication is not
  written, and the report keeps the message, its holders, the calls closed and the holds as
  announced. The failed attempt is a `publish` line with status
  `failed` in the trial log, and the publication record says `failed`. No copy is written of
  a record that is not in place. Until it is finished, every other publish is refused, and
  `aw sync-version` refuses to copy the record. `aw publish --resume` (with `--commit SHA`
  it must be that publication) finishes that same checked publication. Before it changes
  anything, the attempt's own state included, it checks that the sender may publish and
  that the config still sends the writes where they were staged to
  (the integration ref, the record and head note files, the build volume, its mount and the
  copies), that the checkout names the same admin folder and, derived afresh, is still on
  the same branch at the commit with the commit's `VERSION`, the same line and worktree,
  that the integration ref is still at the commit,
  that the staged record bytes are the ones checked (schema, SHA-256, the same commit,
  version, line and worktree) and that the volume says the copies can be written; then writes
  what is missing, reads everything back and announces it once. A finished publication is
  left exactly as it is: a second `--resume` changes nothing and says so (exit 0), and a
  `new-builder` message already posted for that commit and gate is never posted again.
  A partial update is never reported as a pass.
- **The build volume copies** (`broadcast.pool_working_version_files`) are refused before
  the ref moves, all problems named at once, unless each is a canonical absolute POSIX file
  path strictly below the build mount (`build.mount`, itself canonical): no `.` or `..`
  part, no doubled or trailing `/`, no backslash, not the mount itself, each file named
  once after normalisation. Copies need `working_version_file` as their source, and
  `build.image` and `build.volume`. The read-only check in the volume resolves each copy's
  folder (following symbolic links) and refuses a folder that leads out of the mount, a
  missing folder or a copy that is a folder; each write checks its folder again in the same
  way.
- **The working-version record:** one JSON object in the form of
  `config/schemas/aw-working-version-1.json`: `working_version` (X.Y.Z, X.Y.Z-devN or
  X.Y.Z-rcN), `line` (the branch the commit was published from), `worktree` (that
  checkout's folder), `head` (the commit), `updated` (the time of the publish), and
  optionally `note` and `line_worktree_note`; no other field. A publish derives every field
  afresh and carries nothing over from the record it replaces: the version and head from the
  commit, the line and worktree from the checkout given with `--repo`, read from its own git
  pointers (its `.git` names its git admin folder, and that folder's `gitdir` must point back
  at it; the admin folder is never guessed from the checkout's folder name), so a new line,
  a new checkout or a branch switch within one version is always the one recorded. Before
  the integration ref moves, the publish checks that the checkout is on a branch whose tip is
  exactly the gated commit (an older commit of a branch that moved on is refused), that its
  `VERSION` file is the commit's, that the new record matches the schema and that every
  build volume copy can be written (above); any refusal writes nothing (no staged file, ref,
  note, record, copy, message or trial line). After the write the record is read back
  and checked again (SHA-256 and schema), and only those bytes go to the build volume copies.
  `aw publish --dry-run` is a mode of its own: it makes every one of these checks (the build
  volume is asked read-only) and prints the record it would write with its SHA-256, the head
  note entry it would add and the copies it would make, writing nothing; its answer counts
  as a success only in that mode. `--json` prints the whole answer, the exact record text
  (`record_text`) included. Schema validity alone does not make a record the right one (a
  record of one version can validly name another version's checkout), so `aw sync-version`
  copies the record only when it is the published one: it refuses while a publication is
  not finished, when the record's bytes are not the ones the last finished publication
  wrote (`aw-published.json`; an abandoned or failed attempt never replaces it) or that
  publication is not the newest `PUBLISHED` entry, when its head is not the head of the
  newest `PUBLISHED` entry or its version not that entry's `VERSION`, and when there is no
  `PUBLISHED` entry at all. With no finished publication recorded yet, the record's own
  checkout must confirm it: read from its own pointers, on the branch the record names, at
  the commit it names, with the configured integration ref at that commit, and with the
  same version in the commit itself (its `VERSION` as git reads it), in the checkout's
  `VERSION` file and in the record; commit data that is missing or cannot be read is a
  refusal, decided before the build volume is used. It also refuses a record that does not match
  the schema. A tool that needs the record afterwards (a copy of
  its own, an index scope) reads it from the publish answer or from the publication record
  and does not write the record itself, so publish stays its one writer.
  A checkout seen under
  another mount point than the one its git pointers were written with (a container that
  mounts the same folders elsewhere) is described by `broadcast.path_aliases`, a list of
  `[written, local]` folder pairs: a pointer path that starts with the written folder is
  read at the local one (in both pointers, before the first git command, and that one local
  admin folder is used for every git command), and the record names the checkout in the
  written form.
- **Stale bases:** after a publish, `aw gate` and `aw request` refuse a commit that does not
  contain the published head (`STALE BUILDER`, with the merge command and the reply
  command). A worker that cannot merge yet answers the new-builder message with `--defer
  "why; when"`; its gates then run on the older base and the result records the reason.
  A hold-level builder fix still refuses that worker's builds until it merged.
- **Status:** `aw status` lists the open calls (who answered, who did not, holds) and, for the
  last new-builder message, each holder's state: merged (its worktree contains the head),
  deferred with the reason, or waiting.

Every message, reply and publish is also a line in the trial log with the host time, the
version, the commit and the requester.

## Perf database step

With a `perf_db` section in the config, every result `aw` writes (gate, build, refusal; not a dry
run) is followed by one run of `perf_db.command`, a command template filled with `{kind}`,
`{run_name}`, `{result}` (the result file) and `{run_dir}` (the build's run folder, empty for
gates). It runs after the result file is final, so the [perf database](PERF_DATABASE.md) reads
the file exactly as written; the step never changes the result or its status. Its last output
lines are printed with the prefix `aw perf-db:`, its exit code goes into the trial log (event
`perf-db`), and a failure prints `aw perf-db: FAILED (exit N) ...` on stderr. `"enabled": false`
switches the step off without removing it; `timeout_s` (default 900) bounds it. The command is
typically a small wrapper that starts a throwaway container running `tools/perf_db.py ingest`
with the result, the run folder and the ledgers (see
[Running it in a container](PERF_DATABASE.md#running-it-in-a-container)).

## Stall fallback

Every long step `aw` runs (a build request, a CHIM import run, `aw gate`) runs under the stall
fallback (`tools/stall_guard.py`), on by default. A step counts as stalled when, for the whole
limit, it prints no new output line (the builder's `[heartbeat]` lines do not count: they say a
stage is silent), its log files do not grow, and its own containers together stay under 5 % of
one core (the cores a heartbeat line reports count as a reading too). The limit is 20 minutes,
or three times the longest silence the same stage showed in an earlier passing run of the same
kind (kept in `stall-history-<kind>.json` in the state folder), whichever is longer. With no
CPU reading at all, the step must be silent for twice the limit.

A stalled step prints its last lines, the processes of its own containers and, when
`AW_STALL_SHELL_CONTAINER` names a long-lived shell container, that container's processes and
any process there older than 45 minutes. It then ends only its own containers and process
(never another job's), fails with exit 75 and the reason, and prints the resume command (a
build resumes with `--reuse-from` the stopped run; a gate takes a new number).

A known wait is not a stall: a gate queue line, a lease or memory wait holds the clock, and the
step prints `waiting, not stalled: ...` every five minutes instead. `AW_STALL=off` switches the
fallback off for one run (a debugging switch); `AW_STALL_LIMIT_S` and `AW_STALL_IDLE_CPU`
change the limit and the CPU share. Tests: `tests/test_stall_guard.py`.

A step that keeps working but stays under half of its planned cores (the request's `cpus`)
for over five minutes is flagged, not stopped: it prints `UNDERUSED` with what runs, how long,
and the cores used against the cores planned, and the line goes into the result's notes.
