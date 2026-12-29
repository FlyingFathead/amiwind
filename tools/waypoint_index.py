# SPDX-License-Identifier: GPL-3.0-only
"""The index of a folder of waypoint files (index.txt): which route each .awpoint file is, by id, title and ends.

One index per folder, in the same folder as its .awpoint files (the Toolkit Map's saved paths, the example routes,
the game's waypoints/). Plain ASCII with line feeds, so the Amiga reads it as it is:

    # awpoint index v1
    r001<TAB>seyda_neen_to_balmora.awpoint<TAB>Seyda Neen to Balmora<TAB>Seyda Neen<TAB>Balmora<TAB><TAB>9120 units ...
    r002<TAB>seyda_neen_to_balmora_2.awpoint<TAB>Seyda Neen to Balmora<TAB>Seyda Neen<TAB>Balmora<TAB>r001<TAB>...

The first line is "# awpoint index v1"; other lines that start with # are comments, empty lines are passed by. One
route a line, seven fields separated by a TAB, in this order:

    id           r001, r002 ... in that folder, never reused (the next one is one above the highest in the file);
                 r900001 and up only in a generated folder (one with a queue.txt beside its index: the links
                 tools/route_links.py writes to walk), which holds no other, so a generated walk is never credited
                 to a route of the map by its id
    file         the file's name with its .awpoint: a to z, 0 to 9 and _, at most 30 characters (classic FFS)
    title        the route's title (at most 80 characters)
    from, to     the places at its two ends, or empty (at most 64 characters each)
    replaces     the id of the route this one revises, or empty
    description  what it is (at most 256 characters), or empty

A line is at most 512 bytes. Fields hold no TAB or line feed and only printable ASCII: the writer puts a space for
a TAB, a line feed or another control character, and a letter's plain form for an accented one (anything else
becomes ?). A changed route saved again is a new file (NAME_2, NAME_3 ...) with a new id whose replaces names the
old one; nothing is overwritten or taken out. Lookup by id is exact, by file name (with or without .awpoint) exact,
by title the newest line with that title that no other line replaces.

A route taken off the map (retired, the Toolkit Map's Retire) keeps its line, so no id is reused and what replaces it
still names it; its file is moved into the folder's retired/ and a comment line says so, a later one when it is put
back (the newest of an id decides, retired()):

    # retired<TAB>r253<TAB>loop_east.awpoint<TAB>retired/loop_east.awpoint<TAB>UTC<TAB>who<TAB>why
    # put back<TAB>r253<TAB>loop_east.awpoint<TAB>UTC<TAB>who

    python3 tools/waypoint_index.py check FOLDER     (the problems, exit 1 when there are any)
    python3 tools/waypoint_index.py list FOLDER
"""
import argparse
import errno
import os
import re
import sys
import unicodedata
from pathlib import Path

HEADER = '# awpoint index v1'
INDEX = 'index.txt'
FIELDS = ('id', 'file', 'title', 'from', 'to', 'replaces', 'description')
EXT = '.awpoint'
NAME_MAX = 30                           # classic FFS: a file name of at most 30 characters (docs/ASSET_CENSUS.md)
STEM_MAX = NAME_MAX - len(EXT)          # 22
FIELD_MAX = {'title': 80, 'from': 64, 'to': 64, 'description': 256}
LINE_MAX = 512
SUFFIX_MAX = 999                        # NAME_2 ... NAME_999
ID = re.compile(r'^r([0-9]{3,6})$')
# ids from RESERVED_FROM up belong to generated folders only (tools/route_links.py's queue of links to walk, marked by
# its QUEUE_MARK list): a folder of the maintainer's routes never holds one, so a walk of a generated route can never
# be credited to a route of the map by its id
RESERVED_FROM = 900000
QUEUE_MARK = 'queue.txt'
FILE = re.compile(r'^[a-z0-9_]{1,%d}\%s$' % (STEM_MAX, EXT))
DEFAULT_STEM = 'route'
RETIRED = 'retired'                     # the subfolder a retired route's file is moved into (never removed)
RETIRED_MARK = '# retired'              # a comment line: the route of that id is retired (its file in RETIRED/)
BACK_MARK = '# put back'                # a comment line: the route of that id is back in the folder


