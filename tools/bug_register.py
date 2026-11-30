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
                                page of every live entry that lacks one and lists it in release-files.json
  bug_register.py check         validate bugs.json; fail if any generated part is stale, a live entry has
                                no report page or a page is missing from tools/release-files.json
  bug_register.py add ID --title T --found VERSION --reported-by WHO --where TEXT
                         --severity S --severity-reason TEXT --family KEY
                         [--found-date YYYY-MM-DD] [--reproduction R] [--related ID...]
                         [--status TEXT] [--tag T...] [--chim PART] [build options]
                                add an open bug (its report page is made by the tool, from the entry)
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
  bug_register.py report ID --version V --at "YYYY-MM-DD HH:MM +ZZZZ" [--note TEXT]
                                add a report line (found or reported again); two or more make the bug
                                PERSISTING (heading on its page, own section in the register and tracker)
  bug_register.py backfill FILE [--overwrite] [--pages]
                                merge facts from a JSON list of records (same keys as
                                bugs.json) into the register: fills missing facts only
                                unless --overwrite; related links are made symmetric;
                                --pages also reads hand-written fact tables (they win)
  bug_register.py link ID OTHER --kind variant|related --why TEXT
                                link two entries both ways as a probable variant of the same fault
                                or as possibly related (also inside one family); both pages show it
                                under "Possibly related"; linking again changes the kind and reason
  bug_register.py lock --hold [--max-seconds N] | lock --status
                                hold the register lock of this checkout until standard input
                                closes (prints "LOCKED <token>"; a command run with that token in
                                BUG_REGISTER_LOCK_TOKEN runs under it), or say who holds it

One writer at a time: every command but `persisting` and `lock --status` runs under the register lock of its
checkout (.bug_register/register.lock, ignored by git and by the source package) and waits for it; bugs.json and its
archives are written by compare-and-swap (the file read is checked again just before it is replaced) and every file
through a temporary file that is moved into place.

