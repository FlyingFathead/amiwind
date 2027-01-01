#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Where a game file lies on the Amiga's disk: the files of a crowded folder are spread over subfolders
(FILE-LOOKUPS-FEWER-SHORTER-79, FFS-DIRECTORY-HASH-32).

The Fast File System finds a name by reading the header block of every entry ahead of it in one of the folder's 72
chains. With thousands of files in a folder a chain is about a hundred entries long, and a name that is not there costs
all of it. So the image step writes the files that lie directly in a crowded folder one level down, into 72 subfolders:

    id1/progs/guar.mdl  ->  id1/progs/<two letters>/guar.mdl

The two letters come from the file's name alone: FNV-1a (32 bits) of the name in upper case (a to z only, as the file
system compares names), its upper 16 bits modulo 72, n -> 'a' + n / 13, 'a' + n % 13. The 72 names aa to fh lie in 72
different chains of the folder, so each is found in one step unless another entry shares its chain.

The image carries the list of the folders that were split, id1/file-folders.txt (ASCII, LF):

    AWFOLDERS1 72
    progs/
    doors-

One prefix a line, relative to id1: a folder (ending in /), or the start of the names of one folder (doors-: the loose
files doors-*). It means the files directly in that folder whose names start so, never those in its subfolders. The
engine reads the list at its start (common.c COM_InitFileFolders) and looks for such a file in its subfolder first, then
at its plain path. Without the list every file lies at its plain path.

Only the disk is split. The staged folder, every receipt and every report keep the plain paths: the split is made in the
list of writes (split_ops) and followed by the read-back (on_disk).

SPLIT names the folders that may be split: the engine opens their files only through its search path. A folder opened
directly (saves, music, the debug scripts of awdbg, recordings, the configuration files) is never split. A folder is
split when it holds more than CROWDED files. AMIWIND_FILE_FOLDERS=plain splits nothing (the method before, for an A/B
build).

    disk_folders.py LIST NAME...      where each NAME (relative to id1) lies on a disk with the list file LIST
"""
import os
import sys
from pathlib import Path

LIST_FILE = 'file-folders.txt'                     # relative to id1
BASE = 'id1/'
BUCKETS = 72                                       # one subfolder per hash chain of the folder
HEADER = 'AWFOLDERS1 %d' % BUCKETS
CROWDED = 200                                      # files directly in a folder above which it is split
MAX_ROWS = 24                                      # common.c COM_FOLDER_ROWS
MAX_PREFIX = 31                                    # common.c COM_FOLDER_PREFIX
SPLIT = ('character/', 'chimi/rooms/', 'doors-', 'harvest-', 'maps/', 'progs/', 'progs/aw_flora/', 'progs/body/',
         'progs/items/', 'progs/shapes/', 'sound/combat/g/', 'sound/pool/', 'view/npc_parts/')
METHOD_ENV = 'AMIWIND_FILE_FOLDERS'


def bucket(name):
    """The two letters of the subfolder the file NAME (no folder) goes into."""
    value = 2166136261
    for c in name.encode('latin-1'):
        value = ((value ^ (c - 32 if 97 <= c <= 122 else c)) * 16777619) & 0xffffffff
    n = (value >> 16) % BUCKETS
    return chr(97 + n // 13) + chr(97 + n % 13)


def _row_of(name, rows):
    low = name.lower()
    return next((row for row in rows if low.startswith(row) and len(low) > len(row) and '/' not in low[len(row):]), None)


def place(name, rows):
    """Where the file NAME (relative to id1, as the engine asks for it) lies on a disk whose list has ROWS (read_list;
    () for a disk without one): in its subfolder when a row names it, else NAME itself."""
    if _row_of(name, rows) is None:
        return name
    folder, slash, base = name.rpartition('/')
    return folder + slash + bucket(base) + '/' + base


def read_list(text):
    """The rows of the list file TEXT (str or bytes), checked as the engine checks them; ValueError for a bad list."""
    if isinstance(text, bytes):
        text = text.decode('ascii')
    lines = text.split('\n')
    if lines[0] != HEADER or lines[-1] != '' or len(lines) < 3:
        raise ValueError('%s: not a folder list (%s)' % (LIST_FILE, HEADER))
    rows = lines[1:-1]
    if len(rows) > MAX_ROWS or any(not 0 < len(r) <= MAX_PREFIX or r != r.lower() or not r.isprintable() for r in rows):
        raise ValueError('%s: a bad row' % LIST_FILE)
    return tuple(rows)


def list_text(rows):
    text = HEADER + '\n' + ''.join(row + '\n' for row in rows)
    if read_list(text) != tuple(rows):
        raise ValueError('a folder list that does not read back')
    return text


def rows_for(paths):
    """The rows a payload with the boot-relative PATHS (id1/...) gets: the prefixes of SPLIT with over CROWDED files.
    ValueError when an entry of the payload has the name of a subfolder (require_free): the disk layout plan asks here, so
    the payload preflight refuses it before the image step writes anything."""
    method = os.environ.get(METHOD_ENV) or 'split'
    if method not in ('split', 'plain'):
        raise ValueError('%s must be split or plain, not %r' % (METHOD_ENV, method))
    if method == 'plain':
        return ()
    count = dict.fromkeys(SPLIT, 0)
    # the longest prefix first, as the list is written: a file belongs to one row
    rows = sorted(SPLIT, key=lambda row: (-len(row), row))
    paths = [str(path) for path in paths]
    for path in paths:
        if path.startswith(BASE):
            row = _row_of(path[len(BASE):], rows)
            if row is not None:
                count[row] += 1
    rows = tuple(row for row in rows if count[row] > CROWDED)
    if rows:
        require_free({disk_path(path, rows).rpartition('/')[0] for path in paths if disk_path(path, rows) != path},
                     {'/'.join(path.split('/')[:n]) for path in paths for n in range(1, path.count('/') + 2)})
    return rows


def require_free(made, entries):
    """ValueError when one of the subfolders MADE has the name of one of the payload's own ENTRIES (files and folders)."""
    entries = {entry.lower() for entry in entries}
    taken = sorted(folder for folder in made if folder.lower() in entries)
    if taken:
        raise ValueError('The payload has an entry with the name of a subfolder its crowded folder is split into: '
                         + ', '.join(taken[:5]))


