#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bug register: docs/bugs/bugs.json is the source; docs/BUGS.md, the fact table and the
"Bugs in the same category" section of every report page, the families table in
docs/bugs/README.md and the CHIM Engine tracker (docs/bugs/CHIM_TRACKER.md) are generated
from it.

Usage:
  bug_register.py render        rewrite every generated part (register, pages, families table,
                                CHIM tracker); first marks every CHIM- ID and chim-streamer bug
                                that lacks its CHIM part (printed, saved to bugs.json); makes the report
                                page of every entry, live or archived, that lacks one and lists it in
                                release-files.json
  bug_register.py check         validate bugs.json; fail if any generated part is stale, an entry has no report
                                page, a page is not linked in docs/BUGS.md, a page or a link has no entry, or
                                a page is missing from tools/release-files.json
  bug_register.py render --touched ID...
  bug_register.py check --touched ID...
                                the same for the named entries only (the intake after one write): their pages,
                                the pages that list them, BUGS.md, README.md and (for a CHIM entry) the CHIM
                                tracker; the check validates those entries and the rules between entries that a
                                write can break. The full render and check (no --touched) stay the gates' and
                                the folds' (see "ONE WRITE, ITS OWN PAGES" below)
  bug_register.py add ID --title T --found VERSION --reported-by WHO --where TEXT
                         --severity S --severity-reason TEXT --family KEY
                         [--found-date YYYY-MM-DD] [--reproduction R] [--related ID...]
                         [--status TEXT] [--tag T...] [--chim PART] [build options]
                         [--map JSON] [--coordinates JSON] [--clicked-on JSON] [--feature KEY]
                                add an open bug (its report page is made by the tool, from the entry);
                                --feature names its row of docs/complete-game.json, required for an entry
                                filed on or after FEATURE_REQUIRED_FROM
  bug_register.py set ID [--state open|fixed|closed] [--fixed-in V] [--status TEXT]
                         [--owner-accepted V|none] [--tag T...] [any fact option of add]
                         [--duplicate-of ID] [--persists-in V...] [--chim PART] [build options]

Build options (the build a bug was found in, docs/bugs/README.md "Found in build"):
  --from-build build.json       fill them from a build receipt (and PLAYTEST-MANIFEST.json
                                beside it): playtest version, source, engine and world
                                commits, CHIM version and world format
  --build-name N --source-commit C --engine-commit C --world-commit C|none
  --chim-version V|none --chim-format F|none --unknown-reason TEXT --build-note TEXT
                                set or override single values ("unknown" needs a reason)
  bug_register.py set ID --state fixed|closed --role ROLE --approved yes|no|not-asked [--closed-in V]
                         [--commit SHA] [--gate N] [--reason KIND [--reason-of ID]] [--reason-note T]
                                the Closed record (docs/bugs/README.md "Status"): who closed it (a role),
                                when (UTC, now), the version, the maintainer's approval and the explanation
                                (fixed; or not-a-bug, duplicate, superseded, outdated)
  bug_register.py set ID --reason cannot-reproduce|not-enough-information|reported-not-reproduced
                         --reason-at AT --reason-version V [--reason-note T]   the judgement of an open bug
  bug_register.py set ID [--map JSON] [--coordinates JSON] [--clicked-on JSON]
                                the place, as the debug HUD shows it; "Clicked on" is the target clicked in
                                the debug HUD (insert if applicable / available)
  bug_register.py reopen ID --version V --at AT --role ROLE [--seen-in BUILD] [--commit SHA] [--what T]
                         [--map JSON] [--coordinates JSON] [--clicked-on JSON] [--by CAUSE] [--note T]
                                a fixed or closed bug came back: the next reopening is appended (its window
                                from the closing to the commit it was seen at) and the Closed record moves
                                into the closed history; nothing is ever rewritten
  bug_register.py regressions [--json]
                                every entry that came back, each reopening with its window and the entry's
                                regression guard (or "no guard")
  bug_register.py append-only --base REF [--git "CMD"]
                                refuse a reopening or a closed-history record of REF that was changed or
                                removed (both lists only grow)
  bug_register.py report ID --version V --at "YYYY-MM-DD HH:MM +ZZZZ" [--note TEXT] [--build NAME]
                         [--who WHO] [--map JSON] [--coordinates JSON] [--clicked-on JSON]
                                add a report line (found or reported again; where, by whom); two or more
                                make an open bug PERSISTING (heading on its page, own section in the
                                register and tracker); a fixed or closed page says "Reported N times before"
  bug_register.py checked ID --at AT --version V --how "in play"|"a test"|"a build"|"a report" --seen yes|no
                                the newest look at the fault (the Last checked row)
  bug_register.py backfill-since [--git "CMD"] [--no-history]
                                fill the Filed record of every entry and the Closed record of every fixed and
                                closed one from its own data and the register's git history ("not recorded"
                                where they have none), turn the old regressions lists into reopenings, and
                                write every regression guard from the look book and the REGRESSION markers;
                                idempotent; prints what it wrote and the counts
  bug_register.py backfill FILE [--overwrite] [--pages]
                                merge facts from a JSON list of records (same keys as
                                bugs.json) into the register: fills missing facts only
                                unless --overwrite; related links are made symmetric;
                                --pages also reads hand-written fact tables (they win)
  bug_register.py link ID OTHER --kind variant|related --why TEXT
                                link two entries both ways as a probable variant of the same fault
                                or as possibly related (also inside one family); both pages show it
                                under "Possibly related"; linking again changes the kind and reason
  bug_register.py set ID --feature KEY|none
                                the row of docs/complete-game.json it belongs to (a feature, a part or an
                                outside part), shown in the Feature row under Family
  bug_register.py feature --from FILE
                                link many entries at once: FILE is a JSON object {"ID": "KEY", ...}; an
                                unknown ID or a key that names no row refuses the whole file
  bug_register.py lock --hold [--max-seconds N] | lock --status
                                hold the register lock of this checkout until standard input
                                closes (prints "LOCKED <token>"; a command run with that token in
                                BUG_REGISTER_LOCK_TOKEN runs under it), or say who holds it

One writer at a time: every command but `persisting` and `lock --status` runs under the register lock of its
checkout (.bug_register/register.lock, ignored by git and by the source package) and waits for it; bugs.json and its
archives are written by compare-and-swap (the file read is checked again just before it is replaced) and every file
through a temporary file that is moved into place.

One write, its own pages: add, set, report, reopen, step, note, link and checked validate and render only what the
write changed (the entries it touched, the pages that show them, BUGS.md, README.md, the CHIM tracker for a CHIM
entry); --all on any of them validates and renders the whole register as before. render, check, backfill,
backfill-since and feature are whole-register commands.

Schema (docs/bugs/bugs.schema.json): a list of objects, one per bug, unique "id"; "state" is
open, fixed (a correction shipped in "fixed_in" with verification) or closed (not a bug, a
duplicate, superseded or outdated); every entry carries its "filed" record, a fixed or closed one its
"closed" record; "closed_history" and "reopenings" only grow. Bugs found from v0.0.30 on (ID suffix 30 or
higher) must carry every fact field (FACTS). Families: docs/bugs/families.json. Rules and the
report template: docs/bugs/README.md.
"""
import argparse
import collections
import datetime
import errno
import functools
import hashlib
import json
import os
import posixpath
import re
import secrets
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs' / 'bugs' / 'bugs.json'
ARCHIVE_DIR = ROOT / 'docs' / 'bugs' / 'archive'
# Frozen archives of bugs.json, read in this order after it: (file, last version series it holds). A fixed or
# closed, non-persisting bug rotates into the first archive whose last series is at or above the series it was
# first found in (bugs found before v0.0.29 go into the first). One archive per range keeps every file well under
# the 256 KiB release text limit (TRACKER-REGISTER-SIZE-33, TRACKER-REGISTER-SIZE-36); a range that nears its
# warning line is split the same way: add a row, run render.
ARCHIVES = ((ARCHIVE_DIR / 'bugs-to-v0.0.31.json', 31),
            (ARCHIVE_DIR / 'bugs-v0.0.32.json', 32),
            (ARCHIVE_DIR / 'bugs-v0.0.33.json', 33),
            (ARCHIVE_DIR / 'bugs-v0.0.34-v0.0.35.json', 35),
            # 2026-10-23: the merge of the v0.0.41-dev line into the interiors line took bugs.json to 76 % of its
            # 1 MiB limit; the rotation moves on to v0.0.36 (TRACKER-REGISTER-SIZE-36's method)
            (ARCHIVE_DIR / 'bugs-v0.0.36.json', 36),
            # 2026-10-23 12:56 +0300 / 2026-10-23 09:56 UTC: the v0.0.48-rc1 merge of four fix branches took bugs.json
            # to 76 % (798,119 of 1 MiB); the rotation moves on to v0.0.40 (about 47 KB out, TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.37-v0.0.40.json', 40),
            # 2026-10-23 15:40 +0300 / 2026-10-23 12:40 UTC: the rc1 guard fixes and their findings took bugs.json to
            # 75.1 % (787,205 bytes); the rotation moves on to v0.0.42 (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.41-v0.0.42.json', 42),
            # 2026-10-24 00:42 +0300 / 2026-10-23 21:42 UTC: the dev2 try 14 and rc1 findings took bugs.json to 75.4 %
            # (790,329 bytes); up to v0.0.44 left 74.5 % and up to v0.0.46 74.0 %, so the rotation moves on to v0.0.47,
            # the last release (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.43-v0.0.47.json', 47),
            # 2026-10-26 22:30 +0200 / 2026-10-26 20:30 UTC: v0.0.53-dev alone stood at 95.0 % of the 1 MiB limit
            # (996,295 bytes) and the door check's register lines took bugs.json over the 95 % line (gate 4061); the
            # rotation moves on to v0.0.51, a release before the last (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.48-v0.0.51.json', 51),
            # 2026-10-30: the merge of v0.0.57-dev1 into the alive branch took bugs.json to 95.0 % (996,377 bytes,
            # gate 4681); the rotation moves on to v0.0.54, a release before the last two (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.52-v0.0.54.json', 54),
            # 2026-10-31: the v0.0.58 dev line's merge of the dialogue work took docs/BUGS.md to 95.06 % of its 1 MiB
            # limit (996,775 bytes, gate 5010); up to v0.0.56 moved only 3 bugs (BUGS.md unchanged), so the rotation
            # moves on to v0.0.57, the last release, shipped the same day: 20 of its bugs are fixed or closed
            # (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.55-v0.0.57.json', 57),
            # 2026-11-02: the v0.0.59-dev5 findings and the CELL-CHANGES-59 slice 4 merge took bugs.json to 95.2 % of
            # its 1 MiB limit (997,806 bytes, gate 5738); the rotation moves on to v0.0.58, the last release
            # (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.58.json', 58),
            # 2026-11-03: the night's v0.0.59 findings and reports took bugs.json to 95.1 % of its 1 MiB limit
            # (997,410 bytes, gate 6400); nothing older is left to move, so the rotation moves on to v0.0.59, the
            # current line: its 17 fixed or closed bugs, about 22 KB (TRACKER-REGISTER-SIZE-36)
            (ARCHIVE_DIR / 'bugs-v0.0.59.json', 59))
ARCHIVE_UP_TO = ARCHIVES[-1][1]   # fixed or closed bugs first found in v0.0.40 or earlier rotate into an archive
# Archive files of earlier layouts: still read when present, emptied into ARCHIVES and removed by render.
RETIRED_ARCHIVES = (ARCHIVE_DIR / 'bugs-v0.0.29-v0.0.33.json',)
FAMILIES = ROOT / 'docs' / 'bugs' / 'families.json'
REGISTER = ROOT / 'docs' / 'BUGS.md'
README = ROOT / 'docs' / 'bugs' / 'README.md'
PAGES = ROOT / 'docs' / 'bugs'
BEGIN = '<!-- BEGIN GENERATED BUG REGISTER: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->'
END = '<!-- END GENERATED BUG REGISTER -->'
FACTS_BEGIN = '<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->'
FACTS_END = '<!-- END GENERATED FACTS -->'
CAT_BEGIN = '<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->'
CAT_END = '<!-- END GENERATED CATEGORY -->'
FAM_BEGIN = '<!-- BEGIN GENERATED FAMILIES: edit docs/bugs/families.json and bugs.json, then run tools/bug_register.py render -->'
FAM_END = '<!-- END GENERATED FAMILIES -->'
PERS_BEGIN = '<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->'
PERS_END = '<!-- END GENERATED PERSISTING -->'
ACCOUNT_BEGIN = '<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->'
ACCOUNT_END = '<!-- END GENERATED ACCOUNT -->'
# a lead line, not a heading: a heading would enter the page's contents list
ACCOUNT_LEAD = '**The account written at the time** (the status text, in full):'
REPORT_VERSION_RE = re.compile(r'^v\d+\.\d+\.\d+(?:-[a-z]+\d*)?$')
REPORT_AT_RE = re.compile(r'^\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2} [+-]\d{4})?$')
PERSISTING_MIN = 2
CHIM_TRACKER = ROOT / 'docs' / 'bugs' / 'CHIM_TRACKER.md'
# docs/BUG_JOURNAL.md (the hand-written journal) was merged into the entries and removed on 16 November 2026
CHIM_VERSION_FILE = ROOT / 'CHIM_VERSION'
# Generated pages inside docs/bugs that are not report pages.
GENERATED_PAGES = ('README.md', 'CHIM_TRACKER.md')
CAT_HEADING = '## Bugs in the same category'
ID_RE = re.compile(r'^(AW-\d{8}-\d{2}|[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]{2,3}|[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-0[0-9])$')
FIELDS = {'id': str, 'title': str, 'state': str, 'fixed_in': (str, type(None)),
          'owner_accepted': (str, type(None)), 'status': str, 'report': (str, type(None))}
# Facts every bug found from v0.0.30 on must carry (project requirement, 9 October 2026).
FACTS = ('reported_by', 'found_date', 'found_in', 'where', 'reproduction', 'duplicate_of', 'persists_in',
         'severity', 'severity_reason', 'family', 'related')
OPTIONAL = ('tags', 'chim', 'build', 'reports', 'platform', 'platform_reason', 'waiting_on', 'deferred',
            'fix_commit', 'fixed_date', 'todo', 'closure', 'history', 'links',
            # REGISTER-STATUS-SINCE-NOT-SHOWN-72, REGISTER-COORDINATES-ROW-72, REGISTER-REGRESSIONS-UNIFIED-72 (5 December
            # 2026): the Filed and Closed records, the closed history and the reopenings (the old regressions lists),
            # an open bug's judgement, the last check, the place, the regression guard
            'filed', 'closed', 'closed_history', 'reopenings', 'status_reason', 'last_checked', 'map', 'coordinates',
            'clicked_on', 'guard',
            # TRACKER-FEATURE-LINKING-72 (5 December 2026): the row of docs/complete-game.json the entry belongs to
            'feature',
            # STALEMATE-HUNTER: the stale review's marks, copied from docs/bugs/stalemate.json by the hunted command
            'hunted',
            # the old regressions list: kept by every write (never dropped), refused by the check until backfill-since
            # has turned it into reopenings
            'regressions')
# POSSIBLY RELATED (TRACK-POSSIBLY-RELATED-LINKS-69, 26 November 2026): "links" {OTHER-ID: {"kind": "variant" |
# "related", "why": one line}} names entries that are probably the same fault seen another way ("variant") or that may
# share its cause ("related"), also inside one family, where "related" is refused because the family list already
# shows every member, but not which of them are probably one fault. Both ways, never a merge: each entry keeps its own
# symptom, timeline and verification. `link A B --kind K --why W` writes both; validate refuses a one-way link; both
# pages show the links under "Possibly related" in the category block, with the linked entry's state: a fixed or closed
# one listed there may have come back.
LINK_KINDS = (('variant', 'Probable variant of the same fault'), ('related', 'Possibly related'))
LINK_KIND_KEYS = tuple(k for k, _ in LINK_KINDS)
# HOW A BUG IS CLOSED (the closure schema, decided for the project, 16 November 2026, docs/bugs/README.md "Closure"):
# "closure" is the list of its closure steps, each {stage, who, where, when, how, why}, in time order:
#   stage  fixed in source | shipped | confirmed in play | confirmed by the maintainer | confirmed by a tester |
#          confirmed by a build | confirmed by a test
#   who    a role, never a name (a gated commit, the opening journey, an end-of-quest session, a release build, the
#          maintainer, a tester, a test module)
#   where  the version and the commit or build ("v0.0.66-dev2 (505a6332)", "v0.0.66-dev5 build 2026_11_15_...")
#   when   the date (YYYY-MM-DD, or with the time and offset as a report's "at")
#   how    the check: a test module, a journey step, a session file, a build log, a report
#   why    what the check shows
# A fix is closed internally when it has a "fixed in source" step and a "shipped" step (a numbered build holds it),
# and altogether when a "confirmed ..." step follows; state fixed means altogether. RATCHET: a bug fixed in v0.0.66 or
# later (fixed_in) is refused as fixed without a shipped step naming fixed_in and a confirmed step; a builder- or
# tooling-only fix is confirmed by a build or a test, whose "why" says why no play check applies. Entries fixed before
# the rule keep their state; the sweep of 16 November 2026 filled the steps where the evidence was there.
# "history" holds the dated facts that are neither a sighting (reports) nor a closure step: {at, version?, note}
# (a cause found, a design decided, a deferral); the journal page is generated from reports, history and closure.
STAGES = ('fixed in source', 'shipped', 'confirmed in play', 'confirmed by the maintainer', 'confirmed by a tester',
          'confirmed by a build', 'confirmed by a test')
CONFIRMED_STAGES = tuple(s for s in STAGES if s.startswith('confirmed'))
STEP_KEYS = ('stage', 'who', 'where', 'when', 'how', 'why')
HISTORY_KEYS = {'at', 'version', 'note'}
CLOSURE_RATCHET_SERIES = 66
STEP_WHERE_RE = re.compile(r'^v\d+\.\d+\.\d+(?:-[a-z]+\d*)?(?:\s|$|[(,:])')
# How a fix is recorded (TRACKER-DONE-VIEW-66, 13 November 2026): the commit that fixed the bug, the local date of the fix
# and the planning item that carried the work. Optional, only on a fixed bug; filled by `set --fix-commit --fixed-date --todo`.
FIX_COMMIT_RE = re.compile(r'^[0-9a-f]{7,40}$')
FIXED_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
TODO_ID_RE = re.compile(r'^[A-Z0-9][A-Z0-9-]*[A-Z0-9]$')
# Why an open bug is not fixed yet (the maintainer, 24 October 2026: "lacks dependency"): waiting_on is "Lacks dependency:
# <system>" (MWScript function, object state, inventory, journal, combat, jail system, renderer ...), deferred the
# maintainer's written deferral "YYYY-MM-DD: reason". A bug open in LONG_PERSISTING releases or more needs one of them
# or a place on that release's TODO list (persisting command, the release guard).
WAITING_PREFIX = 'Lacks dependency: '
DEFERRED_RE = re.compile(r'^\d{4}-\d{2}-\d{2}: \S.*$')
LONG_PERSISTING = 3
# Platform or emulator a bug was seen on (project requirement, 11 October 2026): "platform" in bugs.json, e.g.
# "FS-UAE 3.1.66, JIT, A1200 68040 preset", "WinUAE 6.0.1", "A1200 + 68060 accelerator". Required for the maintainer's
# game-side reports on numbered builds from v0.0.36 on; "unknown" or "not in game" only with platform_reason.
PLATFORM_FROM_SERIES = 36
PLATFORM_UNKNOWN = ('unknown', 'not in game')
# Families whose bugs live in the builder or tooling, not in the running game: no platform needed.
PLATFORM_EXEMPT_FAMILIES = ('build-speed', 'build-cache-reuse', 'build-content-missing', 'builder-from-scratch',
                            'tracker-tooling', 'tests-ci', 'disk-image-layout')
# CHIM Engine tracker (docs/bugs/CHIM_TRACKER.md): a bug is a CHIM bug when its "chim" field names
# its part. Required for every CHIM- ID and every bug of the chim-streamer family; any other bug
# opts in when its cause or repair is in the CHIM engine, world format, builder stage or streaming.
CHIM_PARTS = (('streaming', 'Engine streaming and memory'), ('format', 'World format'), ('builder', 'Builder'),
              ('stairs', 'Stairs and collision on CHIM worlds'), ('rendering', 'Rendering and visibility'),
              ('performance', 'Performance'))
CHIM_PART_KEYS = tuple(k for k, _ in CHIM_PARTS)
CHIM_FAMILY = 'chim-streamer'
# The build a bug was found in (project requirement, 9 October 2026): "build" in bugs.json.
BUILD_KEYS = ('name', 'source_commit', 'engine_commit', 'world_commit', 'chim_version', 'chim_format',
              'unknown_reason', 'note')
BUILD_SOURCE = 'source'
COMMIT_RE = re.compile(r'^[0-9a-f]{7,40}$')
CHIM_VERSION_RE = re.compile(r'^\d+\.\d+\.\d+$')
CHIM_FORMAT_RE = re.compile(r'^\d+\.\d+$')
# A numbered build (playtest, release candidate or release); a found_in like this needs "build".
BUILD_RE = re.compile(r'^v\d+\.\d+\.\d+(-(dev|rc)\d+)?$')
IMAGES = ROOT / 'docs' / 'images'
# Frames on bug pages follow the documentation image convention: docs/images/amiwind-v<version>-<name>.png
# (or .gif clips), listed in tools/release.py, tools/release-files.json and the .gitignore exceptions.
IMAGE_NAME_RE = re.compile(r'^amiwind-v\d+\.\d+\.\d+(-[a-z]+\d*)?-[a-z0-9]+(-[a-z0-9]+)*\.(png|gif)$')
IMAGE_REF_RE = re.compile(r'\]\(((?:\.\./)*images/[^)\s]+|[^)\s]*\.(?:png|gif|jpe?g))(?:\s+"[^"]*")?\)')
IMAGE_LIMITS = {'.png': 1048576, '.gif': 4194304}
IMAGE_MAGIC = {'.png': (b'\x89PNG\r\n\x1a\n',), '.gif': (b'GIF87a', b'GIF89a')}
STATES = ('open', 'fixed', 'closed')
REPRODUCTION = ('always', 'sometimes', 'once', 'unknown')
SEVERITIES = ('critical', 'high', 'medium', 'low')
REPORTERS = ('owner', 'developer', 'review', 'audit', 'test', 'build', 'ci', 'unknown')
# How a reporter value reads in the pages: the value 'owner' stays in the data, the page says who that is.
REPORTER_SHOWN = {'owner': 'maintainer'}
REPORTER_RE = re.compile(r'^(%s|gate:[a-z0-9][a-z0-9-]*)$' % '|'.join(REPORTERS))
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
FACTS_FROM_SERIES = 30
# Optional cross-cutting tags; each gets its own list below the register table.
TAGS = ('performance',)
VERSION_RE = re.compile(r'^v\d+\.\d+\.\d+(-[a-z]+\d*)?$')
# A development line such as v0.0.32-dev is a branch, not a shipped build (numbered -devN builds are).
DEV_LINE_RE = re.compile(r'^v\d+\.\d+\.\d+-dev$')
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December')
ORDER = {'open': 0, 'fixed': 1, 'closed': 2}

# THE STATUS ROWS (REGISTER-STATUS-SINCE-NOT-SHOWN-72, decided for the project on 5 December 2026): three rows head every
# report page's facts table, and Status and Last checked are columns of docs/BUGS.md; all are generated from typed
# fields only, never from the free-text status:
#   Status         Open | Fixed | Closed | Unknown (kind), since D, in V. The stored state stays open, fixed or closed
#                  (every tool reads it); an Unknown entry is an open one and counts as open everywhere, never as
#                  closed. Unknown always names its kind (UNKNOWN_WORDS; plain "Unknown" is never shown): Unknown
#                  (stale) for an open entry with no sighting and no check in the last STALE_RELEASES releases, Unknown
#                  (cannot reproduce) and Unknown (not enough information) for a judged one. A newer sighting or check
#                  makes it Open again; a closing makes it Fixed or Closed. Derived when the pages are rendered, never
#                  stored or typed.
#   Last checked   the newest look at it: the date and the UTC time ("time not recorded" for a date alone), the version
#                  and how (in play, a test, a build, a report); "Not checked since it was reported" when there is none.
#   Status reason  a kind of REASON_KINDS, then one line of detail.
#   Filed          who filed it (a role), when (UTC) and in which version: the "filed" record of every entry.
#   Closed         who closed it, when, in which version, whether the maintainer approved it and the explanation (fixed,
#                  not a bug, a duplicate of X, superseded by X, outdated, not recorded): the "closed" record of a fixed
#                  or closed entry. Fixed and Closed in the Status row are "since" this record.
#   Reopened       one line per reopening, oldest first (only when there is one).
# THE FILING AND THE CLOSING ARE TWO RECORDS, AND THE CLOSINGS AND REOPENINGS ONLY GROW (5 December 2026): a reopen
# appends the next entry of "reopenings" (when, version, who, seen in, the closing it reopens, the regression window from
# that closing's commit to the commit it was seen at, where, what) and moves the "closed" record into "closed_history" in
# the same write; neither list is ever edited (bug_register.py append-only). A record written at the change carries the
# UTC time (YYYY-MM-DDTHH:MMZ), the role and the version; an old one backfilled from the data carries a date alone ("time
# not recorded") or "unknown", and "not-recorded" for who. The maintainer's approval is yes, no, not-asked; its private
# reference stays in the private trackers, never here. An open entry may carry a judged status_reason
# (reported-not-reproduced, cannot-reproduce, not-enough-information) with its date and version, and last_checked, a
# look at the game that did or did not see the fault. Unknown is for open entries only. The labels are kept here once
# ("Last checked" decided for the project the same day).
STATUS_LABEL, CHECKED_LABEL, REASON_LABEL = 'Status', 'Last checked', 'Status reason'
FILED_LABEL, CLOSED_LABEL, REOPENED_LABEL = 'Filed', 'Closed', 'Reopened'
STATUS_ROWS = (STATUS_LABEL, CHECKED_LABEL, REASON_LABEL, FILED_LABEL, CLOSED_LABEL)
STALE_RELEASES = 3
# THE ONE RULE FOR A STALE OPEN ENTRY (no sighting and no check in the last STALE_RELEASES releases): its Status shows
# Unknown (True) or Open with the staleness in its Last checked and Status reason rows (False). Derived when the pages
# are rendered, never stored: changing it costs one render (bug_register.py render), no backfill.
STALE_IS_UNKNOWN = True
NOT_RECORDED = 'not-recorded'
ROLES = (('maintainer', 'the maintainer'), ('developer', 'the developer'), ('worker', 'a worker'),
         ('build-check', 'a build check'), ('tester', 'a tester'))
ROLE_KEYS = tuple(k for k, _ in ROLES)
APPROVALS = (('yes', 'approved by the maintainer'), ('no', 'not approved by the maintainer yet'),
             ('not-asked', 'the maintainer was not asked'), (NOT_RECORDED, 'the maintainer\'s approval not recorded'))
APPROVAL_KEYS = tuple(k for k, _ in APPROVALS if k != NOT_RECORDED)
# the explanation of a closing: a fixed entry's is "fixed"; a closed one's one of the rest
CLOSE_KINDS = (('fixed', 'fixed'), ('not-a-bug', 'not a bug'), ('duplicate', 'a duplicate'), ('superseded', 'superseded'),
               ('outdated', 'outdated, what it was about was replaced or removed'), (NOT_RECORDED, 'not recorded'))
CLOSE_KIND_KEYS = tuple(k for k, _ in CLOSE_KINDS)
FILED_KEYS = {'by', 'at', 'version', 'source'}
CLOSED_KEYS = {'by', 'at', 'version', 'approved', 'why', 'commit', 'gate', 'source'}
WHY_KEYS = {'kind', 'of', 'note'}
REOPEN_KEYS = {'n', 'at', 'version', 'by', 'seen_in', 'was', 'closing', 'window', 'map', 'coordinates', 'clicked_on',
               'what', 'cause', 'source'}
REOPEN_WAS = ('fixed', 'closed', 'closed internally')
WINDOW_KEYS = ('closed_version', 'closed_commit', 'seen_version', 'seen_commit')
# where a backfilled record's values came from (bug_register.py backfill-since); a record written at the change has none
RECORD_SOURCES = ('register history', 'closure step', 'report facts', 'regressions list', 'history line')
UTC_AT_RE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$')
COMMIT_IN_RE = re.compile(r'\(([0-9a-f]{7,40})\b')
# reported_by -> the role that filed it (a review, an audit or an unknown reporter names no role)
REPORTER_ROLE = {'owner': 'maintainer', 'developer': 'developer', 'test': 'build-check', 'build': 'build-check',
                 'ci': 'build-check'}
# kind: (group, the label the pages show). Groups: open, fix (a fix on its way or done), closed, unknown.
REASON_KINDS = {'seen-in-newest': ('open', 'seen in a recent build'),
                'reported-not-reproduced': ('open', 'reported, not reproduced at the last check'),
                'came-back': ('open', 'came back after its fix'),
                'fixed-in-source': ('fix', 'fixed in source, not in a release yet'),
                'fixed-shipped': ('fix', 'the fix shipped, not confirmed in play yet'),
                'fixed-confirmed': ('fix', 'the fix is confirmed'),
                'not-a-bug': ('closed', 'not a bug'),
                'duplicate': ('closed', 'a duplicate'),
                'superseded': ('closed', 'superseded'),
                'outdated': ('closed', 'outdated: what it was about was replaced or removed'),
                'not-recorded': ('closed', 'not recorded when it was closed'),
                'stale': ('unknown' if STALE_IS_UNKNOWN else 'open',
                          'not seen or checked in the last %d releases' % STALE_RELEASES),
                'cannot-reproduce': ('unknown', 'cannot be reproduced'),
                'not-enough-information': ('unknown', 'not enough information to check it'),
                'hunted': ('open', 'looked at by the stale review; not checked in play since')}
# THE STALE REVIEW'S MARK (docs/bugs/stalemate.json, tools/stale_hunter.py): an entry the review judged carries, in its
# typed field "hunted", one record per review run, copied by `bug_register.py hunted --from docs/bugs/stalemate.json`
# and never typed. A mark counts as a look for the stale rule only (the entry is not stale again until releases pass
# after it); the Last checked row keeps the looks at the fault itself. It records that the entry was looked at and what
# was proposed, nothing more: the page shows it as "Stalemate-hunted" beside the entry's own status.
HUNTED_LABEL = 'Stalemate-hunted'
HUNT_KEYS = {'at', 'version', 'run', 'verdict', 'proposal', 'decision'}
HUNT_VERDICTS = ('outdated', 'likely-fixed', 'part-of-bigger', 'still-live', 'needs-a-look')
HUNT_PROPOSALS = {'recheck': 'check again', 'close-fixed-after-check': 'check, then close as fixed',
                  'merge-with': 'merge into %s', 'park': 'park', 'keep-stale': 'keep as it is',
                  'close-outdated': 'close as outdated', 'link': 'link to %s', 'rehome': 'move to another work item'}
HUNT_DECISIONS = ('agreed', 'disagreed', 'changed')
CLOSED_KINDS = tuple(k for k, (g, _) in REASON_KINDS.items() if g == 'closed')
# THE STATUS WORD OF AN UNKNOWN ENTRY NAMES ITS KIND (decided for the project, 5 December 2026); the register's counts
# and tables keep the stale ones apart from the judged ones (status_group)
UNKNOWN_WORDS = {'stale': 'Unknown (stale)', 'cannot-reproduce': 'Unknown (cannot reproduce)',
                 'not-enough-information': 'Unknown (not enough information)'}
# an open entry stores only a judgement (with its date and version); every other kind is derived from the typed data
JUDGED_KINDS = ('reported-not-reproduced', 'cannot-reproduce', 'not-enough-information')
REASON_OF_KINDS = ('duplicate', 'superseded')          # "of" names the original, or what replaced it
REASON_KEYS = {'kind', 'note', 'at', 'version'}            # a judgement of an open entry (JUDGED_KINDS)
SINCE_UNKNOWN = 'unknown'
CHECK_HOWS = ('in play', 'a test', 'a build', 'a report')
CHECK_KEYS = {'at', 'version', 'how', 'seen', 'note'}
# a confirmed closure step is a look at the game in which the fault was not seen
CHECK_STAGES = {'confirmed in play': 'in play', 'confirmed by the maintainer': 'in play',
                'confirmed by a tester': 'in play', 'confirmed by a build': 'a build', 'confirmed by a test': 'a test'}
# the release dates the Status row counts with: the release notes' own date lines (docs/releases/notes/RELEASE-v*.md);
# a new release note can turn an open entry Unknown, so a release renders the register (bug_register.py render)
NOTES_DIR = ROOT / 'docs' / 'releases' / 'notes'
NOTE_NAME_RE = re.compile(r'^RELEASE-(v\d+\.\d+\.\d+(?:-[a-z]+\d*)?)\.md$')
NOTE_DATE_LINE_RE = re.compile(r'^(?:Release|Development snapshot|Release candidate)\b')
FINAL_RE = re.compile(r'^v\d+\.\d+\.\d+$')
# THE PLACE (REGISTER-COORDINATES-ROW-72, 5 December 2026): "map" is the map the engine loaded (its internal id, interior
# or exterior, the game it comes from, its file), "coordinates" what the debug HUD (`dbg hud on`) shows: the global and
# local position, the compass heading and the pitch of the camera (P:), the cell, the region, the object aimed at, and
# where the numbers came from. Both are optional and typed; the page shows "not recorded" without them, never a guess.
MAP_KEYS = {'id', 'type', 'game', 'file'}
MAP_TYPES = ('interior', 'exterior')
MAP_GAMES = (('base', 'the base game'), ('tribunal', 'Tribunal'), ('bloodmoon', 'Bloodmoon'))
MAP_ID_RE = re.compile(r'^[a-z0-9_][a-z0-9_-]{0,63}$')
MAP_FILE_RE = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_./-]{0,199}$')
COORD_KEYS = {'global_xyz', 'local_xyz', 'heading', 'pitch', 'cell', 'region', 'aim', 'source'}
COORD_SOURCES = (('hud', 'a picture\'s debug HUD'), ('console', 'the console'), ('save', 'a save'),
                 ('session', 'a session report'), ('journey', 'a journey report'),
                 ('map', 'a spot marked on the Toolkit Map'))   # tools/map_issues.py apply (the global position only)
AIM_KEYS = {'name', 'record', 'ref'}
# WHAT WAS LEFT-CLICKED IN `dbg hud on` MODE (the maintainer's decision, 5 December 2026: "insert if applicable /
# available"): the HUD pins the clicked target (engine aw_inspect.c: the PINNED line, its class and name, the source
# record id and reference, the model, its placement). "clicked_on" is optional and typed, on the entry and on each
# sighting and return; every field of it is optional, and it is never required.
CLICKED_KEYS = {'record', 'name', 'ref', 'entity', 'model', 'position', 'lines'}
CLICKED_LINES_MAX, CLICKED_LINE_LEN = 10, 128
OPTIONAL_PLACE = 'insert if applicable / available'
# a register tool whose add takes the place (--map, --coordinates, --clicked-on): the intake reads this marker
ADD_TAKES_PLACE = True
COMPASS =('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')       # the HUD's compass letters (engine aw_hud.c)
# A sighting (a report line) may say where and by whom it was seen (REGISTER-REGRESSIONS-UNIFIED-72).
REPORT_KEYS = {'version', 'at', 'note', 'build', 'map', 'coordinates', 'clicked_on', 'who'}
SIGHTING_WHO = ('maintainer', 'tester', 'developer', 'journey', 'session', 'build', 'gate', 'test', 'review', 'audit', 'ci',
                'unknown')
# THE REGRESSION GUARD (REGISTER-REGRESSIONS-UNIFIED-72): "guard" names what keeps an entry from coming back, its look book
# pages (tests/lookbook/pages.json) and the tests its REGRESSION markers in the code name; both ways: a page or marker
# naming the entry is on its guard, and its guard names nothing else (guard_problems; backfill-since keeps them equal).
GUARD_KEYS = {'lookbook', 'tests'}
LOOKBOOK_PAGE_RE = re.compile(r'^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$')
GUARD_TEST_RE = re.compile(r'^tests/test[a-z0-9_]*\.py(?:::[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)?$')

# ONE WRITER AT A TIME, NEVER FROM AN OLD COPY (REGISTER-CONCURRENT-WRITE-LOST-67, 26 November 2026). Two commands that
# each loaded bugs.json, changed it and wrote it back lost the earlier command's change whenever several jobs filed into
# one checkout at once (an entry, a sighting or a closure step, six times from 19 November on). So:
# - every command but `persisting` runs under the register lock of its checkout: an OS lock (flock; a byte lock on
#   Windows) on .bug_register/register.lock, a folder ignored by git and by the source package (tools/release.py
#   IGNORED_PARTS). The OS frees the lock when its holder ends, so a dead holder never blocks. A command waits for it up
#   to LOCK_WAIT_S seconds (BUG_REGISTER_LOCK_WAIT_S), says once who holds it, then refuses with nothing written. A
#   checkout where the lock cannot be made (a read-only copy) runs without it: nothing can be written there anyway.
# - compare-and-swap: load() records the SHA-256 of every file it read; just before a file is replaced it is compared
#   with what was read. A change means a writer that did not take the lock: the command is applied again to a fresh
#   read (CAS_TRIES times), then refused loudly; an old copy is never written.
# - every file is written to a temporary file in .bug_register/ (beside the target outside the checkout) and moved into
#   place, so a reader sees the old file or the new one, never half of one; a move or write refused for a moment (a
#   reader holding the file, an invalid-argument or out-of-memory error of a shared folder, REGISTER-WRITE-EINVAL-67) is
#   tried again.
# - a caller that runs several commands in a row (add, then the page, render and check) holds the lock across all of
#   them with `lock --hold`: it prints "LOCKED <token>", and a command run with that token in BUG_REGISTER_LOCK_TOKEN
#   while that holder has the lock runs under it instead of waiting for it.
LOCK_FOLDER = '.bug_register'
LOCK_NAME = 'register.lock'
LOCK_TOKEN_ENV = 'BUG_REGISTER_LOCK_TOKEN'
LOCK_WAIT_ENV = 'BUG_REGISTER_LOCK_WAIT_S'
LOCK_WAIT_S = 900
LOCK_HOLD_MAX_S = 1800
LOCK_BYTE = 1 << 30      # the byte a Windows byte lock takes: past the holder's note, which stays readable
CAS_TRIES = 3
WRITE_TRIES = 6
WRITE_RETRY_ERRNOS = {errno.EINVAL, errno.EACCES, errno.EPERM, errno.EBUSY, errno.ENOMEM, errno.EAGAIN}
_READ = {}               # what load() read: {resolved path: SHA-256 of its bytes, or None when it was not there}

# ONE WRITE, ITS OWN PAGES (REGISTER-INTAKE-QUEUE-SLOW-73, 23 December 2026). Every intake filing ran the write, then
# render, then check, and each of the three read, rendered and compared every one of the register's 2,800 report pages
# (127 MB) over the shared folder of the register worktree: about 30 s a command on a quiet local disk, minutes on the
# shared folder of a busy host, so the filings queued on the register lock for 30 to 60 minutes. Now:
# - a write (WRITES_INCREMENTAL) finds the entries it changed by comparing each entry before and after the command
#   (touched_ids), validates those and the rules between entries a write can break (validate only=), renders their
#   pages and the pages that show them (affected: the same family's pages when an entry's title, page or family
#   changes, the pages that name it when its title, page, state or fixed version changes), BUGS.md and README.md (they
#   list every entry) and the CHIM tracker when a touched entry is a CHIM bug, and writes the files whose text changed;
#   `render --touched ID...` and `check --touched ID...` do the same for named entries (the intake after its page step);
# - --all on a write, and render and check without --touched, are the whole-register commands as before: the gates, the
#   folds and the release call them, and the full check still finds whatever an incremental one cannot see (a new
#   release note that turns untouched entries Unknown, a hand edit of an untouched page, a regression guard that drifted;
#   tests/test_bug_register_incremental.py);
# - in every command each report page is read once (read_page), not three times, and a page's family list is sorted
#   once per render, not once per page. The results are the same bytes; only the work is less.
WRITES_INCREMENTAL = ('add', 'set', 'report', 'reopen', 'step', 'note', 'link', 'checked')
_PAGE_TEXT = None        # {path: text or None} while a command runs (read_page), else None: every read is a read


def read_page(path):
    """The text of a generated or report page (read_text, UTF-8), or None when it is not a file. While a command runs
    (run_command) a page is read once and its text kept for the rest of the command; write_file forgets what it
    replaces. Outside a command every call reads the file."""
    key = str(path)
    if _PAGE_TEXT is not None and key in _PAGE_TEXT:
        return _PAGE_TEXT[key]
    try:
        text = Path(path).read_text(encoding='utf-8')
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        text = None
    if _PAGE_TEXT is not None:
        _PAGE_TEXT[key] = text
    return text


class RegisterBusy(Exception):
    """The register lock stayed held past the wait: nothing was written."""


class RegisterChanged(Exception):
    """A register file changed on disk after it was read (a writer that does not take the lock)."""


def _os_lock(f):
    """Take the OS lock on the open lock file F without waiting; OSError while another holder has it."""
    if os.name == 'nt':
        import msvcrt
        f.seek(LOCK_BYTE)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _os_unlock(f):
    try:
        if os.name == 'nt':
            import msvcrt
            f.seek(LOCK_BYTE)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


def lock_path(root=None):
    return (ROOT if root is None else Path(root)) / LOCK_FOLDER / LOCK_NAME


def lock_note(path):
    """What the lock file says about its holder ({token, pid, command, since}), or {} (free, or no note)."""
    try:
        text = Path(path).read_text(encoding='utf-8').strip()
        note = json.loads(text) if text else {}
        return note if isinstance(note, dict) else {}
    except (OSError, ValueError):
        return {}


def describe_holder(note):
    if not note:
        return 'a holder that left no note'
    return 'pid %s, "%s", since %s' % (note.get('pid', '?'), note.get('command') or '?', note.get('since') or '?')


class RegisterLock:
    """The register lock of a checkout (see LOCK_FOLDER above). `with RegisterLock(command='add X'):` waits for it and
    holds it; .under is the holder's note when the command runs under a caller's `lock --hold` (its token in
    BUG_REGISTER_LOCK_TOKEN), .unavailable the reason when the lock cannot be made (a read-only copy)."""

    def __init__(self, root=None, command='', token=None, wait=None, say=None, caller_token=True):
        self.path = lock_path(root)
        self.command, self.token = command, token
        self.wait = float(wait if wait is not None else (os.environ.get(LOCK_WAIT_ENV) or LOCK_WAIT_S))
        self.say = say or (lambda text: print(text, file=sys.stderr, flush=True))
        self.caller = (os.environ.get(LOCK_TOKEN_ENV) or None) if caller_token else None
        self.f, self.held, self.under, self.unavailable = None, False, None, None

    def __enter__(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.f = os.fdopen(os.open(str(self.path), os.O_RDWR | os.O_CREAT, 0o666), 'r+b')
        except OSError as exc:
            self.f, self.unavailable = None, str(exc)
            return self
        start, said = time.monotonic(), False
        while True:
            try:
                _os_lock(self.f)
                break
            except OSError:
                note = lock_note(self.path)
                if self.caller and note.get('token') == self.caller:
                    self.under = note           # the caller's own `lock --hold` has it: this command runs under it
                    return self
                if time.monotonic() - start >= self.wait:
                    self.f.close()
                    self.f = None
                    raise RegisterBusy('the register lock %s stayed held for over %d s (%s); nothing was written: '
                                       'try again when that command has finished' % (
                                           self.path.relative_to(self.path.parents[1]).as_posix(), self.wait,
                                           describe_holder(note)))
                if not said and self.wait > 0:
                    self.say('bug_register: another register command holds the lock (%s); waiting for it, one writer '
                             'at a time' % describe_holder(note))
                    said = True
                time.sleep(0.2)
        self.held = True
        self._note({'token': self.token, 'pid': os.getpid(), 'command': self.command,
                    'since': datetime.datetime.now().astimezone().isoformat(timespec='seconds')})
        return self

    def _note(self, note):
        self.f.seek(0)
        self.f.truncate()
        if note:
            self.f.write((json.dumps(note, ensure_ascii=False) + '\n').encode('utf-8'))
        self.f.flush()

    def __exit__(self, *exc):
        if self.f is not None:
            if self.held:
                try:
                    self._note(None)
                except OSError:
                    pass
                _os_unlock(self.f)
            self.f.close()
        self.f, self.held = None, False
        return False


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    """SHA-256 of the file's bytes, or None when it is not there."""
    try:
        return _sha(Path(path).read_bytes())
    except FileNotFoundError:
        return None