Schema (docs/bugs/bugs.schema.json): a list of objects, one per bug, unique "id"; "state" is
open, fixed (a correction shipped in "fixed_in" with verification) or closed (not a bug,
duplicate or superseded; say why in "status"). Bugs found from v0.0.30 on (ID suffix 30 or
higher) must carry every fact field (FACTS). Families: docs/bugs/families.json. Rules and the
report template: docs/bugs/README.md.
"""
import argparse
import datetime
import errno
import hashlib
import json
import os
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
OPTIONAL = ('tags', 'chim', 'build', 'reports', 'platform', 'platform_reason', 'waiting_on', 'deferred', 'regressions',
            'fix_commit', 'fixed_date', 'todo', 'closure', 'history', 'links')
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


def _key(path):
    return str(Path(path).resolve())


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
        unchanged(expect, list(files))
    done = dict(expect or {})
    for p, text in sorted(files.items(), key=lambda kv: kv[0] == path):
        if text is None:
            p.unlink()
            done[_key(p)] = None
            continue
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
    if not b.get('report') or not (pages / ('%s.md' % b['id'])).is_file():
        return []
    refs = page_images((pages / ('%s.md' % b['id'])).read_text(encoding='utf-8'))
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


def unshipped_pages(bugs, root=ROOT):
    """Report pages (docs/bugs/<ID>.md) missing from tools/release-files.json. The gate stages only the files of
    that list, so a page left out is missing there although it is in the checkout (gates 4499 and 4500, 29 October
    2026: DOOR-MOVERS-NOT-IN-55 and DOOR-TRAPS-NOT-SPRUNG-55)."""
    listing = root / 'tools' / 'release-files.json'
    if not listing.is_file():
        return []
    shipped = set(json.loads(listing.read_text(encoding='utf-8')))
    return sorted('docs/' + b['report'] for b in bugs if isinstance(b, dict) and b.get('report')
                  and 'docs/' + b['report'] not in shipped)


def page_problems(bugs, pages=None):
    """One line per LIVE entry without its report page: report empty or the file missing. Every entry has its page,
    made by the tool (add, render), never written by hand (the maintainer, 19 November 2026; TRACKER-ENTRIES-WITHOUT-
    PAGES-67: 643 of 1307 live entries had none). Archived entries are not listed here."""
    pages = PAGES if pages is None else pages
    live, _ = split([b for b in bugs if isinstance(b, dict)])
    out = []
    for b in live:
        page = pages / ('%s.md' % b['id'])
        if not b.get('report'):
            out.append('%s: no report page%s (run tools/bug_register.py render, which makes it)'
                       % (b['id'], ' linked (the file exists)' if page.is_file() else ''))
        elif not page.is_file():
            out.append('%s: report page missing (run tools/bug_register.py render, which makes it)' % b['id'])
    return out


def new_page_text(b):
    """The first text of a report page: only the title line; render adds the facts, the timeline and the category."""
    return '# %s: %s\n' % (b['id'], b['title'])


def ensure_pages(bugs, pages=None):
    """Give every live entry its report page: link an existing file, or create the page from the entry. Returns the IDs
    of the pages created. The title line is all that is written; rendered_page fills the rest from bugs.json."""
    pages = PAGES if pages is None else pages
    live, _ = split([b for b in bugs if isinstance(b, dict)])
    made = []
    for b in live:
        page = pages / ('%s.md' % b['id'])
        if not page.is_file():
            write_file(page, new_page_text(b))
            made.append(b['id'])
        b['report'] = 'bugs/%s.md' % b['id']
    return made


def list_pages(bugs, root=None):
    """List every report page in tools/release-files.json (the gate stages only that list), each in its sorted place
    inside the run of docs/bugs/<ID>.md lines. Returns the paths added."""
    root = ROOT if root is None else root
    listing = root / 'tools' / 'release-files.json'
    if not listing.is_file():
        return []
    files = json.loads(listing.read_text(encoding='utf-8'))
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
        write_file(listing, json.dumps(files, indent=2) + '\n', root=root)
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


def image_problems(bugs, pages=None, images=None, media=None):
    """Every frame a report page shows is a public documentation image: docs/images/amiwind-v<version>-
    <name>.png (or a .gif clip), present, a real PNG/GIF under the release size limit, listed in
    tools/release.py, tools/release-files.json and the .gitignore exceptions."""
    pages = PAGES if pages is None else pages
    images = IMAGES if images is None else images
    pngs, gifs, shipped, exceptions = release_media() if media is None else media
    errors = []
    for b in sorted((x for x in bugs if isinstance(x, dict) and x.get('report')), key=lambda x: x['id']):
        page = pages / ('%s.md' % b['id'])
        if not page.is_file():
            continue
        for ref in page_images(page.read_text(encoding='utf-8')):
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


def validate(bugs, families=None):
    errors = []
    if not isinstance(bugs, list):
        return ['bugs.json must be a list']
    if families is None:
        families = {f['key'] for f in load_families()}
    elif not isinstance(families, set):
        families = {f['key'] for f in families}
    ids = {b.get('id') for b in bugs if isinstance(b, dict)}
    seen = set()
    by_id = {}
    for i, b in enumerate(bugs):
        where = b.get('id', '#%d' % i) if isinstance(b, dict) else '#%d' % i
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
                    if not isinstance(r, dict) or set(r) - {'version', 'at', 'note'} or not {'version', 'at'} <= set(r)                             or not REPORT_VERSION_RE.match(str(r.get('version')))                             or not REPORT_AT_RE.match(str(r.get('at')))                             or ('note' in r and not _line_ok(r['note'], 200000)):
                        errors.append('%s: each report needs version (vX.Y.Z[-devN]) and at (YYYY-MM-DD HH:MM +ZZZZ, '
                                      'or a date alone), optional one-line note' % where)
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
        if b['report'] and not (REGISTER.parent / b['report']).is_file():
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
        errors += validate_regressions(b, where)
        errors += validate_closure(b, where)
        errors += validate_history(b, where)
        errors += validate_links(b, ids, where)
    for b in by_id.values():
        for other_id, lk in (b.get('links') or {}).items() if isinstance(b.get('links'), dict) else ():
            other = by_id.get(other_id)
            back = (other.get('links') or {}).get(b['id']) if other and isinstance(other.get('links'), dict) else None
            if other is not None and (not isinstance(back, dict) or not isinstance(lk, dict)
                                      or back.get('kind') != lk.get('kind') or back.get('why') != lk.get('why')):
                errors.append('%s: links names %s, but %s does not name %s with the same kind and reason (links '
                              'are both ways: bug_register.py link)' % (b['id'], other_id, other_id, b['id']))
        for r in b.get('related') or []:
            other = by_id.get(r)
            if other is None or not isinstance(other.get('related'), list):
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
    for b in sorted(bugs, key=lambda b: (not b.get('regressions'), -len(releases_of(b)), b['id'])):
        if b.get('state') != 'open' or len(releases_of(b)) < LONG_PERSISTING and not b.get('regressions'):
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
# regressed"): each return is one entry in its regressions list, and the bug goes one severity step up.
REGRESSION_KEYS = {'version', 'at', 'was', 'fixed_in', 'by', 'note'}


def validate_regressions(b, where):
    """regressions: a time-ordered list of {version, at, was: fixed|closed, fixed_in, optional by and note}."""
    regs = b.get('regressions')
    if regs is None:
        return []
    if not isinstance(regs, list) or not regs:
        return ['%s: regressions must be a non-empty list' % where]
    for r in regs:
        if not isinstance(r, dict) or set(r) - REGRESSION_KEYS or not {'version', 'at', 'was', 'fixed_in'} <= set(r) \
                or not REPORT_VERSION_RE.match(str(r.get('version'))) or not REPORT_AT_RE.match(str(r.get('at'))) \
                or r.get('was') not in ('fixed', 'closed') \
                or not (r.get('fixed_in') is None or VERSION_RE.match(str(r.get('fixed_in')))) \
                or any(k in r and not _line_ok(r[k], 200000) for k in ('by', 'note')):
            return ['%s: each regression needs version, at, was (fixed or closed) and fixed_in (or null), optional '
                    'one-line by and note' % where]
    ats = [str(r['at']) for r in regs]
    if ats != sorted(ats):
        return ['%s: regressions must be in time order' % where]
    return []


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


def reopen(b, version, at, by=None, note=None):
    """Reopen a fixed or closed bug as a regression: one entry in regressions, state open, one severity step up.
    An OPEN bug with the closure steps of a fix (closed internally) came back the same way: its steps move into its
    history, a dated history line says it came back, its status says so, one severity step up; the regressions list
    (whose records are of fixed or closed bugs) is not written for it, and the sighting itself is a report."""
    if b['state'] == 'open' and any(isinstance(s, dict) and s.get('stage') in FIX_STEP_STAGES
                                    for s in b.get('closure') or []):
        return reopen_closed_internally(b, version, at, by, note)
    if b['state'] not in ('fixed', 'closed'):
        raise ValueError('%s is %s: only a fixed or closed bug, or an open one with the closure steps of a fix, can come '
                         'back' % (b['id'], b['state']))
    entry = {'version': version, 'at': at, 'was': b['state'], 'fixed_in': b.get('fixed_in')}
    if by:
        entry['by'] = by
    if note:
        entry['note'] = note
    b['regressions'] = sorted((b.get('regressions') or []) + [entry], key=lambda r: r['at'])
    before = 'fixed in %s' % b['fixed_in'] if b.get('fixed_in') else b['state']
    b['status'] = 'REGRESSED in %s (%s before)%s. Before: %s' % (version, before, ': ' + note if note else '',
                                                                 b['status'])
    b['state'], b['fixed_in'], b['owner_accepted'] = 'open', None, None
    for k in ('fix_commit', 'fixed_date', 'todo'):
        b.pop(k, None)                      # the fix record belongs to the fix that did not hold
    # the closure steps of the fix that did not hold stay as history (closed is never gone: the timeline keeps them)
    for s in b.pop('closure', None) or []:
        line = {'at': s['when'], 'note': 'Before the regression: %s, %s (%s; %s: %s)' % (
            s['stage'], s['where'], s['who'], s['how'], s['why'])}
        if line not in (b.get('history') or []):
            b['history'] = sorted((b.get('history') or []) + [line], key=lambda h: str(h['at']))
    if b.get('severity') in SEVERITIES:
        raised = SEVERITIES[max(SEVERITIES.index(b['severity']) - 1, 0)]
        if raised != b['severity']:
            r = 'Regressed in %s (was %s): %s' % (version, b['severity'], b.get('severity_reason'))
            # the field's limit is 160 characters (check above): a long earlier reason is cut, never refused
            b['severity_reason'] = r if len(r) <= 160 else r[:157].rstrip() + '...'
            b['severity'] = raised
    if has_facts(b):
        b['persists_in'] = [version]
    return entry


def reopen_closed_internally(b, version, at, by=None, note=None):
    """`reopen` of an OPEN bug that carries the closure steps of a fix (fixed in source, shipped): seen again in a build
    that holds the fix, the fix did not hold. The steps move into the history ("Before the regression: ..."), so they
    are never read as the current fix again (closure_stage, closed_internally and the set --state fixed ratchet read
    only `closure`), a history line and a report record the return, the status says it, one severity step up. The
    returned record is the regression's facts; the regressions list keeps fixed or closed bugs only, so it is not
    written. Returns {version, at, was: 'open, closed internally', fixed_in: None, ...}."""
    steps = [s for s in b.get('closure') or [] if isinstance(s, dict)]
    fixes = sorted({str(s.get('where', '')).split(' ')[0] for s in steps if s.get('stage') in FIX_STEP_STAGES} - {''})
    entry = {'version': version, 'at': at, 'was': 'open, closed internally', 'fixed_in': None}
    if by:
        entry['by'] = by
    if note:
        entry['note'] = note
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
    for k in ('fix_commit', 'fixed_date', 'todo'):
        b.pop(k, None)                      # the fix record belongs to the fix that did not hold
    b['status'] = 'REGRESSED in %s (closed internally before: %s)%s. Before: %s' % (
        version, ', '.join(fixes) or 'its closure steps', ': ' + note if note else '', b.get('status') or '')
    if b.get('severity') in SEVERITIES:
        raised = SEVERITIES[max(SEVERITIES.index(b['severity']) - 1, 0)]
        if raised != b['severity']:
            r = 'Regressed in %s (was %s): %s' % (version, b['severity'], b.get('severity_reason'))
            b['severity_reason'] = r if len(r) <= 160 else r[:157].rstrip() + '...'
            b['severity'] = raised
    if has_facts(b):
        b['persists_in'] = [version]
    return entry


def came_back(b):
    """'in v0.0.52 (fixed in v0.0.45 before)' for each return of a bug, or None."""
    regs = b.get('regressions') or []
    return '; '.join('in %s (%s before)' % (r['version'], 'fixed in %s' % r['fixed_in'] if r['fixed_in'] else r['was'])
                     for r in regs) or None


def report_lines(b):
    """One "Reported with <version> at <time>" line per report; a date alone is written as such."""
    out = []
    for r in b.get('reports') or []:
        at = r['at'] if ' ' in r['at'] else '%s (time not recorded)' % r['at']
        note = ': %s' % r['note'] if r.get('note') else ''
        out.append('Reported with %s at %s%s' % (r['version'], at, note))
    return out


def is_persisting(b):
    return len(b.get('reports') or []) >= PERSISTING_MIN


def persisting(bugs):
    """Persisting bugs, most reports first."""
    return sorted((b for b in bugs if is_persisting(b)), key=lambda b: (-len(b['reports']), b['id']))


def persisting_heading(b):
    return 'PERSISTING: reported %d times; something has to be done' % len(b['reports'])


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


def facts_table(b, by_id, families):
    fam = families.get(b.get('family'))
    dup = b.get('duplicate_of')
    rows = [('Reported by', REPORTER_SHOWN.get(b.get('reported_by', 'unknown'), b.get('reported_by', 'unknown'))),
            ('First noticed', first_noticed(b)),
            ('Where', b.get('where', 'unknown')),
            ('Reproduction', b.get('reproduction', 'unknown')),
            ('Duplicate of', page_link(by_id[dup]) if dup else 'no'),
            ('Persists in', persists_text(b)),
            ('Severity', '%s: %s' % (b['severity'], b['severity_reason']) if b.get('severity') else 'unknown'),
            ('Family', '%s (`%s`)' % (fam['title'], fam['key']) if fam else 'unknown')]
    if b.get('fix_commit'):
        rows.append(('Fix commit', '`%s`' % b['fix_commit']))
    if b.get('fixed_date'):
        rows.append(('Fixed on', b['fixed_date']))
    if b.get('todo'):
        rows.append(('Planning item', '`%s`' % b['todo']))
    if b.get('waiting_on'):
        rows.append(('Waiting on', b['waiting_on']))
    if b.get('deferred'):
        rows.append(('Deferred by the maintainer', b['deferred']))
    if came_back(b):
        rows.append(('Came back (regression)', came_back(b)))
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
    for r in b.get('regressions') or []:
        before = 'fixed in %s' % r['fixed_in'] if r.get('fixed_in') else r['was']
        out.append((r['at'], 'came back', 'came back in %s (%s before)%s' % (
            r['version'], before, ': ' + first_sentence(r['note']) if r.get('note') else '')))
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


def timeline_block(b):
    """The page's generated timeline: the closure steps as a table, then every dated event as one line."""
    out = [TIMELINE_BEGIN, '', '## Timeline', '']
    steps = steps_of(b)
    if steps:
        out += ['Closure steps (how this bug was closed, [the schema](README.md#closure)):', '',
                '| Stage | Who | Where | When | How | Why |', '| --- | --- | --- | --- | --- | --- |']
        out += ['| %s |' % ' | '.join(str(s[k]) for k in STEP_KEYS) for s in steps]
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


