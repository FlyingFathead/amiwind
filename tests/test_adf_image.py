# SPDX-License-Identifier: GPL-3.0-only
"""The floppy image writer and reader (tools/adf_image.py, DISK-ROUTE-SCRIPTS-LOGS-77): a 60 KB script and a 300 KB log
round trip byte for byte on OFS and FFS; every size around a block, a table and an extension boundary; hash chains,
replace, remove, a full disk refused before a block changes, read-only by default; the layout as AmigaDOS keeps it
(boot, root 880, bitmap 881, checksums, root word -4 written 0 on a fresh image as tools/amiga_fs.py wants it, and on
an existing image kept as it is, 0 or the DOS type, any other value refused for writing); damage found; and, where
amitools is installed, the same images read back by tools/ffs_readback.py's reader and passed by amitools' validator,
and amitools' own images read by this one. The command line: create, list, check, extract, session, pull. The session
copy only ever in its own folder: never a linked folder, a name that is a path, or a name taken after the checks; made
whole or not at all. The boot block (ADF-BOOTBLOCK-GUARD-77): no boot code on any disk made here, a disk with boot code
refused before any use and left unchanged, check's exit 3, a session copy that comes back with boot code caught, and
clean's fresh data disk with the same files. The contents, apart from the boot block: saves, scripts (.awdbg and .txt),
the game's logs and its exports pass on their names and their bytes, everything else is named unexpected (contents'
exit 4); clean leaves it out and names it, --keep-unexpected carries it across and names it; the original only read;
every rule read again from the engine's sources. A save over the file an image was opened from goes in only while that
file is still the one opened, over the whole replace: another writer's file put in its place or written into at any
point of the save is kept, the same file with the same bytes, and the save refused; without hard links only where a
move never replaces a file, else beside it as a new file that never replaces or takes off a file taking its name;
never through a link name. Any error once the file is off its name puts it back or names where it is kept, and the
file a save replaced is kept beside the image, never taken off, so a writer that keeps it open loses nothing. A
refusal takes off no name of a file that held the image's bytes: the moved-off name stays after a restore by hard
link, a file it moves off the name is kept whether it goes back or not, and its message says what is under the
name from a look at it. A create without --force and a pull's receipt never replace what arrives at their name
while they work (ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77), and a new file counts as made only once its name, read
again, is that file with every byte written. In this snapshot every save over an existing image is held back
(DEV6-ADF-SAVE-OVER-HELD-77, SaveOverHeld): refused before anything is written, through the API, the command line
and the tool run as shipped, the image byte for byte as it was and nothing made beside it, a review's two faults of
the replace route among the cases; reading, the checks and a new image where nothing is still work. The replace
route stays in the code, unused, and its tests run with the hold lifted (held_route)."""
import contextlib
import errno
import hashlib
import importlib.util
import io
import json
import os
import random
import shutil
import stat
import struct
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import adf_image  # noqa: E402
from adf_image import AdfError, AdfImage, DiskFull, NotAnImage  # noqa: E402

AMITOOLS = importlib.util.find_spec('amitools') is not None
XDFTOOL = shutil.which('xdftool')
WHEN = 1798000000.0          # a fixed time for the dates (2026-12)


def script_bytes(size=60 * 1024):
    """A .awdbg-like script: lines of steps, comments and a Latin-1 letter, cut at SIZE bytes."""
    lines, n = [], 0
    while n < size:
        line = ('# step %05d: walk to the door, look \xe4t it\n' % len(lines) if len(lines) % 7 == 0 else
                'dbg goto waypoint seyda_neen_%03d 120 %d\n' % (len(lines) % 997, len(lines)))
        raw = line.encode('latin-1')
        lines.append(raw)
        n += len(raw)
    return b''.join(lines)[:size]


def log_bytes(size=300 * 1024, seed=77):
    """A log with every byte value in it, from a seeded generator."""
    rest = size - 256
    return bytes(range(256)) + random.Random(seed).getrandbits(8 * rest).to_bytes(rest, 'little')


def game_log(size=9000, seed=77, name='run1'):
    """A console log as the game writes one (aw_shotlog.c): its segment line first, then text holding every byte value
    but NUL (the console's glyph codes included), SIZE bytes in all."""
    head = ('=== Console log %s opened (AmiWind v0.0.77): map seyda, local 1 2 3\n' % name).encode('ascii')
    body = bytes(c for c in log_bytes(4 * size, seed) if c)
    return (head + bytes(range(1, 256)) + body)[:size]


def game_table(which, rows=3):
    """A frames or combat table as the game writes one: its header row, then ROWS rows of the header's columns, the
    first the seconds, a field holding a comma in quotes."""
    header = adf_image.TABLES[which]
    columns = header.count(b',') + 1
    out = [header]
    for i in range(rows):
        fields = ['%d.%02d' % (i, i * 7 % 100), '%d' % (3600 + i), '"seyda,neen"'] + ['%d' % (i + k)
                                                                                     for k in range(columns - 3)]
        out.append((','.join(fields) + '\n').encode('ascii'))
    return b''.join(out)


def game_save(profile=0x1234abcd, size=3000, magic=b'AWS4', scene=b'seyda', name=b'Nerevar', level=1, values=2):
    """A save as the codec writes one (aw_save_codec.c): "AWSn", its length, the CRC-32 over byte 12 to the end, and a
    head as the save list reads it (aw_savelist_rules.c), SIZE bytes in all."""
    data = bytearray(size)
    data[0:4] = magic
    struct.pack_into('<II', data, 12, 7, profile)
    data[52:52 + len(scene)] = scene
    data[68:68 + 9] = b'Quicksave'
    data[100:100 + len(name)] = name
    struct.pack_into('<ffffff', data, 132, 100.5, 12.0, -2048.0, 90.0, 0.0, 0.0)
    struct.pack_into('<i', data, 480, level)
    struct.pack_into('<ff', data, 688, 50.0, 41.5)
    struct.pack_into('<i', data, 756, values)
    for i, (key, value) in enumerate((('amiwind:clock:ready', 1), ('amiwind:clock:days', 3))[:values]):
        data[760 + 68 * i:760 + 68 * i + len(key)] = key.encode('ascii')
        struct.pack_into('<i', data, 760 + 68 * i + 64, value)
    return sealed_save(data)


def sealed_save(data):
    """The save bytes DATA with their length and checksum fields made right again."""
    data = bytearray(data)
    struct.pack_into('<I', data, 4, len(data))
    struct.pack_into('<I', data, 8, zlib.crc32(bytes(data[12:])) & 0xFFFFFFFF)
    return bytes(data)


def mark_free(raw, block, reseal):
    """Block BLOCK's bit in the bitmap (block 881 of a DD floppy) set free; the bitmap's checksum made right again when
    RESEAL, so only the ownership is wrong."""
    k = block - 2
    at = 881 * 512 + 4 * (k // 32 + 1)
    word = struct.unpack('>I', raw[at:at + 4])[0] | (1 << (k % 32))
    struct.pack_into('>I', raw, at, word)
    if reseal:
        struct.pack_into('>I', raw, 881 * 512, adf_image.header_checksum(raw[881 * 512:882 * 512], 0))


def seal(raw, block, at=5):
    struct.pack_into('>I', raw, block * 512 + 4 * at, adf_image.header_checksum(raw[block * 512:(block + 1) * 512], at))


def kept_files(disk):
    """AdfImage.kept as a tuple of paths, also where it is one path or None."""
    kept = getattr(disk, 'kept', None)
    if kept is None:
        return ()
    return (kept,) if isinstance(kept, Path) else tuple(kept)


def hold_lifted():
    """The hold on saving over an existing image (DEV6-ADF-SAVE-OVER-HELD-77) lifted for the test that patches with it:
    the replace route stays in the code, unused in this snapshot, and its tests keep it as it is for the version that
    ships it again. What ships, the refusal, is tested in SaveOverHeld."""
    return mock.patch.object(adf_image, 'SAVE_OVER_HELD', False, create=True)


def held_route(target):
    """TARGET (a test class or method) run with the hold lifted (hold_lifted)."""
    return hold_lifted()(target)


@held_route
class WriteBack(unittest.TestCase):
    """An image that is not consistent is never written to: a live block marked free would be given to the next file."""

    def damaged(self, tmp, how):
        disk = AdfImage.create('Session', 'ofs', when=WHEN)
        disk.add_file('logs/run1.log', log_bytes(2000), when=WHEN)
        data, _ext = disk._file_blocks(disk.stat('logs/run1.log').block)
        raw = bytearray(disk.data)
        if how == 'free':
            mark_free(raw, data[1], reseal=False)
        elif how == 'free, resealed':
            mark_free(raw, data[1], reseal=True)
        elif how == 'valid flag cleared':
            struct.pack_into('>I', raw, 880 * 512 + 4 * 78, 0)
            seal(raw, 880)
        path = Path(tmp) / 'session.adf'
        path.write_bytes(bytes(raw))
        return path, data[1]

    def test_both_write_commands_refuse_and_keep_every_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'new.log'
            src.write_bytes(log_bytes(3000, seed=3))
            for how in ('free', 'free, resealed', 'valid flag cleared'):
                path, _block = self.damaged(tmp, how)
                before = path.read_bytes()
                self.assertTrue(AdfImage.open(path).check(), how)
                for args in (('add', path, src, '--write'), ('mkdir', path, 'more', '--write')):
                    code, text = run_cli(*args)
                    self.assertEqual(code, 1, (how, args, text))
                    self.assertIn('not consistent', text, how)
                    self.assertEqual(path.read_bytes(), before, (how, args))
                with self.assertRaisesRegex(AdfError, 'not consistent'):
                    AdfImage.open(path, writable=True)
                # read-only it still opens, for the pull and the check
                self.assertEqual(AdfImage.open(path).read_file('logs/run1.log'), log_bytes(2000), how)

    def test_a_changed_file_is_not_saved_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            disk = AdfImage.open(path, writable=True)
            other = AdfImage.create('B', when=WHEN)
            other.add_file('kept.txt', b'written meanwhile', when=WHEN)
            other.save(path)
            changed = path.read_bytes()
            disk.add_file('late.txt', b'x', when=WHEN)
            with self.assertRaisesRegex(AdfError, 'changed since'):
                disk.save()
            self.assertEqual(path.read_bytes(), changed)

    def test_a_read_only_image_is_never_saved_over_its_own_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            disk = AdfImage.create('A', when=WHEN)
            disk.add_file('kept.txt', b'kept', when=WHEN)
            disk.save(path)
            before = path.read_bytes()
            read_only = AdfImage.open(path)
            for args in ((), (path,), (Path(tmp) / '.' / 'a.adf',)):
                with self.assertRaisesRegex(AdfError, 'open read-only'):
                    read_only.save(*args)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf'])     # no temporary file left
            copy = Path(tmp) / 'copy.adf'
            read_only.save(copy)                                                         # a copy elsewhere is written
            self.assertEqual(copy.read_bytes(), before)

    def test_a_temporary_image_that_does_not_read_back_never_replaces_the_image(self):
        class CutShort(object):
            """A file whose writes keep only their first half and say nothing (a write cut short)."""
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.f.close()

            def write(self, data):
                self.f.write(bytes(data)[:len(data) // 2])
                return len(data)

            def fileno(self):
                return self.f.fileno()

            def flush(self):
                self.f.flush()

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            before = path.read_bytes()
            disk = AdfImage.open(path, writable=True)
            disk.add_file('late.txt', b'x' * 3000, when=WHEN)
            real = os.fdopen
            with mock.patch.object(adf_image.os, 'fdopen', lambda fd, *a, **k: CutShort(real(fd, *a, **k))):
                with self.assertRaisesRegex(AdfError, 'did not read back'):
                    disk.save()
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf'])     # no temporary file left
            disk.save()                                                                  # a whole write goes through
            self.assertEqual(AdfImage.open(path).read_file('late.txt'), b'x' * 3000)

    def test_an_image_whose_file_is_gone_is_never_written_as_a_new_file(self):
        for writable in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                disk = AdfImage.create('A', when=WHEN)
                disk.add_file('kept.txt', b'kept', when=WHEN)
                disk.save(path)
                opened = AdfImage.open(path, writable=writable)
                if writable:
                    opened.add_file('late.txt', b'x', when=WHEN)
                aside = Path(tmp) / 'moved-away.adf'
                path.rename(aside)                    # the file it was opened from is gone (moved, its disk ejected)
                for args in ((), (path,), (Path(tmp) / '.' / 'a.adf',)):
                    with self.assertRaisesRegex(AdfError, 'is gone' if writable else 'open read-only', msg=writable):
                        opened.save(*args)
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['moved-away.adf'], writable)
                copy = Path(tmp) / 'copy.adf'
                opened.save(copy)                                                            # a copy elsewhere is written
                self.assertEqual(AdfImage.open(copy).read_file('kept.txt'), b'kept', writable)

    def saved_with_another_writer(self, how, boundary, *patches):
        """An image opened writable, changed, and saved while another writer puts its own image B in its place at
        BOUNDARY (AnotherWriter); PATCHES are entered around the save as well. Returns the folder's state after it:
        (the error text or None when the save said it was done, the writer, the file under the name's bytes and inode,
        the folder's names, theirs.txt read from the file under the name or None, the bytes of every other file in
        the folder by name, the bytes the image was opened with, the changed image's bytes)."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            original = path.read_bytes()
            disk = AdfImage.open(path, writable=True)
            disk.add_file('late.txt', b'x' * 3000, when=WHEN)
            other = AnotherWriter(tmp, path, how)
            error = None
            try:
                if boundary == 'before the save':
                    other.write()
                with contextlib.ExitStack() as stack:
                    for patch in patches:
                        stack.enter_context(patch)
                    stack.enter_context(other.at(boundary))
                    try:
                        disk.save()
                    except AdfError as exc:
                        error = str(exc)
            finally:
                other.close()
            try:
                theirs = AdfImage.open(path).read_file('theirs.txt')
            except (AdfError, OSError):
                theirs = None
            names = sorted(p.name for p in Path(tmp).iterdir())
            extras = {n: (Path(tmp) / n).read_bytes() for n in names if n != 'a.adf'}
            return (error, other, path.read_bytes(), os.stat(str(path)).st_ino, names, theirs, extras, original,
                    bytes(disk.data))

    def check_kept(self, how, boundary, *patches):
        error, other, data, inode, names, theirs, extras, original, changed = self.saved_with_another_writer(
            how, boundary, *patches)
        self.assertEqual(other.fired, 1, 'the other writer never ran at this point')
        self.assertIsNotNone(error, 'the save said it was done, and the other writer\'s image is not under the name')
        self.assertIn('changed since', error)
        self.assertEqual(data, other.data)                                 # the other writer's bytes stay
        self.assertEqual(inode, other.inode)                               # the same file, not a copy of it
        for name, held in extras.items():          # beside it only the file it was opened from or the changed image
            self.assertIn(name, error)                                     # taken off the name, named in the message
            if held == other.data:                 # or the name a restore by hard link leaves: a second name of B
                self.assertIn('%s (a second name of the file under its name)' % name, error)
            else:
                self.assertIn(held, (original, changed), name)
        self.assertEqual(theirs, b'written meanwhile')

    def test_a_file_replaced_during_the_read_back_is_kept(self):
        """Another writer moves its own image B onto the name (os.replace) at each point of the save: before it (the
        control), during the read-back of the new image, on entry to os.chmod of the new image, on entry to the first
        move on the image's name, and on entry to the move that gives the new image the name. The save is refused
        every time, never reported done, and B stays under the name: the same file, the same bytes, nothing beside
        it."""
        for boundary in AnotherWriter.BOUNDARIES:
            with self.subTest(at=boundary):
                self.check_kept('replace', boundary)

    def test_a_file_written_into_during_the_save_is_kept(self):
        """A writer that has the image open (an emulator) writes B's bytes into it at the same points: refused every
        time, and the file under the name is that file, as it was written."""
        for boundary in AnotherWriter.BOUNDARIES:
            with self.subTest(at=boundary):
                self.check_kept('in place', boundary)

    def test_an_image_opened_through_a_link_is_not_saved_over_the_link(self):
        """An image opened through a link on the host (a second name that points at its file): its save is refused in
        plain words, and the link and the image file stay as they are (the link is never replaced by a file, which
        would leave the image itself without the change)."""
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(real)
            before = real.read_bytes()
            link = Path(tmp) / 'link.adf'
            link.symlink_to('a.adf')
            disk = AdfImage.open(link, writable=True)
            disk.add_file('late.txt', b'x', when=WHEN)
            with self.assertRaisesRegex(AdfError, 'is a link on the host'):
                disk.save()
            self.assertTrue(link.is_symlink())
            self.assertEqual(real.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf', 'link.adf'])
            disk.save(real)                                                  # under the file's own name it goes in
            self.assertEqual(AdfImage.open(real).read_file('late.txt'), b'x')
            self.assertTrue(link.is_symlink())

    def test_without_hard_links_the_image_is_moved_only_onto_a_free_name_or_not_saved_over(self):
        """A file system that makes no hard links (os.link fails with EPERM, as on FAT): where a move goes only onto a
        free name (Windows; a move that fails when the name is taken stands in for it here) the save goes through
        and every point of the race is still refused with B kept; elsewhere the image is not saved over at all, and
        the changed image is written beside it under a new name, never over anything."""
        def link(*args, **kwargs):
            raise OSError(errno.EPERM, 'no hard links on this file system')
        real_rename = AnotherWriter.REAL['rename']

        def rename(src, dst, *args, **kwargs):           # a move that fails when the name is taken, as on Windows
            if os.path.lexists(dst):
                raise FileExistsError(errno.EEXIST, 'the name is taken', dst)
            return real_rename(src, dst, *args, **kwargs)

        def windows():
            return [mock.patch.object(adf_image.os, 'link', link), mock.patch.object(adf_image.os, 'rename', rename),
                    mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: True))]
        for how in ('replace', 'in place'):
            for boundary in AnotherWriter.BOUNDARIES:
                with self.subTest(writer=how, at=boundary, host='moves onto free names only'):
                    self.check_kept(how, boundary, *windows())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            first = path.read_bytes()
            disk = AdfImage.open(path, writable=True)
            disk.add_file('late.txt', b'x' * 3000, when=WHEN)
            with contextlib.ExitStack() as stack:
                for patch in windows():
                    stack.enter_context(patch)
                disk.save()                                                  # whole, onto the free name
            kept, = kept_files(disk)                                         # the image it replaced, beside it
            self.assertEqual(kept.read_bytes(), first)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), sorted(['a.adf', kept.name]))
            self.assertEqual(AdfImage.open(path).read_file('late.txt'), b'x' * 3000)
            before = path.read_bytes()
            disk.add_file('later.txt', b'y' * 100, when=WHEN)
            for copy in ('a.changed.adf', 'a.changed-2.adf'):
                with mock.patch.object(adf_image.os, 'link', link), \
                        mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: False)):
                    with self.assertRaisesRegex(AdfError, 'makes no hard links'):
                        disk.save()
                self.assertEqual(path.read_bytes(), before)                  # the image is left as it is
                self.assertEqual(AdfImage.open(Path(tmp) / copy).read_file('later.txt'), b'y' * 100)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()),
                             sorted(['a.adf', 'a.changed-2.adf', 'a.changed.adf', kept.name]))

    def test_the_separate_copy_never_replaces_or_takes_off_a_file_that_takes_its_name(self):
        """Where the image is not saved over (no hard links, a move that replaces a taken name), the changed image goes
        beside it under a new name. Another writer moves its own image B onto that name right after this save made it
        (O_EXCL): B stays there, the same file with the same bytes, and the changed image goes under the next free
        name. A publication that then fails (no space) never takes B off either; without B, what it made under the
        name is kept as it is and named."""
        def link(*args, **kwargs):
            raise OSError(errno.EPERM, 'no hard links on this file system')

        def no_space(*args, **kwargs):
            raise OSError(errno.ENOSPC, 'no space left on the disk')
        real_open, real_replace = os.open, os.replace
        for arrives, fails in ((True, False), (True, True), (False, True)):
            with self.subTest(another_file_arrives=arrives, publication_fails=fails), \
                    tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                before = path.read_bytes()
                disk = AdfImage.open(path, writable=True)
                disk.add_file('later.txt', b'y' * 100, when=WHEN)
                other = AdfImage.create('B', when=WHEN)
                other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
                theirs = Path(tmp) / 'b.adf'
                if arrives:
                    theirs.write_bytes(bytes(other.data))
                    inode = os.stat(str(theirs)).st_ino
                copy = Path(tmp) / 'a.changed.adf'
                arrived = []

                def opened(p, flags, *args, **kwargs):
                    fd = real_open(p, flags, *args, **kwargs)
                    if arrives and not arrived and os.path.basename(os.fspath(p)) == copy.name and flags & os.O_EXCL:
                        arrived.append(p)                           # the name was just made by this save: B moves in
                        real_replace(str(theirs), str(copy))
                    return fd

                def replace(src, dst, *args, **kwargs):
                    if os.path.basename(os.fspath(dst)).startswith('a.changed'):
                        no_space()
                    return real_replace(src, dst, *args, **kwargs)
                patches = [mock.patch.object(adf_image.os, 'link', link),
                           mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: False)),
                           mock.patch.object(adf_image.os, 'open', opened)]
                if fails:                                           # the publication fails, however it is made
                    patches += [mock.patch.object(adf_image.os, 'fsync', no_space),
                                mock.patch.object(adf_image.os, 'replace', replace)]
                with contextlib.ExitStack() as stack:
                    for patch in patches:
                        stack.enter_context(patch)
                    with self.assertRaises((AdfError, OSError)) as caught:
                        disk.save()
                self.assertEqual(len(arrived), 1 if arrives else 0)
                self.assertEqual(path.read_bytes(), before)                  # the image is left as it is
                names = sorted(p.name for p in Path(tmp).iterdir())
                if arrives:
                    self.assertTrue(copy.exists(), 'the file that took the name was taken off')
                    self.assertEqual(copy.read_bytes(), bytes(other.data))   # B stays: its bytes and its file
                    self.assertEqual(os.stat(str(copy)).st_ino, inode)
                if fails:                                           # what is under the name is kept, and named
                    self.assertEqual(names, ['a.adf', 'a.changed.adf'])
                    self.assertIn(str(copy), str(caught.exception))
                else:
                    self.assertIn('a.changed-2.adf', str(caught.exception))
                    self.assertEqual(names, ['a.adf', 'a.changed-2.adf', 'a.changed.adf'])
                    self.assertEqual(AdfImage.open(Path(tmp) / 'a.changed-2.adf').read_file('later.txt'), b'y' * 100)

    def test_a_failure_after_the_file_is_moved_off_its_name_never_loses_it(self):
        """One file-system call failing (OSError, as a disk error does) after the image file was moved off its name:
        the first such call, then the second, and on, until the save gets through without the failure. Whatever
        fails, the file it was opened from is never lost: it is under its name again, or the message names where it is
        kept; a save that goes through says where the image it replaced is kept; every other file beside the image is
        one the message or the save names."""
        k = 0
        while True:
            k += 1
            self.assertLess(k, 60, 'the failure never stopped firing')
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                before = path.read_bytes()
                disk = AdfImage.open(path, writable=True)
                disk.add_file('later.txt', b'y' * 100, when=WHEN)
                fault = OneFault(path, k)
                error = None
                with fault:
                    try:
                        disk.save()
                    except (AdfError, OSError) as exc:
                        error = '%s: %s' % (type(exc).__name__, exc)
                if not fault.fired:
                    self.assertGreater(k, 1, 'no file-system call after the move was seen')
                    break
                with self.subTest(failing=k, call=fault.fired):
                    names = sorted(p.name for p in Path(tmp).iterdir())
                    held = {n: (Path(tmp) / n).read_bytes() for n in names}
                    if error is None:
                        kept = kept_files(disk)
                        self.assertTrue(kept, 'the save went through and says nothing of what it replaced')
                        self.assertEqual(AdfImage.open(path).read_file('later.txt'), b'y' * 100)
                        self.assertEqual(held.get(kept[0].name), before)
                        # round 10: a failed removal of the temporary name keeps it and names it: a second name of
                        # the saved image, never taken off by a second try
                        for extra in kept[1:]:
                            self.assertTrue(extra.name.endswith('.tmp'), kept)
                            self.assertEqual(os.stat(str(extra)).st_ino, os.stat(str(path)).st_ino)
                        self.assertLessEqual(len(kept), 2, kept)
                        self.assertEqual(names, sorted(['a.adf'] + [k.name for k in kept]))
                    else:
                        found = [n for n, data in held.items() if data == before]
                        self.assertTrue(found, 'the file it was opened from is lost')
                        self.assertTrue('a.adf' in found or any(n in error for n in found), error)
                        for n in names:
                            if n != 'a.adf':
                                self.assertIn(n, error)       # nothing beside it that the message does not name

    def test_a_writer_that_keeps_the_image_open_through_the_save_loses_nothing(self):
        """A writer holds the image open (r+b) through a save that goes through, and writes its own image B into it,
        flushed and synced, after the save's last check: on entry to the save's removal of the file it moved off,
        where it has one, else as soon as save() returns. B is never lost: the file it wrote into is kept beside the
        image, under the name the save gives (disk.kept), with B's bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            disk = AdfImage.open(path, writable=True)
            disk.add_file('later.txt', b'y' * 100, when=WHEN)
            other = AdfImage.create('B', when=WHEN)
            other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
            theirs = bytes(other.data)
            handle = open(str(path), 'r+b')
            written = []

            def write():
                if written:
                    return
                written.append(1)
                handle.seek(0)
                handle.write(theirs)
                handle.flush()
                os.fsync(handle.fileno())
            real_remove = os.remove

            def remove(p, *args, **kwargs):
                if os.fspath(p).endswith('.old'):
                    write()                                         # on entry to the removal of the moved-off file
                return real_remove(p, *args, **kwargs)
            try:
                with mock.patch.object(adf_image.os, 'remove', remove):
                    disk.save()
                write()                                             # else: right after the save
            finally:
                handle.close()
            self.assertEqual(AdfImage.open(path).read_file('later.txt'), b'y' * 100)
            holding = [p.name for p in Path(tmp).iterdir() if p.read_bytes() == theirs]
            kept = kept_files(disk)
            self.assertEqual(holding, [kept[0].name] if kept else ['a kept file'], 'the writer\'s bytes are lost')
            self.assertEqual(AdfImage.open(kept[0]).read_file('theirs.txt'), b'written meanwhile')

    def test_the_command_line_says_where_the_image_it_replaced_is_kept(self):
        """add and mkdir with --write: the image changes, and the command names the file the image it replaced is kept
        in, beside it, with the bytes it had."""
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(image)
            src = Path(tmp) / 'src'
            src.mkdir()
            (src / 'new.txt').write_bytes(b'new')
            for args in (('add', image, src / 'new.txt', '--write'), ('mkdir', image, 'more', '--write')):
                with self.subTest(command=args[0]):
                    before = image.read_bytes()
                    old = set(p.name for p in Path(tmp).iterdir())
                    code, text = run_cli(*args)
                    self.assertEqual(code, 0, text)
                    made = sorted(set(p.name for p in Path(tmp).iterdir()) - old)
                    self.assertEqual(len(made), 1, made)
                    self.assertIn('is kept as %s' % (Path(tmp) / made[0]), text)
                    self.assertEqual((Path(tmp) / made[0]).read_bytes(), before)
            self.assertEqual(AdfImage.open(image).read_file('new.txt'), b'new')

    def test_a_separate_copy_whose_write_fails_or_changes_is_kept_as_it_is(self):
        """Where the image is not saved over (no hard links, a move that replaces a taken name), the changed image's
        copy beside it is written and synced. Another writer moves its own image B onto the copy's name (os.replace)
        on entry to the removal a failed copy was given before, after its inode check, where there is one, else as
        soon as the save returns; or writes B into the copy through a handle of its own right before the sync fails
        (no space); or right after a sync that goes through, before the copy is read back. What is under the name is
        kept, never taken off by its name or its inode: B, byte for byte, named in the message and in disk.kept, and
        the image itself is left as it is."""
        def link(*args, **kwargs):
            raise OSError(errno.EPERM, 'no hard links on this file system')
        real_fsync, real_remove, real_replace = os.fsync, os.remove, os.replace
        for how in ('B moved onto it at the removal', 'B written into it before the error',
                    'B written into it before the read-back'):
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                before = path.read_bytes()
                disk = AdfImage.open(path, writable=True)
                disk.add_file('later.txt', b'y' * 100, when=WHEN)
                other = AdfImage.create('B', 'ofs', when=WHEN)
                other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
                theirs = bytes(other.data)
                copy = Path(tmp) / 'a.changed.adf'
                src = Path(tmp) / 'b.adf'
                if how.startswith('B moved'):
                    src.write_bytes(theirs)
                made, moved = [], []

                def write_b():
                    with open(str(copy), 'r+b') as handle:
                        handle.write(theirs)
                        handle.flush()
                        real_fsync(handle.fileno())

                def fsync(fd):
                    if os.path.lexists(str(copy)) and os.path.samestat(os.fstat(fd), os.lstat(str(copy))):
                        made.append(os.fstat(fd).st_ino)
                        if how.endswith('before the read-back'):
                            real_fsync(fd)
                            write_b()
                            return None
                        if how.endswith('before the error'):
                            write_b()
                        raise OSError(errno.ENOSPC, 'no space left on the disk')
                    return real_fsync(fd)

                def move_b():
                    if how.startswith('B moved') and not moved:
                        moved.append(os.stat(str(src)).st_ino)
                        real_replace(str(src), str(copy))

                def remove(p, *args, **kwargs):
                    if os.path.realpath(os.fspath(p)) == os.path.realpath(str(copy)):
                        move_b()                                  # on entry to the removal, after its inode check
                    return real_remove(p, *args, **kwargs)
                with mock.patch.object(adf_image.os, 'link', link), \
                        mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: False)), \
                        mock.patch.object(adf_image.os, 'fsync', fsync), \
                        mock.patch.object(adf_image.os, 'remove', remove):
                    with self.assertRaises(AdfError) as caught:
                        disk.save()
                move_b()                                          # else: as soon as the save returns
                self.assertEqual(path.read_bytes(), before)       # the image is left as it is
                self.assertEqual(len(made), 1)
                self.assertTrue(copy.exists(), 'what was under the name was taken off')
                self.assertEqual(copy.read_bytes(), theirs)       # B, byte for byte
                self.assertEqual(os.stat(str(copy)).st_ino, moved[0] if moved else made[0])
                self.assertIn(str(copy), str(caught.exception))
                self.assertIn('take it off by hand', str(caught.exception))
                self.assertEqual(kept_files(disk), (copy,))
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf', 'a.changed.adf'])
                self.assertEqual(AdfImage.open(copy).read_file('theirs.txt'), b'written meanwhile')

    def test_a_refusal_keeps_the_changed_image_it_takes_off_the_name(self):
        """Once the new image has the name, another writer writes its own image B into it through a handle of its own,
        and the save's last read of the file it moved off then fails (an I/O error). The save is refused, the file it
        was opened from is under its name again, and the image the refusal takes off the name is kept beside it,
        never taken off (its inode being this save's shows nothing of its bytes): B, byte for byte, named in the
        message and in disk.kept."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            before = path.read_bytes()
            disk = AdfImage.open(path, writable=True)
            disk.add_file('later.txt', b'y' * 100, when=WHEN)
            other = AdfImage.create('B', 'ofs', when=WHEN)
            other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
            theirs = bytes(other.data)
            wrote = []

            def holds_opened(image, old):
                with open(str(path), 'r+b') as handle:           # the new image, under the name now
                    handle.write(theirs)
                    handle.flush()
                    os.fsync(handle.fileno())
                wrote.append(os.stat(str(path)).st_ino)
                raise OSError(errno.EIO, 'input/output error reading %s' % old)
            with mock.patch.object(AdfImage, '_holds_opened', holds_opened):
                with self.assertRaises(AdfError) as caught:
                    disk.save()
            error = str(caught.exception)
            self.assertEqual(len(wrote), 1)
            self.assertEqual(path.read_bytes(), before)           # the file it was opened from, under its name again
            holding = [p for p in Path(tmp).iterdir() if p.read_bytes() == theirs]
            self.assertEqual(len(holding), 1, 'B is lost')
            self.assertEqual(os.stat(str(holding[0])).st_ino, wrote[0])
            self.assertIn(str(holding[0]), error)
            olds = [p for p in Path(tmp).iterdir() if p.name.endswith('.old')]
            self.assertEqual(len(olds), 1, 'the name the restore leaves is taken off')
            self.assertTrue(os.path.samefile(str(olds[0]), str(path)))     # a second name of the file under the name
            self.assertIn('%s (a second name of the file under its name)' % olds[0], error)
            self.assertEqual(kept_files(disk), (olds[0], holding[0]))
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()),
                             sorted(['a.adf', holding[0].name, olds[0].name]))
            self.assertEqual(AdfImage.open(holding[0]).read_file('theirs.txt'), b'written meanwhile')

    def test_a_restore_by_hard_link_never_takes_off_the_name_it_restores_from(self):
        """A writer holds the image open (r+b) from before the save. At the save's last read of the file it moved off,
        the writer writes its own valid OFS image B into it through that handle, flushed and synced, and the real read
        then finds the change: the save is refused. The refusal gives the file moved off its name back by a hard link;
        right after that link goes through, before anything else, a third program moves its own valid image C onto
        the name (os.replace). B is never lost: it stays under the name it was moved off to, kept and named; C stays
        under the name; the changed image the refusal took off the name is kept and named; and the message says what
        is under the name from a look at it, never that the moved-off file is back. The control, without C: B under
        the name, and the moved-off name kept beside it as its second name and named as such."""
        for third in (True, False):
            with self.subTest(third_program_replaces_the_name=third), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                disk = AdfImage.open(path, writable=True)
                disk.add_file('later.txt', b'y' * 100, when=WHEN)
                b = AdfImage.create('B', 'ofs', when=WHEN)
                b.add_file('theirs.txt', b'written meanwhile', when=WHEN)
                theirs = bytes(b.data)
                c = AdfImage.create('C', 'ofs', when=WHEN)
                c.add_file('third.txt', b'moved in after the link', when=WHEN)
                later = bytes(c.data)
                c_src = Path(tmp) / 'c.adf'
                if third:
                    c_src.write_bytes(later)
                    c_inode = os.stat(str(c_src)).st_ino
                real_holds, real_link, real_replace = AdfImage._holds_opened, os.link, os.replace
                wrote, linked = [], []
                handle = open(str(path), 'r+b')

                def holds_opened(image, old):
                    handle.seek(0)
                    handle.write(theirs)                         # B, through the descriptor opened before the save
                    handle.flush()
                    os.fsync(handle.fileno())
                    wrote.append(os.fstat(handle.fileno()).st_ino)
                    return real_holds(image, old)                # the real check, which finds the change

                def link(src, dst, *args, **kwargs):
                    result = real_link(src, dst, *args, **kwargs)
                    if os.fspath(src).endswith('.old') and os.path.abspath(os.fspath(dst)) == str(path):
                        linked.append(Path(os.fspath(src)))
                        if third:
                            real_replace(str(c_src), str(path))  # right after the link goes through
                    return result
                try:
                    with mock.patch.object(AdfImage, '_holds_opened', holds_opened), \
                            mock.patch.object(adf_image.os, 'link', link):
                        with self.assertRaises(AdfError) as caught:
                            disk.save()
                finally:
                    handle.close()
                error = str(caught.exception)
                changed = bytes(disk.data)
                self.assertEqual((len(wrote), len(linked)), (1, 1), error)
                old = linked[0]
                self.assertIn('changed since', error)
                self.assertTrue(old.exists(), 'the name the restore links from was taken off')
                self.assertEqual(old.read_bytes(), theirs)                     # B, byte for byte
                self.assertEqual(os.stat(str(old)).st_ino, wrote[0])           # the file written into
                news = [p for p in Path(tmp).iterdir() if p.name.endswith('.new')]
                self.assertEqual(len(news), 1)
                self.assertEqual(news[0].read_bytes(), changed)                # the changed image, byte for byte
                self.assertEqual(kept_files(disk), (old, news[0]))
                for kept in (old, news[0]):
                    self.assertIn(str(kept), error)
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), sorted(['a.adf', old.name, news[0].name]))
                if third:
                    self.assertEqual(path.read_bytes(), later)                 # C, byte for byte
                    self.assertEqual(os.stat(str(path)).st_ino, c_inode)
                    self.assertNotIn('under it again', error)
                    self.assertIn('another file is under its name', error)
                    self.assertNotIn('second name', error)
                    self.assertEqual(AdfImage.open(path).read_file('third.txt'), b'moved in after the link')
                else:
                    self.assertEqual(path.read_bytes(), theirs)                # B, under the name again
                    self.assertTrue(os.path.samefile(str(path), str(old)))
                    self.assertIn('the file that was moved off its name is under it again', error)
                    self.assertIn('%s (a second name of the file under its name)' % old, error)
                self.assertEqual(AdfImage.open(old).read_file('theirs.txt'), b'written meanwhile')
                self.assertEqual(AdfImage.open(news[0]).read_file('later.txt'), b'y' * 100)

    def test_a_file_the_rollback_moves_off_the_name_is_kept_when_it_cannot_go_back(self):
        """The save is refused once the new image has the name (the last read of the file it moved off finds it
        changed). Right before the refusal moves the new image off the name, another program moves its own valid image
        B onto the name (os.replace), so the refusal's move takes B off it; giving B its name back then fails (no
        space). B is kept under the name the refusal moved it to and named, in the message and in disk.kept, beside
        the file moved off at the start; the message says that nothing is under the name. The changed image, which B
        took off the name, keeps its temporary name (round 8: kept through every check), its only name left: kept,
        named as such, never taken off by the save's clean-up."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            before = path.read_bytes()
            disk = AdfImage.open(path, writable=True)
            disk.add_file('later.txt', b'y' * 100, when=WHEN)
            b = AdfImage.create('B', 'ofs', when=WHEN)
            b.add_file('theirs.txt', b'written meanwhile', when=WHEN)
            theirs = bytes(b.data)
            b_src = Path(tmp) / 'b.adf'
            b_src.write_bytes(theirs)
            real_replace, real_link = os.replace, os.link
            moved, refused = [], []

            def replace(src, dst, *args, **kwargs):
                if not moved and os.path.abspath(os.fspath(src)) == str(path) and os.fspath(dst).endswith('.new'):
                    moved.append(os.stat(str(b_src)).st_ino)
                    real_replace(str(b_src), str(path))          # B onto the name, right before the rollback's move
                return real_replace(src, dst, *args, **kwargs)

            def link(src, dst, *args, **kwargs):
                if os.fspath(src).endswith('.new') and os.path.abspath(os.fspath(dst)) == str(path):
                    refused.append(Path(os.fspath(src)))
                    raise OSError(errno.ENOSPC, 'no space left on the disk')
                return real_link(src, dst, *args, **kwargs)
            with mock.patch.object(AdfImage, '_holds_opened', lambda image, old: False), \
                    mock.patch.object(adf_image.os, 'replace', replace), \
                    mock.patch.object(adf_image.os, 'link', link):
                with self.assertRaises(AdfError) as caught:
                    disk.save()
            error = str(caught.exception)
            self.assertEqual((len(moved), len(refused)), (1, 1), error)
            held = refused[0]
            self.assertTrue(held.exists(), 'B is lost')
            self.assertEqual(held.read_bytes(), theirs)                        # B, byte for byte
            self.assertEqual(os.stat(str(held)).st_ino, moved[0])
            olds = [p for p in Path(tmp).iterdir() if p.name.endswith('.old')]
            self.assertEqual(len(olds), 1)
            self.assertEqual(olds[0].read_bytes(), before)                     # the file moved off at the start
            temps = [p for p in Path(tmp).iterdir() if p.name.endswith('.tmp')]
            self.assertEqual(len(temps), 1, 'the changed image lost its last name')
            self.assertEqual(temps[0].read_bytes(), bytes(disk.data))          # the changed image, byte for byte
            self.assertEqual(os.stat(str(temps[0])).st_nlink, 1)
            for kept in (olds[0], held, temps[0]):
                self.assertIn(str(kept), error)
            self.assertIn('%s, the only name left of that file' % temps[0], error)
            self.assertEqual(kept_files(disk), (olds[0], held, temps[0]))
            self.assertFalse(os.path.lexists(str(path)))
            self.assertIn('nothing is under its name', error)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()),
                             sorted([olds[0].name, held.name, temps[0].name]))
            self.assertEqual(AdfImage.open(held).read_file('theirs.txt'), b'written meanwhile')

    def test_a_separate_copy_that_cannot_be_read_back_is_kept_and_named(self):
        """Where the image is not saved over (no hard links, a move that replaces a taken name), the changed image's
        copy beside it is written and synced, and opening it to read it back then fails (an I/O error). The save is a
        refusal (AdfError, never a bare OSError) that keeps the copy as it is and names it, in the message and in
        disk.kept; the image itself is left as it is."""
        def link(*args, **kwargs):
            raise OSError(errno.EPERM, 'no hard links on this file system')
        real_open = open
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.adf'
            AdfImage.create('A', when=WHEN).save(path)
            before = path.read_bytes()
            disk = AdfImage.open(path, writable=True)
            disk.add_file('later.txt', b'y' * 100, when=WHEN)
            copy = Path(tmp) / 'a.changed.adf'
            failed = []

            def opened(p, mode='r', *args, **kwargs):
                if not failed and os.path.abspath(os.fspath(p)) == str(copy) and mode == 'rb':
                    failed.append(os.lstat(str(copy)).st_size)    # after the write went through
                    raise OSError(errno.EIO, 'input/output error reading %s' % copy)
                return real_open(p, mode, *args, **kwargs)
            with mock.patch.object(adf_image.os, 'link', link), \
                    mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: False)), \
                    mock.patch.object(adf_image, 'open', opened, create=True):
                with self.assertRaises(AdfError) as caught:
                    disk.save()
            error = str(caught.exception)
            self.assertEqual(failed, [len(disk.data)])
            self.assertEqual(path.read_bytes(), before)                        # the image is left as it is
            self.assertEqual(copy.read_bytes(), bytes(disk.data))              # the copy, as written
            self.assertIn(str(copy), error)
            self.assertIn('take it off by hand', error)
            self.assertEqual(kept_files(disk), (copy,))
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf', 'a.changed.adf'])

    def test_a_create_never_replaces_a_disk_that_arrives_while_it_is_made(self):
        """create PATH --name A without --force on a PATH where nothing is: another writer makes PATH meanwhile
        (exclusively, holding a valid OFS disk B with its own file) on entry to the save. The create says it is
        refused (exit 1) and B stays byte for byte, the same file, with nothing beside it; twice, each time on its own
        folder. A disk that passes the structure check is not enough: B's own bytes are compared."""
        other = AdfImage.create('B', 'ofs', when=WHEN)
        other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
        theirs = bytes(other.data)
        real_save = AdfImage.save
        for run in (1, 2):
            with self.subTest(run=run), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                arrived = []

                def save(disk, *args, **kwargs):
                    if not arrived:
                        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                        with os.fdopen(fd, 'wb') as out:
                            out.write(theirs)
                        arrived.append(os.stat(str(path)).st_ino)
                    return real_save(disk, *args, **kwargs)
                with mock.patch.object(AdfImage, 'save', save):
                    code, said = run_cli('create', path, '--name', 'A')
                self.assertEqual(len(arrived), 1, 'the other writer never ran')
                self.assertEqual(code, 1, said)
                self.assertEqual(path.read_bytes(), theirs)                  # B's own bytes, not only a valid disk
                self.assertEqual(os.stat(str(path)).st_ino, arrived[0])
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf'])
                self.assertEqual(AdfImage.open(path).read_file('theirs.txt'), b'written meanwhile')