PLAIN = str.maketrans({'\u2018': "'", '\u2019': "'", '\u02bc': "'", '\u201c': '"', '\u201d': '"', '\u2013': '-',
                       '\u2014': '-'})


def ascii_text(value):
    """VALUE as one line of printable ASCII: an accented letter's plain form, typographic quotes and dashes as ' " -,
    a space for a TAB, a line feed or another control character, ? for anything else; runs of spaces made one, the
    ends trimmed (amiwind-toolkit/map-core.js asciiText does the same)."""
    text = unicodedata.normalize('NFKD', str(value).translate(PLAIN))
    out = []
    for ch in text:
        if unicodedata.combining(ch):
            continue
        o = ord(ch)
        out.append(ch if 32 <= o < 127 else ' ' if o < 32 or o == 127 or ch.isspace() else '?')
    return re.sub(' +', ' ', ''.join(out)).strip()


def field(name, value):
    """VALUE cleaned for field NAME (ascii_text), cut to its length."""
    text = ascii_text('' if value is None else value)
    most = FIELD_MAX.get(name)
    return text[:most].rstrip() if most else text


def slug(title):
    """The file name a route of TITLE is saved under: lower case a to z, 0 to 9 and _, the stem cut to 22 characters
    so the name with .awpoint fits classic FFS's 30 ("Seyda Neen to Balmora" -> seyda_neen_to_balmora.awpoint).
    Apostrophes go (Ald'ruhn -> aldruhn); an empty title gives route.awpoint."""
    text = ascii_text(title or '').lower().replace("'", '')
    stem = re.sub('[^a-z0-9]+', '_', text).strip('_')[:STEM_MAX].rstrip('_')
    return (stem or DEFAULT_STEM) + EXT


def with_suffix(file, n):
    """FILE with _N before .awpoint (N >= 2), its stem cut so the name stays within 30 characters; FILE itself for 1."""
    if n == 1:
        return file
    stem, suffix = file[:-len(EXT)], '_%d' % n
    return stem[:STEM_MAX - len(suffix)].rstrip('_') + suffix + EXT


def free_file(folder, rows, title):
    """The first name for a route of TITLE that neither an index line nor a file in FOLDER holds: slug(title), then
    NAME_2, NAME_3 ..."""
    taken = {r['file'] for r in rows}
    base = slug(title)
    for n in range(1, SUFFIX_MAX + 1):
        name = with_suffix(base, n)
        if name not in taken and not (Path(folder) / name).exists():
            return name
    raise ValueError('%s and its %d numbered names are all taken' % (base, SUFFIX_MAX))


def read(folder):
    """The index of FOLDER: [{id, file, title, from, to, replaces, description, line}] in the file's order; [] when
    there is none. Raises ValueError naming the line on a file that is not an index."""
    path = Path(folder) / INDEX
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return []
    try:
        text = data.decode('ascii')
    except UnicodeDecodeError:
        raise ValueError('%s is not plain ASCII' % INDEX) from None
    lines = text.split('\n')
    if lines[0].rstrip('\r') != HEADER:
        raise ValueError('%s line 1: the first line is "%s"' % (INDEX, HEADER))
    rows = []
    for n, line in enumerate(lines[1:], 2):
        line = line.rstrip('\r')
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) != len(FIELDS):
            raise ValueError('%s line %d: %d fields, an index line has %d (%s) separated by a TAB'
                             % (INDEX, n, len(parts), len(FIELDS), ', '.join(FIELDS)))
        row = dict(zip(FIELDS, parts))
        row['line'] = n
        rows.append(row)
    return rows


def number(row_id):
    m = ID.match(row_id or '')
    return int(m.group(1)) if m else None


def next_id(rows):
    """The id after the highest in ROWS (r001 for none): ids are never reused."""
    return 'r%03d' % (max([number(r['id']) or 0 for r in rows] or [0]) + 1)


def reserved(row_id):
    """True for an id of the range reserved for generated folders (RESERVED_FROM and above)."""
    n = number(row_id)
    return n is not None and n >= RESERVED_FROM