def category_section(b, bugs, by_id, families):
    fam = families[b['family']]
    same = [x for x in sorted(bugs, key=lambda x: x['id']) if x.get('family') == b['family'] and x['id'] != b['id']]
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


def rendered_page(text, b, bugs, by_id, families):
    lines = text.rstrip('\n').split('\n')
    lines, _ = _strip_block(lines, FACTS_BEGIN, FACTS_END)
    lines, _ = _strip_block(lines, CAT_BEGIN, CAT_END)
    lines, _ = _strip_block(lines, PERS_BEGIN, PERS_END)
    lines, _ = _strip_block(lines, TIMELINE_BEGIN, TIMELINE_END)
    hand = _hand_fact_table(lines)
    if hand:
        lines = lines[:hand[0]] + lines[hand[1]:]
    while lines and not lines[-1].strip():
        lines.pop()
    body = lines[1:]
    while body and not body[0].strip():
        body.pop(0)
    out = [lines[0]]
    if is_persisting(b):
        out += ['', persisting_block(b)]
    if has_facts(b):
        out += ['', facts_table(b, by_id, families)]
    # the timeline (closure steps and dated events) sits under the facts, before the hand-written report (16 November 2026)
    if steps_of(b) or b.get('history') or b.get('reports') or b.get('regressions'):
        out += ['', timeline_block(b)]
    out += [''] + body if body else []
    if b.get('family') in families:
        out += ['', category_section(b, bugs, by_id, families)]
    return '\n'.join(out) + '\n'