def write_list(boot):
    """Write BOOT/id1/file-folders.txt for the files staged under BOOT; returns its rows (none: no file)."""
    boot = Path(boot)
    target = boot / BASE / LIST_FILE
    rows = rows_for(p.relative_to(boot).as_posix() for p in boot.rglob('*') if p.is_file())
    if rows:
        target.write_text(list_text(rows), encoding='ascii', newline='\n')
    elif target.exists():
        raise ValueError('%s is staged for a payload that splits no folder' % target)
    return rows


def staged_rows(boot):
    """The rows of the list staged under BOOT; () when there is none."""
    path = Path(boot) / BASE / LIST_FILE
    return read_list(path.read_bytes()) if path.is_file() else ()


def disk_path(path, rows):
    """place() for a boot-relative PATH (id1/...); paths outside id1 stay."""
    return BASE + place(path[len(BASE):], rows) if rows and path.startswith(BASE) else path


def split_ops(ops, rows):
    """The write list OPS of a partition (tools/ffs_write.py) with the files of the split folders in their subfolders. The
    files keep their order, so their data lies on the disk as before; the subfolders are made after the other folders,
    only those that get a file. ValueError when an entry of the payload has a subfolder's name."""
    if not rows:
        return list(ops)
    folders, files, made, used = [], [], {}, set()
    for op in ops:
        path = op[-1]
        used.add(path)
        if op[0] == 'dir':
            folders.append(op)
            continue
        target = disk_path(path, rows)
        if target != path:
            made.setdefault(target.rpartition('/')[0], None)
        files.append((op[0], op[1], target))
    require_free(made, used)
    return folders + [('dir', folder) for folder in sorted(made)] + files


def on_disk(files, rows):
    """The receipts FILES ({'path': plain path, ...}) with 'disk', the path as written, where it is another one."""
    out = []
    for entry in files:
        target = disk_path(entry['path'], rows)
        out.append(entry if target == entry['path'] else dict(entry, disk=target))
    return out


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    rows = read_list(Path(args[0]).read_bytes())
    for name in args[1:]:
        print(place(name, rows))
    return 0


if __name__ == '__main__':
    sys.exit(main())