_KEYS = {}


def _key(path):
    """The resolved path of a register file: the key of its digest in _READ. Resolved once per process: each resolve
    walks the path's folders, a round trip each on a shared folder (REGISTER-INTAKE-QUEUE-SLOW-73)."""
    s = str(path)
    if s not in _KEYS:
        _KEYS[s] = str(Path(path).resolve())
    return _KEYS[s]


def unchanged(expect, paths):
    """Raise RegisterChanged when a file of PATHS that load() read (EXPECT) is not what was read any more."""
    for p in paths:
        k = _key(p)
        if k in expect and file_digest(p) != expect[k]:
            raise RegisterChanged('%s changed on disk after it was read' % Path(p).name)


def write_file(path, text, root=None, check=None):
    """Write TEXT (UTF-8, line endings as given) to PATH through a temporary file moved into place. The temporary file
    lives in the checkout's .bug_register/ for a file of the checkout (no stray name ever shows in docs/bugs), else
    beside PATH. CHECK, when given, runs just before the move (the compare-and-swap of bugs.json). A write or move
    refused for a moment (WRITE_RETRY_ERRNOS) is tried again; the temporary file of a write that failed is removed by
    this code, which made it."""
    path = Path(path)
    if _PAGE_TEXT is not None:
        _PAGE_TEXT.pop(str(path), None)
    base = ROOT if root is None else Path(root)
    try:
        path.resolve().relative_to(base.resolve())
        folder = base / LOCK_FOLDER
    except ValueError:
        folder = path.parent
    folder.mkdir(parents=True, exist_ok=True)
    data = text.encode('utf-8')
    tmp = folder / ('.%s.%d.%s.tmp' % (path.name, os.getpid(), secrets.token_hex(4)))
    try:
        for attempt in range(WRITE_TRIES):
            try:
                with open(str(tmp), 'wb') as f:
                    f.write(data)
                if check:
                    check()
                os.replace(str(tmp), str(path))
                return
            except OSError as exc:
                if attempt == WRITE_TRIES - 1 or exc.errno not in WRITE_RETRY_ERRNOS:
                    raise
                time.sleep(0.2 * (attempt + 1))
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def found_series(b):
    """The version series a bug was first found in: found_in (v0.0.N...), else the ID suffix; None if unknown."""
    m = re.match(r'v0\.0\.(\d+)', str(b.get('found_in') or ''))
    if m:
        return int(m.group(1))
    return series(b['id'])


def archivable(b, up_to=ARCHIVE_UP_TO):
    """Rotation rule: fixed or closed, first found in the last archive range's series (ARCHIVE_UP_TO) or earlier,
    and not persisting."""
    n = found_series(b)
    return b.get('state') in ('fixed', 'closed') and n is not None and n <= up_to \
        and len(b.get('reports') or []) < PERSISTING_MIN


def archive_for(b, archives=ARCHIVES):
    """The archive file a rotated bug belongs in: the first range whose last series covers its found series."""
    n = found_series(b)
    for path, last in archives:
        if n <= last:
            return path
    raise ValueError('%s: found in series %s, past the last archive range' % (b['id'], n))


def archive_paths(archives=ARCHIVES, retired=RETIRED_ARCHIVES):
    """Every archive file load() reads, in order: the current ranges, then retired files still present."""
    return [p for p, _ in archives] + [p for p in retired if p.is_file()]


def load(path=DATA, archives=ARCHIVES, retired=RETIRED_ARCHIVES, rotate=None):
    """The register: bugs.json plus, for the default path (or rotate=True), every frozen archive in ARCHIVES
    order, then any retired archive file still present (same schema). The SHA-256 of every file read (None for an
    archive that is not there) is kept in _READ for the compare-and-swap of save(expect=...)."""
    raw = Path(path).read_bytes()
    _READ[_key(path)] = _sha(raw)
    bugs = json.loads(raw.decode('utf-8'))
    if path == DATA if rotate is None else rotate:
        for p in archive_paths(archives, retired):
            if p.is_file():
                raw = p.read_bytes()
                _READ[_key(p)] = _sha(raw)
                bugs = bugs + json.loads(raw.decode('utf-8'))
            else:
                _READ[_key(p)] = None
    return bugs


def split(bugs, archives=ARCHIVES):
    """(live, archived) in the order given; archived up to the last range of ARCHIVES."""
    up_to = archives[-1][1] if archives else -1
    return [b for b in bugs if not archivable(b, up_to)], [b for b in bugs if archivable(b, up_to)]


def split_archives(old, archives=ARCHIVES):
    """{archive file: its bugs in the order given} for every archive range, empty ranges included."""
    groups = {p: [] for p, _ in archives}
    for b in old:
        groups[archive_for(b, archives)].append(b)
    return groups


def rotation(bugs, archives=ARCHIVES, retired=RETIRED_ARCHIVES, path=DATA):
    """{file: text} for bugs.json and every archive that holds bugs or exists; None = a retired file to remove."""
    live, old = split(bugs, archives)
    files = {path: live_text(live)}
    for p, group in split_archives(old, archives).items():
        if group or p.is_file():
            files[p] = archive_text(group)
    for p in retired:
        if p.is_file():
            files[p] = None
    return files


def archive_text(old):
    """The archive in the live register's one-issue-per-line form (same schema, same values)."""
    return live_text(old)


def live_text(live):
    """Keep every issue intact on one line, without repeated nesting whitespace.

    The live register is near its release size warning. Its format remains an
    ordinary JSON array; field order, values and report history are unchanged.
    """
    if not live:
        return '[]\n'
    return '[\n' + ',\n'.join('  ' + json.dumps(b, ensure_ascii=False, separators=(',', ':'))
                               for b in live) + '\n]\n'


def load_families(path=FAMILIES):
    return json.loads(path.read_text(encoding='utf-8'))


def save(bugs, path=DATA, archives=ARCHIVES, retired=RETIRED_ARCHIVES, rotate=None, expect=None):
    """Write bugs.json and, for the default path (or rotate=True), every archive of rotated bugs; retired
    archive files are removed once their bugs are written to the current ranges. Every file goes through write_file
    (a temporary file moved into place).
    COMPARE-AND-SWAP with EXPECT (the digests load() recorded): every file is compared with what was read before the
    first write and bugs.json once more just before it is replaced; a change raises RegisterChanged (the caller applies
    its command again to a fresh read). The archives are written before bugs.json, so a rotation stopped half-way leaves
    an entry in both files (found by validate), never in neither. Returns the digests of what was written."""
    if not (path == DATA if rotate is None else rotate):
        files = {path: live_text(bugs)}
    else:
        files = rotation(bugs, archives, retired, path)
    if expect is not None:
        # the files this write replaces or removes, compared with what was read before the first of them is written (the
        # others stay as read: nothing of theirs is lost, and the command compared every file before its pages); when
        # bugs.json is the only one, its own comparison just before it is moved into place (below) is that comparison,
        # and the file is not read a third time over a shared folder (REGISTER-INTAKE-QUEUE-SLOW-73)
        writes = [p for p, text in files.items() if text is None or expect.get(_key(p)) != _sha(text.encode('utf-8'))]
        if [p for p in writes if p != path]:
            unchanged(expect, writes)
    done = dict(expect or {})
    for p, text in sorted(files.items(), key=lambda kv: kv[0] == path):
        if text is None:
            p.unlink()
            done[_key(p)] = None
            continue
        if expect is not None and expect.get(_key(p)) == _sha(text.encode('utf-8')):
            continue                # the same bytes as read (and checked unchanged above): nothing to write
        p.parent.mkdir(parents=True, exist_ok=True)
        last = (lambda p=p: unchanged(expect, [p])) if expect is not None and p == path else None
        write_file(p, text, check=last)
        done[_key(p)] = _sha(text.encode('utf-8'))
    return done


def series(bug_id):
    """Version series an ID was found in (its two-digit suffix), or None for dated/legacy IDs."""
    if bug_id.startswith('AW-'):
        return None
    m = re.search(r'-(\d{2})$', bug_id)
    return int(m.group(1)) if m else None


def needs_facts(b):
    s = series(b['id'])
    return s is not None and s >= FACTS_FROM_SERIES


def has_facts(b):
    return any(k in b for k in FACTS)


def _line_ok(text, limit):
    return isinstance(text, str) and text.strip() and '|' not in text and '\n' not in text and len(text) <= limit


# The one-line text fields (where, the severity reason, the platform and its reason, the waiting and deferred notes,
# the build notes) are table cells or fact rows: one line and no "|" (both break a table), and only a generous cap that
# catches a page pasted by mistake. The writer keeps them short by judgement; the tables shorten what they show
# (the maintainer, 2026-11-12: no tight character limits; earlier caps of 100 to 200 characters refused real entries).
LINE_MAX = 2000



def validate_facts(b, ids, families, where):
    errors = []
    # the register is public: its private-word check runs in the maintainer's own tooling (the privacy step of every
    # gate and the release guard read the whole public tree, the register included), not in the public tree
    missing = [k for k in FACTS if k not in b]
    if missing:
        if needs_facts(b) or has_facts(b):
            errors.append('%s: missing facts %s (required for bugs found from v0.0.%d on; '
                          'see docs/bugs/README.md)' % (where, ', '.join(missing), FACTS_FROM_SERIES))
        if not has_facts(b):
            return errors
    g = b.get
    if 'reported_by' in b and not (isinstance(g('reported_by'), str) and REPORTER_RE.match(g('reported_by'))):
        errors.append('%s: reported_by must be one of %s or gate:<name>' % (where, '/'.join(REPORTERS)))
    if 'found_date' in b:
        d = g('found_date')
        ok = d == 'unknown'
        if isinstance(d, str) and DATE_RE.match(d):
            try:
                datetime.date.fromisoformat(d)
                ok = True
            except ValueError:
                ok = False
        if not ok:
            errors.append('%s: found_date must be YYYY-MM-DD or unknown' % where)
    if 'found_in' in b and not (g('found_in') == 'unknown' or isinstance(g('found_in'), str)
                                and VERSION_RE.match(g('found_in'))):
        errors.append('%s: found_in must be a version like v0.0.32-dev3, or unknown' % where)
    if 'where' in b and not _line_ok(g('where'), LINE_MAX):
        errors.append('%s: where must be one line without | (it is a table cell: the long text goes into the status or a report note or the bug\'s report page, never into another entry)' % where)
    if 'reproduction' in b and g('reproduction') not in REPRODUCTION:
        errors.append('%s: reproduction must be one of %s' % (where, REPRODUCTION))
    if 'duplicate_of' in b:
        dup = g('duplicate_of')
        if dup is not None and (not isinstance(dup, str) or dup not in ids or dup == b['id']):
            errors.append('%s: duplicate_of must be null or another registered ID' % where)
        elif dup is not None and b['state'] != 'closed':
            errors.append('%s: a duplicate is closed (state closed, status "duplicate of %s")' % (where, dup))
    if 'persists_in' in b:
        p = g('persists_in')
        if b['state'] == 'fixed':
            if p != 'fixed in %s' % b['fixed_in']:
                errors.append('%s: persists_in of a fixed bug must be "fixed in %s"' % (where, b['fixed_in']))
        elif p != 'unknown' and not (isinstance(p, list) and p and len(set(p)) == len(p)
                                     and all(isinstance(v, str) and VERSION_RE.match(v) for v in p)):
            errors.append('%s: persists_in must be a non-empty list of versions (last = last seen), '
                          'or unknown' % where)
    if 'severity' in b and g('severity') not in SEVERITIES:
        errors.append('%s: severity must be one of %s' % (where, SEVERITIES))
    if 'severity_reason' in b and not _line_ok(g('severity_reason'), LINE_MAX):
        errors.append('%s: severity_reason must be one line without |' % where)
    if 'family' in b and g('family') not in families:
        errors.append('%s: family %r is not in docs/bugs/families.json' % (where, g('family')))
    if 'related' in b:
        r = g('related')
        if not isinstance(r, list) or r != sorted(set(r)) or b['id'] in r or any(x not in ids for x in r):
            errors.append('%s: related must be a sorted list of other registered IDs' % where)
    return errors


def must_be_chim(b):
    """A CHIM- ID or a chim-streamer bug: it must carry its CHIM part."""
    return b['id'].startswith('CHIM-') or b.get('family') == CHIM_FAMILY


def is_chim(b):
    return 'chim' in b


def needs_build(b):
    """The found-in-build record is required for CHIM bugs and for bugs found in a numbered build."""
    return is_chim(b) or must_be_chim(b) or (needs_facts(b) and isinstance(b.get('found_in'), str)
                                             and bool(BUILD_RE.match(b['found_in'])))


def validate_build(b, where):
    errors = []
    if 'build' not in b:
        if needs_build(b):
            errors.append('%s: missing build (the build it was found in: playtest version, source/engine/world '
                          'commits, CHIM version and world format; fill with tools/bug_register.py set %s '
                          '--from-build build.json, or --build-name %s --source-commit HASH for a finding in '
                          'source; "unknown" only with --unknown-reason)' % (where, b['id'], BUILD_SOURCE))
        return errors
    m = b['build']
    if not isinstance(m, dict) or not {'name', 'source_commit', 'engine_commit', 'world_commit', 'chim_version',
                                       'chim_format'} <= set(m) or set(m) - set(BUILD_KEYS):
        return ['%s: build must hold name, source_commit, engine_commit, world_commit, chim_version, chim_format '
                'and optionally unknown_reason and note' % where]
    if not _line_ok(m['name'], 60):
        errors.append('%s: build.name must be one line of at most 60 characters (e.g. "CHIM Preview 1", '
                      '"v0.0.33-dev1", "MiniWind v0.0.33-dev1", or "%s")' % (where, BUILD_SOURCE))
    for k in ('source_commit', 'engine_commit'):
        if not (m[k] == 'unknown' or isinstance(m[k], str) and COMMIT_RE.match(m[k])):
            errors.append('%s: build.%s must be a commit hash (7 to 40 hex digits) or unknown' % (where, k))
    legacy = m['chim_version'] is None
    for k, rx, what in (('world_commit', COMMIT_RE, 'a commit hash'), ('chim_version', CHIM_VERSION_RE, 'like 0.1.0'),
                        ('chim_format', CHIM_FORMAT_RE, 'like 0.4')):
        v = m[k]
        if v is None:
            if not legacy:
                errors.append('%s: build.%s is null only for a legacy-engine build (chim_version null)' % (where, k))
        elif legacy:
            errors.append('%s: a legacy-engine build (chim_version null) has no %s' % (where, k))
        elif not (v == 'unknown' or isinstance(v, str) and rx.match(v)):
            errors.append('%s: build.%s must be %s or unknown' % (where, k, what))
    if is_chim(b) and legacy:
        errors.append('%s: a CHIM bug names the CHIM version and world format of its build (or unknown with '
                      'a reason)' % where)
    unknown = [k for k in BUILD_KEYS[:6] if m.get(k) == 'unknown']
    if unknown and not _line_ok(m.get('unknown_reason'), LINE_MAX):
        errors.append('%s: build has unknown %s: say why in build.unknown_reason (one line, no |)'
                      % (where, ', '.join(unknown)))
    if not unknown and 'unknown_reason' in m:
        errors.append('%s: build.unknown_reason without an unknown value' % where)
    if 'note' in m and not _line_ok(m['note'], LINE_MAX):
        errors.append('%s: build.note must be one line without |' % where)
    return errors


def needs_platform(b):
    """The maintainer's game-side reports on numbered builds from v0.0.36 on name their platform or emulator."""
    m = re.match(r'v0\.0\.(\d+)-?(dev|rc)?\d*$', str(b.get('found_in') or ''))
    return (b.get('reported_by') == 'owner' and bool(m) and BUILD_RE.match(b['found_in']) is not None
            and int(m.group(1)) >= PLATFORM_FROM_SERIES and b.get('family') not in PLATFORM_EXEMPT_FAMILIES)


def validate_platform(b, where):
    errors = []
    v = b.get('platform')
    if v is None:
        if 'platform_reason' in b:
            errors.append('%s: platform_reason without a platform' % where)
        if needs_platform(b):
            errors.append('%s: missing platform (the platform or emulator the maintainer saw it on, e.g. "FS-UAE 3.1.66, '
                          'JIT"; "unknown" or "not in game" with platform_reason)' % where)
        return errors
    if not _line_ok(v, LINE_MAX):
        errors.append('%s: platform must be one line without |' % where)
    elif v in PLATFORM_UNKNOWN:
        if not _line_ok(b.get('platform_reason'), LINE_MAX):
            errors.append('%s: platform "%s" needs platform_reason (one line, without |)' % (where, v))
    elif 'platform_reason' in b:
        errors.append('%s: platform_reason is only for "unknown" or "not in game"' % where)
    return errors


def validate_chim(b, where):
    if 'chim' not in b:
        if must_be_chim(b):
            return ['%s: a CHIM bug (CHIM- ID or family %s) carries "chim": its part, one of %s (render fills '
                    'it)' % (where, CHIM_FAMILY, ', '.join(CHIM_PART_KEYS))]
        return []
    if b['chim'] not in CHIM_PART_KEYS:
        return ['%s: chim must be one of %s' % (where, ', '.join(CHIM_PART_KEYS))]
    return []


CHIM_PART_WORDS = (('stairs', r'stair|collision|hull|ground|standing'),
                   ('builder', r'builder|validator|harvest|payload|catalogue|receipt|tools/|gate|stage'),
                   ('format', r'format|pack order|read runs|record'),
                   ('rendering', r'pvs|visib|faces|texture|leaf|leaves|light|draw|render|speck|sky'),
                   ('performance', r'slow|performance|seconds|time'),
                   ('streaming', r'.'))


def guess_chim_part(b):
    """The CHIM part of a newly marked bug, from its title and where (render prints it to check)."""
    if 'performance' in b.get('tags', []):
        return 'performance'
    text = ('%s %s' % (b.get('title', ''), b.get('where', ''))).lower()
    return next(k for k, rx in CHIM_PART_WORDS if re.search(rx, text))


def mark_chim(bugs):
    """Give every CHIM- ID and chim-streamer bug without a part one; returns the IDs marked."""
    marked = []
    for b in bugs:
        if isinstance(b, dict) and isinstance(b.get('id'), str) and must_be_chim(b) and 'chim' not in b:
            b['chim'] = guess_chim_part(b)
            marked.append(b['id'])
    return marked


def _prose(text):
    """Page text without fenced code blocks."""
    out, fence = [], False
    for line in text.split('\n'):
        if line.lstrip().startswith(('```', '~~~')):
            fence = not fence
            continue
        if not fence:
            out.append(line)
    return '\n'.join(out)


def page_images(text):
    """Images and clips a report page links to (link targets as written, in page order)."""
    return list(dict.fromkeys(IMAGE_REF_RE.findall(_prose(text))))


def bug_images(b, pages=None):
    """The frames of one bug: docs/images files its report page links to (file names)."""
    pages = PAGES if pages is None else pages
    text = read_page(pages / ('%s.md' % b['id'])) if b.get('report') else None
    if text is None:
        return []
    refs = page_images(text)
    return [r.rsplit('/', 1)[-1] for r in refs if r.startswith('../images/')]


