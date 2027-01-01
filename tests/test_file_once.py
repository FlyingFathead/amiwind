# SPDX-License-Identifier: GPL-3.0-only
"""The engine asks the disk once for a file it reads in several goes (FILE-LOOKUPS-FEWER-SHORTER-79).

A model was opened three times, once by each loader that looked at it, each opening a search of the folders, a walk of the
file's extension blocks for its length and a fill of the 16 KiB buffer. The Amiga's side of the file code is compiled for the
host here over fake DOS calls, and the searches, the walked blocks and the streams open at once are counted."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'engine' / 'aga' / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]    # src before tools (TEST-WORKER-SYSPATH-32)
import project_version  # noqa: E402

DOS = '''#ifndef FAKE_DOS
#define FAKE_DOS
typedef long BPTR;
struct FileInfoBlock {long fib_DirEntryType, fib_Size;};
#define ACCESS_READ -2
BPTR Lock (char *path, long mode);
int Examine (BPTR lock, struct FileInfoBlock *info);
void UnLock (BPTR lock);
#endif
'''
WRAP = '-Wl,--gc-sections,--wrap=fopen,--wrap=fclose,--wrap=fseek'
STRICT = ['-std=gnu89', '-O1', '-g', '-ffunction-sections', '-fdata-sections', '-fsanitize=address,undefined',
          '-fno-sanitize-recover=all', '-fno-sanitize=alignment']


def source(name):
    return (SOURCE / name).read_text(encoding='utf-8', errors='replace')


def game_file(folder, name, size):
    """A file whose bytes tests/aga_file_once_test.c pattern() names."""
    path = folder / 'id1' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes((at * 7 + ord(name[-5]) + (at >> 9)) & 255 for at in range(size)))


def build_and_run(case, scratch, fixture, units, arguments=(), flags=()):
    """Compile tests/FIXTURE with the engine's UNITS for the host, run it with ARGUMENTS; returns what it printed."""
    exe = scratch / 'check'
    built = subprocess.run(['cc', *STRICT, *flags, '-I' + str(scratch), '-I' + str(SOURCE), str(ROOT / 'tests' / fixture),
                            *[str(SOURCE / unit) for unit in units], '-lm', '-o', str(exe)], capture_output=True, text=True)
    case.assertEqual(built.returncode, 0, built.stderr)
    run = subprocess.run([str(exe), *map(str, arguments)], capture_output=True, text=True, timeout=120, errors='replace',
                         env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'))
    case.assertEqual(run.returncode, 0, run.stdout + run.stderr)
    return run.stdout


def run_search(case, scratch, arguments):
    """tests/aga_file_once_test.c over the Amiga's side of the file code and the fake DOS calls."""
    (scratch / 'proto').mkdir()
    (scratch / 'proto/dos.h').write_text(DOS)
    (scratch / 'proto/exec.h').write_text('')
    project_version.generate_native(ROOT / 'VERSION', scratch)
    return build_and_run(case, scratch, 'aga_file_once_test.c',
                         ('common.c', 'sys_file_amiga.c', 'aw_fopenbuf.c', 'aw_format.c'), arguments, ('-DAMIGA', WRAP))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class FileOnceNativeTests(unittest.TestCase):
    def test_each_name_is_searched_once_and_its_length_walks_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            game = scratch / 'game'
            for name, size in (('progs/guar.mdl', 100000), ('progs/shapes/guar.aws1', 5000), ('progs/rat.mdl', 30000),
                               ('sound/pool/step.wav', 90000), ('areas.awa', 2000000), ('options.txt', 100)):
                game_file(game, name, size)
            (game / 'id1/file-aliases.txt').write_text('AWALIAS1 1 1\nprogs/rat.mdl\nprogs/twin.mdl\t0\n', newline='\n')
            out = run_search(self, scratch, (game,))
        self.assertIn('model and shape: 2 searches, 0 extension blocks walked for lengths, 2 open at most', out)
        # the kept file's note and the address of its stream: after an error, after a close around the wrappers
        self.assertIn('an address given out again: each name its own file', out)
        self.assertIn('file once ok', out)

    def test_a_seek_inside_the_buffer_reads_nothing_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_and_run(self, Path(tmp), 'aga_seek_buffer_test.c', ())
        self.assertIn('three looks: 2 disk reads, 0 disk seeks', out)
        self.assertIn('seek buffer ok', out)

    def test_a_seek_fills_the_buffer_from_a_sectors_start(self):
        """16 KiB from an odd place of a file took 33 disk commands; the caller sees the library's own seek at every place."""
        with tempfile.TemporaryDirectory() as tmp:
            out = build_and_run(self, Path(tmp), 'aga_seek_sector_test.c', (), flags=('-Wall', '-Werror'))
        self.assertIn('16 KiB from an odd place: 1 seeks, 1 reads, 1 disk commands; before 4, 1, 33', out)
        self.assertIn('16 KiB from an even place: 1 seeks, 1 reads, 1 disk commands; before 4, 1, 3', out)
        self.assertIn('seek sector ok', out)
        # the script table's rows: as few calls as with 1 KB, and the disk asked only for a place's first time
        rows = {int(size): (int(calls), int(commands)) for size, calls, commands in
                re.findall(r'rows through (\d+) bytes: (\d+) calls, (\d+) disk commands', out)}
        host = source('aw_mwhost.c')
        opened = re.findall(r'com_fopen_buffer=(\w+);\s*\w+=COM_FOpenFile\(FILE_NAME,&(\w+)\)', host)
        size = {name: value for value, name in opened}
        self.assertEqual(size, {'f': 'ROW_BUFFER', 'actor_file': 'ROW_BUFFER', 'results_file': '1024'})
        row = int(re.search(r'#define ROW_BUFFER (\d+)\n', host).group(1))
        self.assertLess(row, 512)               # less than a sector: through the partition's buffers
        self.assertLessEqual(rows[row][0], rows[1024][0])
        self.assertLess(rows[row][1] * 50, rows[1024][1])


class FileOnceSourceTests(unittest.TestCase):
    def test_nothing_is_kept_open_over_a_write_or_past_the_frame(self):
        spike = source('aw_spike.c')
        frame = spike[spike.index('void AW_SpikeFrame (void)'):]
        self.assertIn('AW_KeptDrop ();', frame[:frame.index('\n}\n')])
        wrapped = source('aw_spike.h')
        opened = wrapped[wrapped.index('static inline FILE *AW_DiskFopen('):]
        opened = opened[:opened.index('\n}\n')]
        self.assertLess(opened.index('AW_KeptDrop();'), opened.index('(fopen)(path,mode)'))
        # the calls that pass the C library by: a delete, a rename, a new file through dos.library
        stubs = source('amiga_stubs.c')
        self.assertLess(stubs.index('AW_KeptDrop();'), stubs.index('DeleteFile('))
        edit = source('aw_editdisk.h')
        for call in ('MODE_NEWFILE', 'Rename((CONST_STRPTR)', 'DeleteFile('):
            before = edit[:edit.index(call)]
            self.assertIn('AW_KeptDrop();', before[before.rindex('static inline'):], call)

    def test_no_stream_changes_hands_between_the_wrappers_and_the_library(self):
        """The kept file's note names a stream by its address. A unit that closes a stream of the search without the wrappers,
        or hands a stream opened without them to a unit that has them, has to call AW_KeptForget first: no unit does either."""
        text = {p.relative_to(SOURCE).as_posix(): re.sub(r'/\*.*?\*/|//[^\n]*', ' ', p.read_text(encoding='utf-8', errors='replace'),
                                                         flags=re.S)
                for pattern in ('*.[ch]', '*.inc', 'chim/*.[ch]', 'chim/*.inc') for p in SOURCE.glob(pattern)}

        def wrapped(name, seen):
            """The engine's wrappers come with quakedef.h, wherever in the unit's own headers it is asked for."""
            if name in seen or name not in text:
                return False
            seen.add(name)
            return name == 'quakedef.h' or any(
                wrapped(os.path.normpath(os.path.join(folder, other)).replace(os.sep, '/'), seen)
                for other in re.findall(r'#\s*include\s*"([^"]+)"', text[name]) for folder in (os.path.dirname(name), ''))
        calls = re.compile(r'(?<![\w.>])(?:fopen|fclose)\s*\(')
        plain = {name for name in text if name.endswith('.c') and calls.search(text[name]) and
                 ('#define AW_DISKWAIT_NO_WRAP' in text[name] or not wrapped(name, set()))}
        # each opens files of its own by the library and closes them by it (aw_aread.c on the host; its Amiga side has no stream)
        self.assertEqual(plain, {'aw_log.c', 'aw_loadtrace.c', 'aw_aread.c', 'aw_fopenbuf.c'})
        for name in plain - {'aw_fopenbuf.c'}:
            self.assertNotRegex(text[name], r'COM_\w*(?:Open|Find)\w*\s*\(|AW_Kept', name)
        # the library's own calls by name, and streams made in another way, stand in one place each
        self.assertEqual({name for name in text if re.search(r'\(\s*f(?:open|close)\s*\)\s*\(', text[name])}, {'aw_spike.h'})
        self.assertEqual({name for name in text if re.search(r'\b(?:fdopen|freopen|tmpfile|popen)\s*\(', text[name])},
                         {'aw_editdisk.h'})
        host = text['aw_editdisk.h'][:text['aw_editdisk.h'].index('fdopen')]
        self.assertGreater(host.rindex('#else'), host.rindex('#ifdef AMIGA'))      # the host's side of an #ifdef

    def test_the_kept_name_has_room_for_every_path(self):
        size = re.search(r'#define\s+MAX_OSPATH\s+(\d+)', source('common.h') + source('quakedef.h'))
        self.assertIn('#define AW_KEPT_NAME %s\t' % size.group(1), source('aw_fopenbuf.c'))

    def test_the_counts_are_printed_when_a_scene_is_ready(self):
        trace = source('aw_loadtrace.c')
        self.assertIn('"Files since the last scene: %lu looked up by name, %lu handed on (the file closed last, asked '
                      'again)\\n"', trace)


if __name__ == '__main__':
    unittest.main()
