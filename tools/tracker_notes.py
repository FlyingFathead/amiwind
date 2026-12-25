#!/usr/bin/env python3
"""The maintainer's notes on the Dev Tracker's entries (tools/toolkit_serve.py --maintainer-dir DIR; docs/DEV_TRACKER.md
"The maintainer's notes").

The page never changes a tracker. The maintainer writes notes on an entry (a comment with tags, a question, an addition
to an earlier note, a suggested change of a field, "the same as", a flag, a proposed priority, a reopening asked for, a
new issue, an answer in the stalemate review or a request for a run of its hunter), the server appends each as one JSON line to edits.jsonl in the folder it was given, and the project's
reviewer answers each one with a review record in applied.jsonl (accept, partly, reject or question, with the why), made
by the reviewer's own tool. The page shows both as threads under the entry.

Who wrote a record, when and in which version are never typed: the server fills them in (who: the route that wrote it,
"maintainer" for the page; the stamp in the project's full form, local and UTC, with its epoch; the latest public
version at the time of writing from the version file it was given). A record that carries any of them is refused. A
line is never rewritten: an addition, a revision or a withdrawal is a new line that names the earlier one.

The folder holds, and this module reads only: edits.jsonl (the maintainer's notes, written here), applied.jsonl (the
reviews), history.jsonl (earlier lines about an entry, written by a tool of the maintainer's own) and tags.json (the tag
chips; the defaults below without it). Attachments go to attachments/<note id>/. The access key for addresses other
than this machine is the file KEY_NAME in the folder: made on first need, never printed or logged.
"""
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time

try:
    import fcntl              # the lock between processes, where there is one (a server on Linux)
except ImportError:           # pragma: no cover - Windows: the lock inside the process only
    fcntl = None

NOTE_FORMAT = 'aw-tracker-note-1'
REVIEW_FORMAT = 'aw-tracker-review-1'
EDITS, APPLIED, HISTORY, TAGS = 'edits.jsonl', 'applied.jsonl', 'history.jsonl', 'tags.json'
KEY_NAME = 'access-key'
ATTACH = 'attachments'
INCOMING = '.incoming'
LOCK_NAME = '.edits.lock'
ROOT = Path(__file__).resolve().parents[1]

# what the maintainer can write, and what a reviewer's answer can be (the review contract's own lists; a private build
# may pass --review-contract FILE to read them from there)
KINDS = ('comment', 'request', 'suggestion', 'addition', 'revision', 'withdrawn', 'new-issue', 'question', 'duplicate',
         'reaction', 'flag', 'priority', 'reopen', 'stalemate-answer', 'stalemate-nebula', 'stalemate-run')
# THE STALEMATE REVIEW (docs/DEV_TRACKER.md "The stalemate review"): his answer on one assessment of the stalemate hunter
# (the suggestion agreed with as a note draft in the tags above, or disagreed with; his own verdict on the rationale), his
# answer on a nebula (a cluster of entries), and a request for a run of the hunter. The last two are on no entry.
STALE_VERDICTS = ('outdated', 'likely-fixed', 'part-of-bigger', 'still-live', 'needs-a-look')
STALE_ACTIONS = ('merge-with', 'close-outdated', 'close-fixed-after-check', 'keep-stale', 'rehome', 'recheck', 'park')
STALE_DRAFTS = ('recommended', 'alternative-1', 'alternative-2', 'changed', 'swapped')
# with the Same as tag: which of the two is kept ('other', the default: the entry named in same_as; 'this': this one is
# kept and the other is folded into it, the swap of a duplicate suggestion)
STALE_KEEPS = ('other', 'this')
STALE_NEBULA_ANSWERS = ('rehome-all', 'rehome-some', 'disagree')
STALE_SCOPES = ('unassessed', 'all-stale', 'ticked')
NO_ENTRY_KINDS = ('stalemate-nebula', 'stalemate-run')
NEBULA_ID = re.compile(r'^NEB-[A-Za-z0-9][A-Za-z0-9-]{0,38}$')
RUN_IDS_MAX = 5000
# a reviewer's answer: a verdict on what was asked (with the why where it is required), or a plain reply ("answer")
OUTCOMES = ('accept', 'partly', 'reject', 'question', 'answer')
WHY_REQUIRED_FOR = ('partly', 'reject', 'question', 'answer')
# the flags, strongest first (the order the "flag level" sort uses), with the words of their hover
FLAG_LEVELS = (('showstopper', 'show-stopper'), ('breakage', 'breakage / regression'), ('urgent', 'urgent'),
               ('investigate', 'needing urgent looking into'), ('nudge', 'why is this not done yet'))
FLAG_RANK = {k: i for i, (k, _) in enumerate(FLAG_LEVELS)}
# the reactions under a reviewer's reply; the ones that ask the reviewer to look again
REACTIONS = ('\U0001F44D', '\U0001F44E', '\u2753', '\u2705', '\u2764\ufe0f', '\U0001F595')
REACTIONS_ASKING = ('\U0001F44E', '\u2753', '\U0001F595')
PRIORITIES = ('P0', 'P1', 'P2', 'P3')
# what a new issue filed from the page is: a fault, a fault come back, work to do, a remark, a question
ISSUE_TYPES = ('bug', 'regression', 'todo', 'comment', 'question')
# the in-game place rows of a new issue (each optional; the page reminds, never blocks)
PLACE_KEYS = ('map', 'interior', 'cell', 'xyz', 'local_xyz', 'facing', 'tilt', 'clicked')
# what a field suggestion may name, per kind of entry; the facts the tools set are refused
SUGGEST = {'bug': ('title', 'where', 'map', 'coordinates', 'reproduction', 'severity', 'family', 'feature', 'area'),
           'todo': ('title', 'area', 'public', 'next', 'owner')}
TOOL_SET = ('status', 'filed', 'closed', 'reopened', 'last_checked', 'first_noticed', 'persists_in', 'fix_commit', 'id',
            'regression_window', 'status_reason', 'state', 'stamp', 'epoch', 'commit', 'gate', 'shipped_in')
# the fields the server fills in: a note that carries one is refused
SERVER_KEYS = ('format', 'id', 'stamp', 'epoch', 'who', 'by', 'author', 'reviewer', 'route', 'status_seen',
               'public_version', 'public_version_from', 'line_version', 'line_version_from', 'version', 'version_from',
               'attachments', 'outcome', 'note')
COMMON_IN = ('kind', 'entry_kind', 'entry_id', 'text', 'tags', 'free_tags', 'mentions', 'on_finished', 'uploads')
FREE_TAG_MAX, FREE_TAGS_MAX = 40, 10                   # a tag of his own: one line of at most 40 characters, 10 a note
KIND_IN = {'comment': ('related_to',), 'request': ('related_to',), 'question': (), 'addition': ('adds_to',), 'revision': ('adds_to',),
           'withdrawn': ('adds_to',),
           'suggestion': ('field', 'from', 'to'), 'duplicate': ('of',), 'reaction': ('on', 'emoji', 'set'),
           'flag': ('level', 'set', 'why'), 'priority': ('to', 'why'), 'reopen': ('why',),
           'new-issue': ('issue_type', 'title', 'priority', 'area', 'area_new', 'place', 'worked_in'),
           'stalemate-answer': ('assessment', 'suggestion_verdict', 'draft', 'action', 'as', 'same_as', 'keep', 'related_to',
                                'area', 'priority', 'comment', 'rationale_verdict', 'rationale_why', 'nebula'),
           'stalemate-nebula': ('nebula', 'answer', 'members', 'umbrella', 'comment'),
           'stalemate-run': ('scope', 'ids')}