class OneFault(object):
    """One file-system call of a save failing with OSError (EIO): the K-th call made after the image file PATH was
    moved off its name (os.replace with PATH as its source). The calls counted are os.lstat, os.stat, os.link,
    os.remove, os.unlink, os.replace, os.rename, os.open, os.fsync and Path.read_bytes. FIRED is the call that
    failed."""

    CALLS = ('lstat', 'stat', 'link', 'remove', 'unlink', 'replace', 'rename', 'open', 'fsync')

    def __init__(self, path, k):
        self.name = os.path.abspath(str(path))
        self.k, self.seen, self.moved, self.fired = k, 0, False, None
        self.stack = None

    def _count(self, what):
        if self.moved and self.fired is None:
            self.seen += 1
            if self.seen == self.k:
                self.fired = '%d: %s' % (self.k, what)
                raise OSError(errno.EIO, 'input/output error (injected)')

    def __enter__(self):
        self.stack = contextlib.ExitStack()
        for op in self.CALLS:
            real = getattr(os, op)

            def call(*args, _op=op, _real=real, **kwargs):
                self._count('os.%s(%s)' % (_op, ', '.join(os.path.basename(str(a)) for a in args[:2])))
                result = _real(*args, **kwargs)
                if _op == 'replace' and os.path.abspath(os.fspath(args[0])) == self.name:
                    self.moved = True
                return result
            self.stack.enter_context(mock.patch.object(adf_image.os, op, call))
        real_read = Path.read_bytes

        def read_bytes(p):
            self._count('read_bytes(%s)' % p.name)
            return real_read(p)
        self.stack.enter_context(mock.patch.object(Path, 'read_bytes', read_bytes))
        return self

    def __exit__(self, *exc):
        self.stack.close()


class AnotherWriter(object):
    """A second writer of the image file PATH, which puts its own image B in its place once, at one point of a save.
    HOW 'replace' moves a file holding B onto the name (os.replace, as a program that saves through a temporary file
    does); 'in place' writes B's bytes into the file through a handle it opened before the save (as an emulator that
    has the image open does). INODE is the file that holds B: the one moved, or the one written into."""

    BOUNDARIES = ('before the save', 'the read-back of the new image', 'os.chmod of the new image',
                  'the first move on the image name', 'the move that gives the new image the name')
    REAL = {name: getattr(os, name) for name in ('chmod', 'replace', 'rename', 'link')}

    def __init__(self, folder, path, how):
        self.path, self.how, self.fired, self.handle = path, how, 0, None
        other = AdfImage.create('B', when=WHEN)
        other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
        self.data = bytes(other.data)
        if how == 'replace':
            self.source = Path(folder) / 'b.adf'
            self.source.write_bytes(self.data)
            self.inode = os.stat(str(self.source)).st_ino
        else:
            self.handle = open(str(path), 'r+b')
            self.inode = os.fstat(self.handle.fileno()).st_ino

    def write(self):
        if self.fired:
            return
        self.fired += 1
        if self.how == 'replace':
            self.REAL['replace'](str(self.source), str(self.path))
        else:
            self.handle.seek(0)
            self.handle.write(self.data)
            self.handle.flush()

    def close(self):
        if self.handle is not None:
            self.handle.close()

    def is_new_image(self, p):
        base = os.path.basename(os.fspath(p))
        return base.startswith(self.path.name + '.') and base.endswith('.tmp')

    def is_name(self, p):
        return os.path.abspath(os.fspath(p)) == os.path.abspath(str(self.path))

    @contextlib.contextmanager
    def at(self, boundary):
        """The save's calls patched so that the writer runs on entry to the one at BOUNDARY (then the call itself, as
        it is at that moment: a test may have patched it already)."""
        current = {name: getattr(adf_image.os, name) for name in self.REAL}
        with contextlib.ExitStack() as stack:
            if boundary == 'the read-back of the new image':
                real = Path.read_bytes

                def read_bytes(p):
                    data = real(p)
                    if self.is_new_image(p):
                        self.write()
                    return data
                stack.enter_context(mock.patch.object(Path, 'read_bytes', read_bytes))
            elif boundary == 'os.chmod of the new image':
                def chmod(p, *args, **kwargs):
                    if self.is_new_image(p):
                        self.write()
                    return current['chmod'](p, *args, **kwargs)
                stack.enter_context(mock.patch.object(adf_image.os, 'chmod', chmod))
            elif boundary in ('the first move on the image name', 'the move that gives the new image the name'):
                first = boundary == 'the first move on the image name'
                for op in ('replace', 'rename', 'link'):
                    def moved(src, dst, *args, _op=op, **kwargs):
                        if (self.is_name(src) or self.is_name(dst)) if first else (
                                self.is_new_image(src) and self.is_name(dst)):
                            self.write()
                        return current[_op](src, dst, *args, **kwargs)
                    stack.enter_context(mock.patch.object(adf_image.os, op, moved))
            yield


def rename_raw(disk, path, raw):
    """The entry at PATH renamed to the bytes RAW (at most 30) on the disk itself, past the writer's own name rules,
    as a disk made elsewhere may hold any name; its hash bucket moved to match."""
    n = disk._lookup(adf_image.split_path(path))
    parent = disk._words(n)[125]
    disk._unlink(parent, n, disk._entry_name(n))
    block = bytearray(disk._block(n))
    block[0x1B0] = len(raw)
    block[0x1B1:0x1B1 + 30] = raw.ljust(30, b'\0')
    struct.pack_into('>I', block, 20, adf_image.header_checksum(block))
    disk._put(n, block)
    disk._link(parent, n, raw)


def listing(folder):
    return sorted(str(p.relative_to(folder)) for p in Path(folder).rglob('*'))


class AfterTheReadBackFstat(object):
    """Another program at one exact point of a read-back of PATH: right after the real os.fstat on a handle the tool
    opens on PATH for reading ('rb', through the tool's own open), before that handle reads a byte (written_as, the
    save's final check, the separate copy's read-back). ACTION runs once; ARMED, a callable, says from when on such a
    handle counts (None: from the start). FIRED counts the runs."""

    def __init__(self, path, action, armed=None):
        self.name = os.path.abspath(str(path))
        self.action, self.armed = action, armed or (lambda: True)
        self.fds, self.fired, self.stack = set(), 0, None

    def __enter__(self):
        real_open, real_fstat = open, os.fstat

        def opened(p, mode='r', *args, **kwargs):
            handle = real_open(p, mode, *args, **kwargs)
            if (not self.fired and mode == 'rb' and not isinstance(p, int)
                    and os.path.abspath(os.fspath(p)) == self.name and self.armed()):
                self.fds.add(handle.fileno())
            return handle

        def fstat(fd, *args, **kwargs):
            result = real_fstat(fd, *args, **kwargs)
            if not self.fired and fd in self.fds:
                self.fired += 1
                self.fds.clear()
                self.action()                       # after the real fstat, before the handle reads
            return result
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(mock.patch.object(adf_image, 'open', opened, create=True))
        self.stack.enter_context(mock.patch.object(adf_image.os, 'fstat', fstat))
        return self

    def __exit__(self, *exc):
        self.stack.close()


class InsideTheReadBack(object):
    """Another program at one exact point INSIDE a read-back of PATH (read_back), once the tool's read handle on PATH
    ('rb', through the tool's own open) has read it: AT 'look', immediately before the real os.lstat of the name that
    follows the first read; AT 'end', after the second read, immediately before the real os.fstat that ends the
    read-back. ACTION runs once (in the tests a write into the same file in place, through a second handle of its
    own); ARMED, a callable, says from when on such a handle counts. FIRED counts the runs."""

    def __init__(self, path, action, at, armed=None):
        self.name = os.path.abspath(str(path))
        self.action, self.at, self.armed = action, at, armed or (lambda: True)
        self.fds, self.fstats, self.fired, self.stack = set(), {}, 0, None

    def fire(self):
        self.fired += 1
        self.fds.clear()
        self.action()

    def __enter__(self):
        real_open, real_fstat, real_lstat = open, os.fstat, os.lstat

        def opened(p, mode='r', *args, **kwargs):
            handle = real_open(p, mode, *args, **kwargs)
            if (not self.fired and mode == 'rb' and not isinstance(p, int)
                    and os.path.abspath(os.fspath(p)) == self.name and self.armed()):
                self.fds.add(handle.fileno())
                self.fstats[handle.fileno()] = 0
            return handle

        def lstat(p, *args, **kwargs):
            if (self.at == 'look' and not self.fired and self.fds and not isinstance(p, int)
                    and os.path.abspath(os.fspath(p)) == self.name):
                self.fire()                         # after the first read, before the real look at the name
            return real_lstat(p, *args, **kwargs)

        def fstat(fd, *args, **kwargs):
            if self.at == 'end' and not self.fired and fd in self.fds:
                self.fstats[fd] += 1
                if self.fstats[fd] == 2:
                    self.fire()                     # after the second read, before the real fstat that ends it
            return real_fstat(fd, *args, **kwargs)
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(mock.patch.object(adf_image, 'open', opened, create=True))
        self.stack.enter_context(mock.patch.object(adf_image.os, 'lstat', lstat))
        self.stack.enter_context(mock.patch.object(adf_image.os, 'fstat', fstat))
        return self

    def __exit__(self, *exc):
        self.stack.close()


def write_in_place(path, data, cut=None, tick=False):
    """Another program writes into the file PATH in place, through a handle of its own (flushed and synced): DATA
    from its start, then, with CUT, the file cut to CUT bytes. TICK: first a wait of 50 ms, longer than a tick of
    the file system's clock, so the write moves the file's times. Returns the inode written."""
    if tick:
        time.sleep(0.05)
    with open(str(path), 'r+b') as handle:
        handle.write(data)
        if cut is not None:
            handle.truncate(cut)
        handle.flush()
        os.fsync(handle.fileno())
        return os.fstat(handle.fileno()).st_ino