STATUS_CELL_DONE = 200   # characters of a fixed or closed bug's status in docs/BUGS.md's table


def status_cell(b):
    """The table's Status cell. 2026-10-31 (gate 5010: docs/BUGS.md at 95.06 % of its 1 MiB limit; archiving cannot
    shrink it, since the page lists every bug, archived ones too): an open bug keeps its whole status; a fixed or
    closed one shows its first STATUS_CELL_DONE characters, cut at a word, and points to its report page when it has
    one. The whole text stays in docs/bugs/bugs.json or its archive file and on the report page."""
    text = b['status']
    if b['state'] == 'open' or len(text) <= STATUS_CELL_DONE:
        return text
    cut = text[:STATUS_CELL_DONE].rsplit(' ', 1)[0].rstrip(' ,;:(')
    return cut + (' ... (more on its page)' if b.get('report') else ' ... (more in the register data)')


def _version_key(v):
    """Sort key of a version string: release numbers, then final > rc > dev, then the number ("" sorts first)."""
    m = re.match(r'^v?(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)(\d*))?$', str(v or ''))
    if not m:
        return (-1,)
    kind = {'dev': 0, 'rc': 1}.get(m.group(4), 2) if m.group(4) else 2
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), kind, int(m.group(5) or 0))


def _found_key(b):
    d = b.get('found_date')
    return (d if d and d != 'unknown' else '', _version_key(b.get('found_in')))