# the kinds a reviewer answers (a reaction only when it asks to look again, a flag only when it is set)
NO_CONFIRM = ('reaction', 'revision', 'withdrawn')
TEXT_MAX, TITLE_MAX, WHY_MAX, SHORT_MAX = 20000, 200, 4000, 300
NOTE_ID = re.compile(r'^MN-(\d{8})-(\d{3,6})$')
ANY_ID = re.compile(r'^[A-Z0-9][A-Z0-9-]{0,118}[A-Z0-9]$')
REVIEW_ID = re.compile(r'^M[A-Z]-\d{8}-\d{3,6}$')
TAG_ID = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
AREA_KEY = re.compile(r'^[a-z0-9][a-z0-9-]{0,79}$')
VERSION_RE = re.compile(r'^v?(\d+\.\d+\.\d+(?:-[a-z]+\d*)?)$')
CHANGELOG_RE = re.compile(r'^## v(\d+\.\d+\.\d+(?:-[a-z]+\d*)?)\b', re.M)
MENTION_RE = re.compile(r'(?<![A-Za-z0-9-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+(?![A-Za-z0-9-])')
# the tag chips without a tags.json: the first three say "I say this entry is ..."; a status tag needs a reason (text)
DEFAULT_TAGS = (
    ('stale', 'Stale', 'I say this entry is stale', True), ('fixed', 'Fixed', 'I say this is fixed', True),
    ('closed', 'Closed', 'I say this can be closed', True), ('open', 'Open', 'I say this is still open', True),
    ('still-seen', 'Still seen', 'I still see this', False),
    ('same-as', 'Same as\u2026', 'the same as another entry (pick it below)', False),
    ('related-to', 'Related to\u2026', 'related to another entry: a different fault, the same place or system (pick it)', False),
    ('accept-closing', 'Accept the closing', 'the closing is right', False),
    ('reopen', 'Reopen', 'this should be open again', True), ('raise-priority', 'Raise priority', 'this matters more', False),
    ('lower-priority', 'Lower priority', 'this matters less', False), ('park', 'Park', 'not now', True),
    ('needs-picture', 'Needs a picture', 'a picture or clip would settle it', False),
    ('check-in-play', 'Check in play', 'see it in the game', False), ('wrong-area', 'Wrong area', 'it belongs elsewhere', False),
    ('question', 'Question', 'I am asking something', False))
# MARKED CLOSED BY THE MAINTAINER (TRACKER-HIDE-MARKED-CLOSED-76): the tags with which he says an entry can be closed,
# and those (with a reopening asked for) with which he says it is open; his newest such note decides (index 'closing')
CLOSING_TAGS, OPENING_TAGS = ('closed', 'accept-closing'), ('open', 'reopen', 'still-seen')


def closing_said(note):
    """'open' when the maintainer's NOTE asks for the entry open (an Open, Reopen or Still seen tag, or a reopening asked
    for), 'closed' when it marks it closed (a Closed or Accept the closing tag, or his own tag "closed"), else ''. A
    note with both says open: the entry stays in sight."""
    if note.get('kind') in ('withdrawn', 'revision'):
        return ''
    tags = [t for t in note.get('tags') or [] if isinstance(t, str)]
    tags += [t.strip().lower() for t in note.get('free_tags') or [] if isinstance(t, str)]
    if note.get('kind') == 'reopen' or any(t in OPENING_TAGS for t in tags):
        return 'open'
    return 'closed' if any(t in CLOSING_TAGS for t in tags) else ''


UPLOAD_MAX = 200 << 20          # one attachment
UPLOADS_PER_NOTE = 10
INCOMING_TTL = 6 * 3600         # an upload no note took is moved out of the way after this long
# an attachment's type, from its first bytes (never from its name); the text types are checked as UTF-8
MEDIA = (('png', b'\x89PNG\r\n\x1a\n', 0, 'image/png'), ('jpg', b'\xff\xd8\xff', 0, 'image/jpeg'),
         ('gif', b'GIF8', 0, 'image/gif'), ('webp', b'WEBP', 8, 'image/webp'), ('mp4', b'ftyp', 4, 'video/mp4'),
         ('mkv', b'\x1a\x45\xdf\xa3', 0, 'video/x-matroska'))
TEXT_TYPES = {'txt': 'text/plain', 'log': 'text/plain', 'md': 'text/markdown', 'json': 'application/json',
              'csv': 'text/csv'}
KEY_COOKIE = 'aw_tracker_key'
KEY_TRIES, KEY_WINDOW, KEY_LOCKOUT = 10, 600, 600


class NoteError(Exception):
    """A note or a request that is not taken: STATUS (an HTTP status) and the reason in plain words."""
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def zone_named(name):
    """The time zone NAME (an IANA name such as Europe/Paris), or None for this machine's own."""
    if not name:
        return None
    import zoneinfo
    try:
        return zoneinfo.ZoneInfo(name)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError) as e:
        raise ValueError('--stamp-zone: no such time zone: %s (%s)' % (name, e))


def stamp_of(epoch, zone=None):
    """EPOCH in the project's stamp form, local first: '2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC' (ZONE: the
    server's time zone, else this machine's), and the local day as YYYYMMDD."""
    utc = datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc)
    local = utc.astimezone(zone) if zone else utc.astimezone()
    return ('%s / %s UTC' % (local.strftime('%Y-%m-%d %H:%M %z'), utc.strftime('%Y-%m-%d %H:%M')),
            local.strftime('%Y%m%d'))


STAMP_RE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{4} / \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC$')


def read_version(path):
    """The version a file names ('v' + its first version-shaped line; a JSON object's "version", else its first field
    whose name ends in "_version"), or None."""
    try:
        text = Path(path).read_text(encoding='utf-8-sig')[:1 << 20]
    except (OSError, UnicodeDecodeError):
        return None
    if text.lstrip().startswith('{'):
        try:
            data = json.loads(text)
        except ValueError:
            return None
        if not isinstance(data, dict):
            return None
        value = data.get('version')
        if value is None:
            value = next((v for k, v in data.items() if isinstance(k, str) and k.endswith('_version')), None)
        text = str(value) if isinstance(value, str) else ''
    for line in text.splitlines():
        m = VERSION_RE.match(line.strip())
        if m:
            return 'v' + m.group(1)
        if line.strip():
            return None
    return None


class Versions:
    """The versions a record carries, read at write time: the latest public version (PUBLIC, the --public-version-file,
    else this repository's VERSION, else the newest release of docs/CHANGELOG.md) and, when given, the version of the
    line being made (LINE, the --line-version-file), each with where it came from."""

    def __init__(self, public=None, line=None, root=ROOT):
        self.public, self.line, self.root = public, line, Path(root)

    def now(self):
        out = {}
        found = None
        if self.public:
            found = (read_version(self.public), 'the public version file %s' % Path(self.public).name)
        if not found or not found[0]:
            found = (read_version(self.root / 'VERSION'), 'the VERSION file of this repository')
        if not found[0]:
            try:
                m = CHANGELOG_RE.search((self.root / 'docs' / 'CHANGELOG.md').read_text(encoding='utf-8')[:400000])
            except (OSError, UnicodeDecodeError):
                m = None
            found = ('v' + m.group(1), 'the newest release of the changelog') if m else ('not recorded', 'no version source')
        out['public_version'], out['public_version_from'] = found
        if self.line:
            v = read_version(self.line)
            out['line_version'] = v or 'not recorded'
            out['line_version_from'] = 'the line version file %s' % Path(self.line).name
        return out


def load_tags(folder):
    """The tag chips: tags.json of FOLDER ({"tags": [{id, label, description, status}]} or the list itself), else the
    defaults; (tags, problem or None). A tag a file names twice, or with a bad id, is left out."""
    defaults = [{'id': i, 'label': l, 'description': d, 'status': s} for i, l, d, s in DEFAULT_TAGS]
    path = Path(folder) / TAGS
    if not path.is_file():
        return defaults, None
    try:
        raw = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return defaults, 'tags.json cannot be read (%s): the default tags are used' % e
    items = raw.get('tags') if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return defaults, 'tags.json holds no list of tags: the default tags are used'
    out, seen = [], set()
    for t in items:
        if not isinstance(t, dict) or not isinstance(t.get('id'), str) or not TAG_ID.match(t['id']) or t['id'] in seen:
            continue
        seen.add(t['id'])
        out.append({'id': t['id'], 'label': str(t.get('label') or t['id'])[:40],
                    'description': str(t.get('description') or '')[:200], 'status': t.get('status') is True})
    return (out, None) if out else (defaults, 'tags.json names no usable tag: the default tags are used')


def read_contract(path):
    """The outcomes and the why rule of a review contract file (its "outcomes" and "why_required_for"), or the built-in
    ones; nothing else of the file is used here."""
    if not path:
        return OUTCOMES, WHY_REQUIRED_FOR
    raw = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    outcomes = raw.get('outcomes') if isinstance(raw, dict) else None
    why = raw.get('why_required_for') if isinstance(raw, dict) else None
    if (not isinstance(outcomes, list) or not outcomes or not all(isinstance(x, str) and TAG_ID.match(x) for x in outcomes)
            or not isinstance(why, list) or not all(x in outcomes for x in why)):
        raise ValueError('--review-contract: "outcomes" (words) and "why_required_for" (some of them) are needed')
    return tuple(outcomes), tuple(why)