@held_route
class FinalCheck(unittest.TestCase):
    """Round 8 of the save over the image's own file (AdfImage._replace_own; ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77).
    A valid OFS image A is opened writable and changed (change.txt). At entry to the save's last read of the file it
    moved off (_holds_opened), once the image's name is seen to hold exactly the changed image, another program
    replaces the name with its own valid image C (os.replace), writes its valid image B into the new image in place
    (through a handle of its own, flushed and synced), or writes B in place and then replaces the name with C; or the
    save's final read of the name fails (an I/O error); or C replaces the name right after the real os.fstat of the
    final read's handle, before it reads (the look at the name after the read). Every one is a refusal (KeptFiles,
    never a save reported done): a different file under the name (C) is left as it is, the same file with its bytes;
    the new image under the name is taken off again and kept, and the opened file put back; the new image's temporary
    name, kept through every check, is kept and named whenever it is that image's only name left, also across
    _write's own clean-up and across an interrupt; nothing else is left beside the image; the image counts as opened
    with the bytes it had. The control, without any of it: the save goes through, the changed image under the name,
    the image it replaced kept beside it, and no temporary name left."""

    RACES = ('control', 'C replaces it', 'B in place', 'B in place, then C', 'the final read fails',
             'C after the final open', 'C replaces it, then an interrupt')
    # round 9: another program writes into the new image in place INSIDE the final read-back, after its first read
    # (before the look at the name) or after its second read (at its end), through a handle of its own: B whole (the
    # same size), or the file cut to 1024 bytes; the control writes nothing there
    READ_BACK_WRITES = ('nothing inside the final read', 'B inside the final read', 'cut inside the final read',
                        'B at the end of the final read', 'cut at the end of the final read')

    def run_race(self, race, looks_fail=0, cut=None, removal=None):
        """RACE as above. LOOKS_FAIL: that many of the recovery's looks at the save's temporary name (os.lstat while
        _recover runs) fail with an I/O error. CUT: an interrupt inside the recovery, at its first look at the
        temporary name ('look'), at its move of the new image off the name ('take off') or at its link that gives the
        file moved off its name back ('put back'). REMOVAL (round 10): 'counted', every os.remove of the save's
        temporary name counted ('removes'); 'fails', each of them fails with an I/O error and takes nothing off."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        folder = Path(tmp) / 'image'                 # the image's folder: nothing else in it
        folder.mkdir()
        path = folder / 'a.adf'
        a = AdfImage.create('A', 'ofs', when=WHEN)
        a.add_file('first.txt', b'the image as opened', when=WHEN)
        a.save(path)
        original, first_inode = path.read_bytes(), os.stat(str(path)).st_ino
        disk = AdfImage.open(path, writable=True)
        disk.add_file('change.txt', b'the edit', when=WHEN)
        b = AdfImage.create('B', 'ofs', when=WHEN)
        b.add_file('theirs.txt', b'written in place meanwhile', when=WHEN)
        c = AdfImage.create('C', 'ofs', when=WHEN)
        c.add_file('third.txt', b'moved onto the name meanwhile', when=WHEN)
        c_src = Path(tmp) / 'c.src'                  # beside the image's folder, moved onto the name by the race
        c_src.write_bytes(bytes(c.data))
        state = {'seen': [], 'wrote': [], 'c_inode': os.stat(str(c_src)).st_ino, 'armed': []}
        real_holds, real_open = AdfImage._holds_opened, open

        def replace_with_c():
            os.replace(str(c_src), str(path))

        def holds_opened(image, old):
            state['seen'].append(path.read_bytes() == bytes(image.data))    # the name holds exactly the edit
            if race.startswith('B in place'):
                with real_open(str(path), 'r+b') as handle:
                    handle.write(bytes(b.data))
                    handle.flush()
                    os.fsync(handle.fileno())
                    state['wrote'].append(os.fstat(handle.fileno()).st_ino)
            if race in ('C replaces it', 'B in place, then C', 'C replaces it, then an interrupt'):
                replace_with_c()
            if race in ('the final read fails', 'C after the final open') or race in self.READ_BACK_WRITES:
                state['armed'].append(1)
            if race.endswith('an interrupt'):
                raise KeyboardInterrupt()
            return real_holds(image, old)

        def failing_open(p, mode='r', *args, **kwargs):
            if state['armed'] and mode == 'rb' and os.path.abspath(os.fspath(p)) == str(path):
                raise OSError(errno.EIO, 'input/output error reading %s' % p)
            return real_open(p, mode, *args, **kwargs)

        def into_the_new_image():
            if race.startswith('nothing'):
                return
            data, size = (bytes(b.data), None) if race.startswith('B') else (b'', 1024)
            state['wrote'].append(write_in_place(path, data, cut=size, tick='at the end' in race))

        recovering, looks = [], []
        real_recover, real_lstat, real_replace, real_link = AdfImage._recover, os.lstat, os.replace, os.link

        def temporary(p):
            if isinstance(p, int):
                return False
            p = os.path.abspath(os.fspath(p))
            return p.endswith('.tmp') and os.path.dirname(p) == str(folder)

        def recover(image, *args, **kwargs):
            recovering.append(1)
            try:
                return real_recover(image, *args, **kwargs)
            finally:
                recovering.pop()

        def lstat(p, *args, **kwargs):
            if recovering and temporary(p):
                looks.append(1)
                if cut == 'look':
                    raise KeyboardInterrupt()
                if len(looks) <= looks_fail:
                    raise OSError(errno.EIO, 'input/output error looking at %s' % p)
            return real_lstat(p, *args, **kwargs)

        def replace(src, dst, *args, **kwargs):
            if recovering and cut == 'take off' and os.fspath(dst).endswith('.new'):
                raise KeyboardInterrupt()
            return real_replace(src, dst, *args, **kwargs)

        def link(src, dst, *args, **kwargs):
            if recovering and cut == 'put back' and os.fspath(src).endswith('.old'):
                raise KeyboardInterrupt()
            return real_link(src, dst, *args, **kwargs)
        removes, real_remove = [], os.remove

        def remove(p, *args, **kwargs):
            if temporary(p):
                removes.append(os.fspath(p))
                if removal == 'fails':
                    raise OSError(errno.EIO, 'input/output error taking off %s' % p)
            return real_remove(p, *args, **kwargs)
        error = interrupted = None
        barrier = AfterTheReadBackFstat(path, replace_with_c, armed=lambda: bool(state['armed']))
        inside = InsideTheReadBack(path, into_the_new_image, 'look' if 'inside' in race else 'end',
                                   armed=lambda: bool(state['armed']))
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(AdfImage, '_holds_opened', holds_opened))
            if looks_fail or cut:
                stack.enter_context(mock.patch.object(AdfImage, '_recover', recover))
                stack.enter_context(mock.patch.object(adf_image.os, 'lstat', lstat))
                stack.enter_context(mock.patch.object(adf_image.os, 'replace', replace))
                stack.enter_context(mock.patch.object(adf_image.os, 'link', link))
            if race == 'the final read fails':
                stack.enter_context(mock.patch.object(adf_image, 'open', failing_open, create=True))
            if race == 'C after the final open':
                stack.enter_context(barrier)
            if race in self.READ_BACK_WRITES:
                stack.enter_context(inside)
            if removal:
                stack.enter_context(mock.patch.object(adf_image.os, 'remove', remove))
            try:
                saved = disk.save()
            except AdfError as exc:
                error, saved = exc, None
            except KeyboardInterrupt:
                interrupted, saved = True, None
        names = sorted(p.name for p in folder.iterdir())
        return dict(state, disk=disk, path=path, folder=folder, original=original, first_inode=first_inode,
                    changed=bytes(disk.data), b=bytes(b.data), c=bytes(c.data), error=error, saved=saved,
                    interrupted=interrupted, names=names, fired=barrier.fired + inside.fired, looks=len(looks),
                    removes=removes,
                    olds=[folder / n for n in names if n.endswith('.old')],
                    news=[folder / n for n in names if n.endswith('.new')],
                    temps=[folder / n for n in names if n.endswith('.tmp')])

    def test_a_replace_or_a_write_during_the_last_checks_is_refused_and_the_changed_image_kept(self):
        for race in self.RACES:
            with self.subTest(race=race):
                r = self.run_race(race)
                path, error = r['path'], r['error']
                self.assertEqual(r['seen'], [True], 'the barrier never ran with the edit under the name')
                self.assertEqual(len(r['olds']), 1, r['names'])
                old = r['olds'][0]
                self.assertEqual(old.read_bytes(), r['original'])                 # the file it was opened from
                if race == 'control':
                    self.assertIsNone(error)
                    self.assertEqual(r['saved'], path)
                    self.assertEqual(path.read_bytes(), r['changed'])
                    self.assertEqual(kept_files(r['disk']), (old,))
                    self.assertEqual(r['names'], sorted(['a.adf', old.name]))       # no temporary name left
                    self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['changed']).hexdigest())
                    continue
                if race.endswith('an interrupt'):
                    self.assertTrue(r['interrupted'])
                else:
                    self.assertIsInstance(error, adf_image.KeptFiles, 'the save said it was done')
                    error = str(error)
                    self.assertIn('is not saved', error)
                    self.assertIn('read again at the end of the save', error)
                self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['original']).hexdigest())
                if race == 'C after the final open':
                    self.assertEqual(r['fired'], 1, 'the final read-back never opened the name')
                    self.assertIn('looked at once the file was read', error)
                if race == 'the final read fails':
                    self.assertIn('could not be read again', error)
                if race in ('C replaces it', 'B in place, then C', 'C after the final open',
                            'C replaces it, then an interrupt'):
                    self.assertEqual(path.read_bytes(), r['c'])                  # C, left as it is
                    self.assertEqual(os.stat(str(path)).st_ino, r['c_inode'])
                    self.assertEqual(len(r['temps']), 1, 'the changed image lost its last name')
                    temp = r['temps'][0]
                    held = r['b'] if race.startswith('B in place') else r['changed']
                    self.assertEqual(temp.read_bytes(), held)
                    self.assertEqual(os.stat(str(temp)).st_nlink, 1)
                    if r['wrote']:
                        self.assertEqual(os.stat(str(temp)).st_ino, r['wrote'][0])
                    self.assertEqual(r['news'], [])
                    self.assertEqual(r['names'], sorted(['a.adf', old.name, temp.name]))
                    self.assertEqual(kept_files(r['disk']), (old, temp) if error else ())
                    if error:
                        self.assertIn('another file is under its name, left as it is', error)
                        self.assertIn('%s, the only name left of that file' % temp, error)
                        self.assertIn(str(old), error)
                    self.assertEqual(AdfImage.open(path).read_file('third.txt'), b'moved onto the name meanwhile')
                else:
                    self.assertEqual(path.read_bytes(), r['original'])           # the opened file, back
                    self.assertEqual(os.stat(str(path)).st_ino, r['first_inode'])
                    self.assertEqual(r['temps'], [])
                    self.assertEqual(len(r['news']), 1, r['names'])
                    new = r['news'][0]
                    self.assertEqual(new.read_bytes(), r['b'] if race == 'B in place' else r['changed'])
                    if r['wrote']:
                        self.assertEqual(os.stat(str(new)).st_ino, r['wrote'][0])
                    self.assertEqual(r['names'], sorted(['a.adf', old.name, new.name]))
                    self.assertEqual(kept_files(r['disk']), (old, new))
                    self.assertIn('the file that was moved off its name is under it again', error)
                    self.assertIn('%s (a second name of the file under its name), no independent backup' % old, error)
                    self.assertIn(str(new), error)

    def test_a_look_that_fails_in_the_recovery_never_costs_the_changed_image(self):
        """Round 9: the recovery's looks at the save's temporary name fail with an I/O error (once: the second look
        succeeds; or both), while taking files off works. A failed look proves nothing: the temporary name is kept
        and named whenever no successful look proved it a second name of the new image kept as .new. After C
        replaced the name it is the changed image's (or B's) only name; after B in place it is a second name of the
        .new file, kept as well once neither look succeeds. C stays as it is; the opened digest is unchanged."""
        for race, fails in (('C replaces it', 1), ('C replaces it', 2), ('B in place, then C', 1),
                            ('B in place, then C', 2), ('B in place', 1), ('B in place', 2)):
            with self.subTest(race=race, looks_fail=fails):
                r = self.run_race(race, looks_fail=fails)
                self.assertIsInstance(r['error'], adf_image.KeptFiles, 'the save said it was done')
                error = str(r['error'])
                self.assertIn('read again at the end of the save', error)
                self.assertEqual(r['looks'], 2, 'the recovery did not look at the temporary name twice')
                self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['original']).hexdigest())
                old = r['olds'][0]
                self.assertEqual(old.read_bytes(), r['original'])
                if race == 'B in place' and fails == 1:
                    # the second look proved it a second name of the kept .new file: taken off, nothing lost
                    new = r['news'][0]
                    self.assertEqual(r['temps'], [])
                    self.assertEqual(new.read_bytes(), r['b'])
                    self.assertEqual(kept_files(r['disk']), (old, new))
                    continue
                self.assertEqual(len(r['temps']), 1, 'the changed image lost its last name: %s' % r['names'])
                temp = r['temps'][0]
                held = r['b'] if race.startswith('B in place') else r['changed']
                self.assertEqual(temp.read_bytes(), held)
                if r['wrote']:
                    self.assertEqual(os.stat(str(temp)).st_ino, r['wrote'][0])             # the file B went into
                if fails == 2:
                    self.assertIn('%s, which could not be looked at' % temp, error)
                    self.assertIn('input/output error looking at', error)
                else:
                    self.assertIn('%s, the only name left of that file' % temp, error)
                if race == 'B in place':
                    new = r['news'][0]
                    self.assertEqual(os.stat(str(new)).st_ino, os.stat(str(temp)).st_ino)   # one file, two names
                    self.assertEqual(path_bytes(r['path']), r['original'])
                    self.assertEqual(kept_files(r['disk']), (old, new, temp))
                    self.assertEqual(r['names'], sorted(['a.adf', old.name, new.name, temp.name]))
                    continue
                self.assertEqual(path_bytes(r['path']), r['c'])                          # C, left as it is
                self.assertEqual(os.stat(str(r['path'])).st_ino, r['c_inode'])
                self.assertEqual(kept_files(r['disk']), (old, temp))
                self.assertEqual(r['names'], sorted(['a.adf', old.name, temp.name]))

    def test_an_interrupt_in_the_recovery_takes_nothing_off(self):
        """Round 9: an interrupt inside the recovery itself: at its first look at the temporary name (after C
        replaced the name), at its move of the new image off the name, or at its link that gives the file moved off
        its name back (after B was written in place). Nothing is taken off: the temporary name stays, whatever it
        holds, and every byte the folder held is still under some name in it; the image in memory counts as opened
        with the bytes it had, and no save is reported."""
        for race, cut in (('C replaces it', 'look'), ('B in place, then C', 'look'), ('B in place', 'take off'),
                          ('B in place', 'put back')):
            with self.subTest(race=race, cut=cut):
                r = self.run_race(race, cut=cut)
                self.assertTrue(r['interrupted'], r['error'])
                self.assertIsNone(r['saved'])
                self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['original']).hexdigest())
                self.assertEqual(kept_files(r['disk']), ())
                old = r['olds'][0]
                self.assertEqual(old.read_bytes(), r['original'])
                self.assertEqual(len(r['temps']), 1, 'the temporary name was taken off: %s' % r['names'])
                temp = r['temps'][0]
                if cut == 'look':
                    self.assertEqual(path_bytes(r['path']), r['c'])
                    self.assertEqual(os.stat(str(r['path'])).st_ino, r['c_inode'])
                    self.assertEqual(temp.read_bytes(), r['b'] if race.startswith('B') else r['changed'])
                    self.assertEqual(r['names'], sorted(['a.adf', old.name, temp.name]))
                elif cut == 'take off':
                    self.assertEqual(path_bytes(r['path']), r['b'])                     # still under the name
                    self.assertEqual(os.stat(str(r['path'])).st_ino, os.stat(str(temp)).st_ino)
                    self.assertEqual(r['news'], [])                                     # no empty placeholder left
                    self.assertEqual(r['names'], sorted(['a.adf', old.name, temp.name]))
                else:
                    self.assertFalse(r['path'].exists())                                # cut before the link back
                    new = r['news'][0]
                    self.assertEqual(new.read_bytes(), r['b'])
                    self.assertEqual(os.stat(str(new)).st_ino, os.stat(str(temp)).st_ino)
                    self.assertEqual(r['names'], sorted([old.name, new.name, temp.name]))

    def test_a_write_in_place_inside_the_final_read_back_is_refused(self):
        """Round 9: another program writes into the new image under the name in place, through a handle of its own
        (flushed and synced), INSIDE the save's final read-back: after its first read and immediately before its look
        at the name, or after its second read and immediately before the fstat that ends it (then 50 ms after the
        file's last change, so its times move); B whole (a valid image of the same size) or the file cut to 1024
        bytes. The identity stays; the second read, the size or the times show the change. Every one is a refusal,
        never a save reported done: the opened file goes back under the name, the written-into new image is kept as
        .new (its temporary name, proved a second name of it, is taken off), and the opened digest is unchanged. The
        control writes nothing there: the save goes through."""
        for race in self.READ_BACK_WRITES:
            with self.subTest(race=race):
                r = self.run_race(race)
                self.assertEqual(r['fired'], 1, 'the other program never ran inside the final read-back')
                old = r['olds'][0]
                self.assertEqual(old.read_bytes(), r['original'])
                if race.startswith('nothing'):
                    self.assertIsNone(r['error'])
                    self.assertEqual(r['saved'], r['path'])
                    self.assertEqual(path_bytes(r['path']), r['changed'])
                    self.assertEqual(kept_files(r['disk']), (old,))
                    self.assertEqual(r['names'], sorted(['a.adf', old.name]))
                    self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['changed']).hexdigest())
                    continue
                self.assertIsInstance(r['error'], adf_image.KeptFiles, 'the save said it was done')
                error = str(r['error'])
                self.assertIn('read again at the end of the save', error)
                self.assertIn('changed while it was read back', error)
                self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['original']).hexdigest())
                self.assertEqual(path_bytes(r['path']), r['original'])                 # the opened file, back
                self.assertEqual(os.stat(str(r['path'])).st_ino, r['first_inode'])
                self.assertEqual(len(r['news']), 1, r['names'])
                new = r['news'][0]
                self.assertEqual(new.read_bytes(), r['b'] if race.startswith('B') else r['changed'][:1024])
                self.assertEqual(os.stat(str(new)).st_ino, r['wrote'][0])
                self.assertEqual(r['temps'], [])
                self.assertEqual(kept_files(r['disk']), (old, new))
                self.assertEqual(r['names'], sorted(['a.adf', old.name, new.name]))


    def test_a_temporary_name_that_cannot_be_looked_at_after_a_save_is_kept_and_named(self):
        """Round 9: the save's final check passes, then the looks at its temporary name fail with an I/O error (once:
        the second look shows the saved file and the name is taken off; or both: it is kept, reported among the files
        kept and on its own line by `mkdir --write`, holding the saved image as a second name of it)."""
        real_lstat, real_read_back = os.lstat, adf_image.read_back
        for fails in (1, 2):
            for how in ('save', 'mkdir --write'):
                with self.subTest(looks_fail=fails, how=how), tempfile.TemporaryDirectory() as tmp:
                    folder = Path(tmp) / 'image'
                    folder.mkdir()
                    path = folder / 'a.adf'
                    AdfImage.create('A', when=WHEN).save(path)
                    checked, looks = [], []

                    def read_back(host, made):
                        result = real_read_back(host, made)
                        if os.path.abspath(os.fspath(host)) == str(path) and not result[1]:
                            checked.append(1)
                        return result

                    def lstat(p, *args, **kwargs):
                        if (checked and not isinstance(p, int) and os.fspath(p).endswith('.tmp')
                                and os.path.dirname(os.path.abspath(os.fspath(p))) == str(folder)):
                            looks.append(1)
                            if len(looks) <= fails:
                                raise OSError(errno.EIO, 'input/output error looking at %s' % p)
                        return real_lstat(p, *args, **kwargs)
                    with mock.patch.object(adf_image, 'read_back', read_back), \
                            mock.patch.object(adf_image.os, 'lstat', lstat):
                        if how == 'save':
                            disk = AdfImage.open(path, writable=True)
                            disk.mkdir('more')
                            self.assertEqual(disk.save(), path)
                            kept = kept_files(disk)
                        else:
                            code, text = run_cli('mkdir', path, 'more', '--write')
                            self.assertEqual(code, 0, text)
                    self.assertEqual(len(looks), 2)
                    names = sorted(p.name for p in folder.iterdir())
                    olds = [folder / n for n in names if n.endswith('.old')]
                    temps = [folder / n for n in names if n.endswith('.tmp')]
                    self.assertEqual(len(olds), 1, names)
                    self.assertIn('more', [e.name for e in AdfImage.open(path).listdir('')])
                    if fails == 1:
                        self.assertEqual(temps, [], 'a temporary name shown to be a second name was left')
                        if how == 'save':
                            self.assertEqual(kept, (olds[0],))
                        continue
                    self.assertEqual(len(temps), 1, names)
                    temp = temps[0]
                    self.assertEqual(os.stat(str(temp)).st_ino, os.stat(str(path)).st_ino)
                    self.assertEqual(temp.read_bytes(), path.read_bytes())
                    if how == 'save':
                        self.assertEqual(kept, (olds[0], temp))
                        self.assertEqual(disk._opened_sha, hashlib.sha256(path.read_bytes()).hexdigest())
                    else:
                        self.assertIn('the image it replaced is kept as %s' % olds[0], text)
                        self.assertIn('adf_image: kept, never taken off: %s (check it, then take it off by hand)'
                                      % temp, text)


    def test_a_name_replaced_right_after_the_final_check_leaves_the_temporary_name(self):
        """Round 9: the final check passes, and right after it, before the save looks at its temporary name again,
        another program replaces the image's name with its own valid image C. That is after the last observation, so
        the save is reported done, but the temporary name is by then the saved image's only name: it is kept,
        returned among the files kept and printed on its own line by `mkdir --write`, never taken off; C stays under
        the name as it is."""
        real_read_back = adf_image.read_back
        for how in ('save', 'mkdir --write'):
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / 'image'
                folder.mkdir()
                path = folder / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                c = AdfImage.create('C', when=WHEN)
                c.add_file('theirs.txt', b'saved over it meanwhile', when=WHEN)
                c_src = Path(tmp) / 'c.src'
                c_src.write_bytes(bytes(c.data))
                c_inode, fired = os.stat(str(c_src)).st_ino, []

                def read_back(host, made):
                    result = real_read_back(host, made)
                    if os.path.abspath(os.fspath(host)) == str(path) and not result[1] and not fired:
                        fired.append(1)
                        os.replace(str(c_src), str(path))               # right after the final check
                    return result
                with mock.patch.object(adf_image, 'read_back', read_back):
                    if how == 'save':
                        disk = AdfImage.open(path, writable=True)
                        disk.mkdir('more')
                        self.assertEqual(disk.save(), path)
                        changed, kept = bytes(disk.data), kept_files(disk)
                    else:
                        code, text = run_cli('mkdir', path, 'more', '--write')
                        self.assertEqual(code, 0, text)
                self.assertEqual(fired, [1])
                self.assertEqual(path.read_bytes(), bytes(c.data))                    # C, left as it is
                self.assertEqual(os.stat(str(path)).st_ino, c_inode)
                names = sorted(p.name for p in folder.iterdir())
                olds = [folder / n for n in names if n.endswith('.old')]
                temps = [folder / n for n in names if n.endswith('.tmp')]
                self.assertEqual((len(olds), len(temps)), (1, 1), 'the saved image lost its last name: %s' % names)
                temp = temps[0]
                self.assertIn('more', [e.name for e in AdfImage.open(temp).listdir('')])
                if how == 'save':
                    self.assertEqual(temp.read_bytes(), changed)
                    self.assertEqual(kept, (olds[0], temp))
                else:
                    self.assertIn('adf_image: kept, never taken off: %s (check it, then take it off by hand)'
                                  % temp, text)


def path_bytes(path):
    return Path(path).read_bytes()


@held_route
class OneRemoval(unittest.TestCase):
    """Round 10: a save takes its temporary name off with ONE removal, never a second, and a removal that fails keeps
    the name and names it. A second removal, after one that went through, would take off whatever another program put
    under the name meanwhile; and after one that failed, the last name of the saved image when another program had
    replaced the image's name. Each test checks the image's folder and the folder around it, the bytes of every file
    in them, and the removals made of the temporary name."""

    def setup(self, tmp, c=False):
        top = Path(tmp)
        folder = top / 'image'
        folder.mkdir()
        path = folder / 'a.adf'
        AdfImage.create('A', when=WHEN).save(path)
        original = path.read_bytes()
        other = None
        if c:
            image = AdfImage.create('C', when=WHEN)
            image.add_file('theirs.txt', b'saved over it meanwhile', when=WHEN)
            other = top / 'c.src'
            other.write_bytes(bytes(image.data))
        return top, folder, path, original, other

    @staticmethod
    def temporary(folder, p):
        if isinstance(p, int):
            return False
        p = os.path.abspath(os.fspath(p))
        return p.endswith('.tmp') and os.path.dirname(p) == str(folder)

    def save_through(self, how, path):
        """The change (a folder 'more') saved over PATH: by save, or by `mkdir --write`. Returns (the image's
        bytes as changed, the files it kept, the command's output)."""
        if how == 'save':
            disk = AdfImage.open(path, writable=True)
            disk.mkdir('more')
            self.assertEqual(disk.save(), path)
            self.assertEqual(disk._opened_sha, hashlib.sha256(bytes(disk.data)).hexdigest())
            return bytes(disk.data), kept_files(disk), ''
        code, text = run_cli('mkdir', path, 'more', '--write')
        self.assertEqual(code, 0, text)
        return None, None, text

    def test_a_file_put_under_the_temporary_name_after_its_removal_stays(self):
        """Right after the save's removal of its temporary name went through, another program puts an unrelated file
        under that name: it stays, with its bytes; the temporary name was taken off once."""
        real_remove = os.remove
        for how in ('save', 'mkdir --write'):
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                top, folder, path, original, _ = self.setup(tmp)
                removes = []

                def remove(p, *args, **kwargs):
                    result = real_remove(p, *args, **kwargs)
                    if self.temporary(folder, p):
                        removes.append(os.fspath(p))
                        if len(removes) == 1:
                            Path(p).write_bytes(b'an unrelated file of another program')
                    return result
                with mock.patch.object(adf_image.os, 'remove', remove):
                    changed, kept, text = self.save_through(how, path)
                self.assertEqual(len(removes), 1, 'the temporary name was taken off %d times' % len(removes))
                theirs = Path(removes[0])
                self.assertTrue(theirs.exists(), 'the other program\'s file was taken off')
                self.assertEqual(theirs.read_bytes(), b'an unrelated file of another program')
                names = sorted(p.name for p in folder.iterdir())
                olds = [folder / n for n in names if n.endswith('.old')]
                self.assertEqual(names, sorted(['a.adf', olds[0].name, theirs.name]))
                self.assertEqual(olds[0].read_bytes(), original)
                self.assertIn('more', [e.name for e in AdfImage.open(path).listdir('')])
                self.assertEqual(sorted(p.name for p in top.iterdir()), ['image'])
                if how == 'save':
                    self.assertEqual(path.read_bytes(), changed)
                    self.assertEqual(kept, (olds[0],))

    def test_a_removal_that_fails_keeps_the_temporary_name_and_names_it(self):
        """The save's removal of its temporary name fails with an I/O error and takes nothing off: once while another
        program replaces the image's name with its own valid image C (the temporary name is then the saved image's
        only name), and on every try with the name left as the save made it. The save is reported done (it is after
        its final check), the temporary name is tried once, kept with the saved image and named among the files kept
        and on its own line of the command's output."""
        real_remove = os.remove
        for case in ('C, then the removal fails', 'every removal fails'):
            for how in ('save', 'mkdir --write'):
                with self.subTest(case=case, how=how), tempfile.TemporaryDirectory() as tmp:
                    top, folder, path, original, c_src = self.setup(tmp, c=case.startswith('C'))
                    c_bytes = c_src.read_bytes() if c_src else None
                    c_inode = os.stat(str(c_src)).st_ino if c_src else None
                    removes = []

                    def remove(p, *args, **kwargs):
                        if self.temporary(folder, p):
                            removes.append(os.fspath(p))
                            if c_src is not None and len(removes) == 1:
                                os.replace(str(c_src), str(path))         # the image's name replaced meanwhile
                            if c_src is None or len(removes) == 1:
                                raise OSError(errno.EIO, 'input/output error taking off %s' % p)
                        return real_remove(p, *args, **kwargs)
                    with mock.patch.object(adf_image.os, 'remove', remove):
                        changed, kept, text = self.save_through(how, path)
                    self.assertEqual(len(removes), 1, 'the temporary name was tried %d times' % len(removes))
                    temp = Path(removes[0])
                    self.assertTrue(temp.exists(), 'the saved image lost its last name')
                    self.assertIn('more', [e.name for e in AdfImage.open(temp).listdir('')])
                    names = sorted(p.name for p in folder.iterdir())
                    olds = [folder / n for n in names if n.endswith('.old')]
                    self.assertEqual(names, sorted(['a.adf', olds[0].name, temp.name]))
                    self.assertEqual(olds[0].read_bytes(), original)
                    self.assertEqual(sorted(p.name for p in top.iterdir()), ['image'])
                    if c_src is not None:
                        self.assertEqual(path.read_bytes(), c_bytes)               # C, left as it is
                        self.assertEqual(os.stat(str(path)).st_ino, c_inode)
                    else:
                        self.assertEqual(os.stat(str(path)).st_ino, os.stat(str(temp)).st_ino)
                    if how == 'save':
                        self.assertEqual(temp.read_bytes(), changed)
                        self.assertEqual(kept, (olds[0], temp))
                    else:
                        self.assertIn('adf_image: kept, never taken off: %s (check it, then take it off by hand)'
                                      % temp, text)

    def test_a_refusal_takes_the_temporary_name_off_once_and_keeps_it_when_that_fails(self):
        """B written into the new image in place during the save: the refusal keeps the new image as .new, whose
        second name the temporary one is. It is taken off with one removal; when that removal fails it is kept and
        named in the refusal; the opened file is back under the name and the opened digest unchanged."""
        for removal in ('counted', 'fails'):
            with self.subTest(removal=removal):
                race = FinalCheck('test_a_replace_or_a_write_during_the_last_checks_is_refused_and_the_changed_image_kept')
                r = race.run_race('B in place', removal=removal)
                self.assertIsInstance(r['error'], adf_image.KeptFiles, 'the save said it was done')
                error = str(r['error'])
                self.assertEqual(len(r['removes']), 1, 'the temporary name was tried %d times' % len(r['removes']))
                self.assertEqual(r['disk']._opened_sha, hashlib.sha256(r['original']).hexdigest())
                old, new = r['olds'][0], r['news'][0]
                self.assertEqual(old.read_bytes(), r['original'])
                self.assertEqual(path_bytes(r['path']), r['original'])
                self.assertEqual(os.stat(str(r['path'])).st_ino, r['first_inode'])
                self.assertEqual(new.read_bytes(), r['b'])
                if removal == 'counted':
                    self.assertEqual(r['temps'], [])
                    self.assertEqual(kept_files(r['disk']), (old, new))
                    self.assertEqual(r['names'], sorted(['a.adf', old.name, new.name]))
                    continue
                temp = r['temps'][0]
                self.assertEqual(str(temp), r['removes'][0])
                self.assertEqual(os.stat(str(temp)).st_ino, os.stat(str(new)).st_ino)
                self.assertIn('%s, a second name of the changed image kept beside it, could not be taken off' % temp,
                              error)
                self.assertEqual(kept_files(r['disk']), (old, new, temp))
                self.assertEqual(r['names'], sorted(['a.adf', old.name, new.name, temp.name]))

    def test_a_file_put_under_the_temporary_name_after_a_move_onto_a_new_name_stays(self):
        """A save to a name that is not the image's own moves its temporary file onto that name; right after the
        move another program puts an unrelated file under the temporary name: it stays, and nothing removes it."""
        real_replace, real_remove = os.replace, os.remove
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'image'
            folder.mkdir()
            path = folder / 'a.adf'
            moved, removes = [], []

            def replace(src, dst, *args, **kwargs):
                result = real_replace(src, dst, *args, **kwargs)
                if self.temporary(folder, src) and not moved:
                    moved.append(os.fspath(src))
                    Path(src).write_bytes(b'an unrelated file of another program')
                return result

            def remove(p, *args, **kwargs):
                if self.temporary(folder, p):
                    removes.append(os.fspath(p))
                return real_remove(p, *args, **kwargs)
            disk = AdfImage.create('A', when=WHEN)
            with mock.patch.object(adf_image.os, 'replace', replace), \
                    mock.patch.object(adf_image.os, 'remove', remove):
                self.assertEqual(disk.save(path), path)
            self.assertEqual(len(moved), 1)
            self.assertEqual(removes, [])
            theirs = Path(moved[0])
            self.assertEqual(theirs.read_bytes(), b'an unrelated file of another program')
            self.assertEqual(path.read_bytes(), bytes(disk.data))
            self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(['a.adf', theirs.name]))
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['image'])


class HostOutput(unittest.TestCase):
    """Nothing of a pull or an extract lands outside its folder, goes through a link, or takes the receipt's name."""

    def crafted(self, tmp, names):
        """An image whose entries carry the raw NAMES {path made: raw name}, with ok.txt beside them."""
        disk = AdfImage.create('Odd', 'ofs', when=WHEN)
        disk.add_file('ok.txt', b'fine', when=WHEN)
        for made in names:
            disk.add_file(made, b'from the disk: ' + made.encode(), when=WHEN)
        for made, raw in names.items():
            rename_raw(disk, made, raw)
        path = Path(tmp) / ('odd%d.adf' % len(list(Path(tmp).glob('odd*.adf'))))
        path.write_bytes(bytes(disk.data))
        return path

    def test_unsafe_disk_names_stay_inside_the_folder(self):
        names = {'dotdot': b'..', 'a/x': b'../../escape', 'con.txt': b'CON', 'b/y': b'back\\slash'}
        for force in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                image = self.crafted(tmp, names)
                (Path(tmp) / 'outside.txt').write_bytes(b'kept')
                out = Path(tmp) / 'out'
                if force:
                    out.mkdir()
                    (out / 'earlier.txt').write_bytes(b'earlier')
                before = listing(tmp)
                receipt = adf_image.pull(image, out, force=force)
                self.assertFalse(receipt['ok'])
                self.assertEqual(sorted(u['path'] for u in receipt['unread']),
                                 sorted(['..', 'a/../../escape', 'b/back\\slash', 'CON']), force)
                self.assertEqual([f['path'] for f in receipt['files']], ['ok.txt'])
                self.assertEqual((out / 'ok.txt').read_bytes(), b'fine')
                self.assertEqual((Path(tmp) / 'outside.txt').read_bytes(), b'kept')
                self.assertFalse((Path(tmp).parent / 'escape').exists())
                after = [p for p in listing(tmp) if not p.startswith('out')]
                self.assertEqual(after, [p for p in before if not p.startswith('out')], force)
                for name in os.listdir(out):
                    self.assertIn(name, ('ok.txt', 'a', 'b', 'PULL.json', 'earlier.txt'), force)

    def test_extract_refuses_before_making_anything(self):
        for force in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                image = self.crafted(tmp, {'a/x': b'../../escape'})
                out = Path(tmp) / 'out'
                with self.assertRaisesRegex(AdfError, 'nothing extracted'):
                    AdfImage.open(image).extract(out, force=force)
                self.assertFalse(out.exists(), force)
                self.assertFalse((Path(tmp).parent / 'escape').exists(), force)
                code, text = run_cli('extract', image, out, *(['--force'] if force else []))
                self.assertEqual(code, 1, text)
                self.assertFalse((Path(tmp).parent / 'escape').exists(), force)

    def test_a_link_on_the_host_is_never_written_through(self):
        with tempfile.TemporaryDirectory() as tmp:
            disk = AdfImage.create('Links', 'ofs', when=WHEN)
            disk.add_file('logs/run1.log', b'log', when=WHEN)
            disk.add_file('top.txt', b'top', when=WHEN)
            image = Path(tmp) / 'l.adf'
            disk.save(image)
            elsewhere = Path(tmp) / 'elsewhere'
            elsewhere.mkdir()
            (elsewhere / 'mine.txt').write_bytes(b'mine')
            out = Path(tmp) / 'out'
            out.mkdir()
            os.symlink(str(elsewhere), str(out / 'logs'))
            os.symlink(str(elsewhere / 'mine.txt'), str(out / 'top.txt'))
            receipt = adf_image.pull(image, out, force=True)
            self.assertFalse(receipt['ok'])
            self.assertEqual(sorted(u['path'] for u in receipt['unread']), ['logs', 'logs/run1.log', 'top.txt'])
            self.assertEqual(listing(elsewhere), ['mine.txt'])
            self.assertEqual((elsewhere / 'mine.txt').read_bytes(), b'mine')
            with self.assertRaisesRegex(AdfError, 'nothing extracted'):
                AdfImage.open(image).extract(out, force=True)
            self.assertEqual((elsewhere / 'mine.txt').read_bytes(), b'mine')

    def test_the_receipt_name_is_taken_as_a_host_that_ignores_case_compares_it(self):
        for raw, kind in ((b'pull.json', 'file'), (b'PULL.json', 'file'), (b'Pull.JSON', 'dir')):
            with tempfile.TemporaryDirectory() as tmp:
                disk = AdfImage.create('Rcpt', 'ffs', when=WHEN)
                disk.add_file('ok.txt', b'fine', when=WHEN)
                if kind == 'file':
                    disk.add_file('stand-in', b'{"ok": true}', when=WHEN)
                    rename_raw(disk, 'stand-in', raw)
                else:
                    disk.add_file('stand-in/inner.txt', b'inner', when=WHEN)
                    rename_raw(disk, 'stand-in', raw)
                image = Path(tmp) / 'r.adf'
                image.write_bytes(bytes(disk.data))
                out = Path(tmp) / 'out'
                receipt = adf_image.pull(image, out)
                self.assertFalse(receipt['ok'], raw)
                unread = sorted(u['path'] for u in receipt['unread'])
                self.assertEqual(unread, [raw.decode()] if kind == 'file' else [raw.decode(), raw.decode() + '/inner.txt'])
                self.assertEqual(sorted(os.listdir(out)), ['PULL.json', 'ok.txt'], raw)
                written = json.loads((out / 'PULL.json').read_text(encoding='utf-8'))
                self.assertEqual(written['format'], 'AWPULL1')
                self.assertFalse(written['ok'])

    def test_the_writer_refuses_names_a_host_reads_as_a_path(self):
        disk = AdfImage.create('In', when=WHEN)
        for bad in ('..', '.', 'a/../b', 'x\\..'):
            with self.assertRaises(AdfError, msg=bad):
                disk.add_file(bad, b'1')
        for bad in ('..', 'up/..'):
            with self.assertRaises(AdfError, msg=bad):
                disk.mkdir(bad)
        with self.assertRaises(AdfError):
            adf_image.name_bytes(b'back\\slash')
        self.assertEqual([e.path for e in disk.walk()], [])


class PartialPull(unittest.TestCase):
    """A pull that cannot write every entry is partial: ok False, each entry not written listed with its reason, exit
    1; the image itself, the target of a linked folder and the files already written stay as they were. A strict
    extract of the same disk refuses before it makes anything. Whether a name is valid on the Amiga (check) is kept
    apart from whether the host can take it (pull and extract say so)."""

    def case(self, tmp, kind):
        """(image, out, {host file: bytes it keeps}, the folder whose listing stays, the paths not written, the reason)"""
        disk = AdfImage.create('Part', 'ofs', when=WHEN)
        disk.add_file('ok.txt', b'fine', when=WHEN)
        out = Path(tmp) / 'out'
        if kind == 'the image itself':
            disk.add_file('session.adf', b'a file of the disk', when=WHEN)
            out.mkdir()
            image = out / 'session.adf'
            disk.save(image)
            return image, out, {image: image.read_bytes()}, None, ['session.adf'], 'image being read'
        if kind == 'a linked folder':
            disk.add_file('logs/run1.log', b'from the disk', when=WHEN)
            image = Path(tmp) / 'l.adf'
            disk.save(image)
            elsewhere = Path(tmp) / 'elsewhere'
            elsewhere.mkdir()
            (elsewhere / 'mine.txt').write_bytes(b'mine')
            out.mkdir()
            os.symlink(str(elsewhere), str(out / 'logs'))
            return image, out, {elsewhere / 'mine.txt': b'mine'}, elsewhere, ['logs', 'logs/run1.log'], 'link|inside a folder'
        # two names AmigaDOS keeps apart without its international rules, one name where the host ignores case
        disk.add_file('\xe4.txt', b'the first', when=WHEN)
        disk.add_file('\xc4.txt', b'the second', when=WHEN)
        self.assertEqual(disk.check(), [])
        image = Path(tmp) / 'c.adf'
        disk.save(image)
        return image, out, {}, None, None, 'ignores case'

    def test_a_partial_pull_keeps_the_image_the_link_target_and_the_first_file(self):
        for kind in ('the image itself', 'a linked folder', 'a case alias'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                image, out, kept, folder, unread, why = self.case(tmp, kind)
                before = listing(folder) if folder else None
                receipt = adf_image.pull(image, out, force=True)
                self.assertFalse(receipt['ok'])
                self.assertEqual(receipt['problems'], [])                       # the disk itself is clean
                names = [u['path'] for u in receipt['unread']]
                written = {f['path']: f['sha256'] for f in receipt['files']}
                if unread is None:                                               # the alias: one of the two is written
                    self.assertEqual(len(names), 1, names)
                    first = [n for n in ('\xe4.txt', '\xc4.txt') if n not in names]
                    self.assertEqual(len(first), 1)
                    data = AdfImage.open(image).read_file(first[0])
                    kept = {out / first[0]: data}
                    self.assertEqual(written[first[0]], hashlib.sha256(data).hexdigest())
                else:
                    self.assertEqual(sorted(names), unread)
                for u in receipt['unread']:
                    self.assertRegex(u['why'], why)
                for host, data in kept.items():
                    self.assertEqual(host.read_bytes(), data, host)
                if folder:
                    self.assertEqual(listing(folder), before)
                self.assertEqual((out / 'ok.txt').read_bytes(), b'fine')
                self.assertFalse(json.loads((out / 'PULL.json').read_text(encoding='utf-8'))['ok'])
                code, text = run_cli('pull', image, out, '--force')
                self.assertEqual(code, 1, text)
                self.assertIn('UNREAD', text)
                for host, data in kept.items():
                    self.assertEqual(host.read_bytes(), data, host)
                if folder:
                    self.assertEqual(listing(folder), before)

    def test_a_strict_extract_of_the_same_disks_makes_nothing(self):
        for kind in ('the image itself', 'a linked folder', 'a case alias'):
            for into in ('the pull\'s folder', 'a new folder'):
                with self.subTest(kind=kind, into=into), tempfile.TemporaryDirectory() as tmp:
                    image, out, kept, folder, _unread, why = self.case(tmp, kind)
                    if into == 'a new folder':
                        if kind == 'the image itself':
                            continue                                            # it lands on the image only in its folder
                        if kind == 'a linked folder':
                            continue                                            # the link is in the pull's folder
                        out = Path(tmp) / 'fresh'
                    made = listing(tmp)
                    for force in (False, True):
                        with self.assertRaisesRegex(AdfError, 'nothing extracted.*(%s)' % why):
                            AdfImage.open(image).extract(out, force=force)
                        self.assertEqual(listing(tmp), made, force)              # nothing made, nothing changed
                        code, text = run_cli('extract', image, out, *(['--force'] if force else []))
                        self.assertEqual(code, 1, text)
                        self.assertEqual(listing(tmp), made, force)
                    for host, data in kept.items():
                        self.assertEqual(host.read_bytes(), data, host)

    def test_amiga_names_a_host_cannot_take_are_said_as_such(self):
        for raw in (b'..', b'back\\slash'):
            # the folder above the work folder is this test's own: the shared temporary folder holds other tests'
            # folders, which come and go while modules run side by side
            with self.subTest(name=raw), tempfile.TemporaryDirectory() as top:
                tmp = os.path.join(top, 'work')
                os.mkdir(tmp)
                disk = AdfImage.create('Names', 'ofs', when=WHEN)
                disk.add_file('ok.txt', b'fine', when=WHEN)
                disk.add_file('stand-in', b'from the disk', when=WHEN)
                rename_raw(disk, 'stand-in', raw)                   # its hash bucket moved to match the new name
                image = Path(tmp) / 'n.adf'
                image.write_bytes(bytes(disk.data))
                again = AdfImage.open(image)
                self.assertEqual(again.check(), [])                 # a valid AmigaDOS name, hash and chain
                self.assertIn(raw.decode('latin-1'), [e.path for e in again.walk()])
                (Path(tmp) / 'outside.txt').write_bytes(b'kept')
                above = sorted(os.listdir(top))
                out = Path(tmp) / 'out'
                receipt = adf_image.pull(image, out)
                self.assertFalse(receipt['ok'])
                self.assertEqual(receipt['problems'], [])
                self.assertEqual([u['path'] for u in receipt['unread']], [raw.decode('latin-1')])
                self.assertIn('not a safe host name', receipt['unread'][0]['why'])
                self.assertEqual(sorted(os.listdir(out)), ['PULL.json', 'ok.txt'])
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['n.adf', 'out', 'outside.txt'])
                self.assertEqual((Path(tmp) / 'outside.txt').read_bytes(), b'kept')
                self.assertEqual(above, ['work'])
                self.assertEqual(sorted(os.listdir(top)), above)                 # nothing above the folder
                fresh = Path(tmp) / 'fresh'
                with self.assertRaisesRegex(AdfError, 'nothing extracted.*not a safe host name'):
                    again.extract(fresh)
                self.assertFalse(fresh.exists())
                code, text = run_cli('extract', image, fresh)
                self.assertEqual(code, 1, text)
                self.assertIn('not a safe host name', text)
                self.assertFalse(fresh.exists())

    def test_root_word_minus_4_is_kept_when_amigados_allows_it(self):
        made = AdfImage.create('Root', 'ffs', when=WHEN)
        dos = struct.unpack('>I', bytes(made.data[:4]))[0]
        at = 880 * 512 + 124 * 4
        for value, allowed in ((0, True), (dos, True), (0x1234, False)):
            with self.subTest(value=hex(value)):
                raw = bytearray(made.data)
                struct.pack_into('>I', raw, at, value)
                seal(raw, 880)
                problems = AdfImage(bytes(raw), False).check()
                if not allowed:
                    self.assertTrue(any('root word -4' in p for p in problems), problems)
                    with self.assertRaisesRegex(AdfError, 'not consistent'):
                        AdfImage(bytes(raw), True)
                    continue
                self.assertEqual(problems, [])
                disk = AdfImage(bytes(raw), True)
                disk.add_file('new.txt', b'1', when=WHEN + 60)               # the root's dates change
                self.assertEqual(struct.unpack_from('>I', bytes(disk.data), at)[0], value)
                self.assertEqual(disk.check(), [])