def reserved_id(k):
    """The K-th id (1 and up) of a generated folder: r900001 ..."""
    if not 1 <= k < 10 ** 6 - RESERVED_FROM:
        raise ValueError('a generated folder holds ids r%d to r999999' % (RESERVED_FROM + 1))
    return 'r%d' % (RESERVED_FROM + k)


def generated(folder):
    """True when FOLDER is a generated one (it holds QUEUE_MARK)."""
    return (Path(folder) / QUEUE_MARK).is_file()


def line_of(row):
    """ROW as its index line (no line feed)."""
    return '\t'.join(row[k] for k in FIELDS)


def current(rows):
    """The ROWS no other row replaces (the routes as they are now)."""
    replaced = {r['replaces'] for r in rows if r['replaces']}
    return [r for r in rows if r['id'] not in replaced]


def find(rows, key):
    """The row KEY names: an id (exact), a file name with or without .awpoint (exact), or a title (the newest row of
    that title no other row replaces; the newest of that title when every one is replaced); None for no such row."""
    key = (key or '').strip()
    if not key:
        return None
    if ID.match(key):
        return next((r for r in rows if r['id'] == key), None)
    name = key if key.endswith(EXT) else key + EXT
    hit = next((r for r in rows if r['file'] == name), None)
    return hit or find_title(rows, key)


def find_title(rows, title):
    """The row of TITLE (compared as written into the index, case not counted): the newest no other row replaces, or
    the newest of that title when every one is replaced; None for none."""
    title = field('title', title or '').casefold()
    same = [r for r in rows if title and r['title'].casefold() == title]
    if not same:
        return None
    now = current(rows)
    live = [r for r in same if r in now] or same
    return max(live, key=lambda r: number(r['id']) or 0)


# THE WRITERS' OWN FILES (private_part to create_file). A writer stages each file in a temporary file of its own and
# takes nothing away that is not its own: it knows its file by its identity (device and inode, taken from its own open
# descriptor when it made it) and by its bytes, reads it back through its name before it gives it a name or moves it
# into place, and again after, and takes a name away only while that name is still its file holding exactly what it
# wrote, or, for a write cut short before its last byte reached the file, a start of it (what that leaves). A file
# that is not (another writer's put at that name, or this one with bytes another writer wrote into it in place, or cut
# short after every byte of it was flushed) is never taken away, given a name or moved into place: the write stops
# with ForeignFile, which names every path it left as it was.
# LIMITATION, ONE WRITER AT A TIME: a folder these tools write into (the Map's saved folder, the waypoint library, the
# release file list beside it) is one writer's while it writes. Nothing here locks it: another writer there at the same
# time is caught only where this one looks (each read-back, each check before a name is taken away), never prevented,
# and between a look and the step after it (a link, a move, an unlink) it can still change a file unseen.
PART_TRIES = 1000                       # the names a writer tries for its own temporary file (private_part)
# the errors of os.link that say the file system gives a file one name only, the one case create_file falls back on
LINK_UNSUPPORTED = frozenset(e for e in (getattr(errno, n, None) for n in ('EPERM', 'ENOTSUP', 'EOPNOTSUPP', 'ENOSYS'))
                             if e is not None)
NOFOLLOW = getattr(os, 'O_NOFOLLOW', 0)
BINARY = getattr(os, 'O_BINARY', 0)


class ForeignFile(ValueError):
    """A file this writer did not write where it staged or published its own: nothing is taken away, given a name or a
    line; KEPT: the paths left as they are."""

    def __init__(self, what, kept):
        self.kept = [str(p) for p in kept]
        super().__init__('%s: another writer\'s file, left as it is: %s' % (what, ', '.join(self.kept)))


def file_id(st):
    """The identity of a file by its stat: its device and inode."""
    return (st.st_dev, st.st_ino)


def holds(path, ident, data):
    """True when PATH, read through its own name (a link not followed), is the file IDENT and holds exactly DATA."""
    try:
        fd = os.open(path, os.O_RDONLY | NOFOLLOW | BINARY)
    except OSError:
        return False
    with os.fdopen(fd, 'rb') as f:
        return file_id(os.fstat(f.fileno())) == ident and f.read(len(data) + 1) == data