def media_type(head, name):
    """(extension, type) of an attachment from its first bytes HEAD; a text file by its name's extension once it is
    UTF-8; None for anything else."""
    for ext, magic, at, kind in MEDIA:
        if head[at:at + len(magic)] == magic:
            if ext == 'webp' and head[:4] != b'RIFF':
                continue
            if ext == 'mp4':
                brand = head[8:12]
                return ('mov', 'video/quicktime') if brand == b'qt  ' else ('mp4', kind)
            if ext == 'mkv':
                return ('webm', 'video/webm') if b'webm' in head[:64] else (ext, kind)
            return ext, kind
    ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    if ext in TEXT_TYPES:
        return ext, TEXT_TYPES[ext]
    return None


def _clean(text, most, what, need=False):
    if text is None:
        text = ''
    if not isinstance(text, str):
        raise NoteError(400, '%s is text' % what)
    text = text.replace('\r\n', '\n').replace('\r', '\n').strip()
    if '\x00' in text:
        raise NoteError(400, '%s holds a NUL character' % what)
    if len(text) > most:
        raise NoteError(413, '%s is at most %d characters' % (what, most))
    if need and not text:
        raise NoteError(400, '%s is needed' % what)
    return text


def _line(text, most, what, need=False):
    text = _clean(text, most, what, need)
    if '\n' in text:
        raise NoteError(400, '%s is one line' % what)
    return text


def mentions_in(text, known, own=None):
    """The ids TEXT names that KNOWN (a function: id -> its kind or None) knows, in their order, without OWN."""
    out = []
    for m in MENTION_RE.finditer(text or ''):
        x = m.group(0)
        if x != own and x not in out and known(x):
            out.append(x)
    return out


def _read_lines(path):
    """The JSON objects of a .jsonl file, and how many lines could not be read (an unfinished last line included)."""
    out, bad = [], 0
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except FileNotFoundError:
        return out, 0
    for raw in data.split(b'\n'):
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            bad += 1
            continue
        if isinstance(rec, dict):
            out.append(rec)
        else:
            bad += 1
    return out, bad


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def valid_note(rec):
    return (isinstance(rec.get('id'), str) and NOTE_ID.match(rec['id']) and rec.get('kind') in KINDS
            and isinstance(rec.get('stamp'), str) and _num(rec.get('epoch')) and rec.get('who') == 'maintainer')


def valid_review(rec, outcomes, why_for):
    return (isinstance(rec.get('id'), str) and REVIEW_ID.match(rec['id']) and isinstance(rec.get('note'), str)
            and rec.get('outcome') in outcomes and isinstance(rec.get('stamp'), str) and _num(rec.get('epoch'))
            and isinstance(rec.get('who'), str) and rec['who'] != 'maintainer'
            and (rec['outcome'] not in why_for or (isinstance(rec.get('why'), str) and rec['why'].strip())))


def valid_history(rec):
    return (isinstance(rec.get('entry_id'), str) and isinstance(rec.get('stamp'), str) and _num(rec.get('epoch'))
            and rec.get('source') in ('ask', 'comment', 'change', 'register') and isinstance(rec.get('text', ''), str))


def needs_review(rec):
    """Whether the reviewer answers this note of the maintainer's: every kind but a withdrawal; a reaction only when it
    asks to look again; a flag only when it is set."""
    kind = rec.get('kind')
    if kind == 'withdrawn':
        return False
    if kind == 'reaction':
        return rec.get('set') is True and rec.get('emoji') in REACTIONS_ASKING
    if kind == 'flag':
        return rec.get('set') is True
    return True


class Access:
    """Who may read and write the notes: this machine (a loopback peer, or an address of --maintainer-local, which only
    this machine reaches the server from), or a peer in a --maintainer-allow network that carries the access key (a
    cookie, set once by POST /tracker/notes/key). Ten wrong keys from one address in ten minutes lock that address out
    for ten minutes."""

    def __init__(self, folder, allow=(), local=()):
        self.folder = Path(folder)
        self.allow = [self.network(c, 'allow') for c in allow]
        self.local = [self.network(c, 'local') for c in local]
        self.fails, self.locked = {}, {}
        self.lock = threading.Lock()

    @staticmethod
    def network(text, what):
        try:
            net = ipaddress.ip_network(text, strict=False)
        except ValueError:
            raise ValueError('--maintainer-%s takes an address or a network (CIDR): %s' % (what, text))
        if net.prefixlen == 0:
            raise ValueError('--maintainer-%s refuses every address (%s): name the network' % (what, text))
        if what == 'local' and net.num_addresses != 1:
            raise ValueError('--maintainer-local takes one address, the one only this machine reaches the server '
                             'from: %s' % text)
        return net

    @property
    def key_path(self):
        return self.folder / KEY_NAME

    def key(self):
        """The access key, made on first need (a random 32-byte token, readable by its owner only); never printed."""
        path = self.key_path
        try:
            return path.read_text(encoding='ascii').strip()
        except FileNotFoundError:
            pass
        token = secrets.token_urlsafe(32)
        try:
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return path.read_text(encoding='ascii').strip()
        with os.fdopen(fd, 'w', encoding='ascii') as f:
            f.write(token + '\n')
        return token

    def peer(self, address):
        """'local' (this machine), 'allowed' (a --maintainer-allow network: the key is needed) or None."""
        try:
            ip = ipaddress.ip_address((address or '').split('%')[0])
        except ValueError:
            return None
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if ip.is_loopback or any(ip in n for n in self.local):
            return 'local'
        return 'allowed' if any(ip in n for n in self.allow) else None

    def cookie_key(self, cookie_header):
        for part in (cookie_header or '').split(';'):
            name, _, value = part.strip().partition('=')
            if name == KEY_COOKIE:
                return value.strip()
        return ''

    def may(self, address, cookie_header, now=None):
        """(may read and write, why not): this machine always; an allowed peer with the right key in its cookie."""
        kind = self.peer(address)
        if kind == 'local':
            return True, None
        if kind is None:
            return False, 'not from this machine or an allowed network'
        if self.locked_out(address, now):
            return False, 'locked out for a while after wrong keys'
        given = self.cookie_key(cookie_header)
        if given and self.key_path.is_file() and hmac.compare_digest(given.encode(), self.key().encode()):
            return True, None
        return False, 'the access key is needed'

    def locked_out(self, address, now=None):
        now = time.time() if now is None else now
        with self.lock:
            until = self.locked.get(address)
            if until and until > now:
                return True
            self.locked.pop(address, None)
            return False

    def try_key(self, address, given, now=None):
        """(right, how many wrong ones in the window): a key typed on an allowed peer; the tenth wrong one in ten
        minutes locks the address out for ten minutes. The key itself is never logged."""
        now = time.time() if now is None else now
        if self.peer(address) != 'allowed':
            raise NoteError(403, 'not from an allowed network')
        if self.locked_out(address, now):
            raise NoteError(429, 'locked out for a while after wrong keys')
        right = isinstance(given, str) and bool(given) and hmac.compare_digest(given.strip().encode(), self.key().encode())
        with self.lock:
            tries = [t for t in self.fails.get(address, []) if t > now - KEY_WINDOW]
            if right:
                self.fails.pop(address, None)
                return True, 0
            tries.append(now)
            self.fails[address] = tries
            if len(tries) >= KEY_TRIES:
                self.locked[address] = now + KEY_LOCKOUT
                self.fails.pop(address, None)
            return False, len(tries)