class ForcedWrites(unittest.TestCase):
    """--force never costs a byte of the image being read or of a file that shares its bytes with another name: the
    source and the receipt are reserved, hard links and links refused before anything is written, and a forced
    replacement is a new file moved into place."""

    def image(self, path, files):
        disk = AdfImage.create('Force', 'ofs', when=WHEN)
        for name, data in files.items():
            disk.add_file(name, data, when=WHEN)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        disk.save(path)
        return Path(path)

    def test_the_image_being_read_is_never_written_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'out'
            source = self.image(out / 'session.adf', {'session.adf': b'a file of the disk', 'ok.txt': b'fine'})
            before = source.read_bytes()
            receipt = adf_image.pull(source, out, force=True)
            self.assertEqual(source.read_bytes(), before)
            self.assertFalse(receipt['ok'])
            self.assertEqual([u['path'] for u in receipt['unread']], ['session.adf'])
            self.assertIn('image being read', receipt['unread'][0]['why'])
            self.assertEqual((out / 'ok.txt').read_bytes(), b'fine')
            self.assertEqual(run_cli('pull', source, out, '--force')[0], 1)
            self.assertEqual(source.read_bytes(), before)
            with self.assertRaisesRegex(AdfError, 'nothing extracted.*image being read'):
                AdfImage.open(source).extract(out, force=True)
            code, text = run_cli('extract', source, out, '--force')
            self.assertEqual(code, 1, text)
            self.assertEqual(source.read_bytes(), before)

    def test_the_receipt_never_lands_on_the_image(self):
        for name in ('PULL.json', 'pull.json'):
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / 'out'
                source = self.image(out / name, {'ok.txt': b'fine'})
                before, made = source.read_bytes(), listing(tmp)
                with self.assertRaisesRegex(AdfError, 'nothing pulled.*image being read'):
                    adf_image.pull(source, out, force=True)
                code, text = run_cli('pull', source, out, '--force')
                self.assertEqual(code, 1, text)
                self.assertEqual(source.read_bytes(), before, name)
                self.assertEqual(listing(tmp), made, name)

    def test_a_hard_linked_file_is_never_written_through(self):
        with tempfile.TemporaryDirectory() as tmp:
            sentinel = Path(tmp) / 'sentinel.txt'
            sentinel.write_bytes(b'sentinel')
            image = self.image(Path(tmp) / 'h.adf', {'notes.txt': b'from the disk', 'ok.txt': b'fine'})
            out = Path(tmp) / 'out'
            out.mkdir()
            os.link(str(sentinel), str(out / 'notes.txt'))
            receipt = adf_image.pull(image, out, force=True)
            self.assertFalse(receipt['ok'])
            self.assertEqual([u['path'] for u in receipt['unread']], ['notes.txt'])
            self.assertIn('hard link', receipt['unread'][0]['why'])
            self.assertEqual(sentinel.read_bytes(), b'sentinel')
            with self.assertRaisesRegex(AdfError, 'nothing extracted.*hard link'):
                AdfImage.open(image).extract(out, force=True)
            self.assertEqual(run_cli('extract', image, out, '--force')[0], 1)
            self.assertEqual(sentinel.read_bytes(), b'sentinel')
            # the receipt itself a second name of the sentinel: nothing pulled at all
            out2 = Path(tmp) / 'out2'
            out2.mkdir()
            os.link(str(sentinel), str(out2 / 'PULL.json'))
            with self.assertRaisesRegex(AdfError, 'nothing pulled.*hard link'):
                adf_image.pull(image, out2, force=True)
            self.assertEqual(run_cli('pull', image, out2, '--force')[0], 1)
            self.assertEqual(sentinel.read_bytes(), b'sentinel')
            self.assertEqual(sorted(os.listdir(out2)), ['PULL.json'])

    def test_extract_into_a_link_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = self.image(Path(tmp) / 'x.adf', {'ok.txt': b'fine', 'logs/run1.log': b'log'})
            elsewhere = Path(tmp) / 'elsewhere'
            elsewhere.mkdir()
            out = Path(tmp) / 'out'
            os.symlink(str(elsewhere), str(out))
            for force in (False, True):
                with self.assertRaisesRegex(AdfError, 'link or not a folder: nothing extracted'):
                    AdfImage.open(image).extract(out, force=force)
                self.assertEqual(run_cli('extract', image, out, *(['--force'] if force else []))[0], 1)
                self.assertEqual(listing(elsewhere), [], force)

    def test_a_forced_replacement_is_a_new_file_moved_into_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = self.image(Path(tmp) / 'r.adf', {'a.txt': b'new bytes'})
            for how in ('pull', 'extract'):
                out = Path(tmp) / ('out-' + how)
                out.mkdir()
                (out / 'a.txt').write_bytes(b'old')
                with open(str(out / 'a.txt'), 'rb') as held:      # a reader of the old file keeps its bytes
                    if how == 'pull':
                        self.assertTrue(adf_image.pull(image, out, force=True)['ok'])
                    else:
                        AdfImage.open(image).extract(out, force=True)
                    self.assertEqual(held.read(), b'old', how)
                self.assertEqual((out / 'a.txt').read_bytes(), b'new bytes', how)
                self.assertFalse([n for n in os.listdir(out) if n.endswith('.part')], how)

    @held_route
    def test_the_session_copy_never_writes_through_a_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = self.image(Path(tmp) / 'scripts.adf', {'ok.txt': b'fine'})
            sentinel = Path(tmp) / 'sentinel.txt'
            sentinel.write_bytes(b'sentinel')
            for kind in ('hard link', 'link'):
                run = Path(tmp) / ('run-' + kind.replace(' ', '-'))
                run.mkdir()
                (os.link if kind == 'hard link' else os.symlink)(str(sentinel), str(run / 'scripts.adf'))
                with self.assertRaisesRegex(AdfError, 'no session copy made.*' + kind):
                    adf_image.session_copy(image, run, force=True)
                self.assertEqual(sentinel.read_bytes(), b'sentinel', kind)
            with self.assertRaisesRegex(AdfError, 'image being read'):
                adf_image.session_copy(image, Path(tmp), force=True)
            self.assertEqual(AdfImage.open(image).check(), [])


NO_HARD_LINKS = PermissionError(errno.EPERM, 'Operation not permitted')     # os.link where FAT makes no links