def take_away(path, ident, data, cut=False):
    """PATH taken away while it still is this writer's own file IDENT holding exactly DATA, read through its name (a
    link not followed): a write that was finished (every byte of DATA flushed to the file) and failed after it (at its
    sync, its close, the move or the link). With CUT, for a write cut off before its last byte reached the file, a
    start of DATA will do (what that leaves). Left as it is otherwise: another writer's file at that name, this file
    holding other bytes (another writer's, written in place; after a finished write a start of DATA too: that it was
    cut short is no write of this writer's), or one it cannot read as a file: its path returned then, None when taken
    away or not there."""
    try:
        fd = os.open(path, os.O_RDONLY | NOFOLLOW | BINARY)
    except FileNotFoundError:
        return None
    except OSError:
        return str(path)
    with os.fdopen(fd, 'rb') as f:
        got = f.read(len(data) + 1)
        own = file_id(os.fstat(f.fileno())) == ident and (data.startswith(got) if cut else got == data)
    if not own:
        return str(path)
    os.unlink(path)
    return None


def private_part(path):
    """A temporary file of this writer's own beside PATH, (its open binary file, its path): .NAME.PID.N.part, made by
    an exclusive create, so a file there under that name (another writer's, or one a write cut off left) is never
    opened, cut short or taken over: the next N is tried."""
    path = Path(path)
    for n in range(PART_TRIES):
        part = path.with_name('.%s.%d.%d.part' % (path.name, os.getpid(), n))
        try:
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o644)
        except FileExistsError:
            continue
        return os.fdopen(fd, 'wb'), part
    raise FileExistsError('%s: no free name for a temporary file beside it' % path)


def write_through(f, path, data, what):
    """DATA written into F, this writer's own new file PATH (its descriptor open), synced and read back through PATH:
    PATH's identity. A file that is no longer this writer's at PATH (another writer's put there, or other bytes in it)
    is ForeignFile and is kept. A write that fails takes away PATH only while it is this writer's file (take_away):
    holding a start of DATA when it failed before every byte was flushed (a write cut short), and exactly DATA when it
    failed after (at the sync or the close), where a file holding anything else, a start of DATA included, is no longer
    the one it wrote; ForeignFile with PATH kept and named otherwise."""
    ident = file_id(os.fstat(f.fileno()))
    flushed = False
    try:
        with f:
            f.write(data)
            f.flush()
            flushed = True   # every byte of DATA handed to the file: from here only DATA whole is this writer's file
            os.fsync(f.fileno())
    except BaseException as error:
        kept = take_away(path, ident, data, cut=not flushed)
        if kept:
            raise ForeignFile('%s: %s, and the file there is not the one it wrote' % (what, error), [kept]) from error
        raise
    if not holds(path, ident, data):
        raise ForeignFile('%s: the file there is not the one written' % what, [path])
    return ident


def write_private(path, data):
    """DATA in a finished temporary file of this writer's own beside PATH (private_part), read back through its name:
    (its path, its identity). A write that fails (a full disk) takes away that temporary file, and only while its name
    is still this writer's file holding what it wrote (write_through); ForeignFile, the file kept, when it is not."""
    f, part = private_part(path)
    return part, write_through(f, part, data, '%s: its temporary file' % path)


def replace_file(path, data):
    """DATA as the file PATH, whole or not at all: a finished temporary file of this writer's own (write_private)
    moved over PATH in one step, then PATH read back. A cut-off write leaves PATH as it was and no file of its own."""
    part, ident = write_private(path, data)
    try:
        os.replace(part, path)
    except BaseException as error:
        kept = take_away(part, ident, data)
        if kept:
            raise ForeignFile('%s: %s, and its temporary file is not the one it wrote' % (path, error), [kept]) \
                from error
        raise
    if not holds(path, ident, data):
        raise ForeignFile('%s: the file moved into place is not the one written' % path, [path])


