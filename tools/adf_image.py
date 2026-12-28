#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Amiga floppy images (.adf): made, filled, listed, checked and taken apart, with the Python standard library only.

Scripts and logs can move in and out of the game as files on a floppy in DF0: instead of typed console lines
(DISK-ROUTE-SCRIPTS-LOGS-77; docs/FLOPPY_EXCHANGE.md). This tool writes such a floppy for a session and takes the one
the session wrote apart afterwards. It needs no amitools, so it runs wherever Python 3 runs; amitools, where it is
installed, is used by the tests as a second reader and validator of what this one writes.

THE LAYOUT (the AmigaDOS file system as the RKRM AmigaDOS Technical Reference and the ADF FAQ describe it; read for
this tool, and checked against amitools 0.8.1's images and validator in tests/test_adf_image.py): 512-byte blocks;
a DD floppy is 80 cylinders x 2 heads x 11 sectors = 1,760 blocks (901,120 bytes), an HD one 3,520. Blocks 0-1 are
the boot block ("DOS" and the type byte: 0 OFS, 1 FFS, 2 and 3 the international versions; a checksum that makes it
bootable only when boot code is installed, so a data floppy is left unbootable). The root block is the middle one
(880 on DD, 1,760 on HD): a hash table of 72 entries, the bitmap's block numbers, the volume name (at most 30
characters) and three dates. One bitmap block (on a floppy) holds a bit per block from block 2 on, set = free.
A file is a header block (its name, size, protection, comment, date, and the first 72 data block numbers, stored
from the end of the table backwards), extension blocks of 72 more numbers each, and data blocks: on OFS each data
block carries a 24-byte head (the header's number, its sequence number, its data size, the next data block) and 488
bytes, on FFS the data block is 512 bytes of data. A directory is a header block with its own hash table. Every
header, extension, OFS data, root and bitmap block carries the AmigaDOS checksum (the block's longwords sum to 0);
the boot block its own (a carried sum, inverted). Names hash as AmigaDOS does: the length, then each upper-cased
character, h = (h * 13 + c) & 0x7ff, modulo 72; the international types also upper-case the Latin-1 letters 224-254
(not 247). Entries of one bucket are chained by their hash_chain field, here kept in block number order. Dates are
days since 1 January 1978, minutes since midnight and ticks (1/50 s), in the clock's local time as the Amiga keeps it;
a fixed date given with --date (a UtcTime) is written as the UTC clock reads it, so it gives one image in every zone.
Root word -4 (next_hash): a FRESH image (create) is written with 0, as the original file system writes it
(tools/amiga_fs.py legacy_root: a host formatter that writes the DOS type there leaves a link old ROMs may follow). An
EXISTING image keeps that word as it is, 0 or its own DOS type: a change of the disk rewrites the root's dates
(_touch_root), never that word. Any other value there is a finding of check, so a writable open refuses the image.

BOOT CODE (ADF-BOOTBLOCK-GUARD-77): an exchange floppy holds data only. When a machine starts or is reset with a
floppy in DF0:, Kickstart runs the code from byte 12 of its boot block (its first 1,024 bytes) when the block's
checksum is valid, before any game or file of the disk, and that is how a boot block virus spreads: from one disk
into memory, over a soft reset, onto the next writable disk (read in the UAE floppy code, disk.cpp, which calls a
disk with a valid boot checksum bootable, and in amitools' BootBlock; Kickstart itself not run). Bytes 0 to 11 are
the file system's and are kept as they are: "DOS" and its type byte, the checksum field, the root block's number.
The rule holds whatever those bytes say: a floppy-sized image that is no disk this tool reads is still refused, and
`check` exits 3 on it, when its boot block holds boot code.
EXECUTABLE BOOT CODE is either of: a valid boot checksum (the disk would be started), or any byte from 12 to 1,023
that is not 0 (code a valid checksum, written by anyone, would start). Every disk this tool makes has neither: its
code area is 0 and its checksum field 0, which is never the valid checksum. The reader refuses a disk with either
(BootCode; the command line exits 3) before anything uses it: list, info, extract, pull, session and every write.
Only `check`, which reports it, `contents`, which judges its files, and `clean`, which copies the files off it onto
a fresh disk without boot code and leaves it as it is, read such a disk. A save never writes one.

THE CONTENTS (ADF-BOOTBLOCK-GUARD-77, apart from the boot block): keeping boot code off a disk says nothing about its
files. `contents` judges every file and folder against what an AmiWind exchange disk carries, each rule read from the
engine's own sources (the constants below name the file; tests/test_adf_image.py ContentsRules reads them there):
  - saved games where the game keeps them: saves/pXXXXXXXX/ (a character's folder: p and eight lower-case hex digits,
    aw_save.c profile_entry) with its slot files m00a.aws to m04b.aws and a01a.aws to a16b.aws (aw_saveslot.h
    AW_SaveSlotFile) and its name.txt, and saves/files/NAME.aws (AW_SaveFileName); a save is "AWS1" to "AWS4", its
    length field its size, the codec's CRC-32 over byte 12 to the end its checksum field (aw_save_codec.c decode), and
    its head as the save list reads it (aw_savelist_rules.c AW_SaveHeadRead), the profile its folder's number;
  - dbgscript scripts: a .awdbg or .txt file (aw_scriptpath.h script_suffix) anywhere a disk path names one (path_ok,
    volume_name: no "..", no name starting with a dot, none of \\ " * ? # | ; < > or a control character, a whole path
    of at most 127 characters with "DF0:"), at most 65,536 bytes (aw_script.c SCRIPT_FILE_MAX) in lines of at most 255
    characters (AW_EXEC_STEP_TEXT), plain text in the game's character set: printable Latin-1, the tab, and the line
    ends LF and CR LF; and the editor's aw-edit.new and aw-edit.old (aw_scripteditor.c write_doc, which an
    interrupted save leaves beside a script) on such a path, the same text;
  - the logs the game writes (aw_shotlog.c): the exports at the top of the disk, NAME.log, NAME-f.csv and NAME-c.csv
    (NAME 1 to 26 letters, digits, - and _), the export's aw-export.tmp, and the game folder's logs/NAME.log,
    logs/NAME/frames.csv and logs/NAME/combat.csv; a log starts with its segment line ("=== Console log ") and holds no
    NUL byte, a table starts with the game's header row and every row has its columns, the first the seconds (%.2f);
  - the folders the game makes or reads: awdbg/ and every folder in it, logs/, logs/NAME/, shots/, shots/NAME/, saves/,
    the characters' folders and saves/files/, and any folder holding a file that passes.
Everything else is UNEXPECTED, with its path, size and why (a program, a picture, a save outside the save folders, a
file whose kind passes and whose bytes do not). `contents` changes nothing; it exits 0 when every entry passes, 1 when
the structure is damaged, 2 when the file is no image this tool reads, 4 when an entry is unexpected. `clean` copies
only what passes and names each file it leaves out; --keep-unexpected carries the rest across and names it, except
a name this tool does not write, which it skips (exit 1). A disk with a link on it is not cleaned at all (below).
`contents` is no virus scan: it checks kinds, names, sizes and formats, never what a script's steps will do.

HELD BACK IN THIS SNAPSHOT (DEV6-ADF-SAVE-OVER-HELD-77): this tool never saves over an existing floppy image. Every
write that would put an image under a name a file already has is refused before anything is written (SaveOverHeldBack,
SAVE_OVER_HELD_BACK; the command line exits 1): `add` and `mkdir` (with or without --write), a save of an opened image
over the file it was opened from, a save to a name a file, a folder or a link has, and `create --force`, `clean
--force` and `session --force`; clean(force=True) and session_copy(force=True) likewise. The file under the name keeps
every byte, and nothing is made beside it. A review found the replace of an opened image (_replace_own and its rollback,
_recover) could leave the changed image, or no file, under the image's name after an I/O error while it said the file
was left as it was. What stays: reading (list, info, extract, pull), `check`, `contents`, and a new image made only
where nothing is (`create`, `clean` and `session` without --force; a save to a name nothing has, made as with new=True).
The replace route below stays in the code, unused while SAVE_OVER_HELD is set; WRITING describes it as it stands.

WRITING: blocks are taken from the root upwards, then from block 2 up to the root; a file needs its header, its data
blocks and one extension block for every 72 data blocks past the first 72. A file that does not fit is refused
before a block is changed (DiskFull, with the numbers). An existing image opens READ-ONLY: changing one needs
writable=True (the command line's --write); a new image is written to a temporary file and moved into place, and
over the file it was opened from only while that file is still the one opened, over the whole replace: the old
file is moved off its name and checked, the new one given the name only where nothing has it (its temporary name
kept as a second name meanwhile), the old one checked again, and the name read again at the end, which must then be
the new image holding every byte written (the final check); anything else is a refusal that puts things back
(AdfImage._replace_own), keeps the new image's temporary name when it is that image's only name left, and names
every file it keeps. The file a save replaced is kept beside the image, never taken off: a program that still has
the image open writes into that file. A second name (a hard link) kept beside the image is no independent backup:
both names are one file, and a write through either changes both. The temporary name is protected from the save's
own clean-up from before it is given the image's name to the end of the save, and taken off only once a look proves
it a second name of a file kept under another name, with one removal that is never repeated (a removal that fails
keeps it and names it); a look that fails (an I/O error) never counts as a name that is gone. THE LAST
OBSERVATION (read_back): every read-back of a name, the final check included, reads the file through one open file,
looks at the name again after the read while that file is open, reads the file once more and compares its size and
its modification and change times from the open to the end: a replace of the name and a write into the file in place
are both seen up to that point. A change another program makes after it is not seen, nor a write in place in its
last instant that keeps the size within one tick of a coarse file system clock, or whose writer sets the times back
where no change time is kept (Windows): nothing here takes a lock, and none could rule such a change out without one
that every program honours.
The image `create` makes is
written whole to a temporary file beside its name and given the name only where nothing is (save(new=True),
publish_new); save(PATH) to another file without new=True replaces a file at PATH whole, the replacement
`create --force` asks for. Nothing a write leaves after a failure is taken off either, by its name or its inode: a
file that was ever under a name another program uses (a part file under its name, a copy beside the image, the
changed image a refusal takes off the name again) is kept where it is and named (KeptFiles, AdfImage.kept). What
is cleaned up, on the assumption that no other program uses the random names in the folder: a write's own
temporary file that never had a name other programs use, the empty placeholder of a move that failed, and, once a
write has given its new file the name, its temporary name, by then a second name of that file. A random name that
ever held bytes from a name other programs use is recovery evidence, kept and named: the file moved off the
image's name (also as the second name a restore by hard link leaves), the changed image a refusal takes off it,
and another program's file a refusal moves off it. A new file counts as made only once its name, read again, is
that file with every byte written (create_new, publish_new). The --force replacement (publish_file) keeps no copy
of the file it replaces.

Commands (exit 0 done, 1 a refusal or a problem found, 2 a bad command or not an image, 3 boot code on the disk:
refused before any use, never to go in a drive; 4, contents and clean only: an entry is not one an exchange disk
carries; in this snapshot `add`, `mkdir` and every --force of create, clean and session are held back, exit 1):
  adf_image.py create IMAGE --name VOLUME [--fs ofs|ffs|ofs-intl|ffs-intl] [--hd] [--from DIR] [--date EPOCH] [--force]
  adf_image.py add IMAGE SOURCE [SOURCE ...] [--to FOLDER] [--replace] --write        (held back in this snapshot)
  adf_image.py mkdir IMAGE FOLDER --write                                              (held back in this snapshot)
  adf_image.py list IMAGE [--json]
  adf_image.py info IMAGE [--json]
  adf_image.py check IMAGE
  adf_image.py contents IMAGE [--json]
  adf_image.py clean IMAGE NEW [--keep-unexpected] [--force] [--json]
  adf_image.py extract IMAGE OUT [--path PATH] [--force]
  adf_image.py session IMAGE --dir DIR [--name NAME] [--as PATH] [--force] [--json]
  adf_image.py pull IMAGE OUT [--force] [--json]
create: a new image made in memory (filled from --from DIR), checked, and given the name IMAGE only where nothing is,
also when something takes the name while the image is being made (ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77): a disk that
arrives there meanwhile is never written over, and the create exits 1 with no "made" line. --force is the explicit
replacement: a file at IMAGE is replaced whole by the new image (a temporary file beside it moved over it).
check: the verdict a launcher asks before a disk goes in a drive and again after a run that could write it: exit 0
a data disk with nothing found (it may go in a drive), 1 no boot code but a problem in the structure, 2 no floppy
image this tool reads, 3 boot code (a BOOT line per finding; never in a drive).
contents: every file and folder of IMAGE judged (THE CONTENTS above): a PASS line or an UNEXPECTED line each, with
its size and why; exit 0 all pass, 1 the structure is damaged (PROBLEM lines), 2 not an image, 4 an entry unexpected.
The boot block is not its verdict (`check` is); a line says when it holds boot code.
clean: the files and folders of IMAGE that pass the content check (names, bytes, dates, protection bits, comments;
its volume name, file system, size and dates) copied onto NEW, a freshly made disk without boot code, read back;
IMAGE is only read. Every entry left out is named (LEFT OUT lines, the receipt's left_out); --keep-unexpected copies
them too and names them (KEPT UNEXPECTED, kept_unexpected). A name this tool does not write (one holding a backslash,
or '.' or '..') never passes the content check, so by default it is left out with everything inside it; only with
--keep-unexpected is it skipped instead (SKIPPED lines; NEW is still made, without it). A disk with a link on it is not
cleaned at all: check finds the link neither a file nor a folder, so IMAGE counts as damaged, with or without
--keep-unexpected. Exit 1 when an entry was skipped or IMAGE is damaged (nothing made), else 4 when entries were left
out or kept as unexpected, else 0.
session: a writable copy of IMAGE for one emulator run, checked first, and the lines that put it in DF0: (FS-UAE:
floppy_drive_0 and writable_floppy_images = 1, so the game's writes reach the file and not an overlay; Amiberry and
WinUAE: floppy0, floppy0type, floppy0wp); --as names the copy's path as the emulator sees it (a container's mount).
--name is one file name in DIR, never a path, and DIR is never a link; without --force the copy is made only where
nothing is, even when something takes its name meanwhile, and whole or not at all (publish_new).
pull: the floppy a session wrote taken apart into OUT in one command: every file and folder extracted, the image
checked, and OUT/PULL.json written (the image's SHA-256, the volume, every file with its bytes and SHA-256, the
check's findings); exit 1 when the check found a problem or a file could not be read (the rest is still pulled);
exit 3, with nothing pulled, when the run wrote boot code onto the copy (session makes no copy of a disk with it).
Without --force OUT holds nothing when the pull starts, and the receipt too is made only where nothing is
(publish_new): a PULL.json that arrives meanwhile is never written over, and the pull exits 1 with no receipt of its
own; with --force an earlier receipt is replaced whole.
"""
import argparse
import csv
import datetime
import errno
import hashlib
import io
import json
import math
import os
import re
import stat
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

BLOCK = 512
BOOT_BYTES = 2 * BLOCK               # the boot block: blocks 0 and 1
BOOT_CODE_AT = 12                    # bytes 0-11: "DOS" and the type, the checksum, the root's number
LONGS = BLOCK // 4
HT_SIZE = LONGS - 56                 # 72 hash table / block table entries
OFS_PAYLOAD = BLOCK - 24             # 488 data bytes in an OFS data block
NAME_MAX = 30
COMMENT_MAX = 79
GEOMETRY = {'dd': 1760, 'hd': 3520}
FILE_SYSTEMS = {'ofs': 0, 'ffs': 1, 'ofs-intl': 2, 'ffs-intl': 3}
FS_NAMES = {v: k for k, v in FILE_SYSTEMS.items()}
READ_ONLY_TYPES = {4: 'ofs-dircache', 5: 'ffs-dircache'}   # read, never written (their cache blocks are not kept)
T_HEADER, T_DATA, T_LIST = 2, 8, 16
ST_ROOT, ST_USERDIR, ST_FILE = 1, 2, 0xFFFFFFFD
ST_SOFTLINK, ST_LINKDIR, ST_LINKFILE = 3, 4, 0xFFFFFFFC      # read as links, never followed or written
MASK = 0xFFFFFFFF
AMIGA_EPOCH = datetime.datetime(1978, 1, 1)
# longword indexes in a 512-byte header block
L_TYPE, L_KEY, L_HIGH_SEQ, L_SIZE, L_FIRST_DATA, L_CHECKSUM = 0, 1, 2, 3, 4, 5
L_TABLE = 6                          # .. 77
L_BM_FLAG = 78                       # root
L_BM_PAGES = 79                      # root, 25 entries
L_PROTECT = 80                       # file, directory
L_BYTE_SIZE = 81                     # file
B_COMMENT = 0x148                    # comment length byte, then 79 characters
L_BM_EXT = 104                       # root
L_DATE = 105                         # days, minutes, ticks (root: last root change)
B_NAME = 0x1B0                       # name length byte, then 30 characters
L_V_DATE = 118                       # root: last change of the volume
L_C_DATE = 121                       # root: when the file system was made
L_HASH_CHAIN = 124                   # entry: next of the same bucket; root: next_hash (0 made here, else kept)
L_PARENT = 125
L_EXTENSION = 126
L_SEC_TYPE = 127


class AdfError(ValueError):
    """A refusal or a damaged image, with what and why in its text."""


class NotAnImage(AdfError):
    """The bytes are no floppy image this tool reads."""


class NameTaken(AdfError):
    """The name a new file was to be given was taken after the checks (publish_new): by a file, a folder or a link
    that arrived meanwhile. Nothing was written over it or through it."""


class KeptFiles(AdfError):
    """A write that failed, or a refusal, after which files are left where they are and never taken off: a file
    that was ever under a name another program uses may hold that program's bytes, which no check of its name or its
    inode can rule out. KEPT holds their paths; the text names each one. They are checked and taken off by hand."""

    def __init__(self, message, kept=()):
        AdfError.__init__(self, message)
        self.kept = tuple(Path(p) for p in kept)


# HELD BACK IN THIS SNAPSHOT (DEV6-ADF-SAVE-OVER-HELD-77; the module's text above): set, every write that would save a
# floppy image over a file that has the name is refused before anything is written. It is the snapshot's rule, no
# option: no command line flag or setting changes it. The tests of the held replace route turn it off for themselves.
SAVE_OVER_HELD = True
SAVE_OVER_HELD_BACK = ('%s: %s: saving over an existing floppy image is held back in this snapshot, so nothing is '
                       'written and a file under that name keeps every byte. A new image is still made where nothing '
                       'is: create, clean and session without --force')


class SaveOverHeldBack(AdfError):
    """A write that would save a floppy image over a file that has the name, held back in this snapshot
    (SAVE_OVER_HELD): refused before anything is written, with the image's name and WHAT asked for it."""

    def __init__(self, image, what):
        self.image, self.what = image, what
        AdfError.__init__(self, SAVE_OVER_HELD_BACK % (image, what))


def over_hint(hint):
    """HINT, a refusal's pointer to the way that writes over a name, or '' while saving over an image is held back."""
    return '' if SAVE_OVER_HELD else hint


# what a write that failed says of the file it made under a name (create_new, the save's separate copy)
KEPT_AS_IT_IS = ('what is under %s is kept as it is (the write failed: %s; it may be incomplete, or another '
                 'program\'s file): do not use it; check it and take it off by hand')
# what a new file says whose name, read again once it is written, is not that file with every byte (create_new,
# publish_new)
NOT_AS_WRITTEN = ('what is under %s is not what was written (%s): it is kept as it is, never taken off: do not use '
                  'it; check it and take it off by hand')


# why read_back found no file it may vouch for: nothing under the name, another file (or no plain file) under it, it
# could not be read or looked at, or the same file changed while it was read back (another program wrote into it)
READ_GONE, READ_OTHER, READ_ERROR, READ_CHANGED = 'gone', 'other', 'error', 'changed'


def file_state(st):
    """What read_back compares of one file across its read-back: its size and its modification and change times
    (st_ctime_ns: the change time on POSIX, which every write and every change of the times moves; on Windows the
    creation time, which no write moves, so there only the size and the modification time count)."""
    return (st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read_back(host, made):
    """The name HOST read again: (its bytes, None, None) when the name is the file MADE (an os.stat or os.fstat of
    it: the same st_dev and st_ino) all through the read-back and that file did not change during it, else (None,
    KIND, why). In this order, through ONE open file:
    1. the file is opened and its identity taken (os.fstat): it must be MADE's;
    2. it is read whole, and the bytes read must be as many as it had at the open;
    3. the NAME is looked at again (os.lstat), while that file is still open: it must still be a plain file, and that
       same file (MADE's identity and the open file's), with the size and times it had at the open (file_state);
    4. the file is read whole once more from its start, through the same open file, and must give the same bytes as
       in 2 (a write into the file after the first read, whatever its times say);
    5. its state is taken again (os.fstat): the same identity, size and times as at the open.
    A name another program replaces once the file is open (a move onto it, as a program that saves through a
    temporary file does) leaves the open file as it was, and its bytes and its identity would still pass; the look
    at the name in 3 is what sees the name hold another file by then. A write into the same file (a program that
    writes through the name in place) leaves its identity as it is: 2 to 5 see it by its bytes, its size or its
    times. KIND is READ_GONE (nothing under the name, at the open or at the look), READ_OTHER (another file, or no
    plain file, under the name), READ_ERROR (it could not be read or looked at: an I/O error, no permission) or
    READ_CHANGED (the same file, changed while it was read back).
    THE LAST OBSERVATION: the look at the name in 3 is the last thing this tool sees of the name, the second read and
    the state in 4 and 5 the last it sees of the file. A replace of the name after 3, or a write into the file after
    5, is not seen; nor is a write in place between 4 and 5 that keeps the file's size and falls within one tick of
    the file system's clock (a coarse clock, as FAT's two seconds), or whose writer sets the times back where the
    change time is not kept (Windows: there only the size and the modification time are compared). No check can
    rule these out without a lock that every program writing the folder honours; the hosts and emulators this tool
    serves take none on these files. What a caller reports as written or saved is what that last look saw, nothing
    later."""
    try:
        with open(host, 'rb') as handle:
            opened = os.fstat(handle.fileno())
            held = handle.read()
            try:
                now = os.lstat(host)                 # 3: the name again, with the file read still open
            except FileNotFoundError:
                return None, READ_GONE, 'nothing is under the name once the file was read'
            except OSError as exc:
                return None, READ_ERROR, 'the name could not be looked at again once the file was read: %s' % exc
            handle.seek(0)
            again = handle.read()                    # 4: the same file once more, from its start
            after = os.fstat(handle.fileno())        # 5: its state at the end of the read-back
    except FileNotFoundError as exc:
        return None, READ_GONE, 'it could not be read again: %s' % exc
    except OSError as exc:
        return None, READ_ERROR, 'it could not be read again: %s' % exc
    made_id = (made.st_dev, made.st_ino)
    if (opened.st_dev, opened.st_ino) != made_id:
        return None, READ_OTHER, 'another file is under the name'
    if not stat.S_ISREG(now.st_mode):
        return None, READ_OTHER, 'the name, looked at once the file was read, is no plain file'
    if (now.st_dev, now.st_ino) != made_id or (now.st_dev, now.st_ino) != (opened.st_dev, opened.st_ino):
        return None, READ_OTHER, 'another file is under the name, looked at once the file was read'
    if (after.st_dev, after.st_ino) != made_id:
        return None, READ_OTHER, 'another file was read back'
    if len(held) != opened.st_size:
        return None, READ_CHANGED, ('it changed while it was read back: it held %d bytes when it was opened and %d '
                                    'were read (another program wrote into it)' % (opened.st_size, len(held)))
    if file_state(now) != file_state(opened):
        return None, READ_CHANGED, ('it changed while it was read back: its size, modification time or change time, '
                                    'looked at once the file was read, are not those it had when it was opened '
                                    '(another program wrote into it)')
    if again != held:
        return None, READ_CHANGED, ('it changed while it was read back: read once more after the look at its name, '
                                    'it held other bytes (another program wrote into it)')
    if file_state(after) != file_state(opened):
        return None, READ_CHANGED, ('it changed while it was read back: its size, modification time or change time at '
                                    'the end of the read-back are not those it had when it was opened (another '
                                    'program wrote into it)')
    return held, None, None


def written_as(host, made, data):
    """Why the name HOST, read again now, is not the file MADE (its os.fstat when it was made) holding DATA whole;
    None when it is. read_back: the file read through one open file and the name looked at again after the read,
    while that file is open, so a name replaced during the read-back is caught, and the file read once more and its
    size and times compared, so a write into it in place is caught too; what comes after the last look is not seen
    (read_back, THE LAST OBSERVATION)."""
    held, kind, why = read_back(host, made)
    if kind:
        return why
    if held != data:
        return 'it does not hold the bytes written'
    return None


class DiskFull(AdfError):
    def __init__(self, what, need, free):
        self.need, self.free = need, free
        AdfError.__init__(self, '%s needs %d blocks (%d bytes), the disk has %d free (%d bytes)'
                          % (what, need, need * BLOCK, free, free * BLOCK))


class BootCode(AdfError):
    """A disk whose boot block holds executable boot code (boot_code_findings): refused before any use and never
    written; the command line exits 3. FINDINGS lists why."""

    def __init__(self, image, findings, what='refused before any use'):
        self.findings = list(findings)
        AdfError.__init__(self, '%s: boot code on the disk, %s (%s). An exchange disk holds data only: `adf_image.py '
                          'clean IMAGE NEW` copies its files onto a fresh disk without boot code and leaves this one '
                          'as it is' % (image if image is not None else 'the image', what, '; '.join(self.findings)))


# ---- checksums, names, dates

def header_checksum(block, at=L_CHECKSUM):
    """The AmigaDOS block checksum: the value at longword AT that makes the block's longwords sum to 0."""
    words = list(struct.unpack('>%dI' % LONGS, bytes(block)))
    words[at] = 0
    return (-sum(words)) & MASK


def boot_checksum(boot):
    """The boot block's checksum (1,024 bytes, its field at bytes 4-7 counted as 0): a carried sum, inverted."""
    words = list(struct.unpack('>256I', bytes(boot)))
    words[1] = 0
    total = 0
    for word in words:
        total += word
        if total > MASK:
            total = (total & MASK) + 1
    return ~total & MASK


def boot_code_findings(raw):
    """Why the boot block of the floppy bytes RAW is executable boot code ([] when it is not): a valid boot checksum
    (Kickstart would start the disk), and bytes of the boot code area, 12 to 1,023, that are not 0. Bytes 0 to 11,
    the identification and its type byte, the checksum field and the root's number, are the file system's: whatever
    they hold, they are no finding of their own."""
    boot = bytes(raw[:BOOT_BYTES])
    if len(boot) < BOOT_BYTES:
        return ['the boot block is short: %d of %d bytes' % (len(boot), BOOT_BYTES)]
    found = []
    stored = struct.unpack('>I', boot[4:8])[0]
    if boot_checksum(boot) == stored:
        found.append('its boot block checksum is valid (%#010x): Kickstart would start the code at byte %d when the '
                     'disk is in DF0: at a start or a reset' % (stored, BOOT_CODE_AT))
    used = [i for i in range(BOOT_CODE_AT, BOOT_BYTES) if boot[i]]
    if used:
        found.append('its boot code area (bytes %d to %d) holds %d bytes that are not 0, the first at byte %d'
                     % (BOOT_CODE_AT, BOOT_BYTES - 1, len(used), used[0]))
    return found


def amiga_upper(c, intl):
    if 97 <= c <= 122:
        return c - 32
    if intl and 224 <= c <= 254 and c != 247:
        return c - 32
    return c


def name_bytes(name):
    """NAME as the disk stores it (Latin-1, 1 to 30 characters, no ':', '/', '\\' or control character, never '.' or
    '..'), or AdfError."""
    try:
        raw = name.encode('latin-1') if isinstance(name, str) else bytes(name)
    except UnicodeEncodeError:
        raise AdfError('%r: not a Latin-1 name (the Amiga file system stores Latin-1)' % name)
    if not raw or len(raw) > NAME_MAX:
        raise AdfError('%r: a name has 1 to %d characters' % (name, NAME_MAX))
    if any(c < 32 or c == 127 or c in (58, 47, 92) for c in raw):
        raise AdfError('%r: a name holds no ":", "/", "\\" or control character' % name)
    if raw in (b'.', b'..'):
        raise AdfError('%r: a name is never "." or ".." (a host reads them as a folder itself or its parent)' % name)
    return raw


HOST_RESERVED = {'CON', 'PRN', 'AUX', 'NUL'} | {'COM%d' % i for i in range(1, 10)} | {'LPT%d' % i for i in range(1, 10)}
RECEIPT = 'PULL.json'


def host_unsafe(name):
    """Why the disk entry name NAME cannot be a file or folder name on the host (None when it can): what a disk may
    hold and a host reads otherwise ('.', '..', a path separator, a device name, a name some hosts change)."""
    if name in ('', '.', '..'):
        return 'it names a folder itself or its parent'
    if any(c in name for c in '/\\:<>"|?*'):
        return 'it holds a path separator or a character hosts refuse'
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        return 'it holds a control character'
    if name[-1] in '. ':
        return 'it ends in a dot or a space, which some hosts drop'
    if name.split('.')[0].upper() in HOST_RESERVED:
        return 'it is a device name on some hosts'
    return None


def host_target(out_real, parts):
    """(the host path of the entry PARTS under the real folder OUT_REAL, None) or (None, why not): every part a safe
    name, no part on the way an existing link, every folder on the way a folder, and the result inside OUT_REAL. Only
    looked at, nothing made."""
    for part in parts:
        why = host_unsafe(part)
        if why:
            return None, '%r is not a safe host name: %s' % (part, why)     # it may still be a valid Amiga name
    here = out_real
    for i, part in enumerate(parts):
        here = os.path.join(here, part)
        if os.path.islink(here):
            return None, '%s is a link on the host' % here
        if i < len(parts) - 1 and os.path.exists(here) and not os.path.isdir(here):
            return None, '%s is not a folder on the host' % here
    if os.path.commonpath([os.path.realpath(here), out_real]) != out_real:
        return None, '%s is outside %s' % (here, out_real)
    return here, None


def host_name_key(path):
    """PATH as the host compares names: its real path, case folded (a host that ignores case reads two such names as
    one file, so they are taken as one here as well)."""
    return os.path.normcase(os.path.realpath(str(path))).casefold()


class Keep(object):
    """Host files a pull, an extract or a session copy never writes over: the image being read, held by its real path
    (as the host compares names) and by its file identity (st_dev, st_ino), so another name of the same file is
    caught as well."""

    def __init__(self, *paths):
        self.names, self.ids = {}, set()
        for path in paths:
            if path is None:
                continue
            self.names[host_name_key(path)] = str(path)
            try:
                st = os.stat(str(path))
            except OSError:
                continue
            self.ids.add((st.st_dev, st.st_ino))

    def why(self, host, st=None):
        """Why HOST is one of the kept files (by name, or by identity when ST, its lstat, is given), or None."""
        if host_name_key(host) in self.names:
            return '%s is the image being read (%s)' % (host, self.names[host_name_key(host)])
        if st is not None and (st.st_dev, st.st_ino) in self.ids:
            return '%s is another name of the image being read' % host
        return None


def target_problem(host, kind, keep=None):
    """Why the host path HOST may not take a disk entry of KIND ('file' or 'dir'), or None. Looked at before anything
    is written: a kept file (the image being read: by name or identity), a link, a folder where a file goes or a file
    where a folder goes, something that is neither a plain file nor a folder, and a plain file with more than one name
    (a hard link: writing it would change the file under its other names too)."""
    why = keep.why(host) if keep is not None else None
    if why:
        return why
    try:
        st = os.lstat(host)
    except FileNotFoundError:
        return None
    except OSError as exc:
        return '%s cannot be looked at: %s' % (host, exc)
    if stat.S_ISLNK(st.st_mode):
        return '%s is a link on the host' % host
    if kind == 'dir':
        return None if stat.S_ISDIR(st.st_mode) else '%s is there and is not a folder' % host
    if not stat.S_ISREG(st.st_mode):
        return '%s is there and is not a plain file' % host
    why = keep.why(host, st) if keep is not None else None
    if why:
        return why
    if st.st_nlink > 1:
        return '%s has %d names on the host (a hard link): writing it would change it under the others' % (
            host, st.st_nlink)
    return None


def publish_file(host, data, stamp=None):
    """DATA as the host file HOST through a temporary file beside it, moved over HOST in one step: a file that was
    there is replaced as a whole, never written into, so nothing that shares its bytes changes and a write cut short
    leaves the old file. STAMP (a Unix time) is set on the new file before the move."""
    folder, name = os.path.split(host)
    fd, tmp = tempfile.mkstemp(prefix='.' + name + '.', suffix='.part', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
        os.chmod(tmp, 0o644)
        if stamp is not None:
            os.utime(tmp, (stamp, stamp))
        os.replace(tmp, host)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return host


def create_new(host, data, stamp=None):
    """DATA as the host file HOST, made only where nothing is (O_EXCL, and O_NOFOLLOW where the host has it):
    FileExistsError when anything has the name, a file, a folder or a link. The bytes are flushed to the disk, and
    STAMP (a Unix time) is set after. A write that fails once the file is made (a full disk, an I/O error) takes
    nothing off and moves nothing: from the moment it is made the name is one other programs see, one of them may have
    written into the file or put its own under the name since, and no check of the name or its inode can rule that
    out. The file under the name is left as it is, and KeptFiles (an AdfError) names it: kept, possibly incomplete,
    not to be used, to be checked and taken off by hand. An interrupt leaves it the same way. STAMP is set through
    the file's own descriptor where the host can (os.utime on a descriptor), so another file under the name never
    gets it; elsewhere (Windows) by the name, right after a look that the name is still this file. Once written, the
    name is read again: when it is not this file holding every byte of DATA (another file under it, a write into it),
    nothing is taken off either, and KeptFiles says what is under the name."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(host, flags, 0o644)
    try:
        made = os.fstat(fd)
        handle = os.fdopen(fd, 'wb')
        fd = None                                    # the handle closes it from here
        by_fd = os.utime in os.supports_fd
        with handle:
            handle.write(data)
            handle.flush()
            if stamp is not None and by_fd:
                os.utime(handle.fileno(), (stamp, stamp))   # this file's times, whatever has the name by now
            os.fsync(handle.fileno())
        if stamp is not None and not by_fd:
            now = os.lstat(host)
            if (now.st_dev, now.st_ino) == (made.st_dev, made.st_ino):
                os.utime(host, (stamp, stamp))
    except BaseException as exc:
        if fd is not None:
            os.close(fd)
        if isinstance(exc, Exception):
            raise KeptFiles(KEPT_AS_IT_IS % (host, exc), (host,)) from exc
        raise
    why = written_as(host, made, data)
    if why:
        raise KeptFiles(NOT_AS_WRITTEN % (host, why), (host,))
    return host


def drop_own(host, made):
    """The host file HOST taken off when it is still the file MADE (its os.stat when it was made: the same st_dev and
    st_ino). Used only for an empty placeholder a save has just made under random letters of its own (O_EXCL, never
    a name another program uses), whose move failed: never for a file that was ever under such a name."""
    try:
        now = os.lstat(host)
    except OSError:
        return
    if (now.st_dev, now.st_ino) == (made.st_dev, made.st_ino):
        os.remove(host)


# the errors with which os.link says the file system makes no hard links at all (Linux: EPERM from a file system
# without them, such as FAT; EOPNOTSUPP, ENOTSUP or ENOSYS from network and user-space file systems), and the Windows
# errors for the same (ERROR_INVALID_FUNCTION, ERROR_NOT_SUPPORTED; read, not tried on Windows). Any other error of a
# link (no space, an I/O error, no permission, too many links) is no such case and is passed on.
NO_HARD_LINK_ERRNOS = frozenset(getattr(errno, n) for n in ('EPERM', 'EOPNOTSUPP', 'ENOTSUP', 'ENOSYS')
                                if hasattr(errno, n))
NO_HARD_LINK_WINERRORS = frozenset((1, 50))


def no_hard_links(exc):
    """True when EXC, an OSError of os.link, says the file system makes no hard links (NO_HARD_LINK_ERRNOS)."""
    return exc.errno in NO_HARD_LINK_ERRNOS or getattr(exc, 'winerror', None) in NO_HARD_LINK_WINERRORS


def publish_new(host, data, stamp=None):
    """DATA as the new host file HOST, made only where nothing is, also when something takes the name after the
    checks, and whole or not at all. The bytes go whole into a temporary file beside it, are flushed to the disk,
    and the temporary file is then given the name by a hard link; a link fails when the name is taken by then (a
    file, a folder or a link), so nothing there is replaced or written through, and the name never holds part of
    DATA. Where the file system makes no hard links (no_hard_links), the temporary file is taken off first, so DATA
    never needs room twice, and HOST is made with O_EXCL instead (create_new): as exclusive, and a write that fails
    leaves what is under the name as it is and says so (KeptFiles). Any other error of the link is passed on, with
    nothing under the name. After the link the name is read again: when it is not this file holding every byte of
    DATA (another file put under it, a write into it, seen by read_back also when it keeps the file's identity),
    nothing is taken off, neither the name nor the temporary one, which may hold the only copy of DATA by then (after
    a replace of the name; after a write into the file in place it holds those bytes too, being a second name of the
    same file, no independent copy), and KeptFiles names both. Otherwise the temporary name, which only
    this call ever wrote and which never held another program's bytes, is removed (on success a second name of the
    file under HOST). NameTaken (an AdfError) when the name was taken."""
    folder, name = os.path.split(host)
    taken = '%s appeared after the checks: nothing written over it%s' % (host, over_hint(' (force=True replaces it)'))
    fd, tmp = tempfile.mkstemp(prefix='.' + name + '.', suffix='.part', dir=folder)
    linked = keep = False
    try:
        made = os.fstat(fd)
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp, 0o644)
        if stamp is not None:
            os.utime(tmp, (stamp, stamp))
        try:
            os.link(tmp, host)
            linked = True
        except FileExistsError:
            raise NameTaken(taken)
        except OSError as exc:
            if not no_hard_links(exc):
                raise
        why = written_as(host, made, data) if linked else None
        if why:
            keep = True
            raise KeptFiles('%s; the file written is kept as %s' % (NOT_AS_WRITTEN % (host, why), tmp), (host, tmp))
    finally:
        if not keep and os.path.lexists(tmp):
            os.remove(tmp)
    if not linked:
        try:
            create_new(host, data, stamp)
        except FileExistsError:
            raise NameTaken(taken)
    return host


def bad_stored_name(block):
    """What is wrong with the name a root or header BLOCK stores (its raw length byte and its characters, as
    AmigaDOS allows them), or None. Read from the raw bytes, never from a name already cut to 30."""
    length = block[B_NAME]
    if not 1 <= length <= NAME_MAX:
        return 'a name of %d characters, 1 to %d fit' % (length, NAME_MAX)
    raw = bytes(block[B_NAME + 1:B_NAME + 1 + length])
    if any(c < 32 or c == 127 or c in (58, 47) for c in raw):
        return 'the name %r holds ":", "/" or a control character' % raw.decode('latin-1')
    return None


def name_hash(raw, intl, size=HT_SIZE):
    h = len(raw)
    for c in raw:
        h = (h * 13 + amiga_upper(c, intl)) & 0x7FF
    return h % size


def same_name(a, b, intl):
    return len(a) == len(b) and all(amiga_upper(x, intl) == amiga_upper(y, intl) for x, y in zip(a, b))


class UtcTime(float):
    """A Unix time written as the UTC clock reads it: a fixed date (the command line's --date), so one time gives
    one image in every time zone. A plain number (now, a file's modification time) is written in the local zone, as
    the Amiga's own clock keeps it."""


def amiga_date(when=None):
    """(days, minutes, ticks) of WHEN (a Unix time; None: now): in UTC for a UtcTime, else in local time, as the
    Amiga's clock keeps it. A tuple is an Amiga date as a disk holds it (an entry's date, copied by clean) and is
    written as it is."""
    if isinstance(when, tuple):
        return tuple(when)
    utc = isinstance(when, UtcTime)
    when = time.time() if when is None else float(when)
    whole = int(when // 1)
    local = datetime.datetime(*(time.gmtime(whole) if utc else time.localtime(whole))[:6])
    if local < AMIGA_EPOCH:
        return 0, 0, 0
    delta = local - AMIGA_EPOCH
    seconds = delta.seconds
    return delta.days, seconds // 60, (seconds % 60) * 50 + int((when - whole) * 50)


def date_time(days, minutes, ticks):
    """The local datetime of an Amiga date (None when out of range)."""
    try:
        return AMIGA_EPOCH + datetime.timedelta(days=days, minutes=minutes, seconds=ticks / 50.0)
    except OverflowError:
        return None


def date_text(stamp):
    dt = date_time(*stamp)
    return dt.strftime('%Y-%m-%d %H:%M:%S') if dt else '?'


def host_name_ok(name, host=None):
    """The host file or folder name NAME, as the host has it, checked as one image name (name_bytes) before it is
    joined into an image path, where a '\\' or a '/' in it would be read as a folder boundary; AdfError naming HOST
    when it cannot be one."""
    try:
        return name_bytes(name)
    except AdfError as exc:
        raise AdfError('%s: the host name %s; nothing added' % (host if host is not None else name, exc))


def split_path(path):
    """A '/'-separated path inside the image as its parts (empty parts dropped; a volume prefix "NAME:" refused)."""
    text = path.decode('latin-1') if isinstance(path, bytes) else str(path)
    if ':' in text:
        raise AdfError('%r: a path inside the image has no volume part' % text)
    return [p for p in text.replace('\\', '/').split('/') if p not in ('', '.')]


def blocks_for(size, fs):
    """Blocks a file of SIZE bytes takes on FS: its header, data blocks and extension blocks."""
    per = OFS_PAYLOAD if fs in (0, 2, 4) else BLOCK
    data = -(-size // per)
    ext = max(0, -(-data // HT_SIZE) - 1)
    return 1 + data + ext


class Entry(object):
    """One directory entry as listed: its path ('/'-joined, for showing), its parts (the names from the root, which a
    host path is made of: a disk name may itself hold a '/'), kind ('file', 'dir', 'link' or '?'), size, date,
    protection, comment, block."""
    __slots__ = ('path', 'parts', 'name', 'kind', 'size', 'date', 'protect', 'comment', 'block')

    def __init__(self, parts, kind, size, date, protect, comment, block):
        self.parts = tuple(parts)
        self.path, self.name, self.kind, self.size = '/'.join(self.parts), self.parts[-1], kind, size
        self.date, self.protect, self.comment, self.block = date, protect, comment, block

    def as_dict(self):
        return {'path': self.path, 'kind': self.kind, 'size': self.size, 'date': date_text(self.date),
                'protect': self.protect, 'comment': self.comment, 'block': self.block}


class AdfImage(object):
    """A floppy image in memory. AdfImage.create(...) makes an empty one; AdfImage.open(path) reads one (read-only
    unless writable=True); save(path) writes it. A disk whose boot block holds executable boot code is refused
    (BootCode) once its size is known, whatever its first bytes say and before its root or any file is read, unless
    ALLOW_BOOT_CODE, which only `check`, `contents` and `clean` give, and then only read-only: such a disk is never
    changed."""

    def __init__(self, data, writable, path=None, fresh=False, allow_boot_code=False):
        self.data = bytearray(data) if writable else bytes(data)
        self._opened_sha = hashlib.sha256(bytes(data)).hexdigest()
        self.writable = writable
        self.path = path
        self.kept = ()                               # the files the last save left and never took off (save)
        self.blocks = len(data) // BLOCK
        if len(data) not in (GEOMETRY['dd'] * BLOCK, GEOMETRY['hd'] * BLOCK):
            raise NotAnImage('%d bytes: not a DD (%d) or HD (%d) floppy image'
                             % (len(data), GEOMETRY['dd'] * BLOCK, GEOMETRY['hd'] * BLOCK))
        self.root = self.blocks // 2
        found = boot_code_findings(self.data)        # whatever bytes 0 to 3 say: Kickstart starts it by its checksum
        if found and (writable or not allow_boot_code):
            raise BootCode(path, found, 'never changed' if writable else 'refused before any use')
        boot = self.data[:4]
        if boot[:3] != b'DOS':
            raise NotAnImage('not an AmigaDOS disk: its boot block starts %r' % bytes(boot))
        self.dos_type = boot[3]
        if self.dos_type not in FS_NAMES and self.dos_type not in READ_ONLY_TYPES:
            raise NotAnImage('DOS type %d is not a type this tool reads (OFS, FFS and their international and '
                             'cache variants)' % self.dos_type)
        if writable and self.dos_type in READ_ONLY_TYPES:
            raise AdfError('a %s disk is read here, never written (its cache blocks would go stale)'
                           % READ_ONLY_TYPES[self.dos_type])
        self.intl = self.dos_type in (2, 3, 4, 5)
        self.ofs = self.dos_type in (0, 2, 4)
        root = self._words(self.root)
        if root[L_TYPE] != T_HEADER or root[L_SEC_TYPE] != ST_ROOT or root[L_SIZE] != HT_SIZE:
            raise NotAnImage('block %d is not a root block (type %d, secondary type %d, table size %d)'
                             % (self.root, root[L_TYPE], root[L_SEC_TYPE], root[L_SIZE]))
        self._free = None
        if writable and not fresh:
            # the bitmap says which blocks are free; on an image that is not consistent (a write cut short, a bitmap
            # marked not valid, a bad checksum) a block in use can be marked free and would be given to the next file
            self._refuse_inconsistent('is not changed')

    def _refuse_inconsistent(self, what):
        problems = self.check()
        if problems:
            raise AdfError('the image %s: it is not consistent (%d findings, the first: %s); `check` lists them'
                           % (what, len(problems), '; '.join(problems[:3])))

    # ---- construction

    @classmethod
    def create(cls, volume, fs='ofs', hd=False, when=None):
        """An empty, writable image: VOLUME's name, FS one of FILE_SYSTEMS, DD (880 KB) or HD."""
        if fs not in FILE_SYSTEMS:
            raise AdfError('%r: the file system is one of %s' % (fs, ', '.join(FILE_SYSTEMS)))
        raw = name_bytes(volume)
        blocks = GEOMETRY['hd' if hd else 'dd']
        data = bytearray(blocks * BLOCK)
        dos = FILE_SYSTEMS[fs]
        data[0:4] = b'DOS' + bytes([dos])
        root = blocks // 2
        struct.pack_into('>I', data, 8, root)       # the root's number in the boot block: 880 on DD, 1760 on HD
        # the boot block's checksum stays 0: no boot code, so the disk is a data disk and never booted
        stamp = amiga_date(when)
        bitmap = root + 1
        rw = [0] * LONGS
        rw[L_TYPE], rw[L_SIZE] = T_HEADER, HT_SIZE
        rw[L_BM_FLAG] = MASK
        rw[L_BM_PAGES] = bitmap
        rw[L_DATE:L_DATE + 3] = stamp
        rw[L_V_DATE:L_V_DATE + 3] = stamp
        rw[L_C_DATE:L_C_DATE + 3] = stamp
        rw[L_SEC_TYPE] = ST_ROOT
        block = bytearray(struct.pack('>%dI' % LONGS, *rw))
        block[B_NAME] = len(raw)
        block[B_NAME + 1:B_NAME + 1 + len(raw)] = raw
        data[root * BLOCK:(root + 1) * BLOCK] = block
        image = cls(data, True, fresh=True)
        image._free = [True] * blocks
        image._free[0] = image._free[1] = False
        image._free[root] = image._free[bitmap] = False
        image._seal(root)
        image._write_bitmap()
        return image

    @classmethod
    def open(cls, path, writable=False, allow_boot_code=False):
        path = Path(path)
        return cls(path.read_bytes(), writable, path, allow_boot_code=allow_boot_code)

    def boot_findings(self):
        """Why this disk's boot block is executable boot code ([] when it is not): boot_code_findings."""
        return boot_code_findings(self.data)

    GONE = ('the file it was opened from is gone (moved, removed, or its disk ejected); an image is never written as a '
            'new file in its place')

    class _Conflict(Exception):
        """A change of the image file seen during a save over it; its text says which."""

    class _NotAsWritten(_Conflict):
        """The save's final check (_replace_own 5): the name, read again at the end, is not the changed image as
        written; its text says why."""

    def save(self, path=None, new=False):
        """Write the image (to a temporary file beside it, read back from there whole, then moved into place). Refused
        when its boot block holds boot code, when the image in memory is not consistent, when PATH is the file it was
        opened from and it was opened read-only, that file is gone (never written as a new one) or it changed since,
        or when the temporary file does not read back as written. Over the file it was opened from, the image goes in
        only while that file is still the one opened, over the whole replace, and the file it replaced is kept beside
        it, never taken off (_replace_own). A refusal leaves the file as it is. NEW (the create without --force): PATH
        is made only where nothing is, also when something takes the name while the image is being written
        (publish_new): NameTaken, and nothing that took the name is written over or through. Otherwise a save to a
        PATH that is not the file it was opened from replaces a file there whole (the explicit replacement, create
        --force). KEPT then holds the paths of every file the save left beside the image or under a name and never
        took off: the image it replaced, or after a failure (KeptFiles) each file it could not show to be only its own,
        a copy whose write failed, the changed image a refusal took off the name again, the changed image's temporary
        name when the final check (_replace_own 5) refused and it is that image's only name left or could not be looked
        at; after a save that went through, also that temporary name when it could not be shown to be only a second
        name of the saved image, or its one removal failed; () when there is none. A refusal, and an interrupt, leave the image in memory and the
        file it was opened from as they were for this object: its path and the bytes it counts as opened are those of
        before the save.
        HELD BACK IN THIS SNAPSHOT (SAVE_OVER_HELD): first of all, before anything else is looked at or written, a save
        over the file the image was opened from, whatever NEW and the image's mode, and without NEW a save to a PATH
        that a file, a folder or a link has, are refused (SaveOverHeldBack); a save to a PATH nothing has is made as
        with NEW, only where nothing is (a name taken meanwhile: NameTaken, nothing written over it). The replace above
        (_replace_own, _recover) and the replacement of another file are not reached."""
        if path is None and self.path is None:
            raise AdfError('no path to save to')
        path = Path(path if path is not None else self.path)
        own = self.path is not None and path.resolve() == Path(self.path).resolve()
        if SAVE_OVER_HELD:
            if own:
                raise SaveOverHeldBack(path, 'a save over the file the image was opened from')
            if not new and os.path.lexists(str(path)):
                raise SaveOverHeldBack(path, 'a save over the file that has that name')
            new = True                               # only where nothing is, also when something takes the name
        found = self.boot_findings()
        if found:
            raise BootCode(path, found, 'never written')
        if own and not self.writable:
            raise AdfError('the image is open read-only: %s is not saved over the file it was opened from (an existing '
                           'image changes only when opened writable; the command line: --write)' % path)
        why = self._opened_file_problem(path) if own else None
        if why:
            raise AdfError('%s is not saved: %s' % (path, why))
        self._write_bitmap()
        self._refuse_inconsistent('is not saved')
        whole = bytes(self.data)
        self.kept = ()
        try:
            kept = self._write(path, whole, new, own)
        except KeptFiles as exc:
            self.kept = exc.kept
            if new:
                raise KeptFiles('the image %s is not made: %s' % (path, exc), exc.kept) from exc
            raise
        self.path = path
        self.kept = kept
        self._opened_sha = hashlib.sha256(whole).hexdigest()
        return path

    def _write(self, path, whole, new, own):
        """save's write of WHOLE to PATH; returns the files kept beside it (the image it replaced, and a temporary
        name _replace_own could not show to be only a second name of the saved image, or could not take off)."""
        if new:
            publish_new(str(path), whole)
            return ()
        else:
            fd, tmp = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=str(path.parent))
            # the temporary name once it may have been public or is gone: _replace_own puts it here before it can be
            # given the image's name, and it stays here to the end, so the clean-up below never takes it off, whatever
            # ended the save (an interrupt in its recovery too); _replace_own takes it off itself, once, and only on
            # proof that it is a second name of a file kept under another name, and keeps and names it when that
            # removal fails; after the move onto a name that is not the image's own it is gone, and is put here too
            held = set()
            try:
                with os.fdopen(fd, 'wb') as out:
                    out.write(whole)
                if Path(tmp).read_bytes() != whole:
                    raise AdfError('%s is not saved: the temporary image did not read back as written (the file is '
                                   'left as it was)' % path)
                os.chmod(tmp, 0o644)
                if own:
                    return self._replace_own(path, tmp, whole, held)
                os.replace(tmp, str(path))
                held.add(tmp)                # moved onto the name: nothing of this save is under it any more
                return ()
            finally:
                if tmp not in held:          # a name that may have been public, or is gone, is never taken off here
                    try:
                        # a file only this save ever wrote, which never had a name another program uses: taken off
                        # once; when that fails it stays, holding only this save's bytes
                        os.remove(tmp)
                    except OSError:
                        pass

    def _opened_file_problem(self, path):
        """Why PATH, the file this image was opened from, may not be replaced now: it is gone, or its bytes are no
        longer the ones that were opened (None when it may)."""
        return self._opened_state(path)[1]

    def _opened_state(self, path):
        """PATH read whole through one open file: (its identity, os.fstat of that file, or None when it is gone; why it
        may not be replaced, or None)."""
        try:
            with open(str(path), 'rb') as handle:
                seen = os.fstat(handle.fileno())
                data = handle.read()
        except FileNotFoundError:
            return None, self.GONE
        if hashlib.sha256(data).hexdigest() != self._opened_sha:
            return seen, 'the file changed since it was opened'
        return seen, None

    def _replace_own(self, path, tmp, whole, held=None):
        """TMP, the image as written and read back (WHOLE), put under PATH, the file this image was opened from, only
        while PATH is still that file, over the whole replace and not only before it. Returns the files it keeps:
        where the file it replaced is kept, and TMP when it could not be shown to be only a second name of the saved
        image (it could not be looked at, another file is under it, or the image's name no longer holds that image).
        1. PATH is read whole through one open file, which gives its bytes and its identity (device, inode, size and
           modification time); the bytes must be the ones that were opened; a PATH that is a link on the host is
           refused (moving it off its name would move the link, never the image). TMP's identity is taken here too,
           before anything is moved.
        2. PATH is moved off its name in one step (os.replace onto a placeholder name this save has just made beside
           it, NAME.<letters>.old), and what was moved must be the file read in 1: another file put there since has
           another identity.
        3. TMP is given the name only where nothing has it: a hard link, which fails when anything took the name
           meanwhile, so nothing that took it is replaced (for that instant the name holds no file). TMP's own name
           stays, a second name of the new image, through 4 and 5: when another program replaces the image's name
           meanwhile, TMP is the new image's only name left, so the changed image is never lost with it.
        4. The file moved off is read whole again and must still hold the bytes that were opened (a writer that had it
           open and wrote into it since).
        5. THE FINAL CHECK: the name is read whole again through one open file and looked at again after the read,
           while that file is open (read_back): it must be the new image (TMP's identity), a plain file, holding WHOLE
           byte for byte, unchanged while it was read (its bytes read twice, its size and times compared: a write
           into it in place is seen too). A file another program put under the name, a write into the new image,
           nothing under the name, or a read or a look that fails, is a refusal (KeptFiles "read again at the end").
           Only once it passes is TMP's name taken off, and only when a look at it and a look at the name show one
           file, the one the check has just seen whole; when TMP cannot be looked at, another file is under it, or
           the name no longer holds it (replaced right after the check: TMP is then the saved image's only name), it
           is kept and returned among the files kept. It is taken off with one removal, never a second: when that
           removal fails, it is kept and returned the same way (_take_off_once).
           THE BOUNDARY: that look is the last thing the save sees (read_back, THE LAST OBSERVATION); a replace or a
           write after it is another program's change after the save, which nothing here can rule out without a lock.
        The file moved off is then KEPT under its NAME.<letters>.old name, never taken off: no program here can show
        that nothing else has the image open, and a program that has it open writes into that file, which is then no
        longer under the image's name; taken off, its writes would be lost.
        From the move on, every step is covered: a change seen (a refusal, KeptFiles "changed since" or "read again at
        the end") or any error (KeptFiles "the replace failed", the error in it) is answered by _recover, which takes
        the new image off the name again when it is there, keeping it beside the image, and puts the file moved off
        back under it (the same file, by a hard link, only where nothing has the name); a file another program put
        under the name is left as it is. TMP is put in HELD, which _write's own clean-up never takes off, BEFORE it
        is given the name, so before any recovery can fail, and it stays there to the end. This method takes it off
        itself, with one removal, only on proof that it is a second name of a file kept under another name (the new
        image kept as NAME.<letters>.new after a refusal, the image under the name once the final check passed): a
        look at each that succeeds and shows one file; a removal that fails keeps it and names it. Otherwise it is kept
        and named: after a replace of the name it is the new image's only name, and a look at it that fails (an I/O
        error, twice) proves nothing about it. An interrupt or an error inside the recovery leaves it in HELD, and
        every name as the recovery left it: nothing is taken off then. The message says what is under the name then
        and names every file kept beside it. Where the file system makes no hard links, Windows moves a file only onto
        a free name, which serves the same, but TMP's name goes with the move: no second name is kept, so when another
        program replaces the name before the final check, the changed image is left on no name and the refusal says
        so (the image in memory is unchanged and can be saved again); elsewhere the replace cannot be made
        conditional, so the image is not saved over: the changed image is kept beside it as a new file whose name the
        message gives (_separate_copy). A save killed outright between 2 and 3 leaves the old image beside its name, as
        NAME.<letters>.old."""
        name = str(path)
        if os.path.islink(name):
            raise AdfError('%s is not saved: it is a link on the host; an image is saved over its own file only under '
                           'that file\'s name (%s)' % (path, os.path.realpath(name)))
        seen, why = self._opened_state(path)
        if why:
            raise AdfError('%s is not saved: %s (the file is left as it is)' % (path, why))
        links = self._makes_hard_links(tmp)
        if not links and not self._moves_only_onto_free_names():
            cannot = ('%s is not saved over: this file system makes no hard links, so the image cannot be replaced '
                      'only while it is still the file that was opened' % path)
            try:
                copy = self._separate_copy(path, whole)
            except KeptFiles as exc:
                raise KeptFiles('%s; the changed image could not be written beside it and read back as written: %s '
                                '(the image is left as it is)' % (cannot, exc), exc.kept) from exc
            raise KeptFiles('%s; the changed image is written beside it as %s (the file is left as it is)'
                            % (cannot, copy), (copy,))
        mine = os.lstat(tmp)                         # before the move: from the move on, every step is covered
        fd, old = tempfile.mkstemp(prefix=path.name + '.', suffix='.old', dir=str(path.parent))
        placeholder = os.fstat(fd)
        os.close(fd)
        try:
            os.replace(name, old)
        except BaseException as exc:
            drop_own(old, placeholder)               # the empty placeholder, only while it is still the one made here
            if isinstance(exc, FileNotFoundError):
                raise AdfError('%s is not saved: %s (nothing is written in its place)' % (path, self.GONE))
            if isinstance(exc, OSError):
                raise AdfError('%s is not saved: it could not be moved off its name for the replace (%s; is it open '
                               'in another program?); the file is left as it is' % (path, exc))
            raise
        if held is None:
            held = set()
        given = False                                # whether TMP may have had the image's name
        try:
            if self._identity(os.lstat(old)) != self._identity(seen):
                raise self._Conflict('it was replaced or written into during the save')
            given = True                             # from the link on, until it is shown that it did not
            held.add(tmp)                            # protected BEFORE it can be public, so before any recovery
            if not self._give_name(tmp, name, links, keep=True):
                given = False                        # the name was taken: TMP never had it, only this save's bytes
                held.discard(tmp)
                raise self._Conflict('another file took its name during the save')
            if not self._holds_opened(old):
                raise self._Conflict('it was written into during the save')
            final, kind, why = read_back(name, mine)                 # 5: the final check
            if not kind and final != whole:
                kind, why = READ_OTHER, 'it does not hold the bytes this save wrote (another program wrote into it)'
            if kind:
                raise self._NotAsWritten(why)
        except BaseException as exc:
            # an interrupt or an error inside the recovery leaves TMP protected in HELD: nothing is taken off then
            left, kept, free = self._recover(path, old, mine, links, tmp if given else None)
            if tmp in free:
                # proved a second name of the new image, kept under another name: taken off here, once (it stays in
                # HELD, so the clean-up never tries again); when that fails it is kept and named
                why = self._take_off_once(tmp)
                if why:
                    kept.append(tmp)
                    left += ('; the temporary name this save wrote the changed image to, %s, a second name of the '
                             'changed image kept beside it, could not be taken off (%s): it is kept as it is'
                             % (tmp, why))
            if isinstance(exc, self._NotAsWritten):
                raise KeptFiles('%s is not saved: the name, read again at the end of the save, is not the changed '
                                'image as written (%s; %s)' % (path, exc, left), kept)
            if isinstance(exc, self._Conflict):
                raise KeptFiles('%s is not saved: the file changed since it was opened (%s; %s)'
                                % (path, exc, left), kept)
            if isinstance(exc, Exception):
                raise KeptFiles('%s is not saved: the replace failed (%s; %s)' % (path, exc, left), kept) from exc
            raise
        if not links:
            return (Path(old),)                      # moved onto the name: TMP has no name of its own left
        at, gone = self._look(tmp)
        if at is None:
            at, again = self._look(tmp)              # a second look before it is called anything
            if at is None and gone == self.MISSING:
                gone = again                         # gone only when no look of it failed
        there = None
        if self._same(at, mine):
            there, unseen = self._look(name)
            if there is None and unseen != self.MISSING:
                there = self._look(name)[0]          # a second look before it counts as not shown
        if self._same(at, mine) and self._same(there, at):
            # proved a second name: the file the final check saw whole, still under the image's name as well; taken
            # off here, once (it stays in HELD, so _write's clean-up never tries again); kept and named when that fails
            if self._take_off_once(tmp):
                return (Path(old), Path(tmp))
            return (Path(old),)
        if at is None and gone == self.MISSING:
            return (Path(old),)                      # nothing under it any more: nothing to take off or keep
        # it could not be looked at, another file is under it, or the image's name no longer holds it (replaced after
        # the final check: TMP is then the saved image's only name): kept and returned
        return (Path(old), Path(tmp))

    @staticmethod
    def _identity(st):
        """A file as _replace_own tells it from another: its device, inode, size and modification time."""
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)

    @staticmethod
    def _is(host, st):
        """Whether the name HOST is now the file whose os.lstat was ST (the same device and inode)."""
        try:
            now = os.lstat(host)
        except OSError:
            return False
        return (now.st_dev, now.st_ino) == (st.st_dev, st.st_ino)

    @staticmethod
    def _moves_only_onto_free_names():
        """True where os.rename never replaces a file that has the name (Windows: it fails with FileExistsError)."""
        return os.name == 'nt'

    @staticmethod
    def _makes_hard_links(tmp):
        """Whether the file system of TMP makes hard links, tried with TMP itself under a second name of its own."""
        probe = tmp + '.link'
        try:
            os.link(tmp, probe)
        except OSError as exc:
            if no_hard_links(exc):
                return False
            raise
        os.remove(probe)
        return True

    @staticmethod
    def _give_name(src, name, links, keep=False):
        """The file SRC given the name NAME only where nothing has it: True, or False when the name was taken (nothing
        is replaced). A hard link where the file system makes them, else a move that fails on a taken name (Windows).
        After a link, SRC's own name is taken off (when that fails it stays, a second name of the same file), except
        with KEEP (the save's own link, until its final check, and a rollback's restore, _recover): it then stays in
        any case, since another program can replace NAME right after the link, and SRC's name would then be the
        file's last one. A second name is no independent copy: both names are one file, and a write through either
        changes what both hold."""
        try:
            if links:
                os.link(src, name)
            else:
                os.rename(src, name)
                return True
        except FileExistsError:
            return False
        if not keep:
            try:
                os.remove(src)
            except OSError:
                pass
        return True

    def _recover(self, path, old, mine, links, private=None):
        """After a refusal or an error once the image file was moved off its name (_replace_own): the new image (MINE,
        its os.lstat) taken off the name when it is there, and the file moved off (OLD) put back under the name when
        nothing has it; each step only on the file it means, and a step that fails leaves the rest as it is. A file
        another program put under the name is never moved by these steps when the new image is not under it. Nothing
        that ever held public bytes is taken off here, by its name or its inode: the new image taken off the name is
        KEPT beside it (NAME.<letters>.new; while it was under the name another program may have written into it,
        and its inode being this save's shows nothing of its bytes); another program's file this step moves off the
        name is kept under the name it was moved to from that moment, whether it can be given back or not; and the
        file moved off (OLD) is given back by a hard link that leaves its own name as a second name, kept as well,
        since another program can replace the image's name right after the link. PRIVATE, the save's temporary name
        when it may have been given the image's name (_replace_own 3), is KEPT and named unless a look at it and at
        the new image kept as NAME.<letters>.new both succeed and show one file: when another program replaced the
        name, it is the new image's only name left; when the new image is still under the name, another program can
        replace the name at any moment; and a look that fails (_look: an I/O error, no permission; looked at twice)
        is never taken for a name that is gone, so it is kept and named as one that could not be looked at. Only
        when both looks say nothing is there is it called gone, and the message says when the changed image then has
        no name left. A file kept beside the image that cannot be looked at is kept and named the same way. What is
        under the name is said from a look at it once these steps are done, never from a step that went through.
        Returns that, for the message, the files kept beside the image (PRIVATE among them when it is kept), and the
        names proved second names of a kept file (PRIVATE, when so: the caller then takes it off with one removal and
        keeps and names it when that fails; its clean-up never takes it off, also when this recovery is cut short)."""
        name = str(path)
        taken = displaced = None
        was = self._stat(old)                        # the file moved off, to tell it under the name later
        try:
            if self._is(name, mine):                 # the new image is under the name: taken off again
                fd, ours = tempfile.mkstemp(prefix=path.name + '.', suffix='.new', dir=str(path.parent))
                made = os.fstat(fd)
                os.close(fd)
                try:
                    os.replace(name, ours)
                except BaseException:
                    drop_own(ours, made)             # the empty placeholder, only while it is still the one made here
                    raise
                if self._is(ours, mine):
                    taken = ours                     # the image this save gave the name: kept
                else:
                    displaced = ours                 # another program's file, moved off by this step: kept from here
                    self._give_name(ours, name, links, keep=True)
            if os.path.lexists(old) and not os.path.lexists(name):
                self._give_name(old, name, links, keep=True)
        except OSError:
            pass
        if was is None:                              # it could not be looked at first: its kept name, where it has one
            was = self._stat(old)
        now, unseen = self._look(name)               # what is under the name, looked at now
        moved = self._stat(displaced) if displaced else None
        if now is None and unseen == self.MISSING:
            parts = ['nothing is under its name']
        elif now is None:
            parts = ['what is under its name could not be looked at (%s)' % unseen]
        elif self._same(now, was):
            parts = ['the file that was moved off its name is under it again']
        elif self._same(now, mine):
            parts = ['the changed image is under its name']
        elif self._same(now, moved):
            parts = ['the file another program put under its name during the save is under it again']
        else:
            parts = ['another file is under its name, left as it is']
        kept, free = [], []
        for what, there in (('the file that was moved off its name', old),
                            ('the changed image, taken off the name again as it was there (another program may have '
                             'written into it)', taken),
                            ('the file another program put under its name during the save, moved off it by the '
                             'rollback,', displaced)):
            if there is None:
                continue
            st, unseen = self._look(there)
            if st is not None:
                parts.append('%s is kept as %s%s' % (what, there, self._second(now, st)))
                kept.append(there)
            elif unseen != self.MISSING:             # not known to be gone: kept, and said so
                parts.append('%s is kept as %s, which could not be looked at (%s): check it' % (what, there, unseen))
                kept.append(there)
        if private is not None:
            at, unseen = self._look(private)
            if at is None:
                at, again = self._look(private)      # a second look before the name is called anything
                if at is None and unseen == self.MISSING:
                    unseen = again                   # gone only when no look of it failed
            kept_new = self._look(taken)[0] if taken is not None else None
            if self._same(at, kept_new):
                free.append(private)                 # proved a second name of the new image kept as .new
            elif at is not None:
                if self._same(at, now):
                    note = self._second(now, at)
                elif self._same(at, mine):
                    note = (', the only name left of that file' if at.st_nlink == 1 else
                            ' (a name of that file, which has %d names in all)' % at.st_nlink)
                else:
                    note = ' (another file than the one this save wrote there: left as it is)'
                parts.append('the changed image, under the temporary name this save wrote it to (another program may '
                             'have written into it), is kept as %s%s' % (private, note))
                kept.append(private)
            elif unseen != self.MISSING:             # a failed look proves nothing: kept, never taken off, and named
                parts.append('the changed image, under the temporary name this save wrote it to, is kept as %s, which '
                             'could not be looked at (%s): it may be the only name left of the changed image; it is '
                             'never taken off: check it' % (private, unseen))
                kept.append(private)
            elif taken is None and not self._same(now, mine):
                if links:
                    parts.append('the changed image has no name left on the disk: nothing is under its temporary '
                                 'name %s any more (the image in memory is unchanged)' % private)
                else:
                    parts.append('the changed image has no name left on the disk: without hard links its temporary '
                                 'name went with the move onto the image\'s name (the image in memory is unchanged)')
        return '; '.join(parts), kept, free

    def _second(self, now, st):
        """The note for a kept file ST that is a second name of the file under the image's name (NOW), else ''."""
        if not self._same(now, st):
            return ''
        return (' (a second name of the file under its name), no independent backup: both names are one file, and a '
                'write through either changes what both hold')

    @staticmethod
    def _stat(host):
        """os.lstat of HOST, or None when there is nothing to look at (or it cannot be looked at). Only for what a
        message says; whether a name is kept or may be taken off goes by _look."""
        try:
            return os.lstat(host)
        except (OSError, TypeError):
            return None

    @staticmethod
    def _take_off_once(host):
        """HOST, the save's temporary name once it is proved a second name of a file kept under another name, taken
        off with ONE os.remove, never retried and never repeated by a clean-up: None when it went (or nothing was
        under it any more), else why it did not (an I/O error, no permission): the name is then kept, and the caller
        names it. A second try could take off another file put under the name after a removal that went through, or
        the last name of the changed image after another program replaced the image's name."""
        try:
            os.remove(host)
        except FileNotFoundError:
            return None
        except OSError as exc:
            return str(exc)
        return None

    MISSING = 'nothing is under the name'

    @classmethod
    def _look(cls, host):
        """HOST looked at: (its os.lstat, None); (None, MISSING) only when the look says nothing is there
        (FileNotFoundError, or NotADirectoryError for a folder that is a file); (None, why) when it could not be looked
        at (an I/O error, no permission): a failed look never counts as a name that is gone."""
        try:
            return os.lstat(host), None
        except (FileNotFoundError, NotADirectoryError):
            return None, cls.MISSING
        except OSError as exc:
            return None, 'the look at it failed: %s' % exc

    @staticmethod
    def _same(st, other):
        """Whether ST and OTHER (os.lstat results or None) are one file (the same device and inode)."""
        return st is not None and other is not None and (st.st_dev, st.st_ino) == (other.st_dev, other.st_ino)

    def _holds_opened(self, old):
        """Whether the file OLD still holds the bytes this image was opened from."""
        return hashlib.sha256(Path(old).read_bytes()).hexdigest() == self._opened_sha

    @staticmethod
    def _separate_copy(path, whole):
        """WHOLE, the changed image, kept beside PATH as a new file (STEM.changed.adf, then STEM.changed-2.adf and on):
        made only where nothing is (O_EXCL, and O_NOFOLLOW where the host has it) and written through that same
        descriptor, never by a move onto the name, so a file that takes the name is never replaced. It is then read
        back through the name (read_back: through one open file, and the name looked at again after the read while
        that file is open): when another file has the name by then (at the open, or at the look after the read),
        or nothing does, that is left as it is and the next name is tried. A write that fails, a read or a look that
        fails, a copy that changed while it was read back (written into in place: its bytes, size or times), or a
        copy that does not read back as written, takes nothing off: what is under the name then may be
        another program's (put there, or written into this file), and neither the name nor the inode tells; it is
        kept as it is and named (KeptFiles). Its path, as the last look saw it (read_back, THE LAST OBSERVATION)."""
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
        for n in range(1, 100):
            copy = str(path.with_name('%s.changed%s%s' % (path.stem, '' if n == 1 else '-%d' % n, path.suffix)))
            try:
                fd = os.open(copy, flags, 0o644)
            except FileExistsError:
                continue
            made = os.fstat(fd)
            try:
                with os.fdopen(fd, 'wb') as out:
                    out.write(whole)
                    out.flush()
                    os.fsync(out.fileno())
            except Exception as exc:
                raise KeptFiles(KEPT_AS_IT_IS % (copy, exc), (copy,)) from exc
            data, kind, why = read_back(copy, made)
            if kind in (READ_GONE, READ_OTHER):
                continue                             # taken off, or another file took the name: left as it is
            if kind == READ_CHANGED:
                raise KeptFiles('%s does not read back as the changed image (%s): it is kept as it is: do not use '
                                'it; check it and take it off by hand' % (copy, why), (copy,))
            if kind:
                raise KeptFiles('%s could not be read back once written (%s): it is kept as it is: do not use it; '
                                'check it and take it off by hand' % (copy, why), (copy,))
            if data != whole:
                raise KeptFiles('%s does not read back as the changed image (another program may have written '
                                'into it): it is kept as it is: do not use it; check it and take it off by hand'
                                % copy, (copy,))
            return Path(copy)
        raise AdfError('%s is not saved over, and no free name for the changed image was found beside it' % path)

    # ---- blocks

    def _block(self, n):
        return self.data[n * BLOCK:(n + 1) * BLOCK]

    def _words(self, n):
        return list(struct.unpack('>%dI' % LONGS, bytes(self._block(n))))

    def _put(self, n, block):
        self._need_writable()
        self.data[n * BLOCK:(n + 1) * BLOCK] = block

    def _seal(self, n, at=L_CHECKSUM):
        block = bytearray(self._block(n))
        struct.pack_into('>I', block, at * 4, header_checksum(block, at))
        self._put(n, block)

    def _need_writable(self):
        if not self.writable:
            raise AdfError('the image is open read-only (an existing image changes only when opened writable; '
                           'the command line: --write)')

    def _bitmap_blocks(self):
        root = self._words(self.root)
        pages = [b for b in root[L_BM_PAGES:L_BM_PAGES + 25] if b]
        if root[L_BM_EXT]:
            raise AdfError('the root names a bitmap extension block: not a floppy layout')
        return pages

    def _load_free(self):
        if self._free is None:
            self._free = self._read_bitmap()

    def _read_bitmap(self):
        """The bitmap blocks' bits as a list, True = free (blocks 0 and 1 are not in the bitmap: False)."""
        free = [False] * self.blocks
        bits = self.blocks - 2
        for i, page in enumerate(self._bitmap_blocks()):
            if not 2 <= page < self.blocks:
                raise AdfError('the bitmap block number %d is outside the disk' % page)
            words = self._words(page)
            for w in range(1, LONGS):
                base = (i * (LONGS - 1) + w - 1) * 32
                if base >= bits:
                    break
                word = words[w]
                for bit in range(32):
                    k = base + bit
                    if k >= bits:
                        break
                    free[k + 2] = bool(word >> bit & 1)
        return free

    def _write_bitmap(self):
        if not self.writable or self._free is None:
            return
        bits = self.blocks - 2
        for i, page in enumerate(self._bitmap_blocks()):
            words = [0] * LONGS
            for w in range(1, LONGS):
                base = (i * (LONGS - 1) + w - 1) * 32
                value = 0
                for bit in range(32):
                    k = base + bit
                    if k < bits and self._free[k + 2]:
                        value |= 1 << bit
                words[w] = value
            block = bytearray(struct.pack('>%dI' % LONGS, *words))
            struct.pack_into('>I', block, 0, header_checksum(block, 0))
            self._put(page, block)

    def free_blocks(self):
        self._load_free()
        return sum(1 for b in range(2, self.blocks) if self._free[b])

    def _allocate(self, count, what):
        self._load_free()
        order = list(range(self.root, self.blocks)) + list(range(2, self.root))
        got = []
        for b in order:
            if self._free[b]:
                got.append(b)
                if len(got) == count:
                    break
        if len(got) < count:
            raise DiskFull(what, count, len(got))
        for b in got:
            self._free[b] = False
        return got

    def _release(self, numbers):
        self._load_free()
        for b in numbers:
            self._free[b] = True

    def _touch_root(self, when):
        # the root's dates only: its word -4 (next_hash) stays as it is, 0 or the disk's DOS type (any other value
        # failed check, so the image was never opened writable)
        stamp = amiga_date(when)
        root = self._words(self.root)
        root[L_DATE:L_DATE + 3] = stamp
        root[L_V_DATE:L_V_DATE + 3] = stamp
        self._rewrite(self.root, root)     # the name's bytes are in those longwords
        self._write_bitmap()               # every change ends here: the bytes are a whole image after each

    # ---- entries

    def volume_name(self):
        block = self._block(self.root)
        return bytes(block[B_NAME + 1:B_NAME + 1 + min(block[B_NAME], NAME_MAX)]).decode('latin-1')

    def _entry_name(self, n):
        block = self._block(n)
        return bytes(block[B_NAME + 1:B_NAME + 1 + min(block[B_NAME], NAME_MAX)])

    def _chain(self, words):
        """The block numbers of a directory's entries (its hash table's chains), each once."""
        seen = set()
        for slot in range(HT_SIZE):
            n = words[L_TABLE + slot]
            while n and n not in seen:
                if not 2 <= n < self.blocks:
                    raise AdfError('a hash chain points outside the disk (%d)' % n)
                seen.add(n)
                yield n
                n = self._words(n)[L_HASH_CHAIN]

    def _find(self, parent, raw):
        words = self._words(parent)
        n = words[L_TABLE + name_hash(raw, self.intl)]
        seen = set()
        while n and n not in seen:
            seen.add(n)
            if same_name(self._entry_name(n), raw, self.intl):
                return n
            n = self._words(n)[L_HASH_CHAIN]
        return 0

    def _lookup(self, parts):
        """The block of the entry at PARTS (the root for []), or AdfError when a part is missing."""
        n = self.root
        for i, part in enumerate(parts):
            if i and self._words(n)[L_SEC_TYPE] != ST_USERDIR:
                raise AdfError('%s is a file, not a folder' % '/'.join(parts[:i]))
            n = self._find(n, name_bytes(part))
            if not n:
                raise AdfError('%s: not on the disk' % '/'.join(parts[:i + 1]))
        return n

    def _describe(self, n, parent_parts):
        words = self._words(n)
        block = self._block(n)
        sec = words[L_SEC_TYPE]
        kind = ('dir' if sec == ST_USERDIR else 'file' if sec == ST_FILE else
                'link' if sec in (ST_SOFTLINK, ST_LINKDIR, ST_LINKFILE) else '?')
        comment = bytes(block[B_COMMENT + 1:B_COMMENT + 1 + min(block[B_COMMENT], COMMENT_MAX)]).decode('latin-1')
        name = self._entry_name(n).decode('latin-1')
        return Entry(tuple(parent_parts) + (name,), kind, words[L_BYTE_SIZE] if kind == 'file' else 0,
                     tuple(words[L_DATE:L_DATE + 3]), words[L_PROTECT], comment, n)

    def _folder(self, path):
        parts = split_path(path)
        n = self._lookup(parts)
        if n != self.root and self._words(n)[L_SEC_TYPE] != ST_USERDIR:
            raise AdfError('%s is a file, not a folder' % path)
        return n, tuple(parts)

    def _entries(self, n, parts):
        out = [self._describe(e, parts) for e in self._chain(self._words(n))]
        return sorted(out, key=lambda e: bytes(amiga_upper(c, self.intl) for c in e.name.encode('latin-1')))

    def listdir(self, path=''):
        """The entries of the folder at PATH ('' the root), sorted by name as AmigaDOS compares them."""
        return self._entries(*self._folder(path))

    def walk(self, path=''):
        """Every entry under PATH, folders before their contents, in name order (a folder met twice, a loop on a
        damaged disk, is not entered again)."""
        n, parts = self._folder(path)
        return self._walk(n, parts, {n})

    def _walk(self, n, parts, seen):
        for entry in self._entries(n, parts):
            yield entry
            if entry.kind == 'dir' and entry.block not in seen:
                seen.add(entry.block)
                for inner in self._walk(entry.block, entry.parts, seen):
                    yield inner

    def exists(self, path):
        try:
            self._lookup(split_path(path))
            return True
        except AdfError:
            return False

    def stat(self, path):
        parts = split_path(path)
        if not parts:
            raise AdfError('the root is the volume, not an entry')
        return self._describe(self._lookup(parts), parts[:-1])

    def _file_blocks(self, header):
        """(data block numbers in order, extension block numbers) of the file whose header is HEADER."""
        words = self._words(header)
        data, ext = [], []
        count = words[L_HIGH_SEQ]
        table = words
        seen = {header}
        while True:
            if count > HT_SIZE:
                raise AdfError('a block of file %d lists %d data blocks, more than %d' % (header, count, HT_SIZE))
            data.extend(table[L_TABLE + HT_SIZE - 1 - i] for i in range(count))
            nxt = table[L_EXTENSION]
            if not nxt:
                break
            if nxt in seen or not 2 <= nxt < self.blocks:
                raise AdfError('the extension chain of block %d is broken (%d)' % (header, nxt))
            seen.add(nxt)
            ext.append(nxt)
            table = self._words(nxt)
            if table[L_TYPE] != T_LIST:
                raise AdfError('block %d is no extension block (type %d)' % (nxt, table[L_TYPE]))
            count = table[L_HIGH_SEQ]
        return data, ext

    def read_file(self, path):
        """The bytes of the file at PATH, every block's checksum and (OFS) data head checked on the way."""
        return self._read_blocks(self._lookup(split_path(path)), path)

    def _read_blocks(self, n, path):
        words = self._words(n)
        if words[L_SEC_TYPE] != ST_FILE:
            raise AdfError('%s is not a file' % path)
        size = words[L_BYTE_SIZE]
        data, _ext = self._file_blocks(n)
        out = bytearray()
        for seq, b in enumerate(data, 1):
            if not 2 <= b < self.blocks:
                raise AdfError('%s: data block number %d is outside the disk' % (path, b))
            if self.ofs:
                head = self._words(b)
                if head[L_TYPE] != T_DATA or head[L_KEY] != n or head[L_HIGH_SEQ] != seq:
                    raise AdfError('%s: block %d is not its data block %d (type %d, file %d, sequence %d)'
                                   % (path, b, seq, head[L_TYPE], head[L_KEY], head[L_HIGH_SEQ]))
                if header_checksum(self._block(b)) != head[L_CHECKSUM]:
                    raise AdfError('%s: data block %d has a bad checksum' % (path, b))
                length = head[L_SIZE]
                if length > OFS_PAYLOAD:
                    raise AdfError('%s: data block %d holds %d bytes, more than %d' % (path, b, length, OFS_PAYLOAD))
                out += self._block(b)[24:24 + length]
            else:
                out += self._block(b)
        if len(out) < size:
            raise AdfError('%s: its blocks hold %d bytes, its header says %d' % (path, len(out), size))
        return bytes(out[:size])

    # ---- changes

    def _link(self, parent, n, raw):
        """Entry N into PARENT's bucket for RAW, its chain kept in block number order."""
        words = self._words(parent)
        slot = L_TABLE + name_hash(raw, self.intl)
        first = words[slot]
        if not first or n < first:
            self._set_long(n, L_HASH_CHAIN, first)
            words[slot] = n
            self._rewrite(parent, words)
            return
        prev = first
        while True:
            nxt = self._words(prev)[L_HASH_CHAIN]
            if not nxt or n < nxt:
                self._set_long(n, L_HASH_CHAIN, nxt)
                self._set_long(prev, L_HASH_CHAIN, n)
                return
            prev = nxt

    def _unlink(self, parent, n, raw):
        words = self._words(parent)
        slot = L_TABLE + name_hash(raw, self.intl)
        nxt = self._words(n)[L_HASH_CHAIN]
        if words[slot] == n:
            words[slot] = nxt
            self._rewrite(parent, words)
            return
        prev = words[slot]
        while prev:
            after = self._words(prev)[L_HASH_CHAIN]
            if after == n:
                self._set_long(prev, L_HASH_CHAIN, nxt)
                return
            prev = after
        raise AdfError('block %d is not in its folder\'s chain' % n)

    def _rewrite(self, n, words):
        """Block N's longwords replaced by WORDS (its name and comment bytes are in those words), checksum again."""
        block = bytearray(struct.pack('>%dI' % LONGS, *words))
        struct.pack_into('>I', block, L_CHECKSUM * 4, header_checksum(block))
        self._put(n, block)

    def _set_long(self, n, index, value):
        words = self._words(n)
        words[index] = value
        self._rewrite(n, words)

    def _header(self, n, parent, raw, sec, when, protect=0, comment=b''):
        words = [0] * LONGS
        words[L_TYPE], words[L_KEY] = T_HEADER, n
        words[L_PROTECT] = protect & MASK
        words[L_DATE:L_DATE + 3] = amiga_date(when)
        words[L_PARENT], words[L_SEC_TYPE] = parent, sec
        block = bytearray(struct.pack('>%dI' % LONGS, *words))
        block[B_COMMENT] = len(comment)
        block[B_COMMENT + 1:B_COMMENT + 1 + len(comment)] = comment
        block[B_NAME] = len(raw)
        block[B_NAME + 1:B_NAME + 1 + len(raw)] = raw
        return block

    def _parent_of(self, parts, make=False, when=None):
        """The folder at PARTS (made, with the folders above it, when MAKE: the room for all of them is looked at
        first, so a full disk refuses before one is made)."""
        for part in parts:
            name_bytes(part)               # every name first: a refusal changes nothing
        if make:
            missing, n = 0, self.root
            for part in parts:
                n = self._find(n, name_bytes(part)) if n else 0
                if n and self._words(n)[L_SEC_TYPE] != ST_USERDIR:
                    break
                missing += not n
            if missing > self.free_blocks():
                raise DiskFull('the folders of ' + '/'.join(parts), missing, self.free_blocks())
        n = self.root
        for i, part in enumerate(parts):
            raw = name_bytes(part)
            found = self._find(n, raw)
            if not found:
                if not make:
                    raise AdfError('%s: no such folder on the disk' % '/'.join(parts[:i + 1]))
                found = self._new_dir(n, raw, when)
            elif self._words(found)[L_SEC_TYPE] != ST_USERDIR:
                raise AdfError('%s is a file, not a folder' % '/'.join(parts[:i + 1]))
            n = found
        return n

    def _new_dir(self, parent, raw, when, protect=0, comment=b''):
        (n,) = self._allocate(1, 'the folder ' + raw.decode('latin-1'))
        block = self._header(n, parent, raw, ST_USERDIR, when, protect, comment)
        struct.pack_into('>I', block, L_CHECKSUM * 4, header_checksum(block))
        self._put(n, block)
        self._link(parent, n, raw)
        return n

    def mkdir(self, path, parents=True, when=None, protect=0, comment=b''):
        """The folder at PATH (and its parents when PARENTS), kept when it is there; its block number. PROTECT and
        COMMENT are given to the folder made when PARENTS is False (clean copies them)."""
        self._need_writable()
        parts = split_path(path)
        if not parts:
            raise AdfError('the root is there already')
        comment = comment.encode('latin-1') if isinstance(comment, str) else bytes(comment)
        if len(comment) > COMMENT_MAX:
            raise AdfError('%s: a comment has at most %d characters' % (path, COMMENT_MAX))
        if parents:
            n = self._parent_of(parts, make=True, when=when)
        else:
            parent = self._parent_of(parts[:-1], when=when)
            raw = name_bytes(parts[-1])
            found = self._find(parent, raw)
            if found:
                if self._words(found)[L_SEC_TYPE] != ST_USERDIR:
                    raise AdfError('%s is a file, not a folder' % path)
                n = found
            else:
                n = self._new_dir(parent, raw, when, protect, comment)
        self._touch_root(when)
        return n

    def remove(self, path, when=None):
        """The file (or empty folder) at PATH taken off the disk, its blocks free again (the volume's date WHEN)."""
        self._need_writable()
        parts = split_path(path)
        if not parts:
            raise AdfError('the root cannot be removed')
        parent = self._lookup(parts[:-1])
        raw = name_bytes(parts[-1])
        n = self._find(parent, raw)
        if not n:
            raise AdfError('%s: not on the disk' % path)
        words = self._words(n)
        if words[L_SEC_TYPE] == ST_USERDIR:
            if any(words[L_TABLE:L_TABLE + HT_SIZE]):
                raise AdfError('%s: the folder is not empty' % path)
            numbers = [n]
        else:
            data, ext = self._file_blocks(n)
            numbers = [n] + data + ext
        self._unlink(parent, n, self._entry_name(n))
        self._release(numbers)
        self._touch_root(when)

    def add_file(self, path, data, when=None, protect=0, comment='', replace=False, parents=True):
        """DATA as the file at PATH (its folders made when PARENTS); refused when the name is taken (a folder, or a
        file unless REPLACE) or the disk is full, before any block changes. Returns its header's block number."""
        self._need_writable()
        parts = split_path(path)
        if not parts:
            raise AdfError('a file needs a name')
        for part in parts:
            name_bytes(part)               # every name first: a refusal changes nothing
        raw = name_bytes(parts[-1])
        comment = comment.encode('latin-1') if isinstance(comment, str) else bytes(comment)
        if len(comment) > COMMENT_MAX:
            raise AdfError('%s: a comment has at most %d characters' % (path, COMMENT_MAX))
        data = bytes(data)
        # the room first, the folders' blocks counted, so a refusal changes nothing
        self._load_free()
        missing = 0
        n = self.root
        for part in parts[:-1]:
            found = self._find(n, name_bytes(part)) if n else 0
            if found and self._words(found)[L_SEC_TYPE] != ST_USERDIR:
                raise AdfError('%s is a file, not a folder' % part)
            if not found:
                if not parents:
                    raise AdfError('%s: no such folder on the disk' % '/'.join(parts[:-1]))
                missing += 1
            n = found
        old = self._find(n, raw) if n else 0
        freed = 0
        if old:
            if self._words(old)[L_SEC_TYPE] == ST_USERDIR:
                raise AdfError('%s is a folder' % path)
            if not replace:
                raise AdfError('%s is on the disk already (replace=True to write over it)' % path)
            d, e = self._file_blocks(old)
            freed = 1 + len(d) + len(e)
        need = missing + blocks_for(len(data), self.dos_type)
        have = self.free_blocks() + freed
        if need > have:
            raise DiskFull('/'.join(parts), need, have)
        parent = self._parent_of(parts[:-1], make=parents, when=when)
        if old:
            self.remove('/'.join(parts), when=when)
        return self._write_file(parent, raw, data, when, protect, comment)

    def _write_file(self, parent, raw, data, when, protect, comment):
        per = OFS_PAYLOAD if self.ofs else BLOCK
        chunks = [data[i:i + per] for i in range(0, len(data), per)]
        ext_count = max(0, -(-len(chunks) // HT_SIZE) - 1)
        numbers = self._allocate(1 + len(chunks) + ext_count, raw.decode('latin-1'))
        header = numbers[0]
        # header, its 72 data blocks, then an extension block before each next 72
        data_blocks, ext_blocks, at = [], [], 1
        for group in range(ext_count + 1):
            if group:
                ext_blocks.append(numbers[at])
                at += 1
            take = chunks[group * HT_SIZE:(group + 1) * HT_SIZE]
            data_blocks.extend(numbers[at:at + len(take)])
            at += len(take)
        for seq, (b, chunk) in enumerate(zip(data_blocks, chunks), 1):
            if self.ofs:
                words = [0] * 6
                words[L_TYPE], words[L_KEY], words[L_HIGH_SEQ], words[L_SIZE] = T_DATA, header, seq, len(chunk)
                words[L_FIRST_DATA] = data_blocks[seq] if seq < len(data_blocks) else 0
                block = bytearray(struct.pack('>6I', *words) + chunk + bytes(OFS_PAYLOAD - len(chunk)))
                struct.pack_into('>I', block, L_CHECKSUM * 4, header_checksum(block))
            else:
                block = bytearray(chunk + bytes(BLOCK - len(chunk)))
            self._put(b, block)
        groups = [data_blocks[i:i + HT_SIZE] for i in range(0, len(data_blocks), HT_SIZE)] or [[]]
        for i, b in enumerate(ext_blocks):
            words = [0] * LONGS
            words[L_TYPE], words[L_KEY] = T_LIST, b
            entries = groups[i + 1]
            words[L_HIGH_SEQ] = len(entries)
            for k, d in enumerate(entries):
                words[L_TABLE + HT_SIZE - 1 - k] = d
            words[L_PARENT] = header
            words[L_EXTENSION] = ext_blocks[i + 1] if i + 1 < len(ext_blocks) else 0
            words[L_SEC_TYPE] = ST_FILE
            self._rewrite(b, words)
        block = self._header(header, parent, raw, ST_FILE, when, protect, comment)
        words = list(struct.unpack('>%dI' % LONGS, bytes(block)))
        words[L_HIGH_SEQ] = len(groups[0])
        for k, d in enumerate(groups[0]):
            words[L_TABLE + HT_SIZE - 1 - k] = d
        words[L_FIRST_DATA] = data_blocks[0] if data_blocks else 0
        words[L_BYTE_SIZE] = len(data)
        words[L_EXTENSION] = ext_blocks[0] if ext_blocks else 0
        self._rewrite(header, words)
        self._link(parent, header, raw)
        self._touch_root(when)
        return header

    def add_tree(self, source, to='', when=None, when_from_files=True, replace=False):
        """Every file and folder under the host folder SOURCE into the image's folder TO, in name order. Each entry's
        date is its modification time (WHEN_FROM_FILES), else WHEN (a Unix time; None: now) for every entry and the
        volume alike, so a fixed WHEN makes the same image from the same folder at any time (in any time zone when it
        is a UtcTime). Returns the image paths written."""
        source = Path(source)
        written = []
        base = split_path(to)

        def date_of(host):
            return host.stat().st_mtime if when_from_files else when

        # every host entry looked at before the image changes: each of its names as the host has it, before they are
        # joined into an image path (a host name such as 'a\\b' would otherwise be read as the folder a and its b)
        tree = []
        for host in sorted(source.rglob('*')):
            rel = host.relative_to(source).parts
            for part in rel:
                host_name_ok(part, host)
            if host.is_symlink() or not (host.is_dir() or host.is_file()):
                raise AdfError('%s: neither a plain file nor a folder; nothing added' % host)
            tree.append((host, rel))
        if base:
            self.mkdir('/'.join(base), when=when)
        for host, rel in tree:
            target = '/'.join(base + list(rel))
            if host.is_dir():
                self.mkdir(target, when=date_of(host))
            else:
                self.add_file(target, host.read_bytes(), when=date_of(host), replace=replace)
            written.append(target)
        self._touch_root(when)             # the volume changed now, or at the fixed time
        return written

    # ---- the check

    def check(self):
        """Every finding about the image's structure: [] when the boot block, the root, every header, extension and
        data block, every hash chain and the bitmap agree. It changes nothing."""
        problems = []
        root = self._words(self.root)
        if header_checksum(self._block(self.root)) != root[L_CHECKSUM]:
            problems.append('the root block %d has a bad checksum' % self.root)
        if root[L_BM_FLAG] != MASK:
            problems.append('the root marks its bitmap as not valid (AmigaDOS validates the disk when it mounts it)')
        why = bad_stored_name(self._block(self.root))
        if why:
            problems.append('the volume name: ' + why)
        if root[L_HASH_CHAIN] not in (0, struct.unpack('>I', bytes(self.data[:4]))[0]):
            problems.append('root word -4 holds %#x, neither 0 nor the DOS type' % root[L_HASH_CHAIN])
        boot_root = struct.unpack('>I', bytes(self.data[8:12]))[0]
        if boot_root not in (0, 880, self.root):
            problems.append('the boot block names root block %d' % boot_root)
        try:
            pages = self._bitmap_blocks()
        except AdfError as exc:
            return problems + [str(exc)]
        needed = -(-(self.blocks - 2) // ((LONGS - 1) * 32))
        if len(pages) < needed:
            problems.append('the root lists %d bitmap blocks, the disk needs %d' % (len(pages), needed))
        owner = {}

        def own(n, what):
            if not 2 <= n < self.blocks:
                problems.append('%s: block number %d is outside the disk' % (what, n))
                return False
            if n in owner:
                problems.append('block %d belongs to both %s and %s' % (n, owner[n], what))
                return False
            owner[n] = what
            return True

        own(self.root, 'the root')
        for page in pages:
            if own(page, 'the bitmap') and header_checksum(self._block(page), 0) != self._words(page)[0]:
                problems.append('the bitmap block %d has a bad checksum' % page)

        def scan(dir_block, words, path):
            names = {}                     # the folded names of this folder, for doubles
            for slot in range(HT_SIZE):
                n = words[L_TABLE + slot]
                hops = 0
                while n:
                    hops += 1
                    if hops > self.blocks:
                        problems.append('%s: a hash chain loops' % (path or 'the root'))
                        break
                    name = path + '/' if path else ''
                    if not 2 <= n < self.blocks:
                        problems.append('%s: a hash chain points outside the disk (%d)' % (path or 'the root', n))
                        break
                    w = self._words(n)
                    raw = self._entry_name(n)
                    here = name + raw.decode('latin-1')
                    if n in owner:
                        problems.append('block %d belongs to both %s and %s' % (n, owner[n], here))
                        break
                    owner[n] = here
                    if w[L_TYPE] != T_HEADER or w[L_KEY] != n:
                        problems.append('%s: block %d is no header of its own (type %d, key %d)'
                                        % (here, n, w[L_TYPE], w[L_KEY]))
                        break
                    if header_checksum(self._block(n)) != w[L_CHECKSUM]:
                        problems.append('%s: header block %d has a bad checksum' % (here, n))
                    if w[L_PARENT] != dir_block:
                        problems.append('%s: its parent field is %d, its folder is %d' % (here, w[L_PARENT], dir_block))
                    why = bad_stored_name(self._block(n))
                    if why:
                        problems.append('%s: %s' % (here, why))
                    elif name_hash(raw, self.intl) != slot:
                        problems.append('%s: it hangs in bucket %d, its name hashes to %d'
                                        % (here, slot, name_hash(raw, self.intl)))
                    key = bytes(amiga_upper(c, self.intl) for c in raw)
                    if key in names:
                        problems.append('%s: the same name as %s in one folder (AmigaDOS compares names without '
                                        'case)' % (here, names[key]))
                    else:
                        names[key] = here
                    if self._block(n)[B_COMMENT] > COMMENT_MAX:
                        problems.append('%s: a comment of %d characters, at most %d fit'
                                        % (here, self._block(n)[B_COMMENT], COMMENT_MAX))
                    if w[L_SEC_TYPE] == ST_USERDIR:
                        scan(n, w, here)
                    elif w[L_SEC_TYPE] == ST_FILE:
                        scan_file(n, w, here)
                    else:
                        problems.append('%s: secondary type %#x is neither a file nor a folder' % (here, w[L_SEC_TYPE]))
                    n = w[L_HASH_CHAIN]

        def scan_file(n, w, here):
            try:
                data, ext = self._file_blocks(n)
            except AdfError as exc:
                problems.append('%s: %s' % (here, exc))
                return
            for e in ext:
                if own(e, here + ' (extension)'):
                    ew = self._words(e)
                    if ew[L_KEY] != e or ew[L_PARENT] != n or ew[L_SEC_TYPE] != ST_FILE:
                        problems.append('%s: extension block %d does not name itself and its file' % (here, e))
                    if header_checksum(self._block(e)) != ew[L_CHECKSUM]:
                        problems.append('%s: extension block %d has a bad checksum' % (here, e))
            size = w[L_BYTE_SIZE]
            per = OFS_PAYLOAD if self.ofs else BLOCK
            if len(data) != -(-size // per):
                problems.append('%s: %d bytes need %d data blocks, its tables list %d'
                                % (here, size, -(-size // per), len(data)))
            if w[L_FIRST_DATA] != (data[0] if data else 0):
                problems.append('%s: its first data field is %d, its table starts at %d'
                                % (here, w[L_FIRST_DATA], data[0] if data else 0))
            total = 0
            for seq, b in enumerate(data, 1):
                if not own(b, '%s (data %d)' % (here, seq)):
                    continue
                if self.ofs:
                    dw = self._words(b)
                    want_next = data[seq] if seq < len(data) else 0
                    if dw[L_TYPE] != T_DATA or dw[L_KEY] != n or dw[L_HIGH_SEQ] != seq or \
                            dw[L_FIRST_DATA] != want_next:
                        problems.append('%s: data block %d does not head as its block %d of %d'
                                        % (here, b, seq, len(data)))
                    if header_checksum(self._block(b)) != dw[L_CHECKSUM]:
                        problems.append('%s: data block %d has a bad checksum' % (here, b))
                    want = min(OFS_PAYLOAD, max(0, size - (seq - 1) * OFS_PAYLOAD))
                    if dw[L_SIZE] != want:
                        problems.append('%s: data block %d (its block %d) says it holds %d bytes; in a file of %d '
                                        'bytes it holds %d' % (here, b, seq, dw[L_SIZE], size, want))
                    total += dw[L_SIZE]
            if self.ofs and total != size:
                problems.append('%s: its data blocks hold %d bytes, its header says %d' % (here, total, size))

        scan(self.root, root, '')
        try:
            free = self._read_bitmap()
        except AdfError as exc:
            return problems + [str(exc)]
        for b in range(2, self.blocks):
            if b in owner and free[b]:
                problems.append('block %d (%s) is in use but free in the bitmap' % (b, owner[b]))
            elif b not in owner and not free[b]:
                problems.append('block %d is marked used and belongs to nothing' % b)
        return problems

    def info(self):
        files = dirs = size = 0
        for e in self.walk():
            if e.kind == 'dir':
                dirs += 1
            else:
                files += 1
                size += e.size
        free = self.free_blocks()
        root = self._words(self.root)
        return {'volume': self.volume_name(), 'fs': FS_NAMES.get(self.dos_type, READ_ONLY_TYPES.get(self.dos_type)),
                'geometry': 'hd' if self.blocks == GEOMETRY['hd'] else 'dd', 'blocks': self.blocks,
                'free_blocks': free, 'free_bytes': free * (OFS_PAYLOAD if self.ofs else BLOCK),
                'files': files, 'folders': dirs, 'file_bytes': size,
                'created': date_text(tuple(root[L_C_DATE:L_C_DATE + 3])),
                'changed': date_text(tuple(root[L_V_DATE:L_V_DATE + 3]))}

    def plan_host(self, entries, strip, out_real, reserved=None, keep=None):
        """Where each of ENTRIES (from walk, folders before their contents) goes under the real host folder
        OUT_REAL, its first STRIP parts dropped: ([(entry, parts, host path)], [(entry, why not)]). Nothing is made.
        Refused: a link or an unknown kind on the disk, a name the host reads otherwise, a link or a file on the way
        on the host, a path outside OUT_REAL, a path that would land on one already taken where the host ignores
        case (RESERVED: {casefolded path: what holds it}, such as the pull's receipt), a host path that may not take
        it (target_problem: the image being read, KEEP; a hard-linked file; a folder where a file goes or the other
        way round), and everything inside a refused folder."""
        taken = dict(reserved or {})
        plan, refused, refused_dirs = [], [], []
        for e in entries:
            rel = e.parts[strip:]
            if any(e.parts[:len(d)] == d for d in refused_dirs):
                refused.append((e, 'it is inside a folder that is not written'))
                continue
            host, why = None, None
            if e.kind not in ('file', 'dir'):
                why = 'a link on the disk, never followed' if e.kind == 'link' else 'neither a file nor a folder'
            if not why:
                host, why = host_target(out_real, rel)
            if not why:
                why = target_problem(host, e.kind, keep)
            if not why:
                key = '/'.join(rel).casefold()
                if key in taken:
                    why = 'it lands on %s where the host ignores case' % taken[key]
                else:
                    taken[key] = e.path
            if why:
                refused.append((e, why))
                if e.kind == 'dir':
                    refused_dirs.append(e.parts)
                continue
            plan.append((e, rel, host))
        return plan, refused

    def extract(self, out, path='', force=False, times=True):
        """The entries under PATH (a file or a folder; '' all) into the host folder OUT, folders made. OUT itself
        must not be a link. Every host path is checked first (plan_host; the image's own file is never written over)
        and an existing host file is refused unless FORCE, which replaces it whole (publish_file); any refusal stops
        the whole extract before anything is made; a disk with boot code is refused first (BootCode), however it was
        opened. Returns [(image path, host path, bytes, sha256)] for the files."""
        found = self.boot_findings()
        if found:
            raise BootCode(self.path, found, 'nothing extracted')
        out = Path(out)
        if out.is_symlink() or (out.exists() and not out.is_dir()):
            raise AdfError('%s is a link or not a folder: nothing extracted' % out)
        parts = split_path(path)
        if parts and self.stat(path).kind == 'file':
            entries = [self.stat(path)]
            strip = len(parts) - 1
        else:
            entries = list(self.walk(path))
            strip = len(parts)
        out_real = os.path.realpath(str(out))
        keep = Keep(self.path)
        plan, refused = self.plan_host(entries, strip, out_real, keep=keep)
        if refused:
            raise AdfError('nothing extracted: %s' % '; '.join('%s: %s' % (e.path, why) for e, why in refused[:5]))
        if not force:
            there = [host for e, _rel, host in plan if e.kind == 'file' and os.path.lexists(host)]
            if there:
                raise AdfError('nothing extracted: %s is there already (force=True to write over it)' % there[0])
        out.mkdir(parents=True, exist_ok=True)
        rows = []
        for e, rel, _host in plan:
            data = None if e.kind == 'dir' else self._read_blocks(e.block, e.path)
            try:
                host = put_host(out_real, rel, data, force, e.date if times else None, keep)
            except KeptFiles as exc:
                raise KeptFiles('%s is not extracted whole (%d files before it are): %s' % (e.path, len(rows), exc),
                                exc.kept) from exc
            if data is not None:
                rows.append((e.path, host, len(data), hashlib.sha256(data).hexdigest()))
        return rows


# ---- the session copy and the pull-apart

def put_host(out_real, parts, data, force, date=None, keep=None):
    """The folder (DATA None) or the file PARTS made under the real host folder OUT_REAL, its path checked again
    right before (host_target: never through a link, never outside OUT_REAL; target_problem: never the image being
    read, KEEP, never a hard-linked file, never a folder for a file or the other way round). A new file is made only
    where nothing is (O_EXCL); with FORCE a file that is there is replaced whole through a temporary file beside it
    (publish_file), never truncated in place. Returns the host path; AdfError when it may not be made."""
    host, why = host_target(out_real, parts)
    if not why:
        why = target_problem(host, 'dir' if data is None else 'file', keep)
    if why:
        raise AdfError(why)
    if data is None:
        if not os.path.isdir(host):
            os.mkdir(host)
        return host
    stamp = None
    if date:
        dt = date_time(*date)
        if dt:
            stamp = time.mktime(dt.timetuple())
    if force and os.path.lexists(host):
        return publish_file(host, data, stamp)
    return create_new(host, data, stamp)


def emulator_lines(path, hd=False):
    """The lines that put the floppy image at PATH (as the emulator sees it) in DF0:, writable."""
    path = str(path)
    return {'fs_uae': ['floppy_drive_0 = %s' % path, 'writable_floppy_images = 1'],
            'amiberry': ['floppy0=%s' % path, 'floppy0type=%d' % (1 if hd else 0), 'floppy0wp=false']}


def linked_folder(path):
    """True when the host path PATH is itself a link (a symbolic link, or a junction where the host has them)."""
    path = str(path)
    isjunction = getattr(os.path, 'isjunction', None)
    return os.path.islink(path) or bool(isjunction and isjunction(path))


def session_copy(image, folder, name=None, emulator_path=None, force=False):
    """A writable copy of IMAGE in FOLDER for one emulator run: IMAGE checked first (a damaged one is refused, and one
    whose boot block holds boot code, BootCode, before the folder is made), then copied (mode 0644) and read back. NAME (default: IMAGE's own name) is one file name in FOLDER, never a path, and
    is checked as a host name (host_unsafe) before anything is made. FOLDER must not be a link (a linked folder would
    put the copy, under any name, somewhere else). The copy's path is checked as extract checks its files
    (host_target under FOLDER's real path: no link, inside it; target_problem: never the image being read, a link,
    a hard-linked file or a folder). Without FORCE the copy is made only where nothing is, also when something takes
    the name after these checks (publish_new); with FORCE an earlier copy is replaced whole (publish_file). Returns
    {copy, sha256, volume, fs, geometry, fs_uae, amiberry}; the lines name EMULATOR_PATH when given (the copy's path
    inside the emulator's container), else the copy's own path. HELD BACK IN THIS SNAPSHOT (SAVE_OVER_HELD): FORCE is
    refused first, before anything is looked at or made (SaveOverHeldBack); the copy without it is made as above."""
    name = Path(image).name if name is None else name
    if force and SAVE_OVER_HELD:
        raise SaveOverHeldBack(Path(folder) / str(name), 'a session copy with force=True')
    why = host_unsafe(name) if isinstance(name, str) else 'it is no text'
    if why:
        raise AdfError('no session copy made: the copy\'s name %r is not one file name for the folder: %s'
                       % (name, why))
    folder = Path(folder)
    if linked_folder(folder) or (folder.exists() and not folder.is_dir()):
        raise AdfError('%s is a link or not a folder: no session copy made' % folder)
    try:
        source = AdfImage.open(image)
    except BootCode as exc:                      # never into a drive: no copy, no folder made
        raise BootCode(image, exc.findings, 'no session copy made')
    problems = source.check()
    if problems:
        raise AdfError('%s is damaged, no session copy made: %s' % (image, '; '.join(problems[:5])))
    folder.mkdir(parents=True, exist_ok=True)
    if linked_folder(folder):                    # made a link meanwhile: mkdir takes a linked folder as there
        raise AdfError('%s is a link: no session copy made' % folder)
    copy = folder / name
    host, why = host_target(os.path.realpath(str(folder)), (name,))
    if not why:
        why = target_problem(host, 'file', Keep(image))
    if why:
        raise AdfError('no session copy made: %s' % why)
    if not force and os.path.lexists(host):
        raise AdfError('%s is there already%s' % (copy, over_hint(' (force=True to write over it)')))
    try:
        (publish_file if force else publish_new)(host, bytes(source.data))
    except KeptFiles as exc:
        raise KeptFiles('no session copy made: %s' % exc, exc.kept) from exc
    data = Path(host).read_bytes()
    if data != bytes(source.data):
        raise AdfError('%s does not read back as the image' % copy)
    info = source.info()
    out = {'copy': str(copy), 'sha256': hashlib.sha256(data).hexdigest(), 'volume': info['volume'], 'fs': info['fs'],
           'geometry': info['geometry']}
    out.update(emulator_lines(emulator_path or copy, info['geometry'] == 'hd'))
    return out


def pull(image, out, force=False):
    """IMAGE taken apart into the host folder OUT: every file and folder extracted, the image checked, and
    OUT/PULL.json written. Returns the receipt; its 'ok' is False when the check found a problem or a file could not
    be read (the files that could be read are still written). A disk with boot code is refused before anything is
    made (BootCode): a session copy starts without it, so a copy that comes back with it was written so by the run;
    clean copies its files onto a fresh disk, which can then be pulled. Without FORCE every file and the receipt are
    made only where nothing is: a file that arrives meanwhile is listed as unread, a receipt that arrives meanwhile
    is never written over (NameTaken, no receipt of this pull written); with FORCE an earlier receipt is replaced
    whole."""
    raw = Path(image).read_bytes()
    try:
        disk = AdfImage(raw, False, Path(image))
    except BootCode as exc:
        raise BootCode(image, exc.findings, 'nothing pulled (a session copy is made without boot code, so on a '
                       'session copy the run wrote it)')
    out = Path(out)
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise AdfError('%s is a link or not a folder: nothing pulled' % out)
    if out.exists() and any(out.iterdir()) and not force:
        raise AdfError('%s is not empty (force=True to pull into it)' % out)
    out_real = os.path.realpath(str(out))
    keep = Keep(image)
    receipt_path = os.path.join(out_real, RECEIPT)
    why = target_problem(receipt_path, 'file', keep)
    if why:
        raise AdfError('the receipt cannot be written, nothing pulled: %s' % why)
    problems = disk.check()
    files, unread, folders = [], [], []
    try:
        entries = list(disk.walk())
    except AdfError as exc:
        entries = []
        problems.append('the folders could not be walked: %s' % exc)
    # the receipt's name is taken first, as the host compares names, so no file of the disk lands on it
    plan, refused = disk.plan_host(entries, 0, out_real, {RECEIPT.casefold(): 'the pull\'s own receipt ' + RECEIPT},
                                   keep)
    unread.extend({'path': e.path, 'why': 'not written: ' + why} for e, why in refused)
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for e, rel, _host in plan:
        if any(e.parts[:len(d)] == d for d in failed):
            unread.append({'path': e.path, 'why': 'not written: it is inside a folder that could not be made'})
            continue
        try:
            data = None if e.kind == 'dir' else disk._read_blocks(e.block, e.path)
            put_host(out_real, rel, data, force, e.date, keep)
        except KeptFiles as exc:
            unread.append({'path': e.path, 'why': 'not written whole: %s' % exc})
            continue
        except (AdfError, OSError) as exc:
            unread.append({'path': e.path, 'why': str(exc)})
            if e.kind == 'dir':
                failed.append(e.parts)
            continue
        if data is None:
            folders.append(e.path)
        else:
            files.append({'path': e.path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                          'date': date_text(e.date)})
    info = disk.info() if not problems else {'volume': disk.volume_name(),
                                             'fs': FS_NAMES.get(disk.dos_type, READ_ONLY_TYPES.get(disk.dos_type))}
    receipt = {'format': 'AWPULL1', 'image': str(image), 'image_sha256': hashlib.sha256(raw).hexdigest(),
               'image_bytes': len(raw), 'volume': info.get('volume'), 'fs': info.get('fs'), 'out': str(out),
               'folders': folders, 'files': files, 'unread': unread, 'problems': problems,
               'ok': not problems and not unread}
    text = json.dumps(receipt, indent=1, sort_keys=True) + '\n'
    if force:                                    # the explicit replacement of an earlier receipt
        put_host(out_real, (RECEIPT,), text.encode('utf-8'), True, None, keep)
        return receipt
    # without FORCE OUT held nothing at the start: the receipt is made only where nothing is, whole or not at all,
    # so a receipt another pull wrote into OUT meanwhile is never written over (ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77)
    host, why = host_target(out_real, (RECEIPT,))
    if not why:
        why = target_problem(host, 'file', keep)
    if why:
        raise AdfError('no receipt written: %s (the files pulled are in %s)' % (why, out))
    try:
        publish_new(host, text.encode('utf-8'))
    except KeptFiles as exc:
        raise KeptFiles('no whole receipt of this pull written: %s (the files pulled are in %s)' % (exc, out),
                        exc.kept) from exc
    except NameTaken:
        raise NameTaken('%s appeared while the pull ran: nothing written over it and no receipt of this pull written '
                        '(the files pulled are in %s; --force replaces it)' % (host, out))
    return receipt


# ---- the content check (ADF-BOOTBLOCK-GUARD-77): what an exchange disk carries, judged apart from its boot block

CONTENTS_UNEXPECTED = 4                          # contents' and clean's exit when an entry is not one a disk carries
# every rule read from the engine's sources (tests/test_adf_image.py ContentsRules reads them there again)
SCRIPT_SUFFIXES = ('.awdbg', '.txt')             # aw_scriptpath.h script_suffix
SCRIPT_FILE_MAX = 65536                          # aw_script.c SCRIPT_FILE_MAX (aw_scripteditor.c LIMIT the same)
SCRIPT_LINE_MAX = 255                            # aw_exec_rules.h AW_EXEC_STEP_TEXT (aw_script.c fill_part)
VOLUME_PATH_MAX = 127                            # quakedef.h MAX_OSPATH (128) with its end: "DF0:" and the path
VOLUME_PREFIX = 'DF0:'                           # the first floppy, as a script names its file there
PATH_REFUSED = '\\"*?#|;<>'                      # aw_scriptpath.h path_ok
EDITOR_FILES = ('aw-edit.new', 'aw-edit.old')    # aw_scripteditor.c write_doc: the draft and the previous file
SHOT_NAME_MAX = 26                               # aw_shotlog.h AW_SHOTLOG_NAME
EXPORT_SUFFIXES = (('.log', 'log'), ('-f.csv', 'frames'), ('-c.csv', 'combat'))   # aw_shotlog.c export_log
EXPORT_SCRATCH = 'aw-export.tmp'                 # aw_shotlog.c export_log: the copy before it takes its name
LOG_FIRST = b'=== Console log '                  # aw_shotlog.c segment_line: the first bytes of every console log
FRAMES_HEADER = (b'second,game_time,map,cell,local_x,local_y,local_z,facing,tilt,frames,fps,mean_frame_ms,'
                 b'worst_frame_ms,heap_used_bytes,free_fast_bytes\n')                # aw_shotlog.c FRAMES_HEADER
COMBAT_HEADER = (b'second,game_time,map,local_x,local_y,local_z,attacker,target,attack,outcome,critical,knockdown,'
                 b'damage,damage_to,chance,roll,target_fatigue,target_fatigue_max,target_health,target_health_max,'
                 b'target_state\n')                                                 # aw_shotlog.c COMBAT_HEADER
TABLES = {'frames': FRAMES_HEADER, 'combat': COMBAT_HEADER}
SAVE_VERSIONS = (b'AWS1', b'AWS2', b'AWS3', b'AWS4')   # aw_save_codec.c decode
SAVE_MAX_BYTES = 4194304                         # aw_save.h AW_SAVE_MAX_BYTES
SAVE_HEAD_VALUES = 32                            # aw_savelist.h AW_SAVE_HEAD_VALUES
SAVE_PLACE_MAX = 1000000.0                       # aw_savelist.h AW_SAVE_HEAD_PLACE_MAX
SAVE_AT = {'length': 4, 'checksum': 8, 'sequence': 12, 'profile': 16, 'scene': 52, 'label': 68, 'name': 100,
           'position': 132, 'angle': 136, 'level': 480, 'health_max': 688, 'health': 692, 'values': 756}
SAVE_HEAD_FIXED = SAVE_AT['values'] + 4          # aw_savelist.h AW_SAVE_HEAD_FIXED: the least the save list reads
SAVE_FILE_NAME_MAX = 24                          # aw_saveslot.h AW_SAVE_FILE_NAME_MAX
SAVE_NAME_FILE = 'name.txt'                      # aw_save.c profile_label: the character's name, a label only
SAVE_NAME_FILE_MAX = 31                          # aw_save.c profile_entry reads at most 31 bytes of it
HUNK_HEADER = b'\x00\x00\x03\xf3'                # the first longword of an AmigaDOS program (HUNK_HEADER)

GAME_NAME = re.compile(r'[A-Za-z0-9_-]{1,%d}\Z' % SHOT_NAME_MAX)          # aw_shotlog.c AW_ShotNameOk
PROFILE_FOLDER = re.compile(r'p[0-9a-f]{8}\Z')                            # aw_save.c profile_entry: as stored
SLOT_FILE = re.compile(r'(m0[0-4]|a(0[1-9]|1[0-6]))[ab]\.aws\Z')          # aw_saveslot.h AW_SaveSlotFile
SAVE_FILE = re.compile(r'[A-Za-z0-9_-]{1,%d}\.aws\Z' % SAVE_FILE_NAME_MAX)   # aw_saveslot.h AW_SaveFileName
EXPORT_FILE = re.compile(r'[A-Za-z0-9_-]{1,%d}(\.log|-f\.csv|-c\.csv)\Z' % SHOT_NAME_MAX, re.I)
SECONDS = re.compile(r'\d+\.\d\d\Z')                                      # aw_shotlog.c row_place "%.2f"
NOT_SCRIPT_TEXT = re.compile(rb'\r(?!\n)|[^\t\n\r\x20-\x7e\xa0-\xff]')


def ascii_fold(name):
    """NAME with its A to Z as a to z: how AmigaDOS compares the game's own names (all of them ASCII)."""
    return ''.join(chr(ord(c) + 32) if 'A' <= c <= 'Z' else c for c in name)


def script_text_findings(data):
    """Why DATA is no script the game reads as plain text ([] when it is one): at most SCRIPT_FILE_MAX bytes, every
    byte printable Latin-1 (32 to 126, 160 to 255), a tab or a line end (LF, or CR right before LF), every line at most
    SCRIPT_LINE_MAX characters. The steps themselves are the game's to check when it loads the script."""
    if len(data) > SCRIPT_FILE_MAX:
        return ['%d bytes, over the %d a script may have (aw_script.c SCRIPT_FILE_MAX)' % (len(data), SCRIPT_FILE_MAX)]
    bad = NOT_SCRIPT_TEXT.search(data)
    if bad:
        at = bad.start()
        return ['byte %d is %#04x: not plain text in the game\'s character set (printable Latin-1, the tab, and '
                'the line ends LF and CR LF), so binary or control bytes' % (at, data[at])]
    for number, line in enumerate(data.split(b'\n'), 1):
        size = len(line) - line.endswith(b'\r')
        if size > SCRIPT_LINE_MAX:
            return ['line %d has %d characters, over the %d of one step (aw_exec_rules.h AW_EXEC_STEP_TEXT)'
                    % (number, size, SCRIPT_LINE_MAX)]
    return []


def log_findings(data):
    """Why DATA is no console log the game writes ([] when it is one): it starts with its segment line and holds no
    NUL byte. Any other byte is the console's own text (its glyph codes 1, 2, 16 to 31 and 128 to 255 included)."""
    if not data.startswith(LOG_FIRST):
        return ['it does not start as the game\'s console log does ("%s", aw_shotlog.c segment_line)'
                % LOG_FIRST.decode('ascii')]
    if b'\0' in data:
        return ['byte %d is 0: a console log holds no NUL byte (each line is a C string)' % data.index(b'\0')]
    return []


def table_findings(data, which):
    """Why DATA is no table WHICH ('frames' or 'combat') the game writes ([] when it is one): the game's header row,
    no NUL byte, every row ended, every row the header's number of fields (CSV, a field holding a comma in quotes),
    its first field the seconds as written ("%.2f")."""
    header = TABLES[which]
    if not data.startswith(header):
        return ['its first line is not the game\'s header row of %s.csv (aw_shotlog.c %s_HEADER)'
                % (which, which.upper())]
    if b'\0' in data:
        return ['byte %d is 0: a table holds no NUL byte' % data.index(b'\0')]
    if not data.endswith(b'\n'):
        return ['it ends inside a row (a write cut short)']
    columns = header.count(b',') + 1
    rows = csv.reader(io.StringIO(data[len(header):].decode('latin-1'), newline=''))
    try:
        for row in rows:
            line = rows.line_num + 1
            if len(row) != columns:
                return ['line %d has %d fields, the header %d' % (line, len(row), columns)]
            if not SECONDS.match(row[0]):
                return ['line %d starts with %r, not the seconds the game writes (as 12.34)' % (line, row[0][:20])]
    except csv.Error as exc:
        return ['line %d is no row of fields: %s' % (rows.line_num + 1, exc)]
    return []


def export_findings(data):
    """Why DATA, the export's scratch file, is none of the three things it copies (a log, a frames or a combat
    table)."""
    if data.startswith(LOG_FIRST):
        return log_findings(data)
    for which, header in TABLES.items():
        if data.startswith(header):
            return table_findings(data, which)
    return ['it is no copy of a log or a table the game exports (it starts with neither "%s" nor a header row)'
            % LOG_FIRST.decode('ascii')]


def save_findings(data, profile=None):
    """Why DATA is no save the game reads ([] when it is one): its size, the header "AWS1" to "AWS4", its length field,
    the codec's CRC-32 over byte 12 to the end (aw_save_codec.c decode), and its head as the save list reads it
    (aw_savelist_rules.c AW_SaveHeadRead: a generation and a profile, the place, label and name ended within their
    bytes without a control character, the place and the name not empty, the position and view angles in range, a
    level of at least 1, a finite health, the named values whole). PROFILE: the number of the character's folder it is
    in, which its own must be (aw_save.c read_file_changes)."""
    n = len(data)
    if n < SAVE_HEAD_FIXED or n > SAVE_MAX_BYTES:
        return ['%d bytes: a save has %d to %d (its head, and aw_save.h AW_SAVE_MAX_BYTES)'
                % (n, SAVE_HEAD_FIXED, SAVE_MAX_BYTES)]
    if bytes(data[:4]) not in SAVE_VERSIONS:
        return ['its header %r is not a save\'s: AWS1 to AWS4 (aw_save_codec.c decode)' % bytes(data[:4])]
    length, checksum, sequence, owner = struct.unpack_from('<IIII', data, SAVE_AT['length'])
    if length != n:
        return ['its length field says %d bytes, the file has %d' % (length, n)]
    if zlib.crc32(bytes(data[12:])) & MASK != checksum:
        return ['its checksum does not match its bytes (the codec\'s CRC-32 over byte 12 to the end): damaged']
    if not sequence or not owner:
        return ['its generation or its character number is 0']
    if profile is not None and owner != profile:
        return ['it is a save of the character folder p%08x, not of p%08x it is in: the game does not load it from '
                'there' % (owner, profile)]
    for field, size, empty in (('scene', 16, False), ('label', 32, True), ('name', 32, False)):
        raw = bytes(data[SAVE_AT[field]:SAVE_AT[field] + size])
        end = raw.find(b'\0')
        if end < 0 or any(c < 32 for c in raw[:end]):
            return ['its %s field does not end within its %d bytes without a control character'
                    % ('place' if field == 'scene' else field, size)]
        if not end and not empty:
            return ['its %s is empty' % ('place' if field == 'scene' else field)]
    for i in range(3):
        place, angle = struct.unpack_from('<ff', data, SAVE_AT['position'] + 8 * i)
        if not -SAVE_PLACE_MAX <= place <= SAVE_PLACE_MAX or not -360 <= angle <= 360:
            return ['its position or view angle %d is out of the codec\'s range' % i]
    if struct.unpack_from('<i', data, SAVE_AT['level'])[0] < 1:
        return ['its level is below 1']
    if not all(math.isfinite(v) for v in struct.unpack_from('<ff', data, SAVE_AT['health_max'])):
        return ['its health is not a finite number']
    count = struct.unpack_from('<i', data, SAVE_AT['values'])[0]
    if count < 0 or count > SAVE_HEAD_VALUES or SAVE_HEAD_FIXED + 68 * count > n:
        return ['it names %d values in its head, 0 to %d fit (within the file)' % (count, SAVE_HEAD_VALUES)]
    for i in range(count):
        row = bytes(data[SAVE_HEAD_FIXED + 68 * i:SAVE_HEAD_FIXED + 68 * i + 64])
        end = row.find(b'\0')
        if end < 0 or any(c < 32 for c in row[:end]):
            return ['its value %d has no name ended within 64 bytes' % i]
    return []


def name_file_findings(data):
    """Why DATA is no character name file (a save folder's name.txt) the game writes ([] when it is one)."""
    if len(data) > SAVE_NAME_FILE_MAX:
        return ['%d bytes, the game reads at most %d of a name' % (len(data), SAVE_NAME_FILE_MAX)]
    for at, c in enumerate(bytearray(data)):
        if c < 32 or c == 127:
            return ['byte %d is %#04x: a name holds no control character' % (at, c)]
    return []


def disk_path_problem(parts):
    """Why the disk path PARTS cannot be named in a script's path on the disk (aw_scriptpath.h path_ok and
    volume_name: "DF0:" and the path), or None."""
    path = '/'.join(parts)
    if len(VOLUME_PREFIX + path) > VOLUME_PATH_MAX:
        return 'its path with %s has %d characters, over %d' % (VOLUME_PREFIX, len(VOLUME_PREFIX + path),
                                                                 VOLUME_PATH_MAX)
    if '..' in path:
        return 'its path holds ".." (the game refuses it in any name)'
    for part in parts:
        if part.startswith('.'):
            return '%r starts with a dot' % part
        for c in part:
            if ord(c) < 32 or ord(c) == 127 or c in PATH_REFUSED or c in '/:':
                return '%r holds %r, which no game path takes in a name' % (part, c)
    return None


def game_folder(parts):
    """What the game makes or reads at the disk folder PARTS (the game folder's own layout), or None."""
    names = [ascii_fold(p) for p in parts]
    if names[0] == 'awdbg':
        return 'the game\'s script folder' if len(names) == 1 else 'a folder of the game\'s script folder'
    if len(names) == 1 and names[0] in ('logs', 'shots', 'saves'):
        return 'the game\'s %s folder' % names[0]
    if len(names) == 2 and names[0] in ('logs', 'shots') and GAME_NAME.match(parts[1]):
        return 'a segment\'s %s folder' % names[0]
    if len(names) == 2 and names[0] == 'saves':
        if PROFILE_FOLDER.match(parts[1]) and int(parts[1][1:], 16):
            return 'a character\'s save folder'
        if names[1] == 'files':
            return 'the save files folder'
    return None


class Verdict(object):
    """One entry's verdict: WHAT it is taken for, PASSED, and WHY (why it passes, or why it is unexpected)."""
    __slots__ = ('entry', 'what', 'passed', 'why')

    def __init__(self, entry, what, passed, why):
        self.entry, self.what, self.passed, self.why = entry, what, passed, why

    def as_dict(self):
        e = self.entry
        return {'path': e.path, 'kind': e.kind, 'size': e.size, 'what': self.what, 'passed': self.passed,
                'why': self.why}


def judge_file(disk, e):
    """The verdict on the file E of DISK (its bytes read only when its name makes it a candidate, or to name it)."""
    parts, names = e.parts, [ascii_fold(p) for p in e.parts]
    leaf, deep = names[-1], len(parts)

    def bytes_of():
        return disk._read_blocks(e.block, e.path)

    def verdict(what, findings, passes):
        return Verdict(e, what, not findings, findings[0] if findings else passes)

    try:
        if deep == 1 and leaf == EXPORT_SCRATCH:
            return verdict('export scratch', export_findings(bytes_of()),
                           'the export\'s own copy, left by an interrupted export (aw_shotlog.c export_log)')
        if deep == 1 and EXPORT_FILE.match(parts[0]):
            which = [kind for suffix, kind in EXPORT_SUFFIXES if leaf.endswith(suffix)][0]
            data = bytes_of()
            return verdict('export %s' % which, log_findings(data) if which == 'log' else table_findings(data, which),
                           'an export the game writes to the disk (dbg logtofile export)')
        if names[0] == 'logs' and deep == 2 and leaf.endswith('.log') and GAME_NAME.match(parts[1][:-4]):
            return verdict('segment log', log_findings(bytes_of()), 'a segment\'s console log (dbg logtofile)')
        if names[0] == 'logs' and deep == 3 and GAME_NAME.match(parts[1]) and leaf in ('frames.csv', 'combat.csv'):
            which = leaf[:-4]
            return verdict('segment %s table' % which, table_findings(bytes_of(), which),
                           'a segment\'s %s table (dbg logtofile)' % which)
        if names[0] == 'saves' and deep == 3 and PROFILE_FOLDER.match(parts[1]) and int(parts[1][1:], 16):
            if SLOT_FILE.match(leaf):
                return verdict('save', save_findings(bytes_of(), int(parts[1][1:], 16)),
                               'a slot\'s save of the character folder %s' % parts[1])
            if leaf == SAVE_NAME_FILE:
                return verdict('character name', name_file_findings(bytes_of()), 'the character folder\'s name file')
        if names[0] == 'saves' and deep == 3 and names[1] == 'files' and SAVE_FILE.match(leaf):
            return verdict('save', save_findings(bytes_of()), 'a save in a named file (dbg savegame file)')
        if leaf.endswith(SCRIPT_SUFFIXES) or leaf in EDITOR_FILES:
            what = 'script' if leaf.endswith(SCRIPT_SUFFIXES) else 'editor file'
            why = disk_path_problem(parts)
            if why:
                return Verdict(e, what, False, 'a script the game cannot name on the disk: ' + why)
            return verdict(what, script_text_findings(bytes_of()),
                           'a dbgscript script, plain text' if what == 'script' else
                           'the script editor\'s copy beside a script (aw_scripteditor.c), plain text')
        head = bytes_of()[:4]
    except AdfError as exc:
        return Verdict(e, 'unreadable', False, 'it could not be read: %s' % exc)
    if head == HUNK_HEADER:
        return Verdict(e, 'program', False, 'an AmigaDOS program (it starts with the hunk header 0x3f3): an exchange '
                       'disk carries no program')
    if leaf.endswith('.aws'):
        return Verdict(e, 'save', False, 'a save outside the game\'s save folders (saves/pXXXXXXXX/m00a.aws to '
                       'a16b.aws, saves/files/NAME.aws), or under a name the game does not give one')
    if leaf.endswith(('.log', '.csv')):
        return Verdict(e, 'log', False, 'not where or how the game names a log or a table (NAME.log, NAME-f.csv and '
                       'NAME-c.csv at the top of the disk; logs/NAME.log, logs/NAME/frames.csv, combat.csv)')
    return Verdict(e, 'other', False, 'not a kind an exchange disk carries (saves, scripts, the game\'s logs)')


def judge(disk):
    """[Verdict] for every entry of DISK, in walk order: the files, then each folder, which passes when the game makes
    or reads it, or when a file that passes is in it."""
    entries = list(disk.walk())
    verdicts = {}
    for e in entries:
        if e.kind == 'file':
            verdicts[e.parts] = judge_file(disk, e)
        elif e.kind == 'link':
            verdicts[e.parts] = Verdict(e, 'link', False, 'a link on the disk: never followed, never carried')
        elif e.kind != 'dir':
            verdicts[e.parts] = Verdict(e, '?', False, 'neither a file nor a folder')
    for e in entries:
        if e.kind != 'dir':
            continue
        why = disk_path_problem(e.parts)
        made = game_folder(e.parts)
        holds = any(v.passed and v.entry.kind == 'file' and v.entry.parts[:len(e.parts)] == e.parts
                    for v in verdicts.values())
        if why:
            verdicts[e.parts] = Verdict(e, 'folder', False, 'a folder the game cannot name: ' + why)
        elif made or holds:
            verdicts[e.parts] = Verdict(e, 'folder', True, made or 'a folder holding a file that passes')
        else:
            verdicts[e.parts] = Verdict(e, 'folder', False, 'a folder the game neither makes nor reads, holding '
                                        'nothing that passes')
    return [verdicts[e.parts] for e in entries]


def contents(image):
    """IMAGE's files and folders judged (judge), changing nothing; a disk with boot code is read too (the boot block is
    check's verdict, named in 'boot'). Returns the receipt: 'entries' (each verdict), 'unexpected' (those that do not
    pass), 'problems' (the structure's findings: the entries are then only what could be read), 'ok' (no problem, no
    entry unexpected)."""
    raw = Path(image).read_bytes()
    disk = AdfImage(raw, False, Path(image), allow_boot_code=True)
    problems = disk.check()
    try:
        verdicts = judge(disk)
    except AdfError as exc:
        verdicts = []
        problems.append('the folders could not be walked: %s' % exc)
    rows = [v.as_dict() for v in verdicts]
    unexpected = [r for r in rows if not r['passed']]
    return {'format': 'AWCONTENTS1', 'image': str(image), 'image_sha256': hashlib.sha256(raw).hexdigest(),
            'volume': disk.volume_name(), 'fs': FS_NAMES.get(disk.dos_type, READ_ONLY_TYPES.get(disk.dos_type)),
            'boot': disk.boot_findings(), 'problems': problems, 'entries': rows, 'unexpected': unexpected,
            'passed': len(rows) - len(unexpected), 'ok': not problems and not unexpected}


def clean(image, new, force=False, keep_unexpected=False):
    """The files and folders of the floppy IMAGE copied onto NEW, a freshly made floppy without boot code: the remedy
    for a disk whose boot block holds boot code, and with `check` the one reader that opens such a disk (read-only:
    IMAGE's bytes are never changed). NEW gets IMAGE's volume name, file system, size and volume dates, and every
    file's and folder's name, bytes, date, protection bits and comment. A name this tool does not write (one holding
    '\\' or being '.' or '..') never passes the content check, so it is left out (below); only with KEEP_UNEXPECTED is
    it listed as skipped, with everything inside a skipped folder. A link on the disk never gets this far: check
    finds it neither a file nor a folder, so a disk with a link is a damaged IMAGE, refused (below).
    Refused, with nothing written: a damaged IMAGE (check lists its findings), a file system this tool only reads, and
    a NEW that is IMAGE itself (by name or identity), a link, a hard-linked file, something that is no plain file, or,
    without FORCE, there already. NEW is made whole or not at all only where nothing is (publish_new; FORCE replaces
    it whole, publish_file), then read back.
    Only the entries that pass the content check (judge) are copied: every other one is LEFT OUT and named with its
    size and why ('left_out'), with everything inside a folder left out; KEEP_UNEXPECTED copies those too and names
    them ('kept_unexpected'), except a name this tool does not write, which is skipped even then (above). Returns the
    receipt; its 'ok' is False when an entry was skipped, left out or kept unexpected (clean's exit: 1 skipped, else 4
    unexpected, else 0). HELD BACK IN THIS SNAPSHOT (SAVE_OVER_HELD): FORCE is refused first, before IMAGE is read or
    anything is made (SaveOverHeldBack); NEW without it is made as above."""
    if force and SAVE_OVER_HELD:
        raise SaveOverHeldBack(new, 'a clean copy with force=True')
    raw = Path(image).read_bytes()
    source = AdfImage(raw, False, Path(image), allow_boot_code=True)
    found = source.boot_findings()
    if source.dos_type not in FS_NAMES:
        raise AdfError('%s: a %s disk is read here, never written: no clean copy made'
                       % (image, READ_ONLY_TYPES[source.dos_type]))
    problems = source.check()
    if problems:
        raise AdfError('%s is damaged, no clean copy made (%d findings, the first: %s; `check` lists them)'
                       % (image, len(problems), problems[0]))
    host = str(new)
    why = target_problem(host, 'file', Keep(image))
    if why:
        raise AdfError('no clean copy made: %s' % why)
    if not force and os.path.lexists(host):
        raise AdfError('%s is there already%s: no clean copy made'
                       % (host, over_hint(' (force=True to write over it)')))
    root = source._words(source.root)
    disk = AdfImage.create(source.volume_name(), FS_NAMES[source.dos_type], source.blocks == GEOMETRY['hd'],
                           when=tuple(root[L_C_DATE:L_C_DATE + 3]))
    files, folders, skipped, not_copied, left_out, kept = [], [], [], [], [], []
    verdicts = {v.entry.parts: v for v in judge(source)}
    for e in source.walk():
        v = verdicts[e.parts]
        inside = [d for d in not_copied if e.parts[:len(d[0])] == d[0]]
        if inside:
            folder, was = inside[0]
            row = dict(v.as_dict(), why='it is inside the folder %s, which is %s' % ('/'.join(folder), was)
                       + ('' if v.passed else '; and itself: ' + v.why))
            (left_out if was == 'left out' else skipped).append(row)
            continue
        if not v.passed and not keep_unexpected:
            left_out.append(v.as_dict())
            if e.kind == 'dir':
                not_copied.append((e.parts, 'left out'))
            continue
        why = None
        if e.kind not in ('file', 'dir'):
            why = 'a link on the disk: links are not written' if e.kind == 'link' else 'neither a file nor a folder'
        else:
            for part in e.parts:                 # each name as the writer takes it, before the parts are joined
                try:
                    name_bytes(part)
                except AdfError as exc:
                    why = 'its name is not written here: %s' % exc
                    break
        if why:
            skipped.append({'path': e.path, 'why': why})
            if e.kind == 'dir':
                not_copied.append((e.parts, 'skipped'))
            continue
        if not v.passed:
            kept.append(v.as_dict())
        target = '/'.join(e.parts)
        if e.kind == 'dir':
            disk.mkdir(target, parents=False, when=e.date, protect=e.protect, comment=e.comment)
            folders.append(e.path)
        else:
            data = source._read_blocks(e.block, e.path)
            disk.add_file(target, data, when=e.date, protect=e.protect, comment=e.comment, parents=False)
            files.append({'path': e.path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    words = disk._words(disk.root)              # the volume's own dates, as IMAGE has them
    for at in (L_DATE, L_V_DATE, L_C_DATE):
        words[at:at + 3] = root[at:at + 3]
    disk._rewrite(disk.root, words)
    made = bytes(disk.data)
    again = AdfImage(made, False)                # the reader's own refusal: no boot code
    if again.check():
        raise AdfError('the clean copy does not check clean (%s): nothing written' % '; '.join(again.check()[:3]))
    for f in files:
        if hashlib.sha256(again.read_file(f['path'])).hexdigest() != f['sha256']:
            raise AdfError('%s does not read back from the clean copy: nothing written' % f['path'])
    try:
        (publish_file if force else publish_new)(host, made)
    except KeptFiles as exc:
        raise KeptFiles('no clean disk made: %s' % exc, exc.kept) from exc
    if Path(host).read_bytes() != made:
        raise AdfError('%s does not read back as the clean copy' % host)
    return {'format': 'AWCLEAN1', 'image': str(image), 'image_sha256': hashlib.sha256(raw).hexdigest(),
            'boot': found, 'clean': host, 'sha256': hashlib.sha256(made).hexdigest(), 'volume': again.volume_name(),
            'fs': FS_NAMES[again.dos_type], 'geometry': 'hd' if again.blocks == GEOMETRY['hd'] else 'dd',
            'folders': folders, 'files': files, 'skipped': skipped, 'left_out': left_out,
            'kept_unexpected': kept, 'keep_unexpected': bool(keep_unexpected),
            'ok': not skipped and not left_out and not kept}


# ---- the command line

def entry_size(row):
    """A verdict row's size as a line shows it."""
    return 'folder' if row['kind'] == 'dir' else '%d bytes' % row['size'] if row['kind'] == 'file' else row['kind']


def _say_lines(result):
    print('session copy: %s (volume %s, %s %s, sha256 %s)' % (result['copy'], result['volume'], result['fs'],
                                                             result['geometry'], result['sha256']))
    print('FS-UAE:')
    for line in result['fs_uae']:
        print('  ' + line)
    print('Amiberry / WinUAE:')
    for line in result['amiberry']:
        print('  ' + line)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest='command')
    c = sub.add_parser('create', help='a new, empty image (optionally filled from a host folder)')
    c.add_argument('image')
    c.add_argument('--name', required=True, help='the volume name (1 to 30 characters)')
    c.add_argument('--fs', default='ofs', choices=sorted(FILE_SYSTEMS))
    c.add_argument('--hd', action='store_true', help='an HD floppy (1.76 MB) instead of DD (880 KB)')
    c.add_argument('--from', dest='source', help='a host folder whose files and folders go in')
    c.add_argument('--date', type=UtcTime, help='every date written (a Unix time, written as UTC, so the image is '
                   'the same in any time zone; default: now and the files\' own times, in local time)')
    c.add_argument('--force', action='store_true', help='held back in this snapshot: refused, nothing written (it '
                   'replaced a file at IMAGE whole; without it IMAGE is made only where nothing is, also when '
                   'something takes the name while the image is being made)')
    a = sub.add_parser('add', help='held back in this snapshot: refused, the image left as it is (files or folders '
                       'into an existing image, --write)')
    a.add_argument('image')
    a.add_argument('sources', nargs='+')
    a.add_argument('--to', default='', help='the folder inside the image (made when missing)')
    a.add_argument('--replace', action='store_true', help='write over files of the same name')
    a.add_argument('--write', action='store_true', help='held back in this snapshot with add itself (it changed the '
                   'image, which opens read-only otherwise)')
    m = sub.add_parser('mkdir', help='held back in this snapshot: refused, the image left as it is (a folder in an '
                       'existing image, --write)')
    m.add_argument('image')
    m.add_argument('path')
    m.add_argument('--write', action='store_true')
    for name in ('list', 'info'):
        x = sub.add_parser(name)
        x.add_argument('image')
        x.add_argument('--json', action='store_true')
    k = sub.add_parser('check', help='the boot block and the structure checked (exit 0 a data disk, 1 a problem in '
                       'the structure, 2 not an image, 3 boot code)')
    k.add_argument('image')
    t = sub.add_parser('contents', help='every file and folder judged against what an exchange disk carries (exit 0 '
                       'all pass, 1 a problem in the structure, 2 not an image, 4 an entry unexpected; read-only)')
    t.add_argument('image')
    t.add_argument('--json', action='store_true')
    n = sub.add_parser('clean', help='the files of IMAGE that pass the content check copied onto NEW, a fresh disk '
                       'without boot code (IMAGE only read; exit 4 when entries were unexpected)')
    n.add_argument('image')
    n.add_argument('new')
    n.add_argument('--keep-unexpected', action='store_true', help='copy the entries the content check does not pass '
                   'too, each named, except a name this tool does not write, which is skipped (exit 1); by default '
                   'they are left out, each named')
    n.add_argument('--force', action='store_true', help='held back in this snapshot: refused, nothing written (it '
                   'wrote over an existing NEW, never IMAGE itself)')
    n.add_argument('--json', action='store_true')
    e = sub.add_parser('extract', help='files out of the image into a host folder (read-only)')
    e.add_argument('image')
    e.add_argument('out')
    e.add_argument('--path', default='')
    e.add_argument('--force', action='store_true')
    s = sub.add_parser('session', help='a writable copy for one emulator run and its DF0: lines')
    s.add_argument('image')
    s.add_argument('--dir', required=True, help='the folder the copy goes into (never a link; made when missing)')
    s.add_argument('--name', help='the copy\'s file name in --dir: one name, never a path (default: the image\'s own)')
    s.add_argument('--as', dest='emulator_path', help='the copy\'s path as the emulator sees it')
    s.add_argument('--force', action='store_true', help='held back in this snapshot: refused, nothing written (it '
                   'replaced an earlier copy whole)')
    s.add_argument('--json', action='store_true')
    u = sub.add_parser('pull', help='the floppy a session wrote taken apart into a folder, with PULL.json')
    u.add_argument('image')
    u.add_argument('out')
    u.add_argument('--force', action='store_true')
    u.add_argument('--json', action='store_true')
    args = p.parse_args(argv)
    if not args.command:
        p.print_help()
        return 2
    try:
        # held back in this snapshot (SAVE_OVER_HELD): each write that would save an image over a file is refused
        # here, before the image is opened or made, a source read or a folder made
        if SAVE_OVER_HELD and args.command in ('add', 'mkdir'):
            raise SaveOverHeldBack(args.image, args.command)
        if SAVE_OVER_HELD and args.command in ('create', 'clean', 'session') and args.force:
            target = (args.new if args.command == 'clean' else args.image if args.command == 'create' else
                      Path(args.dir) / (Path(args.image).name if args.name is None else args.name))
            raise SaveOverHeldBack(target, args.command + ' --force')
        if args.command == 'create':
            target = Path(args.image)
            if not args.force and os.path.lexists(str(target)):     # a link counts as there, a dangling one too
                print('adf_image: refused: %s is there already%s' % (target, over_hint(' (--force writes over it)')))
                return 1
            disk = AdfImage.create(args.name, args.fs, args.hd, args.date)
            if args.source:
                disk.add_tree(args.source, when=args.date, when_from_files=args.date is None)
            try:
                # without --force only where nothing is when the image is published, not only at the check above
                disk.save(target, new=not args.force)
            except NameTaken:
                print('adf_image: refused: %s appeared while the image was being made: nothing written over it, '
                      'no image made%s' % (target, over_hint(' (--force writes over it)')))
                return 1
            info = disk.info()
            print('adf_image: %s made%s: volume %s, %s %s, %d files, %d folders, %d bytes free'
                  % (target, ' (--force: a file that was there is replaced whole)' if args.force else '',
                     info['volume'], info['fs'], info['geometry'], info['files'], info['folders'], info['free_bytes']))
            return 0
        if args.command in ('add', 'mkdir'):
            if not args.write:
                print('adf_image: refused: an existing image opens read-only; --write changes it')
                return 1
            disk = AdfImage.open(args.image, writable=True)
            if args.command == 'mkdir':
                disk.mkdir(args.path)
            else:
                sources = [Path(source) for source in args.sources]
                for src in sources:                 # each host name as it is, before it is joined into an image path
                    if src.name:
                        host_name_ok(src.name, src)
                for src in sources:
                    target = '/'.join(split_path(args.to) + ([src.name] if src.name else []))
                    if src.is_dir():
                        disk.add_tree(src, target, replace=args.replace)
                    else:
                        disk.add_file(target, src.read_bytes(), when=src.stat().st_mtime, replace=args.replace)
            disk.save()
            print('adf_image: %s changed: %d bytes free' % (args.image, disk.info()['free_bytes']))
            for n, kept in enumerate(disk.kept):
                if n == 0:
                    print('adf_image: the image it replaced is kept as %s (a program that still has the image open '
                          'writes into that file; take it off once none has)' % kept)
                else:                               # the save's temporary name, not shown to be only a second name
                    print('adf_image: kept, never taken off: %s (check it, then take it off by hand)' % kept)
            return 0
        if args.command == 'check':
            raw = Path(args.image).read_bytes()
            try:
                disk = AdfImage(raw, False, Path(args.image), allow_boot_code=True)
                boot, problems = disk.boot_findings(), disk.check()
            except NotAnImage as exc:                # no disk this tool reads, but still never one to start
                boot = boot_code_findings(raw) if len(raw) in (GEOMETRY['dd'] * BLOCK, GEOMETRY['hd'] * BLOCK) else []
                if not boot:
                    raise
                problems = ['no disk this tool reads: %s' % exc]
            for line in boot:
                print('BOOT ' + line)
            for line in problems:
                print('PROBLEM ' + line)
            if boot:
                print('adf_image: %s: boot code on the disk: it never goes in a drive; `adf_image.py clean IMAGE NEW` '
                      'copies its files onto a fresh disk without boot code' % args.image)
                return 3
            print('adf_image: %s: %s' % (args.image, 'no problem found, no boot code' if not problems else
                                         '%d problems, no boot code' % len(problems)))
            return 1 if problems else 0
        if args.command == 'contents':
            receipt = contents(args.image)
            if args.json:
                print(json.dumps(receipt, indent=1, sort_keys=True))
            else:
                for r in receipt['entries']:
                    print('%s %s%s (%s): %s' % ('PASS' if r['passed'] else 'UNEXPECTED', r['path'],
                                                '/' if r['kind'] == 'dir' else '', entry_size(r), r['why']))
                for line in receipt['problems']:
                    print('PROBLEM ' + line)
                print('adf_image: %s: %d entries, %d pass, %d unexpected%s; %s'
                      % (args.image, len(receipt['entries']), receipt['passed'], len(receipt['unexpected']),
                         ', %d problems in the structure' % len(receipt['problems']) if receipt['problems'] else '',
                         'its boot block holds boot code: `check` refuses the disk (exit 3)' if receipt['boot'] else
                         'the boot block is `check`\'s to judge'))
            return 1 if receipt['problems'] else CONTENTS_UNEXPECTED if receipt['unexpected'] else 0
        if args.command == 'clean':
            receipt = clean(args.image, args.new, force=args.force, keep_unexpected=args.keep_unexpected)
            if args.json:
                print(json.dumps(receipt, indent=1, sort_keys=True))
            else:
                for f in receipt['skipped']:
                    print('SKIPPED %s: %s' % (f['path'], f['why']))
                for f in receipt['left_out']:
                    print('LEFT OUT %s%s (%s): %s' % (f['path'], '/' if f['kind'] == 'dir' else '', entry_size(f),
                                                     f['why']))
                for f in receipt['kept_unexpected']:
                    print('KEPT UNEXPECTED %s%s (%s): %s' % (f['path'], '/' if f['kind'] == 'dir' else '',
                                                            entry_size(f), f['why']))
                print('adf_image: %s made from %s: volume %s, %s %s, %d files (%d bytes), %d folders, no boot code '
                      '(sha256 %s); %s; %s was only read (%s)'
                      % (receipt['clean'], args.image, receipt['volume'], receipt['fs'], receipt['geometry'],
                         len(receipt['files']), sum(f['bytes'] for f in receipt['files']), len(receipt['folders']),
                         receipt['sha256'],
                         '%d entries left out as unexpected (--keep-unexpected copies them, except a name this tool '
                         'does not write)' % len(receipt['left_out'])
                         if receipt['left_out'] else '%d unexpected entries kept, as asked' % len(
                             receipt['kept_unexpected']) if receipt['kept_unexpected'] else
                         'every entry passed the content check', args.image,
                         'it had boot code: ' + '; '.join(receipt['boot']) if receipt['boot'] else
                         'it had no boot code'))
            if receipt['skipped']:
                return 1
            return CONTENTS_UNEXPECTED if receipt['left_out'] or receipt['kept_unexpected'] else 0
        disk = AdfImage.open(args.image) if args.command not in ('session', 'pull') else None
        if args.command == 'list':
            rows = [e.as_dict() for e in disk.walk()]
            if args.json:
                print(json.dumps(rows, indent=1))
            else:
                for r in rows:
                    print('%-4s %8s  %s  %s' % (r['kind'], r['size'] if r['kind'] == 'file' else '', r['date'],
                                               r['path'] + ('/' if r['kind'] == 'dir' else '')))
            return 0
        if args.command == 'info':
            info = disk.info()
            print(json.dumps(info, indent=1) if args.json else
                  '\n'.join('%s: %s' % (k, v) for k, v in sorted(info.items())))
            return 0
        if args.command == 'extract':
            rows = disk.extract(args.out, args.path, force=args.force)
            print('adf_image: %d files, %d bytes into %s' % (len(rows), sum(r[2] for r in rows), args.out))
            return 0
        if args.command == 'session':
            result = session_copy(args.image, args.dir, args.name, args.emulator_path, args.force)
            if args.json:
                print(json.dumps(result, indent=1))
            else:
                _say_lines(result)
            return 0
        if args.command == 'pull':
            receipt = pull(args.image, args.out, force=args.force)
            if args.json:
                print(json.dumps(receipt, indent=1, sort_keys=True))
            else:
                for f in receipt['files']:
                    print('%8d  %s' % (f['bytes'], f['path']))
                for f in receipt['unread']:
                    print('UNREAD %s: %s' % (f['path'], f['why']))
                for line in receipt['problems']:
                    print('PROBLEM ' + line)
                print('adf_image: pulled %d files (%d bytes) of volume %s into %s; %s; receipt %s'
                      % (len(receipt['files']), sum(f['bytes'] for f in receipt['files']), receipt['volume'],
                         args.out, 'clean' if receipt['ok'] else '%d problems, %d unread' % (
                             len(receipt['problems']), len(receipt['unread'])), Path(args.out) / 'PULL.json'))
            return 0 if receipt['ok'] else 1
    except DiskFull as exc:
        print('adf_image: refused, the disk is full: %s' % exc)
        return 1
    except BootCode as exc:
        for line in exc.findings:
            print('BOOT ' + line)
        print('adf_image: refused: %s' % exc)
        return 3
    except NotAnImage as exc:
        print('adf_image: %s' % exc)
        return 2
    except AdfError as exc:
        print('adf_image: refused: %s' % exc)
        for kept in getattr(exc, 'kept', ()):
            print('adf_image: kept, never taken off: %s (check it, then take it off by hand)' % kept)
        return 1
    except OSError as exc:
        print('adf_image: %s' % exc)
        return 2
    return 2


if __name__ == '__main__':
    sys.exit(main())