class WriteWatch(object):
    """A file handle stand-in for the final copy's write (os.fdopen patched by on_final): the bytes go through to the
    real handle and AT_WRITE(handle, data) is called first; CUT (an exception) ends the write after half the bytes,
    BEFORE_CUT() is called right before it is raised. INODE is the inode of the file it writes."""

    def __init__(self, handle, at_write=None, cut=None, before_cut=None):
        self.handle, self.at_write, self.cut, self.part = handle, at_write, cut, None
        self.before_cut, self.inode = before_cut, os.fstat(handle.fileno()).st_ino

    def write(self, data):
        if self.at_write:
            self.at_write(self.handle, data)
        if self.cut is None:
            return self.handle.write(data)
        self.handle.write(data[:len(data) // 2])
        self.handle.flush()
        self.part = os.fstat(self.handle.fileno()).st_size      # a real part file is on the disk now
        if self.before_cut:
            self.before_cut()
        raise self.cut

    def __getattr__(self, name):
        return getattr(self.handle, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.handle.close()
        return False


def on_final(dest, watches, **kwargs):
    """os.fdopen as it is, except for the handle of the file DEST itself (not a temporary file beside it): that one is
    wrapped in a WriteWatch(KWARGS), appended to WATCHES."""
    real = os.fdopen

    def fdopen(fd, *args, **kw):
        handle = real(fd, *args, **kw)
        if os.path.lexists(str(dest)) and os.path.samestat(os.fstat(fd), os.lstat(str(dest))):
            watches.append(WriteWatch(handle, **kwargs))
            return watches[-1]
        return handle
    return mock.patch.object(adf_image.os, 'fdopen', side_effect=fdopen)


class WholeCopy(unittest.TestCase):
    """A session copy without --force is published whole or not at all: only the errors that say the file system
    makes no hard links fall back to writing under the name, and that fallback drops its temporary file first; any
    other link error is passed on, leaves nothing under the name and a retry makes the whole copy. A fallback write
    that fails takes nothing off: its part file is kept under the name and named, never a temporary file beside it,
    and only --force replaces it. Each case keeps the source and prints no session lines."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.image = self.root / 'session.adf'
        disk = AdfImage.create('Logs', when=WHEN)
        disk.add_file('run1.log', log_bytes(20000), when=WHEN)
        disk.save(self.image)
        self.before = self.image.read_bytes()

    def nothing_left(self, run, what):
        self.assertEqual(self.image.read_bytes(), self.before, what)
        self.assertFalse(os.path.lexists(str(run / 'session.adf')), what)
        self.assertEqual(os.listdir(str(run)), [], what)              # no part file, no temporary file

    def no_receipt(self, run, what, code_wanted, **patches):
        with contextlib.ExitStack() as stack:
            for name, effect in patches.items():
                stack.enter_context(mock.patch.object(adf_image.os, name, side_effect=effect))
            code, text = run_cli('session', self.image, '--dir', run, '--json')
        self.assertEqual(code, code_wanted, (what, text))
        self.assertNotIn('floppy_drive_0', text, what)
        self.assertNotIn('"copy"', text, what)
        self.nothing_left(run, what)

    def retried(self, run, what):
        result = adf_image.session_copy(self.image, run)
        self.assertEqual(Path(result['copy']).read_bytes(), self.before, what)
        self.assertEqual(os.listdir(str(run)), ['session.adf'], what)

    def test_a_link_error_that_is_not_a_missing_link_is_passed_on(self):
        for code in (errno.EIO, errno.ENOSPC, errno.EACCES, errno.EMLINK):
            with self.subTest(errno=errno.errorcode[code]):
                run = self.root / ('run-' + errno.errorcode[code])
                failure = OSError(code, os.strerror(code))
                with mock.patch.object(adf_image.os, 'link', side_effect=failure):
                    with self.assertRaises(OSError) as caught:
                        adf_image.session_copy(self.image, run)
                self.assertEqual(caught.exception.errno, code)
                self.nothing_left(run, code)
                self.no_receipt(run, code, 2, link=failure)
                self.retried(run, code)

    def part_kept(self, run, watch, what):
        """The part file of WATCH's write is under the copy's name as the write left it, and nothing else is there."""
        dest = run / 'session.adf'
        self.assertEqual(self.image.read_bytes(), self.before, what)
        self.assertEqual(os.listdir(str(run)), ['session.adf'], what)        # the part file, no temporary file
        self.assertEqual(os.stat(str(dest)).st_size, watch.part, what)
        self.assertEqual(os.stat(str(dest)).st_ino, watch.inode, what)

    @held_route
    def test_an_interrupted_fallback_write_keeps_its_part_file_and_names_it(self):
        for cut in (OSError(errno.ENOSPC, os.strerror(errno.ENOSPC)), KeyboardInterrupt()):
            with self.subTest(cut=type(cut).__name__):
                run = self.root / ('run-' + type(cut).__name__)
                watches = []
                with mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS), \
                        on_final(run / 'session.adf', watches, cut=cut):
                    with self.assertRaises(AdfError if isinstance(cut, OSError) else KeyboardInterrupt) as caught:
                        adf_image.session_copy(self.image, run)
                self.assertEqual(len(watches), 1)
                self.assertEqual(watches[0].part, len(self.before) // 2)
                first = watches[0]
                self.part_kept(run, first, cut)
                real = os.path.realpath(str(run / 'session.adf'))
                if isinstance(cut, OSError):
                    self.assertIn(real, str(caught.exception))
                    self.assertIn('take it off by hand', str(caught.exception))
                    self.assertEqual([os.path.realpath(str(p)) for p in caught.exception.kept], [real])
                    again = self.root / ('cli-' + type(cut).__name__)
                    watches = []
                    with mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS), \
                            on_final(again / 'session.adf', watches, cut=cut):
                        code, text = run_cli('session', self.image, '--dir', again, '--json')
                    self.assertEqual(code, 1, text)
                    self.assertNotIn('floppy_drive_0', text)
                    self.assertIn('kept, never taken off: %s' % os.path.realpath(str(again / 'session.adf')), text)
                    self.part_kept(again, watches[0], 'command line')
                with self.assertRaisesRegex(AdfError, 'is there already'):
                    adf_image.session_copy(self.image, run)           # the part file is never written over unasked
                self.part_kept(run, first, 'retry')
                result = adf_image.session_copy(self.image, run, force=True)
                self.assertEqual(Path(result['copy']).read_bytes(), self.before, cut)
                self.assertEqual(os.listdir(str(run)), ['session.adf'], cut)

    def test_the_fallback_needs_room_for_one_copy(self):
        run = self.root / 'run'
        beside = []
        watches = []
        with mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS), \
                on_final(run / 'session.adf', watches, at_write=lambda h, d: beside.append(sorted(os.listdir(str(run))))):
            result = adf_image.session_copy(self.image, run)
        self.assertEqual(beside, [['session.adf']])        # the temporary file is gone before the copy is written
        self.assertEqual(Path(result['copy']).read_bytes(), self.before)
        self.assertEqual(os.listdir(str(run)), ['session.adf'])

    def test_an_extract_write_cut_short_keeps_its_part_file_and_names_it(self):
        out = self.root / 'out'
        watches = []
        with on_final(out / 'run1.log', watches, cut=OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))):
            with self.assertRaises(AdfError) as caught:
                AdfImage.open(self.image).extract(out)
        self.assertEqual(watches[0].part, 10000)
        self.assertEqual(os.listdir(str(out)), ['run1.log'])                   # the part file, kept as it is
        self.assertEqual(os.stat(str(out / 'run1.log')).st_size, 10000)
        self.assertEqual(os.stat(str(out / 'run1.log')).st_ino, watches[0].inode)
        self.assertIn(os.path.realpath(str(out / 'run1.log')), str(caught.exception))
        self.assertIn('take it off by hand', str(caught.exception))
        self.assertEqual(self.image.read_bytes(), self.before)
        with self.assertRaisesRegex(AdfError, 'is there already'):
            AdfImage.open(self.image).extract(out)           # the part file is never written over unasked
        AdfImage.open(self.image).extract(out, force=True)   # the explicit replacement writes it whole
        self.assertEqual((out / 'run1.log').read_bytes(), log_bytes(20000))


class KeptWhenAWriteFails(unittest.TestCase):
    """A new file written straight under its name (create_new: where the file system makes no hard links, and every
    file extract and pull write) whose write fails takes nothing off, by its name or by its inode, for every command
    that writes one: create, session, clean, the pull's receipt, a file the pull writes, a file extract writes. The
    write is cut short after half its bytes (no space); or another writer moves its own B onto the name on entry to
    the removal a failed write was given before, where there is one, else as soon as the command returns; or writes B
    into the file through a handle of its own right before the error. The file under the name stays as it was left,
    its bytes and its inode; the command names it as kept and exits 1; the image it read stays as it was."""

    PATHS = ('create', 'session', 'clean', 'pull receipt', 'pull file', 'extract')
    HOW = ('cut short', 'B moved onto it at the removal', 'B written into it before the error')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.image = self.root / 'session.adf'
        disk = AdfImage.create('Logs', when=WHEN)
        disk.add_file('run1.log', log_bytes(20000), when=WHEN)
        disk.save(self.image)
        self.before = self.image.read_bytes()
        other = AdfImage.create('B', 'ofs', when=WHEN)
        other.add_file('theirs.txt', b'written meanwhile', when=WHEN)
        self.theirs = bytes(other.data)

    def command(self, what, run):
        """The command line for WHAT, writing into the folder RUN, and the file it writes straight under its name."""
        if what == 'create':
            return ('create', run / 'new.adf', '--name', 'A'), run / 'new.adf'
        if what == 'session':
            return ('session', self.image, '--dir', run), run / 'session.adf'
        if what == 'clean':
            return ('clean', self.image, run / 'clean.adf'), run / 'clean.adf'
        if what == 'pull receipt':
            return ('pull', self.image, run), run / 'PULL.json'
        if what == 'pull file':
            return ('pull', self.image, run), run / 'run1.log'
        return ('extract', self.image, run), run / 'run1.log'

    def test_a_failed_write_keeps_what_is_under_the_name_and_names_it(self):
        real_remove, real_replace = os.remove, os.replace
        n = 0
        for what in self.PATHS:
            for how in self.HOW:
                n += 1
                with self.subTest(command=what, how=how):
                    run = self.root / ('run-%d' % n)
                    run.mkdir()
                    args, dest = self.command(what, run)
                    real = os.path.realpath(str(dest))
                    src = self.root / ('b-%d.adf' % n)
                    if how.startswith('B moved'):
                        src.write_bytes(self.theirs)
                    watches, moved = [], []

                    def move_b():
                        if how.startswith('B moved') and not moved:
                            moved.append(os.stat(str(src)).st_ino)
                            real_replace(str(src), str(dest))

                    def remove(p, *args, **kwargs):
                        if os.path.realpath(os.fspath(p)) == real:
                            move_b()                              # on entry to the removal of what the write made
                        return real_remove(p, *args, **kwargs)

                    def write_b():
                        with open(str(dest), 'r+b') as handle:
                            handle.write(self.theirs)
                            handle.flush()
                            os.fsync(handle.fileno())
                    patches = [on_final(dest, watches, cut=OSError(errno.ENOSPC, os.strerror(errno.ENOSPC)),
                                        before_cut=write_b if how.startswith('B written') else None),
                               mock.patch.object(adf_image.os, 'remove', remove)]
                    if what in ('create', 'session', 'clean', 'pull receipt'):
                        patches.append(mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS))
                    with contextlib.ExitStack() as stack:
                        for patch in patches:
                            stack.enter_context(patch)
                        code, said = run_cli(*args)
                    move_b()                                      # else: as soon as the command returns
                    self.assertEqual(len(watches), 1, said)
                    self.assertEqual(code, 1, said)
                    self.assertIn(real, said)
                    self.assertIn('take it off by hand', said)
                    if what != 'pull file':
                        self.assertIn('kept, never taken off: %s' % real, said)
                    self.assertTrue(os.path.lexists(str(dest)), 'what was under the name was taken off')
                    held = os.stat(str(dest))
                    if how == 'cut short':
                        self.assertEqual(held.st_size, watches[0].part)
                        self.assertEqual(held.st_ino, watches[0].inode)
                    else:
                        self.assertEqual(dest.read_bytes(), self.theirs)               # B, byte for byte
                        self.assertEqual(held.st_ino, moved[0] if moved else watches[0].inode)
                    self.assertEqual(self.image.read_bytes(), self.before)


class MadeAsWritten(unittest.TestCase):
    """A new file counts as made only once its name, read again, is the file made with every byte written
    (create_new, publish_new). Right at the end of the write (the return of its real sync for a file pull writes,
    the return of the hard link for the pull's receipt) another program moves its own file onto the name (holding
    other bytes, or the same ones) or writes into the file in place. The pull then lists the file as not written
    whole, never with the hash of what was written, or writes no receipt of its own, and takes nothing off; a file's
    date is set through its own handle, so a file that takes the name keeps its own. The controls, untouched, are
    pulled as before."""

    HOW = ('unchanged', 'replaced', 'replaced with the same bytes', 'rewritten in place')
    THEIRS_WHEN = 1700000000          # the other program's file's date, far from the disk's

    def disk(self, tmp):
        image = Path(tmp) / 'run.adf'
        disk = AdfImage.create('Run', 'ofs', when=WHEN)
        disk.add_file('log.txt', b'original', when=WHEN)
        disk.save(image)
        return image

    def meanwhile(self, how, dest, folder):
        """The other program at the end of the write: its file onto DEST, or its bytes into DEST in place."""
        if how == 'rewritten in place':
            with open(str(dest), 'r+b') as handle:          # flushed; os.fsync may be the test's own hook here
                handle.write(b'parallel')
                handle.flush()
        else:
            other = Path(folder) / 'theirs.tmp'
            other.write_bytes(b'original' if how.endswith('same bytes') else b'parallel')
            os.replace(str(other), str(dest))
        os.utime(str(dest), (self.THEIRS_WHEN, self.THEIRS_WHEN))
        return os.stat(str(dest)).st_ino

    def test_a_pulled_file_replaced_or_written_into_at_the_end_of_its_write_is_listed_unread(self):
        real_fsync = os.fsync
        for how in self.HOW:
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                image = self.disk(tmp)
                out = Path(tmp) / 'out'
                log = out / 'log.txt'
                theirs = []

                def fsync(fd):
                    result = real_fsync(fd)
                    if (how != 'unchanged' and not theirs and os.path.lexists(str(log)) and
                            os.path.samestat(os.fstat(fd), os.lstat(str(log)))):
                        theirs.append(self.meanwhile(how, log, out))     # at the return of the real sync
                    return result
                with mock.patch.object(adf_image.os, 'fsync', fsync):
                    receipt = adf_image.pull(image, out)
                self.assertEqual(json.loads((out / 'PULL.json').read_text(encoding='utf-8')), receipt)
                self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'log.txt'])
                if how == 'unchanged':
                    self.assertTrue(receipt['ok'], receipt)
                    self.assertEqual(receipt['unread'], [])
                    self.assertEqual([(f['path'], f['bytes'], f['sha256']) for f in receipt['files']],
                                     [('log.txt', 8, hashlib.sha256(b'original').hexdigest())])
                    self.assertEqual(log.read_bytes(), b'original')
                    self.assertLess(abs(os.stat(str(log)).st_mtime - WHEN), 2 * 86400)   # the disk's date
                    continue
                self.assertEqual(len(theirs), 1, 'the other program never ran')
                self.assertFalse(receipt['ok'], receipt)
                self.assertEqual(receipt['files'], [])                 # never the hash of what was written
                self.assertEqual([u['path'] for u in receipt['unread']], ['log.txt'])
                why = receipt['unread'][0]['why']
                self.assertIn(os.path.realpath(str(log)), why)
                self.assertIn('not what was written', why)
                self.assertIn('take it off by hand', why)
                self.assertTrue(log.exists(), 'what was under the name was taken off')
                self.assertEqual(log.read_bytes(), b'original' if how.endswith('same bytes') else b'parallel')
                self.assertEqual(os.stat(str(log)).st_ino, theirs[0])
                self.assertEqual(os.stat(str(log)).st_mtime, self.THEIRS_WHEN)  # its own date, never the disk's

    def test_a_receipt_replaced_or_written_into_right_after_its_link_is_never_reported_written(self):
        real_link = os.link
        for how in self.HOW:
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                image = self.disk(tmp)
                out = Path(tmp) / 'out'
                host = os.path.join(os.path.realpath(str(out)), 'PULL.json')
                theirs = []

                def link(src, dst, *args, **kwargs):
                    result = real_link(src, dst, *args, **kwargs)
                    if how != 'unchanged' and not theirs and os.fspath(dst) == host:
                        theirs.append(self.meanwhile(how, dst, out))     # right after the link goes through
                    return result
                with mock.patch.object(adf_image.os, 'link', link):
                    if how == 'unchanged':
                        receipt = adf_image.pull(image, out)
                    else:
                        with self.assertRaises(adf_image.KeptFiles) as caught:
                            adf_image.pull(image, out)
                if how == 'unchanged':
                    self.assertTrue(receipt['ok'], receipt)
                    self.assertEqual(json.loads(Path(host).read_text(encoding='utf-8')), receipt)
                    self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'log.txt'])
                    continue
                error = str(caught.exception)
                self.assertEqual(len(theirs), 1, 'the other program never ran')
                self.assertIn('no whole receipt of this pull written', error)
                self.assertIn('not what was written', error)
                kept = caught.exception.kept
                self.assertEqual(len(kept), 2, kept)
                self.assertEqual(str(kept[0]), host)
                written = kept[1]
                self.assertTrue(written.name.startswith('.PULL.json.') and written.name.endswith('.part'), written)
                for p in kept:
                    self.assertIn(str(p), error)
                    self.assertTrue(p.exists(), 'a kept file was taken off')
                self.assertEqual(sorted(os.listdir(str(out))), sorted(['PULL.json', 'log.txt', written.name]))
                self.assertEqual(os.stat(host).st_ino, theirs[0])
                if how == 'rewritten in place':
                    self.assertTrue(Path(host).read_bytes().startswith(b'parallel'))
                    self.assertTrue(os.path.samefile(host, str(written)))
                else:
                    held = b'original' if how.endswith('same bytes') else b'parallel'
                    self.assertEqual(Path(host).read_bytes(), held)
                    self.assertEqual(json.loads(written.read_text(encoding='utf-8'))['format'], 'AWPULL1')

    # round 8: the name replaced inside the read-back itself, after its open file's fstat and before it reads; the
    # open file still is the one written, with every byte, so only a look at the name after the read sees it

    READ_BACK_HOW = ('unchanged', 'replaced', 'replaced with the same bytes')

    def test_a_pulled_file_replaced_inside_its_read_back_is_listed_unread(self):
        for how in self.READ_BACK_HOW:
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                image = self.disk(tmp)
                out = Path(tmp) / 'out'
                log = out / 'log.txt'
                host = os.path.join(os.path.realpath(tmp), 'out', 'log.txt')
                theirs = []

                def meanwhile():
                    if how != 'unchanged':
                        theirs.append(self.meanwhile(how, log, out))
                with AfterTheReadBackFstat(host, meanwhile) as barrier:
                    receipt = adf_image.pull(image, out)
                self.assertEqual(barrier.fired, 1, 'the read-back never opened the name')
                self.assertEqual(json.loads((out / 'PULL.json').read_text(encoding='utf-8')), receipt)
                self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'log.txt'])
                if how == 'unchanged':
                    self.assertTrue(receipt['ok'], receipt)
                    self.assertEqual([(f['path'], f['sha256']) for f in receipt['files']],
                                     [('log.txt', hashlib.sha256(b'original').hexdigest())])
                    continue
                self.assertFalse(receipt['ok'], receipt)
                self.assertEqual(receipt['files'], [])                 # no success hash
                self.assertEqual([u['path'] for u in receipt['unread']], ['log.txt'])
                why = receipt['unread'][0]['why']
                self.assertIn('not what was written', why)
                self.assertIn('another file is under the name, looked at once the file was read', why)
                self.assertEqual(log.read_bytes(), b'original' if how.endswith('same bytes') else b'parallel')
                self.assertEqual(os.stat(str(log)).st_ino, theirs[0])  # the other program's file, left as it is

    def test_a_receipt_replaced_inside_its_read_back_is_never_reported_written(self):
        for how in self.READ_BACK_HOW:
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                image = self.disk(tmp)
                out = Path(tmp) / 'out'
                host = os.path.join(os.path.realpath(tmp), 'out', 'PULL.json')
                theirs = []

                def meanwhile():
                    if how != 'unchanged':
                        theirs.append(self.meanwhile(how, Path(host), out))
                with AfterTheReadBackFstat(host, meanwhile) as barrier:
                    if how == 'unchanged':
                        receipt = adf_image.pull(image, out)
                    else:
                        with self.assertRaises(adf_image.KeptFiles) as caught:
                            adf_image.pull(image, out)
                self.assertEqual(barrier.fired, 1, 'the read-back never opened the name')
                if how == 'unchanged':
                    self.assertTrue(receipt['ok'], receipt)
                    self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'log.txt'])
                    continue
                error = str(caught.exception)
                self.assertIn('no whole receipt of this pull written', error)
                self.assertIn('another file is under the name, looked at once the file was read', error)
                kept = caught.exception.kept
                self.assertEqual(len(kept), 2, kept)
                self.assertEqual(str(kept[0]), host)
                part = kept[1]
                self.assertTrue(part.name.startswith('.PULL.json.') and part.name.endswith('.part'), part)
                for p in kept:
                    self.assertIn(str(p), error)
                self.assertEqual(json.loads(part.read_text(encoding='utf-8'))['format'], 'AWPULL1')   # kept
                self.assertEqual(sorted(os.listdir(str(out))), sorted(['PULL.json', 'log.txt', part.name]))
                self.assertEqual(Path(host).read_bytes(), b'original' if how.endswith('same bytes') else b'parallel')
                self.assertEqual(os.stat(host).st_ino, theirs[0])

    # round 9: the same file written into in place INSIDE its read-back, through a handle of the other program's own
    # (flushed and synced): after the first read, before the look at the name ('look'), or after the second read,
    # before the fstat that ends it, 50 ms after the file's last change ('end'); the identity stays the same

    def test_a_pulled_file_written_into_inside_its_read_back_is_listed_unread(self):
        for at in ('look', 'end'):
            for how in ('unchanged', 'rewritten in place'):
                with self.subTest(at=at, how=how), tempfile.TemporaryDirectory() as tmp:
                    image = self.disk(tmp)
                    out = Path(tmp) / 'out'
                    log = out / 'log.txt'
                    host = os.path.join(os.path.realpath(tmp), 'out', 'log.txt')
                    wrote = []

                    def meanwhile():
                        if how != 'unchanged':
                            wrote.append(write_in_place(host, b'parallel', tick=at == 'end'))
                    with InsideTheReadBack(host, meanwhile, at) as barrier:
                        receipt = adf_image.pull(image, out)
                    self.assertEqual(barrier.fired, 1, 'the read-back never got that far')
                    self.assertEqual(json.loads((out / 'PULL.json').read_text(encoding='utf-8')), receipt)
                    self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'log.txt'])
                    if how == 'unchanged':
                        self.assertTrue(receipt['ok'], receipt)
                        self.assertEqual([(f['path'], f['sha256']) for f in receipt['files']],
                                         [('log.txt', hashlib.sha256(b'original').hexdigest())])
                        continue
                    self.assertFalse(receipt['ok'], receipt)
                    self.assertEqual(receipt['files'], [])             # no hash of what was written, nor of theirs
                    self.assertEqual([u['path'] for u in receipt['unread']], ['log.txt'])
                    why = receipt['unread'][0]['why']
                    self.assertIn('not what was written', why)
                    self.assertIn('changed while it was read back', why)
                    self.assertEqual(log.read_bytes(), b'parallel')    # the other program's bytes, left as they are
                    self.assertEqual(os.stat(str(log)).st_ino, wrote[0])

    def test_a_receipt_written_into_inside_its_read_back_keeps_its_part_file(self):
        for at in ('look', 'end'):
            for how in ('unchanged', 'cut to other bytes'):
                with self.subTest(at=at, how=how), tempfile.TemporaryDirectory() as tmp:
                    image = self.disk(tmp)
                    out = Path(tmp) / 'out'
                    host = os.path.join(os.path.realpath(tmp), 'out', 'PULL.json')
                    wrote = []

                    def meanwhile():
                        if how != 'unchanged':
                            wrote.append(write_in_place(host, b'parallel', cut=len(b'parallel'), tick=at == 'end'))
                    with InsideTheReadBack(host, meanwhile, at) as barrier:
                        if how == 'unchanged':
                            receipt = adf_image.pull(image, out)
                        else:
                            with self.assertRaises(adf_image.KeptFiles) as caught:
                                adf_image.pull(image, out)
                    self.assertEqual(barrier.fired, 1, 'the read-back never got that far')
                    if how == 'unchanged':
                        self.assertTrue(receipt['ok'], receipt)
                        self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'log.txt'])
                        continue
                    error = str(caught.exception)
                    self.assertIn('no whole receipt of this pull written', error)
                    self.assertIn('changed while it was read back', error)
                    kept = caught.exception.kept
                    self.assertEqual(len(kept), 2, kept)
                    self.assertEqual(str(kept[0]), host)
                    part = kept[1]
                    self.assertTrue(part.name.startswith('.PULL.json.') and part.name.endswith('.part'), part)
                    for p in kept:
                        self.assertIn(str(p), error)
                    # the part file is kept: a second name of the receipt's file, so it holds the write in place too
                    self.assertEqual(os.stat(str(part)).st_ino, os.stat(host).st_ino)
                    self.assertEqual(os.stat(host).st_ino, wrote[0])
                    self.assertEqual(part.read_bytes(), b'parallel')
                    self.assertEqual(Path(host).read_bytes(), b'parallel')
                    self.assertEqual(sorted(os.listdir(str(out))), sorted(['PULL.json', 'log.txt', part.name]))

    @held_route
    def test_a_separate_copy_written_into_inside_its_read_back_is_kept_and_named(self):
        """No hard links and a move that replaces a taken name: the changed image goes beside the image as a new
        file, and another program writes its own valid image B into that file in place inside the read-back. The
        copy is kept as it is and named, never reported as the changed image, and no next name is used."""
        def link(*args, **kwargs):
            raise OSError(errno.EPERM, 'no hard links on this file system')
        for at in ('look', 'end'):
            with self.subTest(at=at), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                before = path.read_bytes()
                disk = AdfImage.open(path, writable=True)
                disk.add_file('later.txt', b'y' * 100, when=WHEN)
                b = AdfImage.create('B', when=WHEN)
                b.add_file('theirs.txt', b'written meanwhile', when=WHEN)
                copy = Path(tmp) / 'a.changed.adf'
                wrote = []
                with mock.patch.object(adf_image.os, 'link', link), \
                        mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: False)), \
                        InsideTheReadBack(os.path.realpath(str(copy)),
                                          lambda: wrote.append(write_in_place(copy, bytes(b.data), tick=at == 'end')),
                                          at) as barrier:
                    with self.assertRaises(adf_image.KeptFiles) as caught:
                        disk.save()
                error = str(caught.exception)
                self.assertEqual(barrier.fired, 1)
                self.assertIn('does not read back as the changed image', error)
                self.assertIn('changed while it was read back', error)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(copy.read_bytes(), bytes(b.data))
                self.assertEqual(os.stat(str(copy)).st_ino, wrote[0])
                self.assertEqual(kept_files(disk), (copy,))
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf', 'a.changed.adf'])

    @held_route
    def test_a_separate_copy_replaced_inside_its_read_back_is_left_and_the_next_name_used(self):
        """No hard links and a move that replaces a taken name: the changed image goes beside the image as a new file.
        Another program moves its own valid image B onto that name right after the real fstat of the copy's
        read-back, before it reads: B is left as it is under that name, the same file, and the changed image goes
        under the next free name, which the message names. The control: the copy under its first name."""
        def link(*args, **kwargs):
            raise OSError(errno.EPERM, 'no hard links on this file system')
        for arrives in (False, True):
            with self.subTest(another_file_arrives=arrives), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'a.adf'
                AdfImage.create('A', when=WHEN).save(path)
                before = path.read_bytes()
                disk = AdfImage.open(path, writable=True)
                disk.add_file('later.txt', b'y' * 100, when=WHEN)
                b = AdfImage.create('B', when=WHEN)
                b.add_file('theirs.txt', b'written meanwhile', when=WHEN)
                src = Path(tmp) / 'b.src'
                src.write_bytes(bytes(b.data))
                inode = os.stat(str(src)).st_ino
                copy = Path(tmp) / 'a.changed.adf'

                def meanwhile():
                    if arrives:
                        os.replace(str(src), str(copy))
                with mock.patch.object(adf_image.os, 'link', link), \
                        mock.patch.object(AdfImage, '_moves_only_onto_free_names', staticmethod(lambda: False)), \
                        AfterTheReadBackFstat(os.path.realpath(str(copy)), meanwhile) as barrier:
                    with self.assertRaises(adf_image.KeptFiles) as caught:
                        disk.save()
                error = str(caught.exception)
                self.assertEqual(barrier.fired, 1, 'the read-back never opened the copy')
                self.assertEqual(path.read_bytes(), before)                    # the image is left as it is
                if not arrives:
                    self.assertEqual(kept_files(disk), (copy,))
                    self.assertEqual(copy.read_bytes(), bytes(disk.data))
                    self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['a.adf', 'a.changed.adf', 'b.src'])
                    continue
                second = Path(tmp) / 'a.changed-2.adf'
                self.assertEqual(copy.read_bytes(), bytes(b.data))            # B, left as it is
                self.assertEqual(os.stat(str(copy)).st_ino, inode)
                self.assertEqual(second.read_bytes(), bytes(disk.data))        # the changed image, under the next name
                self.assertIn('written beside it as %s' % second, error)
                self.assertEqual(kept_files(disk), (second,))
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()),
                                 ['a.adf', 'a.changed-2.adf', 'a.changed.adf'])


class SessionDestination(unittest.TestCase):
    """The session copy lands in its folder and nowhere else: the folder itself is never a link, --name is one file
    name, checked before the folder is made, the copy's path is checked as extract checks its files, and without
    --force the copy is made only where nothing is, also when its name is taken after the checks. The image and
    every file beside the folder keep their bytes in every refused case, and no part file is left behind."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.image = self.root / 'session.adf'
        self.disk = AdfImage.create('Logs', when=WHEN)
        self.disk.add_file('old.log', b'x' * 976, when=WHEN)
        self.disk.save(self.image)
        self.before = self.image.read_bytes()
        self.beside = self.root / 'beside.txt'
        self.beside.write_bytes(b'sentinel')

    def kept(self, what):
        self.assertEqual(self.image.read_bytes(), self.before, what)
        self.assertEqual(self.beside.read_bytes(), b'sentinel', what)
        self.assertEqual([p for p in listing(self.root) if p.endswith('.part')], [], what)

    def test_parent_component_and_session_name(self):
        with self.assertRaises(AdfError):
            self.disk.add_file('../new.log', b'alias')
        with self.assertRaises(AdfError):
            adf_image.session_copy(self.image, self.root / 'run', name='../other.adf')
        self.assertFalse((self.root / 'other.adf').exists())

    @held_route
    def test_a_name_that_is_not_one_file_name_is_refused_before_the_folder_is_made(self):
        other = self.root / 'other.adf'
        other.write_bytes(b'other')              # the sibling a parent name points at
        names = ('../other.adf', '../absent.adf', '../beside.txt', str(other), str(self.root / 'absolute.adf'),
                 'sub/x.adf', 'sub\\x.adf', '..', '.', '', 'CON', 'x.adf.', 'x\nadf')
        made = listing(self.root)
        for force in (False, True):
            for name in names:
                with self.subTest(name=name, force=force):
                    with self.assertRaisesRegex(AdfError, 'not one file name'):
                        adf_image.session_copy(self.image, self.root / 'run', name=name, force=force)
                    code, text = run_cli('session', self.image, '--dir', self.root / 'run', '--name', name,
                                         *(['--force'] if force else []))
                    self.assertEqual(code, 1, text)
                    self.assertEqual(other.read_bytes(), b'other')
                    self.assertEqual(listing(self.root), made)       # no run/, nothing outside it either
                    self.kept(name)

    @held_route
    def test_a_linked_session_folder_is_refused(self):
        elsewhere = self.root / 'elsewhere'
        elsewhere.mkdir()
        (elsewhere / 'session.adf').write_bytes(b'elsewhere')    # where the default name would land
        try:
            os.symlink(str(elsewhere), str(self.root / 'run'), target_is_directory=True)
            os.symlink(str(self.root / 'absent'), str(self.root / 'dangling'), target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest('no folder links on this host')
        for folder in ('run', 'dangling', 'beside.txt'):
            for name in (None, 'session.adf', 'new.adf'):
                for force in (False, True):
                    with self.subTest(folder=folder, name=name, force=force):
                        with self.assertRaisesRegex(AdfError, 'is a link or not a folder: no session copy made'):
                            adf_image.session_copy(self.image, self.root / folder, name=name, force=force)
                        args = ['session', self.image, '--dir', self.root / folder]
                        args += (['--name', name] if name else []) + (['--force'] if force else [])
                        code, text = run_cli(*args)
                        self.assertEqual(code, 1, text)
                        self.assertEqual(listing(elsewhere), ['session.adf'])
                        self.assertEqual((elsewhere / 'session.adf').read_bytes(), b'elsewhere')
                        self.assertFalse((self.root / 'absent').exists())
                        self.kept(folder)

    def test_a_name_taken_after_the_checks_is_never_written_over(self):
        target = self.root / 'target.txt'
        target.write_bytes(b'target')
        real_mkstemp = adf_image.tempfile.mkstemp
        for kind in ('file', 'link', 'folder'):
            for links in (True, False):
                with self.subTest(kind=kind, hard_links=links):
                    run = self.root / ('run-%s-%s' % (kind, links))
                    dest = run / 'session.adf'

                    def appear(*args, **kwargs):          # right before the copy is written: every check is done
                        if not os.path.lexists(str(dest)):
                            if kind == 'file':
                                dest.write_bytes(b'appeared')
                            elif kind == 'link':
                                os.symlink(str(target), str(dest))
                            else:
                                dest.mkdir()
                        return real_mkstemp(*args, **kwargs)

                    with contextlib.ExitStack() as stack:
                        stack.enter_context(mock.patch.object(adf_image.tempfile, 'mkstemp', side_effect=appear))
                        if not links:
                            stack.enter_context(mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS))
                        with self.assertRaisesRegex(AdfError, 'appeared after the checks'):
                            adf_image.session_copy(self.image, run)
                    if kind == 'file':
                        self.assertEqual(dest.read_bytes(), b'appeared')
                    elif kind == 'link':
                        self.assertTrue(dest.is_symlink())
                    else:
                        self.assertEqual(os.listdir(str(dest)), [])
                    self.assertEqual(target.read_bytes(), b'target')
                    self.assertEqual(os.listdir(str(run)), ['session.adf'])
                    self.kept(kind)

    @held_route
    def test_the_copy_is_made_whole_under_one_name(self):
        for links in (True, False):
            with self.subTest(hard_links=links):
                run = self.root / ('run-%s' % links)
                copy = run / 'awscripts.adf'
                with contextlib.ExitStack() as stack:
                    if not links:
                        stack.enter_context(mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS))
                    result = adf_image.session_copy(self.image, run, name='awscripts.adf')
                self.assertEqual(result['copy'], str(copy))
                self.assertEqual(result['amiberry'][0], 'floppy0=%s' % copy)
                self.assertEqual(copy.read_bytes(), self.before)
                self.assertEqual(os.stat(str(copy)).st_nlink, 1)
                self.assertTrue(os.stat(str(copy)).st_mode & stat.S_IWUSR)
                self.assertEqual(os.listdir(str(run)), ['awscripts.adf'])
                with self.assertRaisesRegex(AdfError, 'there already'):
                    adf_image.session_copy(self.image, run, name='awscripts.adf')
                copy.write_bytes(b'an earlier run')
                with open(str(copy), 'rb') as held:             # --force: a new file moved into place
                    adf_image.session_copy(self.image, run, name='awscripts.adf', force=True)
                    self.assertEqual(held.read(), b'an earlier run')
                self.assertEqual(copy.read_bytes(), self.before)
                self.assertEqual(os.listdir(str(run)), ['awscripts.adf'])
        self.kept('made')


RETURN_FAIL = b'\x70\xff\x4e\x75'     # moveq #-1,d0 / rts: the smallest boot code, which starts nothing


def with_boot(raw, code=RETURN_FAIL, at=12, valid=True):
    """The floppy bytes RAW with CODE at byte AT of the boot block and its checksum field made valid when VALID (else
    set 0), as a boot block virus or an install command leaves a disk."""
    raw = bytearray(raw)
    raw[at:at + len(code)] = code
    struct.pack_into('>I', raw, 4, 0)
    if valid:
        struct.pack_into('>I', raw, 4, adf_image.boot_checksum(raw[:1024]))
    return bytes(raw)


def same_entries(test, a, b, what):
    """The two disks A and B hold the same entries: kind, size, date, protection, comment and bytes of every file."""
    rows = [[(e.path, e.kind, e.size, e.date, e.protect, e.comment) for e in d.walk()] for d in (a, b)]
    test.assertEqual(rows[0], rows[1], what)
    for e in a.walk():
        if e.kind == 'file':
            test.assertEqual(a.read_file(e.path), b.read_file(e.path), (what, e.path))


class BootBlock(unittest.TestCase):
    """An exchange disk holds data only (ADF-BOOTBLOCK-GUARD-77): every disk made here carries no boot code; a disk
    whose boot block holds executable boot code (a valid boot checksum, or a byte from 12 to 1,023 that is not 0) is
    refused before any use and left byte for byte as it was; check reports it with exit 3; a session copy that comes
    back with boot code is caught; clean copies the files onto a fresh data disk and only reads the original."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        disk = AdfImage.create('AWLOGS', 'ofs', when=WHEN)
        disk.add_file('awdbg/routes/balmora.awdbg', script_bytes(5000), when=WHEN, comment='route', protect=0x0F)
        disk.add_file('logs/run1.log', game_log(9000), when=WHEN + 60)
        disk.mkdir('shots', when=WHEN + 120)
        self.clean = self.root / 'clean.adf'
        disk.save(self.clean)

    def infected(self, name='infected.adf', **kwargs):
        path = self.root / name
        path.write_bytes(with_boot(self.clean.read_bytes(), **kwargs))
        return path

    def test_every_new_disk_is_a_data_disk(self):
        for fs in ('ofs', 'ffs', 'ofs-intl', 'ffs-intl'):
            for hd in (False, True):
                disk = AdfImage.create('New', fs, hd=hd, when=WHEN)
                disk.add_file('a/b.log', log_bytes(3000), when=WHEN)
                data = bytes(disk.data)
                self.assertEqual(adf_image.boot_code_findings(data), [], (fs, hd))
                self.assertEqual(data[12:1024], bytes(1012), (fs, hd))
                self.assertEqual(data[4:8], bytes(4), (fs, hd))
                self.assertNotEqual(adf_image.boot_checksum(data[:1024]), 0, (fs, hd))   # 0 is never valid
                self.assertEqual(AdfImage(data, False).boot_findings(), [], (fs, hd))
        made = self.root / 'made.adf'
        src = self.root / 'src'
        (src / 'awdbg').mkdir(parents=True)
        (src / 'awdbg' / 'x.awdbg').write_bytes(script_bytes(2000))
        self.assertEqual(run_cli('create', made, '--name', 'Made', '--from', src)[0], 0)
        code, text = run_cli('check', made)
        self.assertEqual(code, 0, text)
        self.assertIn('no boot code', text)
        self.assertEqual(adf_image.boot_code_findings(made.read_bytes()), [])

    def test_what_counts_as_boot_code(self):
        raw = self.clean.read_bytes()
        cases = (
            ({'valid': True}, ['checksum is valid', 'boot code area']),
            ({'valid': False}, ['boot code area']),
            ({'code': b'', 'valid': True}, ['checksum is valid']),              # a valid checksum alone starts it
            ({'code': b'\x01', 'at': 1023, 'valid': False}, ['boot code area']),   # the last byte of block 1 counts
        )
        for kwargs, wanted in cases:
            found = adf_image.boot_code_findings(with_boot(raw, **kwargs))
            self.assertEqual(len(found), len(wanted), (kwargs, found))
            for line, part in zip(found, wanted):
                self.assertIn(part, line, kwargs)
        self.assertIn('the first at byte 1023', adf_image.boot_code_findings(
            with_boot(raw, code=b'\x01', at=1023, valid=False))[0])
        # bytes 0 to 11 are the file system's: the type byte, the checksum field and the root's number are no finding
        for dos in range(8):
            for root in (0, 880, 1760):
                head = bytearray(raw)
                head[3] = dos
                struct.pack_into('>II', head, 4, 0x12345678, root)
                self.assertNotEqual(adf_image.boot_checksum(head[:1024]), 0x12345678)
                self.assertEqual(adf_image.boot_code_findings(bytes(head)), [], (dos, root))

    def test_a_disk_with_boot_code_is_refused_and_left_unchanged(self):
        src = self.root / 'new.log'
        src.write_bytes(b'more')
        for kwargs in ({'valid': True}, {'valid': False}, {'code': b'', 'valid': True}):
            with self.subTest(**kwargs):
                path = self.infected(**kwargs)
                before, made = path.read_bytes(), listing(self.root)
                for writable, allow in ((False, False), (True, False), (True, True)):
                    with self.assertRaises(adf_image.BootCode):
                        AdfImage.open(path, writable=writable, allow_boot_code=allow)
                read = AdfImage.open(path, allow_boot_code=True)      # as check and clean open it
                with self.assertRaisesRegex(adf_image.BootCode, 'nothing extracted'):
                    read.extract(self.root / 'out')
                with self.assertRaisesRegex(adf_image.BootCode, 'no session copy made'):
                    adf_image.session_copy(path, self.root / 'run')
                with self.assertRaisesRegex(adf_image.BootCode, 'nothing pulled'):
                    adf_image.pull(path, self.root / 'pulled')
                for args in (('list', path), ('info', path), ('extract', path, self.root / 'out'),
                             ('pull', path, self.root / 'pulled'), ('session', path, '--dir', self.root / 'run'),
                             ('add', path, src, '--write'), ('mkdir', path, 'more', '--write'), ('check', path)):
                    held = args[0] in ('add', 'mkdir')             # held in this snapshot: refused before the read
                    with hold_lifted() if held else contextlib.nullcontext():
                        code, text = run_cli(*args)
                    self.assertEqual(code, 3, (args, text))
                    self.assertIn('BOOT ', text, args)
                    self.assertIn('clean IMAGE NEW', text, args)
                    if held:
                        code, text = run_cli(*args)
                        self.assertEqual(code, 1, (args, text))
                        self.assertIn('held back in this snapshot', text, args)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(listing(self.root), made)          # no out/, run/ or pulled/ made

    def test_boot_code_counts_whatever_the_first_bytes_say(self):
        for head in (b'NDOS', b'DOS\x06', b'\0\0\0\0'):              # no disk this tool reads, in a floppy's size
            with self.subTest(head=head):
                raw = bytearray(self.clean.read_bytes())
                raw[:4] = head
                path = self.root / 'other.adf'
                path.write_bytes(with_boot(bytes(raw)))
                with self.assertRaises(adf_image.BootCode):
                    AdfImage.open(path)
                code, text = run_cli('check', path)
                self.assertEqual(code, 3, text)
                self.assertIn('BOOT its boot block checksum is valid', text)
                self.assertIn('PROBLEM no disk this tool reads', text)
                path.write_bytes(bytes(raw[:4]) + bytes(len(raw) - 4))    # the same, its boot block empty
                self.assertEqual(run_cli('check', path)[0], 2)

    def test_a_clean_disk_passes(self):
        code, text = run_cli('check', self.clean)
        self.assertEqual(code, 0, text)
        self.assertIn('no problem found, no boot code', text)      # the boot block was looked at, not only the rest
        self.assertNotIn('BOOT', text)
        self.assertEqual(AdfImage.open(self.clean).boot_findings(), [])
        result = adf_image.session_copy(self.clean, self.root / 'run')
        receipt = adf_image.pull(result['copy'], self.root / 'pulled')
        self.assertTrue(receipt['ok'], receipt)
        self.assertEqual((self.root / 'pulled' / 'logs' / 'run1.log').read_bytes(), game_log(9000))

    def test_a_session_copy_that_gains_boot_code_is_caught(self):
        copy = Path(adf_image.session_copy(self.clean, self.root / 'run')['copy'])
        with open(str(copy), 'r+b') as drive:          # the run writes the boot block, as a virus in memory does
            drive.write(with_boot(copy.read_bytes())[:1024])
        written = copy.read_bytes()
        code, text = run_cli('check', copy)
        self.assertEqual(code, 3, text)
        self.assertIn('BOOT its boot block checksum is valid', text)
        with self.assertRaisesRegex(adf_image.BootCode, 'nothing pulled.*the run wrote it'):
            adf_image.pull(copy, self.root / 'pulled')
        code, text = run_cli('pull', copy, self.root / 'pulled')
        self.assertEqual(code, 3, text)
        self.assertFalse((self.root / 'pulled').exists())
        self.assertEqual(copy.read_bytes(), written)
        # its files are not lost: clean copies them onto a fresh disk, and that one is pulled
        receipt = adf_image.clean(copy, self.root / 'run' / 'cleaned.adf')
        self.assertTrue(receipt['ok'], receipt)
        self.assertEqual(len(receipt['boot']), 2)
        pulled = adf_image.pull(self.root / 'run' / 'cleaned.adf', self.root / 'pulled')
        self.assertTrue(pulled['ok'], pulled)
        self.assertEqual((self.root / 'pulled' / 'awdbg' / 'routes' / 'balmora.awdbg').read_bytes(),
                         script_bytes(5000))
        self.assertEqual(copy.read_bytes(), written)

    def test_clean_gives_a_data_disk_with_the_same_files(self):
        for fs, hd in (('ofs', False), ('ffs', False), ('ffs-intl', True)):
            with self.subTest(fs=fs, hd=hd):
                disk = AdfImage.create('Mixed', fs, hd=hd, when=WHEN)
                # the largest script the game reads (an extension block on OFS), a game log, and a file of no kind
                disk.add_file('awdbg/routes/balmora.awdbg', script_bytes(65536), when=WHEN, comment='a route',
                              protect=0x12)
                disk.mkdir('logs', parents=False, when=WHEN + 7, protect=0x05, comment='logs here')
                disk.add_file('logs/run1.log', game_log(40000), when=WHEN + 9)
                disk.add_file('empty', b'', when=WHEN + 11)
                source = self.root / ('%s-%s.adf' % (fs, hd))
                source.write_bytes(with_boot(bytes(disk.data)))
                before = source.read_bytes()
                original = AdfImage(before, False, allow_boot_code=True)
                for keep in (False, True):
                    new = self.root / ('%s-%s-clean-%s.adf' % (fs, hd, keep))
                    code, text = run_cli('clean', source, new, *(['--keep-unexpected'] if keep else []))
                    self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)   # the file of no kind, named
                    self.assertIn('%s empty (0 bytes): not a kind' % ('KEPT UNEXPECTED' if keep else 'LEFT OUT'), text)
                    self.assertIn('it had boot code', text)
                    self.assertEqual(source.read_bytes(), before)
                    data = new.read_bytes()
                    self.assertEqual(adf_image.boot_code_findings(data), [])
                    self.assertEqual(data[12:1024], bytes(1012))
                    self.assertEqual(data[:4], before[:4])                     # the same file system
                    self.assertEqual(len(data), len(before))                   # the same size
                    cleaned = AdfImage(data, False)
                    self.assertEqual(cleaned.check(), [])
                    self.assertEqual(cleaned.volume_name(), 'Mixed')
                    if keep:
                        same_entries(self, original, cleaned, (fs, hd))
                    else:
                        self.assertFalse(cleaned.exists('empty'))
                        rows = [[(e.path, e.kind, e.size, e.date, e.protect, e.comment) for e in d.walk()
                                 if e.path != 'empty'] for d in (original, cleaned)]
                        self.assertEqual(rows[0], rows[1], (fs, hd))
                        for path in ('awdbg/routes/balmora.awdbg', 'logs/run1.log'):
                            self.assertEqual(cleaned.read_file(path), original.read_file(path), path)
                    for at in (105, 118, 121):                                 # the volume's three dates
                        self.assertEqual(cleaned._words(cleaned.root)[at:at + 3],
                                         original._words(original.root)[at:at + 3], (fs, hd, at))
                    self.assertEqual(run_cli('check', new)[0], 0)

    def test_clean_writes_only_a_new_file(self):
        source = self.infected()
        before = source.read_bytes()
        other = self.root / 'other.adf'
        other.write_bytes(b'other')
        os.link(str(source), str(self.root / 'second-name.adf'))
        os.symlink(str(other), str(self.root / 'pointer.adf'))
        for new, why in ((source, 'image being read'), (self.root / 'second-name.adf', 'image being read'),
                         (self.root / 'pointer.adf', 'link'), (other, 'there already'), (self.root, 'not a plain')):
            with self.subTest(new=new.name):
                with self.assertRaisesRegex(AdfError, 'no clean copy made'):
                    adf_image.clean(source, new)
                code, text = run_cli('clean', source, new)
                self.assertEqual(code, 1, text)
                self.assertIn(why, text)
                self.assertEqual(source.read_bytes(), before)
                self.assertEqual(other.read_bytes(), b'other')
        with self.assertRaisesRegex(AdfError, 'held back in this snapshot'):
            adf_image.clean(source, other, force=True)             # held in this snapshot: nothing written
        self.assertEqual(other.read_bytes(), b'other')
        with hold_lifted():
            receipt = adf_image.clean(source, other, force=True)   # --force: an earlier file replaced whole
        self.assertTrue(receipt['ok'])
        self.assertEqual(adf_image.boot_code_findings(other.read_bytes()), [])
        self.assertEqual(source.read_bytes(), before)
        hurt = bytearray(before)
        hurt[880 * 512 + 40] ^= 1                                   # the root's checksum broken too
        (self.root / 'hurt.adf').write_bytes(bytes(hurt))
        with self.assertRaisesRegex(AdfError, 'damaged, no clean copy made'):
            adf_image.clean(self.root / 'hurt.adf', self.root / 'hurt-clean.adf')
        self.assertFalse((self.root / 'hurt-clean.adf').exists())
        cache = bytearray(with_boot(bytes(AdfImage.create('Cache', 'ofs-intl', when=WHEN).data), valid=False))
        cache[3] = 4                                                # a directory-cache disk: read, never written
        struct.pack_into('>I', cache, 4, 0)
        struct.pack_into('>I', cache, 4, adf_image.boot_checksum(cache[:1024]))
        (self.root / 'cache.adf').write_bytes(bytes(cache))
        code, text = run_cli('clean', self.root / 'cache.adf', self.root / 'cache-clean.adf')
        self.assertEqual(code, 1, text)
        self.assertIn('ofs-dircache disk is read here, never written', text)
        self.assertFalse((self.root / 'cache-clean.adf').exists())
        self.assertEqual((self.root / 'cache.adf').read_bytes(), bytes(cache))

    def test_clean_lists_names_it_does_not_write(self):
        disk = AdfImage.create('Odd', 'ofs', when=WHEN)
        disk.add_file('ok.txt', b'fine', when=WHEN)
        disk.add_file('stand-in/inner.txt', b'inner', when=WHEN)
        rename_raw(disk, 'stand-in', b'back\\slash')               # a name AmigaDOS keeps and this writer does not
        self.assertEqual(disk.check(), [])
        source = self.root / 'odd.adf'
        source.write_bytes(with_boot(bytes(disk.data)))
        new = self.root / 'odd-clean.adf'
        # carried as asked, the writer cannot: skipped, exit 1
        code, text = run_cli('clean', source, new, '--keep-unexpected')
        self.assertEqual(code, 1, text)
        self.assertIn('SKIPPED back\\slash: its name is not written here', text)
        self.assertIn('SKIPPED back\\slash/inner.txt: it is inside the folder back\\slash, which is skipped', text)
        cleaned = AdfImage.open(new)
        self.assertEqual([e.path for e in cleaned.walk()], ['ok.txt'])
        self.assertEqual(cleaned.boot_findings(), [])
        # by default no game path names it: left out, each named, exit 4
        new = self.root / 'odd-clean-2.adf'
        code, text = run_cli('clean', source, new)
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        self.assertIn('LEFT OUT back\\slash/ (folder): a folder the game cannot name', text)
        self.assertIn('LEFT OUT back\\slash/inner.txt (5 bytes): it is inside the folder back\\slash, which is left '
                      'out', text)
        self.assertNotIn('SKIPPED', text)
        self.assertEqual([e.path for e in AdfImage.open(new).walk()], ['ok.txt'])

    def test_a_save_never_writes_boot_code(self):
        disk = AdfImage.create('Save', when=WHEN)
        disk.data[12:16] = RETURN_FAIL
        target = self.root / 'saved.adf'
        with self.assertRaisesRegex(adf_image.BootCode, 'never written'):
            disk.save(target)
        self.assertFalse(target.exists())


class LinkOnTheDisk(unittest.TestCase):
    """A link on the disk (a soft link, made here from an empty file's header with its checksum made right again): the
    walk reads it as a link, but check finds it neither a file nor a folder, so the disk counts as damaged. contents
    names it unexpected and lists that finding; clean refuses the disk whole, with or without --keep-unexpected, and
    makes nothing. This holds today's behaviour: clean's own branches for a link (left out, or skipped with
    --keep-unexpected) are not reached, and whether a link should be read as one instead is still open."""

    def test_a_disk_with_a_link_is_damaged_and_never_cleaned(self):
        disk = AdfImage.create('Link', 'ofs', when=WHEN)
        disk.add_file('awdbg/ok.awdbg', b'dbg hud on\n', when=WHEN)
        disk.add_file('stand-in', b'', when=WHEN)            # empty: no data block is left over once it is a link
        block = [e for e in disk.walk() if e.path == 'stand-in'][0].block
        raw = bytearray(disk.data)
        struct.pack_into('>I', raw, block * 512 + 508, adf_image.ST_SOFTLINK)   # its secondary type
        seal(raw, block)
        finding = 'stand-in: secondary type 0x3 is neither a file nor a folder'
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'link.adf'
            source.write_bytes(bytes(raw))
            opened = AdfImage.open(source)
            self.assertEqual([(e.path, e.kind) for e in opened.walk()],
                             [('awdbg', 'dir'), ('awdbg/ok.awdbg', 'file'), ('stand-in', 'link')])
            self.assertEqual(opened.check(), [finding])                  # the link is the disk's only finding
            code, text = run_cli('check', source)
            self.assertEqual(code, 1, text)
            self.assertIn('PROBLEM ' + finding, text)
            code, text = run_cli('contents', source)
            self.assertEqual(code, 1, text)
            self.assertIn('UNEXPECTED stand-in (link): a link on the disk: never followed, never carried', text)
            self.assertIn('PROBLEM ' + finding, text)
            for keep in (False, True):
                new = Path(tmp) / ('kept.adf' if keep else 'clean.adf')
                code, text = run_cli('clean', source, new, *(['--keep-unexpected'] if keep else []))
                self.assertEqual(code, 1, (keep, text))
                self.assertIn('is damaged, no clean copy made', text, keep)
                self.assertIn(finding, text, keep)
                self.assertNotIn('SKIPPED', text, keep)
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ['link.adf'], keep)   # nothing made
            self.assertEqual(source.read_bytes(), bytes(raw))           # only read


@unittest.skipUnless(os.sep == '/', 'a file name holding "\\" exists only where "\\" is no separator')
class WriterNames(unittest.TestCase):
    """A host name is checked as it is, before it is joined into an image path: a file literally named a\\b is
    refused, never written as the file b of the folder a (and never over it with --replace)."""

    def fixture(self, tmp):
        both = Path(tmp) / 'both'
        (both / 'a').mkdir(parents=True)
        (both / 'a' / 'b').write_bytes(b'the file b of the folder a')
        (both / 'a\\b').write_bytes(b'a file named a-backslash-b')
        image = Path(tmp) / 'names.adf'
        disk = AdfImage.create('Names', 'ofs', when=WHEN)
        disk.add_file('a/b', b'the file b of the folder a', when=WHEN)
        disk.add_file('both/a/b', b'the file b of the folder a', when=WHEN)
        disk.save(image)
        return both, image

    @held_route
    def test_a_backslash_in_a_host_name_is_refused_with_the_image_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            both, image = self.fixture(tmp)
            before = image.read_bytes()
            for args in (('add', image, both / 'a\\b', '--replace', '--write'),
                         ('add', image, both, '--replace', '--write'),
                         ('add', image, both / 'a\\b', '--write')):
                code, text = run_cli(*args)
                self.assertEqual(code, 1, (args, text))
                self.assertIn('a name holds no', text, args)
                self.assertEqual(image.read_bytes(), before, args)
            disk = AdfImage.open(image, writable=True)
            for replace in (False, True):
                with self.assertRaisesRegex(AdfError, 'nothing added'):
                    disk.add_tree(both, replace=replace)
                self.assertEqual(bytes(disk.data), before, replace)
            made = Path(tmp) / 'made.adf'
            code, text = run_cli('create', made, '--name', 'Made', '--from', both)
            self.assertEqual(code, 1, text)
            self.assertIn('a name holds no', text)
            self.assertFalse(made.exists())
            self.assertEqual(AdfImage.open(image).read_file('a/b'), b'the file b of the folder a')


def long_name(raw, block, length):
    """BLOCK's stored name length byte set to LENGTH, the bytes past the 30th filled, the checksum made right: a name
    longer than the field, as only a damaged or foreign disk holds it."""
    raw[block * 512 + 0x1B0] = length
    for i in range(30, length):
        raw[block * 512 + 0x1B1 + i] = 0x58
    seal(raw, block)


class FalseClean(unittest.TestCase):
    """The check finds what the reader would refuse, and the names past what the field holds."""

    def test_each_ofs_block_holds_what_its_place_says(self):
        disk = AdfImage.create('Len', 'ofs', when=WHEN)
        disk.add_file('two.bin', log_bytes(976), when=WHEN)
        self.assertEqual(disk.check(), [])
        data, _ext = disk._file_blocks(disk.stat('two.bin').block)
        self.assertEqual(len(data), 2)
        raw = bytearray(disk.data)
        for b, size in zip(data, (489, 487)):          # the sum is still 976
            struct.pack_into('>I', raw, b * 512 + 12, size)
            seal(raw, b)
        hurt = AdfImage(bytes(raw), False)
        problems = hurt.check()
        self.assertTrue(any('says it holds 489 bytes' in p for p in problems), problems)
        self.assertTrue(any('says it holds 487 bytes' in p for p in problems), problems)
        with self.assertRaises(AdfError):
            hurt.read_file('two.bin')

    def test_30_and_31_character_volume_names(self):
        thirty = 'V' * 30
        disk = AdfImage.create(thirty, when=WHEN)
        self.assertEqual(AdfImage(bytes(disk.data), False).volume_name(), thirty)
        self.assertEqual(disk.check(), [])
        with self.assertRaises(AdfError):
            AdfImage.create('V' * 31)
        raw = bytearray(disk.data)
        long_name(raw, 880, 31)
        problems = AdfImage(bytes(raw), False).check()
        self.assertTrue(any(p.startswith('the volume name: a name of 31 characters') for p in problems), problems)

    def test_30_and_31_character_file_and_folder_names(self):
        disk = AdfImage.create('Names', 'ofs', when=WHEN)
        disk.mkdir('d' * 30, when=WHEN)
        disk.add_file('d' * 30 + '/' + 'f' * 30, b'thirty', when=WHEN)
        for bad in (lambda: disk.mkdir('e' * 31), lambda: disk.add_file('g' * 31, b'x'),
                    lambda: disk.add_file('d' * 30 + '/' + 'f' * 31, b'x')):
            with self.assertRaises(AdfError):
                bad()
        again = AdfImage(bytes(disk.data), False)
        self.assertEqual([e.path for e in again.walk()], ['d' * 30, 'd' * 30 + '/' + 'f' * 30])
        self.assertEqual(again.read_file('D' * 30 + '/' + 'F' * 30), b'thirty')
        self.assertEqual(again.check(), [])
        for path in ('d' * 30, 'd' * 30 + '/' + 'f' * 30):
            raw = bytearray(disk.data)
            long_name(raw, again.stat(path).block, 31)
            problems = AdfImage(bytes(raw), False).check()
            self.assertTrue(any('a name of 31 characters' in p for p in problems), (path, problems))

    def test_two_names_that_fold_to_one_in_a_folder(self):
        for fs, first, second in (('ofs', b'a.txt', b'A.TXT'), ('ffs-intl', '\xe4.txt'.encode('latin-1'),
                                                                  '\xc4.TXT'.encode('latin-1'))):
            disk = AdfImage.create('Twice', fs, when=WHEN)
            disk.add_file(first.decode('latin-1'), b'1', when=WHEN)
            disk.add_file('other.txt', b'2', when=WHEN)
            rename_raw(disk, 'other.txt', second)
            problems = AdfImage(bytes(disk.data), False).check()
            self.assertTrue(any('the same name as' in p for p in problems), (fs, problems))
        # without the international rules the two letters are two names
        disk = AdfImage.create('Two', 'ofs', when=WHEN)
        disk.add_file('\xe4.txt', b'1', when=WHEN)
        disk.add_file('\xc4.txt', b'2', when=WHEN)
        self.assertEqual(disk.check(), [])

    def test_a_comment_past_its_field(self):
        disk = AdfImage.create('Note', when=WHEN)
        disk.add_file('a.txt', b'1', comment='c' * 79, when=WHEN)
        self.assertEqual(disk.check(), [])
        raw = bytearray(disk.data)
        raw[disk.stat('a.txt').block * 512 + 0x148] = 80
        seal(raw, disk.stat('a.txt').block)
        self.assertTrue(any('a comment of 80' in p for p in AdfImage(bytes(raw), False).check()))


DAYS_1970_TO_1978 = 2922     # 8 years, two of them (1972, 1976) leap years


def utc_stamp(epoch):
    """The Amiga date of the whole Unix time EPOCH as the UTC clock reads it, by plain arithmetic (not the tool's own
    helper): days since 1 January 1978, minutes since midnight, ticks of 1/50 s."""
    days, rest = divmod(int(epoch), 86400)
    return days - DAYS_1970_TO_1978, rest // 60, rest % 60 * 50


@contextlib.contextmanager
def time_zone(tz):
    """The process's local time zone set to TZ (a POSIX TZ string) for the block, the earlier one put back after."""
    old = os.environ.get('TZ')
    os.environ['TZ'] = tz
    time.tzset()
    try:
        yield
    finally:
        if old is None:
            os.environ.pop('TZ', None)
        else:
            os.environ['TZ'] = old
        time.tzset()


def stamps_in(raw):
    """Every date an image's root and entry headers carry, read from the raw words: {(days, minutes, ticks)}."""
    disk = AdfImage(raw, False)
    root = struct.unpack('>128I', raw[disk.root * 512:(disk.root + 1) * 512])
    found = {root[105:108], root[118:121], root[121:124]}
    for e in disk.walk():
        found.add(struct.unpack('>128I', raw[e.block * 512:(e.block + 1) * 512])[105:108])
    return found


class Repeatable(unittest.TestCase):
    """create --date --from gives the same image byte for byte, whatever the clock says and in every time zone."""

    def source(self, tmp):
        src = Path(tmp) / 'src'
        (src / 'awdbg' / 'routes').mkdir(parents=True)
        (src / 'awdbg' / 'routes' / 'balmora.awdbg').write_bytes(script_bytes(4000))
        (src / 'readme.txt').write_bytes(b'notes\n')
        for i, p in enumerate(sorted(src.rglob('*'))):        # mtimes of their own, which --date overrides
            os.utime(str(p), (1500000000 + 777 * i, 1500000000 + 777 * i))
        return src

    def test_the_same_folder_and_date_give_the_same_bytes_at_any_wall_time(self):
        fixed = 1798000000
        with tempfile.TemporaryDirectory() as tmp:
            src = self.source(tmp)
            images = []
            for wall in (1000000000.0, 1600000123.4):
                path = Path(tmp) / ('rep%d.adf' % len(images))
                with mock.patch.object(adf_image.time, 'time', return_value=wall):
                    code, text = run_cli('create', path, '--name', 'Rep', '--from', src, '--date', fixed)
                self.assertEqual(code, 0, text)
                images.append(path.read_bytes())
            self.assertEqual(hashlib.sha256(images[0]).hexdigest(), hashlib.sha256(images[1]).hexdigest())
            self.assertEqual(stamps_in(images[0]), {utc_stamp(fixed)})

    @unittest.skipUnless(hasattr(time, 'tzset'), 'the time zone is changed with time.tzset')
    def test_a_fixed_date_gives_one_image_in_every_time_zone(self):
        fixed = 1798000000
        self.assertEqual(utc_stamp(fixed), (17888, 266, 2000))   # 2026-12-23 04:26:40 UTC
        with tempfile.TemporaryDirectory() as tmp:
            src = self.source(tmp)
            images = {}
            for tz, hour in (('UTC0', 0), ('XST-8', 8)):        # UTC, and a zone 8 hours east of it
                with time_zone(tz):
                    self.assertEqual(time.localtime(0).tm_hour, hour, tz)     # the zone took effect
                    path = Path(tmp) / ('zone%d.adf' % hour)
                    code, text = run_cli('create', path, '--name', 'Zone', '--from', src, '--date', fixed)
                    self.assertEqual(code, 0, text)
                    images[tz] = path.read_bytes()
                    # a time that is not fixed (now, a file's own) is still written in the local zone
                    self.assertEqual(adf_image.amiga_date(float(fixed)), (17888, 266 + 60 * hour, 2000), tz)
            self.assertEqual(hashlib.sha256(images['UTC0']).hexdigest(), hashlib.sha256(images['XST-8']).hexdigest())
            for tz, raw in images.items():
                self.assertEqual(stamps_in(raw), {utc_stamp(fixed)}, tz)


class Layout(unittest.TestCase):
    def test_an_empty_disk_is_laid_out_as_amigados_keeps_it(self):
        for fs, dos in (('ofs', 0), ('ffs', 1), ('ofs-intl', 2), ('ffs-intl', 3)):
            disk = AdfImage.create('Logs', fs, when=WHEN)
            data = bytes(disk.data)
            self.assertEqual(len(data), 901120)
            self.assertEqual(data[:4], b'DOS' + bytes([dos]))
            self.assertEqual(struct.unpack('>I', data[8:12])[0], 880)
            self.assertNotEqual(struct.unpack('>I', data[4:8])[0], adf_image.boot_checksum(data[:1024]),
                                'a data floppy must not carry a valid boot checksum (it would be booted)')
            root = data[880 * 512:881 * 512]
            words = struct.unpack('>128I', root)
            self.assertEqual((words[0], words[3], words[127]), (2, 72, 1))
            self.assertEqual(sum(words) & 0xFFFFFFFF, 0)
            self.assertEqual(words[78], 0xFFFFFFFF)
            self.assertEqual(words[79], 881)
            self.assertEqual(words[124], 0, 'root word -4 is left 0')
            self.assertEqual(root[432:437], b'\x04Logs')
            self.assertEqual(words[105:108], adf_image.amiga_date(WHEN))
            # tools/amiga_fs.py's legacy root check passes it as it is, no normalizing needed
            from amiga_fs import legacy_root
            self.assertEqual(legacy_root(root, 0x444F5300 + dos), root)
            bitmap = struct.unpack('>128I', data[881 * 512:882 * 512])
            self.assertEqual(sum(bitmap) & 0xFFFFFFFF, 0)
            self.assertEqual(bitmap[1 + 27], 0xFFFF3FFF, 'blocks 880 and 881 used, the rest of that word free')
            self.assertEqual(bitmap[1 + 54], 0x3FFFFFFF, 'the last 2 bits of the last word are past the disk')
            self.assertEqual(bitmap[1 + 55:], (0,) * 72)
            self.assertEqual(disk.free_blocks(), 1756)
            self.assertEqual(disk.check(), [])

    def test_the_boot_block_names_the_root_of_its_own_medium(self):
        for hd, root in ((False, 880), (True, 1760)):
            for fs in ('ofs', 'ffs'):
                data = bytes(AdfImage.create('Root', fs, hd=hd, when=WHEN).data)
                self.assertEqual(struct.unpack('>I', data[8:12])[0], root, (hd, fs))
                self.assertEqual(struct.unpack('>128I', data[root * 512:(root + 1) * 512])[127], 1)

    def test_hd_disk(self):
        disk = AdfImage.create('Big', 'ffs', hd=True, when=WHEN)
        self.assertEqual(len(disk.data), 1802240)
        self.assertEqual(disk.root, 1760)
        self.assertEqual(disk.free_blocks(), 3516)
        disk.add_file('a.bin', log_bytes(900 * 1024), when=WHEN)
        self.assertEqual(disk.read_file('a.bin'), log_bytes(900 * 1024))
        self.assertEqual(disk.check(), [])

    def test_hash_and_dates(self):
        self.assertEqual(adf_image.name_hash(b'f.txt', False), 69)    # amitools put f.txt in slot 69
        self.assertEqual(adf_image.name_hash(b'sub', False), 13)
        self.assertEqual(adf_image.name_hash(b'SUB', False), adf_image.name_hash(b'sub', False))
        self.assertNotEqual(adf_image.name_hash('\xe4b'.encode('latin-1'), False),
                            adf_image.name_hash('\xc4b'.encode('latin-1'), False))
        self.assertEqual(adf_image.name_hash('\xe4b'.encode('latin-1'), True),
                         adf_image.name_hash('\xc4b'.encode('latin-1'), True))
        epoch = time.mktime((1978, 1, 1, 0, 0, 0, 0, 0, -1))
        self.assertEqual(adf_image.amiga_date(epoch), (0, 0, 0))
        self.assertEqual(adf_image.amiga_date(epoch + 86400 * 3 + 3600 + 61.5), (3, 61, 75))
        self.assertEqual(adf_image.date_text((3, 61, 75)), '1978-01-04 01:01:01')

    def test_names(self):
        disk = AdfImage.create('N', when=WHEN)
        for bad in ('', 'x' * 31, 'a:b', 'tab\there', '\u20ac'):
            with self.assertRaises(AdfError, msg=bad):
                disk.add_file(bad, b'1')
        disk.add_file('x' * 30, b'thirty')
        self.assertEqual(disk.read_file('X' * 30), b'thirty')
        with self.assertRaises(AdfError):
            AdfImage.create('v:x')


class RoundTrip(unittest.TestCase):
    def test_a_60_kb_script_and_a_300_kb_log_byte_for_byte(self):
        script, log = script_bytes(), log_bytes()
        self.assertEqual((len(script), len(log)), (61440, 307200))
        with tempfile.TemporaryDirectory() as tmp:
            for fs in ('ofs', 'ffs'):
                disk = AdfImage.create('AWLOGS', fs, when=WHEN)
                disk.add_file('awdbg/macros/route_check.awdbg', script, when=WHEN)
                disk.add_file('logs/run1.log', log, when=WHEN)
                path = Path(tmp) / ('%s.adf' % fs)
                disk.save(path)
                again = AdfImage.open(path)
                self.assertFalse(again.writable)
                self.assertEqual(again.read_file('awdbg/macros/route_check.awdbg'), script)
                self.assertEqual(again.read_file('LOGS/RUN1.LOG'), log)
                self.assertEqual(again.check(), [])
                used = 1756 - again.free_blocks()
                self.assertEqual(used, 3 + adf_image.blocks_for(len(script), again.dos_type) +
                                 adf_image.blocks_for(len(log), again.dos_type))
                self.assertEqual([e.path for e in again.walk()],
                                 ['awdbg', 'awdbg/macros', 'awdbg/macros/route_check.awdbg', 'logs', 'logs/run1.log'])
                info = again.info()
                self.assertEqual((info['files'], info['folders'], info['file_bytes']), (2, 3, 61440 + 307200))

    def test_every_size_around_the_block_table_and_extension_edges(self):
        sizes = [0, 1, 487, 488, 489, 511, 512, 513, 488 * 72 - 1, 488 * 72, 488 * 72 + 1, 512 * 72, 512 * 72 + 1,
                 488 * 144, 488 * 144 + 1, 488 * 216 + 7]
        for fs in ('ofs', 'ffs'):
            disk = AdfImage.create('Edges', fs, when=WHEN)
            for i, size in enumerate(sizes):
                before = disk.free_blocks()
                disk.add_file('f%02d' % i, log_bytes(max(size, 256), seed=i)[:size], when=WHEN)
                self.assertEqual(before - disk.free_blocks(), adf_image.blocks_for(size, disk.dos_type), (fs, size))
            self.assertEqual(disk.check(), [])
            again = AdfImage(bytes(disk.data), False)
            for i, size in enumerate(sizes):
                self.assertEqual(again.read_file('f%02d' % i), log_bytes(max(size, 256), seed=i)[:size], (fs, size))
            self.assertEqual(again.check(), [])

    def test_a_crowded_folder_chains_and_removes(self):
        disk = AdfImage.create('Chains', 'ofs', when=WHEN)
        names = ['step%03d.awdbg' % i for i in range(150)]          # 150 entries in 72 buckets: chains
        for name in names:
            disk.add_file('awdbg/' + name, name.encode() * 3, when=WHEN)
        self.assertEqual(sorted(e.name for e in disk.listdir('awdbg')), sorted(names))
        self.assertEqual(disk.check(), [])
        free = disk.free_blocks()
        for name in names[::3]:
            disk.remove('awdbg/' + name)
        self.assertEqual(disk.free_blocks(), free + 2 * len(names[::3]))
        self.assertEqual(disk.check(), [])
        for i, name in enumerate(names):
            self.assertEqual(disk.exists('AWDBG/' + name.upper()), i % 3 != 0)
            if i % 3:
                self.assertEqual(disk.read_file('awdbg/' + name), name.encode() * 3)
        with self.assertRaises(AdfError):
            disk.remove('awdbg')                      # not empty
        for name in names:
            if disk.exists('awdbg/' + name):
                disk.remove('awdbg/' + name)
        disk.remove('awdbg')
        self.assertEqual(disk.free_blocks(), 1756)
        self.assertEqual(disk.check(), [])

    def test_international_names(self):
        for fs, same in (('ofs-intl', True), ('ofs', False)):
            disk = AdfImage.create('Intl', fs, when=WHEN)
            disk.add_file('\xe4rger.txt', b'1')
            self.assertEqual(disk.exists('\xc4RGER.TXT'), same, fs)
            self.assertTrue(disk.exists('\xe4RGER.TXT'))
            self.assertEqual(disk.check(), [])

    def test_replace_and_refuse(self):
        disk = AdfImage.create('Rep', 'ffs', when=WHEN)
        disk.add_file('a.log', log_bytes(5000))
        free = disk.free_blocks()
        with self.assertRaises(AdfError):
            disk.add_file('a.log', b'again')
        disk.add_file('a.log', b'short', replace=True)
        self.assertEqual(disk.read_file('a.log'), b'short')
        self.assertEqual(disk.free_blocks(), free + adf_image.blocks_for(5000, 1) - adf_image.blocks_for(5, 1))
        disk.mkdir('d')
        with self.assertRaises(AdfError):
            disk.add_file('d', b'x', replace=True)    # a folder is never written over
        with self.assertRaises(AdfError):
            disk.add_file('a.log/inner', b'x')        # a file is no folder
        self.assertEqual(disk.check(), [])

    def test_a_full_disk_refuses_before_a_block_changes(self):
        for fs in ('ofs', 'ffs'):
            disk = AdfImage.create('Full', fs, when=WHEN)
            per = adf_image.OFS_PAYLOAD if fs == 'ofs' else adf_image.BLOCK
            # the largest file that fits: its header and extension blocks counted
            size = 0
            while adf_image.blocks_for(size + per, disk.dos_type) <= disk.free_blocks():
                size += per
            before = bytes(disk.data)
            with self.assertRaises(DiskFull) as caught:
                disk.add_file('big.bin', log_bytes(size + per + 1), when=WHEN)
            self.assertEqual(bytes(disk.data), before)
            self.assertIn('needs', str(caught.exception))
            disk.add_file('big.bin', log_bytes(size), when=WHEN)
            self.assertEqual(disk.read_file('big.bin'), log_bytes(size))
            # at most the one block a next extension block would have needed is left
            self.assertIn(disk.free_blocks(), (0, 1), fs)
            with self.assertRaises(DiskFull):
                disk.mkdir('one/more')
            self.assertEqual(disk.check(), [])

    def test_an_existing_image_opens_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'r.adf'
            AdfImage.create('RO', when=WHEN).save(path)
            before = path.read_bytes()
            disk = AdfImage.open(path)
            for change in (lambda: disk.add_file('x', b'1'), lambda: disk.mkdir('d'), lambda: disk.remove('x')):
                with self.assertRaisesRegex(AdfError, 'read-only'):
                    change()
            self.assertEqual(path.read_bytes(), before)

    def test_damage_is_found(self):
        disk = AdfImage.create('Dmg', 'ofs', when=WHEN)
        disk.add_file('a.txt', log_bytes(2000), when=WHEN)
        disk.add_file('b.txt', b'kept', when=WHEN)
        self.assertEqual(AdfImage(bytes(disk.data), False).check(), [], 'the bytes are a whole image after a change')
        header = disk.stat('a.txt').block
        data, _ext = disk._file_blocks(header)
        raw = bytearray(disk.data)
        raw[data[1] * 512 + 100] ^= 0xFF                       # one byte of a data block
        hurt = AdfImage(bytes(raw), False)
        self.assertTrue(any('bad checksum' in p for p in hurt.check()))
        with self.assertRaisesRegex(AdfError, 'checksum'):
            hurt.read_file('a.txt')
        self.assertEqual(hurt.read_file('b.txt'), b'kept')
        raw = bytearray(disk.data)
        word = struct.unpack('>I', raw[881 * 512 + 4:881 * 512 + 8])[0]
        struct.pack_into('>I', raw, 881 * 512 + 4, word ^ 1)  # block 2 marked used, belonging to nothing
        lost = AdfImage(bytes(raw), False)
        self.assertTrue(any('belongs to nothing' in p for p in lost.check()))
        with self.assertRaises(NotAnImage):
            AdfImage(b'\0' * 901120, False)
        with self.assertRaises(NotAnImage):
            AdfImage(b'DOS\0' + b'\0' * 1000, False)


@unittest.skipUnless(AMITOOLS and XDFTOOL, 'needs amitools (xdftool)')
class AgainstAmitools(unittest.TestCase):
    """The second reader: tools/ffs_readback.py (amitools' reader) and amitools' validator on these images, and
    amitools' own images read by this one."""

    def validate(self, path):
        from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
        from amitools.fs.validate.Log import Log
        from amitools.fs.validate.Validator import Validator
        dev = BlkDevFactory().open(str(path), read_only=True)
        try:
            v = Validator(dev, Log.WARN)
            boot_ok, _bootable = v.scan_boot()
            self.assertTrue(boot_ok)
            self.assertTrue(v.scan_root())
            v.scan_dir_tree()
            v.scan_files()
            v.scan_bitmap()
            return v.get_summary(), [str(e) for e in v.log.entries]
        finally:
            dev.close()

    def test_this_writer_read_by_ffs_readback_and_passed_by_the_validator(self):
        import ffs_readback
        script, log = script_bytes(), log_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'src'
            (src / 'awdbg').mkdir(parents=True)
            (src / 'awdbg' / 'route_check.awdbg').write_bytes(script)
            (src / 'run1.log').write_bytes(log)
            for fs in ('ofs', 'ffs', 'ofs-intl', 'ffs-intl'):
                disk = AdfImage.create('AWLOGS', fs, when=WHEN)
                disk.add_tree(src)
                for i in range(90):                   # chains in the root's table
                    disk.add_file('n%02d.txt' % i, b'%d' % i, when=WHEN)
                path = Path(tmp) / ('%s.adf' % fs)
                disk.save(path)
                pairs = [(src / 'awdbg' / 'route_check.awdbg', 'awdbg/route_check.awdbg'), (src / 'run1.log', 'run1.log')]
                files, _nodes, mismatch = ffs_readback.read_back(path, pairs)
                self.assertIsNone(mismatch, fs)
                self.assertEqual([f['sha256'] for f in files],
                                 [hashlib.sha256(script).hexdigest(), hashlib.sha256(log).hexdigest()])
                (errors, warnings), entries = self.validate(path)
                self.assertEqual((errors, warnings), (0, 0), (fs, entries))

    def test_hd_and_dd_root_field_as_amitools_reads_it(self):
        import ffs_readback
        from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
        from amitools.fs.block.BootBlock import BootBlock
        log = log_bytes(700 * 1024)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'big.log'
            src.write_bytes(log)
            for hd, root in ((False, 880), (True, 1760)):
                disk = AdfImage.create('Media', 'ffs', hd=hd, when=WHEN)
                disk.add_file('big.log', log, when=WHEN)
                path = Path(tmp) / ('m%d.adf' % root)
                disk.save(path)
                dev = BlkDevFactory().open(str(path), read_only=True)
                try:
                    self.assertEqual(dev.num_blocks, 2 * root)
                    boot = BootBlock(dev)
                    boot.read()
                    self.assertEqual((boot.got_root_blk, boot.calc_root_blk), (root, root), hd)
                finally:
                    dev.close()
                (errors, warnings), entries = self.validate(path)
                self.assertEqual((errors, warnings), (0, 0), (hd, entries))
                files, _nodes, mismatch = ffs_readback.read_back(path, [(src, 'big.log')])
                self.assertIsNone(mismatch, hd)
                self.assertEqual(files[0]['sha256'], hashlib.sha256(log).hexdigest())

    def test_amitools_images_read_here(self):
        script, log = script_bytes(), log_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'a.awdbg', Path(tmp) / 'b.log'
            a.write_bytes(script)
            b.write_bytes(log)
            for fs in ('ofs', 'ffs'):
                path = Path(tmp) / ('ami-%s.adf' % fs)
                import subprocess
                subprocess.run([XDFTOOL, str(path), 'create', '+', 'format', 'Made', fs, '+', 'makedir', 'awdbg',
                                '+', 'write', str(a), 'awdbg/a.awdbg', '+', 'write', str(b), 'b.log'],
                               check=True, capture_output=True)
                disk = AdfImage.open(path)
                self.assertEqual(disk.volume_name(), 'Made')
                self.assertEqual(disk.read_file('awdbg/a.awdbg'), script)
                self.assertEqual(disk.read_file('b.log'), log)
                self.assertEqual(disk.check(), [], fs)
                # and a file this writer adds to amitools' image reads back through amitools (saved as a new image:
                # a save over amitools' own file is held in this snapshot)
                writable = AdfImage.open(path, writable=True)
                writable.add_file('awdbg/c.awdbg', script[:1000], when=WHEN)
                added = Path(tmp) / ('added-%s.adf' % fs)
                writable.save(added)
                (errors, warnings), entries = self.validate(added)
                self.assertEqual((errors, warnings), (0, 0), (fs, entries))
                out = Path(tmp) / ('read-%s.bin' % fs)
                subprocess.run([XDFTOOL, str(added), 'read', 'awdbg/c.awdbg', str(out)], check=True,
                               capture_output=True)
                self.assertEqual(out.read_bytes(), script[:1000])

    def bootable(self, path):
        """amitools' own verdict: its validator calls a disk bootable when its boot block checksum is valid."""
        from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
        from amitools.fs.validate.Log import Log
        from amitools.fs.validate.Validator import Validator
        dev = BlkDevFactory().open(str(path), read_only=True)
        try:
            return Validator(dev, Log.WARN).scan_boot()[1]
        finally:
            dev.close()

    def test_amitools_boot_code_is_refused_and_cleaned_away(self):
        import subprocess
        log = game_log(20000, name='b')                     # an export at the top of the disk: DF0:b.log
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'b.log'
            src.write_bytes(log)
            for fs in ('ofs', 'ffs'):
                for code in ([], ['boot1x']):              # the 2.x/3.x install boot block, and the 1.x one
                    tag = '%s-%s' % (fs, code[0] if code else 'boot2x3x')
                    path = Path(tmp) / ('booted-%s.adf' % tag)
                    subprocess.run([XDFTOOL, str(path), 'create', '+', 'format', 'Booted', fs, '+', 'write',
                                    str(src), 'b.log', '+', 'boot', 'install'] + code, check=True, capture_output=True)
                    before = path.read_bytes()
                    self.assertTrue(self.bootable(path), tag)
                    self.assertEqual(len(adf_image.boot_code_findings(before)), 2, tag)
                    with self.assertRaises(adf_image.BootCode):
                        AdfImage.open(path)
                    self.assertEqual(run_cli('check', path)[0], 3, tag)
                    new = Path(tmp) / ('clean-%s.adf' % tag)
                    code_, text = run_cli('clean', path, new)
                    self.assertEqual(code_, 0, (tag, text))
                    self.assertEqual(path.read_bytes(), before, tag)
                    self.assertFalse(self.bootable(new), tag)
                    (errors, warnings), entries = self.validate(new)
                    self.assertEqual((errors, warnings), (0, 0), (tag, entries))
                    out = Path(tmp) / ('read-%s.log' % tag)
                    subprocess.run([XDFTOOL, str(new), 'read', 'b.log', str(out)], check=True, capture_output=True)
                    self.assertEqual(out.read_bytes(), log, tag)


def run_cli(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = adf_image.main([str(a) for a in args])
    return code, out.getvalue()


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.src = self.dir / 'src'
        (self.src / 'awdbg' / 'routes').mkdir(parents=True)
        (self.src / 'awdbg' / 'routes' / 'balmora.awdbg').write_bytes(script_bytes(4000))
        (self.src / 'readme.txt').write_bytes(b'scripts for the session\n')
        self.image = self.dir / 'scripts.adf'

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_list_check_extract(self):
        self.assertEqual(run_cli('create', self.image, '--name', 'AWSCRIPTS', '--from', self.src)[0], 0)
        code, text = run_cli('create', self.image, '--name', 'AWSCRIPTS')
        self.assertEqual(code, 1)
        self.assertIn('there already', text)
        code, text = run_cli('list', self.image, '--json')
        self.assertEqual(code, 0)
        self.assertEqual([r['path'] for r in json.loads(text)],
                         ['awdbg', 'awdbg/routes', 'awdbg/routes/balmora.awdbg', 'readme.txt'])
        self.assertEqual(run_cli('check', self.image)[0], 0)
        out = self.dir / 'out'
        self.assertEqual(run_cli('extract', self.image, out)[0], 0)
        self.assertEqual((out / 'awdbg' / 'routes' / 'balmora.awdbg').read_bytes(), script_bytes(4000))
        self.assertEqual(run_cli('extract', self.image, out)[0], 1)    # never over files that are there
        before = self.image.read_bytes()
        for write in ([], ['--write']):                    # held in this snapshot: refused, the image as it was
            code, text = run_cli('add', self.image, self.src / 'readme.txt', '--to', 'more', *write)
            self.assertEqual(code, 1, write)
            self.assertIn('held back in this snapshot', text)
            self.assertEqual(self.image.read_bytes(), before)
        with hold_lifted():                                # the route as it stays in the code
            code, text = run_cli('add', self.image, self.src / 'readme.txt', '--to', 'more')
            self.assertEqual(code, 1)
            self.assertIn('read-only', text)
            self.assertEqual(self.image.read_bytes(), before)
            self.assertEqual(run_cli('add', self.image, self.src / 'readme.txt', '--to', 'more', '--write')[0], 0)
        self.assertEqual(AdfImage.open(self.image).read_file('more/readme.txt'), b'scripts for the session\n')
        self.assertEqual(run_cli('check', self.dir / 'src' / 'readme.txt')[0], 2)   # not an image

    def test_session_copy_is_writable_and_names_its_lines(self):
        run_cli('create', self.image, '--name', 'AWSCRIPTS', '--from', self.src)
        os.chmod(str(self.image), 0o444)                  # a read-only source still gives a writable copy
        code, text = run_cli('session', self.image, '--dir', self.dir / 'run', '--as', '/run/floppy/scripts.adf',
                             '--json')
        self.assertEqual(code, 0)
        result = json.loads(text)
        copy = Path(result['copy'])
        self.assertEqual(copy.read_bytes(), self.image.read_bytes())
        self.assertTrue(os.stat(str(copy)).st_mode & stat.S_IWUSR)
        self.assertEqual(result['fs_uae'], ['floppy_drive_0 = /run/floppy/scripts.adf', 'writable_floppy_images = 1'])
        self.assertEqual(result['amiberry'], ['floppy0=/run/floppy/scripts.adf', 'floppy0type=0', 'floppy0wp=false'])
        self.assertEqual(run_cli('session', self.image, '--dir', self.dir / 'run')[0], 1)   # not over the copy
        os.chmod(str(self.image), 0o644)
        # a damaged image gets no session copy
        raw = bytearray(self.image.read_bytes())
        raw[880 * 512 + 40] ^= 1
        bad = self.dir / 'bad.adf'
        bad.write_bytes(bytes(raw))
        code, text = run_cli('session', bad, '--dir', self.dir / 'run2')
        self.assertEqual(code, 1)
        self.assertIn('damaged', text)
        self.assertFalse((self.dir / 'run2' / 'bad.adf').exists())
        hd = adf_image.session_copy(self.write_hd(), self.dir / 'run3')
        self.assertEqual(hd['amiberry'][1], 'floppy0type=1')

    def write_hd(self):
        path = self.dir / 'hd.adf'
        AdfImage.create('HD', 'ffs', hd=True, when=WHEN).save(path)
        return path

    def test_pull_takes_a_written_floppy_apart(self):
        log = log_bytes()
        disk = AdfImage.create('AWLOGS', 'ofs', when=WHEN)
        disk.add_file('console.txt', b'] dbg logtofile run1\n', when=WHEN)
        disk.add_file('logs/run1.log', log, when=WHEN)
        disk.add_file('logs/run1/frames.csv', b'second,fps\n1,20\n', when=WHEN)
        disk.mkdir('shots')
        disk.save(self.image)
        out = self.dir / 'pulled'
        code, text = run_cli('pull', self.image, out)
        self.assertEqual(code, 0, text)
        self.assertEqual((out / 'logs' / 'run1.log').read_bytes(), log)
        self.assertTrue((out / 'shots').is_dir())
        receipt = json.loads((out / 'PULL.json').read_text(encoding='utf-8'))
        self.assertTrue(receipt['ok'])
        self.assertEqual(receipt['volume'], 'AWLOGS')
        self.assertEqual(receipt['image_sha256'], hashlib.sha256(self.image.read_bytes()).hexdigest())
        self.assertEqual({f['path']: f['sha256'] for f in receipt['files']}['logs/run1.log'],
                         hashlib.sha256(log).hexdigest())
        self.assertEqual(run_cli('pull', self.image, out)[0], 1)     # never into a folder holding files
        # a damaged file: the rest still pulled, the receipt says what and the exit is 1
        header = AdfImage.open(self.image).stat('logs/run1.log').block
        data, _ext = AdfImage.open(self.image)._file_blocks(header)
        raw = bytearray(self.image.read_bytes())
        raw[data[3] * 512 + 200] ^= 0x10
        hurt = self.dir / 'hurt.adf'
        hurt.write_bytes(bytes(raw))
        receipt = adf_image.pull(hurt, self.dir / 'pulled2')
        self.assertFalse(receipt['ok'])
        self.assertEqual([u['path'] for u in receipt['unread']], ['logs/run1.log'])
        self.assertEqual((self.dir / 'pulled2' / 'console.txt').read_bytes(), b'] dbg logtofile run1\n')
        self.assertTrue(receipt['problems'])
        self.assertEqual(run_cli('pull', hurt, self.dir / 'pulled3')[0], 1)


PROGRAM = b'\x00\x00\x03\xf3' + bytes(8) + struct.pack('>III', 0, 0, 0) + b'\x00\x00\x03\xe9' + bytes(64)


def exchange_disk(fs='ofs'):
    """A disk of what the game itself reads and writes: saves in a character's folder and a named file, scripts
    (.awdbg and .txt, the editor's copy), the three exports, a segment's log and tables, and the game's folders."""
    disk = AdfImage.create('AWX', fs, when=WHEN)
    disk.add_file('saves/p1234abcd/m00a.aws', game_save(), when=WHEN)
    disk.add_file('saves/p1234abcd/a16b.aws', game_save(magic=b'AWS1', size=2936), when=WHEN)
    disk.add_file('saves/p1234abcd/name.txt', b'Nerevar Indoril', when=WHEN)
    disk.add_file('saves/files/run-12.aws', game_save(profile=0x00000077), when=WHEN)
    disk.add_file('awdbg/route.awdbg', script_bytes(3000), when=WHEN)
    disk.add_file('awdbg/routes/seyda.TXT', b'# from the dock\r\ndbg hud on\r\nwait\t2\r\n', when=WHEN)
    disk.add_file('awdbg/routes/aw-edit.old', b'dbg hud on\n', when=WHEN)
    disk.add_file('trip.txt', b'dbg hud on\n', when=WHEN)
    disk.add_file('trip.log', game_log(5000, name='trip'), when=WHEN)
    disk.add_file('trip-f.csv', game_table('frames'), when=WHEN)
    disk.add_file('trip-c.csv', game_table('combat', rows=0), when=WHEN)
    disk.add_file('aw-export.tmp', game_table('combat', rows=1), when=WHEN)
    disk.add_file('logs/trip.log', game_log(3000, name='trip'), when=WHEN)
    disk.add_file('logs/trip/frames.csv', game_table('frames', rows=5), when=WHEN)
    disk.add_file('logs/trip/combat.csv', game_table('combat'), when=WHEN)
    disk.mkdir('shots/trip', when=WHEN)
    return disk


def judged(path):
    """{entry path: (passed, why)} of contents' receipt for the image PATH."""
    return {r['path']: (r['passed'], r['why']) for r in adf_image.contents(path)['entries']}


class ContentCheck(unittest.TestCase):
    """The content check, apart from the boot block (ADF-BOOTBLOCK-GUARD-77): what passes, on its name and its bytes;
    everything else named unexpected; clean leaves it out and names it, --keep-unexpected carries it and names it; the
    original only read."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def image(self, disk, name='disk.adf', boot=False):
        path = self.root / name
        path.write_bytes(with_boot(bytes(disk.data)) if boot else bytes(disk.data))
        return path

    def assert_unexpected(self, found, path, *words):
        self.assertIn(path, found)
        passed, why = found[path]
        self.assertFalse(passed, (path, why))
        for word in words:
            self.assertIn(word, why, path)

    def test_the_games_own_files_pass(self):
        for fs in ('ofs', 'ffs-intl'):
            with self.subTest(fs=fs):
                source = self.image(exchange_disk(fs), '%s.adf' % fs)
                before = source.read_bytes()
                code, text = run_cli('contents', source)
                self.assertEqual(code, 0, text)
                self.assertNotIn('UNEXPECTED', text)
                receipt = json.loads(run_cli('contents', source, '--json')[1])
                self.assertEqual(receipt['format'], 'AWCONTENTS1')
                self.assertTrue(receipt['ok'])
                kinds = {r['path']: r['what'] for r in receipt['entries']}
                self.assertEqual(kinds['saves/p1234abcd/m00a.aws'], 'save')
                self.assertEqual(kinds['saves/files/run-12.aws'], 'save')
                self.assertEqual(kinds['awdbg/routes/seyda.TXT'], 'script')
                self.assertEqual(kinds['trip.txt'], 'script')
                self.assertEqual(kinds['awdbg/routes/aw-edit.old'], 'editor file')
                self.assertEqual(kinds['trip.log'], 'export log')
                self.assertEqual(kinds['trip-f.csv'], 'export frames')
                self.assertEqual(kinds['trip-c.csv'], 'export combat')
                self.assertEqual(kinds['aw-export.tmp'], 'export scratch')
                self.assertEqual(kinds['logs/trip/frames.csv'], 'segment frames table')
                self.assertEqual(kinds['shots/trip'], 'folder')
                new = self.root / ('%s-clean.adf' % fs)
                code, text = run_cli('clean', source, new)
                self.assertEqual(code, 0, text)
                self.assertIn('every entry passed the content check', text)
                same_entries(self, AdfImage.open(source), AdfImage.open(new), fs)
                self.assertEqual(source.read_bytes(), before)

    def test_a_program_beside_a_save_and_a_script_is_unexpected_and_left_out(self):
        disk = AdfImage.create('AWX', 'ofs', when=WHEN)
        disk.add_file('saves/p1234abcd/m00a.aws', game_save(), when=WHEN)
        disk.add_file('awdbg/route.awdbg', script_bytes(3000), when=WHEN)
        disk.add_file('Install', PROGRAM, when=WHEN, protect=0)
        disk.add_file('c/Dir', PROGRAM, when=WHEN)
        source = self.image(disk)
        os.chmod(str(source), 0o444)                           # only read: a read-only image is enough
        self.addCleanup(os.chmod, str(source), 0o644)
        before = source.read_bytes()
        code, text = run_cli('contents', source)
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        self.assertIn('UNEXPECTED Install (%d bytes): an AmigaDOS program' % len(PROGRAM), text)
        self.assertIn('UNEXPECTED c/ (folder)', text)
        self.assertIn('UNEXPECTED c/Dir (%d bytes): an AmigaDOS program' % len(PROGRAM), text)
        self.assertIn('PASS saves/p1234abcd/m00a.aws (3000 bytes)', text)
        self.assertIn('PASS awdbg/route.awdbg (3000 bytes)', text)
        receipt = json.loads(run_cli('contents', source, '--json')[1])
        self.assertEqual([r['path'] for r in receipt['unexpected']], ['c', 'c/Dir', 'Install'])
        self.assertFalse(receipt['ok'])
        new = self.root / 'clean.adf'
        code, text = run_cli('clean', source, new)
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        for line in ('LEFT OUT Install (%d bytes): an AmigaDOS program' % len(PROGRAM), 'LEFT OUT c/ (folder)',
                     'LEFT OUT c/Dir (%d bytes): it is inside the folder c, which is left out' % len(PROGRAM),
                     '3 entries left out as unexpected'):
            self.assertIn(line, text)
        cleaned = AdfImage.open(new)
        self.assertEqual([e.path for e in cleaned.walk()],
                         ['awdbg', 'awdbg/route.awdbg', 'saves', 'saves/p1234abcd', 'saves/p1234abcd/m00a.aws'])
        self.assertEqual(cleaned.read_file('saves/p1234abcd/m00a.aws'), game_save())
        self.assertEqual(cleaned.read_file('awdbg/route.awdbg'), script_bytes(3000))
        code, text = run_cli('clean', source, self.root / 'clean2.adf', '--json')
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        receipt = json.loads(text)
        self.assertEqual([(r['path'], r['size']) for r in receipt['left_out']],
                         [('c', 0), ('c/Dir', len(PROGRAM)), ('Install', len(PROGRAM))])
        self.assertIn('AmigaDOS program', receipt['left_out'][2]['why'])
        self.assertEqual(receipt['kept_unexpected'], [])
        self.assertFalse(receipt['ok'])
        self.assertEqual(source.read_bytes(), before)

    def test_keep_unexpected_carries_it_across_and_names_it(self):
        disk = AdfImage.create('AWX', 'ffs', when=WHEN)
        disk.add_file('awdbg/route.txt', b'dbg hud on\n', when=WHEN)
        disk.add_file('Install', PROGRAM, when=WHEN, protect=0, comment='from elsewhere')
        source = self.image(disk, boot=True)                   # boot code too: clean's copy has none
        before = source.read_bytes()
        new = self.root / 'kept.adf'
        code, text = run_cli('clean', source, new, '--keep-unexpected')
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        self.assertIn('KEPT UNEXPECTED Install (%d bytes): an AmigaDOS program' % len(PROGRAM), text)
        self.assertIn('1 unexpected entries kept, as asked', text)
        self.assertNotIn('LEFT OUT', text)
        kept = AdfImage.open(new)
        self.assertEqual(kept.read_file('Install'), PROGRAM)
        self.assertEqual(kept.stat('Install').comment, 'from elsewhere')
        same_entries(self, AdfImage(before, False, allow_boot_code=True), kept, 'kept')
        self.assertEqual(kept.boot_findings(), [])
        receipt = json.loads(run_cli('clean', source, self.root / 'kept2.adf', '--keep-unexpected', '--json')[1])
        self.assertEqual([r['path'] for r in receipt['kept_unexpected']], ['Install'])
        self.assertEqual(receipt['left_out'], [])
        self.assertTrue(receipt['keep_unexpected'])
        self.assertFalse(receipt['ok'])
        self.assertEqual(source.read_bytes(), before)

    def test_a_path_no_game_script_can_name(self):
        disk = AdfImage.create('AWX', 'ofs', when=WHEN)
        disk.add_file('awdbg/fine.awdbg', b'wait 1\n', when=WHEN)
        disk.add_file('up/route.awdbg', b'wait 1\n', when=WHEN)
        disk.add_file('dots.awdbg', b'wait 1\n', when=WHEN)
        disk.add_file('dot.awdbg', b'wait 1\n', when=WHEN)
        disk.add_file('semi.txt', b'wait 1\n', when=WHEN)
        long_path = '/'.join(['f%029d' % i for i in range(4)] + ['x.awdbg'])     # 4 + 131 characters with DF0:
        disk.add_file(long_path, b'wait 1\n', when=WHEN)
        rename_raw(disk, 'up', b'..')                       # a folder named "..": ../route.awdbg
        rename_raw(disk, 'dots.awdbg', b'up..route.awdbg')
        rename_raw(disk, 'dot.awdbg', b'.hidden.awdbg')
        rename_raw(disk, 'semi.txt', b'a;b.txt')
        self.assertEqual(disk.check(), [])
        source = self.image(disk)
        found = judged(source)
        self.assertTrue(found['awdbg/fine.awdbg'][0])
        self.assert_unexpected(found, '..', 'a folder the game cannot name', '".."')
        self.assert_unexpected(found, '../route.awdbg', 'a script the game cannot name', '".."')
        self.assert_unexpected(found, 'up..route.awdbg', '".."')
        self.assert_unexpected(found, '.hidden.awdbg', 'starts with a dot')
        self.assert_unexpected(found, 'a;b.txt', "holds ';'")
        self.assert_unexpected(found, long_path, 'over 127')
        new = self.root / 'clean.adf'
        code, text = run_cli('clean', source, new)
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        self.assertIn('LEFT OUT ../route.awdbg (7 bytes): it is inside the folder .., which is left out', text)
        self.assertIn('LEFT OUT up..route.awdbg (7 bytes)', text)
        self.assertEqual([e.path for e in AdfImage.open(new).walk()], ['awdbg', 'awdbg/fine.awdbg'])

    def test_a_save_with_a_wrong_header_or_place(self):
        good = game_save()
        broken = bytearray(good)
        broken[2000] ^= 0x40                                   # one bit: the checksum no longer matches
        cases = {
            'saves/p1234abcd/m00a.aws': (b'AWS9' + good[4:], 'AWS1 to AWS4'),
            'saves/p1234abcd/m00b.aws': (b'XYZ4' + good[4:], 'AWS1 to AWS4'),
            'saves/p1234abcd/m01a.aws': (good[:2999], 'its length field'),
            'saves/p1234abcd/m01b.aws': (bytes(broken), 'checksum'),
            'saves/p1234abcd/m02a.aws': (sealed_save(good[:700]), '700 bytes'),
            'saves/p1234abcd/m02b.aws': (game_save(profile=0x1234abce), 'p1234abce, not of p1234abcd'),
            'saves/p1234abcd/m03a.aws': (game_save(name=b''), 'its name is empty'),
            'saves/p1234abcd/m03b.aws': (game_save(level=0), 'level is below 1'),
            'saves/p1234abcd/m04a.aws': (sealed_save(good[:688] + struct.pack('<f', float('nan')) + good[692:]),
                                         'not a finite number'),
            'saves/p1234abcd/m04b.aws': (sealed_save(good[:132] + struct.pack('<f', 2e6) + good[136:]),
                                         'out of the codec\'s range'),
            'saves/p1234abcd/a01a.aws': (sealed_save(good[:756] + struct.pack('<i', 33) + good[760:]),
                                         'names 33 values'),
            'saves/p1234abcd/a01b.aws': (sealed_save(good[:12] + bytes(4) + good[16:]), 'generation'),
            'saves/p1234abcd/a02a.aws': (sealed_save(good[:52] + b'x' * 16 + good[68:]), 'place field'),
        }
        disk = AdfImage.create('AWX', 'ffs', when=WHEN)
        for path, (data, _why) in cases.items():
            disk.add_file(path, data, when=WHEN)
        for version in (b'AWS1', b'AWS2', b'AWS3'):         # every format of the codec passes
            disk.add_file('saves/files/v%s.aws' % version.decode()[3], game_save(magic=version), when=WHEN)
        # a save where the game keeps none, or under a name it does not give one
        for path in ('m00a.aws', 'awdbg/m00a.aws', 'saves/m00a.aws', 'saves/p1234abcd/m05a.aws',
                     'saves/p1234abcd/a17a.aws', 'saves/p00000000/m00a.aws', 'saves/p0000abcd/m00a.aws',
                     'saves/files/a.b.aws', 'saves/files/%s.aws' % ('n' * 25)):
            disk.add_file(path, good, when=WHEN)
        rename_raw(disk, 'saves/p0000abcd', b'P0000ABCD')    # the load menu takes the folder in lower case only
        source = self.image(disk)
        found = judged(source)
        for path, (_data, why) in cases.items():
            self.assert_unexpected(found, path, why)
        for version in '123':
            self.assertTrue(found['saves/files/v%s.aws' % version][0], found['saves/files/v%s.aws' % version])
        for path in ('m00a.aws', 'awdbg/m00a.aws', 'saves/m00a.aws', 'saves/p1234abcd/m05a.aws',
                     'saves/p1234abcd/a17a.aws', 'saves/p00000000/m00a.aws', 'saves/P0000ABCD/m00a.aws',
                     'saves/files/a.b.aws', 'saves/files/%s.aws' % ('n' * 25)):
            self.assert_unexpected(found, path, 'a save outside the game\'s save folders')
        for folder in ('saves/P0000ABCD', 'saves/p00000000'):
            self.assert_unexpected(found, folder, 'a folder the game neither makes nor reads')
        code, text = run_cli('clean', source, self.root / 'clean.adf')
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        self.assertIn('LEFT OUT saves/p1234abcd/m00a.aws (3000 bytes): its header', text)
        self.assertEqual(sorted(e.path for e in AdfImage.open(self.root / 'clean.adf').walk() if e.kind == 'file'),
                         ['saves/files/v1.aws', 'saves/files/v2.aws', 'saves/files/v3.aws'])

    def test_a_script_with_binary_bytes(self):
        cases = {
            'nul.awdbg': (b'wait 1\n\0wait 2\n', 'byte 7 is 0x00'),
            'ctrl.txt': (b'wait 1\n\x01', 'byte 7 is 0x01'),
            'cr.awdbg': (b'wait 1\rwait 2\n', 'byte 6 is 0x0d'),
            'c1.txt': (b'say \x85\n', 'byte 4 is 0x85'),
            'del.awdbg': (b'say \x7f\n', 'byte 4 is 0x7f'),
            'program.awdbg': (PROGRAM, 'byte 0 is 0x00'),
            'long.awdbg': (b'#' * 256 + b'\n', 'line 1 has 256 characters'),
            'big.txt': (script_bytes(65537), '65537 bytes, over the 65536'),
            'aw-edit.new': (b'wait 1\n\x02', 'byte 7 is 0x02'),
        }
        passing = {
            'edge.awdbg': b'#' * 255 + b'\r\n' + b'#' * 255,      # a line of 255, with CR LF and at the end
            'full.txt': script_bytes(65536),
            'latin.txt': 'say h\xe4lsning\t\xff\n'.encode('latin-1'),
            'empty.txt': b'',
        }
        disk = AdfImage.create('AWX', 'ofs', when=WHEN)
        for name, (data, _why) in cases.items():
            disk.add_file('awdbg/' + name, data, when=WHEN)
        for name, data in passing.items():
            disk.add_file('awdbg/' + name, data, when=WHEN)
        source = self.image(disk)
        found = judged(source)
        for name, (_data, why) in cases.items():
            self.assert_unexpected(found, 'awdbg/' + name, why)
        for name in passing:
            self.assertTrue(found['awdbg/' + name][0], found['awdbg/' + name])
        code, text = run_cli('clean', source, self.root / 'clean.adf', '--json')
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED)
        self.assertEqual(sorted(r['path'] for r in json.loads(text)['left_out']),
                         sorted('awdbg/' + name for name in cases))

    def test_a_txt_script_passes(self):
        disk = AdfImage.create('AWX', 'ofs', when=WHEN)
        disk.add_file('route.txt', b'dbg hud on\nwait 2\n', when=WHEN)
        disk.add_file('awdbg/routes/Balmora.TXT', b'# a route\r\ndbg hud on\r\n', when=WHEN)
        disk.add_file('notes/plan.txt', script_bytes(2000), when=WHEN)
        source = self.image(disk)
        code, text = run_cli('contents', source)
        self.assertEqual(code, 0, text)
        for path in ('route.txt', 'awdbg/routes/Balmora.TXT', 'notes/plan.txt'):
            self.assertIn('PASS %s (' % path, text)
        self.assertIn('PASS notes/ (folder): a folder holding a file that passes', text)
        self.assertEqual(run_cli('clean', source, self.root / 'clean.adf')[0], 0)

    def test_the_three_exports_pass_and_damaged_ones_do_not(self):
        frames, combat = game_table('frames'), game_table('combat')
        good = {
            'trip.log': game_log(4000, name='trip'),
            'trip-f.csv': frames,
            'trip-c.csv': combat,
            'Run_2-F.CSV': game_table('frames', rows=0),
            'logs/trip.log': game_log(2000, name='trip'),
            'logs/trip/frames.csv': frames,
            'logs/trip/combat.csv': combat,
        }
        bad = {
            'raw.log': (log_bytes(3000), 'does not start as the game\'s console log does'),
            'nul.log': (game_log(3000)[:100] + b'\0' + b'x\n', 'byte 100 is 0'),
            'swap-f.csv': (combat, 'not the game\'s header row of frames.csv'),
            'swap-c.csv': (frames, 'not the game\'s header row of combat.csv'),
            'short-f.csv': (frames + b'1.00,2,3\n', 'has 3 fields, the header 15'),
            'secs-c.csv': (combat + b','.join([b'12'] * 21) + b'\n', 'not the seconds'),
            'cut-f.csv': (frames[:-5], 'ends inside a row'),
            'quote-c.csv': (combat + b'1.00,"open\n', 'fields'),
            'logs/trip/fps.csv': (frames, 'not where or how the game names a log'),
            'x/trip.log': (game_log(1000), 'not where or how the game names a log'),
            'odd!.log': (game_log(1000), 'not where or how the game names a log'),
        }
        disk = AdfImage.create('AWX', 'ofs', when=WHEN)
        for path, data in good.items():
            disk.add_file(path, data, when=WHEN)
        for path, (data, _why) in bad.items():
            disk.add_file(path, data, when=WHEN)
        disk.add_file('awx/aw-export.tmp', frames, when=WHEN)      # the scratch file is the export's, at the top only
        source = self.image(disk)
        found = judged(source)
        for path in good:
            self.assertTrue(found[path][0], (path, found[path]))
        for path, (_data, why) in bad.items():
            self.assert_unexpected(found, path, why)
        self.assert_unexpected(found, 'awx/aw-export.tmp', 'not a kind')
        for scratch, passes in ((game_log(800), True), (frames, True), (combat, True), (b'half a copy', False)):
            one = AdfImage.create('AWX', 'ofs', when=WHEN)
            one.add_file('aw-export.tmp', scratch, when=WHEN)
            self.assertEqual(judged(self.image(one, 'scratch.adf'))['aw-export.tmp'][0], passes, scratch[:20])
        new = self.root / 'clean.adf'
        code, text = run_cli('clean', source, new)
        self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
        self.assertIn('LEFT OUT raw.log (3000 bytes): it does not start as the game\'s console log does', text)
        cleaned = AdfImage.open(new)
        for path, data in good.items():
            self.assertEqual(cleaned.read_file(path), data, path)
        self.assertFalse(cleaned.exists('raw.log'))

    def test_contents_exit_codes(self):
        source = self.image(exchange_disk())
        self.assertEqual(run_cli('contents', source)[0], 0)
        disk = exchange_disk()
        disk.add_file('Install', PROGRAM, when=WHEN)
        odd = self.image(disk, 'odd.adf')
        self.assertEqual(run_cli('contents', odd)[0], 4)
        raw = bytearray(source.read_bytes())
        raw[880 * 512 + 40] ^= 1                                    # the root's checksum broken
        hurt = self.root / 'hurt.adf'
        hurt.write_bytes(bytes(raw))
        code, text = run_cli('contents', hurt)
        self.assertEqual(code, 1, text)
        self.assertIn('PROBLEM ', text)
        notes = self.root / 'notes.txt'
        notes.write_bytes(b'not a disk')
        self.assertEqual(run_cli('contents', notes)[0], 2)
        # boot code is check's verdict (3); contents judges the files of such a disk and says so
        booted = self.image(exchange_disk(), 'booted.adf', boot=True)
        before = booted.read_bytes()
        code, text = run_cli('contents', booted)
        self.assertEqual(code, 0, text)
        self.assertIn('its boot block holds boot code: `check` refuses the disk (exit 3)', text)
        self.assertEqual(len(json.loads(run_cli('contents', booted, '--json')[1])['boot']), 2)
        self.assertEqual(run_cli('check', booted)[0], 3)
        self.assertEqual(run_cli('contents', self.image(disk, 'odd-booted.adf', boot=True))[0], 4)
        self.assertEqual(booted.read_bytes(), before)
        self.assertEqual(run_cli('check', source)[0], 0)           # check's exits are as they were
        self.assertEqual(run_cli('check', odd)[0], 0)               # a program is no boot code: contents' to name


def c_define(text, name):
    """The value of #define NAME in the C source TEXT, as written."""
    import re
    m = re.search(r'^#define\s+%s\s+(.+?)\s*(/\*.*)?$' % re.escape(name), text, re.M)
    return m.group(1) if m else None


def c_string(text, name):
    """The bytes of the string literals that #define NAME joins (its continuation lines included)."""
    import ast
    import re
    m = re.search(r'^#define\s+%s\s+((?:"(?:[^"\\]|\\.)*"\s*\\?\s*)+)' % re.escape(name), text, re.M)
    return b''.join(ast.literal_eval('b' + part) for part in re.findall(r'"(?:[^"\\]|\\.)*"', m.group(1)))


class ContentsRules(unittest.TestCase):
    """Every rule of the content check is the engine's: read again from its sources, so a change there fails here."""

    SRC = ROOT / 'engine' / 'aga' / 'src'

    def source(self, name):
        return (self.SRC / name).read_text(encoding='latin-1')

    def test_the_rules_are_the_engines(self):
        shotlog, script = self.source('aw_shotlog.c'), self.source('aw_scriptpath.h')
        self.assertEqual(int(c_define(self.source('aw_script.c'), 'SCRIPT_FILE_MAX')), adf_image.SCRIPT_FILE_MAX)
        self.assertEqual(int(c_define(self.source('aw_scripteditor.c'), 'LIMIT')), adf_image.SCRIPT_FILE_MAX)
        self.assertEqual(int(c_define(self.source('aw_exec_rules.h'), 'AW_EXEC_STEP_TEXT')), adf_image.SCRIPT_LINE_MAX)
        self.assertEqual(int(c_define(self.source('aw_shotlog.h'), 'AW_SHOTLOG_NAME')), adf_image.SHOT_NAME_MAX)
        self.assertEqual(c_string(shotlog, 'FRAMES_HEADER'), adf_image.FRAMES_HEADER)
        self.assertEqual(c_string(shotlog, 'COMBAT_HEADER'), adf_image.COMBAT_HEADER)
        self.assertIn('"=== Console log %s %s: "', shotlog)
        self.assertTrue(adf_image.LOG_FIRST == b'=== Console log ')
        # the export's scratch file at the top of DF0:, named by its own #define since the disk-change rules
        self.assertEqual(c_string(shotlog, 'EXPORT_SCRATCH'), adf_image.EXPORT_SCRATCH.encode('ascii'))
        self.assertIn('scratch="DF0:" EXPORT_SCRATCH', shotlog)
        for suffix, _kind in adf_image.EXPORT_SUFFIXES:
            self.assertIn('suffix="%s"' % suffix, shotlog)
        self.assertIn('place_add(out,size,"%.2f,",realtime-seg_start)', shotlog)    # the first column, the seconds
        for suffix in adf_image.SCRIPT_SUFFIXES:
            self.assertIn('"%s"' % suffix, script)
        self.assertIn('strchr("\\\\\\"*?#|;<>",*p)', script)
        self.assertEqual(adf_image.PATH_REFUSED, '\\"*?#|;<>')
        self.assertIn('strstr(path,"..")', script)
        self.assertIn(r'''*p=='.' && (p==path || p[-1]=='/' || p[-1]==':')''', script)
        self.assertEqual(int(c_define(self.source('quakedef.h'), 'MAX_OSPATH').split()[0]) - 1,
                         adf_image.VOLUME_PATH_MAX)
        editor = self.source('aw_scripteditor.c')
        for name in adf_image.EDITOR_FILES:
            self.assertIn('"%s"' % name, editor)

    def test_the_save_rules_are_the_engines(self):
        self.assertEqual(int(c_define(self.source('aw_save.h'), 'AW_SAVE_MAX_BYTES')), adf_image.SAVE_MAX_BYTES)
        listing_h = self.source('aw_savelist.h')
        self.assertEqual(int(c_define(listing_h, 'AW_SAVE_HEAD_FIXED')), adf_image.SAVE_HEAD_FIXED)
        self.assertEqual(int(c_define(listing_h, 'AW_SAVE_HEAD_VALUES')), adf_image.SAVE_HEAD_VALUES)
        self.assertEqual(float(c_define(listing_h, 'AW_SAVE_HEAD_PLACE_MAX').rstrip('f')), adf_image.SAVE_PLACE_MAX)
        rules = self.source('aw_savelist_rules.c')
        for field, at in adf_image.SAVE_AT.items():
            self.assertEqual(int(c_define(rules, 'AT_' + field.upper()).split()[0]), at, field)
        slot = self.source('aw_saveslot.h')
        self.assertEqual(int(c_define(slot, 'AW_SAVE_FILE_NAME_MAX')), adf_image.SAVE_FILE_NAME_MAX)
        self.assertIn('"saves/p%08lx/%c%02ld%c.aws"', slot)
        self.assertEqual(c_define(slot, 'AW_SAVE_SLOTS'), '21')            # m00 to m04, a01 to a16
        self.assertEqual(c_define(slot, 'AW_SAVE_AUTOSAVE_FIRST'), '5')
        self.assertIn('"saves/files"', slot)
        self.assertIn('memcmp(data,"AWS",3) || data[3]<\'1\' || data[3]>\'4\'', rules)
        save_c = self.source('aw_save.c')
        self.assertIn('"%s/name.txt"', save_c)
        self.assertIn('n=fread(name,1,%d,f)' % adf_image.SAVE_NAME_FILE_MAX, save_c)
        self.assertIn("if(strlen(entry)!=9 || entry[0]!='p')return 0;", save_c)
        slots = {'m%02d%s.aws' % (n, g) for n in range(5) for g in 'ab'} | {'a%02d%s.aws' % (n, g)
                                                                           for n in range(1, 17) for g in 'ab'}
        for name in slots | {'m05a.aws', 'a00a.aws', 'a17a.aws', 'm00c.aws', 'm0a.aws'}:
            self.assertEqual(bool(adf_image.SLOT_FILE.match(name)), name in slots, name)


class LateArrival(unittest.TestCase):
    """What takes a name while a writer works is never replaced (ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77). A create
    without --force looks at IMAGE before it makes the image and then publishes it only where nothing is
    (publish_new), with and without hard links: a disk another creator put there meanwhile (once add_tree has filled
    the image, or right before the image's bytes are written) keeps every byte, the create exits 1 with no "made"
    line and leaves nothing beside it, and a link or a folder that takes the name is neither replaced nor written
    through. A link at the name, a dangling one too, counts as there. --force is the explicit replacement and still
    replaces whole. A pull without --force makes its receipt only where nothing is, and a save in place reads the file
    again right before the move."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / 'src'
        (self.src / 'awdbg').mkdir(parents=True)
        (self.src / 'awdbg' / 'route.awdbg').write_bytes(script_bytes(3000))
        first = AdfImage.create('FIRST', when=WHEN)
        first.add_file('first.txt', b'the disk the first creator made', when=WHEN)
        self.first = bytes(first.data)            # the disk another creator published under the name meanwhile
        self.elsewhere = self.root / 'elsewhere.txt'
        self.elsewhere.write_bytes(b'elsewhere')

    def arrive(self, dest, kind):
        """KIND takes DEST's name, once: a whole disk, a link to a file elsewhere, or a folder."""
        if os.path.lexists(str(dest)):
            return
        if kind == 'disk':
            dest.write_bytes(self.first)
        elif kind == 'link':
            os.symlink(str(self.elsewhere), str(dest))
        else:
            dest.mkdir()

    def kept(self, dest, kind, what):
        if kind == 'disk':
            self.assertFalse(dest.is_symlink(), what)
            self.assertEqual(dest.read_bytes(), self.first, what)
        elif kind == 'link':
            self.assertTrue(dest.is_symlink(), what)
            self.assertEqual(os.readlink(str(dest)), str(self.elsewhere), what)
        else:
            self.assertTrue(dest.is_dir() and not dest.is_symlink(), what)
            self.assertEqual(os.listdir(str(dest)), [], what)
        self.assertEqual(self.elsewhere.read_bytes(), b'elsewhere', what)

    def meanwhile(self, dest, kind, when):
        """The patch that makes KIND arrive at DEST: once add_tree has filled the image ('add_tree'), or when the
        temporary file for the image's bytes is made ('write': every check is done by then)."""
        if when == 'add_tree':
            real = AdfImage.add_tree

            def add_tree(disk, *args, **kwargs):
                done = real(disk, *args, **kwargs)
                self.arrive(dest, kind)
                return done
            return mock.patch.object(AdfImage, 'add_tree', new=add_tree)
        real_mkstemp = adf_image.tempfile.mkstemp

        def mkstemp(*args, **kwargs):
            self.arrive(dest, kind)
            return real_mkstemp(*args, **kwargs)
        return mock.patch.object(adf_image.tempfile, 'mkstemp', side_effect=mkstemp)

    def test_a_disk_that_arrives_while_the_image_is_made_is_never_written_over(self):
        for when in ('add_tree', 'write'):
            for kind in ('disk', 'link', 'folder'):
                for links in (True, False):
                    with self.subTest(when=when, kind=kind, hard_links=links):
                        run = self.root / ('run-%s-%s-%s' % (when, kind, links))
                        run.mkdir()
                        dest = run / 'scripts.adf'
                        with contextlib.ExitStack() as stack:
                            stack.enter_context(self.meanwhile(dest, kind, when))
                            if not links:
                                stack.enter_context(mock.patch.object(adf_image.os, 'link', side_effect=NO_HARD_LINKS))
                            code, text = run_cli('create', dest, '--name', 'AWSCRIPTS', '--from', self.src)
                        self.assertEqual(code, 1, text)
                        self.assertIn('appeared while the image was being made: nothing written over it', text)
                        self.assertNotIn('%s made' % dest, text)                 # no success line
                        self.kept(dest, kind, text)
                        self.assertEqual(os.listdir(str(run)), ['scripts.adf'])   # no temporary or part file
        # the same without --from: the name taken right before the bytes are written
        run = self.root / 'run-empty'
        run.mkdir()
        with self.meanwhile(run / 'empty.adf', 'disk', 'write'):
            code, text = run_cli('create', run / 'empty.adf', '--name', 'EMPTY')
        self.assertEqual(code, 1, text)
        self.kept(run / 'empty.adf', 'disk', text)
        self.assertEqual(os.listdir(str(run)), ['empty.adf'])

    def test_the_call_refuses_a_name_taken_while_the_image_is_written(self):
        disk = AdfImage.create('AWSCRIPTS', when=WHEN)
        disk.add_tree(self.src, when=WHEN, when_from_files=False)
        dest = self.root / 'call.adf'
        with self.meanwhile(dest, 'disk', 'write'):
            with self.assertRaisesRegex(adf_image.NameTaken, 'appeared after the checks: nothing written over it'):
                disk.save(dest, new=True)
        self.kept(dest, 'disk', 'call')
        self.assertIsNone(disk.path)                     # the image is still nobody's file
        self.assertEqual(disk.save(self.root / 'free.adf', new=True), self.root / 'free.adf')
        self.assertEqual(AdfImage.open(self.root / 'free.adf').read_file('awdbg/route.awdbg'), script_bytes(3000))

    @held_route
    def test_force_is_the_explicit_replacement(self):
        for when in ('add_tree', 'write'):
            with self.subTest(when=when):
                run = self.root / ('force-' + when)
                run.mkdir()
                dest = run / 'scripts.adf'
                with self.meanwhile(dest, 'disk', when):
                    code, text = run_cli('create', dest, '--name', 'AWSCRIPTS', '--from', self.src, '--force')
                self.assertEqual(code, 0, text)
                self.assertIn('%s made (--force: a file that was there is replaced whole)' % dest, text)
                disk = AdfImage.open(dest)
                self.assertEqual(disk.volume_name(), 'AWSCRIPTS')
                self.assertEqual(disk.read_file('awdbg/route.awdbg'), script_bytes(3000))
                self.assertEqual(os.listdir(str(run)), ['scripts.adf'])
        # an earlier disk at the name: refused without --force, replaced whole with it
        dest = self.root / 'earlier.adf'
        dest.write_bytes(self.first)
        code, text = run_cli('create', dest, '--name', 'AWSCRIPTS')
        self.assertEqual(code, 1, text)
        self.assertIn('there already', text)
        self.assertEqual(dest.read_bytes(), self.first)
        with open(str(dest), 'rb') as held:              # a reader of the old disk keeps its bytes
            code, text = run_cli('create', dest, '--name', 'AWSCRIPTS', '--force')
            self.assertEqual(held.read(), self.first)
        self.assertEqual(code, 0, text)
        self.assertEqual(AdfImage.open(dest).volume_name(), 'AWSCRIPTS')

    def test_a_link_at_the_name_counts_as_there(self):
        for points_at in ('absent.adf', 'elsewhere.txt'):
            with self.subTest(points_at=points_at):
                run = self.root / ('link-' + points_at)
                run.mkdir()
                dest = run / 'scripts.adf'
                os.symlink(str(self.root / points_at), str(dest))
                code, text = run_cli('create', dest, '--name', 'AWSCRIPTS')
                self.assertEqual(code, 1, text)
                self.assertIn('there already', text)
                self.assertTrue(dest.is_symlink())
                self.assertFalse((self.root / 'absent.adf').exists())
                self.assertEqual(self.elsewhere.read_bytes(), b'elsewhere')
                self.assertEqual(os.listdir(str(run)), ['scripts.adf'])
                code, text = run_cli('create', dest, '--name', 'AWSCRIPTS', '--force')
                self.assertEqual(code, 1, text)                # held in this snapshot: the link as it was
                self.assertIn('held back in this snapshot', text)
                self.assertTrue(dest.is_symlink())
                self.assertEqual(os.listdir(str(run)), ['scripts.adf'])
                # with the hold lifted, --force replaces the link itself, never what it points at
                with hold_lifted():
                    code, text = run_cli('create', dest, '--name', 'AWSCRIPTS', '--force')
                self.assertEqual(code, 0, text)
                self.assertFalse(dest.is_symlink())
                self.assertEqual(AdfImage.open(dest).volume_name(), 'AWSCRIPTS')
                self.assertFalse((self.root / 'absent.adf').exists())
                self.assertEqual(self.elsewhere.read_bytes(), b'elsewhere')

    def test_a_receipt_that_arrives_while_a_pull_runs_is_never_written_over(self):
        disk = AdfImage.create('AWLOGS', when=WHEN)
        disk.add_file('logs/run1.log', log_bytes(5000), when=WHEN)
        image = self.root / 'session.adf'
        disk.save(image)
        theirs = b'{"format": "AWPULL1", "ok": true, "note": "the receipt of another pull"}\n'
        real_info = AdfImage.info
        for how in ('call', 'command line'):
            with self.subTest(how=how):
                out = self.root / ('pulled-' + how.replace(' ', '-'))

                def info(disk):                      # pull asks it once every file is written, before the receipt
                    if not os.path.lexists(str(out / 'PULL.json')):
                        (out / 'PULL.json').write_bytes(theirs)
                    return real_info(disk)
                with mock.patch.object(AdfImage, 'info', new=info):
                    if how == 'call':
                        with self.assertRaisesRegex(adf_image.NameTaken, 'appeared while the pull ran'):
                            adf_image.pull(image, out)
                    else:
                        code, text = run_cli('pull', image, out)
                        self.assertEqual(code, 1, text)
                        self.assertIn('appeared while the pull ran: nothing written over it', text)
                        self.assertNotIn('receipt %s' % (out / 'PULL.json'), text)      # no success line
                self.assertEqual((out / 'PULL.json').read_bytes(), theirs)
                self.assertEqual((out / 'logs' / 'run1.log').read_bytes(), log_bytes(5000))
                self.assertEqual(sorted(os.listdir(str(out))), ['PULL.json', 'logs'])
        # --force: the explicit replacement of an earlier receipt
        out = self.root / 'pulled-call'
        receipt = adf_image.pull(image, out, force=True)
        self.assertTrue(receipt['ok'])
        self.assertEqual(json.loads((out / 'PULL.json').read_text(encoding='utf-8'))['image_sha256'],
                         receipt['image_sha256'])
        # a file that appears where the pull would write one is listed as not written, never written over
        out = self.root / 'pulled-file'
        real_create = adf_image.create_new

        def create_new(host, data, stamp=None):
            if host.endswith('run1.log') and not os.path.lexists(host):
                Path(host).write_bytes(b'appeared')
            return real_create(host, data, stamp)
        with mock.patch.object(adf_image, 'create_new', side_effect=create_new):
            receipt = adf_image.pull(image, out)
        self.assertFalse(receipt['ok'])
        self.assertEqual([u['path'] for u in receipt['unread']], ['logs/run1.log'])
        self.assertEqual((out / 'logs' / 'run1.log').read_bytes(), b'appeared')
        self.assertFalse(json.loads((out / 'PULL.json').read_text(encoding='utf-8'))['ok'])

    @held_route
    def test_a_save_in_place_reads_the_file_again_right_before_the_move(self):
        real_mkstemp = adf_image.tempfile.mkstemp
        for how in ('call', 'command line'):
            with self.subTest(how=how):
                path = self.root / ('in-place-%s.adf' % how.replace(' ', '-'))
                AdfImage.create('A', when=WHEN).save(path)

                def mkstemp(*args, **kwargs):            # the file changes once every earlier look at it is done
                    path.write_bytes(self.first)
                    return real_mkstemp(*args, **kwargs)
                with mock.patch.object(adf_image.tempfile, 'mkstemp', side_effect=mkstemp):
                    if how == 'call':
                        disk = AdfImage.open(path, writable=True)
                        disk.add_file('late.txt', b'x', when=WHEN)
                        with self.assertRaisesRegex(AdfError, 'changed since it was opened'):
                            disk.save()
                    else:
                        code, text = run_cli('mkdir', path, 'more', '--write')
                        self.assertEqual(code, 1, text)
                        self.assertIn('changed since it was opened', text)
                self.assertEqual(path.read_bytes(), self.first)
                self.assertEqual([n for n in os.listdir(str(self.root)) if n.endswith(('.tmp', '.part'))], [])


HELD_TEXT = ('saving over an existing floppy image is held back in this snapshot, so nothing is written and a file '
             'under that name keeps every byte. A new image is still made where nothing is: create, clean and '
             'session without --force')


def content(path):
    """The bytes of the file PATH, None when nothing has the name."""
    try:
        return Path(path).read_bytes()
    except FileNotFoundError:
        return None


class SaveOverHeld(unittest.TestCase):
    """DEV6-ADF-SAVE-OVER-HELD-77: in this snapshot nothing saves over an existing floppy image. Every write that would
    put an image under a name a file has is refused before anything is written, through the API, the command line and
    the tool run as shipped: the image keeps every byte and its inode, nothing is made beside it (no temporary, .old
    or .new file), and the refusal names the image and why. Among the cases a review's two faults of the replace
    route: a rollback whose look at the moved image fails, and a move off the name that goes through and then reports
    an error. Reading, the checks and a new image where nothing is still work. Each case has a folder of its own, so a
    file one leaves behind shows in its own listing only."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        disk = AdfImage.create('A', 'ofs', when=WHEN)
        disk.add_file('awdbg/route.awdbg', script_bytes(3000), when=WHEN)
        self.a = bytes(disk.data)
        other = AdfImage.create('B', 'ofs', when=WHEN)
        other.add_file('awdbg/other.awdbg', script_bytes(2000), when=WHEN)
        self.b = bytes(other.data)
        self.src = self.root / 'new.awdbg'
        self.src.write_bytes(script_bytes(500))
        self.cases = 0

    def tearDown(self):
        self.tmp.cleanup()

    def folder(self, *beside):
        """A folder of its own with the image a.adf, A's bytes, and BESIDE: b.adf (B's bytes), h.adf (a second name
        of a.adf), s.adf (a link to a.adf), d.adf (a link to nothing), dir.adf (a folder), run/ (a session folder
        holding a.adf)."""
        self.cases += 1
        folder = self.root / ('case-%02d' % self.cases)
        folder.mkdir()
        image = folder / 'a.adf'
        image.write_bytes(self.a)
        for name in beside:
            if name == 'b.adf':
                (folder / name).write_bytes(self.b)
            elif name == 'h.adf':
                os.link(str(image), str(folder / name))
            elif name in ('s.adf', 'd.adf'):
                try:
                    os.symlink(str(image if name == 's.adf' else folder / 'absent.adf'), str(folder / name))
                except (NotImplementedError, OSError):
                    self.skipTest('no file links on this host')
            elif name == 'dir.adf':
                (folder / name).mkdir()
            elif name == 'run':
                (folder / 'run').mkdir()
                (folder / 'run' / 'a.adf').write_bytes(self.a)
        return folder, image

    def unchanged(self, folder, image, made, inode, what):
        """Nothing written: the image A's bytes under its name, the same inode, FOLDER's listing as it was (MADE)."""
        self.assertEqual(content(image), self.a, (what, 'the image is not A as it was'))
        self.assertEqual(os.stat(str(image)).st_ino, inode, what)
        self.assertEqual(listing(folder), made, what)

    def refused(self, call):
        """CALL's exception, None when it returned."""
        try:
            call()
        except Exception as exc:                     # noqa: BLE001: any outcome is looked at, never let through
            return exc
        return None

    def says_held(self, exc, target, what):
        self.assertEqual(type(exc).__name__, 'SaveOverHeldBack', (what, exc))
        self.assertIsInstance(exc, AdfError)
        self.assertEqual(str(exc), '%s: %s: %s' % (target, what, HELD_TEXT))

    def test_the_hold_is_on_in_this_snapshot(self):
        self.assertIs(getattr(adf_image, 'SAVE_OVER_HELD', None), True)
        self.assertEqual(getattr(adf_image, 'SAVE_OVER_HELD_BACK', None), '%s: %s: ' + HELD_TEXT)

    def test_every_save_over_an_existing_image_is_refused_through_the_api(self):
        def opened(folder, image, writable=True):
            disk = AdfImage.open(image, writable=writable)
            if writable:
                disk.mkdir('test')               # a change in memory only
            return disk

        own = 'a save over the file the image was opened from'
        there = 'a save over the file that has that name'
        cases = [
            ('own file', (), lambda f, i: opened(f, i).save(), lambda f, i: i, own),
            ('own file by name', (), lambda f, i: opened(f, i).save(i), lambda f, i: i, own),
            ('own file by another spelling', ('run',), lambda f, i: opened(f, i).save(f / 'run' / '..' / 'a.adf'),
             lambda f, i: f / 'run' / '..' / 'a.adf', own),
            ('own file as new', (), lambda f, i: opened(f, i).save(i, new=True), lambda f, i: i, own),
            ('own file opened read-only', (), lambda f, i: opened(f, i, writable=False).save(), lambda f, i: i, own),
            ('a new image over the image', (), lambda f, i: AdfImage.create('C', when=WHEN).save(i),
             lambda f, i: i, there),
            ('an opened image over another image', ('b.adf',), lambda f, i: opened(f, i).save(f / 'b.adf'),
             lambda f, i: f / 'b.adf', there),
            ('a second name of the image', ('h.adf',), lambda f, i: AdfImage.create('C', when=WHEN).save(f / 'h.adf'),
             lambda f, i: f / 'h.adf', there),
            ('a link to the image', ('s.adf',), lambda f, i: AdfImage.create('C', when=WHEN).save(f / 's.adf'),
             lambda f, i: f / 's.adf', there),
            ('a link to nothing', ('d.adf',), lambda f, i: AdfImage.create('C', when=WHEN).save(f / 'd.adf'),
             lambda f, i: f / 'd.adf', there),
            ('a folder', ('dir.adf',), lambda f, i: AdfImage.create('C', when=WHEN).save(f / 'dir.adf'),
             lambda f, i: f / 'dir.adf', there),
            ('clean over another image', ('b.adf',), lambda f, i: adf_image.clean(i, f / 'b.adf', force=True),
             lambda f, i: f / 'b.adf', 'a clean copy with force=True'),
            ('clean with force to a free name', (), lambda f, i: adf_image.clean(i, f / 'free.adf', force=True),
             lambda f, i: f / 'free.adf', 'a clean copy with force=True'),
            ('session over a copy', ('run',), lambda f, i: adf_image.session_copy(i, f / 'run', force=True),
             lambda f, i: f / 'run' / 'a.adf', 'a session copy with force=True'),
            ('session with force into a new folder', (),
             lambda f, i: adf_image.session_copy(i, f / 'new-run', name='x.adf', force=True),
             lambda f, i: f / 'new-run' / 'x.adf', 'a session copy with force=True'),
        ]
        for name, beside, call, target, what in cases:
            with self.subTest(case=name):
                folder, image = self.folder(*beside)
                made, inode = listing(folder), os.stat(str(image)).st_ino
                others = {p: content(p) for p in (folder / 'b.adf', folder / 'run' / 'a.adf') if p.exists()}
                exc = self.refused(lambda: call(folder, image))
                self.unchanged(folder, image, made, inode, name)
                for path, raw in others.items():
                    self.assertEqual(content(path), raw, (name, path.name))
                if 's.adf' in beside or 'd.adf' in beside:
                    self.assertTrue((folder / beside[0]).is_symlink(), name)
                self.says_held(exc, target(folder, image), what)

    def test_every_save_over_an_existing_image_is_refused_on_the_command_line(self):
        cases = [
            (('add', 'IMAGE', self.src), (), 'IMAGE', 'add'),
            (('add', 'IMAGE', self.src, '--write'), (), 'IMAGE', 'add'),
            (('add', 'IMAGE', self.src, '--to', 'more', '--replace', '--write'), (), 'IMAGE', 'add'),
            (('mkdir', 'IMAGE', 'test'), (), 'IMAGE', 'mkdir'),
            (('mkdir', 'IMAGE', 'test', '--write'), (), 'IMAGE', 'mkdir'),
            (('create', 'IMAGE', '--name', 'C', '--force'), (), 'IMAGE', 'create --force'),
            (('create', 'FOLDER/free.adf', '--name', 'C', '--force'), (), 'FOLDER/free.adf', 'create --force'),
            (('create', 'FOLDER/s.adf', '--name', 'C', '--force'), ('s.adf',), 'FOLDER/s.adf', 'create --force'),
            (('clean', 'IMAGE', 'FOLDER/b.adf', '--force'), ('b.adf',), 'FOLDER/b.adf', 'clean --force'),
            (('clean', 'IMAGE', 'FOLDER/free.adf', '--force'), (), 'FOLDER/free.adf', 'clean --force'),
            (('session', 'IMAGE', '--dir', 'FOLDER/run', '--force'), ('run',), 'FOLDER/run/a.adf', 'session --force'),
            (('session', 'IMAGE', '--dir', 'FOLDER/new-run', '--name', 'x.adf', '--force'), (),
             'FOLDER/new-run/x.adf', 'session --force'),
        ]
        for args, beside, target, what in cases:
            with self.subTest(args=' '.join(str(a) for a in args)):
                folder, image = self.folder(*beside)

                def spell(a):
                    return (str(image) if a == 'IMAGE' else
                            str(folder) + a[len('FOLDER'):] if isinstance(a, str) and a.startswith('FOLDER') else a)
                made, inode = listing(folder), os.stat(str(image)).st_ino
                others = {p: content(p) for p in (folder / 'b.adf', folder / 'run' / 'a.adf') if p.exists()}
                code, text = run_cli(*[spell(a) for a in args])
                self.unchanged(folder, image, made, inode, args)
                for path, raw in others.items():
                    self.assertEqual(content(path), raw, (args, path.name))
                self.assertEqual(code, 1, text)
                self.assertEqual(text, 'adf_image: refused: %s: %s: %s\n' % (spell(target), what, HELD_TEXT))
                self.assertEqual(self.src.read_bytes(), script_bytes(500))

    def test_the_tool_as_shipped_refuses_from_the_command_line(self):
        """The module run as a program, with nothing patched: the hold is what ships."""
        import subprocess
        tool = ROOT / 'tools' / 'adf_image.py'
        for args, what in ((('mkdir', 'IMAGE', 'test', '--write'), 'mkdir'),
                           (('add', 'IMAGE', str(self.src), '--write'), 'add'),
                           (('create', 'IMAGE', '--name', 'C', '--force'), 'create --force')):
            with self.subTest(command=args[0]):
                folder, image = self.folder()
                made, inode = listing(folder), os.stat(str(image)).st_ino
                run = subprocess.run([sys.executable, '-B', str(tool)] + [str(image) if a == 'IMAGE' else a
                                                                          for a in args],
                                     cwd=str(folder), capture_output=True, text=True, timeout=120)
                self.unchanged(folder, image, made, inode, args)
                self.assertEqual(run.returncode, 1, (run.stdout, run.stderr))
                self.assertEqual(run.stdout, 'adf_image: refused: %s: %s: %s\n' % (image, what, HELD_TEXT))
                self.assertEqual(run.stderr, '')

    def test_a_rollback_whose_look_at_the_moved_image_fails_writes_nothing(self):
        """The review's first fault of the replace route: right after the save's real link of its temporary file to
        the image's name, another program writes DAMAGED through that name; the final read-back rejects it; the
        rollback's move of the name to NAME.<letters>.new goes through, and the first look at that .new name fails
        with an I/O error. The rollback then took the changed, damaged file for another program's and gave it the
        image's name again. Held: the save is refused before its first write, so none of this is reached."""
        real_link, real_lstat = os.link, os.lstat
        for how in ('call', 'command line'):
            with self.subTest(how=how):
                folder, image = self.folder()
                made, inode = listing(folder), os.stat(str(image)).st_ino
                fired = []

                def link(src, dst, *args, **kwargs):
                    real_link(src, dst, *args, **kwargs)
                    if (str(src).endswith('.tmp') and os.path.lexists(str(dst))
                            and os.path.samefile(str(dst), str(image)) and 'damaged' not in fired):
                        fired.append('damaged')
                        with open(str(dst), 'r+b') as public:
                            public.write(b'DAMAGED')

                def lstat(path, *args, **kwargs):
                    if (not isinstance(path, int) and os.fspath(path).endswith('.new')
                            and 'look failed' not in fired):
                        fired.append('look failed')
                        raise OSError(errno.EIO, os.strerror(errno.EIO), os.fspath(path))
                    return real_lstat(path, *args, **kwargs)

                with mock.patch.object(adf_image.os, 'link', side_effect=link), \
                        mock.patch.object(adf_image.os, 'lstat', side_effect=lstat):
                    if how == 'call':
                        disk = AdfImage.open(image, writable=True)
                        disk.mkdir('test')
                        exc = self.refused(disk.save)
                    else:
                        code, text = run_cli('mkdir', image, 'test', '--write')
                self.assertNotEqual(content(image)[:7] if content(image) else None, b'DAMAGED', 'the damaged file '
                                    'has the image\'s name')
                self.unchanged(folder, image, made, inode, how)
                self.assertEqual(fired, [], 'the save reached the replace route')
                if how == 'call':
                    self.says_held(exc, image, 'a save over the file the image was opened from')
                else:
                    self.assertEqual(code, 1, text)
                    self.assertEqual(text, 'adf_image: refused: %s: mkdir: %s\n' % (image, HELD_TEXT))

    def test_a_move_off_the_name_that_reports_an_error_writes_nothing(self):
        """The review's second fault of the replace route: the move of the image off its name to NAME.<letters>.old
        goes through and then reports an I/O error. The save said the file was left as it was, while its name was
        empty and the image was under the .old name the message did not give. Held: the save is refused before its
        first write, so the move is never made."""
        real_replace = os.replace
        for how in ('call', 'command line'):
            with self.subTest(how=how):
                folder, image = self.folder()
                made, inode = listing(folder), os.stat(str(image)).st_ino
                fired = []

                def replace(src, dst, *args, **kwargs):
                    real_replace(src, dst, *args, **kwargs)
                    if (os.path.basename(str(src)) == 'a.adf' and str(dst).endswith('.old')
                            and os.path.dirname(os.path.abspath(str(dst))) == os.path.abspath(str(folder))
                            and not fired):
                        fired.append('moved, then an error')
                        raise OSError(errno.EIO, os.strerror(errno.EIO), str(dst))

                with mock.patch.object(adf_image.os, 'replace', side_effect=replace):
                    if how == 'call':
                        disk = AdfImage.open(image, writable=True)
                        disk.mkdir('test')
                        exc = self.refused(disk.save)
                    else:
                        code, text = run_cli('mkdir', image, 'test', '--write')
                self.assertTrue(os.path.lexists(str(image)), 'nothing is under the image\'s name')
                self.unchanged(folder, image, made, inode, how)
                self.assertEqual(fired, [], 'the save reached the replace route')
                if how == 'call':
                    self.says_held(exc, image, 'a save over the file the image was opened from')
                else:
                    self.assertEqual(code, 1, text)
                    self.assertEqual(text, 'adf_image: refused: %s: mkdir: %s\n' % (image, HELD_TEXT))

    def test_reading_the_checks_and_a_new_image_where_nothing_is_still_work(self):
        folder, image = self.folder('b.adf')
        inode = os.stat(str(image)).st_ino
        for args in (('list', image), ('info', image), ('check', image), ('contents', image)):
            code, text = run_cli(*args)
            self.assertEqual(code, 0, (args, text))
        self.assertEqual(run_cli('extract', image, folder / 'out')[0], 0)
        self.assertEqual((folder / 'out' / 'awdbg' / 'route.awdbg').read_bytes(), script_bytes(3000))
        self.assertEqual(run_cli('pull', image, folder / 'pulled')[0], 0)
        self.assertTrue(json.loads((folder / 'pulled' / 'PULL.json').read_text(encoding='utf-8'))['ok'])
        self.assertEqual(run_cli('session', image, '--dir', folder / 'run')[0], 0)
        self.assertEqual((folder / 'run' / 'a.adf').read_bytes(), self.a)
        self.assertEqual(run_cli('clean', image, folder / 'clean.adf')[0], 0)
        self.assertEqual(AdfImage.open(folder / 'clean.adf').read_file('awdbg/route.awdbg'), script_bytes(3000))
        code, text = run_cli('create', folder / 'made.adf', '--name', 'Made')
        self.assertEqual(code, 0, text)
        self.assertEqual(AdfImage.open(folder / 'made.adf').volume_name(), 'Made')
        # an opened image changed in memory and saved to a name nothing has: a new file, the image as it was
        disk = AdfImage.open(image, writable=True)
        disk.mkdir('more')
        self.assertEqual(disk.save(folder / 'copy.adf'), folder / 'copy.adf')
        self.assertEqual([e.path for e in AdfImage.open(folder / 'copy.adf').walk()],
                         ['awdbg', 'awdbg/route.awdbg', 'more'])
        self.assertEqual(disk.save(folder / 'copy2.adf', new=True), folder / 'copy2.adf')
        with self.assertRaises(adf_image.NameTaken):  # new=True where a file is: refused, as it always was
            AdfImage.create('C', when=WHEN).save(folder / 'b.adf', new=True)
        self.assertEqual((folder / 'b.adf').read_bytes(), self.b)
        self.assertEqual(AdfImage.open(image).read_file('awdbg/route.awdbg'), script_bytes(3000))
        self.assertEqual(content(image), self.a)
        self.assertEqual(os.stat(str(image)).st_ino, inode)


class DocsPage(unittest.TestCase):
    """docs/FLOPPY_EXCHANGE.md shows the very lines session prints, for DD and HD."""

    def test_the_page_shows_the_lines_session_prints(self):
        page = (ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8')
        lines = set(page.splitlines())
        dd = adf_image.emulator_lines('/path/to/session/awscripts.adf')
        for line in dd['fs_uae'] + dd['amiberry']:
            self.assertIn(line, lines)
        hd = adf_image.emulator_lines('/path/to/session/awscripts.adf', hd=True)
        self.assertEqual(hd['amiberry'][1], 'floppy0type=1')
        self.assertIn('`floppy0type=1`', page)
        for command in ('create', 'session', 'pull', 'check', 'clean'):
            self.assertIn('tools/adf_image.py %s' % command, page)
        for command in ('extract', 'info', 'check'):
            self.assertIn('`%s IMAGE' % command, page)

    def test_the_page_states_the_boot_code_rule(self):
        page = (ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8')
        flat = ' '.join(page.split())
        for words in ('bytes 12 to 1,023', 'a valid boot checksum', 'exits 3', '`write-protect = yes`', '`FF.CFG`',
                      'Nothing in the game can stop a disk that Kickstart starts'):
            self.assertIn(words, flat)
        boot = page.split('## Boot code', 1)[1].split('\n## ', 1)[0]
        rows = [line for line in boot.splitlines() if line.startswith('| ') and line[2:3].isdigit()]
        self.assertEqual([row[2] for row in rows], ['0', '1', '2', '3'])     # the check verdicts, one row each

    def test_the_page_states_the_content_check_apart_from_the_boot_block(self):
        page = (ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8')
        flat = ' '.join(page.split())
        for words in ('tools/adf_image.py contents', '--keep-unexpected', 'not a virus scan', 'LEFT OUT',
                      'KEPT UNEXPECTED', 'UNEXPECTED', '`.awdbg`', '`.txt`', '`saves/files/NAME.aws`',
                      '`NAME-f.csv`', '`NAME-c.csv`', '`aw-export.tmp`', '`aw-edit.new`', 'AmigaDOS program'):
            self.assertIn(words, flat)
        section = page.split('## The contents', 1)[1].split('\n## ', 1)[0]
        rows = [line for line in section.splitlines() if line.startswith('| ') and line[2:3].isdigit()]
        self.assertEqual([row[2] for row in rows], ['0', '1', '2', '4'])     # contents' verdicts, one row each
        self.assertIn('## Boot code', page.split('## The contents', 1)[0])  # two things, two sections

    def test_the_page_and_the_notes_state_the_hold_on_saving_over_an_image(self):
        """DEV6-ADF-SAVE-OVER-HELD-77: the page says, ahead of how a floppy is made, that nothing saves over an existing
        image in this snapshot, what is refused, what still works and that the replace route it describes is not
        reached; the snapshot's notes say the same and no longer promise that route."""
        page = (ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8')
        flat = ' '.join(page.split())
        for words in ('In this snapshot `tools/adf_image.py` never saves over an existing floppy image.',
                      'is refused before anything is written, with a `refused` line that names the image and says why, '
                      'and exit 1',
                      '`add` and `mkdir`, with or without `--write`;',
                      '`create --force`, `clean --force` and `session --force`, also where nothing has the name yet;',
                      'they raise `SaveOverHeldBack`',
                      'The file under the name keeps every byte, and nothing is made beside it.',
                      'What still works: reading (`list`, `info`, `extract`, `pull`), `check` and `contents`',
                      'they describe that route as the code holds it: it is not reached in this snapshot.',
                      "The review's two faults (above) are not among them and are not fixed in this snapshot."):
            self.assertIn(words, flat)
        self.assertLess(page.index('\n## Held back in this snapshot'), page.index('\n## Making a floppy'))
        self.assertNotIn('is safe with one writer at a time', flat)
        notes = ' '.join((ROOT / 'docs' / 'releases' / 'notes' / 'RELEASE-v0.0.77-dev6.md').read_text(
            encoding='utf-8').split())
        for words in ('Saving over an existing disk is held back in this snapshot',
                      'are refused before anything is written, exit 1, and the disk keeps every byte',
                      'A review found the replace of an opened disk unsafe'):
            self.assertIn(words, notes)
        self.assertNotIn("a save over an image's own file goes in only while that file is still the one opened", notes)

    def test_the_page_states_the_create_rule(self):
        page = (ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8')
        flat = ' '.join(page.split())
        for words in ('`create` never replaces an existing disk without `--force`',
                      'also when something takes the name while the image is being made',
                      'prints no `made` line, exits 1', '`create --force` is the explicit replacement',
                      'a `PULL.json` that another pull wrote there meanwhile is never written over'):
            self.assertIn(words, flat)

    def test_the_page_states_what_a_failed_write_and_a_refused_name_leave(self):
        """Three statements made true when the rules changed: a new file whose write fails is kept (create_new), a
        change between a save's read and its move is caught (AdfImage._replace_own), and clean leaves a name it does
        not write out as unexpected unless --keep-unexpected, which skips it (clean: judge, then name_bytes)."""
        flat = ' '.join((ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8').split())
        for words in ('or whose name does not read back as that file with every byte, is never taken off',
                      'is never taken off, as for `session` above',
                      '`extract` stops at it, keeps the files it made before it',
                      'names it (`kept, never taken off: PATH`) and exits 1',
                      '`pull` goes on with the other files',
                      'lists it on an `UNREAD` line as not written whole and exits 1',
                      'A retry therefore finds the name taken',
                      "So a change between the save's read of the file and its move off the name is caught",
                      'it is read whole once more after the new image has the name',
                      'its bytes go into the old file, which is kept beside the image and named',
                      'so the content check reports it unexpected',
                      '`clean` leaves it out with everything inside it, each on a `LEFT OUT` line (exit 4)',
                      'Only with `--keep-unexpected`, which would carry it across, is it listed as skipped'):
            self.assertIn(words, flat)
        for old in ('is taken off again, so a retry finds its name free',
                    'so a change made between them is not caught',
                    '`\\`, or `.` or `..`) is listed as skipped'):
            self.assertNotIn(old, flat)

    def test_the_page_states_what_keep_unexpected_skips(self):
        """--keep-unexpected copies what the content check does not pass, but a name this tool does not write is
        skipped even then (clean: name_bytes), and a disk with a link on it is never cleaned: check finds the link
        neither a file nor a folder, so clean refuses the disk as damaged (LinkOnTheDisk holds the behaviour)."""
        flat = ' '.join((ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8').split())
        for words in ('copies those too, all but the ones it skips (below)',
                      'That includes a link on the disk, which `check` finds neither a file nor a folder',
                      'a disk with a link on it is not cleaned at all, with or without `--keep-unexpected`',
                      '`--keep-unexpected` (exit 1, nothing made)',
                      'each named, but skips a name this tool does not write (exit 1)',
                      'a disk with a link on it is not cleaned at all (above)'):
            self.assertIn(words, flat)
        for old in ('`--keep-unexpected` copies those too and names each on a `KEPT UNEXPECTED` line',
                    'and `--keep-unexpected` copies those too, each named. The original is only read'):
            self.assertNotIn(old, flat)

    def test_the_page_states_what_a_failed_look_and_a_write_in_place_leave(self):
        """Round 9 (ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77): the page says that the final check and every read-back
        read the file a second time and compare its size and times, so a write in place is seen; where the times
        limit that (a coarse clock, times set back, Windows' creation time); that the temporary name is protected
        before it is given the name and taken off only on a successful look, a failed look never counting as gone;
        that an interrupt in the recovery takes nothing off; and that the receipt's part file is a second name of the
        receipt, no independent copy. The sentence that said the part file holds what the pull wrote is gone."""
        flat = ' '.join((ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8').split())
        for words in ('then read once more through the same open file, with its size and its modification and change '
                      'times the same from the open to the end',
                      'so a program that writes into the new image in place is seen as well as one that replaces the '
                      'name',
                      'The temporary name is protected from the save\'s own clean-up from before it is given the '
                      'image\'s name',
                      'A look that fails (an I/O error), even twice, is never taken as proof that a name is gone',
                      'An interrupt during the refusal\'s own steps takes nothing off',
                      'so not when it falls within one tick of the file system\'s clock',
                      'nor when its writer sets the file\'s times back',
                      'on Windows the "change time" a program reads is the creation time, which no write moves',
                      'after a write into `PULL.json` in place it holds that write too, being the same file (no '
                      'independent copy)',
                      'so a program that writes into the same file in place during the read-back is seen as well',
                      'Inside the final read-back, after its first read and before its look at the name',
                      'The recovery\'s looks at the temporary name fail with an I/O error, once or twice',
                      'or whose file is no longer under the image\'s name (the name replaced right after the final '
                      'check, which leaves it the saved image\'s only name), is kept and named as well',
                      'its temporary name, then the saved image\'s only name, is kept and named'):
            self.assertIn(words, flat)
        self.assertNotIn('`.PULL.json.<letters>.part`, which holds what the pull wrote', flat)

    def test_the_page_states_that_a_temporary_name_is_taken_off_once(self):
        """Round 10: the page says a temporary name that was public is taken off with one removal, never a second,
        why, and that a removal that fails keeps and names it."""
        flat = ' '.join((ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8').split())
        for words in ('is taken off with one removal, never a second',
                      'a second removal after one that went through would take off a file another program put under '
                      'that name meanwhile',
                      'A removal that fails keeps the name, and the save names it among the files kept (`kept, never '
                      'taken off: PATH` on the command line), whether the save went through or was refused'):
            self.assertIn(words, flat)

    def test_the_page_states_the_final_check_its_boundary_and_what_is_kept(self):
        """Round 8 (ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77): the page says that a save reads the name again at the end
        and keeps the new image's temporary name when it is its only name left, that a second name is no independent
        backup, where the last look is and what it cannot see, that a failed file is kept and reported and its name
        not reused at once (a pull's file and receipt included), and that clean's default LEFT OUT of a name this tool
        does not write differs from the write refusal --keep-unexpected meets. The folder rule for saves stays, with
        --keep-unexpected as the override for a deliberate recovery: the page's HORS example is run here with the
        preset itself, and DF0:Hors loads DF0:Hors.aws (aw_save.c portable_path, read from the source)."""
        flat = ' '.join((ROOT / 'docs' / 'FLOPPY_EXCHANGE.md').read_text(encoding='utf-8').split())
        for words in ('and last the name is read again (the final check)',
                      'looked at once more after the read while that file is still open',
                      'A second name is no independent backup: both names are one file',
                      "the new image's temporary name `NAME.<letters>.tmp`, by then that image's only name left, is "
                      'kept and named',
                      'a second name cannot keep the change from a write in place',
                      'What a save, or any write here, can and cannot show: its last look at a name is the final check',
                      'none could be without one that every program writing the folder honours',
                      'Nothing removes a kept file by itself, and its name is not given to another file of the pull',
                      "the receipt's own `.PULL.json.<letters>.part`, a second name of the receipt's file, are kept and "
                      'named',
                      'and its name is not reused at once',
                      'That is the verification boundary: the final check is the last look.',
                      'that is a refusal of the write, not of the content',
                      '`--keep-unexpected` is the override for a deliberate recovery',
                      '`DF0:Hors` loads `DF0:Hors.aws`'):
            self.assertIn(words, flat)
        for old in ('in each the name is left free',
                    'is taken off again, so a retry finds its name free',
                    'so a change made between them is not caught'):
            self.assertNotIn(old, flat)
        source = (ROOT / 'engine' / 'aga' / 'src' / 'aw_save.c').read_text(encoding='latin-1')
        body = source.split('static const char *portable_path(', 1)[1].split('\n}', 1)[0]
        self.assertIn('"%s%s",input,dot?"":".aws"', body)               # a name without a suffix gets .aws
        hors = (ROOT / 'config' / 'hors-super.aws').read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            disk = AdfImage.create('HORS', 'ofs', when=WHEN)
            places = ('Hors', 'Hors.aws', 'games/Hors.aws', 'saves/files/Hors.aws')
            for place in places:
                disk.add_file(place, hors, when=WHEN)
            image = Path(tmp) / 'hors.adf'
            disk.save(image)
            code, text = run_cli('clean', image, Path(tmp) / 'default.adf')
            self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
            for place in places[:3]:
                self.assertIn('LEFT OUT %s (' % place, text)
            self.assertNotIn('LEFT OUT saves/files/Hors.aws', text)
            kept = AdfImage.open(Path(tmp) / 'default.adf')
            self.assertEqual([e.path for e in kept.walk() if e.kind == 'file'], ['saves/files/Hors.aws'])
            self.assertEqual(kept.read_file('saves/files/Hors.aws'), hors)
            code, text = run_cli('clean', image, Path(tmp) / 'recovery.adf', '--keep-unexpected')
            self.assertEqual(code, adf_image.CONTENTS_UNEXPECTED, text)
            recovered = AdfImage.open(Path(tmp) / 'recovery.adf')
            for place in places:
                self.assertEqual(recovered.read_file(place), hors, place)


class PosixOnlyFixtures(unittest.TestCase):
    """The one class whose fixture needs a host name holding a backslash, WriterNames, is skipped where the backslash
    separates names (its both/a/b and both/a\\b are the same path on Windows), and the portable LinkOnTheDisk is not.
    On a POSIX host skipUnless(True) leaves no mark on the class, so this reads the decorators in the source."""

    def test_the_backslash_fixture_is_skipped_off_posix_and_the_link_test_runs_everywhere(self):
        import ast
        from pathlib import PureWindowsPath
        self.assertEqual(PureWindowsPath('both/a\\b'), PureWindowsPath('both/a/b'))   # one path on Windows
        tree = ast.parse(Path(__file__).read_text(encoding='utf-8'))
        decorators = {node.name: [ast.unparse(d) for d in node.decorator_list]
                      for node in tree.body if isinstance(node, ast.ClassDef)}
        self.assertEqual(decorators['WriterNames'],
                         ['unittest.skipUnless(os.sep == \'/\', \'a file name holding "\\\\" exists only where "\\\\" is '
                          'no separator\')'])
        self.assertEqual(decorators['LinkOnTheDisk'], [])
        self.assertEqual(sorted(name for name, d in decorators.items() if any('os.sep' in x for x in d)),
                         ['WriterNames'])


if __name__ == '__main__':
    unittest.main()