def create_file(path, data):
    """DATA as the new file PATH, whole or not at all, and never over a file there: its identity. A finished temporary
    file of this writer's own (write_private) is linked as PATH, which fails when PATH is there (one that came after
    this writer looked: its bytes are kept, FileExistsError), then its temporary name taken away and PATH read back.
    Only where the file system gives a file one name (os.link fails with LINK_UNSUPPORTED) is PATH made by an exclusive
    create and written (write_through); any other failure of the link stops the write. ForeignFile, with every path it
    left, when a file there is not the one this writer wrote."""
    path = Path(path)
    part, ident = write_private(path, data)
    linked = False
    try:
        os.link(part, path)
        linked = True
    except OSError as error:
        kept = take_away(part, ident, data)
        if kept:
            raise ForeignFile('%s: %s, and its temporary file is not the one it wrote' % (path, error), [kept]) \
                from error
        if isinstance(error, FileExistsError) or error.errno not in LINK_UNSUPPORTED:
            raise
    if linked:
        kept = take_away(part, ident, data)
        if kept or not holds(path, ident, data):
            raise ForeignFile('%s: the file given its name is not the one written' % path, [path] + ([kept] if kept
                                                                                                 else []))
        return ident
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | BINARY, 0o644)   # one name only: made here, exclusively
    return write_through(os.fdopen(fd, 'wb'), path, data, str(path))


def add(folder, path_file, title, frm=None, to=None, replaces=None, desc=None):
    """The line for the route file PATH_FILE (already written into FOLDER) added to FOLDER's index, which is made when
    there is none: the new row. Refused (ValueError): a name that is not a waypoint file name, a file that is not in
    FOLDER, a file or an id the index holds already, a replaces that names no line. The index is written whole or not
    at all (replace_file): a write cut off leaves it as it was, and no temporary file of its own."""
    folder = Path(folder)
    name = Path(path_file).name
    if not FILE.match(name):
        raise ValueError('%s: a waypoint file is named with a to z, 0 to 9 and _, at most %d characters with its %s'
                         % (name, NAME_MAX, EXT))
    if not (folder / name).is_file():
        raise ValueError('%s is not in %s: the route is written first, then its line' % (name, folder))
    rows = read(folder)
    if any(r['file'] == name for r in rows):
        raise ValueError('%s has a line in the index already (%s)' % (name, find(rows, name)['id']))
    replaces = (replaces or '').strip()
    if replaces and not any(r['id'] == replaces for r in rows):
        raise ValueError('replaces %s: the index has no such id' % replaces)
    rid = next_id(rows)
    if generated(folder) and not reserved(rid):
        rid = reserved_id(1)
    row = {'id': rid, 'file': name, 'title': field('title', title) or name[:-len(EXT)],
           'from': field('from', frm), 'to': field('to', to), 'replaces': replaces,
           'description': field('description', desc)}
    if any(r['id'] == row['id'] for r in rows):
        raise ValueError('%s is in the index already' % row['id'])
    if reserved(row['id']) and not generated(folder):
        raise ValueError('%s: ids from r%d up are for generated folders only (a %s beside the index)'
                         % (row['id'], RESERVED_FROM, QUEUE_MARK))
    line = line_of(row)
    if len(line.encode('ascii')) > LINE_MAX:
        raise ValueError('the line for %s is over %d bytes' % (name, LINE_MAX))
    path = folder / INDEX
    old = path.read_text(encoding='ascii') if path.exists() else HEADER + '\n'
    text = old + ('' if old.endswith('\n') else '\n') + line + '\n'
    replace_file(path, text.encode('ascii'))
    row['line'] = text.count('\n')
    return row


def retired(folder):
    """{id: {file, moved (its place in FOLDER, retired/NAME), at, who, why}} of the routes of FOLDER's index that are
    retired now: its '# retired' lines, each undone by a later '# put back' line of that id; {} for none."""
    try:
        text = (Path(folder) / INDEX).read_text(encoding='ascii')
    except (OSError, UnicodeDecodeError):
        return {}
    out = {}
    for line in text.split('\n'):
        parts = line.rstrip('\r').split('\t')
        if parts[0] == RETIRED_MARK and len(parts) == 7:
            out[parts[1]] = dict(zip(('file', 'moved', 'at', 'who', 'why'), parts[2:]))
        elif parts[0] == BACK_MARK and len(parts) >= 2:
            out.pop(parts[1], None)
    return out


