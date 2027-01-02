# Bug tracking

_Last updated with AmiWind v0.0.76-dev3 (24 December 2026)._

<!-- contents start -->
## Contents

- [Closure](#closure)
- [Status](#status)
- [Rules](#rules)
- [Facts](#facts)
- [Report template](#report-template)
- [Found in build](#found-in-build)
- [Platform or emulator](#platform-or-emulator)
- [CHIM bugs](#chim-bugs)
- [Screenshots](#screenshots)
- [Duplicates and similar bugs](#duplicates-and-similar-bugs)
- [Families](#families)

<!-- contents end -->

One bug tracker: the data in `bugs.json`, one report page per bug, and the pages
generated from the data. A test (`tests/test_bug_tracker.py`) checks that they
agree; a mismatch fails the build.

| Part | File | Holds |
| --- | --- | --- |
| Tracker data | [`bugs.json`](bugs.json) (schema: [`bugs.schema.json`](bugs.schema.json)), shown as [`docs/BUGS.md`](../BUGS.md) | Every bug exactly once: ID, title, state (open/fixed/closed), fixed in, maintainer accepted, current status, report link, the [facts](#facts) (who reported it, when and in which version, where, reproduction, duplicate, persistence, severity, family, related bugs), its dated history and [closure steps](#closure), and optional tags (`performance`: listed together below the table; add with `--tag performance`). The only place for current status. Use `tools/bug_register.py add` / `set` / `report` / `note` / `step`, then `tools/bug_register.py render`; never edit generated parts by hand (the tables of BUGS.md, the fact table, the Timeline and the "Bugs in the same category" section of each page, the [families](#families) table below). |
| Archive | [`archive/bugs-to-v0.0.31.json`](archive/bugs-to-v0.0.31.json), [`archive/bugs-v0.0.32.json`](archive/bugs-v0.0.32.json), [`archive/bugs-v0.0.33.json`](archive/bugs-v0.0.33.json), [`archive/bugs-v0.0.34-v0.0.35.json`](archive/bugs-v0.0.34-v0.0.35.json) | Frozen rotation of `bugs.json`, same schema, one file per range of the version a bug was first found in (`ARCHIVES` in `tools/bug_register.py`): bugs that are fixed or closed, were first found in v0.0.35 or earlier and are not persisting. `tools/bug_register.py` reads `bugs.json` and then every archive in that order, IDs stay unique across them, report pages stay where they are, and `render` moves a bug between the files by that rule; never edit the split by hand. Keeps every file under its release size limit; a range that nears its warning line is split into another file. |
| Families | [`families.json`](families.json) | The categories bugs are grouped in: key, title and the shared cause or rule. |
| CHIM Engine tracker | [`CHIM_TRACKER.md`](CHIM_TRACKER.md) | Every [CHIM bug](#chim-bugs) by part, open first, with the build it was found in and the latest journal changes. Generated whole with the register. |
| Report | `docs/bugs/<ID>.md` | The full record of one bug (template below). Required for every bug found from v0.0.30 on, and for an older bug when it is worked on again. |
| Dated history | each entry's `reports`, `history` and `closure` in [`bugs.json`](bugs.json), shown as the Timeline of its report page and the Dated events of [`docs/BUGS.md`](../BUGS.md) | Dated facts as things happen: seen again, cause found, repaired, shipped, confirmed. Added with `tools/bug_register.py report`, `note` and `step`. The hand-written bug journals (up to v0.0.62-dev1) were merged into the entries on 16 November 2026. |

Frozen history (read-only; current status is in the tracker):
[v0.0.29-rc1 tracker](../history/checkpoints/BUGS-v0.0.29-RC1.md),
[v0.0.29-rc2 checkpoint](../history/checkpoints/RC2_ISSUE_CHECKPOINT.md).

## Closure

How a bug is closed, decided for the project on 16 November 2026: every fix is recorded as steps on its entry
(`closure` in `bugs.json`), so the tracker says whether a bug is closed internally (fixed in source and in a numbered
build) or altogether (confirmed), and who, where, when, how and why. The pages show the steps in the entry's Timeline;
the tables of [`docs/BUGS.md`](../BUGS.md) show the stage reached in the State column.

| Field | Values | Meaning |
| --- | --- | --- |
| `stage` | `fixed in source`, `shipped`, `confirmed in play`, `confirmed by the maintainer`, `confirmed by a tester`, `confirmed by a build`, `confirmed by a test` | Where the fix stands. `shipped` names the numbered build that holds it; the `confirmed ...` stages say how it was seen to work. |
| `who` | a role | Who checked: a gated commit, the opening journey, an end-of-quest session, a release build, the maintainer, a tester, a test module. Never a person's name. |
| `where` | the version first, then the commit or build | `v0.0.66-dev2 (505a6332)`, `v0.0.66-dev5 (build 2026_11_15_v0.0.66-dev5_full)`. |
| `when` | `YYYY-MM-DD` (or with the time and offset) | The date of that step. |
| `how` | one line | The check: a test module, a journey step, a session file, a build log, a report. |
| `why` | one line | What the check shows. |

The rules:

- `tools/bug_register.py step ID --stage S --who W --where V --when D --how H --why Y` adds a step; steps are kept in
  time order. `tools/bug_register.py note ID --at D --note TEXT [--version V]` adds a dated history line for a fact that
  is neither a sighting nor a closure step (a cause found, a decision); `report` stays the sighting.
- A bug is **fixed** (`state: fixed`, `fixed_in`) only when it has a `shipped` step naming `fixed_in` and a
  `confirmed ...` step. A game fix is confirmed in play (a journey, a session, a playtest, the maintainer, a tester). A
  builder- or tooling-only fix is confirmed by a build or a test, and its `why` says why no play check applies.
  `check` refuses a bug fixed in v0.0.66 or later without both steps; bugs fixed before the rule keep their state (a
  ratchet), and the sweep of 16 November 2026 filled the steps where the evidence was there.
- A bug fixed in source and shipped but not confirmed stays **open** with its two steps; the tables show
  `open (shipped, awaiting confirmation)` and the status says exactly what would confirm it.
- A fix that does not hold is a regression (`reopen`): the steps of the fix that did not hold move into the entry's
  history, so the timeline keeps them, and the new fix gets steps of its own.
- The planning side: a finished planning item records the `fixed in source` step on the entries it names
  (`todo_finish.py --register`, in the private tooling); the shipped and confirmed steps follow with the build and the
  check. Before a release the two trackers must agree: a done item naming an open entry without a shipped step, or an
  open item naming a fixed entry, refuses the release unless the item says why.

## Status

How a bug's state and its history are recorded, decided for the project on 5 December 2026: the rows at the top of
every page are generated from typed fields of the entry, which the tools write at the change. Nobody types them or has
to remember them, and the free-text `status` never decides them.

| Row | From | Shows |
| --- | --- | --- |
| Status | the state; a fixed or closed bug's `closed` record; an open bug's newest look, its judgement, or the staleness rule | `Open`, `Fixed` or `Closed`, since a date, in a version; for an open bug `Unknown (stale)` (no sighting or check in the last 3 releases), `Unknown (cannot reproduce)` or `Unknown (not enough information)` (its judgement) |
| Last checked | the newest look: the first notice, a sighting, a return, a confirmed closure step, `last_checked` (`checked`) | when, in which version, how (in play, a test, a build, a report) and whether the fault was seen |
| Status reason | derived from the entry's data; an open bug may store a judgement (`status_reason`: `reported-not-reproduced`, `cannot-reproduce` or `not-enough-information`, with its date and version) | why the bug is in its state; for one that came back, how often and its last window |
| Filed | `filed`: `by`, `at`, `version` | who filed it, when in UTC, in which version |
| Closed | `closed`: `by`, `at`, `version`, `approved`, `why`, optional `commit` and `gate` | who closed it, when in UTC, in which version, whether the maintainer approved it, and the explanation; `Not closed` for an open bug |
| Reopened | `reopenings`, only when the bug came back | one line per return, oldest first: the date, the UTC time, the version |

**Unknown is an open bug.** It is never stored and never typed: the register works it out each time it is rendered,
from one rule in `tools/bug_register.py` (`status_group`), and the entry keeps the state `open`. `Unknown (stale)`
says "Not seen or checked since `VERSION` (`N` releases)" and names the last look (first noticed, a sighting, a
return, a confirmation, a check) and its date; the next sighting or check makes it `Open` again by itself. A judged
bug is `Unknown (cannot reproduce)` or `Unknown (not enough information)` from its judgement until a newer sighting.
Every count and check treats an Unknown bug as open, never as closed. The register keeps them apart: the summary line
reads "Open N, Unknown (stale) M, Unknown (judged) K" inside the open count, and BUGS.md has a table for each.
`tools/stale_signals.py` gathers, for every `Unknown (stale)` bug, what a quick review of it reads first: the releases
since its last look, whether the files, functions, settings, console commands and macros it names still exist (and,
for those that do not, whether the code ever held them), the commits that touched them since, other bugs with the same words, place or code (duplicate and cluster candidates),
its work items and the page's SHA-256; it only reads, and changes no entry.

**The stale review.** `docs/bugs/stalemate.json` (format `aw-stalemate-public-1`, described by
`docs/bugs/stalemate.schema.json`, written and checked by `tools/stale_hunter.py`) holds, for every `Unknown (stale)`
bug, those signals, its lineage (filed, sightings, checks, fix steps, returns, and when part of its code is gone: when,
why, where and how it went, from git) and a review's judgment: a verdict (outdated, likely fixed, part of something
bigger, still live, needs a look), four scores, a proposal in the Dev Tracker's own note tags with at most two
alternatives, a rationale of sentences that can be checked, links, and a merge with its keeper. Bugs that are one
larger problem are grouped as nebulae, each with its history: its age, its sightings, its fix attempts and whether the
fault came back after them, and the releases it spans, counted apart as finals, release candidates and dev snapshots.
Every judged bug carries a **stalemate-hunted** mark: when it was judged, in which version, the verdict, the proposal
and the maintainer's decision on it. The mark says the bug was looked at and what was proposed, never that it was
solved. `tools/bug_register.py hunted` copies the marks onto the entries (the typed field `hunted`, one record per
review run, never typed by hand); the page then shows a `Stalemate-hunted` row beside the bug's own status, the Status
reason says it was not checked in play since, and the mark counts as a look for the staleness rule only: the bug is
`Open` again, and becomes `Unknown (stale)` again when 3 releases pass after the mark without a look at the fault. The
file's `applied` log records what was done in the trackers from the proposals, one row per write, appended by
`tools/stale_hunter.py applied`; `tools/stale_hunter.py plan` lists the writes still to make (merges, parks, and the
checks in batches by the kind of check: nothing is closed before its check passes). `tools/bug_lookup.py ID` shows the
mark and the applied rows under the bug.

The Map and Coordinates rows follow directly under Where: the map the engine loaded (`map`: its id, interior or
exterior, the base game, Tribunal or Bloodmoon, the map file) and what the debug HUD showed (`coordinates`: the global
and local position, the camera's heading and tilt, the cell, the region, the object aimed at, and where the numbers
came from). A row without them says `not recorded`; a value is never guessed. The camera's heading and tilt, the local
position and the region are marked "insert if applicable / available".

The Clicked on row follows Coordinates when the bug has one (`clicked_on`, marked "insert if applicable / available":
not always there, never invented): what was left-clicked in the debug HUD's inspect mode, with the record id and the game name
first, then the reference, the entity id, the model, the position and the pinned inspect lines copied whole. A sighting
and a return carry it too, in the Sightings table's Clicked on column. When a fault's place is read, the order is the
coordinates, the map, interior or exterior, where, and Clicked on.

The rules:

- **Who** is a role, never a name: the maintainer, the developer, a worker, a build check, a tester.
- **When** is UTC, `YYYY-MM-DDTHH:MMZ`, written by the tool at the change. A record filled from older data by
  `tools/bug_register.py backfill-since` names its `source` (the register's history, a closure step, the report's
  facts, the old regressions list, a history line) and may say `not-recorded` for who and a date alone or `unknown`
  for when; the page says "time not recorded" or "not recorded".
- `add` writes `filed`: the role (`--role`, else the role of `--reported-by`), the time of now, the version
  (`--filed-in`, else `--found`). Every entry carries it.
- `set ID --state fixed|closed --role ROLE --approved yes|no|not-asked` writes `closed`: the time of now, the version
  (`--closed-in`, else the checkout's version), `--commit` and `--gate` of the fix, and the explanation: `fixed` for
  the state fixed; for the state closed `not-a-bug`, `duplicate` (of its original, `--duplicate-of`), `superseded`
  (optionally of what replaced it) or `outdated` (`--reason`, `--reason-of`, one line `--reason-note`). A closing by
  the maintainer is approved by him. Every fixed and closed bug carries it; `not-recorded` stands only in records
  filled from older data.
- A fixed or closed bug leaves its state only through `reopen`, never by retyping its record:
  `tools/bug_register.py reopen ID --version V --at TIME --role ROLE [--seen-in BUILD] [--commit SHA] [--what TEXT]
  [--map JSON] [--coordinates JSON] [--clicked-on JSON] [--by CHANGE]` moves the `closed` record into
  `closed_history`, appends the next entry of `reopenings` (its number, when, the version, who, where it was seen, the
  closing it reopens, the regression window, the map, the coordinates and what was clicked, what was seen), sets the
  bug open and raises its severity one step.
- **The regression window** is the stretch in which the cause lies: from the closing's version and commit to the
  version and commit at which it was seen again. The page shows it in the Regression window row, under the Regression
  guard row ("Came back between v0.0.46 (036b90a) and v0.0.52 (abc1234)"), and in the Reopened table under the
  Sightings table. An entry that came back without a look book page or a REGRESSION marker naming it shows
  "No guard recorded".
- `closed_history` and `reopenings` only grow: a record is never edited or removed.
  `tools/bug_register.py append-only --base REF` refuses a register that changed or removed a record of the register
  at REF (the merge base of a change).
- `tools/bug_register.py regressions [--json]` lists every bug that came back, with each return, its window and its
  regression guard, or "no guard".
- The Timeline's Sightings table lists every cycle, oldest first: filed, noticed, seen again, each closing (fixed or
  closed, with its commit, who and the approval) and each return (with the build or commit it was seen in, the map,
  the coordinates and what was clicked, who, the window and what).

## Rules

- **Write concisely and precisely:** a hand-written page may be up to 1 MiB (the generated register files up to
  16 MiB), but long raw evidence (logs, dumps, run tables) goes into linked files, not into the page. One bug is one
  register entry, always fully explained there: the short fields (title, where) are table cells, and the full
  explanation goes into the status, the report notes and the bug's report page, so a length limit never splits a bug
  across entries or cuts it short.
- **Every relevant change updates the records together:** changelog, canonical
  register, report and journal; CHIM conversion/audit/native/package evidence
  also updates the cell tracker and its dated public snapshot. Follow the
  [mandatory change-record checklist](../RELEASE_WORKFLOW.md#mandatory-change-records)
  before freezing source or preparing a handoff. New report pages must appear
  in `tools/release-files.json` and in the exported source, not just locally.

- **ID:** `AREA-WHAT-NN`, where `NN` is the version series in which it was
  found (`-30` for v0.0.30). Never reuse or rename an ID.
- **ID suffix and `found_in` answer different questions.** The suffix is the version series under
  development when the bug was registered; `found_in` is the build in which it was first observed.
  They differ when a bug is found in an older shipped build: an audit of the shipped v0.0.31 image
  during v0.0.32 work registers `...-32` with `found_in: v0.0.31`, and a fault found on the v0.0.32
  line in data that v0.0.31 already shipped can carry a `-31` ID registered at the time. Neither is
  renamed or corrected to match the other.
- **Look it up first, in the whole register:** `tools/bug_lookup.py WORDS` (filters: `--state`, `--family`,
  `--found`, `--file`, `--persists`, `--page`) or `tools/bug_lookup.py --like "a title"` (closest titles first)
  searches every bug, open, fixed, closed and archived. A bug that was fixed or closed and is seen again is a **regression**: it is
  reopened, never registered again under a new ID: `tools/bug_register.py reopen ID --version vX --at TIME --role
  ROLE [--commit SHA] [--by CHANGE] [--what ...]` sets it open, keeps its closing in `closed_history`, appends the
  return to its `reopenings` with the regression window, raises its severity one step, and its page shows the
  Reopened and Regression window rows ([status](#status)).
  `add` lists the closest fixed and closed bugs and refuses a nearly identical title (`--not-regression` after
  reading it). An open regression needs a reason of record at once, like a bug seen in three releases (a fix in
  progress on the release TODO list, a missing dependency, or the maintainer's deferral): `bug_register.py
  persisting --fail`, which the release checks run, lists it first and fails without one
  (REGISTER-REGRESSION-HANDLER-52).
- **New bug:** add it to `bugs.json` (`tools/bug_register.py add ID --title ... --found vX --reported-by WHO
  --where ... --severity S --severity-reason ... --family KEY --feature KEY`) and its dated history in the same change, as
  soon as it is found, even if the cause is unknown. **Every entry has its report page, made by the tool:**
  `add` and `render` create `docs/bugs/<ID>.md` (the title line), list it in `tools/release-files.json`, and
  `render` writes the fact table, the timeline and the category section into it; no page is written by hand,
  and hand-written text under the title is optional. `tools/bug_register.py check` (the tracker test) fails
  every entry, live or archived, without its page, every page `docs/BUGS.md` does not link, every page or link
  without its entry, and every page missing from `tools/release-files.json`, each by its ID. A bug found from
  v0.0.30 on without every fact fails the tracker test.
- **Fixed** (`state: fixed` with `fixed_in`) means a correction shipped in a named version and was verified:
  since 16 November 2026 the entry's [closure steps](#closure) say so (`shipped` and `confirmed ...`).
  A candidate, mitigation or source-only change is not fixed, and a development line
  (`v0.0.32-dev`) is never a `fixed_in` value; numbered builds (`v0.0.31-dev2`) are. Keep reported,
  source-checked, packaged, native-verified and maintainer-accepted distinct, and
  set `owner_accepted` only when the maintainer has played the fixed build.
- **Wording for unshipped repairs:** write "fixed in source on <branch> (<commit>), not shipped at the time of
  writing". Statuses describe the state when they were written; say so instead of "not yet shipped".
- **Regressions** get their own ID, linked to the older bug they resemble.
- Old IDs keep their records; their register row is updated when their status
  changes.

The live `bugs.json` array and the archive store one complete issue object per line. This
canonical serialization avoids repeated nesting whitespace without removing
fields or report history; use `bug_register.py` to save/render it. The existing
archive schema, rotation rule and release size guard remain unchanged.

## Facts

Every bug found from v0.0.30 on (ID suffix 30 or higher) carries these fields in `bugs.json`; older
bugs carry them where the record allows. A value that the evidence does not give is `unknown`, never
a guess.

| Field | Values | Meaning |
| --- | --- | --- |
| `reported_by` | `owner`, `developer`, `review`, `audit`, `test`, `build`, `ci`, `gate:<name>`, `unknown` | Who first reported it: the maintainer in play, work on the code or data, an independent review, a data audit or measurement, a test, a build run, hosted CI, or a named gate or validator (`gate:stair-walk`). |
| `found_date` | `YYYY-MM-DD` or `unknown` | When it was first noticed (not when it was fixed). |
| `found_in` | a version (`v0.0.32-dev3`, `v0.0.31`, or a development line such as `v0.0.32-dev` for source work) or `unknown` | The build or line it was found in. |
| `where` | one line, at most 100 characters | Place or component: a map and spot, a builder stage, an engine part. |
| `reproduction` | `always`, `sometimes`, `once`, `unknown` | Every time (data, source and build faults are `always`), intermittently, seen once, or not known. |
| `duplicate_of` | an ID or `null` | Set only on a duplicate, which is then `closed` (see below). |
| `persists_in` | a list of versions, `unknown`, or `fixed in vX` | Versions in which it was observed, oldest first, the last one being the last seen. A fixed bug says `fixed in <fixed_in>`. Add the version each time it is seen again. |
| `severity`, `severity_reason` | `critical`, `high`, `medium`, `low`, plus one line | How bad it is, and why in one line (see below). |
| `family` | a key from [`families.json`](families.json) | Its category: the bugs that share its cause or area ([families](#families)). |
| `feature` | one key of [`complete-game.json`](../complete-game.json): a feature, a part (`children`) or an outside part | The one row of the road to a complete game that the entry belongs to; the tool refuses a key that names no row (`tools/complete_game.py areas` lists them). Required for every entry filed on or after 2026-12-06; older entries are linked with `tools/bug_register.py feature --from FILE` (a JSON object `{"ID": "KEY", ...}`, refused whole when one ID or key is wrong). Set with `add` or `set ID --feature KEY`; `none` clears it. Shown in the Feature row under Family. |
| `related` | a sorted list of IDs | Bugs in other families that share a mechanism with it. Links go both ways (`set ID --related X` writes both); bugs of the same family are linked by the family and are not listed here. |
| `chim` | `streaming`, `format`, `builder`, `stairs`, `rendering`, `performance` | Marks a [CHIM bug](#chim-bugs) and names its part. |
| `build` | an object (see [found in build](#found-in-build)) | The build it was found in: playtest version, source, engine and world commits, CHIM version and world format. |
| `waiting_on` | `Lacks dependency: <system>` | An open bug whose fix needs a system the game does not have yet (an MWScript function, object state, inventory, the journal, combat, the jail system, a renderer feature). Shown in the register's "Waiting on" column and on the page. When a release ships that system, the bugs waiting on it are fixed or triaged again. Set with `set ID --waiting-on "Lacks dependency: ..."`; `none` clears it. |
| `deferred` | `YYYY-MM-DD: reason` | The maintainer's written deferral of an open bug, with its date and reason. |

**Choosing the severity.** Judge the effect on the player or on the release, not the effort to fix.

- `critical`: a crash, freeze or hang; data loss; the game cannot start or be played on; the builder
  cannot produce the game; anything that blocks a release.
- `high`: a major fault a player meets in normal play (stuck, falling through the world, major
  content missing, a major visual break, severe slowness), or a builder fault that silently ships
  wrong or missing content.
- `medium`: a visible or measurable fault with a workaround or a limited reach; performance and
  build-speed problems; a gate or test gap that could hide a regression.
- `low`: cosmetic or debug-only faults; tooling, messages, documentation and receipts; measurement
  method problems.

Raise the severity when new evidence shows a wider reach (and say so in the journal); never lower it
to make a release look better.

**Generated parts of a page.** `render` writes the facts as a two-column table under the page title
(the [status](#status) rows Status, Last checked, Status reason, Filed, Closed and, for a bug that came back,
Reopened; then Where, Map, Coordinates, Clicked on (when the bug has one), First noticed, Reproduction, Duplicate of,
Persists in, Severity, Family; then Feature when the bug names its row of the complete game, then
Fix commit, Planning item, Waiting on, Deferred by the maintainer, Regression guard and Regression window where they
apply, CHIM for a CHIM bug, Playtest version, From commit, CHIM engine version, Unknown because and Build note
when a `build` record exists, and Platform or emulator when the bug names one)
and, after Prevention, the section "Bugs in the same category" listing the other bugs of the family
and the related bugs, each as its ID and title. Both sit between marker comments; the test fails when
they differ from `bugs.json`. A hand-written fact table directly under the title is replaced by the
generated one; `tools/bug_register.py backfill FILE` merges facts from a JSON list of records (missing
facts only, unless `--overwrite`); with `--pages` it also reads hand-written fact tables, which win over
the file.

## Report template

```markdown
# <ID>: <short title>

(fact table: generated by tools/bug_register.py render)

## Status: <date>

<Open / fixed in vX / maintainer-accepted in vX>. Present in <versions>.

## Symptom

What was seen, where (map, position, version), by whom.

## Where

Files, maps or components affected, and what is known to be unaffected.

## How it happened

The cause, step by step.

## Why it was not caught

Which check was missing or did not cover it.

## Reproduction

Exact steps or data comparison that shows the fault.

## Repair

What changed, and the gates on the result.

## Verification

What was run on which build, and what remains (for example maintainer playtest).

## Prevention

The check or gate added so it cannot recur unnoticed.

(Bugs in the same category: generated by tools/bug_register.py render)
```

---

## Found in build

Project requirement (9 October 2026): a bug says exactly which build it was found in. The `build` record
is required for every [CHIM bug](#chim-bugs) and for every bug found from v0.0.30 on in a numbered build
(`found_in` such as `v0.0.32-dev3`, `v0.0.30-rc1` or `v0.0.32`); the tracker test fails without it.

| Key | Values | Meaning |
| --- | --- | --- |
| `name` | one line, at most 60 characters | The playtest version with its number as the build calls itself: `CHIM Preview 1`, `v0.0.33-dev1`, `MiniWind v0.0.33-dev1`; `source` when it was found in source, tests or gates on a development branch rather than in a playtest build. |
| `source_commit` | a commit (7 to 40 hex digits) or `unknown` | The source the build (its image) was made from; for `source`, the commit it was found at. |
| `engine_commit` | a commit or `unknown` | The commit the engine binary was compiled from (the source commit for a repository build). |
| `world_commit` | a commit, `unknown`, or `null` for a legacy-engine build | The commit of the builder that wrote the CHIM world. A preview can carry a world from an earlier run than its engine, so both are kept. |
| `chim_version`, `chim_format` | `0.1.0` and `0.4`, `unknown`, or `null` for a legacy-engine build | CHIM's own version and the world format the build carries. A CHIM bug never has `null` here. |
| `unknown_reason` | one line | Required when any value is `unknown`: why it is not known (older receipts did not record commits). |
| `note` | one line, optional | Anything a reader needs, for example an earlier sighting in a development run. |

Fill it from the build's receipt, which names only versions and commits:
`tools/bug_register.py set ID --from-build <playtest folder>/build.json` (it also reads the
`PLAYTEST-MANIFEST.json` beside it); single values with `--build-name`, `--source-commit`,
`--engine-commit`, `--world-commit`, `--chim-version`, `--chim-format` (`none` for null),
`--unknown-reason` and `--build-note`. `add` takes the same options. The register's "Found in" column
names the build when it differs from `found_in`; the page's fact table shows every value.

## Platform or emulator

Project requirement (11 October 2026): a bug the maintainer saw while playing names the platform or emulator it was
seen on, in `platform` (one line, at most 120 characters), with the CPU preset when it matters: `FS-UAE 3.1.66, JIT`,
`FS-UAE 3.1.66, interpreter, 68040 cycle-approximate`, `WinUAE 6.0.1`, `A1200 + 68060 accelerator`. It is required
for the maintainer's reports on numbered builds (`found_in` such as `v0.0.36-dev5`) from v0.0.36 on, except in the
builder and tooling families (build speed, build reuse, missing content, from-scratch builds, tooling, tests, disk
images). `unknown` or `not in game` are allowed only with `platform_reason` (one line): why it is not known, or why
the bug was not seen while playing. Set it with `tools/bug_register.py set ID --platform TEXT` (and
`--platform-reason`); `add` takes the same options. The tracker test fails when it is missing. The page's fact table
shows it as "Platform or emulator".

## CHIM bugs

The [CHIM Engine tracker](CHIM_TRACKER.md) lists every bug of the CHIM engine (its streaming and
memory, world format, builder stage, stairs and collision on CHIM worlds, rendering and performance).
The rule:

- A bug is a CHIM bug when its `chim` field names its part: `streaming` (engine streaming and memory),
  `format` (world format), `builder`, `stairs` (stairs and collision on CHIM worlds), `rendering`
  (rendering and visibility) or `performance`.
- Every ID that starts with `CHIM-` and every bug of the `chim-streamer` family is a CHIM bug. `render`
  marks such a bug automatically when it lacks a part (from its title and place; it prints the choice,
  which `set ID --chim PART` corrects), so bugs registered on other branches appear after a merge and
  one render. `add` does the same.
- Any other bug joins with `set ID --chim PART` when its cause or repair lies in CHIM (for example a
  stair fault that only CHIM worlds show). Legacy bugs that CHIM is meant to remove stay off the page.
- A CHIM bug carries its [found-in-build](#found-in-build) record with a CHIM version and world format.

`tools/bug_register.py render` writes the page together with the register; the tracker test fails when
the page is stale, when a CHIM bug is missing from it, or when a `CHIM-` ID lacks its part. The page
header gives the CHIM version (from `CHIM_VERSION`), the open, fixed and closed counts per part, and the
last 10 journal entries that name a CHIM bug, newest first, so a journal entry that names a CHIM bug
is followed by a render like any other register change.

## Screenshots

Evidence frames on a bug page follow the project's documentation image convention; there is no
separate image folder for bugs:

- One file per frame in `docs/images/`, named `amiwind-v<version>-<name>.png` after the build it shows
  (`amiwind-v0.0.33-chim-specks-bridge.png`); short clips as `.gif`. PNG at most 1 MiB, GIF at most
  4 MiB (the release limits in `tools/release.py`). Optimise (palette PNG, maximum compression) and crop
  to the game view; one large frame per point (2x nearest-neighbour scaling) rather than small contact
  sheets. Never edit, brighten or repaint a frame.
- Each file is listed in `tools/release.py` (`DOCUMENTATION_IMAGES`, or `DOCUMENTATION_CLIPS` for a
  GIF), in `tools/release-files.json`, and re-included in `.gitignore` with its own line
  (`!/docs/images/<file>`).
- The page shows it with a caption naming the build (playtest version and commit), the place and pose
  (map, position, view angle, `dbg` command if any), the game time and whether the headlamp was on, for
  example:

  ```markdown
  ![Specks, CHIM Preview 1 (engine 0d8bf4f), Balmora bridge, noon, headlamp off](../images/amiwind-v0.0.33-chim-specks-bridge.png)
  ```

- The tracker test fails when a page links a frame outside `docs/images/`, a missing file, a wrong
  name, a file over the limit, or one not listed in all three places. The CHIM Engine tracker marks a
  bug whose page has frames with a link to its first frame.

## Duplicates and similar bugs

**Duplicates.** A report that turns out to be the same fault as an existing one keeps its ID (IDs are never
reused or deleted). It is closed with the status "duplicate of <ID>" and a link, `duplicate_of` names that ID, and its
evidence moves to the original. Example: BUILD-SEYDA-PRIVATE-STAGES-31, closed as a duplicate of BUILD-SEYDA-REGEN-30.

**Look it up first.** Before adding a bug, search the register with its symptom words
(`tools/bug_lookup.py WORDS`). A problem seen again gets a report line on its existing entry
(`tools/bug_register.py report`) and the version in `persists_in`, never a new ID. `add` prints the open bugs whose
titles are closest to the new one and refuses a nearly identical title; `--not-duplicate` adds it anyway, after reading
them.

**Persisting means scheduled.** A bug seen in a second release goes onto the next release's work list the day it is
seen again, with its repair plan. `tools/bug_register.py persisting` lists every open bug seen in three releases or
more with the reason it is not fixed yet: waiting on a missing dependency (`waiting_on`), deferred by the maintainer
(`deferred`), or named on the release's work list (`--todo FILE`). With `--fail` it exits 1 when one has none, and the
release check runs it that way.

**Similar bugs.** Bugs that share a cause or a mechanism stay separate entries (each has its own symptom,
place and verification), but they share one `family` and every page lists the others (generated), and a repair is checked
against the whole family, not only the bug that prompted it. Fix the shared layer once rather than each
instance; a family that keeps growing is a sign the shared rule or gate is missing.

## Families

Generated from [`families.json`](families.json) and the `family` field in [`bugs.json`](bugs.json); each
family links to its list in the register.

<!-- BEGIN GENERATED FAMILIES: edit docs/bugs/families.json and bugs.json, then run tools/bug_register.py render -->

| Family | Key | Bugs (open of total) | Shared cause or rule |
| --- | --- | --- | --- |
| [Vivec preview frame and its joins to the world](../BUGS.md#vivec-preview-frame-and-its-joins-to-the-world-vivec-frame-edge) | `vivec-frame-edge` | 4 of 8 | The Vivec Arena preview is one isolated frame: what lies at or beyond its edge (canton cuts, sea, bridges, the open-world maps around it) is missing, cut or wrong until the world streamer joins Vivec to the world. |
| [Collision shapes and climbing (stairs, ramps, walkways)](../BUGS.md#collision-shapes-and-climbing-stairs-ramps-walkways-stairs-collision) | `stairs-collision` | 46 of 75 | Convex collision proxies invent steep faces or bury authored surfaces; Morrowind collides with authored geometry (step up 34 units, slope up to 46 degrees). Rule: follow_original_stair_rules plus a walkability gate. |
| [Distance drawing (horizon, fog, sky, far edges)](../BUGS.md#distance-drawing-horizon-fog-sky-far-edges-distance-drawing) | `distance-drawing` | 15 of 22 | Far-plane fog, the skyline fill, distant sprites and resident ground. |
| [Seyda Neen recorded stage](../BUGS.md#seyda-neen-recorded-stage-seyda-recorded) | `seyda-recorded` | 0 of 8 | Recorded v0.0.31 maps are kept byte for byte; their heap headroom limits what can be added and the public builder cannot regenerate them. |
| [Content silently missing from a build](../BUGS.md#content-silently-missing-from-a-build-build-content-missing) | `build-content-missing` | 48 of 110 | Every omission is receipted; payload and entity counts are compared with the last release; shipped features are on by default. |
| [Builder breaks and reproducibility](../BUGS.md#builder-breaks-and-reproducibility-builder-from-scratch) | `builder-from-scratch` | 34 of 99 | The repository builder builds the whole game from the user's own data with no private step, byte for byte the same each time. |
| [Build speed](../BUGS.md#build-speed-build-speed) | `build-speed` | 168 of 285 | Every stage on the shared worker pool; per-stage time and CPU in the build profile. |
| [Build reuse keys and output attribution](../BUGS.md#build-reuse-keys-and-output-attribution-build-cache-reuse) | `build-cache-reuse` | 70 of 148 | A unit is rebuilt only when the content hash of all its inputs changes or its output is missing or damaged. Keys never under-declare (a missed input allows a wrong reuse) and should not over-declare (a file no output depends on forces rebuilds); outputs carry no wall-clock values; every changed file is credited to the stage that wrote it. |
| [Console, keyboard and mouse input](../BUGS.md#console-keyboard-and-mouse-input-console-input) | `console-input` | 8 of 21 | The console line editor, qualifier keys and the emulator key path. |
| [Music and sound](../BUGS.md#music-and-sound-audio) | `audio` | 56 of 80 | The mixer must stay fed through loads and scene changes; music starts after loads settle. |
| [Lighting, lamps and night](../BUGS.md#lighting-lamps-and-night-lighting-night) | `lighting-night` | 36 of 59 | Morrowind lights become Quake light entities baked by the light compiler and animated with lightstyles; night tables and dynamic lights follow the original. |
| [First-person hands and torch](../BUGS.md#first-person-hands-and-torch-torch-hands) | `torch-hands` | 15 of 50 | First-person hands, punches and the carried torch. |
| [Map heap and memory budget](../BUGS.md#map-heap-and-memory-budget-heap-memory) | `heap-memory` | 32 of 59 | The heap model must match what the loader actually allocates; strict heap gate, hard ceiling always fatal. |
| [Engine table limits](../BUGS.md#engine-table-limits-engine-limits) | `engine-limits` | 24 of 53 | Fixed engine tables (models, entities, faces, texinfo, flames, lamps, door rows) are checked by the builder before a map ships, never discovered in play. |
| [Mesh converter geometry](../BUGS.md#mesh-converter-geometry-converter-geometry) | `converter-geometry` | 81 of 109 | Converted faces must be planar, wound to their plane, non-degenerate and within engine ranges; checked by the face validator. |
| [World storage and duplication](../BUGS.md#world-storage-and-duplication-world-storage) | `world-storage` | 6 of 11 | Every asset stored once and placed by reference (world streamer); map lumps carry only what the engine uses. |
| [Loading and disk reads](../BUGS.md#loading-and-disk-reads-disk-loading) | `disk-loading` | 24 of 32 | Load time follows bytes read and seeks on FFS; measured with read counters, not wall time alone. |
| [Rendering cost and visibility](../BUGS.md#rendering-cost-and-visibility-render-performance) | `render-performance` | 39 of 54 | Read the visibility data and renderer counters before any performance claim. |
| [CHIM world streamer](../BUGS.md#chim-world-streamer-chim-streamer) | `chim-streamer` | 58 of 136 | The CHIM streamer keeps Quake's visibility effective and its renderer counters must not get worse. |
| [FPU and CPU behaviour (68040/68060)](../BUGS.md#fpu-and-cpu-behaviour-6804068060-fpu-cpu) | `fpu-cpu` | 13 of 22 | Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. |
| [Emulator measurement method](../BUGS.md#emulator-measurement-method-benchmark-method) | `benchmark-method` | 13 of 17 | Emulator numbers are relative until a hardware number exists; same-session runs with a drift control. |
| [Disk images, partitions and launchers](../BUGS.md#disk-images-partitions-and-launchers-disk-image-layout) | `disk-image-layout` | 13 of 26 | Classic FFS limits: partitions under 2 GiB, few files per directory; launchers list every disk. |
| [Morrowind editions, archives and inputs](../BUGS.md#morrowind-editions-archives-and-inputs-game-data-editions) | `game-data-editions` | 8 of 13 | The builder reads the user's data the way Morrowind does (archive order, loose files) and checks inputs against known versions. |
| [Object placement and in-game geometry](../BUGS.md#object-placement-and-in-game-geometry-placement-geometry) | `placement-geometry` | 19 of 33 | Placed objects match the original (OpenMW A/B at the same pose). |
| [Actors and NPCs](../BUGS.md#actors-and-npcs-actors-npc) | `actors-npc` | 223 of 305 | Actor placement, models and behaviour; the actor placement gate. |
| [Harvestable plants](../BUGS.md#harvestable-plants-harvest) | `harvest` | 11 of 23 | Harvest catalogues are built by the builder for the shipped maps and counted by the entity tracker. |
| [Town and interior import](../BUGS.md#town-and-interior-import-town-import) | `town-import` | 11 of 18 | The town importer converts every town and interior within engine limits; doors lead somewhere. |
| [Scene changes, arrivals and handoffs](../BUGS.md#scene-changes-arrivals-and-handoffs-transitions-arrivals) | `transitions-arrivals` | 15 of 40 | Cell, region and scene changes keep the player, view, equipment and sound intact. |
| [Menus, HUD, map screen and text](../BUGS.md#menus-hud-map-screen-and-text-ui-text) | `ui-text` | 116 of 194 | Menus, HUD, map screen, fonts and messages. |
| [Debug commands and remote control](../BUGS.md#debug-commands-and-remote-control-debug-commands) | `debug-commands` | 148 of 187 | dbg commands, teleports, debug map loads and the remote console. |
| [Boot and engine start-up](../BUGS.md#boot-and-engine-start-up-boot-startup) | `boot-startup` | 8 of 18 | The boot check and engine start-up report problems clearly and never stop the game silently. |
| [Game logic (QuakeC) and saves](../BUGS.md#game-logic-quakec-and-saves-game-logic) | `game-logic` | 349 of 491 | QuakeC entities, saves and game state. |
| [Gates, CI and tests](../BUGS.md#gates-ci-and-tests-tests-ci) | `tests-ci` | 155 of 290 | A check that is skipped, tests the wrong tree or depends on the host is not a check; skips fail loudly. |
| [Development tooling, receipts and packaging](../BUGS.md#development-tooling-receipts-and-packaging-tracker-tooling) | `tracker-tooling` | 156 of 270 | Receipts, packaging, development tools and the tracker itself. |

<!-- END GENERATED FAMILIES -->

Add a family to `families.json` when a new shared cause or area appears; a bug that fits none gets the
closest family until a better one exists.