SECTIONS = (('open', 'Open', 'Open bugs, most recently noticed first.',
             lambda b: (_found_key(b), b['id']), True),
            ('fixed', 'Fixed', 'Fixed bugs by the version that fixed them, newest first (fixed = shipped in that numbered '
                                'build and confirmed; the State column shows the closure stage reached when the steps are '
                                'recorded).',
             lambda b: (_version_key(b.get('fixed_in')), b['id']), True),
            ('closed', 'Closed', 'Closed without a fix: not a bug, a duplicate or superseded; the status says which.',
             lambda b: b['id'], False))


def table(bugs):
    """The tracker's tables: Open (most recent first), Fixed (by fixed_in, newest first), Closed (16 November 2026;
    before that one mixed list of every bug)."""
    out = persisting_section(bugs)
    out += ['### All bugs', '', 'Three tables: the open bugs, the fixed ones and the closed ones. Each row links the bug\'s '
            'report page.', '']
    head = ['| ID | Issue | Severity | Found in | State | Fixed in | Maintainer accepted | Waiting on | Status |',
            '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for state, title, lead, key, newest_first in SECTIONS:
        rows = sorted((b for b in bugs if b['state'] == state), key=key, reverse=newest_first)
        out += ['#### %s (%d)' % (title, len(rows)), '', lead, ''] + head
        for b in rows:
            waiting = b.get('waiting_on', '')[len(WAITING_PREFIX):] or ('deferred' if b.get('deferred') else '-')
            out.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                link(b), b['title'], b.get('severity', '-'), found_in_cell(b), state_cell(b), b['fixed_in'] or '-',
                b['owner_accepted'] or '-', waiting, status_cell(b)))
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