class NoteStore:
    """The notes folder: reads its four files (again only when one changed), appends the maintainer's notes under a
    lock (inside this process and, where the system has it, between processes), and keeps the attachments."""

    def __init__(self, folder, versions=None, zone=None, outcomes=OUTCOMES, why_for=WHY_REQUIRED_FOR):
        self.folder = Path(folder)
        self.versions = versions or Versions()
        self.zone = zone
        self.outcomes, self.why_for = tuple(outcomes), tuple(why_for)
        self.lock = threading.Lock()
        self.kept = (None, None)

    # ---- reading ----
    def files_key(self):
        out = []
        for name in (EDITS, APPLIED, HISTORY, TAGS):
            try:
                st = (self.folder / name).stat()
                out.append((name, st.st_mtime_ns, st.st_size))
            except OSError:
                out.append((name, None))
        return tuple(out)

    def read(self):
        """{'notes', 'reviews', 'history', 'tags', 'problems'} as the files are now."""
        key = self.files_key()
        with self.lock:
            if self.kept[0] == key:
                return self.kept[1]
        edits, bad_e = _read_lines(self.folder / EDITS)
        applied, bad_a = _read_lines(self.folder / APPLIED)
        history, bad_h = _read_lines(self.folder / HISTORY)
        notes = [r for r in edits if valid_note(r)]
        reviews = [r for r in applied if valid_review(r, self.outcomes, self.why_for)]
        hist = [r for r in history if valid_history(r)]
        tags, tag_problem = load_tags(self.folder)
        problems = []
        for name, n in ((EDITS, bad_e + len(edits) - len(notes)), (APPLIED, bad_a + len(applied) - len(reviews)),
                        (HISTORY, bad_h + len(history) - len(hist))):
            if n:
                problems.append('%d line%s of %s left out (not readable or not of the format)' % (n, '' if n == 1 else 's', name))
        if tag_problem:
            problems.append(tag_problem)
        data = {'notes': notes, 'reviews': reviews, 'history': hist, 'tags': tags, 'problems': problems}
        with self.lock:
            self.kept = (key, data)
        return data

    def index(self):
        """Per entry id, what its row shows: {'notes' (the maintainer's notes on it), 'awaiting' (of them, not answered
        yet), 'question' (the reviewer's newest answer is a question not answered since), 'last' and 'last_stamp' (the
        newest record), 'tags', 'flags' (the flags set now, strongest first: level, stamp, epoch, why, the answer),
        'dup' and 'prio' (a "same as" or a priority proposed and not answered yet), 'review' (the newest answer),
        'answers' (how many answers it has), 'last_who' (who wrote the newest record: the maintainer, or the
        answer's shown name), 'his' (every record of the maintainer's on it, of any kind: a comment, a request, a
        flag, a reaction) and 'closing' (his newest note that marks it closed or asks for it open, from closing_said:
        {'said': 'closed' or 'open', 'epoch', 'stamp', 'id'}; None when none does; a withdrawn note does not count)}."""
        data = self.read()
        answered = {}
        for rv in data['reviews']:
            answered.setdefault(rv['note'], []).append(rv)
        withdrawn = {n['adds_to'] for n in data['notes'] if n['kind'] == 'withdrawn' and isinstance(n.get('adds_to'), str)}
        out = {}

        def slot(entry_id):
            return out.setdefault(entry_id, {'notes': 0, 'awaiting': 0, 'question': False, 'last': 0, 'last_stamp': '',
                                             'tags': [], 'free_tags': [], 'flags': {}, 'dup': None, 'prio': None,
                                             'review': None, 'answers': 0, 'last_who': '', 'his': 0, 'his_last': 0,
                                             'closing': None})
        by_note = {}
        for n in sorted(data['notes'], key=lambda r: r['epoch']):
            by_note[n['id']] = n
            entry = n.get('entry_id')
            if not isinstance(entry, str):
                continue
            s = slot(entry)
            if n['epoch'] >= s['last']:
                s['last'], s['last_stamp'], s['last_who'] = n['epoch'], n['stamp'], 'maintainer'
            s['his_last'] = max(s['his_last'], n['epoch'])
            s['his'] += 1
            kind = n['kind']
            if kind not in ('reaction', 'withdrawn', 'revision', 'flag'):
                s['notes'] += 1
            for t in n.get('tags') or []:
                if t not in s['tags']:
                    s['tags'].append(t)
            for t in n.get('free_tags') or []:
                if isinstance(t, str) and t not in s['free_tags']:
                    s['free_tags'].append(t)
            if needs_review(n) and n['id'] not in withdrawn and n['id'] not in answered:
                s['awaiting'] += 1
            said = '' if n['id'] in withdrawn else closing_said(n)
            if said:
                s['closing'] = {'said': said, 'epoch': n['epoch'], 'stamp': n['stamp'], 'id': n['id']}
            if kind == 'flag' and n.get('level') in FLAG_RANK:
                if n.get('set') is True:
                    s['flags'][n['level']] = {'level': n['level'], 'stamp': n['stamp'], 'epoch': n['epoch'],
                                              'why': n.get('why') or '', 'id': n['id'], 'answer': None}
                else:
                    s['flags'].pop(n['level'], None)
            if kind == 'duplicate':
                s['dup'] = None if n['id'] in answered else {'of': n.get('of'), 'stamp': n['stamp'], 'id': n['id']}
            if kind == 'priority':
                s['prio'] = None if n['id'] in answered else {'from': n.get('from'), 'to': n.get('to'),
                                                              'stamp': n['stamp'], 'id': n['id']}
        for rv in sorted(data['reviews'], key=lambda r: r['epoch']):
            note = by_note.get(rv['note'])
            entry = rv.get('entry_id') if isinstance(rv.get('entry_id'), str) else (note or {}).get('entry_id')
            if not isinstance(entry, str):
                continue
            s = slot(entry)
            s['answers'] += 1
            if rv['epoch'] >= s['last']:
                s['last'], s['last_stamp'] = rv['epoch'], rv['stamp']
                s['last_who'] = str(rv.get('who_label') or rv['who'])
            s['review'] = {'outcome': rv['outcome'], 'stamp': rv['stamp'], 'epoch': rv['epoch'], 'id': rv['id']}
            for f in s['flags'].values():
                if f['id'] == rv['note']:
                    f['answer'] = {'outcome': rv['outcome'], 'stamp': rv['stamp'], 'who': rv['who'],
                                   'who_label': str(rv.get('who_label') or rv['who'])}
        for s in out.values():
            r = s['review']
            s['question'] = bool(r and r['outcome'] == 'question' and r['epoch'] > s['his_last'])
            s['flags'] = sorted(s['flags'].values(), key=lambda f: FLAG_RANK[f['level']])
            del s['his_last']
        return out

    def thread(self, entry_id, links=None, render=None):
        """The notes of ENTRY_ID as threads, oldest first: each of the maintainer's notes with what adds to it (an
        addition to an addition nests under it), the reviews that answer it and their own additions; a revision shows
        as the note's newer text, a withdrawal marks it; reactions as the set on each review. RENDER(text, links) makes
        the text's HTML. Then the timeline: every record and history line, oldest first."""
        data = self.read()
        render = render or (lambda text, _links: None)
        notes = sorted([n for n in data['notes'] if n.get('entry_id') == entry_id], key=lambda r: r['epoch'])
        ids = {n['id'] for n in notes}
        reviews = sorted([r for r in data['reviews'] if r['note'] in ids
                          or (entry_id is not None and r.get('entry_id') == entry_id)], key=lambda r: r['epoch'])
        nodes, order = {}, []

        def node(rec, who):
            item = {'id': rec['id'], 'who': who, 'who_label': 'the maintainer' if who == 'maintainer'
                    else str(rec.get('who_label') or who), 'stamp': rec['stamp'], 'epoch': rec['epoch'],
                    'public_version': rec.get('public_version') or 'not recorded', 'line_version': rec.get('line_version'),
                    'text': rec.get('text') or '', 'html': render(rec.get('text') or '', links), 'children': [],
                    'reviews': [], 'awaiting': False}
            return item
        withdrawn, revised, reactions = {}, {}, {}
        for n in notes:
            kind = n['kind']
            if kind == 'withdrawn':
                withdrawn[n.get('adds_to')] = n
                continue
            if kind == 'revision':
                revised[n.get('adds_to')] = n
                continue
            if kind == 'reaction':
                key = (n.get('on'), n.get('emoji'))
                reactions[key] = n
                continue
            item = node(n, 'maintainer')
            for k in ('kind', 'tags', 'free_tags', 'mentions', 'adds_to', 'field', 'from', 'to', 'of', 'level', 'set', 'why',
                      'issue_type', 'title', 'priority', 'area', 'area_new', 'place', 'worked_in', 'on_finished',
                      'status_seen', 'attachments', 'related_to', 'assessment', 'suggestion_verdict', 'draft', 'action',
                      'as', 'same_as', 'keep', 'comment', 'rationale_verdict', 'rationale_why', 'nebula'):
                if k in n:
                    item[k] = n[k]
            nodes[n['id']] = item
            order.append(item)
        answered = set()
        for rv in reviews:
            item = node(rv, rv['who'])
            item.update({'kind': 'review', 'note': rv['note'], 'outcome': rv['outcome'], 'why': rv.get('why') or '',
                         'did': rv.get('did') or '', 'filed': [str(x) for x in rv.get('filed') or []][:20],
                         'why_html': render(rv.get('why') or '', links), 'reactions': []})
            nodes[rv['id']] = item
            answered.add(rv['note'])
            parent = nodes.get(rv['note'])
            if parent is not None:
                parent['reviews'].append(item)
            else:
                order.append(item)
        for (on, emoji), r in reactions.items():
            target = nodes.get(on)
            if target is not None and target.get('kind') == 'review' and r.get('set') is True:
                target['reactions'].append({'emoji': emoji, 'stamp': r['stamp'], 'id': r['id'],
                                            'answered': r['id'] in answered})
        for target, rec in revised.items():
            if target in nodes:
                nodes[target]['revised'] = {'text': rec.get('text') or '', 'html': render(rec.get('text') or '', links),
                                            'stamp': rec['stamp'], 'id': rec['id']}
        for target, rec in withdrawn.items():
            if target in nodes:
                nodes[target]['withdrawn'] = {'stamp': rec['stamp'], 'id': rec['id']}
        top = []
        for item in order:
            parent = nodes.get(item.get('adds_to')) if item.get('kind') != 'review' else None
            if item['who'] == 'maintainer':
                item['awaiting'] = (needs_review({'kind': item.get('kind'), 'set': item.get('set')})
                                    and item['id'] not in answered and 'withdrawn' not in item)
            if parent is not None and parent is not item:
                parent['children'].append(item)
            else:
                top.append(item)
        timeline = []
        for n in notes:
            timeline.append({'stamp': n['stamp'], 'epoch': n['epoch'], 'source': 'note', 'kind': n['kind'], 'ref': n['id'],
                             'who': 'maintainer', 'public_version': n.get('public_version') or 'not recorded',
                             'text': n.get('text') or n.get('why') or n.get('title') or n.get('comment')
                             or n.get('rationale_why') or ''})
        for rv in reviews:
            timeline.append({'stamp': rv['stamp'], 'epoch': rv['epoch'], 'source': 'review', 'kind': rv['outcome'],
                             'ref': rv['id'], 'who': rv['who'], 'who_label': str(rv.get('who_label') or rv['who']),
                             'public_version': rv.get('public_version') or 'not recorded',
                             'text': rv.get('why') or rv.get('did') or ''})
        for h in data['history']:
            if h['entry_id'] == entry_id:
                timeline.append({'stamp': h['stamp'], 'epoch': h['epoch'], 'source': h['source'], 'ref': str(h.get('ref') or ''),
                                 'text': h.get('text') or '', 'from': h.get('from'), 'to': h.get('to'),
                                 'html': render(h.get('text') or '', links)})
        timeline.sort(key=lambda r: r['epoch'])
        return {'ok': True, 'entry_id': entry_id, 'threads': top, 'timeline': timeline,
                'awaiting': sum(1 for n in nodes.values() if n.get('awaiting')), 'problems': data['problems']}

    def filed(self, links=None, render=None):
        """The new issues filed from the page on no entry, newest first: each with what was written (its type, title,
        text, priority, area, place, tags, attachments, stamp and versions), whether it awaits an answer, and the
        answers to it, oldest first (with what the reviewer filed). RENDER(text, links) makes a text's HTML."""
        data = self.read()
        render = render or (lambda text, _links: None)
        issues = [n for n in data['notes'] if n['kind'] == 'new-issue' and not isinstance(n.get('entry_id'), str)]
        ids = {n['id'] for n in issues}
        answers = {}
        for rv in sorted(data['reviews'], key=lambda r: r['epoch']):
            if rv['note'] in ids:
                answers.setdefault(rv['note'], []).append({
                    'id': rv['id'], 'outcome': rv['outcome'], 'stamp': rv['stamp'], 'epoch': rv['epoch'], 'who': rv['who'],
                    'who_label': str(rv.get('who_label') or rv['who']),
                    'public_version': rv.get('public_version') or 'not recorded', 'why': rv.get('why') or '',
                    'why_html': render(rv.get('why') or '', links), 'did': rv.get('did') or '',
                    'filed': [str(x) for x in rv.get('filed') or []][:20],
                    'entry_id': rv.get('entry_id') if isinstance(rv.get('entry_id'), str) else None})
        out = []
        for n in sorted(issues, key=lambda r: r['epoch'], reverse=True):
            item = {k: n.get(k) for k in ('id', 'stamp', 'epoch', 'issue_type', 'title', 'text', 'priority', 'area',
                                          'area_new', 'worked_in', 'line_version')}
            item.update({'who': 'maintainer', 'public_version': n.get('public_version') or 'not recorded',
                         'place': n.get('place') or {}, 'tags': n.get('tags') or [], 'free_tags': n.get('free_tags') or [],
                         'mentions': n.get('mentions') or [], 'attachments': n.get('attachments') or [],
                         'html': render(n.get('text') or '', links), 'answers': answers.get(n['id'], [])})
            item['awaiting'] = not item['answers']
            out.append(item)
        return {'ok': True, 'filed': out, 'count': len(out), 'awaiting': sum(1 for x in out if x['awaiting']),
                'problems': data['problems']}

    def filed_summary(self):
        """How many new issues were filed from the page, how many of them await an answer, and the newest one's epoch."""
        f = self.filed()
        return {'count': f['count'], 'awaiting': f['awaiting'], 'last': f['filed'][0]['epoch'] if f['filed'] else 0}

    # ---- writing ----
    def file_lock(self):
        """A lock between processes on LOCK_NAME (with the lock inside this process taken by the caller)."""
        class Held:
            def __init__(self, path):
                self.path, self.f = path, None

            def __enter__(self):
                if fcntl is not None:
                    self.f = open(self.path, 'a+b')
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_EX)
                return self

            def __exit__(self, *exc):
                if self.f is not None:
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
                    self.f.close()
        return Held(self.folder / LOCK_NAME)

    def next_id(self, day):
        """MN-<day>-NNN: one more than the highest of that day in edits.jsonl (read under the lock)."""
        top = 0
        try:
            with open(self.folder / EDITS, 'rb') as f:
                for raw in f:
                    m = re.search(rb'"id":\s*"MN-(\d{8})-(\d{3,6})"', raw)
                    if m and m.group(1).decode() == day:
                        top = max(top, int(m.group(2)))
        except FileNotFoundError:
            pass
        return 'MN-%s-%03d' % (day, top + 1)

    def check(self, body, entry, known, tag_ids, status_tags, notes_by_id, reviews_by_id, tag_labels=None):
        """The note BODY made a record without the server's fields, or NoteError. ENTRY: what the server knows of the
        entry it is on ({kind, status, label, priority, severity, finished, since, version}), or None; KNOWN(id): the kind
        of an id ('bug', 'todo') or None."""
        if not isinstance(body, dict):
            raise NoteError(400, 'a note is a JSON object')
        for k in body:
            if k in SERVER_KEYS:
                raise NoteError(400, '%s is filled in by the server, never typed' % k)
        kind = body.get('kind')
        if kind not in KINDS:
            raise NoteError(400, 'kind is one of: %s' % ', '.join(KINDS))
        allowed = set(COMMON_IN) | set(KIND_IN[kind])
        for k in body:
            if k not in allowed:
                raise NoteError(400, '%s is not a field of a %s' % (k, kind))
        rec = {'kind': kind}
        ek, eid = body.get('entry_kind'), body.get('entry_id')
        if kind == 'new-issue' and eid in (None, ''):
            ek = eid = None
        elif kind in NO_ENTRY_KINDS:
            if ek not in (None, '') or eid not in (None, ''):
                raise NoteError(400, 'a %s is on no entry' % kind)
            ek = eid = None
        else:
            if ek not in ('bug', 'todo') or not isinstance(eid, str) or not ANY_ID.match(eid):
                raise NoteError(400, 'entry_kind (bug or todo) and entry_id name the entry')
            if entry is None:
                raise NoteError(404, 'no such entry: %s' % eid)
        rec['entry_kind'], rec['entry_id'] = ek, eid
        text = _clean(body.get('text'), TEXT_MAX, 'the text')
        tags = body.get('tags') if body.get('tags') is not None else []
        if not isinstance(tags, list) or len(tags) > 20 or not all(isinstance(t, str) for t in tags):
            raise NoteError(400, 'tags is a list of tag ids')
        tags = [t for i, t in enumerate(tags) if t not in tags[:i]]
        for t in tags:
            if t not in tag_ids:
                raise NoteError(400, 'no such tag: %s' % t)
        # tags of his own, typed: kept as he wrote them (one line each); one that is a listed tag's label is that tag
        free_in = body.get('free_tags') if body.get('free_tags') is not None else []
        if not isinstance(free_in, list) or len(free_in) > FREE_TAGS_MAX:
            raise NoteError(400, 'free_tags is a list of at most %d tags' % FREE_TAGS_MAX)
        free, by_label = [], {lab.casefold(): i for i, lab in (tag_labels or {}).items()}
        for t in free_in:
            t = ' '.join(_line(t, FREE_TAG_MAX, 'a tag of your own', need=True).split())
            if t.casefold() in by_label:
                if by_label[t.casefold()] not in tags:
                    tags.append(by_label[t.casefold()])
            elif t.casefold() not in [x.casefold() for x in free]:
                free.append(t)
        given = body.get('mentions') if body.get('mentions') is not None else []
        if not isinstance(given, list) or len(given) > 50 or not all(isinstance(x, str) for x in given):
            raise NoteError(400, 'mentions is a list of entry ids')
        for x in given:
            if not known(x):
                raise NoteError(400, 'no such entry to mention: %s' % x)
        mentions = [x for x in given if x != eid]
        mentions += [x for x in mentions_in(text, known, eid) if x not in mentions]
        rec.update({'text': text, 'tags': tags, 'mentions': mentions})
        if free:
            rec['free_tags'] = free
        if kind in ('comment',):
            if not text and not tags and not free:
                raise NoteError(400, 'a comment needs its text or at least one tag')
            if any(t in status_tags for t in tags) and not text:
                raise NoteError(400, 'a status tag (%s) needs the reason in the text'
                                % ', '.join(t for t in tags if t in status_tags))
        if kind in ('question', 'request') and not text:
            raise NoteError(400, 'a %s needs its text' % kind)
        if kind in ('comment', 'request') and body.get('related_to') is not None:
            rec['related_to'] = self.related(body.get('related_to'), known, eid)
        if kind == 'stalemate-answer':
            rec.update(self.stalemate_answer(body, rec, known, eid, status_tags))
        if kind == 'stalemate-nebula':
            rec.update(self.stalemate_nebula(body, known))
        if kind == 'stalemate-run':
            scope = body.get('scope')
            if scope not in STALE_SCOPES:
                raise NoteError(400, 'scope is one of: %s' % ', '.join(STALE_SCOPES))
            ids = body.get('ids') if body.get('ids') is not None else []
            if not isinstance(ids, list) or len(ids) > RUN_IDS_MAX or not all(isinstance(x, str) for x in ids):
                raise NoteError(400, 'ids is a list of at most %d entry ids' % RUN_IDS_MAX)
            ids = list(dict.fromkeys(ids))
            for x in ids:
                if not known(x):
                    raise NoteError(400, 'no such entry: %s' % x)
            if scope == 'ticked' and not ids:
                raise NoteError(400, 'a run of the ticked entries needs the entries (ids)')
            if scope != 'ticked' and ids:
                raise NoteError(400, 'only a run of the ticked entries names its entries')
            rec.update({'scope': scope, 'ids': ids})
        if kind in ('addition', 'revision', 'withdrawn'):
            target = body.get('adds_to')
            if not isinstance(target, str) or (target not in notes_by_id and target not in reviews_by_id):
                raise NoteError(400, 'adds_to names an earlier note or answer of this entry')
            parent = notes_by_id.get(target) or reviews_by_id.get(target)
            parent_entry = parent.get('entry_id') or (notes_by_id.get(parent.get('note')) or {}).get('entry_id')
            if parent_entry != eid:
                raise NoteError(400, 'adds_to names a note of another entry')
            if kind != 'addition' and target not in notes_by_id:
                raise NoteError(400, 'only the maintainer\'s own notes are revised or withdrawn')
            if kind in ('addition', 'revision') and not text:
                raise NoteError(400, 'an %s needs its text' % kind)
            rec['adds_to'] = target
        if kind == 'suggestion':
            field = body.get('field')
            if not isinstance(field, str) or not field:
                raise NoteError(400, 'field names the field')
            if field in TOOL_SET:
                raise NoteError(400, '%s is set by the tools: say it in a comment instead' % field)
            if field not in SUGGEST[ek]:
                raise NoteError(400, '%s is not a field a %s entry takes suggestions for (%s)'
                                % (field, ek, ', '.join(SUGGEST[ek])))
            rec['field'] = field
            rec['from'] = _clean(body.get('from'), 2000, 'from')
            rec['to'] = _clean(body.get('to'), 2000, 'to', need=True)
        if kind == 'duplicate':
            of = body.get('of')
            if not isinstance(of, str) or not known(of):
                raise NoteError(400, 'of names the entry this one is the same as')
            if of == eid:
                raise NoteError(400, 'an entry is not a duplicate of itself')
            rec['of'] = of
        if kind == 'reaction':
            emoji = body.get('emoji')
            emoji = '\u2764\ufe0f' if emoji == '\u2764' else emoji
            if emoji not in REACTIONS:
                raise NoteError(400, 'emoji is one of the reactions')
            on = body.get('on')
            if not isinstance(on, str) or on not in reviews_by_id:
                raise NoteError(400, 'a reaction goes on a reviewer\'s answer (on: its id)')
            rv = reviews_by_id[on]
            rv_entry = rv.get('entry_id') or (notes_by_id.get(rv.get('note')) or {}).get('entry_id')
            if rv_entry != eid:
                raise NoteError(400, 'that answer is on another entry')
            if not isinstance(body.get('set'), bool):
                raise NoteError(400, 'set is true (on) or false (off)')
            rec.update({'on': on, 'emoji': emoji, 'set': body['set']})
        if kind == 'flag':
            if body.get('level') not in FLAG_RANK:
                raise NoteError(400, 'level is one of: %s' % ', '.join(FLAG_RANK))
            if not isinstance(body.get('set'), bool):
                raise NoteError(400, 'set is true (on) or false (off)')
            rec.update({'level': body['level'], 'set': body['set'], 'why': _clean(body.get('why'), WHY_MAX, 'why')})
        if kind == 'priority':
            if body.get('to') not in PRIORITIES:
                raise NoteError(400, 'to is one of: %s' % ', '.join(PRIORITIES))
            if body['to'] == entry.get('priority'):
                raise NoteError(400, 'the entry is %s already' % body['to'])
            rec.update({'from': entry.get('priority') or 'not set', 'to': body['to'],
                        'why': _clean(body.get('why'), WHY_MAX, 'why', need=True)})
        if kind == 'reopen':
            if not entry.get('finished'):
                raise NoteError(409, 'the entry is not finished: there is nothing to reopen')
            rec['why'] = _clean(body.get('why'), WHY_MAX, 'why', need=True)
        if kind == 'new-issue':
            if body.get('issue_type') not in ISSUE_TYPES:
                raise NoteError(400, 'issue_type is one of: %s' % ', '.join(ISSUE_TYPES))
            rec['issue_type'] = body['issue_type']
            rec['title'] = _line(body.get('title'), TITLE_MAX, 'the title', need=True)
            if not text:
                raise NoteError(400, 'a new issue needs what happens (the text)')
            if body.get('priority') not in (None, '') and body['priority'] not in PRIORITIES:
                raise NoteError(400, 'priority is one of: %s' % ', '.join(PRIORITIES))
            rec['priority'] = body.get('priority') or None
            area, new = body.get('area'), body.get('area_new')
            if area not in (None, '') and (not isinstance(area, str) or not AREA_KEY.match(area)):
                raise NoteError(400, 'area is an area key')
            rec['area'] = area or None
            rec['area_new'] = _line(new, 80, 'a new area') or None
            if rec['area'] and rec['area_new']:
                raise NoteError(400, 'an area, or a new area, not both')
            place = body.get('place') if body.get('place') is not None else {}
            if not isinstance(place, dict) or any(k not in PLACE_KEYS for k in place):
                raise NoteError(400, 'place takes: %s' % ', '.join(PLACE_KEYS))
            rec['place'] = {k: _line(place[k], SHORT_MAX, k) for k in PLACE_KEYS if place.get(k)}
            rec['worked_in'] = _line(body.get('worked_in'), 40, 'worked in') or None
        finished = entry and entry.get('finished')
        if finished and kind not in NO_CONFIRM:
            on = body.get('on_finished')
            if not isinstance(on, dict) or on.get('confirmed') is not True:
                raise NoteError(409, 'the entry is %s already: confirm the warning first' % entry['finished'])
            rec['on_finished'] = {'state': entry['finished'], 'since': entry.get('since') or 'not recorded',
                                  'version': entry.get('version') or 'not recorded', 'confirmed': True}
        if entry:
            rec['status_seen'] = {k: entry.get(k) for k in ('status', 'label', 'priority', 'severity') if entry.get(k)}
        return rec

    @staticmethod
    def related(given, known, own):
        """The entries a note links its own one with (the Related to... tag): a list of other entries the trackers have."""
        if not isinstance(given, list) or not given or len(given) > 20 or not all(isinstance(x, str) for x in given):
            raise NoteError(400, 'related_to is a list of 1 to 20 entry ids')
        out = list(dict.fromkeys(given))
        for x in out:
            if x == own:
                raise NoteError(400, 'an entry is not related to itself')
            if not known(x):
                raise NoteError(400, 'no such entry to relate to: %s' % x)
        return out

    def stalemate_answer(self, body, rec, known, eid, status_tags):
        """The stalemate-answer fields of BODY (REC: the common fields already checked: text, tags, free tags). The
        assessment it answers (its stamp, suggestion kind and verdict); the suggestion agreed with (the note draft he
        posts: its kind, tags, text, the entry it is the same as or related to, the area, the priority, which draft it
        was, and the proposal it stands for, ACTION {kind, target, check}: the kind, the entry or the work's line it
        targets, the check, so an agreed proposal is a decision with its kind and target) or disagreed with; his own
        verdict on the rationale and why; his comment; the nebula named."""
        out = {}
        a = body.get('assessment')
        if not isinstance(a, dict) or set(a) - {'assessed', 'suggestion', 'verdict'}:
            raise NoteError(400, 'assessment names what it answers: {assessed, suggestion, verdict}')
        if a.get('suggestion') not in STALE_ACTIONS:
            raise NoteError(400, 'assessment.suggestion is one of: %s' % ', '.join(STALE_ACTIONS))
        if a.get('verdict') not in STALE_VERDICTS:
            raise NoteError(400, 'assessment.verdict is one of: %s' % ', '.join(STALE_VERDICTS))
        out['assessment'] = {'assessed': _line(a.get('assessed'), 80, 'assessment.assessed (its stamp)', need=True),
                             'suggestion': a['suggestion'], 'verdict': a['verdict']}
        sv, rv = body.get('suggestion_verdict'), body.get('rationale_verdict')
        if sv not in (None, 'agree', 'disagree') or rv not in (None, 'agree', 'disagree'):
            raise NoteError(400, 'suggestion_verdict and rationale_verdict are agree or disagree')
        if sv is None and rv is None:
            raise NoteError(400, 'an answer says agree or disagree to the suggestion, to the rationale, or to both')
        why = _clean(body.get('rationale_why'), WHY_MAX, 'rationale_why')
        if why and rv is None:
            raise NoteError(400, 'rationale_why goes with rationale_verdict')
        out.update({'suggestion_verdict': sv, 'rationale_verdict': rv, 'rationale_why': why,
                    'comment': _clean(body.get('comment'), TEXT_MAX, 'the comment')})
        draft_keys = ('draft', 'action', 'as', 'same_as', 'keep', 'related_to', 'area', 'priority')
        tags, text = rec['tags'], rec['text']
        if sv == 'agree':
            if body.get('draft') not in STALE_DRAFTS:
                raise NoteError(400, 'draft is one of: %s' % ', '.join(STALE_DRAFTS))
            act = body.get('action')
            if act is not None:
                if not isinstance(act, dict) or set(act) - {'kind', 'target', 'check'} or act.get('kind') not in STALE_ACTIONS:
                    raise NoteError(400, 'action is the proposal agreed with: {kind (%s), target, check}' % ', '.join(STALE_ACTIONS))
                out['action'] = {'kind': act['kind'],
                                 'target': _line(act.get('target'), SHORT_MAX, 'action.target (an entry or the work)') or None,
                                 'check': _line(act.get('check'), SHORT_MAX, 'action.check') or None}
            if body.get('as') not in ('comment', 'request'):
                raise NoteError(400, 'as is the note kind of the draft: comment or request')
            if not text and not tags and not rec.get('free_tags'):
                raise NoteError(400, 'the draft agreed with needs its text or at least one tag')
            if any(t in status_tags for t in tags) and not text:
                raise NoteError(400, 'a status tag (%s) needs the reason in the text'
                                % ', '.join(t for t in tags if t in status_tags))
            if body['as'] == 'request' and not text:
                raise NoteError(400, 'a request needs its text')
            out.update({'draft': body['draft'], 'as': body['as']})
            if 'same-as' in tags:
                of = body.get('same_as')
                if not isinstance(of, str) or not known(of):
                    raise NoteError(400, 'same_as names the entry this one is the same as')
                if of == eid:
                    raise NoteError(400, 'an entry is not a duplicate of itself')
                out['same_as'] = of
                keep = body.get('keep') if body.get('keep') not in (None, '') else 'other'
                if keep not in STALE_KEEPS:
                    raise NoteError(400, 'keep is one of: %s' % ', '.join(STALE_KEEPS))
                out['keep'] = keep
            elif body.get('same_as') not in (None, ''):
                raise NoteError(400, 'same_as goes with the same-as tag')
            elif body.get('keep') not in (None, ''):
                raise NoteError(400, 'keep goes with the same-as tag')
            if (body['draft'] == 'swapped') != (out.get('keep') == 'this'):
                raise NoteError(400, 'the swapped draft keeps this entry (keep: this), and only it does')
            if 'related-to' in tags:
                out['related_to'] = self.related(body.get('related_to'), known, eid)
            elif body.get('related_to') not in (None, []):
                raise NoteError(400, 'related_to goes with the related-to tag')
            area = body.get('area')
            if area not in (None, '') and (not isinstance(area, str) or not AREA_KEY.match(area)):
                raise NoteError(400, 'area is an area key')
            if area:
                out['area'] = area
            if body.get('priority') not in (None, ''):
                if body['priority'] not in PRIORITIES:
                    raise NoteError(400, 'priority is one of: %s' % ', '.join(PRIORITIES))
                out['priority'] = body['priority']
        else:
            for k in draft_keys:
                if body.get(k) not in (None, '', []):
                    raise NoteError(400, '%s is the draft agreed with: it goes with suggestion_verdict agree' % k)
            if tags or rec.get('free_tags') or text:
                raise NoteError(400, 'the draft (its text and tags) goes with suggestion_verdict agree; say why in comment')
        nebula = body.get('nebula')
        if nebula not in (None, ''):
            if not isinstance(nebula, str) or not NEBULA_ID.match(nebula):
                raise NoteError(400, 'nebula is a nebula id (NEB-...)')
            out['nebula'] = nebula
        return out

    @staticmethod
    def stalemate_nebula(body, known):
        """The stalemate-nebula fields: the nebula, his answer (rehome every member under the umbrella, the members he
        picked, or disagree), the members it covers, the umbrella, his comment."""
        nebula = body.get('nebula')
        if not isinstance(nebula, str) or not NEBULA_ID.match(nebula):
            raise NoteError(400, 'nebula is a nebula id (NEB-...)')
        if body.get('answer') not in STALE_NEBULA_ANSWERS:
            raise NoteError(400, 'answer is one of: %s' % ', '.join(STALE_NEBULA_ANSWERS))
        members = body.get('members') if body.get('members') is not None else []
        if not isinstance(members, list) or len(members) > 500 or not all(isinstance(x, str) for x in members):
            raise NoteError(400, 'members is a list of entry ids')
        members = list(dict.fromkeys(members))
        for x in members:
            if not known(x):
                raise NoteError(400, 'no such entry: %s' % x)
        if body['answer'] != 'disagree' and not members:
            raise NoteError(400, 'a rehoming names the members it rehomes')
        umbrella = body.get('umbrella')
        if umbrella not in (None, '') and (not isinstance(umbrella, str) or not known(umbrella)):
            raise NoteError(400, 'umbrella names an entry the trackers have')
        comment = _clean(body.get('comment'), TEXT_MAX, 'the comment')
        return {'nebula': nebula, 'answer': body['answer'], 'members': members, 'umbrella': umbrella or None, 'comment': comment}

    def stalemate(self):
        """The maintainer's answers in the stalemate review, as the page and the server need them: 'entries' {entry id:
        his answers on it, oldest first}, 'nebulae' {nebula id: his answers on it, oldest first} and 'runs' (his run
        requests, oldest first). Each with its note id, stamp and epoch, what it said, and whether a reviewer answered
        it (the outcome of the newest answer). A withdrawn note does not count."""
        data = self.read()
        reviewed = {}
        for rv in sorted(data['reviews'], key=lambda r: r['epoch']):
            reviewed[rv['note']] = {'outcome': rv['outcome'], 'stamp': rv['stamp'], 'id': rv['id']}
        withdrawn = {n['adds_to'] for n in data['notes'] if n['kind'] == 'withdrawn' and isinstance(n.get('adds_to'), str)}
        out = {'entries': {}, 'nebulae': {}, 'runs': []}
        for n in sorted(data['notes'], key=lambda r: r['epoch']):
            kind = n['kind']
            if kind not in ('stalemate-answer', 'stalemate-nebula', 'stalemate-run') or n['id'] in withdrawn:
                continue
            item = {'id': n['id'], 'stamp': n['stamp'], 'epoch': n['epoch'], 'review': reviewed.get(n['id'])}
            if kind == 'stalemate-answer' and isinstance(n.get('entry_id'), str):
                for k in ('assessment', 'suggestion_verdict', 'draft', 'action', 'as', 'tags', 'free_tags', 'text', 'same_as',
                          'keep', 'related_to', 'area', 'priority', 'comment', 'rationale_verdict', 'rationale_why', 'nebula'):
                    if n.get(k) not in (None, '', []):
                        item[k] = n[k]
                out['entries'].setdefault(n['entry_id'], []).append(item)
            elif kind == 'stalemate-nebula' and isinstance(n.get('nebula'), str):
                item.update({k: n.get(k) for k in ('answer', 'members', 'umbrella', 'comment')})
                out['nebulae'].setdefault(n['nebula'], []).append(item)
            elif kind == 'stalemate-run':
                item.update({'scope': n.get('scope'), 'ids': n.get('ids') or [], 'text': n.get('text') or ''})
                out['runs'].append(item)
        return out

    def add(self, body, entry=None, known=lambda _x: None, now=None, uploads=()):
        """Append the maintainer's note BODY (see check) and return the record as written: its id (numbered per day),
        stamp and epoch, who ("maintainer": the page's route), the versions, and the attachments of the staged UPLOADS
        (their ids, from stage()) moved under attachments/<id>/."""
        data = self.read()
        tag_ids = {t['id'] for t in data['tags']}
        status_tags = {t['id'] for t in data['tags'] if t['status']}
        notes_by_id = {n['id']: n for n in data['notes']}
        reviews_by_id = {r['id']: r for r in data['reviews']}
        rec = self.check(body, entry, known, tag_ids, status_tags, notes_by_id, reviews_by_id,
                         {t['id']: t['label'] for t in data['tags']})
        staged = list(body.get('uploads') or []) if isinstance(body, dict) else []
        if not isinstance(staged, list) or len(staged) > UPLOADS_PER_NOTE or not all(isinstance(x, str) for x in staged):
            raise NoteError(400, 'uploads is a list of at most %d upload ids' % UPLOADS_PER_NOTE)
        staged = [x for i, x in enumerate(staged) if x not in staged[:i]]
        found = [self.staged(x) for x in staged]
        if rec['kind'] in ('reaction', 'flag', 'withdrawn') and found:
            raise NoteError(400, 'a %s takes no attachments' % rec['kind'])
        with self.lock, self.file_lock():
            epoch = time.time() if now is None else float(now)
            stamp, day = stamp_of(epoch, self.zone)
            out = {'format': NOTE_FORMAT, 'id': self.next_id(day), 'stamp': stamp, 'epoch': round(epoch, 3),
                   'who': 'maintainer'}
            out.update(rec)
            out.update(self.versions.now())
            if found:
                out['attachments'] = self.keep(out['id'], found)
            line = json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n'
            with open(self.folder / EDITS, 'a', encoding='utf-8', newline='\n') as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
        return out

    # ---- attachments ----
    def stage(self, chunks, name, now=None):
        """Keep an upload (CHUNKS: its bytes in pieces) in the incoming folder until a note takes it: {upload, sha256,
        size, type, ext, name}; refused when it is too large or of a type not taken."""
        name = os.path.basename(str(name or 'file').replace('\\', '/'))[:120] or 'file'
        inc = self.folder / ATTACH / INCOMING
        inc.mkdir(parents=True, exist_ok=True)
        self.tidy(now)
        upload = secrets.token_hex(12)
        part = inc / (upload + '.part')
        digest, size, head = hashlib.sha256(), 0, b''
        try:
            with open(part, 'xb') as f:
                for piece in chunks:
                    size += len(piece)
                    if size > UPLOAD_MAX:
                        raise NoteError(413, 'an attachment is at most %d MB' % (UPLOAD_MAX >> 20))
                    if len(head) < 64:
                        head += piece[:64 - len(head)]
                    digest.update(piece)
                    f.write(piece)
            if not size:
                raise NoteError(400, 'the file is empty')
            kind = media_type(head, name)
            if kind is None:
                raise NoteError(415, 'not a picture, a clip or a text file the notes take (png, jpg, webp, gif, mp4, '
                                     'webm, mkv, mov, txt, log, md, json, csv)')
            if kind[1].startswith('text/') or kind[1] == 'application/json':
                try:
                    part.read_bytes().decode('utf-8')
                except UnicodeDecodeError:
                    raise NoteError(415, 'a text file is UTF-8')
        except NoteError:
            self.set_aside(part)
            raise
        info = {'upload': upload, 'sha256': digest.hexdigest(), 'size': size, 'type': kind[1], 'ext': kind[0],
                'name': name}
        (inc / (upload + '.json')).write_text(json.dumps(info), encoding='utf-8', newline='\n')
        return info

    def staged(self, upload):
        if not re.match(r'^[0-9a-f]{24}$', upload or ''):
            raise NoteError(400, 'no such upload: %s' % upload)
        inc = self.folder / ATTACH / INCOMING
        try:
            info = json.loads((inc / (upload + '.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise NoteError(400, 'no such upload (or it was already taken): %s' % upload)
        if not (inc / (upload + '.part')).is_file():
            raise NoteError(400, 'no such upload (or it was already taken): %s' % upload)
        return info

    def keep(self, note_id, found):
        """Move the staged uploads FOUND under attachments/<NOTE_ID>/ as <n>-<sha256[:16]>.<ext>; their list."""
        inc = self.folder / ATTACH / INCOMING
        home = self.folder / ATTACH / note_id
        home.mkdir(parents=True, exist_ok=True)
        out = []
        for n, info in enumerate(found, 1):
            stored = '%d-%s.%s' % (n, info['sha256'][:16], info['ext'])
            os.replace(inc / (info['upload'] + '.part'), home / stored)
            os.replace(inc / (info['upload'] + '.json'), home / (stored + '.upload.json'))
            out.append({'sha256': info['sha256'], 'size': info['size'], 'type': info['type'],
                        'stored': '%s/%s/%s' % (ATTACH, note_id, stored), 'name': info['name']})
        return out

    def set_aside(self, path):
        """An upload not taken: moved into the incoming folder's set-aside folder (nothing here is ever deleted)."""
        if path.exists():
            aside = path.parent / 'set-aside'
            aside.mkdir(exist_ok=True)
            os.replace(path, aside / path.name)

    def tidy(self, now=None):
        """Uploads no note took within INCOMING_TTL go to the set-aside folder."""
        now = time.time() if now is None else now
        inc = self.folder / ATTACH / INCOMING
        for p in inc.glob('*.part'):
            try:
                if p.stat().st_mtime < now - INCOMING_TTL:
                    self.set_aside(p)
                    meta = p.with_suffix('.json')
                    if meta.exists():
                        self.set_aside(meta)
            except OSError:
                pass

    def attachment(self, note_id, stored):
        """(path, type) of an attachment of a note, or None: only a name a note's own list holds."""
        if not NOTE_ID.match(note_id or '') or not re.match(r'^\d{1,2}-[0-9a-f]{16}\.[a-z0-9]{2,4}$', stored or ''):
            return None
        for n in self.read()['notes']:
            if n['id'] == note_id:
                for a in n.get('attachments') or []:
                    if a.get('stored') == '%s/%s/%s' % (ATTACH, note_id, stored):
                        path = self.folder / ATTACH / note_id / stored
                        return (path, a.get('type') or 'application/octet-stream') if path.is_file() else None
        return None


def entry_brief(row):
    """What a note needs to know of an entry, from its table row: its status and words, priority and severity, and
    whether (and since when, in which version) it is finished."""
    if not row:
        return None
    labels = {'done': 'Done', 'fixed': 'Fixed', 'closed': 'Closed'}
    finish = row.get('finish') or {}
    prio = row.get('prio')
    return {'kind': row.get('kind'), 'status': row.get('status'), 'label': row.get('status_text') or row.get('status'),
            'priority': PRIORITIES[prio] if isinstance(prio, int) and 0 <= prio < len(PRIORITIES) else None,
            'severity': row.get('prio_text') if row.get('kind') == 'bug' else None,
            'finished': labels.get(row.get('status')),
            'since': finish.get('at'), 'version': finish.get('version') or (finish.get('builds') or [None])[0],
            'area': row.get('area')}