def note(folder, mark, row_id, *fields):
    """A '# retired' or '# put back' line (MARK) for the route ROW_ID added at the end of FOLDER's index: its fields
    made plain (ascii_text), the line at most LINE_MAX bytes; the index's lines stay as they are."""
    if mark not in (RETIRED_MARK, BACK_MARK):
        raise ValueError('a mark is %r or %r' % (RETIRED_MARK, BACK_MARK))
    line = '\t'.join([mark, row_id] + [ascii_text(f) for f in fields])
    if len(line.encode('ascii')) > LINE_MAX:
        raise ValueError('the line for %s is over %d bytes' % (row_id, LINE_MAX))
    path = Path(folder) / INDEX
    old = path.read_text(encoding='ascii')
    text = old + ('' if old.endswith('\n') else '\n') + line + '\n'
    part = path.with_name(INDEX + '.%d.part' % os.getpid())
    part.write_bytes(text.encode('ascii'))
    os.replace(part, path)


def check(folder):
    """The problems of FOLDER's index against its files: [text]; [] when it is in order. A retired route's file is
    looked for where its '# retired' line says (retired())."""
    folder = Path(folder)
    try:
        rows = read(folder)
    except ValueError as error:
        return [str(error)]
    gone = retired(folder)
    problems, ids, files, last = [], {}, {}, 0
    gen = generated(folder)
    for r in rows:
        where = '%s line %d' % (INDEX, r['line'])
        n = number(r['id'])
        if n is None:
            problems.append('%s: %r is not an id (r001, r002 ...)' % (where, r['id']))
        elif n <= last:
            problems.append('%s: %s is not above the id before it (ids are never reused)' % (where, r['id']))
        else:
            last = n
        if n is not None and reserved(r['id']) and not gen:
            problems.append('%s: %s is in the range reserved for generated folders (r%d and up), and this folder is '
                            'not one (no %s)' % (where, r['id'], RESERVED_FROM, QUEUE_MARK))
        elif n is not None and gen and not reserved(r['id']):
            problems.append('%s: %s in a generated folder (it holds %s): its ids are r%d and up, never a route '
                            'of the map\'s' % (where, r['id'], QUEUE_MARK, RESERVED_FROM + 1))
        if r['id'] in ids:
            problems.append('%s: the id %s again (line %d)' % (where, r['id'], ids[r['id']]))
        ids.setdefault(r['id'], r['line'])
        if len(r['file']) > NAME_MAX:
            problems.append('%s: %s is over %d characters' % (where, r['file'], NAME_MAX))
        elif not FILE.match(r['file']):
            problems.append('%s: %s is not a waypoint file name (a to z, 0 to 9 and _, then %s)' % (where, r['file'], EXT))
        if r['file'] in files:
            problems.append('%s: %s again (line %d)' % (where, r['file'], files[r['file']]))
        files.setdefault(r['file'], r['line'])
        if r['id'] in gone:
            if not (folder / gone[r['id']]['moved']).is_file():
                problems.append('%s: %s is retired, and %s is not there' % (where, r['file'], gone[r['id']]['moved']))
        elif not (folder / r['file']).is_file():
            problems.append('%s: %s is not in the folder' % (where, r['file']))
        for k, most in FIELD_MAX.items():
            if len(r[k]) > most:
                problems.append('%s: the %s is over %d characters' % (where, k, most))
        if r['replaces'] and (r['replaces'] == r['id'] or r['replaces'] not in ids):
            problems.append('%s: replaces %s, which is no line before it' % (where, r['replaces']))
    for f in sorted(folder.glob('*' + EXT)):
        if f.name not in files:
            problems.append('%s has no line in %s' % (f.name, INDEX))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description='The index of a folder of waypoint files (index.txt).')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('check', 'list'):
        sub.add_parser(name).add_argument('folder')
    a = ap.parse_args(argv)
    if a.cmd == 'check':
        problems = check(a.folder)
        for p in problems:
            print(p)
        print('%s: %s' % (Path(a.folder) / INDEX, '%d problem(s)' % len(problems) if problems else 'in order'))
        return 1 if problems else 0
    for r in read(a.folder):
        print('%s  %-30s %s%s' % (r['id'], r['file'], r['title'], '  (replaces %s)' % r['replaces'] if r['replaces'] else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