def rendered(text, bugs, families=None):
    families = load_families() if families is None else families
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit('docs/BUGS.md needs exactly one generated-register block')
    import doc_toc
    text = with_generated_line(text, doc_toc.generated_line('docs/bugs/bugs.json'))
    a = text.index(BEGIN) + len(BEGIN)
    b = text.index(END)
    counts = {s: sum(1 for x in bugs if x['state'] == s) for s in STATES}
    summary = '\n\n%d bugs: %d open, %d fixed, %d closed.\n\n' % (len(bugs), counts['open'], counts['fixed'], counts['closed'])
    return text[:a] + summary + table(bugs) + family_groups(bugs, families) + '\n' + text[b:]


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


def outputs(bugs, families):
    """Every generated file as {path: new text}."""
    fam = {f['key']: f for f in families}
    by_id = {b['id']: b for b in bugs}
    out = {REGISTER: rendered(REGISTER.read_text(encoding='utf-8'), bugs, families),
           README: rendered_readme(README.read_text(encoding='utf-8'), bugs, families)}
    for b in bugs:
        if b['report']:
            path = REGISTER.parent / b['report']
            out[path] = rendered_page(path.read_text(encoding='utf-8'), b, bugs, by_id, fam)
    out[CHIM_TRACKER] = chim_tracker(bugs, '', chim_version())
    return out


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


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('render'); sub.add_parser('check')
    rp = sub.add_parser('report', help='add a report line: the bug was found or reported again')
    rp.add_argument('id'); rp.add_argument('--version', required=True)
    rp.add_argument('--at', required=True, help='YYYY-MM-DD HH:MM +ZZZZ (host clock), or a date alone')
    rp.add_argument('--note')
    st = sub.add_parser('step', help='add a closure step: how the bug was fixed, shipped or confirmed (docs/bugs/README.md '
                                     '"Closure")')
    st.add_argument('id'); st.add_argument('--stage', required=True, choices=STAGES)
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
    facts_args(s, False)
    ln = sub.add_parser('link', help='link two entries both ways: a probable variant of the same fault, or possibly '
                                     'related (also inside one family)')
    ln.add_argument('id'); ln.add_argument('other')
    ln.add_argument('--kind', required=True, choices=LINK_KIND_KEYS)
    ln.add_argument('--why', required=True, help='one line: why the two are linked (shown on both pages)')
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
    if args.cmd == 'persisting':
        return run_command(args)
    command = ' '.join([args.cmd] + ([args.id] if getattr(args, 'id', None) else []))
    try:
        with RegisterLock(command=command) as lock:
            if lock.unavailable and args.cmd != 'check':
                print('bug_register: warning: no register lock here (%s): running without it' % lock.unavailable,
                      file=sys.stderr)
            for attempt in range(1, CAS_TRIES + 1):
                try:
                    return run_command(args)
                except RegisterChanged as exc:
                    print('bug_register: %s (a writer that does not take the register lock); %s' % (
                        exc, 'reading the register again and applying %s again (try %d of %d)' % (
                            args.cmd, attempt + 1, CAS_TRIES) if attempt < CAS_TRIES else 'giving up'),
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
    register changed under it: RegisterChanged)."""
    bugs = load()
    expect = dict(_READ)
    families = load_families()
    by_id = {b['id']: b for b in bugs}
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
                ', REGRESSION: came back %s' % came_back(b) if b.get('regressions') else '',
                reason or 'NOT SCHEDULED' + (' (deferral to %s expired: re-triage)' % expired if expired else '')))
        missing = [b['id'] for b, reason in rows if reason is None]
        print('%d open bugs seen in %d releases or more or come back, %d without a reason of record%s' % (
            len(rows), LONG_PERSISTING, len(missing), '' if todo is not None else ' (no --todo given)'),
            file=sys.stderr)
        return 1 if args.fail and missing else 0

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
        for opt in ('waiting_on', 'deferred'):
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
        bugs.append(b)
        by_id[b['id']] = b
        apply_facts(b)
        if args.tag:
            b['tags'] = sorted(set(args.tag))
    elif args.cmd == 'set':
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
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
        if entry in (b.get('reports') or []):
            raise SystemExit('report already recorded')
        b['reports'] = sorted((b.get('reports') or []) + [entry], key=lambda r: r['at'])
    elif args.cmd in ('step', 'note'):
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        try:
            if args.cmd == 'step':
                add_step(b, args.stage, args.who, args.where, args.when, args.how, args.why)
                print('%s: %s step recorded; closure stage now %s%s' % (
                    b['id'], args.stage, closure_stage(b),
                    '' if b['state'] == 'fixed' or not (closed_internally(b) and confirmed(b)) else
                    ' (shipped and confirmed: set it fixed with set %s --state fixed --fixed-in V)' % b['id']))
            else:
                add_history(b, args.at, args.note, args.version)
        except ValueError as exc:
            raise SystemExit(str(exc))
    elif args.cmd == 'reopen':
        b = by_id.get(args.id)
        if b is None:
            raise SystemExit('unknown ID: ' + args.id)
        try:
            entry = reopen(b, args.version, args.at, args.by, args.note)
        except ValueError as exc:
            raise SystemExit(str(exc))
        print('REGRESSION: %s came back in %s (%s before), now open, severity %s' % (
            b['id'], entry['version'], 'fixed in %s' % entry['fixed_in'] if entry['fixed_in'] else entry['was'],
            b.get('severity') or 'unknown'))
    elif args.cmd == 'link':
        try:
            link_entries(by_id, args.id, args.other, args.kind, args.why)
        except ValueError as exc:
            raise SystemExit(str(exc))
        print('linked %s and %s both ways: %s' % (args.id, args.other, dict(LINK_KINDS)[args.kind].lower()))
    elif args.cmd == 'backfill':
        records = json.loads(Path(args.file).read_text(encoding='utf-8'))
        print('backfill: %d values written' % backfill(bugs, records, args.overwrite, args.pages))
    if args.cmd in ('add', 'render'):
        marked = mark_chim(bugs)
        for x in marked:
            print('marked %s as a CHIM bug, part %s (correct with: set %s --chim PART)'
                  % (x, by_id[x]['chim'], x))
        if marked and args.cmd == 'render':
            # the marking is kept even when validation then fails
            expect = save([_order(b) for b in bugs], expect=expect)
    bugs[:] = [_order(b) for b in bugs]
    errors = validate_families(families) + validate(bugs, families) + image_problems(bugs)
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    if args.cmd == 'check':
        missing = page_problems(bugs) + orphan_pages(bugs) + [
            '%s: not in tools/release-files.json' % p for p in unshipped_pages(bugs)]
        if missing:
            print('every register entry has its report page, made by the tool, every page has its entry, and every '
                  'page is listed in tools/release-files.json; %d problems:' % len(missing), file=sys.stderr)
            print('\n'.join(missing), file=sys.stderr)
            return 1
    else:
        # nothing is written from a register that changed after it was read (compare-and-swap)
        unchanged(expect, [DATA] + archive_paths())
        for line in orphan_pages(bugs):
            print('warning: ' + line, file=sys.stderr)
        # the tool makes the page of every live entry (add, reopen, render, ...) and lists it for the release
        made = ensure_pages(bugs)
        if made:
            print('made %d report pages: %s' % (len(made), ', '.join(made) if len(made) <= 20 else
                                                 ', '.join(made[:20]) + ', ...'))
        for path in list_pages(bugs):
            if len(made) <= 20:
                print('listed %s in tools/release-files.json' % path)
    new = with_contents_lists(outputs(bugs, families))
    live, old = split(bugs)
    rotated = rotation(bugs)
    if args.cmd == 'check':
        stale = [p.relative_to(ROOT).as_posix() for p, t in new.items()
                 if not p.is_file() or p.read_text(encoding='utf-8') != t]
        stale += [p.relative_to(ROOT).as_posix() for p, t in rotated.items()
                  if t is None or not p.is_file() or p.read_text(encoding='utf-8') != t]
        if stale:
            print('stale generated files (run tools/bug_register.py render): ' + ', '.join(stale), file=sys.stderr)
            return 1
        print('bug register ok: %d bugs (%d live, %d archived), %d with report pages' % (
            len(bugs), len(live), len(old), sum(1 for b in bugs if b['report'])))
        return 0
    if args.cmd in ('add', 'set', 'backfill', 'report', 'reopen', 'render', 'step', 'note', 'link'):
        save(bugs, expect=expect)
    changed = 0
    for path, text in new.items():
        if not path.is_file() or path.read_text(encoding='utf-8') != text:
            write_file(path, text)
            changed += 1
    print('rendered %d bugs (%d files changed)' % (len(bugs), changed))
    for page in unshipped_pages(bugs):
        print('warning: %s is not in tools/release-files.json: add it, or check and the gate fail' % page)
    return 0


if __name__ == '__main__':
    sys.exit(main())