def release_media(root=ROOT):
    """(public PNGs, public GIF clips, files in the release list, .gitignore exceptions)."""
    import importlib
    sys.path.insert(0, str(root / 'tools'))
    release = importlib.import_module('release')
    shipped = set(json.loads((root / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
    ignore = (root / '.gitignore').read_text(encoding='utf-8').splitlines() if (root / '.gitignore').is_file() else []
    exceptions = {line[1:].lstrip('/') for line in ignore if line.startswith('!')}
    return set(release.DOCUMENTATION_IMAGES), set(release.DOCUMENTATION_CLIPS), shipped, exceptions


def in_scope(b, only):
    """True when ONLY (a set of entry ids, the scope of one write) is None or holds B's id."""
    return only is None or (isinstance(b, dict) and b.get('id') in only)


def unshipped_pages(bugs, root=ROOT, only=None):
    """Report pages (docs/bugs/<ID>.md) missing from tools/release-files.json. The gate stages only the files of
    that list, so a page left out is missing there although it is in the checkout (gates 4499 and 4500, 29 October
    2026: DOOR-MOVERS-NOT-IN-55 and DOOR-TRAPS-NOT-SPRUNG-55). ONLY: the entries of that set alone."""
    listing = root / 'tools' / 'release-files.json'
    if not listing.is_file():
        return []
    shipped = set(json.loads(listing.read_text(encoding='utf-8')))
    return sorted('docs/' + b['report'] for b in bugs if isinstance(b, dict) and b.get('report')
                  and in_scope(b, only) and 'docs/' + b['report'] not in shipped)


def page_problems(bugs, pages=None, only=None):
    """One line per entry, live or archived, without its report page: report empty or the file missing. Every entry has
    its page, made by the tool (add, render), never written by hand (the maintainer, 19 November 2026;
    TRACKER-ENTRIES-WITHOUT-PAGES-67: 643 of 1307 live entries had none, and later 218 archived ones). ONLY: the
    entries of that set alone."""
    pages = PAGES if pages is None else pages
    out = []
    for b in bugs:
        if not (isinstance(b, dict) and in_scope(b, only)):
            continue
        page = pages / ('%s.md' % b['id'])
        if not b.get('report'):
            out.append('%s: no report page%s (run tools/bug_register.py render, which makes it)'
                       % (b['id'], ' linked (the file exists)' if read_page(page) is not None else ''))
        elif read_page(page) is None:
            out.append('%s: report page missing (run tools/bug_register.py render, which makes it)' % b['id'])
    return out


# a link to a report page: from docs/BUGS.md (bugs/ID.md) or from one page to another (ID.md)
INDEX_LINK_RE = re.compile(r'\]\(bugs/([^()/#\s]+)\.md(?:#[^()\s]*)?\)')
PAGE_LINK_RE = re.compile(r'\]\(([^()/#\s]+)\.md(?:#[^()\s]*)?\)')


def link_problems(bugs, index=None, pages=None, only=None):
    """One line per entry whose report page docs/BUGS.md does not link, and per linked report ID that has no register
    entry: in docs/BUGS.md and, for the whole register (ONLY None), in the report pages. Only names shaped like an ID
    count, so links to README.md and other documents pass. INDEX: the text of docs/BUGS.md (read when None)."""
    pages = PAGES if pages is None else Path(pages)
    index = read_page(REGISTER) if index is None else index
    if index is None:
        return []
    ids = {b.get('id') for b in bugs if isinstance(b, dict)}
    linked = set(INDEX_LINK_RE.findall(index))
    out = ['%s: docs/BUGS.md does not link its report page (run tools/bug_register.py render)' % b['id']
           for b in bugs if isinstance(b, dict) and b.get('report') and in_scope(b, only) and b['id'] not in linked]

    def unknown(names):
        return sorted(n for n in names if n not in ids and ID_RE.match(n))

    out += ['%s: docs/BUGS.md links a report page, but the register has no such entry' % n for n in unknown(linked)]
    if only is None:
        for p in sorted(pages.glob('*.md')):
            if p.name in GENERATED_PAGES:
                continue
            out += ['%s: docs/bugs/%s links a report page, but the register has no such entry' % (n, p.name)
                    for n in unknown(set(PAGE_LINK_RE.findall(read_page(p) or '')))]
    return out


def new_page_text(b):
    """The first text of a report page: only the title line; render adds the facts, the timeline and the category."""
    return '# %s: %s\n' % (b['id'], b['title'])


def ensure_pages(bugs, pages=None, only=None):
    """Give every entry, live or archived, its report page: link an existing file, or create the page from the entry.
    Returns the IDs of the pages created. The title line is all that is written; rendered_page fills the rest from the
    entry's recorded facts. ONLY: the entries of that set alone."""
    pages = PAGES if pages is None else pages
    made = []
    for b in [b for b in bugs if isinstance(b, dict) and in_scope(b, only)]:
        page = pages / ('%s.md' % b['id'])
        if read_page(page) is None:
            write_file(page, new_page_text(b))
            made.append(b['id'])
        b['report'] = 'bugs/%s.md' % b['id']
    return made


def list_layout(text):
    """(indent, line ending) of a JSON list file as its own text shows them: the indent is the white space before its
    first element line (one space when it has none), the line ending CRLF when the text holds one. A rewrite of
    tools/release-files.json keeps both, so a page added is one added line (REGISTER-LIST-PAGES-REINDENT-72: the list
    in the one-space form, written back with an indent of two, changed all of its 6,777 lines and blocked a merge)."""
    newline = '\r\n' if '\r\n' in text else '\n'
    for line in text.split(newline)[1:]:
        body = line.lstrip(' \t')
        if body and not body.startswith(']'):
            return line[:len(line) - len(body)] or ' ', newline
    return ' ', newline


def list_pages(bugs, root=None):
    """List every report page in tools/release-files.json (the gate stages only that list), each in its sorted place
    inside the run of docs/bugs/<ID>.md lines, in the file's own indent and line ending (list_layout). Returns the
    paths added."""
    root = ROOT if root is None else root
    listing = root / 'tools' / 'release-files.json'
    if not listing.is_file():
        return []
    text = listing.read_bytes().decode('utf-8')
    files = json.loads(text)
    have = set(files)
    added = []
    for path in sorted('docs/' + b['report'] for b in bugs if isinstance(b, dict) and b.get('report')):
        if path in have:
            continue
        run = [i for i, f in enumerate(files) if f.startswith('docs/bugs/') and f.count('/') == 2 and f.endswith('.md')]
        at = next((i for i in run if files[i] > path), None)
        if at is None:
            at = run[-1] + 1 if run else len(files)
        files.insert(at, path)
        have.add(path)
        added.append(path)
    if added:
        indent, newline = list_layout(text)
        body = json.dumps(files, indent=indent)
        write_file(listing, (body.replace('\n', newline) if newline != '\n' else body) + newline, root=root)
    return added


def orphan_pages(bugs, pages=None):
    """One line per report page (docs/bugs/<ID>.md, the generated pages aside) with no register entry, live or
    archived: a row that was lost or never written. Such a page once reached a full gate, whose tracker test then failed
    (REGISTER-CONCURRENT-WRITE-LOST-67, 20 November 2026); `check` refuses it in seconds."""
    pages = PAGES if pages is None else Path(pages)
    ids = {b.get('id') for b in bugs if isinstance(b, dict)}
    return ['docs/bugs/%s: a report page without a register entry (the entry was lost or never written: add it '
            'again, or move the page out)' % p.name
            for p in sorted(pages.glob('*.md')) if p.name not in GENERATED_PAGES and p.stem not in ids]


def image_problems(bugs, pages=None, images=None, media=None, only=None):
    """Every frame a report page shows is a public documentation image: docs/images/amiwind-v<version>-
    <name>.png (or a .gif clip), present, a real PNG/GIF under the release size limit, listed in
    tools/release.py, tools/release-files.json and the .gitignore exceptions. ONLY: the pages of that set of entries
    alone."""
    pages = PAGES if pages is None else pages
    images = IMAGES if images is None else images
    pngs, gifs, shipped, exceptions = release_media() if media is None else media
    errors = []
    for b in sorted((x for x in bugs if isinstance(x, dict) and x.get('report') and in_scope(x, only)),
                    key=lambda x: x['id']):
        text = read_page(pages / ('%s.md' % b['id']))
        if text is None:
            continue
        for ref in page_images(text):
            where = '%s.md: %s' % (b['id'], ref)
            name = ref.rsplit('/', 1)[-1]
            if ref != '../images/%s' % name:
                errors.append('%s: bug frames live in docs/images/ (link ../images/<file>), see docs/bugs/README.md '
                              '"Screenshots"' % where)
                continue
            if not IMAGE_NAME_RE.match(name):
                errors.append('%s: name frames amiwind-v<version>-<name>.png (lower case, hyphens)' % where)
                continue
            path, ext = images / name, name[name.rindex('.'):]
            rel = 'docs/images/%s' % name
            if not path.is_file():
                errors.append('%s: missing file' % where)
                continue
            data = path.read_bytes()
            if not data.startswith(IMAGE_MAGIC[ext]):
                errors.append('%s: not a %s file' % (where, ext[1:].upper()))
            if len(data) > IMAGE_LIMITS[ext]:
                errors.append('%s: %d bytes, over the %d byte release limit' % (where, len(data), IMAGE_LIMITS[ext]))
            if rel not in (pngs if ext == '.png' else gifs):
                errors.append('%s: not listed in tools/release.py %s' % (
                    where, 'DOCUMENTATION_IMAGES' if ext == '.png' else 'DOCUMENTATION_CLIPS'))
            if rel not in shipped:
                errors.append('%s: not listed in tools/release-files.json' % where)
            if rel not in exceptions:
                errors.append('%s: no .gitignore exception !/%s' % (where, rel))
    return errors


def validate(bugs, families=None, features=None, only=None):
    """Every problem of the register. FEATURES is the {key: name} of the rows of docs/complete-game.json (default read
    from the checkout: feature_rows()). ONLY (a set of entry ids, the entries one write touched): the checks of those
    entries, the unique ids of every entry, and the rules between two entries where one of them is in ONLY (related and
    links both ways, no related inside one family): what a write can break. The other entries' own checks are the full
    check's (only=None), which the gates run."""
    errors = []
    if not isinstance(bugs, list):
        return ['bugs.json must be a list']
    if families is None:
        families = {f['key'] for f in load_families()}
    elif not isinstance(families, set):
        families = {f['key'] for f in families}
    if features is None:
        features = feature_rows()
    ids = {b.get('id') for b in bugs if isinstance(b, dict)}
    seen = set()
    by_id = {}
    for i, b in enumerate(bugs):
        where = b.get('id', '#%d' % i) if isinstance(b, dict) else '#%d' % i
        if only is not None and not in_scope(b, only):
            # outside the write: its id still counts once (a write that adds an id twice is refused), and it takes part
            # in the rules between entries below
            if isinstance(b, dict) and isinstance(b.get('id'), str):
                if b['id'] in seen:
                    errors.append('%s: duplicate ID' % where)
                seen.add(b['id'])
                by_id[b['id']] = b
            continue
        if not isinstance(b, dict):
            errors.append('%s: not an object' % where)
            continue
        if not set(FIELDS) <= set(b) or set(b) - set(FIELDS) - set(FACTS) - set(OPTIONAL):
            errors.append('%s: fields must be %s, the facts %s and optional %s' % (
                where, sorted(FIELDS), list(FACTS), list(OPTIONAL)))
            continue
        by_id[b['id']] = b
        reports = b.get('reports')
        if reports is not None:
            if not isinstance(reports, list) or not reports:
                errors.append('%s: reports must be a non-empty list' % where)
            else:
                for r in reports:
                    if not isinstance(r, dict) or set(r) - REPORT_KEYS or not {'version', 'at'} <= set(r) \
                            or not REPORT_VERSION_RE.match(str(r.get('version'))) \
                            or not REPORT_AT_RE.match(str(r.get('at'))) \
                            or ('note' in r and not _line_ok(r['note'], 200000)) \
                            or ('build' in r and not _line_ok(r['build'], 200)) \
                            or ('who' in r and r['who'] not in SIGHTING_WHO):
                        errors.append('%s: each report needs version (vX.Y.Z[-devN]) and at (YYYY-MM-DD HH:MM +ZZZZ, '
                                      'or a date alone), optional one-line note and build, who (one of %s), map, '
                                      'coordinates and clicked_on' % (where, ', '.join(SIGHTING_WHO)))
                        break
                    bad = [p for k, check in PLACE_CHECKS if k in r for p in place_problems(k, r[k], check)]
                    if bad:
                        errors += ['%s: report of %s: %s' % (where, r['at'], p) for p in bad]
                        break
                ats = [str(r.get('at')) for r in reports if isinstance(r, dict)]
                if ats != sorted(ats):
                    errors.append('%s: reports must be in time order' % where)
        tags = b.get('tags', [])
        if not isinstance(tags, list) or not tags and 'tags' in b or len(set(tags)) != len(tags) \
                or any(t not in TAGS for t in tags) or tags != sorted(tags):
            errors.append('%s: tags must be a sorted, non-empty list from %s' % (where, TAGS))
        for k, t in FIELDS.items():
            if not isinstance(b[k], t):
                errors.append('%s: %s has the wrong type' % (where, k))
        if not ID_RE.match(b['id']):
            errors.append('%s: ID must look like AREA-WHAT-NN' % where)
        if b['id'] in seen:
            errors.append('%s: duplicate ID' % where)
        seen.add(b['id'])
        if b['state'] not in STATES:
            errors.append('%s: state must be one of %s' % (where, STATES))
        if b['state'] == 'fixed' and not b['fixed_in']:
            errors.append('%s: a fixed bug needs fixed_in' % where)
        if b['state'] != 'fixed' and b['fixed_in']:
            errors.append('%s: only a fixed bug has fixed_in' % where)
        for k in ('fixed_in', 'owner_accepted'):
            if b[k] and not VERSION_RE.match(b[k]):
                errors.append('%s: %s must be a version like v0.0.30-rc1' % (where, k))
            elif b[k] and DEV_LINE_RE.match(b[k]):
                errors.append('%s: %s names a development line (%s), not a shipped build; keep the bug open '
                              'with "fixed in source" in status until a numbered build ships it' % (where, k, b[k]))
        if b['owner_accepted'] and b['state'] != 'fixed':
            errors.append('%s: owner_accepted needs a fixed bug' % where)
        for k, rx, what in (('fix_commit', FIX_COMMIT_RE, 'a git commit id of 7 to 40 lowercase hex characters'),
                            ('fixed_date', FIXED_DATE_RE, 'a date YYYY-MM-DD'),
                            ('todo', TODO_ID_RE, 'a planning item id (capitals, digits and dashes)')):
            if k in b:
                if b['state'] != 'fixed':
                    errors.append('%s: only a fixed bug has %s' % (where, k))
                elif not isinstance(b[k], str) or not rx.match(b[k]):
                    errors.append('%s: %s must be %s' % (where, k, what))
        if b['report'] and b['report'] != 'bugs/%s.md' % b['id']:
            errors.append('%s: report must be bugs/%s.md' % (where, b['id']))
        if b['report'] and read_page(REGISTER.parent / b['report']) is None:
            errors.append('%s: report page missing' % where)
        if '|' in b['title'] + b['status'] or '\n' in b['title'] + b['status']:
            errors.append('%s: no | or line breaks in title/status' % where)
        if not b['status'].strip() or not b['title'].strip():
            errors.append('%s: title and status are required' % where)
        errors += validate_facts(b, ids, families, where)
        errors += validate_chim(b, where)
        errors += validate_build(b, where)
        errors += validate_platform(b, where)
        errors += validate_waiting(b, where)
        errors += validate_reopenings(b, where)
        errors += validate_closure(b, where)
        errors += validate_history(b, where)
        errors += validate_links(b, ids, where)
        errors += validate_status(b, ids, where)
        errors += validate_place(b, where)
        errors += validate_guard(b, where)
        errors += validate_feature(b, features, where)
    for b in by_id.values():
        mine = in_scope(b, only)
        for other_id, lk in (b.get('links') or {}).items() if isinstance(b.get('links'), dict) else ():
            if not (mine or other_id in only):
                continue            # a pair the write did not touch
            other = by_id.get(other_id)
            back = (other.get('links') or {}).get(b['id']) if other and isinstance(other.get('links'), dict) else None
            if other is not None and (not isinstance(back, dict) or not isinstance(lk, dict)
                                      or back.get('kind') != lk.get('kind') or back.get('why') != lk.get('why')):
                errors.append('%s: links names %s, but %s does not name %s with the same kind and reason (links '
                              'are both ways: bug_register.py link)' % (b['id'], other_id, other_id, b['id']))
        for r in b.get('related') or []:
            other = by_id.get(r)
            if other is None or not isinstance(other.get('related'), list) or not (mine or r in only):
                continue
            if b['id'] not in other['related']:
                errors.append('%s: related lists %s, but %s does not list %s (links are both ways)'
                              % (b['id'], r, r, b['id']))
            if b.get('family') and b.get('family') == other.get('family') and b['id'] < r:
                errors.append('%s: related %s is in the same family %s; the family already links them, '
                              'so list only bugs from other families' % (b['id'], r, b['family']))
    return errors


def validate_links(b, ids, where):
    """links: a non-empty object {OTHER-ID: {"kind": variant | related, "why": one line without |}}, sorted by ID,
    naming other registered entries (the both-ways rule is checked in validate)."""
    if 'links' not in b:
        return []
    links = b['links']
    if not isinstance(links, dict) or not links:
        return ['%s: links must be a non-empty object {ID: {"kind": ..., "why": ...}} (bug_register.py link)' % where]
    errors = []
    if list(links) != sorted(links):
        errors.append('%s: links must be sorted by ID' % where)
    for other, link in links.items():
        if other == b['id'] or other not in ids:
            errors.append('%s: links names %s, which is not another registered ID' % (where, other))
        elif not isinstance(link, dict) or set(link) != {'kind', 'why'} or link['kind'] not in LINK_KIND_KEYS \
                or not _line_ok(link['why'], LINE_MAX):
            errors.append('%s: links.%s must be {"kind": %s, "why": one line without |}'
                          % (where, other, ' or '.join(LINK_KIND_KEYS)))
    return errors


def link_entries(bugs_by_id, a, b, kind, why):
    """Link the entries A and B both ways as KIND (variant | related) with the reason WHY; linking again changes the
    kind and the reason on both. Raises ValueError for an unknown ID, a link to itself, an unknown kind or a reason
    that is not one line."""
    if a == b:
        raise ValueError('a link needs two different IDs')
    unknown = [x for x in (a, b) if x not in bugs_by_id]
    if unknown:
        raise ValueError('unknown ID: ' + ' '.join(unknown))
    if kind not in LINK_KIND_KEYS:
        raise ValueError('kind must be one of %s' % ', '.join(LINK_KIND_KEYS))
    why = ' '.join(str(why or '').split())
    if not _line_ok(why, LINE_MAX):
        raise ValueError('why: one line without |, the reason the two are linked')
    for me, other in ((a, b), (b, a)):
        x = bugs_by_id[me]
        links = dict(x.get('links') or {})
        links[other] = {'kind': kind, 'why': why}
        x['links'] = dict(sorted(links.items()))


def links_section(b, by_id):
    """The "Possibly related" lines of a page (in its category block), [] without links."""
    links = b.get('links') if isinstance(b.get('links'), dict) else {}
    if not links:
        return []
    out = ['## Possibly related', '',
           'Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own '
           'timeline. One listed here as fixed or closed may have come back: read its history and check its guard '
           'before calling this one new.', '']
    for kind, label in LINK_KINDS:
        for other_id in sorted(links):
            link_ = links[other_id]
            x = by_id.get(other_id)
            if x is None or link_.get('kind') != kind:
                continue
            state = ('fixed in %s' % x['fixed_in'] if x['state'] == 'fixed' and x.get('fixed_in')
                     else x['state'])
            out.append('- %s: %s (%s): %s. Why: %s' % (label, page_link(x), state, x['title'].rstrip('.'),
                                                       link_['why']))
    return out + ['']


# ------------------------------------------------------------------------------------------------- the since fields
def _date_ok(d):
    """A real calendar date YYYY-MM-DD."""
    if not isinstance(d, str) or not DATE_RE.match(d):
        return False
    try:
        datetime.date.fromisoformat(d)
        return True
    except ValueError:
        return False


def _at_ok(at):
    """A report time: YYYY-MM-DD HH:MM +ZZZZ, or a date alone (REPORT_AT_RE), on a real date."""
    return isinstance(at, str) and bool(REPORT_AT_RE.match(at)) and _date_ok(at[:10])


def _record_at_ok(at):
    """A record's time: YYYY-MM-DDTHH:MMZ (UTC, written at the change), a date alone (time not recorded) or unknown."""
    return isinstance(at, str) and (bool(UTC_AT_RE.match(at)) and _date_ok(at[:10]) or _date_ok(at)
                                    or at == SINCE_UNKNOWN)


def _record_version_ok(v):
    return isinstance(v, str) and (v == SINCE_UNKNOWN or bool(REPORT_VERSION_RE.match(v)))


def _commit_ok(c):
    return isinstance(c, str) and (c == SINCE_UNKNOWN or bool(FIX_COMMIT_RE.match(c)))


def _timed(at):
    return isinstance(at, str) and bool(UTC_AT_RE.match(at))


def _at_change(r):
    """Written by the tool at the change: the UTC time and no backfill source."""
    return _timed(r.get('at')) and 'source' not in r


def validate_record(kind, r, ids, where, me=None):
    """A "filed" or "closed" record (a closed_history entry without its n). One written at the change (its at carries the
    UTC time) names the role, the version and, for a closing, the maintainer's approval; one backfilled from older data
    may say not-recorded for who and unknown for when and the version."""
    keys = FILED_KEYS if kind == 'filed' else CLOSED_KEYS
    need = {'by', 'at', 'version'} | ({'approved', 'why'} if kind == 'closed' else set())
    if not isinstance(r, dict) or set(r) - keys or need - set(r):
        return ['%s: %s is {%s; optional %s}' % (where, kind, ', '.join(sorted(need)), ', '.join(sorted(keys - need)))]
    errors = []
    if r['by'] not in ROLE_KEYS + (NOT_RECORDED,):
        errors.append('%s: %s by is a role, one of %s (or %s in a backfilled record)' % (
            where, kind, ', '.join(ROLE_KEYS), NOT_RECORDED))
    if not _record_at_ok(r['at']):
        errors.append('%s: %s at is YYYY-MM-DDTHH:MMZ (UTC), a date YYYY-MM-DD (time not recorded) or unknown'
                      % (where, kind))
    if not _record_version_ok(r['version']):
        errors.append('%s: %s version is a version like v0.0.72-dev5, or unknown' % (where, kind))
    if 'source' in r and r['source'] not in RECORD_SOURCES:
        errors.append('%s: %s source is one of %s' % (where, kind, ', '.join(RECORD_SOURCES)))
    if _at_change(r) and (r['by'] == NOT_RECORDED or r['version'] == SINCE_UNKNOWN):
        errors.append('%s: a %s record written at the change (its at has the UTC time) names the role and the version'
                      % (where, kind))
    if kind != 'closed':
        return errors
    if r['approved'] not in APPROVAL_KEYS + (NOT_RECORDED,):
        errors.append('%s: closed approved is one of %s' % (where, ', '.join(APPROVAL_KEYS)))
    elif _at_change(r) and r['approved'] == NOT_RECORDED:
        errors.append('%s: a closing written at the change says whether the maintainer approved it (%s)'
                      % (where, ', '.join(APPROVAL_KEYS)))
    elif r['by'] == 'maintainer' and r['approved'] != 'yes':
        errors.append('%s: a closing by the maintainer is approved by him: approved yes' % where)
    w = r['why']
    if not isinstance(w, dict) or set(w) - WHY_KEYS or w.get('kind') not in CLOSE_KIND_KEYS:
        errors.append('%s: closed why is {"kind": %s, "of": ID for a duplicate or a superseded one, optional one-line '
                      '"note"}' % (where, ' | '.join(CLOSE_KIND_KEYS)))
    else:
        of = w.get('of')
        if w['kind'] in REASON_OF_KINDS:
            if w['kind'] == 'duplicate' and of is None:
                errors.append('%s: a duplicate names its original in why "of"' % where)
            elif of is not None and (not isinstance(of, str) or of not in ids or of == me):
                errors.append('%s: why "of" must name another registered ID' % where)
        elif 'of' in w:
            errors.append('%s: only a duplicate or a superseded closing names "of"' % where)
        if 'note' in w and not _line_ok(w['note'], 600):
            errors.append('%s: why note must be one line without | (600 characters at most)' % where)
    if 'commit' in r and not (isinstance(r['commit'], str) and FIX_COMMIT_RE.match(r['commit'])):
        errors.append('%s: closed commit is a git commit id of 7 to 40 lowercase hex characters' % where)
    if 'gate' in r and not (isinstance(r['gate'], int) and not isinstance(r['gate'], bool) and r['gate'] > 0):
        errors.append('%s: closed gate is the number of the gate that passed the fix' % where)
    return errors


def validate_status(b, ids, where):
    """The Filed record (every entry), the Closed record (fixed and closed entries; never on an open one), the closed
    history (numbered 1, 2, 3 ...), an open entry's judgement and last_checked (REGISTER-STATUS-SINCE-NOT-SHOWN-72)."""
    errors = []
    st = b.get('state')
    if 'filed' not in b:
        errors.append('%s: every entry carries its filed record {by, at, version} (tools/bug_register.py backfill-since '
                      'fills it from the data, "not recorded" where it has none)' % where)
    else:
        errors += validate_record('filed', b['filed'], ids, where, b.get('id'))
    if st in ('fixed', 'closed'):
        if 'closed' not in b:
            errors.append('%s: a %s entry carries its closed record {by, at, version, approved, why} (set --state %s '
                          '--role ROLE --approved yes|no|not-asked; backfill-since for an old one)' % (where, st, st))
        else:
            errs = validate_record('closed', b['closed'], ids, where, b.get('id'))
            errors += errs
            if not errs:
                why = b['closed']['why']
                if st == 'fixed' and why['kind'] != 'fixed':
                    errors.append('%s: the explanation of a fixed entry\'s closing is "fixed"' % where)
                elif st == 'closed' and why['kind'] == 'fixed':
                    errors.append('%s: a closed entry was not fixed (a fix is the state fixed): its explanation is one '
                                  'of %s' % (where, ', '.join(k for k in CLOSE_KIND_KEYS if k != 'fixed')))
                if st == 'closed' and b.get('duplicate_of') and (why['kind'] != 'duplicate'
                                                                  or why.get('of') != b['duplicate_of']):
                    errors.append('%s: a closed duplicate (duplicate_of %s) has the explanation duplicate of %s' % (
                        where, b['duplicate_of'], b['duplicate_of']))
                rs = b.get('reopenings') if isinstance(b.get('reopenings'), list) else []
                last = rs[-1].get('at') if rs and isinstance(rs[-1], dict) else None
                at = b['closed']['at']
                if last and at != SINCE_UNKNOWN and last != SINCE_UNKNOWN and (
                        _utc(at)[:10] < _utc(last)[:10] if not (_timed(at) and _timed(last)) else _utc(at) < _utc(last)):
                    errors.append('%s: the entry came back on %s after this closing (%s): it is open until it is closed '
                                  'again' % (where, last, at))
    elif 'closed' in b:
        errors.append('%s: only a fixed or closed entry has a closed record (a reopen moves it into closed_history)'
                      % where)
    hist = b.get('closed_history')
    if hist is not None:
        if not isinstance(hist, list) or not hist:
            errors.append('%s: closed_history must be a non-empty list' % where)
        else:
            for i, h in enumerate(hist, 1):
                if not isinstance(h, dict) or h.get('n') != i:
                    errors.append('%s: closed_history is numbered n = 1, 2, 3 ... in order, with no gap' % where)
                    break
                errors += validate_record('closed', {k: v for k, v in h.items() if k != 'n'}, ids,
                                          '%s closed_history %d' % (where, i), b.get('id'))
    sr = b.get('status_reason')
    if sr is not None:
        if st != 'open':
            errors.append('%s: only an open entry stores a status_reason (a judgement); a closing\'s explanation is in '
                          'its closed record' % where)
        elif not isinstance(sr, dict) or set(sr) - REASON_KEYS or sr.get('kind') not in JUDGED_KINDS:
            errors.append('%s: status_reason is {"kind": %s, "at", "version", optional one-line "note"}' % (
                where, ' | '.join(JUDGED_KINDS)))
        elif not (_at_ok(sr.get('at')) and REPORT_VERSION_RE.match(str(sr.get('version')))):
            errors.append('%s: a judged status_reason (%s) carries "at" (YYYY-MM-DD, or with HH:MM +ZZZZ) and "version"'
                          % (where, sr['kind']))
        elif 'note' in sr and not _line_ok(sr['note'], 600):
            errors.append('%s: status_reason note must be one line without | (600 characters at most)' % where)
    lc = b.get('last_checked')
    if lc is not None and not (isinstance(lc, dict) and not set(lc) - CHECK_KEYS
                               and {'at', 'version', 'how', 'seen'} <= set(lc) and _at_ok(lc['at'])
                               and REPORT_VERSION_RE.match(str(lc['version'])) and lc['how'] in CHECK_HOWS
                               and isinstance(lc['seen'], bool) and ('note' not in lc or _line_ok(lc['note'], 600))):
        errors.append('%s: last_checked is {"at": YYYY-MM-DD[ HH:MM +ZZZZ], "version", "how": %s, "seen": true or '
                      'false, optional one-line "note"}' % (where, ' | '.join(CHECK_HOWS)))
    errors += validate_hunted(b, ids, where)
    return errors


def validate_hunted(b, ids, where):
    """The stale review's marks: a list, oldest first, one per run, each {at (UTC), version, run (UTC), verdict,
    proposal {kind, optional target}, decision (null or one of HUNT_DECISIONS)}."""
    hs = b.get('hunted')
    if hs is None:
        return []
    shape = ('%s: hunted is a list of {"at": YYYY-MM-DDTHH:MMZ, "version", "run": YYYY-MM-DDTHH:MMZ, "verdict": %s, '
             '"proposal": {"kind": %s, optional "target": a register entry}, "decision": null | %s}, oldest first, one '
             'per run (written by bug_register.py hunted)' % (where, ' | '.join(HUNT_VERDICTS),
                                                              ' | '.join(HUNT_PROPOSALS), ' | '.join(HUNT_DECISIONS)))
    if not isinstance(hs, list) or not hs:
        return [shape]
    for h in hs:
        p = h.get('proposal') if isinstance(h, dict) else None
        if not (isinstance(h, dict) and set(h) == HUNT_KEYS and isinstance(h['at'], str) and UTC_AT_RE.match(h['at'])
                and isinstance(h['run'], str) and UTC_AT_RE.match(h['run'])
                and REPORT_VERSION_RE.match(str(h['version'])) and h['verdict'] in HUNT_VERDICTS
                and isinstance(p, dict) and not set(p) - {'kind', 'target'} and p.get('kind') in HUNT_PROPOSALS
                and (p.get('target') is None or p['target'] in ids) and h['decision'] in (None,) + HUNT_DECISIONS):
            return [shape]
    runs = [h['run'] for h in hs]
    if runs != sorted(runs) or len(set(runs)) != len(runs):
        return [shape]
    return []


# ---------------------------------------------------------------------------------------------------------- the place
def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


def _whole(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


def _cell_ok(text, limit):
    return _line_ok(text, limit) and '`' not in text


def map_problems(m):
    """The map the engine loaded: {"id", optional "type", "game", "file"}; [] when well formed."""
    if not isinstance(m, dict) or 'id' not in m or set(m) - MAP_KEYS:
        return ['the map is {"id": the map id the engine loaded, optional "type" (%s), "game" (%s), "file"}' % (
            ' | '.join(MAP_TYPES), ' | '.join(k for k, _ in MAP_GAMES))]
    out = []
    if not isinstance(m['id'], str) or not MAP_ID_RE.match(m['id']):
        out.append('the map id %r is the internal id the engine loaded (lowercase letters, digits, _ and -: seyda, '
                   'ri71c3339d8b); its name belongs in "where"' % (m['id'],))
    if 'type' in m and m['type'] not in MAP_TYPES:
        out.append('the map type is one of %s' % ', '.join(MAP_TYPES))
    if 'game' in m and m['game'] not in dict(MAP_GAMES):
        out.append('the map game is one of %s' % ', '.join(k for k, _ in MAP_GAMES))
    if 'file' in m and not (isinstance(m['file'], str) and MAP_FILE_RE.match(m['file'])):
        out.append('the map file is a path of letters, digits, _ . / and -')
    return out


def coordinates_problems(c):
    """What the debug HUD shows: {"source", and any of global_xyz, local_xyz, heading, pitch, cell, region, aim}."""
    if not isinstance(c, dict) or set(c) - COORD_KEYS or c.get('source') not in dict(COORD_SOURCES) or len(c) < 2:
        return ['the coordinates are {"source": %s, and at least one of %s}' % (
            ' | '.join(k for k, _ in COORD_SOURCES), ', '.join(sorted(COORD_KEYS - {'source'})))]
    out = []
    for k in ('global_xyz', 'local_xyz'):
        if k in c and not (isinstance(c[k], list) and len(c[k]) == 3 and all(_number(v) for v in c[k])):
            out.append('%s is [x, y, z], three numbers' % k)
    if 'heading' in c and not _whole(c['heading'], 0, 359):
        out.append('heading is the compass heading the HUD shows, a whole number 0 to 359')
    if 'pitch' in c and not _whole(c['pitch'], -90, 90):
        out.append('pitch is the tilt the HUD shows (P:), a whole number -90 to 90')
    for k in ('cell', 'region'):
        if k in c and not _cell_ok(c[k], 200):
            out.append('%s is one line without | or `' % k)
    if 'aim' in c:
        a = c['aim']
        if not isinstance(a, dict) or not a or set(a) - AIM_KEYS \
                or ('name' in a and not _cell_ok(a['name'], 120)) or ('record' in a and not _cell_ok(a['record'], 64)) \
                or ('ref' in a and not (_whole(a['ref'], 0, 2 ** 31) or _cell_ok(a['ref'], 40))):
            out.append('aim is {"name": the game name, "record": the record id, "ref": the reference}, one or more')
    return out


def clicked_on_problems(k):
    """What was left-clicked in dbg hud on mode: {"record", "name", "ref", "entity", "model", "position", "lines"}, any of
    them (insert if applicable / available); [] when well formed."""
    if not isinstance(k, dict) or not k or set(k) - CLICKED_KEYS:
        return ['clicked_on is {%s}, one or more (%s)' % (', '.join(sorted(CLICKED_KEYS)), OPTIONAL_PLACE)]
    out = []
    if 'record' in k and not _cell_ok(k['record'], 64):
        out.append('clicked_on record is the record id the HUD names (one line, 64 characters at most)')
    if 'name' in k and not _cell_ok(k['name'], 120):
        out.append('clicked_on name is the game name (one line, 120 characters at most)')
    if 'ref' in k and not (_whole(k['ref'], 0, 2 ** 31) or _cell_ok(k['ref'], 40)):
        out.append('clicked_on ref is the reference number (a whole number, or one line of 40 characters at most)')
    for f, n in (('entity', 120), ('model', 200)):
        if f in k and not _cell_ok(k[f], n):
            out.append('clicked_on %s is one line without | or ` (%d characters at most)' % (f, n))
    if 'position' in k and not (isinstance(k['position'], list) and len(k['position']) == 3
                                and all(_number(v) for v in k['position'])):
        out.append('clicked_on position is [x, y, z], three numbers')
    if 'lines' in k and not (isinstance(k['lines'], list) and 0 < len(k['lines']) <= CLICKED_LINES_MAX
                             and all(_cell_ok(x, CLICKED_LINE_LEN) and x.isprintable() for x in k['lines'])):
        out.append('clicked_on lines are the pinned lines as the HUD shows them: %d at most, each one line of %d '
                   'characters at most, without | or `' % (CLICKED_LINES_MAX, CLICKED_LINE_LEN))
    return out


# the place blocks of an entry, a sighting and a return, and their checks
PLACE_CHECKS = (('map', map_problems), ('coordinates', coordinates_problems), ('clicked_on', clicked_on_problems))


def place_problems(what, value, check):
    return ['%s: %s' % (what, p) for p in check(value)]


def validate_place(b, where):
    return ['%s: %s' % (where, p) for k, check in PLACE_CHECKS if k in b for p in place_problems(k, b[k], check)]


def _number_text(v):
    return str(v)


def map_text(m):
    """'`seyda` (exterior, the base game)'; '`r1` (interior, Tribunal; map file `maps/r1.chim`)'."""
    bits = [m[k] if k == 'type' else dict(MAP_GAMES)[m[k]] for k in ('type', 'game') if m.get(k)]
    tail = ', '.join(bits)
    if m.get('file'):
        tail += ('; ' if tail else '') + 'map file `%s`' % m['file']
    return '`%s`' % m['id'] + (' (%s)' % tail if tail else '')


def aim_text(a):
    inner = ['`%s`' % a['record']] if a.get('name') and a.get('record') else []
    head = a.get('name') or ('`%s`' % a['record'] if a.get('record') else '')
    if 'ref' in a:
        inner.append('reference %s' % a['ref'])
    if not head:
        return ', '.join(inner)
    return head + (' (%s)' % ', '.join(inner) if inner else '')


def coordinates_text(c):
    """The HUD's numbers in one line: global, local, facing and tilt, cell, region, the object aimed at, the source."""
    parts = []
    for k, label in (('global_xyz', 'global'), ('local_xyz', 'local')):
        if k in c:
            parts.append('%s %s' % (label, ' '.join(_number_text(v) for v in c[k])))
    cam = []
    if 'heading' in c:
        cam.append('facing %s %03d' % (COMPASS[((c['heading'] + 22) // 45) & 7], c['heading']))
    if 'pitch' in c:
        cam.append('tilt P:%d' % c['pitch'])
    if cam:
        parts.append(', '.join(cam))
    if 'cell' in c:
        parts.append('cell %s' % c['cell'])
    if 'region' in c:
        parts.append(c['region'])
    if 'aim' in c:
        parts.append('aimed at %s' % aim_text(c['aim']))
    parts.append('from %s' % dict(COORD_SOURCES)[c['source']])
    return '; '.join(parts)


def clicked_head(k):
    """The record id and the game name of a clicked_on block, then its reference: '`furn_de_table_01`, Table, reference
    39'."""
    bits = (['`%s`' % k['record']] if k.get('record') else []) + ([k['name']] if k.get('name') else [])
    if 'ref' in k:
        bits.append('reference %s' % k['ref'])
    return ', '.join(bits)


def clicked_text(k, lines=True):
    """The Clicked on row: the record id and the game name lead, then the reference, the entity, the model, the position
    and (LINES) the pinned lines as the HUD shows them."""
    parts = [clicked_head(k)] if clicked_head(k) else []
    if k.get('entity'):
        parts.append('entity %s' % k['entity'])
    if k.get('model'):
        parts.append('model `%s`' % k['model'])
    if 'position' in k:
        parts.append('position %s' % ' '.join(_number_text(v) for v in k['position']))
    if lines and k.get('lines'):
        parts.append('pinned lines: %s' % '<br>'.join('`%s`' % x for x in k['lines']))
    return '; '.join(parts)


# ------------------------------------------------------------------------------------------------ the regression guard
def validate_guard(b, where):
    """guard: {"lookbook": [page ids], "tests": ["tests/test_x.py[::Class.test]"]}, each list sorted and non-empty."""
    if 'guard' not in b:
        return []
    g = b['guard']
    ok = isinstance(g, dict) and g and not set(g) - GUARD_KEYS \
        and all(isinstance(g[k], list) and g[k] and all(isinstance(x, str) for x in g[k]) and g[k] == sorted(set(g[k]))
                for k in g) \
        and all(LOOKBOOK_PAGE_RE.match(p) for p in g.get('lookbook', [])) \
        and all(GUARD_TEST_RE.match(t) for t in g.get('tests', []))
    if ok:
        return []
    return ['%s: guard is {"lookbook": [look book page ids], "tests": ["tests/test_<name>.py[::Class.test]"]}, each '
            'list sorted and non-empty (tools/bug_register.py backfill-since writes it from tests/lookbook/pages.json '
            'and the REGRESSION markers)' % where]


# --------------------------------------------------------------------------------------------------------- the feature row
# THE FEATURE ROW (TRACKER-FEATURE-LINKING-72, 5 December 2026): "feature" names the one row of docs/complete-game.json
# the entry belongs to: a feature's key, a part's key ("children": the parts followed on their own, such as the main
# quest's ending) or an outside part's key, the keys tools/complete_game.py row_keys gives. One per entry. validate
# refuses a value that names no row, and an entry filed on or after FEATURE_REQUIRED_FROM (the UTC date the field
# landed) without one; older entries are linked by the batch, `feature --from FILE`. The page shows it in the Feature
# row, under Family: the row's name and its key.
FEATURE_RE = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
FEATURE_MAX = 48
FEATURE_REQUIRED_FROM = '2026-12-06'
FEATURE_GROUPS = ('features', 'children', 'outside')
COMPLETE_GAME = ROOT / 'docs' / 'complete-game.json'
FEATURE_LABEL = 'Feature'
_FEATURE_ROWS = {}
_DATE_START_RE = re.compile(r'^\d{4}-\d{2}-\d{2}')


def feature_rows(path=None):
    """{key: name} of every row of docs/complete-game.json a register entry may name (the features, their parts and the
    outside parts, in that order: complete_game.py row_keys), or None when the file cannot be read (an unread row list
    passes nothing)."""
    path = Path(path or COMPLETE_GAME)
    once = ('feature_rows', str(path))
    if _PAGE_TEXT is not None and once in _PAGE_TEXT:
        return _PAGE_TEXT[once]          # asked once per page: looked at once per command (read_page)
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in _FEATURE_ROWS:
        try:
            doc = json.loads(path.read_text(encoding='utf-8'))
            rows = {}
            for group in FEATURE_GROUPS:
                for r in doc.get(group) or []:
                    rows[r['key']] = r.get('name') or r['key']
            _FEATURE_ROWS[key] = rows
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _FEATURE_ROWS[key] = None
    if _PAGE_TEXT is not None:
        _PAGE_TEXT[once] = _FEATURE_ROWS[key]
    return _FEATURE_ROWS[key]


def feature_required(b):
    """True for an entry FILED BY THE TOOL (`add`) on or after FEATURE_REQUIRED_FROM: its Filed record was written at the
    change (a UTC time, no backfill source) on or after that UTC date. A record backfill-since derived from the history
    carries its source and is never required: an entry the tool of an older checkout filed after that date gets its
    Filed record with the install of this tool, and the batch links it; requiring it would refuse every write of the
    register until then."""
    filed = b.get('filed')
    return isinstance(filed, dict) and _at_change(filed) and str(filed['at'])[:10] >= FEATURE_REQUIRED_FROM


def validate_feature(b, rows, where):
    """feature: one key of docs/complete-game.json (lowercase words joined by '-', at most FEATURE_MAX characters) that
    names a row; required for an entry filed on or after FEATURE_REQUIRED_FROM."""
    if 'feature' not in b:
        if feature_required(b):
            return ['%s: filed %s without a feature: every entry filed on or after %s names its row of '
                    'docs/complete-game.json (add or set --feature KEY, or feature --from FILE)'
                    % (where, b['filed'].get('at'), FEATURE_REQUIRED_FROM)]
        return []
    v = b['feature']
    if not isinstance(v, str) or len(v) > FEATURE_MAX or not FEATURE_RE.match(v):
        return ['%s: feature must be one key of docs/complete-game.json (lowercase letters and digits in words joined by '
                '-, at most %d characters), not %r' % (where, FEATURE_MAX, v)]
    if rows is None:
        return ['%s: feature %s is unchecked: docs/complete-game.json cannot be read (an unread row is never a pass)'
                % (where, v)]
    if v not in rows:
        return ['%s: feature %s names no row of docs/complete-game.json (a feature, a part or an outside part: '
                'tools/complete_game.py areas lists them)' % (where, v)]
    return []


def feature_text(key, rows=None):
    """The Feature row: the row's name and its key; the key alone when the rows cannot be read."""
    rows = feature_rows() if rows is None else rows
    name = (rows or {}).get(key)
    return '%s (`%s`)' % (name, key) if name else '`%s`' % key


def link_features(by_id, plan, rows=None):
    """The batch `feature --from FILE`: PLAN {ID: KEY} sets each entry's feature. All or nothing: a plan that is not
    such an object, an unknown ID, a key that is not a row key or names no row raises ValueError before anything is
    set. Returns the line that says what was done."""
    rows = feature_rows() if rows is None else rows
    if not isinstance(plan, dict) or not plan or \
            not all(isinstance(k, str) and isinstance(v, str) for k, v in plan.items()):
        raise ValueError('feature --from FILE: the file holds one JSON object {"ID": "KEY", ...} with at least one '
                         'entry; nothing written')
    if rows is None:
        raise ValueError('feature: docs/complete-game.json cannot be read, so no key can be checked; nothing written')
    bad = ['%s: no such register entry' % i for i in sorted(plan) if i not in by_id]
    for i, k in sorted(plan.items()):
        if len(k) > FEATURE_MAX or not FEATURE_RE.match(k):
            bad.append('%s: %r is not a row key (lowercase words joined by -, at most %d characters)'
                       % (i, k, FEATURE_MAX))
        elif k not in rows:
            bad.append('%s: %s names no row of docs/complete-game.json' % (i, k))
    if bad:
        raise ValueError('feature: refused, nothing written (%d problem%s):\n%s' % (
            len(bad), '' if len(bad) == 1 else 's', '\n'.join(bad)))
    moved = linked = 0
    for i, k in sorted(plan.items()):
        old = by_id[i].get('feature')
        if old != k:
            moved += old is not None
            linked += old is None
            by_id[i]['feature'] = k
    return 'feature: %d entries named: %d linked, %d moved to another row, %d already on their row' % (
        len(plan), linked, moved, len(plan) - linked - moved)


def load_guard_sources(root=ROOT):
    """The look book pages (tests/lookbook/pages.json) and the REGRESSION markers in the code (tools/lookbook.py)."""
    import lookbook
    book = Path(root) / lookbook.BOOK
    pages = json.loads(book.read_text(encoding='utf-8')).get('pages', []) if book.is_file() else []
    return pages, lookbook.scan_regressions(root)


def guard_lists(pages, markers):
    """{entry: {"lookbook": [...], "tests": [...]}} as the pages and the markers name the entries."""
    want = {}
    for p in pages:
        for e in p.get('register') or []:
            want.setdefault(e, {}).setdefault('lookbook', set()).add(p['id'])
    for m in markers:
        test = m['test'] + ('::%s' % m['test_name'] if m.get('test_name') else '')
        want.setdefault(m['entry'], {}).setdefault('tests', set()).add(test)
    return {e: {k: sorted(v) for k, v in sorted(d.items())} for e, d in want.items()}


def _guard_sources(pages, markers):
    if pages is None or markers is None:
        p, m = load_guard_sources()
        pages = p if pages is None else pages
        markers = m if markers is None else markers
    return pages, markers


def guard_problems(bugs, pages=None, markers=None):
    """Both ways: a look book page or a REGRESSION marker naming an entry is on its guard, and its guard names nothing
    else. [] when the register and the code agree."""
    pages, markers = _guard_sources(pages, markers)
    want = guard_lists(pages, markers)
    page_ids = {p.get('id') for p in pages}
    out = []
    for b in bugs:
        have = b.get('guard') if isinstance(b.get('guard'), dict) else {}
        w = want.get(b['id'], {})
        for x in sorted(set(w.get('lookbook', [])) - set(have.get('lookbook', []))):
            out.append('%s: the look book page %s names it, but its guard does not (tools/bug_register.py backfill-since)'
                       % (b['id'], x))
        for x in sorted(set(w.get('tests', [])) - set(have.get('tests', []))):
            out.append('%s: a REGRESSION marker names it with the test %s, but its guard does not (tools/bug_register.py '
                       'backfill-since)' % (b['id'], x))
        for x in sorted(set(have.get('lookbook', [])) - set(w.get('lookbook', []))):
            out.append('%s: its guard names the look book page %s, %s' % (
                b['id'], x, 'which tests/lookbook/pages.json does not have' if x not in page_ids
                else 'which does not name it in its register list'))
        for x in sorted(set(have.get('tests', [])) - set(w.get('tests', []))):
            out.append('%s: its guard names the test %s, but no REGRESSION marker of the entry names it' % (b['id'], x))
    return out


def sync_guards(bugs, pages=None, markers=None):
    """Write every entry's guard from the look book pages and the REGRESSION markers; returns the changed ids."""
    pages, markers = _guard_sources(pages, markers)
    want = guard_lists(pages, markers)
    changed = []
    for b in bugs:
        w = want.get(b['id'])
        if w and b.get('guard') != w:
            b['guard'] = w
            changed.append(b['id'])
        elif not w and 'guard' in b:
            del b['guard']
            changed.append(b['id'])
    return changed


def guard_text(g):
    parts = []
    if g.get('lookbook'):
        parts.append('look book %s' % ', '.join('[%s](../lookbook/%s.md)' % (p, p) for p in g['lookbook']))
    if g.get('tests'):
        parts.append('%s %s' % ('test' if len(g['tests']) == 1 else 'tests', ', '.join('`%s`' % t for t in g['tests'])))
    return '; '.join(parts) + ' ([regression markers](../LOOKBOOK.md#regression-markers))'


def validate_waiting(b, where):
    """waiting_on: "Lacks dependency: <system>"; deferred: "YYYY-MM-DD: reason"; one line each, open bugs only."""
    errors = []
    waiting, deferred = b.get('waiting_on'), b.get('deferred')
    if 'waiting_on' in b and not (isinstance(waiting, str) and waiting.startswith(WAITING_PREFIX)
                                  and len(waiting) > len(WAITING_PREFIX) and _line_ok(waiting, LINE_MAX)):
        errors.append('%s: waiting_on must be one line "%s<system>" without |' % (where, WAITING_PREFIX))
    if 'deferred' in b and not (isinstance(deferred, str) and DEFERRED_RE.match(deferred) and _line_ok(deferred, LINE_MAX)):
        errors.append('%s: deferred must be one line "YYYY-MM-DD: reason" without | (the maintainer\'s deferral)'
                      % where)
    if (waiting or deferred) and b.get('state') != 'open':
        errors.append('%s: waiting_on and deferred belong to open bugs; clear them when it is fixed or closed' % where)
    return errors


def releases_of(b):
    """The releases (x.y.z, any devN or rcN of one release counted once) a bug persists in."""
    seen = b.get('persists_in')
    if not isinstance(seen, list):
        return []
    return sorted({re.sub(r'^v|-.*$', '', str(v)) for v in seen}, key=lambda v: [int(x) for x in v.split('.')
                                                                                if x.isdigit()])


DEFERRAL_TARGET_RE = re.compile(r'\bto v(\d+)\.(\d+)\.(\d+)\b')


def _version_tuple(text):
    m = re.match(r'^v?(\d+)\.(\d+)\.(\d+)', str(text or ''))
    return tuple(int(x) for x in m.groups()) if m else None


def deferral_expired(b, version):
    """The target of a maintainer deferral that no longer counts, or None. A deferral naming a version ("deferred ...
    to v0.0.52") counts only while VERSION (devN/rcN suffix ignored) is older than that target; at or past it the
    bug needs a new triage (REGISTER-DEFERRAL-EXPIRES-53). Without a named target, or without VERSION, it stands."""
    now = _version_tuple(version)
    m = DEFERRAL_TARGET_RE.search(str(b.get('deferred') or ''))
    if now is None or not m:
        return None
    target = tuple(int(x) for x in m.groups())
    return 'v%d.%d.%d' % target if now >= target else None


def long_persisting(bugs, todo_text=None, version=None):
    """[(bug, reason or None)] of open bugs seen in LONG_PERSISTING releases or more, and of every open bug that came
    back after it was fixed or closed (a regression needs a reason of record at once: REGISTER-REGRESSION-HANDLER-52);
    the reason is why that is not a failure: waiting on a missing dependency, deferred by the maintainer, or on the
    given TODO list."""
    out = []

    def back(b):   # came back after a fixed or closed state (a return of an entry closed internally is not counted here)
        return any(isinstance(r, dict) and r.get('was') in ('fixed', 'closed') for r in b.get('reopenings') or [])
    for b in sorted(bugs, key=lambda b: (not back(b), -len(releases_of(b)), b['id'])):
        if b.get('state') != 'open' or len(releases_of(b)) < LONG_PERSISTING and not back(b):
            continue
        if b.get('waiting_on'):
            reason = b['waiting_on']
        elif b.get('deferred') and not deferral_expired(b, version):
            reason = 'deferred by the maintainer, ' + b['deferred']
        elif todo_text is not None and re.search(r'(?<![A-Z0-9-])%s(?![A-Z0-9-])' % re.escape(b['id']), todo_text):
            reason = 'on the release TODO list'
        else:
            reason = None
        out.append((b, reason))
    return out


TITLE_WORD_RE = re.compile(r'[a-z0-9]+')
TITLE_STOP = frozenset('a an the of in on at to for and or is are be by with from its it as not no that this'.split())


def title_words(text):
    return {w for w in TITLE_WORD_RE.findall(str(text).casefold()) if w not in TITLE_STOP and len(w) > 2}


def closest(bugs, title, limit=5, states=('open',)):
    """[(score, bug)] of the bugs in STATES whose title shares the most words with TITLE (Jaccard of significant
    words)."""
    words = title_words(title)
    scored = []
    for b in bugs:
        if b.get('state') not in states:
            continue
        other = title_words(b.get('title'))
        if words and other:
            score = len(words & other) / len(words | other)
            if score > 0:
                scored.append((score, b))
    return sorted(scored, key=lambda item: (-item[0], item[1]['id']))[:limit]


SAME_TITLE = 0.6
# A closed bug that comes back is reopened, never registered again (REGISTER-REGRESSION-HANDLER-52, the maintainer,
# 25 October 2026: "so as to NOT open up old bugs as new ones if it's something that has been closed but has been
# regressed"): each return is the next entry of its reopenings (the old regressions list, REGISTER-REGRESSIONS-UNIFIED-72),
# its Closed record moves into its closed history, and the bug goes one severity step up. Both lists only grow.
REOPEN_NEED = {'n', 'at', 'version', 'by', 'seen_in', 'was', 'closing', 'window', 'what'}


def validate_reopenings(b, where):
    """reopenings: numbered 1, 2, 3 ... with no gap, in time order; each {n, at, version, by, seen_in, was, closing (the
    n of the closed_history entry it reopens, or null), window {closed_version, closed_commit, seen_version,
    seen_commit}, what; optional map, coordinates, cause, source}."""
    if 'regressions' in b:
        return ['%s: the old regressions list is now "reopenings": run tools/bug_register.py backfill-since, which turns '
                'it into reopenings and keeps every record' % where]
    rs = b.get('reopenings')
    if rs is None:
        return []
    if not isinstance(rs, list) or not rs:
        return ['%s: reopenings must be a non-empty list' % where]
    hist = b.get('closed_history') if isinstance(b.get('closed_history'), list) else []
    errors = []
    for i, r in enumerate(rs, 1):
        w = '%s reopening %d' % (where, i)
        if not isinstance(r, dict) or set(r) - REOPEN_KEYS or REOPEN_NEED - set(r):
            return ['%s: a reopening is {%s; optional %s}' % (w, ', '.join(sorted(REOPEN_NEED)),
                                                               ', '.join(sorted(REOPEN_KEYS - REOPEN_NEED)))]
        if r['n'] != i:
            return ['%s: reopenings are numbered n = 1, 2, 3 ... in order, with no gap' % where]
        if not _record_at_ok(r['at']) or r['at'] == SINCE_UNKNOWN:
            errors.append('%s: at is YYYY-MM-DDTHH:MMZ (UTC) or a date YYYY-MM-DD (time not recorded)' % w)
        if not REPORT_VERSION_RE.match(str(r['version'])):
            errors.append('%s: version is the version it came back in' % w)
        if r['by'] not in ROLE_KEYS + (NOT_RECORDED,):
            errors.append('%s: by is a role, one of %s' % (w, ', '.join(ROLE_KEYS)))
        elif _at_change(r) and r['by'] == NOT_RECORDED:
            errors.append('%s: a reopening written at the change names the role' % w)
        if not _line_ok(r['seen_in'], 300):
            errors.append('%s: seen_in is the build or the commit it was seen in, one line' % w)
        if r['was'] not in REOPEN_WAS:
            errors.append('%s: was is one of %s' % (w, ', '.join(REOPEN_WAS)))
        c = r['closing']
        if c is not None and not (isinstance(c, int) and not isinstance(c, bool) and 1 <= c <= len(hist)):
            errors.append('%s: closing is the n of the closed_history entry it reopens, or null' % w)
            c = None
        if r['was'] == 'closed internally' and r['closing'] is not None:
            errors.append('%s: an entry closed internally had no closing to name' % w)
        win = r['window']
        if not isinstance(win, dict) or set(win) != set(WINDOW_KEYS) \
                or not all(_record_version_ok(win[k]) for k in ('closed_version', 'seen_version')) \
                or not all(_commit_ok(win[k]) for k in ('closed_commit', 'seen_commit')):
            errors.append('%s: window is {%s}: versions and commits, or unknown' % (w, ', '.join(WINDOW_KEYS)))
        elif win['seen_version'] != r['version']:
            errors.append('%s: the window ends at the version it came back in (%s)' % (w, r['version']))
        elif c is not None and isinstance(hist[c - 1], dict) and hist[c - 1].get('version') not in (None, SINCE_UNKNOWN) \
                and win['closed_version'] != hist[c - 1]['version']:
            errors.append('%s: the window starts at the version of the closing it reopens (%s)'
                          % (w, hist[c - 1]['version']))
        if not _line_ok(r['what'], 200000):
            errors.append('%s: what is one line: what was seen' % w)
        if 'cause' in r and not _line_ok(r['cause'], 300):
            errors.append('%s: cause is one line: the change that brought it back' % w)
        if 'source' in r and r['source'] not in RECORD_SOURCES:
            errors.append('%s: source is one of %s' % (w, ', '.join(RECORD_SOURCES)))
        errors += validate_place(r, w)
    ats = [_utc(r['at']) for r in rs if isinstance(r.get('at'), str)]
    if [a[:10] for a in ats] != sorted(a[:10] for a in ats):
        errors.append('%s: reopenings must be in time order' % where)
    return errors


def append_only_problems(old_bugs, new_bugs):
    """The closed history and the reopenings only grow: every record of OLD_BUGS is in NEW_BUGS unchanged, at its place."""
    new = {b['id']: b for b in new_bugs if isinstance(b, dict) and 'id' in b}
    out = []
    for o in old_bugs:
        if not isinstance(o, dict):
            continue
        for key in ('closed_history', 'reopenings'):
            before = o.get(key) if isinstance(o.get(key), list) else []
            if not before:
                continue
            n = new.get(o.get('id'))
            after = n.get(key) if n is not None and isinstance(n.get(key), list) else []
            for i, rec in enumerate(before):
                if i >= len(after):
                    out.append('%s: %s %d was removed' % (o['id'], key, i + 1))
                elif after[i] != rec:
                    out.append('%s: %s %d was changed (a record is never edited; a new event is appended)'
                               % (o['id'], key, i + 1))
    return out


def fixed_series(b):
    """The release series of fixed_in (66 for v0.0.66-dev2), or None."""
    m = re.match(r'^v0\.0\.(\d+)', str(b.get('fixed_in') or ''))
    return int(m.group(1)) if m else None


def needs_closure(b):
    """The ratchet: a bug fixed in CLOSURE_RATCHET_SERIES or later needs its shipped and confirmed steps."""
    s = fixed_series(b)
    return b.get('state') == 'fixed' and s is not None and s >= CLOSURE_RATCHET_SERIES


def steps_of(b, stage=None):
    steps = b.get('closure') or []
    return [s for s in steps if isinstance(s, dict) and (stage is None or s.get('stage') == stage)]


def closure_stage(b):
    """The furthest closure stage a bug reached (its last step's stage), or None."""
    steps = steps_of(b)
    return steps[-1].get('stage') if steps else None


def closed_internally(b):
    """Fixed in source and shipped in a numbered build (whatever its state says)."""
    return bool(steps_of(b, 'shipped'))


def confirmed(b):
    return any(s.get('stage') in CONFIRMED_STAGES for s in steps_of(b))


def validate_closure(b, where):
    """closure: time-ordered steps {stage, who, where, when, how, why}; the ratchet on new fixed bugs."""
    errors = []
    steps = b.get('closure')
    if steps is not None:
        if not isinstance(steps, list) or not steps:
            return ['%s: closure must be a non-empty list of steps' % where]
        for s in steps:
            if not isinstance(s, dict) or set(s) != set(STEP_KEYS):
                return ['%s: each closure step has exactly %s' % (where, ', '.join(STEP_KEYS))]
            if s['stage'] not in STAGES:
                errors.append('%s: closure stage must be one of %s' % (where, ', '.join(STAGES)))
            if not (_line_ok(s['where'], LINE_MAX) and STEP_WHERE_RE.match(s['where'])):
                errors.append('%s: closure where names the version first, then the commit or build, e.g. '
                              '"v0.0.66-dev2 (505a6332)"' % where)
            if not REPORT_AT_RE.match(str(s['when'])):
                errors.append('%s: closure when is YYYY-MM-DD (or with HH:MM +ZZZZ)' % where)
            for k in ('who', 'how', 'why'):
                if not _line_ok(s[k], LINE_MAX):
                    errors.append('%s: closure %s must be one line without |' % (where, k))
            if errors:
                return errors
        whens = [str(s['when']) for s in steps]
        if whens != sorted(whens):
            errors.append('%s: closure steps must be in time order' % where)
        shipped = steps_of(b, 'shipped')
        if shipped and b.get('state') == 'fixed' and b.get('fixed_in') \
                and not shipped[0]['where'].startswith(b['fixed_in']):
            errors.append('%s: the first shipped step (%s) must name fixed_in %s' % (where, shipped[0]['where'],
                                                                                      b['fixed_in']))
    if needs_closure(b):
        if not closed_internally(b):
            errors.append('%s: fixed in %s without a "shipped" closure step: add it (bug_register.py step %s --stage '
                          'shipped ...) or keep the bug open with its "fixed in source" step' % (where, b['fixed_in'],
                                                                                                  b['id']))
        if not confirmed(b):
            errors.append('%s: fixed in %s without a "confirmed ..." closure step: a journey, a session, a playtest, the '
                          'maintainer or a tester confirms a game fix; a build or a test confirms a builder or tooling '
                          'fix (its why says why no play check applies)' % (where, b['fixed_in']))
        elif b.get('reproduction') in INTERMITTENT and not confirmed_repeatedly(b):
            errors.append('%s: reproduction "%s": one passing run does not confirm it (WANDER-DOOR-RULE-66 was set fixed on '
                          'one journey and failed the next): two or more "confirmed ..." steps, or one whose how names the '
                          'runs ("3 journeys", "10 sessions"), or the maintainer\'s or a tester\'s confirmation'
                          % (where, b['reproduction']))
    return errors


# A bug that does not show every time (reproduction sometimes or once: where actors walk, a timing, a load order) is
# confirmed by repeated runs, never by one passing journey: WANDER-DOOR-RULE-66 was set fixed in v0.0.66-dev11 on one
# passing journey and the v0.0.66-dev12 journey failed the same step again (16 November 2026).
INTERMITTENT = ('sometimes', 'once')
RUNS_RE = re.compile(r'\b(\d+)\s+(?:of\s+\d+\s+)?(?:runs?|sessions?|journeys?|passes|gates?|builds?|playtests?|times)\b', re.I)


def confirmed_repeatedly(b):
    """Two or more confirmed steps, one confirmed step naming two or more runs, or the maintainer's or a tester's word."""
    steps = [s for s in steps_of(b) if s.get('stage') in CONFIRMED_STAGES]
    if len(steps) >= 2 or any(s['stage'] in ('confirmed by the maintainer', 'confirmed by a tester') for s in steps):
        return True
    return any(int(m.group(1)) >= 2 for s in steps for m in RUNS_RE.finditer('%s %s' % (s['how'], s['why'])))


def validate_history(b, where):
    """history: time-ordered dated facts {at, version (optional), note}."""
    hist = b.get('history')
    if hist is None:
        return []
    if not isinstance(hist, list) or not hist:
        return ['%s: history must be a non-empty list' % where]
    for h in hist:
        if not isinstance(h, dict) or not {'at', 'note'} <= set(h) or set(h) - HISTORY_KEYS \
                or not REPORT_AT_RE.match(str(h.get('at'))) or not _line_ok(h.get('note'), 200000) \
                or ('version' in h and not REPORT_VERSION_RE.match(str(h.get('version')))):
            return ['%s: each history line needs at (YYYY-MM-DD, or with HH:MM +ZZZZ) and a one-line note, optional '
                    'version (vX.Y.Z[-devN])' % where]
    ats = [str(h['at']) for h in hist]
    if ats != sorted(ats):
        return ['%s: history must be in time order' % where]
    return []


# THE PROOF IN PLAY OF A "CONFIRMED IN PLAY" STEP (PROOF-LEVELS-AUTO-TRIES-75, 18 December 2026): the claims of the macro
# library's claims list (tests/macros/claims.json) that name an entry in their register field carry a proof level computed
# from the tries ledger and the review and approval records (tools/macro_library.py: 0 not seen in play, 1 seen in play by
# an automated run, 2 confirmed by a reviewer, 3 approved by the maintainer). `step --stage "confirmed in play"` is refused
# while such a claim is at level 0 (the lowest of them counts); an entry no claim names is confirmed as before, with a note
# that no proof level backs the step. The other confirmed stages (by the maintainer, a tester, a build, a test) are
# unchanged.
PROOF_STAGE = 'confirmed in play'
PROOF_LEVEL_NAMES = ('not seen in play', 'seen in play by an automated run', 'confirmed by a reviewer',
                     'approved by the maintainer')


def play_proof(bug_id, lib=None):
    """(refusal or None, note or None) of a "confirmed in play" step on BUG_ID: refused when a claim of the claims list
    names BUG_ID and the lowest proof level of those claims is 0; with no claim naming it, no refusal and a note; LIB: a
    tools/macro_library.py Library (the tree's when None)."""
    import macro_library as ml
    lib = ml.Library(ROOT) if lib is None else lib
    claims = [c for c in (lib.claims() or {}).get('claims') or []
              if isinstance(c, dict) and isinstance(c.get('id'), str) and bug_id in (c.get('register') or [])]
    if not claims:
        return None, ('note: no claim of tests/macros/claims.json names %s, so no proof level backs this step (a claim '
                      'with its entry and a played PASS gives it one)' % bug_id)
    levels = ml.proof_levels(lib)
    got = [(c, ml.proof_level(lib, c, levels=levels)) for c in claims]
    low = min(lv['level'] for _, lv in got)
    shown = ', '.join('%s (%s: level %d)' % (c['id'], lv['entry'] or 'no entry yet', lv['level']) for c, lv in got)
    if low < 1:
        return ('%s: "%s" refused: the claim%s naming it %s at proof level 0, %s: %s; record a played PASS of its entry '
                'first (tools/macro_library.py try), or write the entry of a claim that has none'
                % (bug_id, PROOF_STAGE, '' if len(got) == 1 else 's', 'is' if len(got) == 1 else 'are',
                   PROOF_LEVEL_NAMES[0], shown)), None
    return None, 'proof in play of %s: level %d, %s: %s' % (bug_id, low, PROOF_LEVEL_NAMES[low], shown)


def add_step(b, stage, who, where, when, how, why):
    """One closure step, kept in time order (a step equal to an existing one is refused)."""
    step = {'stage': stage, 'who': who, 'where': where, 'when': when, 'how': how, 'why': why}
    if step in (b.get('closure') or []):
        raise ValueError('closure step already recorded')
    b['closure'] = sorted((b.get('closure') or []) + [step], key=lambda s: str(s['when']))
    return step


def add_history(b, at, note, version=None):
    line = {'at': at, 'note': note}
    if version:
        line['version'] = version
    if line in (b.get('history') or []):
        raise ValueError('history line already recorded')
    b['history'] = sorted((b.get('history') or []) + [line], key=lambda h: str(h['at']))
    return line


# An open bug that is closed internally (it carries the closure steps of a fix) and is seen again in a build that holds
# the fix came back as much as a fixed one: `reopen` takes it too (the intake's track.py seen looks for this name in the
# tool before it asks for that reopen; a tool without it reopens fixed or closed bugs only).
REOPENS_CLOSED_INTERNALLY = True
FIX_STEP_STAGES = ('fixed in source', 'shipped')


def now_utc():
    """The UTC time of now, as the records keep it: YYYY-MM-DDTHH:MMZ."""
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')


def utc_at(at):
    """A time as the records keep it: 'YYYY-MM-DD HH:MM +ZZZZ' becomes 'YYYY-MM-DDTHH:MMZ'; a date alone or a UTC time
    stays as it is."""
    if isinstance(at, str) and len(at) > 10 and not UTC_AT_RE.match(at):
        u = _utc(at)
        if len(u) == 16:
            return '%sT%sZ' % (u[:10], u[11:16])
    return at


def fix_commit_of(b):
    """The commit of the entry's fix: fix_commit, else the commit its last fixed-in-source step names; or None."""
    if b.get('fix_commit'):
        return b['fix_commit']
    for s in reversed(steps_of(b, 'fixed in source')):
        m = COMMIT_IN_RE.search(str(s.get('where')))
        if m:
            return m.group(1)
    return None


def checkout_version():
    """The version of this checkout's VERSION file ('v0.0.72-dev5'), or 'unknown'. The intake passes the version of the
    work (its working-version record) instead: a register worktree's VERSION can be releases behind."""
    vfile = ROOT / 'VERSION'
    v = vfile.read_text(encoding='utf-8').strip() if vfile.is_file() else ''
    return 'v' + v.lstrip('v') if v else SINCE_UNKNOWN


def closed_record(b, role, approved, version, why, commit=None, gate=None, state=None):
    """THE CLOSED RECORD, written at the change to fixed or closed and never typed (REGISTER-STATUS-SINCE-NOT-SHOWN-72):
    who closes it (ROLE), now in UTC, the version (default the checkout's), the maintainer's APPROVED, the explanation
    WHY {kind, of?, note?}, the commit (a fixed entry's default: its fix commit) and the gate. STATE is the state it
    changes to (default the entry's). The one writer of the record: `set` and the intake's batch of closure steps
    both call it. A ValueError names what is wrong, and the entry is untouched then."""
    state = state or b.get('state')
    if state not in ('fixed', 'closed'):
        raise ValueError('%s: a Closed record is written at a change to fixed or closed' % b.get('id'))
    if role not in ROLE_KEYS:
        raise ValueError('%s: who closes it is a role, one of %s' % (b.get('id'), ', '.join(ROLE_KEYS)))
    if approved not in APPROVAL_KEYS:
        raise ValueError('%s: the maintainer\'s approval is one of %s' % (b.get('id'), ', '.join(APPROVAL_KEYS)))
    why = dict(why or {})
    kind = why.get('kind')
    if state == 'fixed' and kind != 'fixed':
        raise ValueError('%s: a fixed entry\'s explanation is "fixed"' % b.get('id'))
    if state == 'closed' and (kind not in CLOSE_KIND_KEYS or kind in ('fixed', NOT_RECORDED)):
        raise ValueError('%s: a closing\'s explanation is one of %s' % (b.get('id'), ', '.join(
            k for k in CLOSE_KIND_KEYS if k not in ('fixed', NOT_RECORDED))))
    if gate is not None and not (isinstance(gate, int) and not isinstance(gate, bool) and gate > 0):
        raise ValueError('%s: the gate is the number of the gate that passed it' % b.get('id'))
    rec = {'by': role, 'at': now_utc(), 'version': version or checkout_version(), 'approved': approved, 'why': why}
    commit = commit or (fix_commit_of(b) if state == 'fixed' else None)
    if commit:
        rec['commit'] = commit
    if gate:
        rec['gate'] = gate
    b['closed'] = rec
    b.pop('status_reason', None)
    return rec


def _reopening(b, version, at, role, seen_in, commit, what, cause, place, was, closing, closed_version, closed_commit):
    entry = {'n': len(b.get('reopenings') or []) + 1, 'at': utc_at(at), 'version': version, 'by': role or NOT_RECORDED,
             'seen_in': seen_in or commit or 'not recorded', 'was': was, 'closing': closing,
             'window': {'closed_version': closed_version or SINCE_UNKNOWN, 'closed_commit': closed_commit or SINCE_UNKNOWN,
                        'seen_version': version, 'seen_commit': commit or SINCE_UNKNOWN},
             'what': ' '.join(str(what or 'Came back in %s.' % version).split())}
    if cause:
        entry['cause'] = cause
    for k, _ in PLACE_CHECKS:
        if (place or {}).get(k):
            entry[k] = place[k]
    b['reopenings'] = list(b.get('reopenings') or []) + [entry]
    return entry


def reopen(b, version, at, by=None, note=None, role=None, seen_in=None, commit=None, what=None, place=None):
    """Reopen a fixed or closed bug that came back: the next entry of its reopenings (when, version, who, seen in, the
    closing it reopens, the regression window from that closing's version and commit to the commit it was seen at,
    where, what; BY is the change that brought it back, when known), its Closed record moved into its closed history in
    the same write, state open, one severity step up. Nothing is rewritten: both lists only grow.
    An OPEN bug with the closure steps of a fix (closed internally) came back the same way: its steps move into its
    history, a dated history line and a report record the return, and its reopening names no closing."""
    if b['state'] == 'open' and any(isinstance(s, dict) and s.get('stage') in FIX_STEP_STAGES
                                    for s in b.get('closure') or []):
        return reopen_closed_internally(b, version, at, by, note, role, seen_in, commit, what, place)
    if b['state'] not in ('fixed', 'closed'):
        raise ValueError('%s is %s: only a fixed or closed bug, or an open one with the closure steps of a fix, can come '
                         'back' % (b['id'], b['state']))
    closed = b.pop('closed', None)
    closing, cv, cc = None, None, None
    if isinstance(closed, dict):
        hist = list(b.get('closed_history') or [])
        hist.append(dict(closed, n=len(hist) + 1))
        b['closed_history'] = hist
        closing, cv, cc = len(hist), closed.get('version'), closed.get('commit')
    if cv in (None, SINCE_UNKNOWN):
        cv = b.get('fixed_in')
    entry = _reopening(b, version, at, role, seen_in, commit, what or note, by, place, b['state'], closing, cv,
                       cc or fix_commit_of(b))
    before = 'fixed in %s' % b['fixed_in'] if b.get('fixed_in') else b['state']
    b['status'] = 'REGRESSED in %s (%s before)%s. Before: %s' % (version, before, ': ' + note if note else '',
                                                                 b['status'])
    b['state'], b['fixed_in'], b['owner_accepted'] = 'open', None, None
    for k in ('fix_commit', 'fixed_date', 'todo', 'status_reason'):
        b.pop(k, None)                      # the fix record belongs to the state it left (the closing keeps its commit)
    # the closure steps of the fix that did not hold stay as history (closed is never gone: the timeline keeps them)
    for s in b.pop('closure', None) or []:
        line = {'at': s['when'], 'note': 'Before the regression: %s, %s (%s; %s: %s)' % (
            s['stage'], s['where'], s['who'], s['how'], s['why'])}
        if line not in (b.get('history') or []):
            b['history'] = sorted((b.get('history') or []) + [line], key=lambda h: str(h['at']))
    _raise_severity(b, version)
    if has_facts(b):
        b['persists_in'] = [version]
    return entry


def _raise_severity(b, version):
    if b.get('severity') in SEVERITIES:
        raised = SEVERITIES[max(SEVERITIES.index(b['severity']) - 1, 0)]
        if raised != b['severity']:
            r = 'Regressed in %s (was %s): %s' % (version, b['severity'], b.get('severity_reason'))
            # the field's limit is 160 characters (check above): a long earlier reason is cut, never refused
            b['severity_reason'] = r if len(r) <= 160 else r[:157].rstrip() + '...'
            b['severity'] = raised


def reopen_closed_internally(b, version, at, by=None, note=None, role=None, seen_in=None, commit=None, what=None,
                             place=None):
    """`reopen` of an OPEN bug that carries the closure steps of a fix (fixed in source, shipped): seen again in a build
    that holds the fix, the fix did not hold. The steps move into the history ("Before the regression: ..."), so they
    are never read as the current fix again (closure_stage, closed_internally and the set --state fixed ratchet read
    only `closure`), a history line and a report record the return, the status says it, one severity step up, and the
    next reopening (was "closed internally", no closing; its window starts at the fix's version and commit)."""
    steps = [s for s in b.get('closure') or [] if isinstance(s, dict)]
    fix_steps = [s for s in steps if s.get('stage') in FIX_STEP_STAGES]
    fixes = sorted({str(s.get('where', '')).split(' ')[0] for s in fix_steps} - {''})
    cv = _where_version(fix_steps[-1].get('where')) if fix_steps else None
    entry = _reopening(b, version, at, role, seen_in, commit, what or note, by, place, 'closed internally', None, cv,
                       fix_commit_of(b))
    for s in b.pop('closure', None) or []:
        line = {'at': s['when'], 'note': 'Before the regression: %s, %s (%s; %s: %s)' % (
            s['stage'], s['where'], s['who'], s['how'], s['why'])}
        if line not in (b.get('history') or []):
            b['history'] = sorted((b.get('history') or []) + [line], key=lambda h: str(h['at']))
    back = {'at': at, 'version': version, 'note': 'Came back in %s after its fix (%s, closed internally) did not '
                                                  'hold%s' % (version, ', '.join(fixes) or 'its closure steps',
                                                              ': ' + note if note else '')}
    if back not in (b.get('history') or []):
        b['history'] = sorted((b.get('history') or []) + [back], key=lambda h: str(h['at']))
    report = {'version': version, 'at': at}
    if note:
        report['note'] = note
    if report not in (b.get('reports') or []):
        b['reports'] = sorted((b.get('reports') or []) + [report], key=lambda r: r['at'])
    for k in ('fix_commit', 'fixed_date', 'todo', 'status_reason'):
        b.pop(k, None)                      # the fix record belongs to the fix that did not hold
    b['status'] = 'REGRESSED in %s (closed internally before: %s)%s. Before: %s' % (
        version, ', '.join(fixes) or 'its closure steps', ': ' + note if note else '', b.get('status') or '')
    _raise_severity(b, version)
    if has_facts(b):
        b['persists_in'] = [version]
    return entry


def _before_text(r):
    cv = (r.get('window') or {}).get('closed_version')
    cv = cv if cv and cv != SINCE_UNKNOWN else None
    if r.get('was') == 'fixed':
        return 'fixed in %s before' % cv if cv else 'fixed before'
    if r.get('was') == 'closed internally':
        return 'closed internally in %s before' % cv if cv else 'closed internally before'
    return '%s before' % r.get('was')


def came_back(b):
    """'in v0.0.52 (fixed in v0.0.45 before)' for each return of a bug, or None."""
    rs = [r for r in b.get('reopenings') or [] if isinstance(r, dict)]
    return '; '.join('in %s (%s)' % (r['version'], _before_text(r)) for r in rs) or None


def _point(version, commit):
    v = version if version and version != SINCE_UNKNOWN else 'a version not recorded'
    c = short(commit) if commit and commit != SINCE_UNKNOWN else 'commit not recorded'
    return '%s (%s)' % (v, c)


def window_text(r):
    """'Came back between v0.0.46 (036b90a7) and v0.0.52 (abc12345)': the cause lies between the two commits."""
    w = r.get('window') or {}
    return 'Came back between %s and %s' % (_point(w.get('closed_version'), w.get('closed_commit')),
                                           _point(w.get('seen_version'), w.get('seen_commit')))


def report_lines(b):
    """One "Reported with <version> at <time>" line per report; a date alone is written as such."""
    out = []
    for r in b.get('reports') or []:
        at = r['at'] if ' ' in r['at'] else '%s (time not recorded)' % r['at']
        note = ': %s' % r['note'] if r.get('note') else ''
        out.append('Reported with %s at %s%s' % (r['version'], at, note))
    return out


def reported_often(b):
    """Reported PERSISTING_MIN times or more, whatever its state (the page lists its reports under the title)."""
    return len(b.get('reports') or []) >= PERSISTING_MIN


def is_persisting(b):
    """PERSISTING is for open bugs only (REGISTER-STATUS-SINCE-NOT-SHOWN-72, 5 December 2026: the banner headed 70 fixed
    or closed pages, and the register's list opened with a closed bug)."""
    return b.get('state') == 'open' and reported_often(b)


def persisting(bugs):
    """Persisting bugs (open, reported two or more times), most reports first."""
    return sorted((b for b in bugs if is_persisting(b)), key=lambda b: (-len(b['reports']), b['id']))


def persisting_heading(b):
    """The heading of the reports block: PERSISTING on an open bug; on a resolved one how often it was reported before."""
    n = len(b['reports'])
    if b.get('state') == 'fixed':
        return 'Reported %d times before the fix' % n
    if b.get('state') == 'closed':
        return 'Reported %d times before it was closed' % n
    return 'PERSISTING: reported %d times; something has to be done' % n


def persisting_block(b):
    out = [PERS_BEGIN, '', '## ' + persisting_heading(b), '']
    out += ['- ' + x for x in report_lines(b)]
    return chr(10).join(out + ['', PERS_END])


def persisting_section(bugs, with_state=True, in_bugs=False):
    """The "Persisting, not resolved" list for the register and the CHIM tracker. IN_BUGS: the page sits in docs/bugs/
    beside the report pages (the CHIM tracker), so a report page is linked as ID.md, not as the register's bugs/ID.md
    (TRACKER-CHIM-PAGE-REPORT-LINKS-55: 45 tracker links named docs/bugs/bugs/ID.md)."""
    items = persisting(bugs)
    if not items:
        return []
    out = ['### Persisting, not resolved', '',
           'Bugs reported two or more times. Most reports first. Each has its report lines on its page.', '']
    for b in items:
        here = ('[%s](%s)' % (b['id'], b['report'][len('bugs/'):]) if b['report'] else b['id']) if in_bugs else link(b)
        out.append('- %s: %s (reported %d times, %s)' % (here, b['title'], len(b['reports']), b['state']))
    return out + ['']


def link(b, prefix=''):
    return '[%s](%s%s)' % (b['id'], prefix, b['report']) if b['report'] else b['id']


def human_date(d):
    if not d or d == 'unknown':
        return 'unknown'
    y, m, day = (int(x) for x in d.split('-'))
    return '%d %s %d' % (day, MONTHS[m - 1], y)


def first_noticed(b):
    date, version = b.get('found_date', 'unknown'), b.get('found_in', 'unknown')
    if date == 'unknown' and version == 'unknown':
        return 'unknown'
    return '%s, in %s' % (human_date(date), 'an unknown version' if version == 'unknown' else version)


def persists_text(b):
    p = b.get('persists_in', 'unknown')
    if isinstance(p, list):
        return ', '.join(p) + ' (last seen)'
    return p


# ------------------------------------------------------------------------------------------------- the status rows
_RELEASES = {}


def _note_head(path, lines):
    """The first LINES lines of a release note, as read_text(encoding='utf-8', errors='replace').split('\\n')[:LINES]
    gives them (universal newlines), reading only as much of the file as they take: a note is read in 4 KiB pieces
    until they hold LINES line ends or the file ends (REGISTER-INTAKE-QUEUE-SLOW-73)."""
    data = b''
    with open(path, 'rb') as f:
        while True:
            piece = f.read(4096)
            data += piece
            text = data.decode('utf-8', errors='replace').replace('\r\n', '\n').replace('\r', '\n')
            if not piece or text.count('\n') >= lines:
                return text.split('\n')[:lines]


def releases(notes=None, finals_only=False):
    """{"dates": {version: YYYY-MM-DD or None}, "finals": [the final releases, oldest first]} from the release notes
    (docs/releases/notes/RELEASE-v*.md): a note's date is its "Release, D Month YYYY" (or "Development snapshot",
    "Release candidate") line, else the first date in its first lines. Read once per notes folder. FINALS_ONLY: the
    dates of the final releases alone, all the register's own rows use (_later_releases, stale_since): the notes of
    the development snapshots and release candidates, three in four of them, are not read (each read is a round trip
    to the register worktree's shared folder; REGISTER-INTAKE-QUEUE-SLOW-73)."""
    notes = Path(notes) if notes else NOTES_DIR
    key = str(notes) if not finals_only else (str(notes), 'finals')
    if key not in _RELEASES:
        dates = {}
        if notes.is_dir():
            for p in sorted(notes.iterdir()):
                m = NOTE_NAME_RE.match(p.name)
                if not m or finals_only and not FINAL_RE.match(m.group(1)):
                    continue
                head = _note_head(p, 12)
                found = [DATE_TEXT_RE.search(x) for x in head if NOTE_DATE_LINE_RE.match(x)]
                found = [x for x in found if x] or [x for x in (DATE_TEXT_RE.search(y) for y in head) if x]
                date = None
                if found:
                    d = found[0]
                    date = '%s-%02d-%02d' % (d.group(3), MONTHS.index(d.group(2)) + 1, int(d.group(1)))
                    date = date if _date_ok(date) else None
                dates[m.group(1)] = date
        finals = sorted((v for v in dates if FINAL_RE.match(v)), key=_version_key)
        _RELEASES[key] = {'dates': dates, 'finals': finals}
    return _RELEASES[key]


def _utc(at):
    """A sortable UTC form of a report or record time ('YYYY-MM-DD HH:MM' or the date alone); '' for none."""
    if not at or at == SINCE_UNKNOWN:
        return ''
    if UTC_AT_RE.match(at):
        return '%s %s' % (at[:10], at[11:16])
    if len(at) > 10:
        try:
            dt = datetime.datetime.strptime(at, '%Y-%m-%d %H:%M %z').astimezone(datetime.timezone.utc)
            return dt.strftime('%Y-%m-%d %H:%M')
        except ValueError:
            return at[:10]
    return at


def _where_version(where):
    m = re.match(r'^(v\d+\.\d+\.\d+(?:-[a-z]+\d*)?)', str(where or ''))
    return m.group(1) if m else None


def looks(b):
    """Every dated look at the entry's fault, oldest first: [{at, version, how, seen, kind}]. A look is the first notice,
    a sighting (report), a return (reopening), a confirmed closure step (a check that did not see it) or last_checked."""
    out = []
    d, v = b.get('found_date'), b.get('found_in')
    d = d if d and d != 'unknown' else None
    v = v if v and v != 'unknown' else None
    if d or v:
        out.append({'at': d, 'version': v, 'how': 'a report', 'seen': True, 'kind': 'noticed'})
    for r in b.get('reports') or []:
        if isinstance(r, dict):
            out.append({'at': r.get('at'), 'version': r.get('version'), 'how': 'a report', 'seen': True,
                        'kind': 'seen again'})
    for r in b.get('reopenings') or []:
        if isinstance(r, dict):
            out.append({'at': r.get('at'), 'version': r.get('version'), 'how': 'a report', 'seen': True,
                        'kind': 'came back'})
    for s in steps_of(b):
        if s.get('stage') in CHECK_STAGES:
            out.append({'at': str(s.get('when') or '') or None, 'version': _where_version(s.get('where')),
                        'how': CHECK_STAGES[s['stage']], 'seen': False, 'kind': s['stage']})
    lc = b.get('last_checked')
    if isinstance(lc, dict):
        out.append({'at': lc.get('at'), 'version': lc.get('version'), 'how': lc.get('how'), 'seen': lc.get('seen'),
                    'kind': 'checked'})
    return sorted(out, key=lambda x: (_utc(x['at']), _version_key(x['version'])))


def _later_releases(look, rel):
    """The final releases after a look: of a later release line than its version (a look in v0.0.58-dev3 counts for
    v0.0.58), else released after its date."""
    if look and look.get('version') and _version_key(look['version']) != (-1,):
        line = _version_key(look['version'])[:3]
        return [r for r in rel['finals'] if _version_key(r)[:3] > line]
    if look and look.get('at'):
        day = look['at'][:10]
        return [r for r in rel['finals'] if rel['dates'].get(r) and rel['dates'][r] > day]
    return list(rel['finals'])


def hunts(b):
    """The stale review's marks as looks for the stale rule: [{at, version, how, seen: None, kind: 'hunted'}]."""
    return [{'at': h.get('at'), 'version': h.get('version'), 'how': 'the stale review', 'seen': None, 'kind': 'hunted'}
            for h in b.get('hunted') or [] if isinstance(h, dict)]


def releases_without_look(b, rel=None, hunted=True):
    """The final releases since the entry's newest look at its fault (all of them when it has none). A mark of the stale
    review counts as a look here (HUNTED_LABEL); hunted=False counts the looks at the fault alone."""
    rel = rel or releases(finals_only=True)
    ls = looks(b) + (hunts(b) if hunted else [])
    return min((_later_releases(x, rel) for x in ls), key=len) if ls else list(rel['finals'])


LOOK_WORDS = {'noticed': 'first noticed', 'seen again': 'a sighting', 'came back': 'a return', 'checked': 'a check'}


def look_word(x):
    """What a look was: first noticed, a sighting, a return, a confirmation (its stage), a check (how)."""
    kind = x.get('kind')
    if kind in CHECK_STAGES:
        return 'a confirmation (%s)' % kind
    if kind == 'checked':
        return 'a check (%s)' % (x.get('how') or 'how not recorded')
    return LOOK_WORDS.get(kind, kind or 'a look')


def stale_since(b, rel=None):
    """(date, version) of the release from which on an entry had no look for STALE_RELEASES releases, or None."""
    rel = rel or releases(finals_only=True)
    later = releases_without_look(b, rel)
    if len(later) < STALE_RELEASES:
        return None
    r = later[STALE_RELEASES - 1]
    return rel['dates'].get(r), r


def _judged(b):
    """The stored judgement of an open entry, while no sighting is newer than it; else None."""
    sr = b.get('status_reason') if isinstance(b.get('status_reason'), dict) else {}
    if sr.get('kind') not in JUDGED_KINDS:
        return None
    newest_seen = max((_utc(x['at']) for x in looks(b) if x['seen'] is True and x['kind'] != 'checked'), default='')
    return sr if _utc(sr.get('at')) >= newest_seen else None


def _closed(b):
    return b['closed'] if isinstance(b.get('closed'), dict) else {}


def reason_kind(b, rel=None):
    """The entry's status reason kind (REASON_KINDS), from its typed data: a closed entry's explanation (its Closed
    record); a fixed one's closure steps; an open one's stored judgement while no sighting is newer, else stale (no look
    in the last STALE_RELEASES releases), else the fix on its way (shipped, fixed in source), its return, its last
    check."""
    st = b.get('state')
    if st == 'closed':
        kind = (_closed(b).get('why') or {}).get('kind')
        return kind if REASON_KINDS.get(kind, ('',))[0] == 'closed' else NOT_RECORDED
    if st == 'fixed':
        return 'fixed-confirmed' if confirmed(b) or b.get('owner_accepted') else 'fixed-shipped'
    judged = _judged(b)
    if judged and judged['kind'] != 'reported-not-reproduced':
        return judged['kind']
    if stale_since(b, rel):
        return 'stale'
    if judged:
        return judged['kind']
    if steps_of(b, 'shipped'):
        return 'fixed-shipped'
    if steps_of(b, 'fixed in source'):
        return 'fixed-in-source'
    if b.get('reopenings'):
        return 'came-back'
    ls = looks(b)
    hs = hunts(b)
    if hs and (not ls or _utc(hs[-1]['at']) > _utc(ls[-1]['at'])):
        return 'hunted'
    if ls and ls[-1]['seen'] is False:
        return 'reported-not-reproduced'
    return 'seen-in-newest'


def status_since(b, rel=None):
    """(word, date, version) of the Status row: Open | Fixed | Closed | Unknown (its kind), since the date, in the
    version (a fixed or closed entry since its Closed record). Plain "Unknown" is never the word."""
    st = b.get('state')
    if st in ('fixed', 'closed'):
        c = _closed(b)
        return st.capitalize(), (str(c.get('at') or '')[:10] or None), c.get('version')
    kind = reason_kind(b, rel)
    if REASON_KINDS[kind][0] == 'unknown':
        if kind == 'stale':
            d, v = stale_since(b, rel)
        else:
            sr = b['status_reason']
            d, v = str(sr.get('at') or '')[:10] or None, sr.get('version')
        return UNKNOWN_WORDS[kind], d, v
    rs = [r for r in b.get('reopenings') or [] if isinstance(r, dict)]
    if rs:
        return 'Open', _utc(rs[-1].get('at'))[:10] or None, rs[-1].get('version')
    return 'Open', b.get('found_date'), b.get('found_in')


STATUS_GROUPS = ('open', 'unknown-stale', 'unknown-judged', 'fixed', 'closed')


def status_group(b, rel=None):
    """The group of the register's counts and tables: open, unknown-stale, unknown-judged (both are open entries,
    shown Unknown), fixed or closed. Derived from the typed data when the register is rendered, never stored."""
    st = b.get('state')
    if st != 'open':
        return st
    kind = reason_kind(b, rel)
    if REASON_KINDS[kind][0] != 'unknown':
        return 'open'
    return 'unknown-stale' if kind == 'stale' else 'unknown-judged'


def _known(x):
    return x if x and x != SINCE_UNKNOWN else None


def when_in(d, v):
    """'5 December 2026, in v0.0.72-dev5', with what is not recorded said so."""
    d, v = _known(d), _known(v)
    if d and v:
        return '%s, in %s' % (human_date(d[:10]), v)
    if v:
        return 'in %s (date not recorded)' % v
    if d:
        return '%s (version not recorded)' % human_date(d[:10])
    return 'date and version not recorded'


def status_text(b, rel=None):
    """The Status row and column: 'Open, since 12 October 2026, in v0.0.38-dev2'."""
    word, d, v = status_since(b, rel)
    d, v = _known(d), _known(v)
    if d and v:
        return '%s, since %s, in %s' % (word, human_date(d), v)
    if v:
        return '%s, in %s (date not recorded)' % (word, v)
    if d:
        return '%s, since %s (version not recorded)' % (word, human_date(d))
    return '%s (date and version not recorded)' % word


def look_text(x):
    """'<day month year> <HH:MM> UTC, in v0.0.72-dev5, in play'; a date alone ends '(time not recorded)'."""
    at = x.get('at')
    if at and len(at) > 10:
        when = '%s %s UTC' % (human_date(_utc(at)[:10]), _utc(at)[11:16])
    else:
        when = human_date(at) if at else 'date not recorded'
    text = '%s, in %s, %s' % (when, x.get('version') or 'an unknown version', x.get('how'))
    if x.get('seen') is False:
        text += ', the fault not seen'
    if at and len(at) == 10:
        text += ' (time not recorded)'
    return text


def last_checked_text(b):
    """The Last checked row and column: the newest look at the fault."""
    ls = looks(b)
    return look_text(ls[-1]) if ls else 'Not checked since it was reported'


def copy_hunts(bugs, by_id, doc, only=frozenset()):
    """The hunted command: each mark of the stale review's file (entries.ID.hunted) onto its entry, as one record per
    run. A run already recorded is kept; only its decision may go from none to one (the maintainer decided later). An
    entry no longer open is left alone (the register moved on since the review). Returns the counts as one line."""
    if doc.get('schema') != 'aw-stalemate-public-1':
        raise SystemExit('hunted: %r is not the stale review\'s file' % doc.get('schema'))
    n = collections.Counter()
    for i, r in sorted((doc.get('entries') or {}).items()):
        m = r.get('hunted')
        if not m or (only and i not in only):
            continue
        b = by_id.get(i)
        if b is None:
            raise SystemExit('hunted: %s is no register entry' % i)
        if b.get('state') != 'open':
            n['not open now'] += 1
            continue
        p = {k: v for k, v in (m.get('proposal') or {}).items() if k in ('kind', 'target') and v}
        rec = {'at': m['at'], 'version': (m.get('line') or {}).get('version'), 'run': m['run'],
               'verdict': m['verdict'], 'proposal': p, 'decision': (m.get('decision') or {}).get('status')}
        hs = b.setdefault('hunted', [])
        same = [h for h in hs if h.get('run') == rec['run']]
        if same:
            if same[0].get('decision') is None and rec['decision']:
                same[0]['decision'] = rec['decision']
                n['decision added'] += 1
            else:
                n['kept'] += 1
            continue
        if hs and hs[-1].get('run', '') > rec['run']:
            raise SystemExit('hunted: %s has a newer run recorded (%s): marks are kept in order' % (i, hs[-1]['run']))
        hs.append(rec)
        n['marked'] += 1
    return 'hunted: %d marked, %d decisions added, %d already recorded, %d not open now' % (
        n['marked'], n['decision added'], n['kept'], n['not open now'])


def hunt_proposal(h, by_id=None):
    """A mark's proposal in words: 'check again', 'merge into <entry>'."""
    p = h.get('proposal') or {}
    word = HUNT_PROPOSALS.get(p.get('kind'), p.get('kind') or 'none recorded')
    if '%s' in word:
        word = word % (_id_ref(p['target'], by_id) if by_id is not None else '`%s`' % p['target']) \
            if p.get('target') else word.replace(' %s', '')
    return word


HUNT_DECISION_WORDS = {'agreed': 'agreed by the maintainer', 'disagreed': 'not agreed by the maintainer',
                       'changed': 'changed by the maintainer'}


def hunted_text(b, by_id=None, rel=None):
    """The Stalemate-hunted row: one line per review run, oldest first, with the entry's own status beside the newest:
    'Stalemate-hunted 24 December 2026 03:20 UTC, in v0.0.76-dev3: proposal check again; agreed by the maintainer;
    still open'. It says the entry was looked at and what was proposed, never that it was solved."""
    out = []
    hs = [h for h in b.get('hunted') or [] if isinstance(h, dict)]
    for n, h in enumerate(hs):
        at = str(h.get('at') or '')
        text = '%s %s UTC, in %s: proposal %s' % (human_date(at[:10]), at[11:16], h.get('version'),
                                                   hunt_proposal(h, by_id))
        if h.get('decision'):
            text += '; ' + HUNT_DECISION_WORDS.get(h['decision'], h['decision'])
        if n == len(hs) - 1:
            word = status_text(b, rel)
            text += '; still open' if b.get('state') == 'open' else '; now %s%s' % (word[:1].lower(), word[1:])
        out.append(text)
    return '<br>'.join(out)


def _id_ref(i, by_id):
    x = (by_id or {}).get(i)
    return page_link(x) if x else '`%s`' % i


def _last_window(b):
    rs = [r for r in b.get('reopenings') or [] if isinstance(r, dict)]
    if not rs:
        return ''
    w = rs[-1].get('window') or {}
    a = _known(w.get('closed_version')) or 'a version not recorded'
    return '; last between %s and %s' % (a, rs[-1].get('version'))


def account_text(status):
    """A status text as a report page shows it: the same words, with its links (written from docs/, as BUGS.md reads
    them) turned to work from docs/bugs/, and nothing read as an HTML tag or as a list, quote or table start."""
    parts = re.split(r'(`[^`]*`)', status.strip())
    for i in range(0, len(parts), 2):
        part = re.sub(r'\]\((?!https?:|mailto:|#)([^)\s#]+)(#[^)\s]*)?\)',
                      lambda m: '](%s%s)' % (posixpath.relpath(posixpath.join('docs', m[1]), 'docs/bugs'), m[2] or ''),
                      parts[i])
        parts[i] = re.sub(r'<(?=[A-Za-z/!])(?!https?:)', '&lt;', part)
    return re.sub(r'^([-+*>#|](?=\s)|\d+(?=\. ))', lambda m: m[1] + '\\' if m[1].isdigit() else '\\' + m[1],
                  ''.join(parts))


def holds(status, page):
    """Whether a page's text has the whole status text, as written or as a page shows it."""
    return status.strip() in page or account_text(status) in page


def unrecorded_check(b, rel=None):
    """A fixed entry with a status text and no shipped or confirmed step: what was checked is only in that text."""
    return bool((b.get('status') or '').strip()) and reason_kind(b, rel) == 'fixed-shipped' and not steps_of(b, 'shipped')


def reason_text(b, by_id=None, rel=None, shown=False):
    """The Status reason row: what the kind says, with its dates and versions from the typed data, then its note."""
    kind = reason_kind(b, rel)
    sr = b.get('status_reason') if isinstance(b.get('status_reason'), dict) else {}
    why = _closed(b).get('why') or {}
    ls = looks(b)
    last = ls[-1] if ls else {}
    n = len(b.get('reopenings') or [])
    if kind == 'seen-in-newest':
        line = 'Seen within the last %d releases: last seen %s.' % (STALE_RELEASES, when_in(last.get('at'),
                                                                                         last.get('version')))
    elif kind == 'reported-not-reproduced':
        judged = _judged(b)
        line = ('Reported, not reproduced (judged %s).' % when_in(judged.get('at'), judged.get('version')) if judged
                else 'Reported, not seen at the last check: %s.' % look_text(last))
    elif kind == 'came-back':
        line = 'Came back (reopened %d time%s%s).' % (n, '' if n == 1 else 's', _last_window(b))
    elif kind == 'fixed-in-source':
        s = steps_of(b, 'fixed in source')[-1]
        line = 'Fixed in source in %s, %s; not in a release yet.' % (s['where'], human_date(str(s['when'])[:10]))
    elif kind == 'fixed-shipped':
        shipped = steps_of(b, 'shipped')
        if shipped:
            line = 'The fix shipped in %s, %s; not confirmed in play yet.' % (shipped[-1]['where'],
                                                                             human_date(str(shipped[-1]['when'])[:10]))
        else:
            version = b.get('fixed_in') or 'an unknown version'
            if unrecorded_check(b, rel):
                # a free status text is not judged: say only that no step records the check, and where the text is
                where = 'on this page' if shown else 'in `%s`' % (
                    archive_for(b).relative_to(ROOT).as_posix() if archivable(b, ARCHIVE_UP_TO) else 'docs/bugs/bugs.json')
                line = ('Fixed in %s; no check of the fix is recorded as a step of its own. The account written at the '
                        'time stands in the status text, %s.' % (version, where))
            else:
                line = 'Fixed in %s; no check of the fix is recorded.' % version
    elif kind == 'fixed-confirmed':
        checks = [s for s in steps_of(b) if s.get('stage') in CONFIRMED_STAGES]
        if checks:
            c = checks[-1]
            line = 'The fix is confirmed: %s, %s, %s.' % (c['stage'], c['where'], human_date(str(c['when'])[:10]))
        else:
            line = 'The fix is confirmed: accepted by the maintainer in %s.' % b.get('owner_accepted')
    elif kind == 'not-a-bug':
        line = 'Closed: not a bug.'
    elif kind == 'duplicate':
        of = why.get('of') or b.get('duplicate_of')
        line = 'Closed: a duplicate of %s.' % _id_ref(of, by_id) if of else 'Closed: a duplicate.'
    elif kind == 'superseded':
        line = 'Closed: superseded by %s.' % _id_ref(why['of'], by_id) if why.get('of') else 'Closed: superseded.'
    elif kind == 'outdated':
        line = 'Closed: outdated, what it was about was replaced or removed.'
    elif kind == NOT_RECORDED:
        line = 'Not recorded when it was closed.'
    elif kind == 'stale':
        # "Not seen or checked since <version> (<n> releases); the last look: <what>, <date>." (5 December 2026)
        n_rel = len(releases_without_look(b, rel))
        since = (_known(last.get('version')) or (human_date(_utc(last['at'])[:10]) if _known(last.get('at')) else None)
                 if last else None) or 'it was reported'
        line = 'Not seen or checked since %s (%d release%s); the last look: %s.' % (
            since, n_rel, '' if n_rel == 1 else 's', '%s, %s' % (
                look_word(last), human_date(_utc(last['at'])[:10]) if _known(last.get('at')) else 'date not recorded')
            if last else 'none recorded')
        fix = [s for s in steps_of(b) if s.get('stage') in FIX_STEP_STAGES]
        if fix:
            line += ' Its last fix step: %s, %s, %s.' % (fix[-1]['stage'], fix[-1]['where'],
                                                          human_date(str(fix[-1]['when'])[:10]))
    elif kind == 'hunted':
        h = (b.get('hunted') or [{}])[-1]
        line = 'Stalemate-hunted %s, in %s: proposal %s; still open, not checked in play since. The last look at the ' \
               'fault before it: %s.' % (human_date(str(h.get('at') or '')[:10]), h.get('version'),
                                         hunt_proposal(h), '%s, %s' % (look_word(last), human_date(_utc(last['at'])[:10])
                                                                       if _known(last.get('at')) else
                                                                       'date not recorded') if last else 'none recorded')
    elif kind == 'cannot-reproduce':
        line = 'Cannot be reproduced (judged %s).' % when_in(sr.get('at'), sr.get('version'))
    else:
        line = 'Not enough information to check it (judged %s).' % when_in(sr.get('at'), sr.get('version'))
    if kind in JUDGED_KINDS and sr.get('note'):
        line += ' ' + sr['note']
    elif b.get('state') == 'closed' and why.get('note'):
        line += ' ' + why['note']
    if n and kind != 'came-back' and b.get('state') == 'open':
        line += ' Came back %d time%s%s.' % (n, '' if n == 1 else 's', _last_window(b))
    return line


def role_text(by):
    return dict(ROLES).get(by, 'someone not recorded')


def record_when(at):
    """'on <day month year> at <HH:MM> UTC'; 'on <day month year>, time not recorded'; 'on a date not recorded'."""
    if isinstance(at, str) and UTC_AT_RE.match(at):
        return 'on %s at %s UTC' % (human_date(at[:10]), at[11:16])
    if _known(at):
        u = _utc(at)
        if len(u) == 16:
            return 'on %s at %s UTC' % (human_date(u[:10]), u[11:16])
        return 'on %s, time not recorded' % human_date(at[:10])
    return 'on a date not recorded'


def _record_head(r):
    v = _known(r.get('version'))
    return 'By %s, %s, %s' % (role_text(r.get('by')), record_when(r.get('at')),
                              'in %s' % v if v else 'in a version not recorded')


def filed_text(b):
    """The Filed row: 'By the maintainer, on <the date> at <the UTC time>, in v0.0.68-dev7'."""
    f = b.get('filed')
    return _record_head(f) if isinstance(f, dict) else 'Not recorded'


def why_text(why, by_id=None):
    kind = (why or {}).get('kind')
    of = (why or {}).get('of')
    if kind == 'duplicate' and of:
        text = 'a duplicate of %s' % _id_ref(of, by_id)
    elif kind == 'superseded' and of:
        text = 'superseded by %s' % _id_ref(of, by_id)
    elif kind == NOT_RECORDED:
        text = 'explanation not recorded'
    else:
        text = dict(CLOSE_KINDS).get(kind, 'explanation not recorded')
    return text + (': %s' % why['note'] if (why or {}).get('note') else '')


def closing_text(c, by_id=None):
    """One closing: 'By the developer, on <the date and UTC time>, in v0.0.72-dev5; approved by the maintainer; fixed:
    the leg joins are closed (abc1234, gate 16170)'."""
    parts = [_record_head(c)]
    if c.get('by') != 'maintainer':
        parts.append(dict(APPROVALS).get(c.get('approved'), dict(APPROVALS)[NOT_RECORDED]))
    tail = [short(c['commit'])] if c.get('commit') else []
    if c.get('gate'):
        tail.append('gate %d' % c['gate'])
    parts.append(why_text(c.get('why'), by_id) + (' (%s)' % ', '.join(tail) if tail else ''))
    return '; '.join(parts)


def closed_text(b, by_id=None):
    """The Closed row: the Closed record of a fixed or closed entry; 'Not closed' for an open one."""
    if b.get('state') not in ('fixed', 'closed'):
        return 'Not closed'
    c = _closed(b)
    return closing_text(c, by_id) if c else 'Not recorded'


def reopening_when(at):
    if isinstance(at, str) and UTC_AT_RE.match(at):
        return '%s, %s UTC' % (human_date(at[:10]), at[11:16])
    if _known(at):
        u = _utc(at)
        return ('%s, %s UTC' % (human_date(u[:10]), u[11:16]) if len(u) == 16
                else '%s, time not recorded' % human_date(at[:10]))
    return 'date not recorded'


def reopened_text(b):
    """The Reopened row: one line per reopening, oldest first, joined with <br> (a table cell takes no list)."""
    return '<br>'.join('&bull; %s, version %s' % (reopening_when(r.get('at')), r.get('version'))
                       for r in b.get('reopenings') or [] if isinstance(r, dict))


def status_rows(b, by_id=None, rel=None, shown=False):
    rel = rel or releases(finals_only=True)
    return [(STATUS_LABEL, status_text(b, rel)), (CHECKED_LABEL, last_checked_text(b)),
            (REASON_LABEL, reason_text(b, by_id, rel, shown)), (FILED_LABEL, filed_text(b)), (CLOSED_LABEL, closed_text(b, by_id))]


def facts_table(b, by_id, families, rel=None, shown=False):
    """The page's facts table: the status rows first (every page), the Reopened row when it came back, then the facts
    (bugs found from v0.0.30 on) with the map and the coordinates directly under Where, then the optional rows."""
    rows = status_rows(b, by_id, rel, shown)
    if b.get('reopenings'):
        rows.append((REOPENED_LABEL, reopened_text(b)))
    if b.get('hunted'):
        rows.append((HUNTED_LABEL, hunted_text(b, by_id, rel)))
    if has_facts(b):
        fam = families.get(b.get('family'))
        dup = b.get('duplicate_of')
        rows += [('Where', b.get('where', 'unknown')),
                 ('Map', map_text(b['map']) if isinstance(b.get('map'), dict) else 'not recorded'),
                 ('Coordinates', coordinates_text(b['coordinates']) if isinstance(b.get('coordinates'), dict)
                  else 'not recorded')]
        # what was left-clicked in dbg hud on mode: a row only when it was recorded (insert if applicable / available)
        if isinstance(b.get('clicked_on'), dict) and b['clicked_on']:
            rows.append(('Clicked on', clicked_text(b['clicked_on'])))
        rows += [('First noticed', first_noticed(b)),
                 ('Reproduction', b.get('reproduction', 'unknown')),
                 ('Duplicate of', (page_link(by_id[dup]) if dup in by_id else '`%s`' % dup) if dup else 'no'),
                 ('Persists in', persists_text(b)),
                 ('Severity', '%s: %s' % (b['severity'], b['severity_reason']) if b.get('severity') else 'unknown'),
                 ('Family', '%s (`%s`)' % (fam['title'], fam['key']) if fam else 'unknown')]
    # the row of docs/complete-game.json it belongs to, next to Family (TRACKER-FEATURE-LINKING-72)
    if b.get('feature'):
        rows.append((FEATURE_LABEL, feature_text(b['feature'])))
    if b.get('fix_commit'):
        rows.append(('Fix commit', '`%s`' % b['fix_commit']))
    if b.get('todo'):
        rows.append(('Planning item', '`%s`' % b['todo']))
    if b.get('waiting_on'):
        rows.append(('Waiting on', b['waiting_on']))
    if b.get('deferred'):
        rows.append(('Deferred by the maintainer', b['deferred']))
    if isinstance(b.get('guard'), dict) and b['guard']:
        rows.append(('Regression guard', guard_text(b['guard'])))
    elif b.get('reopenings'):
        rows.append(('Regression guard', 'No guard recorded: no look book page and no REGRESSION marker names it'))
    if b.get('reopenings'):
        rows.append(('Regression window', '<br>'.join(window_text(r) for r in b['reopenings'] if isinstance(r, dict))))
    if is_chim(b):
        rows.append(('CHIM', '%s ([CHIM Engine tracker](CHIM_TRACKER.md))' % dict(CHIM_PARTS)[b['chim']]))
    rows += build_rows(b)
    if b.get('platform'):
        rows.append(('Platform or emulator', b['platform'] + (' (%s)' % b['platform_reason']
                                                               if b.get('platform_reason') else '')))
    out = [FACTS_BEGIN, '', '| Fact | Value |', '| --- | --- |']
    out += ['| %s | %s |' % (k, v) for k, v in rows]
    return '\n'.join(out + ['', FACTS_END])


TIMELINE_BEGIN = ('<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run '
                  'tools/bug_register.py render -->')
TIMELINE_END = '<!-- END GENERATED TIMELINE -->'


def first_sentence(text, limit=240):
    """The first sentence of a note (for one-line listings), cut at a word past LIMIT characters."""
    text = ' '.join(str(text or '').split())
    m = re.search(r'\.(\s|$)', text)
    if m and m.start() + 1 >= 20:
        text = text[:m.start() + 1]
    if len(text) > limit:
        text = text[:limit].rsplit(' ', 1)[0].rstrip(' ,;:(') + ' ...'
    return text


def events(b):
    """The dated events of one bug from its own data, oldest first: [(at, kind, text)]. Kinds: reported, seen again,
    history, came back, deferred, fixed and the closure stages. The timeline is never written by hand
    (docs/bugs/README.md "Closure"; the journal page is generated from these)."""
    out = []
    d = b.get('found_date')
    if d and d != 'unknown':
        v = b.get('found_in')
        out.append((d, 'reported', 'reported%s' % ('' if not v or v == 'unknown' else ' in %s' % v)))
    for r in b.get('reports') or []:
        note = first_sentence(r.get('note'))
        out.append((r['at'], 'seen again', 'seen again in %s%s' % (r['version'], ': ' + note if note else '')))
    for h in b.get('history') or []:
        out.append((h['at'], 'history', ('%s: ' % h['version'] if h.get('version') else '') + first_sentence(h['note'])))
    for r in b.get('reopenings') or []:
        out.append((r['at'], 'came back', 'came back in %s (%s): %s' % (
            r['version'], _before_text(r), first_sentence(r.get('what')))))
    for s in steps_of(b):
        out.append((str(s['when']), s['stage'], '%s: %s, %s; %s: %s' % (s['stage'], s['who'], s['where'], s['how'],
                                                                      first_sentence(s['why']))))
    m = DEFERRED_RE.match(str(b.get('deferred') or ''))
    if m:
        out.append((b['deferred'][:10], 'deferred', 'deferred by the maintainer: ' + first_sentence(b['deferred'][12:])))
    if b.get('state') == 'fixed' and b.get('fixed_date') and not closed_internally(b):
        out.append((b['fixed_date'], 'fixed', 'fixed in %s%s' % (b['fixed_in'], ' (%s)' % short(b['fix_commit'])
                                                                  if b.get('fix_commit') else '')))
    return sorted(out, key=lambda e: e[0])


SIGHTING_HEAD = '| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |'
SIGHTING_COLUMNS = ('at', 'version', 'kind', 'build', 'map', 'coordinates', 'clicked_on', 'who', 'note')
REOPENED_HEAD = '| n | When | Version | Window | Where | What |'


def sightings(b, by_id=None):
    """Each cycle of the entry, oldest first (REGISTER-REGRESSIONS-UNIFIED-72): filed, the first notice, each report
    (seen again), each closing (the closed history, then the Closed record) and each return (came back), as rows {at,
    version, kind, build, map, coordinates, clicked_on, who, note} of display text ('-' for what a row does not
    record)."""
    rows = []

    def row(at, version, kind, build=None, m=None, c=None, who=None, note=None, k=None):
        rows.append({'at': at if _known(at) else 'unknown', 'version': _known(version) or 'unknown', 'kind': kind,
                     'build': build or '-', 'map': map_text(m) if isinstance(m, dict) else '-',
                     'coordinates': coordinates_text(c) if isinstance(c, dict) else '-',
                     'clicked_on': (clicked_text(k, lines=False) or '-') if isinstance(k, dict) and k else '-',
                     'who': who or '-', 'note': first_sentence(note) if note else '-'})
    f = b.get('filed')
    if isinstance(f, dict):
        row(f.get('at'), f.get('version'), 'filed', who=role_text(f.get('by')))
    d, v = _known(b.get('found_date')), _known(b.get('found_in'))
    if d or v:
        build = b.get('build') if isinstance(b.get('build'), dict) else {}
        who = b.get('reported_by')
        row(d, v, 'noticed', build.get('name'), b.get('map'), b.get('coordinates'),
            REPORTER_SHOWN.get(who, who) if who and who != 'unknown' else None, k=b.get('clicked_on'))
    for r in b.get('reports') or []:
        if isinstance(r, dict):
            row(r.get('at'), r.get('version'), 'seen again', r.get('build'), r.get('map'), r.get('coordinates'),
                r.get('who'), r.get('note'), k=r.get('clicked_on'))
    closings = [c for c in b.get('closed_history') or [] if isinstance(c, dict)]
    if b.get('state') in ('fixed', 'closed') and _closed(b):
        closings.append(_closed(b))
    for c in closings:
        kind = 'fixed' if (c.get('why') or {}).get('kind') == 'fixed' else 'closed'
        row(c.get('at'), c.get('version'), kind, short(c['commit']) if c.get('commit') else None, who=role_text(
            c.get('by')), note='%s; %s' % (why_text(c.get('why'), by_id), dict(APPROVALS).get(c.get('approved'), '-')))
    for r in b.get('reopenings') or []:
        if isinstance(r, dict):
            row(r.get('at'), r.get('version'), 'came back', r.get('seen_in'), r.get('map'), r.get('coordinates'),
                role_text(r.get('by')), '%s. %s' % (window_text(r), r.get('what')), k=r.get('clicked_on'))
    return sorted(rows, key=lambda x: (x['at'] == 'unknown', _utc(x['at'])))


def reopened_rows(b):
    """The Reopened table: one row per reopening (n, when, version, window, where, what)."""
    out = []
    for r in b.get('reopenings') or []:
        if not isinstance(r, dict):
            continue
        where = [map_text(r['map'])] if isinstance(r.get('map'), dict) else []
        if isinstance(r.get('coordinates'), dict):
            where.append(coordinates_text(r['coordinates']))
        if isinstance(r.get('clicked_on'), dict) and r['clicked_on']:
            where.append('clicked on %s' % clicked_text(r['clicked_on'], lines=False))
        out.append('| %s | %s | %s | %s | %s | %s |' % (r['n'], reopening_when(r.get('at')), r.get('version'),
                                                        window_text(r), '; '.join(where) or 'not recorded',
                                                        first_sentence(r.get('what'))))
    return out


def timeline_block(b, by_id=None):
    """The page's generated timeline: the closure steps as a table, the sightings and the reopenings as tables, then
    every dated event as one line."""
    out = [TIMELINE_BEGIN, '', '## Timeline', '']
    steps = steps_of(b)
    if steps:
        out += ['Closure steps (how this bug was closed, [the schema](README.md#closure)):', '',
                '| Stage | Who | Where | When | How | Why |', '| --- | --- | --- | --- | --- | --- |']
        out += ['| %s |' % ' | '.join(str(s[k]) for k in STEP_KEYS) for s in steps]
        out.append('')
    if b.get('reports') or b.get('reopenings'):
        out += ['Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD '
                'showed it and what was clicked on):', '', SIGHTING_HEAD,
                '|' + ' --- |' * len(SIGHTING_COLUMNS)]
        out += ['| %s |' % ' | '.join(s[k] for k in SIGHTING_COLUMNS) for s in sightings(b, by_id)]
        out.append('')
    if b.get('reopenings'):
        out += ['Reopened, oldest first (each return, with its regression window: the cause lies between the closing\'s '
                'commit and the commit it was seen at):', '', REOPENED_HEAD, '| --- | --- | --- | --- | --- | --- |']
        out += reopened_rows(b)
        out.append('')
    evs = events(b)
    if evs:
        out += ['Dated events, oldest first, from the entry\'s own data (first noticed, reports, history, closure steps, '
                'returns, the fix, a deferral):', '']
        out += ['- %s: %s' % (at, text) for at, kind, text in evs]
    else:
        out.append('No dated event recorded.')
    return '\n'.join(out + ['', TIMELINE_END])


def state_cell(b):
    """The register's State cell: the state, and the closure stage reached when steps are recorded."""
    stage = closure_stage(b)
    if not stage:
        return b['state']
    if b['state'] == 'open' and closed_internally(b) and not confirmed(b):
        return 'open (shipped, awaiting confirmation)'
    return '%s (%s)' % (b['state'], stage)


def register_events(bugs):
    """Every dated event of the register, newest first: [(at, bug, kind, text)]."""
    out = [(at, b, kind, text) for b in bugs for at, kind, text in events(b)]
    return sorted(out, key=lambda e: (e[0][:10], e[0], e[1]['id']), reverse=True)


def events_section(bugs):
    """The tracker's "Dated events" list: every dated event of every entry but the first notice (the tables' Found in
    column), newest first, grouped by day, each line linking the entry's page. Since 16 November 2026 this is where the
    bug journal's entries live: the facts are on the entries (history, reports, closure steps), and the render lists
    them here."""
    evs = [e for e in register_events(bugs) if e[2] != 'reported']
    out = ['#### Dated events', '',
           'Every dated event of every bug, newest first, from the entries\' own data (reports, history lines, closure '
           'steps, returns, fixes, deferrals; the first notice is the Found in column above). Nothing here is written '
           'by hand: an event goes onto its entry (`tools/bug_register.py report`, `note`, `step`, `set`) and the render '
           'lists it. The hand-written bug journal ended with v0.0.62-dev1 (7 November 2026): its entries were merged '
           'into their bugs\' entries on 16 November 2026 and appear here.', '']
    day = None
    for at, b, kind, text in evs:
        if at[:10] != day:
            day = at[:10]
            out += ['', '##### %s' % human_date(day), '']
        out.append('- %s: %s' % (link(b), text))
    return out + ['']


def chim_changes(bugs, limit=10):
    """The newest LIMIT dated events of CHIM bugs: [(at, bug, kind, text)] (the CHIM tracker's "Latest changes";
    before 16 November 2026 these came from the hand-written journal's headings, journal_changes, and the journal is
    a pointer to the bug tracker since)."""
    return register_events([b for b in bugs if is_chim(b)])[:limit]


def short(commit):
    return commit[:7] if commit and commit != 'unknown' else commit


def build_rows(b):
    """Fact table rows for the build a bug was found in."""
    m = b.get('build')
    if not isinstance(m, dict):
        return []
    name = m['name']
    if name == BUILD_SOURCE:
        name = 'none: found in source (development branch, tests or gates), not in a playtest build'
    if m['chim_version'] is None:
        commit = 'source and engine %s' % short(m['source_commit']) if m['source_commit'] == m['engine_commit'] \
            else 'source %s, engine %s' % (short(m['source_commit']), short(m['engine_commit']))
        engine = 'none: legacy engine'
    else:
        commit = 'source %s, engine %s, CHIM world %s' % (short(m['source_commit']), short(m['engine_commit']),
                                                         short(m['world_commit']))
        engine = 'CHIM %s, engine %s, world format %s' % (m['chim_version'], short(m['engine_commit']),
                                                         m['chim_format'])
    rows = [('Playtest version', name), ('From commit', commit), ('CHIM engine version', engine)]
    if m.get('unknown_reason'):
        rows.append(('Unknown because', m['unknown_reason']))
    if m.get('note'):
        rows.append(('Build note', m['note']))
    return rows


def build_text(m):
    """One-line summary of the found-in build for tables; values not recorded are named once."""
    if not isinstance(m, dict):
        return '-'
    shown, missing = [], []
    items = (('CHIM', m['chim_version']), ('format', m['chim_format']), ('engine', short(m['engine_commit'])),
             ('source', short(m['source_commit'])), ('world', short(m['world_commit'])))
    if m['chim_version'] is None:
        shown.append('legacy engine')
        if m['source_commit'] == m['engine_commit']:
            items = (('commit', short(m['source_commit'])),)
        else:
            items = (('engine', short(m['engine_commit'])), ('source', short(m['source_commit'])))
    for label, v in items:
        if v == 'unknown':
            missing.append(label)
        else:
            shown.append('%s %s' % (label, v))
    if missing:
        shown.append('%s not recorded' % ', '.join(missing))
    return '%s: %s' % ('source' if m['name'] == BUILD_SOURCE else m['name'], ', '.join(shown))


def page_link(b):
    return '[%s](%s.md)' % (b['id'], b['id']) if b['report'] else '%s (no report page)' % b['id']


def family_members(bugs):
    """{family key: its entries sorted by id}, the lists the category sections show (sorted once per render, not once
    per page)."""
    out = {}
    for x in sorted(bugs, key=lambda x: x['id']):
        out.setdefault(x.get('family'), []).append(x)
    return out


def category_section(b, bugs, by_id, families, members=None):
    """The page's category block; MEMBERS (family_members of BUGS) when the caller has it."""
    fam = families[b['family']]
    if members is None:
        same = [x for x in sorted(bugs, key=lambda x: x['id']) if x.get('family') == b['family'] and x['id'] != b['id']]
    else:
        same = [x for x in members.get(b['family'], ()) if x['id'] != b['id']]
    out = [CAT_BEGIN, ''] + links_section(b, by_id) + [CAT_HEADING, '',
           'Family: %s (`%s`). %s See [families](README.md#families).' % (fam['title'], fam['key'], fam['rule']), '']
    if same:
        out += ['- %s: %s' % (page_link(x), x['title']) for x in same]
    else:
        out += ['No other bugs in this category yet.']
    related = [by_id[r] for r in b.get('related') or [] if r in by_id]
    if related:
        out += ['', 'Related bugs in other categories:', '']
        out += ['- %s: %s' % (page_link(x), x['title']) for x in related]
    return '\n'.join(out + ['', CAT_END])


def found_in_cell(b):
    """The register's "Found in" cell: the version, plus the named build when it says more."""
    v = b.get('found_in', '-')
    m = b.get('build')
    if isinstance(m, dict) and m['name'] not in (BUILD_SOURCE, 'unknown', v):
        return '%s (%s)' % (v, m['name'])
    return v


def journal_changes(bugs, text, limit=10):
    """The newest journal entries (the journal is newest first) that name a CHIM bug:
    [(heading, anchor, [ids])]."""
    import doc_toc
    ids = {b['id'] for b in bugs if is_chim(b)}
    lines = text.split('\n')
    heads = [(i, raw) for i, level, raw in doc_toc.headings(lines) if level == 2]
    slug = doc_toc.Slugger()
    anchors = {}
    for i, level, raw in doc_toc.headings(lines):
        anchors[i] = slug(raw)
    out = []
    for n, (i, raw) in enumerate(heads):
        if raw == doc_toc.TITLE:
            continue
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        named = re.findall(r'\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-\d{2,3}\b', '\n'.join(lines[i:end]))
        found = list(dict.fromkeys(x for x in named if x in ids))
        if found:
            out.append((raw, anchors[i], found))
            if len(out) == limit:
                break
    return out


CHIM_VERSION_PLANNED = '0.1.0'


def chim_version(path=None):
    """CHIM's own version from the CHIM_VERSION file; the planned first version until the file exists."""
    path = CHIM_VERSION_FILE if path is None else path
    if path.is_file():
        return path.read_text(encoding='utf-8').strip()
    return '%s (planned for the first CHIM release; no CHIM_VERSION file in this tree yet)' % CHIM_VERSION_PLANNED


def chim_tracker(bugs, journal_text, version, pages=None):
    """docs/bugs/CHIM_TRACKER.md, generated whole."""
    import doc_toc
    chim = [b for b in bugs if is_chim(b)]
    counts = {s: sum(1 for b in chim if b['state'] == s) for s in STATES}
    out = ['# CHIM Engine tracker', '', doc_toc.generated_line('docs/bugs/bugs.json'), '',
           '<!-- Generated whole by tools/bug_register.py render from docs/bugs/bugs.json; do not edit by hand. -->', '',
           'Every bug of the CHIM engine: its streaming and memory, world format, builder, stairs and collision '
           'on CHIM worlds, rendering and performance. Generated together with the [bug register](../BUGS.md) '
           'from [`bugs.json`](bugs.json); a test fails when this page is stale or a CHIM bug is missing. Which '
           'bugs appear here and how to add one: [CHIM bugs](README.md#chim-bugs). Design: '
           '[world streamer](../WORLD_STREAMER.md).', '',
           'CHIM version: %s. %d CHIM bugs: %d open, %d fixed, %d closed.' % (
               version, len(chim), counts['open'], counts['fixed'], counts['closed']), '',
           '| Part | Open | Fixed | Closed |', '| --- | --- | --- | --- |']
    for key, title in CHIM_PARTS:
        part = [b for b in chim if b['chim'] == key]
        out.append('| [%s](#%s) | %d | %d | %d |' % (title, doc_toc.slug(title),
                                                   *(sum(1 for b in part if b['state'] == s) for s in STATES)))
    pers = persisting_section(chim, in_bugs=True)
    if pers:
        out += [''] + pers[:-1]
    out += ['', '## Latest changes', '',
            'Newest first: the last 10 dated events of CHIM bugs, from their entries (reports, history, closure steps).', '']
    changes = chim_changes(bugs)
    out += ['- %s %s: %s' % (at[:10], '[%s](%s.md)' % (b['id'], b['id']) if b['report'] else '`%s`' % b['id'], text)
            for at, b, kind, text in changes] or ['No CHIM bug has a dated event yet.']
    for key, title in CHIM_PARTS:
        part = sorted((b for b in chim if b['chim'] == key), key=lambda b: (ORDER[b['state']], b['id']))
        out += ['', '## %s' % title, '']
        if not part:
            out.append('No bugs in this part yet.')
            continue
        out += ['| ID | Issue | State | Severity | First seen | Fixed in | Found in build | Status |',
                '| --- | --- | --- | --- | --- | --- | --- | --- |']
        for b in part:
            pics = bug_images(b, pages)
            cell = '[%s](%s.md)' % (b['id'], b['id']) if b['report'] else b['id']
            if pics:
                cell += ' ([%d %s](../images/%s))' % (len(pics), 'frame' if len(pics) == 1 else 'frames', pics[0])
            out.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
                cell, b['title'], b['state'], b.get('severity', '-'), first_noticed(b), b['fixed_in'] or '-',
                build_text(b.get('build')), tracker_status(b)))
    return '\n'.join(out) + '\n'


OPEN_STATUS_CELL = 500


def tracker_status(b):
    """The Status cell of the CHIM tracker: in full for an open bug; its first sentence for a fixed or closed one,
    whose full text stays on its report page and in the register (TRACKER-CHIM-PAGE-SIZE-48: the page reached 75 %
    of the 256 KiB release text limit at v0.0.48-rc1). An open bug's in full up to OPEN_STATUS_CELL characters,
    else cut at the last sentence end before it (TRACKER-CHIM-PAGE-SIZE-48 persisting at v0.0.52-dev1: the open
    builder bugs' long statuses took the page to 95 % of the limit and failed the gate)."""
    text = b['status']
    if b['state'] == 'open':
        if len(text) <= OPEN_STATUS_CELL:
            return text
        end = max(text.rfind('. ', 0, OPEN_STATUS_CELL), text.rfind('): ', 0, OPEN_STATUS_CELL))
        cut = end + 1 if end > OPEN_STATUS_CELL // 3 else OPEN_STATUS_CELL
        return text[:cut].rstrip() + ' (full text: the register)'
    m = re.search(r'\.\s', text)
    cut = min(m.start() + 1 if m else len(text), 300)
    return text if cut >= len(text.rstrip()) else text[:cut].rstrip() + ' (full text: its page)'


FACT_ROW = re.compile(r'^\|\s*(Reported by|First noticed)\s*\|')


def _strip_block(lines, begin, end):
    if begin in lines and end in lines:
        a, z = lines.index(begin), lines.index(end)
        return lines[:a] + lines[z + 1:], a
    return lines, None


def _hand_fact_table(lines):
    """A hand-written fact table directly under the title (the v0.0.32 release format): its line span."""
    i = 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines) or not lines[i].startswith('|'):
        return None
    j = i
    while j < len(lines) and lines[j].startswith('|'):
        j += 1
    if not any(FACT_ROW.match(x) for x in lines[i:j]):
        return None
    return i, j


def parse_fact_table(text):
    """Rows of the fact table (generated or hand-written) as {name: value}."""
    lines = text.split('\n')
    if FACTS_BEGIN in lines and FACTS_END in lines:
        span = lines[lines.index(FACTS_BEGIN):lines.index(FACTS_END)]
    else:
        hand = _hand_fact_table(lines)
        span = lines[hand[0]:hand[1]] if hand else []
    rows = {}
    for line in span:
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) >= 2 and cells[0] and not set(cells[0]) <= set('-: '):
            rows[cells[0]] = '|'.join(cells[1:]).strip()
    return rows


def with_contents_lists(pages):
    """PAGES {path: text} with each public page's contents list as tools/doc_toc.py write leaves it: a new bug in a
    family changes that family's pages, and their lists were left stale until doc_toc ran (REGISTER-ADD-NO-RELEASE-ROW-48,
    gates 4462 and 4477 of v0.0.55)."""
    import doc_toc
    public = set(doc_toc.public_docs())
    out = {}
    for path, text in pages.items():
        rel = path.relative_to(ROOT).as_posix()
        if rel in public and not doc_toc.excluded(rel):
            try:
                text = doc_toc.render(text)
            except ValueError:
                pass  # doc_toc check reports it with its reason
        out[path] = text
    return out


def rendered_page(text, b, bugs, by_id, families, rel=None, members=None):
    lines = text.rstrip('\n').split('\n')
    lines, _ = _strip_block(lines, FACTS_BEGIN, FACTS_END)
    lines, _ = _strip_block(lines, CAT_BEGIN, CAT_END)
    lines, _ = _strip_block(lines, PERS_BEGIN, PERS_END)
    lines, _ = _strip_block(lines, TIMELINE_BEGIN, TIMELINE_END)
    lines, _ = _strip_block(lines, ACCOUNT_BEGIN, ACCOUNT_END)
    hand = _hand_fact_table(lines)
    if hand:
        lines = lines[:hand[0]] + lines[hand[1]:]
    while lines and not lines[-1].strip():
        lines.pop()
    body = lines[1:]
    while body and not body[0].strip():
        body.pop(0)
    out = [lines[0]]
    if reported_often(b):
        out += ['', persisting_block(b)]
    timeline = ([timeline_block(b, by_id)]
                if steps_of(b) or b.get('history') or b.get('reports') or b.get('reopenings') else [])
    # an archived page shows the account its status row speaks of; not twice when the page holds it already
    status, account, shown = b.get('status') or '', [], False
    if unrecorded_check(b, rel):
        shown = holds(status, '\n'.join(timeline + body))
        if not shown and archivable(b, ARCHIVE_UP_TO):
            account = ['', ACCOUNT_BEGIN, ACCOUNT_LEAD, '', account_text(status), ACCOUNT_END]
            shown = True
    # every page carries the status rows (REGISTER-STATUS-SINCE-NOT-SHOWN-72); the facts with them from v0.0.30 on
    out += ['', facts_table(b, by_id, families, rel, shown)]
    # the timeline (closure steps and dated events) sits under the facts, before the hand-written report (16 November 2026)
    for block in timeline:
        out += ['', block]
    out += [''] + body if body else []
    out += account
    if b.get('family') in families:
        out += ['', category_section(b, bugs, by_id, families, members)]
    return '\n'.join(out) + '\n'


STATUS_CELL_DONE = 200   # characters of a fixed or closed bug's status in docs/BUGS.md's table


def status_cell(b, page=None):
    """The table's Status cell. 2026-10-31 (gate 5010: docs/BUGS.md at 95.06 % of its 1 MiB limit; archiving cannot
    shrink it, since the page lists every bug, archived ones too): an open bug keeps its whole status; a fixed or
    closed one shows its first STATUS_CELL_DONE characters, cut at a word. It points to the report page only when that
    page holds the whole status, and to the register data otherwise. PAGE: the report page's text (read from the file
    when None). The whole text stays in docs/bugs/bugs.json or its archive file."""
    text = b['status']
    if b['state'] == 'open' or len(text) <= STATUS_CELL_DONE:
        return text
    cut = text[:STATUS_CELL_DONE].rsplit(' ', 1)[0].rstrip(' ,;:(')
    if page is None and b.get('report'):
        page = read_page(REGISTER.parent / b['report'])
    return cut + (' ... (more on its page)' if page and holds(text, page) else ' ... (more in the register data)')


def _version_key(v):
    """Sort key of a version string: release numbers, then final > rc > dev, then the number ("" sorts first)."""
    return _version_key_of(str(v or ''))


@functools.lru_cache(maxsize=8192)
def _version_key_of(text):
    """_version_key of one text, kept: a render asks for the same few hundred versions over a million times."""
    m = re.match(r'^v?(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)(\d*))?$', text)
    if not m:
        return (-1,)
    kind = {'dev': 0, 'rc': 1}.get(m.group(4), 2) if m.group(4) else 2
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), kind, int(m.group(5) or 0))


def _found_key(b):
    d = b.get('found_date')
    return (d if d and d != 'unknown' else '', _version_key(b.get('found_in')))


# the register's tables by status group (status_group): the open entries split three ways, Open, Unknown (stale) and
# Unknown (judged); all three are open bugs (the stored state), counted as open by every check, never as closed
SECTIONS = (('open', 'Open', ('Open bugs seen or checked within the last %d releases, most recently noticed first.'
                              % STALE_RELEASES) if STALE_IS_UNKNOWN else
                             ('Open bugs, most recently noticed first. One nobody has seen or checked in the last %d '
                              'releases says so in its Last checked and Status reason.' % STALE_RELEASES),
             lambda b: (_found_key(b), b['id']), True),
            ('unknown-stale', 'Unknown (stale)', 'Open bugs nobody has seen or checked in the last %d releases, most '
                                                 'recently noticed first: still open, never counted as closed. Each '
                                                 'page names the last look; a sighting or a check makes it Open '
                                                 'again.' % STALE_RELEASES,
             lambda b: (_found_key(b), b['id']), True),
            ('unknown-judged', 'Unknown (judged)', 'Open bugs judged as not reproducible or lacking the information to '
                                                   'check them, most recently noticed first: still open, never counted '
                                                   'as closed. A newer sighting makes one Open again.',
             lambda b: (_found_key(b), b['id']), True),
            ('fixed', 'Fixed', 'Fixed bugs by the version that fixed them, newest first (fixed = shipped in that numbered '
                                'build and confirmed; the State column shows the closure stage reached when the steps are '
                                'recorded).',
             lambda b: (_version_key(b.get('fixed_in')), b['id']), True),
            ('closed', 'Closed', 'Closed without a fix: not a bug, a duplicate, superseded or outdated; the Status '
                                 'reason row of its page says which.',
             lambda b: b['id'], False))


def table(bugs, pages=None):
    """The tracker's tables: Open, Unknown (stale) and Unknown (judged) (the open bugs by status_group, 5 December
    2026), Fixed (by fixed_in, newest first), Closed (16 November 2026; before that one mixed list of every bug)."""
    out = persisting_section(bugs)
    out += ['### All bugs', '', 'Five tables: the open bugs in three (Open, Unknown (stale), Unknown (judged)), the fixed '
            'ones and the closed ones. Each row links the bug\'s report page.', '']
    # the Status and Last checked columns are the pages' first two rows (REGISTER-STATUS-SINCE-NOT-SHOWN-72); the
    # free-text status is the Notes column
    head = ['| ID | Issue | %s | %s | Severity | Found in | State | Fixed in | Maintainer accepted | Waiting on | Notes |'
            % (STATUS_LABEL, CHECKED_LABEL),
            '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    rel = releases(finals_only=True)
    group = {b['id']: status_group(b, rel) for b in bugs}
    for state, title, lead, key, newest_first in SECTIONS:
        rows = sorted((b for b in bugs if group[b['id']] == state), key=key, reverse=newest_first)
        if state == 'unknown-stale' and not STALE_IS_UNKNOWN:
            continue                    # a stale entry is shown Open under the other rule: no such table
        out += ['#### %s (%d)' % (title, len(rows)), '', lead, ''] + head
        for b in rows:
            waiting = b.get('waiting_on', '')[len(WAITING_PREFIX):] or ('deferred' if b.get('deferred') else '-')
            out.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                link(b), b['title'], status_text(b, rel), last_checked_text(b), b.get('severity', '-'),
                found_in_cell(b), state_cell(b), b['fixed_in'] or '-', b['owner_accepted'] or '-', waiting,
                status_cell(b, (pages or {}).get(REGISTER.parent / b['report']) if b['report'] else None)))
        out.append('')
    out += events_section(bugs)
    for tag in TAGS:
        tagged = [b for b in sorted(bugs, key=lambda b: (ORDER[b['state']], b['id'])) if tag in b.get('tags', [])]
        if tagged:
            out += ['', '### Tagged %s' % tag, '']
            out += ['- %s: %s (%s)' % (link(b), b['title'], b['state']) for b in tagged]
    return '\n'.join(out) + '\n'


def family_groups(bugs, families):
    out = ['', '### Bugs by family', '',
           'Every bug from v0.0.%d on belongs to one family (bugs with a shared cause or area); the families and '
           'their shared rules are in [bug tracking](bugs/README.md#families).' % FACTS_FROM_SERIES]
    for f in families:
        members = sorted((b for b in bugs if b.get('family') == f['key']), key=lambda b: (ORDER[b['state']], b['id']))
        if not members:
            continue
        out += ['', '#### %s (`%s`)' % (f['title'], f['key']), '']
        out += ['- %s: %s (%s, %s)' % (link(b), b['title'], b['state'], b.get('severity', 'severity unknown'))
                for b in members]
    return '\n'.join(out) + '\n'


def with_generated_line(text, line):
    """TEXT with LINE (doc_toc.generated_line) as the only generated line, right under its title (first line)."""
    import doc_toc
    lines = text.split('\n')
    kept = []
    for i, row in enumerate(lines):
        if doc_toc.GENERATED_LINE.fullmatch(row):
            continue
        if row == '' and i and doc_toc.GENERATED_LINE.fullmatch(lines[i - 1]):
            continue
        kept.append(row)
    body = kept[1:]
    while body and body[0] == '':
        body = body[1:]
    return '\n'.join(kept[:1] + ['', line, ''] + body)


def rendered(text, bugs, families=None, pages=None):
    families = load_families() if families is None else families
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit('docs/BUGS.md needs exactly one generated-register block')
    import doc_toc
    text = with_generated_line(text, doc_toc.generated_line('docs/bugs/bugs.json'))
    a = text.index(BEGIN) + len(BEGIN)
    b = text.index(END)
    summary = '\n\n%s\n\n' % counts_line(bugs)
    return text[:a] + summary + table(bugs, pages) + family_groups(bugs, families) + '\n' + text[b:]


def counts_line(bugs, rel=None):
    """'N bugs: X open (Open a, Unknown (stale) b, Unknown (judged) c), F fixed, C closed.': the open ones by status
    group, which add up to the open count (an Unknown entry is open, never closed)."""
    rel = rel or releases(finals_only=True)
    counts = {s: sum(1 for x in bugs if x['state'] == s) for s in STATES}
    groups = collections.Counter(status_group(x, rel) for x in bugs if x['state'] == 'open')
    return '%d bugs: %d open (Open %d, Unknown (stale) %d, Unknown (judged) %d), %d fixed, %d closed.' % (
        len(bugs), counts['open'], groups['open'], groups['unknown-stale'], groups['unknown-judged'], counts['fixed'],
        counts['closed'])


def families_table(bugs, families):
    out = ['| Family | Key | Bugs (open of total) | Shared cause or rule |', '| --- | --- | --- | --- |']
    for f in families:
        members = [b for b in bugs if b.get('family') == f['key']]
        anchor = re.sub(r'[^\w\- ]', '', ('%s (%s)' % (f['title'], f['key'])).lower()).replace(' ', '-')
        out.append('| [%s](../BUGS.md#%s) | `%s` | %d of %d | %s |' % (
            f['title'], anchor, f['key'], sum(1 for b in members if b['state'] == 'open'), len(members), f['rule']))
    return '\n'.join(out)


def rendered_readme(text, bugs, families):
    if text.count(FAM_BEGIN) != 1 or text.count(FAM_END) != 1:
        raise SystemExit('docs/bugs/README.md needs exactly one generated-families block')
    a = text.index(FAM_BEGIN) + len(FAM_BEGIN)
    b = text.index(FAM_END)
    return text[:a] + '\n\n' + families_table(bugs, families) + '\n\n' + text[b:]


def validate_families(families):
    errors = []
    keys = [f.get('key') for f in families]
    if len(set(keys)) != len(keys):
        errors.append('families.json: duplicate family key')
    for f in families:
        if set(f) != {'key', 'title', 'rule'} or not re.match(r'^[a-z0-9]+(-[a-z0-9]+)*$', f.get('key', '')) \
                or not _line_ok(f.get('title'), 80) or not _line_ok(f.get('rule'), 400):
            errors.append('families.json: %s needs key (lowercase-hyphenated), title and rule (one line, no |)'
                          % f.get('key'))
    return errors


def _page_input(path):
    """The text a generated file is rendered from (read_page); a missing file fails as read_text does."""
    text = read_page(path)
    return Path(path).read_text(encoding='utf-8') if text is None else text


def outputs(bugs, families, only=None, chim=True):
    """Every generated file as {path: new text}. ONLY (a set of entry ids, from affected()): the report pages of those
    entries alone, with BUGS.md and README.md (they list every entry) and the CHIM tracker when CHIM or when it is not
    there yet (a new register): for each of them the same text the whole render gives."""
    fam = {f['key']: f for f in families}
    by_id = {b['id']: b for b in bugs}
    members = family_members(bugs)
    out = {REGISTER: None,                              # filled last: its Status cells depend on the report pages
           README: rendered_readme(_page_input(README), bugs, families)}
    rel = releases(finals_only=True)
    for b in bugs:
        if b['report'] and in_scope(b, only):
            path = REGISTER.parent / b['report']
            out[path] = rendered_page(_page_input(path), b, bugs, by_id, fam, rel, members)
    if only is None or chim or read_page(CHIM_TRACKER) is None:
        out[CHIM_TRACKER] = chim_tracker(bugs, '', chim_version())
    out[REGISTER] = rendered(_page_input(REGISTER), bugs, families, out)
    return out


def entry_text(b):
    """An entry as one canonical JSON text (sorted keys): what a write's touched entries are found by."""
    return json.dumps(b, sort_keys=True, ensure_ascii=False)


def entry_texts(bugs):
    """{id: entry_text} of every entry."""
    return {b['id']: entry_text(b) for b in bugs if isinstance(b, dict) and isinstance(b.get('id'), str)}


def touched_ids(before, after):
    """The ids of the entries a command added, changed or removed: BEFORE and AFTER are entry_texts of the register as
    read and as it will be saved."""
    return {i for i, t in after.items() if before.get(i) != t} | (set(before) - set(after))


# What another entry's page shows of an entry. Its family's pages list it, by its link (id, report) and title, in their
# category block (category_section); a page whose own data names it (related, links, duplicate_of, a closing's "of")
# shows its link, its title and, in "Possibly related", its state and fixed version (links_section, facts_table,
# _id_ref).
FAMILY_SHOWN = ('id', 'title', 'report', 'family')
NAMED_SHOWN = ('id', 'title', 'report', 'state', 'fixed_in')


def _shown(b, fields):
    return None if b is None else tuple(b.get(k) for k in fields)


def affected(bugs, touched, before, texts=None):
    """The ids of the entries whose report pages a write that changed the TOUCHED entries can alter: the touched
    entries; for each touched entry whose FAMILY_SHOWN fields changed, every entry of its old and new family; for each
    whose NAMED_SHOWN fields changed, every entry whose data names its id (related, links, duplicate_of, a closing's
    "of", a text that names it). A page reads other entries only through its own data and its family (rendered_page:
    facts_table, timeline_block, category_section). BEFORE and TEXTS are the entry_texts as read and as saved (TEXTS
    made here when not given)."""
    by_id = {b['id']: b for b in bugs}
    out = set(touched)
    for t in sorted(touched):
        old = json.loads(before[t]) if t in before else None
        new = by_id.get(t)
        if _shown(old, FAMILY_SHOWN) != _shown(new, FAMILY_SHOWN):
            fams = {x.get('family') for x in (old, new) if x is not None and x.get('family')}
            out |= {b['id'] for b in bugs if b.get('family') in fams}
        if _shown(old, NAMED_SHOWN) != _shown(new, NAMED_SHOWN):
            if texts is None:
                texts = entry_texts(bugs)
            out |= {b['id'] for b in bugs if b['id'] != t and t in texts.get(b['id'], '')}
    return out


def touches_chim(bugs, touched, before=None):
    """True when a touched entry is, or was (BEFORE: entry_texts as read), a CHIM bug: the CHIM tracker lists it."""
    by_id = {b['id']: b for b in bugs}
    for t in touched:
        if t in by_id and is_chim(by_id[t]):
            return True
        if before is not None and t in before and is_chim(json.loads(before[t])):
            return True
    return False


def symmetric(bugs):
    """Make related links two-way, sorted, and drop links inside one family."""
    by_id = {b['id']: b for b in bugs}
    for b in bugs:
        for r in list(b.get('related') or []):
            if r in by_id and 'related' in by_id[r] and b['id'] not in by_id[r]['related']:
                by_id[r]['related'].append(b['id'])
    for b in bugs:
        if isinstance(b.get('related'), list):
            b['related'] = sorted({r for r in b['related'] if r in by_id and r != b['id']
                                   and not (b.get('family') and by_id[r].get('family') == b.get('family'))})


REPORTER_WORDS = (('owner', 'owner'), ('maintainer', 'owner'), ('harry', 'owner'), ('playtest', 'owner'), ('review', 'review'),
                  ('hosted ci', 'ci'), ('unit test', 'test'), ('test suite', 'test'), ('build', 'build'),
                  ('audit', 'audit'), ('census', 'audit'), ('a/b', 'audit'), ('measure', 'audit'))
DATE_TEXT_RE = re.compile(r'\b(\d{1,2}) (%s) (\d{4})\b' % '|'.join(MONTHS))
VERSION_TEXT_RE = re.compile(r'\bv\d+\.\d+\.\d+(?:-[a-z]+\d*)?\b')


def facts_from_table(rows, b, ids):
    """Facts read from a hand-written fact table (free text, the v0.0.32 release format).

    Only values that map cleanly onto the schema are returned; the rest stay with the register."""
    out = {}
    text = {k: v for k, v in rows.items() if v}
    rep = text.get('Reported by', '').lower()
    if 'gate' in rep or 'validator' in rep:
        name = re.sub(r'[^a-z0-9]+', '-', rep.split('gate')[0].split('validator')[0]).strip('-')
        old = b.get('reported_by', '')
        out['reported_by'] = old if old.startswith('gate:') else 'gate:%s' % (name or 'unnamed')
    else:
        for word, who in REPORTER_WORDS:
            if word in rep:
                out['reported_by'] = who
                break
    noticed = text.get('First noticed', '')
    m = DATE_TEXT_RE.search(noticed)
    if m:
        out['found_date'] = '%s-%02d-%02d' % (m.group(3), MONTHS.index(m.group(2)) + 1, int(m.group(1)))
    m = VERSION_TEXT_RE.search(noticed)
    if m:
        out['found_in'] = m.group(0)
    if text.get('Where'):
        where = text['Where'].replace('|', '/').strip()
        out['where'] = where if len(where) <= 100 else where[:97].rsplit(' ', 1)[0] + '...'
    word = text.get('Reproduction', '').split(' ')[0].strip('.,;:').lower()
    if word in REPRODUCTION:
        out['reproduction'] = word
    dup = text.get('Duplicate of', '')
    m = re.search(r'duplicate of ([A-Z][A-Z0-9-]+)', dup, re.I) or re.match(r'\[?([A-Z][A-Z0-9-]+-\d{2,3})\b', dup)
    if m and m.group(1) in ids and m.group(1) != b['id']:
        out['duplicate_of'] = m.group(1)
    elif dup.lower().startswith(('no', '-')):
        out['duplicate_of'] = None
    versions = VERSION_TEXT_RE.findall(text.get('Persists in', ''))
    if text.get('Persists in', '').lower().startswith('unknown') and b['state'] != 'fixed':
        out['persists_in'] = 'unknown'
    elif versions and b['state'] != 'fixed':
        first = out.get('found_in', b.get('found_in'))
        seq = ([first] if first and first != 'unknown' and first not in versions else []) + versions
        out['persists_in'] = list(dict.fromkeys(seq))
    sev = text.get('Severity', '')
    word = re.split(r'[\s:(]', sev, maxsplit=1)[0].lower()
    if word in SEVERITIES:
        out['severity'] = word
        m = re.search(r'\((.+)\)', sev) or re.search(r':\s*(.+)$', sev)
        if m:
            reason = m.group(1).strip().rstrip('.')
            reason = (reason[0].upper() + reason[1:] + '.').replace('|', '/')
            if len(reason) <= 160:
                out['severity_reason'] = reason
    linked = set(re.findall(r'\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-\d{2,3}\b', ' '.join(text.values())))
    out['related'] = sorted(x for x in linked if x in ids and x != b['id'] and x != out.get('duplicate_of'))
    return out


def backfill(bugs, records, overwrite=False, pages=False):
    """Merge fact records into bugs; returns the number of values written.

    With pages, a hand-written fact table on a report page (no generated markers) is read as well
    and wins over the records: it is newer, human-written input. render then replaces it."""
    by_id = {b['id']: b for b in bugs}
    written = 0
    records = list(records)
    if pages:
        for b in bugs:
            page = REGISTER.parent / (b['report'] or '')
            if not b['report'] or not page.is_file():
                continue
            text = page.read_text(encoding='utf-8')
            if FACTS_BEGIN in text or not _hand_fact_table(text.split('\n')):
                continue
            base = next((r for r in records if r.get('id') == b['id']), {})
            rec = facts_from_table(parse_fact_table(text), dict(base, **b), set(by_id))
            # the records file fills what the hand table does not say; the hand table wins where it does
            records = [r for r in records if r.get('id') != b['id']] + [dict(base, **rec, id=b['id'])]
            for k in rec:
                if k != 'related':
                    b.pop(k, None)
    for rec in records:
        b = by_id.get(rec.get('id'))
        if b is None:
            continue
        for k in FACTS:
            if k not in rec:
                continue
            if k == 'related':
                merged = sorted(set(b.get('related') or []) | {r for r in rec[k] if r in by_id})
                if merged != b.get('related'):
                    b['related'] = merged
                    written += 1
            elif overwrite or k not in b:
                b[k] = rec[k]
                written += 1
    # Every bug that carries facts carries all of them; missing ones start as unknown/empty.
    for b in bugs:
        if has_facts(b):
            for k, v in (('duplicate_of', None), ('related', []), ('reproduction', 'unknown'),
                         ('found_date', 'unknown'), ('found_in', 'unknown'), ('reported_by', 'unknown')):
                b.setdefault(k, v)
            if b['state'] == 'fixed':
                b['persists_in'] = 'fixed in %s' % b['fixed_in']
    symmetric(bugs)
    return written


# BACKFILL-SINCE (REGISTER-STATUS-SINCE-NOT-SHOWN-72, 5 December 2026): the Filed record of every entry, the Closed
# record of every fixed and closed one and the reopenings of every entry that came back, from the entry's own data and
# the register's git history, never by hand and never guessed:
#   filed   who: the role of its reported_by (the maintainer, the developer, a build check; a review, an audit or an
#           unknown reporter names none: not-recorded); when and the version: the first register snapshot that holds it
#           (a date: the time is not recorded), unknown when it is in the oldest snapshot read already.
#   closed  when and the version: the first snapshot from which on, to the newest, it is in its state, else its last
#           confirmed closure step (a fixed entry), else unknown; who: not-recorded (no data names who set the state);
#           approved: yes when the maintainer accepted the fix (owner_accepted) or confirmed it, else not-recorded; the
#           explanation: fixed, a duplicate of its duplicate_of, else not-recorded; the commit of the fix.
#   reopenings  the old regressions list, one reopening each (its closing as a closed-history record with the version
#           the fix was in), and the returns of entries closed internally from their history lines.
# An existing record is never overwritten, so a second run changes nothing.
def _steady_since(snapshots, bug_id, want):
    """(date, version) of the first snapshot from which on to the newest the entry is WANT (state, fixed_in); None
    when the newest does not show it so; 'before' when every snapshot shows it so (before the history read)."""
    first = None
    for i in range(len(snapshots) - 1, -1, -1):
        got = snapshots[i][2].get(bug_id)
        if got is None or got[0] != want[0] or (want[1] is not None and got[1] != want[1]):
            break
        first = i
    if first is None:
        return None
    if first == 0:
        return 'before'
    return snapshots[first][0], snapshots[first][1]


def _first_seen(snapshots, bug_id):
    """(date, version) of the first snapshot that holds the entry; 'before' when the oldest holds it; None when none."""
    for i, (day, version, entries) in enumerate(snapshots):
        if bug_id in entries:
            return 'before' if i == 0 else (day, version)
    return None


def filer_role(reported_by):
    r = str(reported_by or '')
    return 'build-check' if r.startswith('gate:') else REPORTER_ROLE.get(r, NOT_RECORDED)


_BEFORE_RE = re.compile(r'^Before the regression: (fixed in source|shipped), (v\d+\.\d+\.\d+(?:-[a-z]+\d*)?)')
_CAME_BACK_RE = re.compile(r'^Came back in (v\d+\.\d+\.\d+(?:-[a-z]+\d*)?) after its fix')


def _fix_before(b, at):
    """(version, commit) of the last fix step that the history keeps from before AT ("Before the regression: ...")."""
    best = (None, None)
    for h in b.get('history') or []:
        m = _BEFORE_RE.match(str(h.get('note')))
        if m and _utc(str(h.get('at')))[:10] <= _utc(str(at))[:10]:
            c = COMMIT_IN_RE.search(h['note'][m.end():m.end() + 60])
            best = (m.group(2), c.group(1) if c else None)
    return best


def backfill_since(bugs, snapshots, version_dates=None):
    """Fill the Filed and Closed records and turn the regressions lists into reopenings (see above). SNAPSHOTS: the
    register's history, oldest first, [(date, version, {id: (state, fixed_in)})]. Returns {id: {field: value}} of what
    was written. VERSION_DATES is not used for a record (a release date is not the date of a change)."""
    changed = {}

    def put(b, **kv):
        for k, v in kv.items():
            if b.get(k) != v:
                b[k] = v
                changed.setdefault(b['id'], {})[k] = v

    for b in bugs:
        if 'filed' not in b:
            seen = _first_seen(snapshots, b['id'])
            rec = {'by': filer_role(b.get('reported_by')), 'at': SINCE_UNKNOWN, 'version': SINCE_UNKNOWN}
            if seen not in (None, 'before'):
                rec.update(at=seen[0], version=seen[1], source='register history')
            elif rec['by'] != NOT_RECORDED:
                rec['source'] = 'report facts'
            put(b, filed=rec)
        if 'regressions' in b and 'reopenings' not in b:
            hist = list(b.get('closed_history') or [])
            rs = []
            for r in b['regressions']:
                cv, cc = _fix_before(b, r.get('at'))
                cv = r.get('fixed_in') or cv
                hist.append({'n': len(hist) + 1, 'by': NOT_RECORDED, 'at': SINCE_UNKNOWN, 'version': cv or SINCE_UNKNOWN,
                             'approved': NOT_RECORDED,
                             'why': {'kind': 'fixed' if r.get('was') == 'fixed' else NOT_RECORDED},
                             'source': 'regressions list'})
                if cc:
                    hist[-1]['commit'] = cc
                e = {'n': len(rs) + 1, 'at': utc_at(r['at']), 'version': r['version'], 'by': NOT_RECORDED,
                     'seen_in': 'not recorded', 'was': r.get('was') if r.get('was') in REOPEN_WAS else 'closed',
                     'closing': len(hist),
                     'window': {'closed_version': cv or SINCE_UNKNOWN, 'closed_commit': cc or SINCE_UNKNOWN,
                                'seen_version': r['version'], 'seen_commit': SINCE_UNKNOWN},
                     'what': ' '.join(str(r.get('note') or 'Came back in %s.' % r['version']).split()),
                     'source': 'regressions list'}
                if r.get('by'):
                    e['cause'] = ' '.join(str(r['by']).split())
                rs.append(e)
            b.pop('regressions')
            changed.setdefault(b['id'], {})['regressions'] = 'moved into reopenings'
            put(b, closed_history=hist, reopenings=rs)
        if 'reopenings' not in b:
            backs = [h for h in b.get('history') or [] if _CAME_BACK_RE.match(str(h.get('note')))]
            if backs:
                rs = []
                for h in backs:
                    v = _CAME_BACK_RE.match(h['note']).group(1)
                    cv, cc = _fix_before(b, h['at'])
                    rs.append({'n': len(rs) + 1, 'at': utc_at(h['at']), 'version': v, 'by': NOT_RECORDED,
                               'seen_in': 'not recorded', 'was': 'closed internally', 'closing': None,
                               'window': {'closed_version': cv or SINCE_UNKNOWN, 'closed_commit': cc or SINCE_UNKNOWN,
                                          'seen_version': v, 'seen_commit': SINCE_UNKNOWN},
                               'what': ' '.join(h['note'].split()), 'source': 'history line'})
                put(b, reopenings=rs)
        if b.get('state') in ('fixed', 'closed') and 'closed' not in b:
            st = b['state']
            rec = {'by': NOT_RECORDED, 'at': SINCE_UNKNOWN, 'version': SINCE_UNKNOWN, 'approved': NOT_RECORDED}
            hist = _steady_since(snapshots, b['id'], (st, b.get('fixed_in') if st == 'fixed' else None))
            checks = [s for s in steps_of(b) if s.get('stage') in CONFIRMED_STAGES]
            if hist not in (None, 'before'):
                rec.update(at=hist[0], version=hist[1], source='register history')
            elif hist is None and st == 'fixed' and checks:
                rec.update(at=str(checks[-1]['when'])[:10],
                           version=_where_version(checks[-1]['where']) or SINCE_UNKNOWN, source='closure step')
            if b.get('owner_accepted') or any(s['stage'] == 'confirmed by the maintainer' for s in checks):
                rec['approved'] = 'yes'
            dup = b.get('duplicate_of')
            rec['why'] = ({'kind': 'fixed'} if st == 'fixed' else {'kind': 'duplicate', 'of': dup} if dup
                          else {'kind': NOT_RECORDED})
            if st == 'fixed' and fix_commit_of(b):
                rec['commit'] = fix_commit_of(b)
            put(b, closed=rec)
    return changed


def git_snapshots(git, log=None):
    """The register's history from git, oldest first: [(date, version, {id: (state, fixed_in)})], one per first-parent
    commit that changed docs/bugs/bugs.json or an archive file. GIT is the command prefix as a list (["git", "-C",
    ROOT], or the container's awgit.sh with the worktree); every object is read with one `cat-file --batch`."""
    import subprocess
    paths = ['docs/bugs/bugs.json', 'docs/bugs/archive']
    out = subprocess.run(git + ['log', '--first-parent', '--format=%H %cs', '--'] + paths, check=True,
                         stdout=subprocess.PIPE).stdout.decode('utf-8')
    commits = [line.split() for line in out.splitlines() if line.strip()][::-1]
    snaps = []
    for n, (sha, day) in enumerate(commits, 1):
        tree = subprocess.run(git + ['ls-tree', '-r', '--name-only', sha, '--', 'VERSION'] + paths, check=True,
                              stdout=subprocess.PIPE).stdout.decode('utf-8').split()
        names = [t for t in tree if t == 'VERSION' or t == paths[0] or (t.startswith(paths[1] + '/')
                                                                         and t.endswith('.json'))]
        batch = subprocess.run(git + ['cat-file', '--batch'], check=True, stdout=subprocess.PIPE,
                               input=''.join('%s:%s\n' % (sha, t) for t in names).encode('utf-8')).stdout
        version, entries, pos = None, {}, 0
        for name in names:
            header_end = batch.index(b'\n', pos)
            size = int(batch[pos:header_end].split()[2])
            body = batch[header_end + 1:header_end + 1 + size]
            pos = header_end + 1 + size + 1
            if name == 'VERSION':
                version = 'v' + body.decode('utf-8').strip().lstrip('v')
                continue
            try:
                data = json.loads(body.decode('utf-8'))
            except ValueError:
                continue
            for x in data.get('bugs', []) if isinstance(data, dict) else data:
                if isinstance(x, dict) and x.get('id'):
                    entries[x['id']] = (x.get('state'), x.get('fixed_in'))
        snaps.append((day, version or 'unknown', entries))
        if log and (n % 25 == 0 or n == len(commits)):
            log('backfill-since: read %d of %d register snapshots' % (n, len(commits)))
    return snaps


def backfill_since_report(bugs, by_id, changed, guards, snaps, rel=None):
    """What backfill-since wrote, and the counts: the Filed and Closed records by who and by where their date came from,
    the approvals and explanations, the reopenings, the status reason kinds by state and the open entries shown
    Unknown."""
    import collections
    rel = rel or releases(finals_only=True)
    print('backfill-since: %d register snapshots read (%s)' % (
        len(snaps), '%s %s to %s %s' % (snaps[0][0], snaps[0][1], snaps[-1][0], snaps[-1][1]) if snaps else 'none'))
    for i in sorted(changed):
        print('  %s: %s' % (i, '; '.join('%s=%s' % (k, json.dumps(v, ensure_ascii=False))
                                         for k, v in sorted(changed[i].items()))))
    print('backfill-since: %d entries got a Filed or Closed record or reopenings' % len(changed))
    for i in guards:
        print('  %s: guard=%s' % (i, json.dumps(by_id[i].get('guard'), ensure_ascii=False) if i in by_id else 'removed'))
    print('backfill-since: %d regression guards written or removed' % len(guards))

    def count(title, values):
        c = collections.Counter(values)
        print('%s: %s' % (title, ', '.join('%s %d' % x for x in c.most_common()) or 'none'))
    filed = [b['filed'] for b in bugs if isinstance(b.get('filed'), dict)]
    closed = [b['closed'] for b in bugs if isinstance(b.get('closed'), dict)]

    def when(r):
        return ('date and time' if _timed(r.get('at')) else 'date, time not recorded' if _known(r.get('at'))
                else 'not recorded')
    count('filed by (%d)' % len(filed), (r['by'] for r in filed))
    count('filed when', (when(r) for r in filed))
    count('filed source', (r.get('source', 'written at the change' if _known(r.get('at')) else 'none')
                           for r in filed))
    count('closed by (%d)' % len(closed), (r['by'] for r in closed))
    count('closed when', (when(r) for r in closed))
    count('closed source', (r.get('source', 'written at the change' if _known(r.get('at')) else 'none')
                            for r in closed))
    count('closed approved', (r['approved'] for r in closed))
    count('closed explanation', ((r.get('why') or {}).get('kind') for r in closed))
    rs = [r for b in bugs for r in b.get('reopenings') or [] if isinstance(r, dict)]
    count('reopenings (%d, of %d entries)' % (len(rs), sum(1 for b in bugs if b.get('reopenings'))),
          (r['was'] for r in rs))
    count('reopening windows', ('both commits' if _known(r['window']['closed_commit']) and
                                _known(r['window']['seen_commit']) else 'closing commit only'
                                if _known(r['window']['closed_commit']) else 'versions only'
                                if _known(r['window']['closed_version']) else 'not recorded' for r in rs))
    kinds = collections.Counter((b['state'], reason_kind(b, rel)) for b in bugs)
    for st in STATES:
        row = sorted(((k, n) for (s, k), n in kinds.items() if s == st), key=lambda x: -x[1])
        print('status reason kinds, %s (%d): %s' % (st, sum(n for _, n in row), ', '.join('%s %d' % x for x in row)))
    shown = collections.Counter(status_since(b, rel)[0] for b in bugs)
    words = ('Open',) + tuple(UNKNOWN_WORDS.values()) + ('Fixed', 'Closed')
    unknown = sum(shown[w] for w in UNKNOWN_WORDS.values())
    print('status shown: %s; open entries shown Unknown: %d of %d (stale %d, judged %d)' % (
        ', '.join('%s %d' % (w, shown[w]) for w in words), unknown, sum(1 for b in bugs if b['state'] == 'open'),
        shown[UNKNOWN_WORDS['stale']], unknown - shown[UNKNOWN_WORDS['stale']]))
    print(counts_line(bugs, rel))


def regressions_list(bugs):
    """Every entry that came back (REGISTER-REGRESSIONS-UNIFIED-72): [{id, title, state, page, reopenings: [{n, at,
    version, was, window, window_text, what}], guard (or None)}], the open ones first."""
    out = []
    for b in bugs:
        rs = [r for r in b.get('reopenings') or [] if isinstance(r, dict)]
        if not rs:
            continue
        out.append({'id': b['id'], 'title': b['title'], 'state': b['state'], 'page': b.get('report'),
                    'reopenings': [{'n': r.get('n'), 'at': r.get('at'), 'version': r.get('version'), 'was': r.get('was'),
                                    'window': r.get('window'), 'window_text': window_text(r), 'what': r.get('what')}
                                   for r in rs],
                    'guard': b['guard'] if isinstance(b.get('guard'), dict) and b['guard'] else None})
    return sorted(out, key=lambda x: (x['state'] != 'open', x['id']))


def regressions_text(rows):
    lines = []
    for x in rows:
        g = x['guard']
        guard = '; '.join('%s %s' % (k, ', '.join(v)) for k, v in sorted(g.items())) if g else 'no guard'
        n = len(x['reopenings'])
        lines.append('%s (%s, came back %d time%s; guard: %s): %s' % (x['id'], x['state'], n, '' if n == 1 else 's',
                                                                       guard, x['title']))
        for r in x['reopenings']:
            lines.append('  %s. %s, %s: %s' % (r['n'], r['at'], r['version'], r['window_text']))
    lines.append('%d entries came back, %d reopenings, %d entries without a guard' % (
        len(rows), sum(len(x['reopenings']) for x in rows), sum(1 for x in rows if not x['guard'])))
    return lines


def git_register_at(git, rev):
    """The register at the git revision REV (bugs.json and the archive files) as one list of entries."""
    import subprocess
    paths = ['docs/bugs/bugs.json', 'docs/bugs/archive']
    tree = subprocess.run(git + ['ls-tree', '-r', '--name-only', rev, '--'] + paths, check=True,
                          stdout=subprocess.PIPE).stdout.decode('utf-8').split()
    out = []
    for name in tree:
        if name != paths[0] and not (name.startswith(paths[1] + '/') and name.endswith('.json')):
            continue
        body = subprocess.run(git + ['show', '%s:%s' % (rev, name)], check=True, stdout=subprocess.PIPE).stdout
        data = json.loads(body.decode('utf-8'))
        out += [x for x in (data.get('bugs', []) if isinstance(data, dict) else data) if isinstance(x, dict)]
    return out


def git_tag_dates(git):
    """{tag: YYYY-MM-DD} of the version tags (vX.Y.Z...), the date of the tag or its commit."""
    import subprocess
    out = subprocess.run(git + ['for-each-ref', '--format=%(refname:short) %(creatordate:short)', 'refs/tags'],
                         check=True, stdout=subprocess.PIPE).stdout.decode('utf-8')
    return {t: d for t, d in (line.split()[:2] for line in out.splitlines() if len(line.split()) >= 2)
            if VERSION_RE.match(t) and _date_ok(d)}


def _order(b):
    """Keys in schema order: the register fields, the facts, then the optional tags, chim and build."""
    out = {k: b[k] for k in list(FIELDS) + list(FACTS) + list(OPTIONAL) if k in b}
    if isinstance(out.get('build'), dict):
        out['build'] = {k: out['build'][k] for k in BUILD_KEYS if k in out['build']}
    return out


def _find(d, keys):
    """The first value under any of keys in a receipt, top level first, then nested objects."""
    if not isinstance(d, dict):
        return None
    for k in keys:
        if d.get(k) not in (None, ''):
            return d[k]
    for v in d.values():
        got = _find(v, keys)
        if got not in (None, ''):
            return got
    return None


def _build_name(receipt, manifest):
    pre = receipt.get('chim_preview') if isinstance(receipt.get('chim_preview'), dict) else {}
    for name in (receipt.get('build_name'), pre.get('name'), (manifest or {}).get('package')):
        if isinstance(name, str) and name.strip():
            name = re.sub(r'\s*\(.*\)\s*$', '', name.strip())
            name = re.sub(r'^AmiWind\s+', '', name)
            if name:
                return name
    version = receipt.get('version') or (manifest or {}).get('version')
    if not version:
        return 'unknown'
    version = version if str(version).startswith('v') else 'v%s' % version
    return 'MiniWind %s' % version if receipt.get('miniwind') else version


def build_from_receipt(receipt, manifest=None):
    """The found-in-build record from a build receipt (build.json) and its PLAYTEST-MANIFEST.json.

    Only versions and commits are taken; paths and hashes of private files never enter bugs.json."""
    source = _find(receipt, ('source_commit',))
    pre = receipt.get('chim_preview') if isinstance(receipt.get('chim_preview'), dict) else {}
    engine = _find(pre, ('commit',)) if isinstance(pre.get('engine'), dict) else None
    engine = engine or _find(receipt, ('engine_commit',)) or source
    version = (_find(pre, ('chim_version',)) or _find(receipt, ('chim_version',))
               or _find(manifest or {}, ('chim_version',)))
    fmt = _find(pre, ('chim_world_format', 'world_format')) or _find(receipt, ('chim_world_format', 'chim_format',
                                                                              'world_format'))
    chim = version is not None or fmt is not None or receipt.get('builder') == 'chim'
    world = _find(receipt, ('world_commit',))
    if world is None and chim and not pre:
        world = source  # the repository builder wrote the CHIM world in the same run
    m = {'name': _build_name(receipt, manifest), 'source_commit': source or 'unknown',
         'engine_commit': engine or 'unknown',
         'world_commit': (world or 'unknown') if chim else None,
         'chim_version': (version or 'unknown') if chim else None,
         'chim_format': (fmt or 'unknown') if chim else None}
    missing = [k for k, v in m.items() if v == 'unknown']
    if missing:
        m['unknown_reason'] = 'the build receipt does not record %s' % ', '.join(k.replace('_', ' ') for k in missing)
    return m


def read_receipt(path):
    path = Path(path)
    receipt = json.loads(path.read_text(encoding='utf-8'))
    man = path.parent / 'PLAYTEST-MANIFEST.json'
    manifest = json.loads(man.read_text(encoding='utf-8')) if man.is_file() and man != path else None
    return build_from_receipt(receipt, manifest)


def place_args(x, map_help, clear):
    """The place options of a command (REGISTER-COORDINATES-ROW-72): --map, --coordinates and --clicked-on, JSON; CLEAR:
    "none" clears one (set)."""
    tail = ' ("none" clears it)' if clear else ''
    x.add_argument('--map', help='JSON {"id", "type", "game", "file"}: %s%s' % (map_help, tail))
    x.add_argument('--coordinates', help='JSON {"source", "global_xyz", "local_xyz", "heading", "pitch", "cell", "region", '
                                         '"aim"}: what the debug HUD showed (local_xyz, heading, pitch, region: %s)%s'
                                         % (OPTIONAL_PLACE, tail))
    x.add_argument('--clicked-on', help='JSON {"record", "name", "ref", "entity", "model", "position", "lines"}: what '
                                        'was left-clicked in dbg hud on mode (%s)%s' % (OPTIONAL_PLACE, tail))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    for name in ('render', 'check'):
        sub.add_parser(name).add_argument(
            '--touched', nargs='+', metavar='ID',
            help='only these entries: their pages, the pages that show them, BUGS.md, README.md and the CHIM tracker '
                 'for a CHIM entry; %s validates them and the rules between entries a write can break (the intake '
                 'after one write; without it the whole register, as the gates run it)' % name)
    rp = sub.add_parser('report', help='add a report line: the bug was found or reported again')
    rp.add_argument('id'); rp.add_argument('--version', required=True)
    rp.add_argument('--at', required=True, help='YYYY-MM-DD HH:MM +ZZZZ (host clock), or a date alone')
    rp.add_argument('--note')
    # a sighting says where and by whom (REGISTER-REGRESSIONS-UNIFIED-72): the build, the map and the HUD's numbers
    rp.add_argument('--build', help='the build it was seen in (its name)')
    rp.add_argument('--who', choices=SIGHTING_WHO)
    place_args(rp, 'the map the engine loaded', clear=False)
    ck = sub.add_parser('checked', help='record the newest look at the fault (the Last checked row): in play, a test, a '
                                        'build or a report, and whether the fault was seen')
    ck.add_argument('id'); ck.add_argument('--at', required=True, help='YYYY-MM-DD HH:MM +ZZZZ, or a date alone')
    ck.add_argument('--version', required=True); ck.add_argument('--how', required=True, choices=CHECK_HOWS)
    ck.add_argument('--seen', required=True, choices=('yes', 'no'), help='was the fault seen at this check')
    ck.add_argument('--note')
    ht = sub.add_parser('hunted', help='copy the stale review\'s marks from docs/bugs/stalemate.json onto the entries '
                                       '(the Stalemate-hunted row; append-only, one record per review run)')
    ht.add_argument('--from', dest='source', default=str(ROOT / 'docs' / 'bugs' / 'stalemate.json'),
                    help='the stale review\'s public file (default docs/bugs/stalemate.json)')
    ht.add_argument('--only', nargs='+', default=[], help='these entries only')
    rg = sub.add_parser('regressions', help='every entry that came back: each reopening with its regression window, '
                                            'and the entry\'s regression guard (or no guard)')
    rg.add_argument('--json', action='store_true', help='print JSON instead of text')
    ao = sub.add_parser('append-only', help='refuse a reopening or closed-history record of the register at REF that '
                                            'was changed or removed here')
    ao.add_argument('--base', required=True, help='the git revision to compare with (the merge base)')
    ao.add_argument('--git', help='the git command prefix, one string (default "git -C <checkout>")')
    bs = sub.add_parser('backfill-since', help='fill the Filed record of every entry and the Closed record of every '
                                               'fixed and closed one from its own data and the register\'s git history, '
                                               'turn the regressions lists into reopenings, and write every regression '
                                               'guard from the look book and the REGRESSION markers; prints what it '
                                               'changed and the counts')
    bs.add_argument('--git', help='the git command prefix, one string (default "git -C <checkout>"; a wrapper that '
                                  'sets the git folder of a linked worktree works too)')
    bs.add_argument('--no-history', action='store_true', help='do not read the register\'s git history')
    st = sub.add_parser('step', help='add a closure step: how the bug was fixed, shipped or confirmed (docs/bugs/README.md '
                                     '"Closure")')
    st.add_argument('id'); st.add_argument('--stage', required=True, choices=STAGES,
                                           help='"confirmed in play" is refused while a claim of tests/macros/claims.json '
                                                'that names the entry is at proof level 0')
    st.add_argument('--who', required=True, help='a role, never a name: a gated commit, the opening journey, an end-of-'
                                                 'quest session, a release build, the maintainer, a tester, a test module')
    st.add_argument('--where', required=True, help='the version first, then the commit or build: "v0.0.66-dev2 (505a6332)"')
    st.add_argument('--when', required=True, help='YYYY-MM-DD (or with HH:MM +ZZZZ)')
    st.add_argument('--how', required=True, help='the check: a test module, a journey step, a session file, a build log')
    st.add_argument('--why', required=True, help='what the check shows')
    nt = sub.add_parser('note', help='add a dated history line (a cause found, a decision, a fact that is neither a '
                                     'sighting nor a closure step)')
    nt.add_argument('id'); nt.add_argument('--at', required=True, help='YYYY-MM-DD (or with HH:MM +ZZZZ)')
    nt.add_argument('--note', required=True); nt.add_argument('--version')
    bf = sub.add_parser('backfill'); bf.add_argument('file'); bf.add_argument('--overwrite', action='store_true')
    bf.add_argument('--pages', action='store_true', help='also read hand-written fact tables on report pages')

    def facts_args(x, required):
        x.add_argument('--reported-by', required=required)
        x.add_argument('--found-date')
        x.add_argument('--where', required=required)
        x.add_argument('--reproduction', choices=REPRODUCTION)
        x.add_argument('--severity', choices=SEVERITIES, required=required)
        x.add_argument('--severity-reason', required=required)
        x.add_argument('--family', required=required)
        x.add_argument('--related', nargs='+', default=[])
        x.add_argument('--chim', choices=CHIM_PART_KEYS, help='mark as a CHIM bug of this part')
        x.add_argument('--from-build', help='fill the found-in-build record from a build receipt (build.json)')
        x.add_argument('--build-name')
        for opt in ('--source-commit', '--engine-commit', '--world-commit', '--chim-version', '--chim-format'):
            x.add_argument(opt)
        x.add_argument('--unknown-reason')
        x.add_argument('--build-note')
        x.add_argument('--platform', help='platform or emulator it was seen on, e.g. "FS-UAE 3.1.66, JIT, A1200 '
                                          '68040 preset"; "unknown" or "not in game" with --platform-reason')
        x.add_argument('--platform-reason')
        x.add_argument('--waiting-on', help='the system the fix needs: "%s<system>" ("none" clears it)'
                                            % WAITING_PREFIX)
        x.add_argument('--deferred', help='the maintainer\'s written deferral: "YYYY-MM-DD: reason" ("none" clears it)')
        x.add_argument('--feature', help='the row of docs/complete-game.json it belongs to (a feature, a part or an '
                                         'outside part; tools/complete_game.py areas); required for an entry filed '
                                         'on or after %s ("none" clears it)' % FEATURE_REQUIRED_FROM)
    fe = sub.add_parser('feature', help='link entries to their rows of docs/complete-game.json in one write')
    fe.add_argument('--from', dest='from_file', required=True, type=Path,
                    help='a JSON object {"ID": "KEY", ...}; an unknown ID or a key that names no row refuses the whole '
                         'file, nothing written')
    a = sub.add_parser('add'); a.add_argument('id'); a.add_argument('--title', required=True)
    a.add_argument('--found', required=True); a.add_argument('--status')
    a.add_argument('--not-duplicate', action='store_true',
                   help='add although an open bug has nearly the same title (looked up and different)')
    a.add_argument('--not-regression', action='store_true',
                   help='add although a fixed or closed bug has nearly the same title (looked up: it is not that '
                        'bug coming back; a bug that came back is reopened: bug_register.py reopen)')
    ro = sub.add_parser('reopen', help='a fixed or closed bug came back: reopen it as a regression (never register '
                                       'it again under a new ID)')
    ro.add_argument('id'); ro.add_argument('--version', required=True, help='the version it came back in')
    ro.add_argument('--at', required=True, help='YYYY-MM-DD HH:MM +ZZZZ (host clock), or a date alone')
    ro.add_argument('--by', help='the change that brought it back (a commit or bug ID), when known')
    ro.add_argument('--note')
    ro.add_argument('--role', required=True, choices=ROLE_KEYS, help='who reopens it (a role, never a name)')
    ro.add_argument('--seen-in', help='the build it was seen in (its name), or the commit')
    ro.add_argument('--commit', help='the commit it was seen at: the end of the regression window')
    ro.add_argument('--what', help='one line: what was seen (default the note)')
    place_args(ro, 'the map it was seen on', clear=False)
    a.add_argument('--role', choices=ROLE_KEYS, help='who files it (a role; default the role of --reported-by)')
    a.add_argument('--filed-in', help='the version it is filed in (default --found)')
    place_args(a, 'the map it was noticed on', clear=False)
    a.add_argument('--tag', action='append', choices=TAGS, default=[])
    facts_args(a, True)
    pp = sub.add_parser('persisting', help='open bugs seen in %d releases or more, and why each is not fixed yet'
                                           % LONG_PERSISTING)
    pp.add_argument('--todo', type=Path, help='the release TODO list: a bug named there counts as scheduled')
    pp.add_argument('--fail', action='store_true', help='exit 1 when one has no reason of record')
    s = sub.add_parser('set'); s.add_argument('id'); s.add_argument('--state', choices=STATES)
    s.add_argument('--fixed-in'); s.add_argument('--status'); s.add_argument('--owner-accepted')
    s.add_argument('--fix-commit', help='git commit id of the fix (fixed bugs only)')
    s.add_argument('--fixed-date', help='local date of the fix, YYYY-MM-DD (fixed bugs only)')
    s.add_argument('--todo', help='the planning item that carried the fix (fixed bugs only)')
    s.add_argument('--tag', action='append', choices=TAGS, default=[])
    s.add_argument('--found-in'); s.add_argument('--duplicate-of'); s.add_argument('--persists-in', nargs='+')
    # THE CLOSED RECORD (REGISTER-STATUS-SINCE-NOT-SHOWN-72): --state fixed or closed writes it, the UTC time of now, the
    # version (--closed-in, else the checkout's VERSION), who (--role), the maintainer's approval (--approved), the
    # explanation (fixed; a closed one --reason, a duplicate with --duplicate-of; --reason-note one line), the commit and
    # the gate. A closing is never typed afterwards: a reopen moves it into the closed history.
    s.add_argument('--role', choices=ROLE_KEYS, help='who sets it fixed or closed (a role, never a name)')
    s.add_argument('--approved', choices=APPROVAL_KEYS, help='did the maintainer approve the closing')
    s.add_argument('--closed-in', help='the version it is fixed or closed in (default the checkout\'s VERSION)')
    s.add_argument('--commit', help='the commit of the fix or the closing (default fix_commit)')
    s.add_argument('--gate', type=int, help='the gate that passed it')
    s.add_argument('--reason', choices=tuple(k for k in CLOSE_KIND_KEYS if k not in ('fixed', NOT_RECORDED))
                   + JUDGED_KINDS + ('none',),
                   help='the explanation of a closing, or the judgement of an open bug ("none" clears a judgement)')
    s.add_argument('--reason-of', help='the original of a duplicate, or what superseded it')
    s.add_argument('--reason-note', help='one line beside the explanation or the judgement')
    s.add_argument('--reason-at', help='when an open bug was judged (YYYY-MM-DD[ HH:MM +ZZZZ])')
    s.add_argument('--reason-version', help='the version an open bug was judged in')
    place_args(s, 'the map it was noticed on', clear=True)
    facts_args(s, False)
    ln = sub.add_parser('link', help='link two entries both ways: a probable variant of the same fault, or possibly '
                                     'related (also inside one family)')
    ln.add_argument('id'); ln.add_argument('other')
    ln.add_argument('--kind', required=True, choices=LINK_KIND_KEYS)
    ln.add_argument('--why', required=True, help='one line: why the two are linked (shown on both pages)')
    for x in (a, s, rp, ro, st, nt, ln, ck):          # WRITES_INCREMENTAL
        x.add_argument('--all', action='store_true',
                       help='validate and render the whole register (default: the entries this write changes, the '
                            'pages that show them, BUGS.md, README.md and the CHIM tracker for a CHIM entry)')
    lk = sub.add_parser('lock', help='hold the register lock across several commands, or say who holds it')
    mode = lk.add_mutually_exclusive_group(required=True)
    mode.add_argument('--hold', action='store_true', help='take the lock, print "LOCKED <token>", hold it until '
                                                          'standard input closes (or a line "release")')
    mode.add_argument('--status', action='store_true', help='say whether the lock is free or who holds it (no wait)')
    lk.add_argument('--max-seconds', type=float, default=LOCK_HOLD_MAX_S,
                    help='--hold lets go after this long at the latest (default %d)' % LOCK_HOLD_MAX_S)
    args = p.parse_args(argv)
    if args.cmd == 'lock':
        return lock_command(args)
    if args.cmd in ('persisting', 'regressions', 'append-only'):
        return run_command(args)            # read only
    command =' '.join([args.cmd] + ([args.id] if getattr(args, 'id', None) else []))
    try:
        with RegisterLock(command=command) as lock:
            if lock.unavailable and args.cmd != 'check':
                print('bug_register: warning: no register lock here (%s): running without it' % lock.unavailable,
                      file=sys.stderr)
            for attempt in range(1, CAS_TRIES + 1):
                try:
                    return run_command(args)
                except RegisterChanged as exc:
                    # what that writer changed was never rendered or checked: the next try is over the whole register
                    # (a write as with --all, a render or check without --touched), as every command was before
                    if args.cmd in WRITES_INCREMENTAL:
                        args.all = True
                    if args.cmd in ('render', 'check'):
                        args.touched = None
                    print('bug_register: %s (a writer that does not take the register lock); %s' % (
                        exc, 'reading the register again and applying %s again over the whole register (try %d of %d)'
                        % (args.cmd, attempt + 1, CAS_TRIES) if attempt < CAS_TRIES else 'giving up'),
                          file=sys.stderr)
            print('bug_register: REFUSED: the register kept changing under %s; it was not written from an old copy. '
                  'Find the writer that does not take the lock, then run the command again.' % args.cmd,
                  file=sys.stderr)
            return 3
    except RegisterBusy as exc:
        print('bug_register: REFUSED: %s' % exc, file=sys.stderr)
        return 3


def lock_command(args):
    """`lock --status`: free, or who holds it (no wait). `lock --hold`: take the lock (waiting for it like any command),
    print "LOCKED <token>" and hold it until standard input closes, a line "release" arrives or --max-seconds pass;
    clear the note and let go, print "RELEASED". A command run with the token in BUG_REGISTER_LOCK_TOKEN while this
    holds the lock runs under it."""
    path = lock_path()
    if args.status:
        try:
            with RegisterLock(command='lock --status', wait=0, caller_token=False) as lock:
                print('the register lock is free%s' % (' (it cannot be made here: %s)' % lock.unavailable
                                                       if lock.unavailable else ''))
        except RegisterBusy:
            print('the register lock is held: %s' % describe_holder(lock_note(path)))
        return 0
    token = secrets.token_hex(8)
    try:
        with RegisterLock(command='lock --hold', token=token, caller_token=False) as lock:
            if lock.unavailable:
                print('REFUSED: the register lock cannot be made here (%s)' % lock.unavailable, flush=True)
                return 3
            print('LOCKED %s' % token, flush=True)
            done = threading.Event()

            def read():
                try:
                    for line in sys.stdin:
                        if line.strip() == 'release':
                            break
                except (OSError, ValueError):
                    pass
                done.set()
            threading.Thread(target=read, daemon=True).start()
            if not done.wait(args.max_seconds):
                print('bug_register: lock --hold: %d s passed; letting the lock go' % args.max_seconds,
                      file=sys.stderr)
        print('RELEASED', flush=True)
        return 0
    except RegisterBusy as exc:
        print('REFUSED: %s' % exc, flush=True)
        return 3


def run_command(args):
    """One command of main() on a fresh read of the register (main holds the lock and applies it again when the
    register changed under it: RegisterChanged). Each page is read once in it (read_page)."""
    global _PAGE_TEXT
    _PAGE_TEXT = {}
    try:
        return _run_command(args)
    finally:
        _PAGE_TEXT = None


def _run_command(args):
    bugs = load()
    expect = dict(_READ)
    families = load_families()
    by_id = {b['id']: b for b in bugs}
    if args.cmd == 'regressions':
        rows = regressions_list(bugs)
        if args.json:
            print(json.dumps(rows, indent=1, ensure_ascii=False))
        else:
            for line in regressions_text(rows):
                print(line)
        return 0
    if args.cmd == 'append-only':
        import shlex
        git = shlex.split(args.git) if args.git else ['git', '-C', str(ROOT)]
        problems = append_only_problems(git_register_at(git, args.base), bugs)
        for p in problems:
            print('REFUSED: ' + p)
        print('append-only against %s: %d problem%s' % (args.base, len(problems), '' if len(problems) == 1 else 's'))
        return 1 if problems else 0
    if args.cmd == 'persisting':
        # PERSISTING MUST MEAN SCHEDULED (the maintainer, 24 October 2026): BUILD-ENGINE-SOURCE-KEY-BROAD-36 was seen
        # in five releases and never repaired. Read only.
        todo = args.todo.read_text(encoding='utf-8') if args.todo else None
        vfile = ROOT / 'VERSION'
        version = vfile.read_text(encoding='utf-8').strip() if vfile.is_file() else None
        rows = long_persisting(bugs, todo, version)
        for b, reason in rows:
            expired = deferral_expired(b, version) if reason is None else None
            print('%-44s %-8s %s releases (%s)%s: %s' % (
                b['id'], b.get('severity') or '-', len(releases_of(b)), ', '.join(releases_of(b)),
                ', REGRESSION: came back %s' % came_back(b) if b.get('reopenings') else '',
                reason or 'NOT SCHEDULED' + (' (deferral to %s expired: re-triage)' % expired if expired else '')))
        missing = [b['id'] for b, reason in rows if reason is None]
        print('%d open bugs seen in %d releases or more or come back, %d without a reason of record%s' % (
            len(rows), LONG_PERSISTING, len(missing), '' if todo is not None else ' (no --todo given)'),
            file=sys.stderr)
        return 1 if args.fail and missing else 0
    # ONE WRITE, ITS OWN PAGES: a write remembers every entry as read, to find the ones it changes (touched_ids);
    # render --touched and check --touched name theirs
    as_read = entry_texts(bugs) if args.cmd in WRITES_INCREMENTAL and not getattr(args, 'all', False) else None
    named = set(getattr(args, 'touched', None) or ()) if args.cmd in ('render', 'check') else set()
    if named - set(by_id):
        raise SystemExit('--touched: unknown IDs: ' + ' '.join(sorted(named - set(by_id))))

    def apply_facts(b):
        for opt, key in (('reported_by', 'reported_by'), ('found_date', 'found_date'), ('where', 'where'),
                         ('reproduction', 'reproduction'), ('severity', 'severity'),
                         ('severity_reason', 'severity_reason'), ('family', 'family'),
                         ('found_in', 'found_in'), ('duplicate_of', 'duplicate_of')):
            v = getattr(args, opt, None)
            if v is not None:
                b[key] = v
        if getattr(args, 'persists_in', None):
            b['persists_in'] = args.persists_in
        if args.related:
            unknown = [r for r in args.related if r not in by_id]
            if unknown:
                raise SystemExit('unknown related IDs: ' + ' '.join(unknown))
            b['related'] = sorted(set(b.get('related') or []) | set(args.related))
            for r in args.related:
                if 'related' in by_id[r] or has_facts(by_id[r]):
                    by_id[r]['related'] = sorted(set(by_id[r].get('related') or []) | {b['id']})
        if args.chim:
            b['chim'] = args.chim
        if args.platform is not None:
            b['platform'] = args.platform
            if args.platform not in PLATFORM_UNKNOWN:
                b.pop('platform_reason', None)
        if args.platform_reason is not None:
            b['platform_reason'] = args.platform_reason
        for opt in ('waiting_on', 'deferred', 'feature'):
            value = getattr(args, opt, None)
            if value == 'none':
                b.pop(opt, None)
            elif value is not None:
                b[opt] = value
        apply_build(b)

    def apply_build(b):
        m = dict(b.get('build') or {})
        if args.from_build:
            m = read_receipt(args.from_build)
        for opt, key in (('build_name', 'name'), ('source_commit', 'source_commit'),
                         ('engine_commit', 'engine_commit'), ('world_commit', 'world_commit'),
                         ('chim_version', 'chim_version'), ('chim_format', 'chim_format'),
                         ('unknown_reason', 'unknown_reason'), ('build_note', 'note')):
            v = getattr(args, opt, None)
            if v is not None:
                m[key] = None if v == 'none' and key in ('world_commit', 'chim_version', 'chim_format') else v
        if not m:
            return
        if m.get('name') == BUILD_SOURCE and 'engine_commit' not in m and 'source_commit' in m:
            m['engine_commit'] = m['source_commit']
        for key in ('world_commit', 'chim_version', 'chim_format'):
            m.setdefault(key, None)
        if args.unknown_reason is None and m.get('unknown_reason') and \
                not any(m.get(k) == 'unknown' for k in BUILD_KEYS[:6]):
            del m['unknown_reason']
        b['build'] = m

    def place_arg(opt):
        """The JSON of --map, --coordinates or --clicked-on, 'none', or None when not given."""
        text = getattr(args, opt, None)
        if text is None or text == 'none':
            return text
        try:
            return json.loads(text)
        except ValueError as exc:
            raise SystemExit('--%s: not JSON (%s)' % (opt.replace('_', '-'), exc))

    def given_place():
        """The place blocks given on the command line (map, coordinates, clicked_on), 'none' ones left out."""
        return {k: v for k, v in ((k, place_arg(k)) for k, _ in PLACE_CHECKS) if v not in (None, 'none')}

    def apply_place(b):
        for opt, _ in PLACE_CHECKS:
            v = place_arg(opt)
            if v == 'none':
                b.pop(opt, None)
            elif v is not None:
                b[opt] = v

    def apply_since(b, old):
        """The status records of a set: the judgement of an open entry; on a change to fixed or closed the Closed record
        (the UTC time of now, the version, the role, the approval, the explanation, the commit and the gate)."""
        if b['state'] == 'open':
            given = {k: getattr(args, o) for o, k in (('reason_note', 'note'), ('reason_at', 'at'),
                                                        ('reason_version', 'version')) if getattr(args, o, None)}
            if args.reason == 'none':
                b.pop('status_reason', None)
            elif args.reason in JUDGED_KINDS or (given and b.get('status_reason')):
                sr = dict(b.get('status_reason') or {})
                if args.reason and args.reason != sr.get('kind'):
                    sr = {'kind': args.reason}
                sr.update(given)
                b['status_reason'] = sr
            elif args.reason:
                raise SystemExit('--reason %s is the explanation of a closing: with --state closed' % args.reason)
            elif args.role or args.approved:
                raise SystemExit('--role and --approved belong to a closing: with --state fixed or closed')
            return
        if old == b['state'] and 'closed' in b:
            if args.role or args.approved or args.reason or args.closed_in or args.gate:
                raise SystemExit('%s is %s already: its Closed record is never typed again (a reopen keeps it in the '
                                 'closed history)' % (b['id'], b['state']))
            return
        if old in ('fixed', 'closed') and old != b['state']:
            raise SystemExit('%s is %s: a change to %s goes through a reopen (bug_register.py reopen), which keeps its '
                             'Closed record' % (b['id'], old, b['state']))
        if not args.role or not args.approved:
            raise SystemExit('--state %s writes the Closed record: name who closes it (--role %s) and whether the '
                             'maintainer approved it (--approved %s)' % (b['state'], '|'.join(ROLE_KEYS),
                                                                        '|'.join(APPROVAL_KEYS)))
        if b['state'] == 'fixed':
            if args.reason:
                raise SystemExit('--reason names the explanation of a closed entry; a fixed one\'s is "fixed"')
            why = {'kind': 'fixed'}
        else:
            kind = args.reason or ('duplicate' if b.get('duplicate_of') else None)
            if kind is None:
                raise SystemExit('--state closed: name the explanation, --reason %s' % '|'.join(
                    k for k in CLOSE_KIND_KEYS if k not in ('fixed', NOT_RECORDED)))
            why = {'kind': kind}
            of = args.reason_of or (b.get('duplicate_of') if kind == 'duplicate' else None)
            if of:
                why['of'] = of
        if args.reason_note:
            why['note'] = ' '.join(args.reason_note.split())
        try:
            closed_record(b, args.role, args.approved, args.closed_in, why, commit=args.commit, gate=args.gate)
        except ValueError as exc:
            raise SystemExit(str(exc))

    if args.cmd == 'add':
        if args.id in by_id:
            raise SystemExit('ID exists: ' + args.id)
        # look it up first (BUILD-CHIM-KEY-ENGINE-SOURCES-49 was BUILD-ENGINE-SOURCE-KEY-BROAD-36 registered again)
        near = closest(bugs, args.title)
        if near:
            print('closest open bugs (a problem seen again is a report on its entry, bug_register.py report):')
            for score, other in near:
                print('  %.2f %-44s %s' % (score, other['id'], other['title']))
        same = [other['id'] for score, other in near if score >= SAME_TITLE]
        if same and not args.not_duplicate:
            raise SystemExit('refused: nearly the same title as open %s; add a report there, or pass --not-duplicate '
                             'after reading it' % ', '.join(same))
        before = closest(bugs, args.title, states=('fixed', 'closed'))
        if before:
            print('closest fixed or closed bugs (one that came back is a regression, bug_register.py reopen):')
            for score, other in before:
                print('  %.2f %-44s %s%s: %s' % (score, other['id'], other['state'],
                                                 ' in %s' % other['fixed_in'] if other.get('fixed_in') else '',
                                                 other['title']))
        gone = [(score, other) for score, other in before if score >= SAME_TITLE]
        if gone and not args.not_regression:
            raise SystemExit('refused: nearly the same title as %s, which was fixed or closed: if it came back it is '
                             'a regression: bug_register.py reopen ID --version V --at TIME; or pass '
                             '--not-regression after reading it' % ', '.join(o['id'] for _, o in gone))
        page = 'bugs/%s.md' % args.id
        b = {'id': args.id, 'title': args.title, 'state': 'open', 'fixed_in': None, 'owner_accepted': None,
             'status': args.status or 'Reported in %s; cause unknown.' % args.found,
             'report': page if (REGISTER.parent / page).is_file() else None,
             'reported_by': args.reported_by, 'found_date': args.found_date or datetime.date.today().isoformat(),
             'found_in': args.found, 'where': args.where, 'reproduction': args.reproduction or 'unknown',
             'duplicate_of': None, 'persists_in': [args.found], 'severity': args.severity,
             'severity_reason': args.severity_reason, 'family': args.family, 'related': []}
        # THE FILED RECORD, written here and never typed (REGISTER-STATUS-SINCE-NOT-SHOWN-72): the role, now in UTC, the
        # version it is filed in
        role = args.role or filer_role(args.reported_by)
        if role == NOT_RECORDED:
            raise SystemExit('add: name who files it, --role %s (reported_by %s names no role)' % (
                '|'.join(ROLE_KEYS), args.reported_by))
        b['filed'] = {'by': role, 'at': now_utc(), 'version': args.filed_in or args.found}
        bugs.append(b)
        by_id[b['id']] = b
        apply_facts(b)
        apply_place(b)          # the place read off the HUD (REGISTER-COORDINATES-ROW-72), when given
        if args.tag:
            b['tags'] = sorted(set(args.tag))
    elif args.cmd == 'set':
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        old = b['state']
        if args.state:
            b['state'] = args.state
            if args.state != 'fixed':
                b['fixed_in'] = None
                for k in ('fix_commit', 'fixed_date', 'todo'):
                    b.pop(k, None)
            if args.state != 'open':
                b.pop('waiting_on', None)
                b.pop('deferred', None)
        if args.fixed_in:
            b['fixed_in'] = args.fixed_in
        for k, v in (('fix_commit', args.fix_commit), ('fixed_date', args.fixed_date), ('todo', args.todo)):
            if v:
                b[k] = v
        if args.status:
            b['status'] = args.status
        if args.owner_accepted:
            # 'none' clears it: a bug reported again after its acceptance is open again
            b['owner_accepted'] = None if args.owner_accepted == 'none' else args.owner_accepted
        if args.tag:
            b['tags'] = sorted(set(b.get('tags', [])) | set(args.tag))
        apply_facts(b)
        apply_place(b)
        apply_since(b, old)
        if b['state'] == 'fixed' and has_facts(b):
            b['persists_in'] = 'fixed in %s' % b['fixed_in']
        page = 'bugs/%s.md' % b['id']
        if (REGISTER.parent / page).is_file():
            b['report'] = page
    elif args.cmd == 'report':
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        entry = {'version': args.version, 'at': args.at}
        if args.note:
            entry['note'] = args.note
        for opt in ('build', 'who'):
            if getattr(args, opt, None):
                entry[opt] = getattr(args, opt)
        entry.update(given_place())
        if entry in (b.get('reports') or []):
            raise SystemExit('report already recorded')
        b['reports'] = sorted((b.get('reports') or []) + [entry], key=lambda r: r['at'])
    elif args.cmd == 'checked':
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        look = {'at': args.at, 'version': args.version, 'how': args.how, 'seen': args.seen == 'yes'}
        if args.note:
            look['note'] = args.note
        before = b.get('last_checked') if isinstance(b.get('last_checked'), dict) else None
        if before and _utc(before.get('at')) > _utc(args.at):
            raise SystemExit('%s was last checked later (%s): last_checked keeps the newest look' % (
                b['id'], before.get('at')))
        b['last_checked'] = look
    elif args.cmd == 'hunted':
        print(copy_hunts(bugs, by_id, json.loads(Path(args.source).read_text(encoding='utf-8')), set(args.only)))
    elif args.cmd == 'backfill-since':
        import shlex
        git = shlex.split(args.git) if args.git else ['git', '-C', str(ROOT)]
        snaps = [] if args.no_history else git_snapshots(git, log=lambda m: print(m, file=sys.stderr))
        changed = backfill_since(bugs, snaps)
        guards = sync_guards(bugs) if (ROOT / 'tests' / 'lookbook' / 'pages.json').is_file() else []
        backfill_since_report(bugs, by_id, changed, guards, snaps)
    elif args.cmd in ('step', 'note'):
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        try:
            if args.cmd == 'step':
                note = None
                if args.stage == PROOF_STAGE:
                    refusal, note = play_proof(b['id'])
                    if refusal:
                        raise SystemExit(refusal)
                add_step(b, args.stage, args.who, args.where, args.when, args.how, args.why)
                print('%s: %s step recorded; closure stage now %s%s' % (
                    b['id'], args.stage, closure_stage(b),
                    '' if b['state'] == 'fixed' or not (closed_internally(b) and confirmed(b)) else
                    ' (shipped and confirmed: set it fixed with set %s --state fixed --fixed-in V)' % b['id']))
                if note:
                    print(note)
            else:
                add_history(b, args.at, args.note, args.version)
        except ValueError as exc:
            raise SystemExit(str(exc))
    elif args.cmd == 'reopen':
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        place = given_place()
        try:
            entry = reopen(b, args.version, args.at, args.by, args.note, role=args.role, seen_in=args.seen_in,
                           commit=args.commit, what=args.what, place=place)
        except ValueError as exc:
            raise SystemExit(str(exc))
        print('REGRESSION: %s came back in %s (%s), now open, severity %s; reopening %d: %s' % (
            b['id'], entry['version'], _before_text(entry), b.get('severity') or 'unknown', entry['n'],
            window_text(entry)))
    elif args.cmd == 'link':
        try:
            link_entries(by_id, args.id, args.other, args.kind, args.why)
        except ValueError as exc:
            raise SystemExit(str(exc))
        print('linked %s and %s both ways: %s' % (args.id, args.other, dict(LINK_KINDS)[args.kind].lower()))
    elif args.cmd == 'backfill':
        records = json.loads(Path(args.file).read_text(encoding='utf-8'))
        print('backfill: %d values written' % backfill(bugs, records, args.overwrite, args.pages))
    elif args.cmd == 'feature':
        try:
            plan = json.loads(args.from_file.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise SystemExit('feature --from %s: cannot be read (%s); nothing written' % (args.from_file, exc))
        try:
            print(link_features(by_id, plan))
        except ValueError as exc:
            raise SystemExit(str(exc))
    if args.cmd in ('add', 'render'):
        marked = mark_chim(bugs)
        for x in marked:
            print('marked %s as a CHIM bug, part %s (correct with: set %s --chim PART)'
                  % (x, by_id[x]['chim'], x))
        if marked and args.cmd == 'render':
            # the marking is kept even when validation then fails
            expect = save([_order(b) for b in bugs], expect=expect)
            if named:
                named |= set(marked)        # a page that now shows its CHIM part
    bugs[:] = [_order(b) for b in bugs]
    # the scope: None for the whole register, else the ids of the entries this command changed or names
    as_saved = None
    if as_read is not None:
        as_saved = entry_texts(bugs)
        scope = touched_ids(as_read, as_saved)
    else:
        scope = named or None
    errors = validate_families(families) + validate(bugs, families, only=scope) + image_problems(bugs, only=scope)
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    if args.cmd == 'check':
        missing = page_problems(bugs, only=scope) + orphan_pages(bugs) + [
            '%s: not in tools/release-files.json' % p for p in unshipped_pages(bugs, only=scope)]
        missing += link_problems(bugs, only=scope)
        if missing:
            print('every register entry has its report page, made by the tool, every page and link has its entry, and '
                  'every page is linked in docs/BUGS.md and listed in tools/release-files.json; %d problems:'
                  % len(missing), file=sys.stderr)
            print('\n'.join(missing), file=sys.stderr)
            return 1
        # the regression guards, both ways (REGISTER-REGRESSIONS-UNIFIED-72): the whole check only. They read every
        # REGRESSION marker in the code (70 s on the register worktree's shared folder) and only backfill-since writes a
        # guard; the one write that can make them differ is an add of an id a marker or look book page already names,
        # which the next whole check (every gate) refuses (tests/test_bug_register_incremental.py)
        guards = guard_problems(bugs) if scope is None and (ROOT / 'tests' / 'lookbook' / 'pages.json').is_file() \
            else []
        if guards:
            print('the regression guards of the register and the look book pages and REGRESSION markers differ; %d '
                  'problems (tools/bug_register.py backfill-since writes them):' % len(guards), file=sys.stderr)
            print('\n'.join(guards), file=sys.stderr)
            return 1
    else:
        # nothing is written from a register that changed after it was read (compare-and-swap)
        unchanged(expect, [DATA] + archive_paths())
        for line in orphan_pages(bugs):
            print('warning: ' + line, file=sys.stderr)
        # the tool makes the page of every entry (add, reopen, render, ...) and lists it for the release
        made = ensure_pages(bugs, only=scope)
        if made:
            print('made %d report pages: %s' % (len(made), ', '.join(made) if len(made) <= 20 else
                                                 ', '.join(made[:20]) + ', ...'))
        for path in list_pages(bugs):
            if len(made) <= 20:
                print('listed %s in tools/release-files.json' % path)
    if scope is None:
        new = with_contents_lists(outputs(bugs, families))
    else:
        # a write: the pages that show a touched entry (after ensure_pages, which links a page: a change other pages
        # show); --touched: the named entries' own pages (what other pages show of an entry is its data, rendered by
        # the write that changed it; a page's own text, which the intake's page step writes, is shown on it alone)
        shown = affected(bugs, scope, as_read, as_saved) if as_read is not None else set(scope)
        new = with_contents_lists(outputs(bugs, families, only=shown, chim=touches_chim(bugs, scope, as_read)))
    live, old = split(bugs)
    if args.cmd == 'check':
        rotated = rotation(bugs)
        stale = [p.relative_to(ROOT).as_posix() for p, t in new.items()
                 if read_page(p) != t]
        stale += [p.relative_to(ROOT).as_posix() for p, t in rotated.items()
                  if t is None or not p.is_file() or p.read_text(encoding='utf-8') != t]
        if stale:
            print('stale generated files (run tools/bug_register.py render): ' + ', '.join(stale), file=sys.stderr)
            return 1
        print('bug register ok: %d bugs (%d live, %d archived), %d with report pages%s' % (
            len(bugs), len(live), len(old), sum(1 for b in bugs if b['report']),
            '' if scope is None else '; checked %d touched (%s), %d pages' % (
                len(scope), ', '.join(sorted(scope)), len(new))))
        return 0
    if args.cmd in ('add', 'set', 'backfill', 'report', 'reopen', 'render', 'step', 'note', 'link', 'checked',
                    'backfill-since', 'feature', 'hunted'):
        save(bugs, expect=expect)
    changed = 0
    for path, text in new.items():
        if read_page(path) != text:
            write_file(path, text)
            changed += 1
    print('rendered %d bugs (%d files changed)%s' % (
        len(bugs), changed, '' if scope is None else '; %d touched (%s), %d pages rendered' % (
            len(scope), ', '.join(sorted(scope)) if len(scope) <= 10 else ', '.join(sorted(scope)[:10]) + ', ...',
            len(new))))
    for page in unshipped_pages(bugs, only=scope):
        print('warning: %s is not in tools/release-files.json: add it, or check and the gate fail' % page)
    return 0


if __name__ == '__main__':
    sys.exit(main())
