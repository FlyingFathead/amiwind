"""A short sound is heard a tenth of a second after it starts, however far ahead the sound is prepared
(SOUND-PROMPT-EFFECTS-LONG-LEAD-79, docs/AUDIO.md).

The real mixer (snd_dma.c, snd_mix.c) and the real speech tracks, built for Paula's 8-bit ring, play to a device that
keeps what it read (tests/aga_prompt_effects_test.c). The mixer stores four samples at once as a longword, in the target's
byte order; the host has the other one, so the copy of snd_mix.c that is built here stores and reads them byte by byte.
The same copy counts the samples each kind of work handles.

AMIWIND_RUNTIME_SOURCE names another engine tree: on the one before this change every case of PROMPT_CASES fails, and
those of UNCHANGED_CASES pass, for their sums were taken from it.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT/'engine/aga')))/'src'
# the mixer packs negative samples into longwords with left shifts, which GCC defines: no check of those
FLAGS = ['-std=gnu89', '-DAMIGA', '-fsanitize=undefined,float-cast-overflow', '-fno-sanitize=shift',
         '-fno-sanitize-recover=all', '-ffunction-sections', '-fdata-sections']
EXEC_STUB = """/* Exec declarations for the Linux mixer fixture only. */
typedef unsigned long ULONG;
#define MEMF_PUBLIC 1
#define MEMF_FAST 4
void *AllocMem(ULONG,ULONG);
void FreeMem(void *,ULONG);
"""
PROMPT_CASES = ('joined-click', 'joined-door', 'joined-16-bit', 'joined-60', 'joined-2', 'stopped', 'replaced',
                'out-of-earshot', 'crowd', 'map-change', 'longer-than-ring', 'cleared', 'switched', 'mouth', 'others-wait',
                'evicted', 'clock-again', 'loudness', 'info')
UNCHANGED_CASES = ('unchanged', 'switched-off', 'no-memory')
BYTEWISE = """extern long count_sound, count_pairs, count_out, count_over, count_one, count_copy, count_table;
static void put4(unsigned char *p, int v)
{ p[0] = (unsigned)v>>24; p[1] = (unsigned)v>>16; p[2] = (unsigned)v>>8; p[3] = v; }
static __inline__ int get4(const unsigned char *p)
{ return (int)((unsigned)p[0]<<24|p[1]<<16|p[2]<<8|p[3]); }
"""
COUNTED = (('S_TransferOverBed (from, end);', '(count_over += end-from, S_TransferOverBed (from, end));'),
           ('S_OneOverBed (s, levels, from, end);', '(count_one += end-from, S_OneOverBed (s, levels, from, end));'),
           ('S_TransferBed (from, end);', '(count_copy += end-from, S_TransferBed (from, end));'),
           ('for ( ; p!=last ; p+=2, s++)', 'for (count_sound += end-from ; p!=last ; p+=2, s++)'),
           ('*from = level, sum = zero;', '*from = level, sum = (count_table++, zero);'))


def host_mixer(text):
    """snd_mix.c with the target's byte order and the counters."""
    text, stores = re.subn(r'\*\(int \*\)\((&\w+\[[^\]]*\])\) = (\w+);', r'put4(\1, \2);', text)
    text = re.sub(r'= \*\(int \*\)\((&\w+\[[^\]]*\])\);', r'= get4(\1);', text)
    text, paints = re.subn(r'(\n\tch->pos \+= count;)', r'\1 count_sound += count;', text)
    text, transfers = re.subn(r'(count = endtime - paintedtime;)', r'\1 count_out += count;', text)
    if stores < 2 or paints != 2 or transfers != 2:
        raise AssertionError('the mixer changed: %d longword stores, %d paints, %d transfers' % (stores, paints, transfers))
    if 'S_PaintAgain' in text:
        for plain, counted in COUNTED:
            if text.count(plain) != 1:
                raise AssertionError('the mixer changed: '+plain)
            text = text.replace(plain, counted)
    return BYTEWISE+text


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class PromptEffectsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        directory = Path(cls.scratch.name)
        (directory/'proto').mkdir()
        (directory/'exec').mkdir()
        (directory/'proto/exec.h').write_text('/* empty: the fixture declares what the mixer uses */\n')
        (directory/'exec/memory.h').write_text(EXEC_STUB)
        mixer = directory/'snd_mix.c'
        mixer.write_text(host_mixer((SOURCE/'snd_mix.c').read_text(encoding='latin-1')), encoding='latin-1')
        objects = []
        for name, source, flags in (('fixture', ROOT/'tests/aga_prompt_effects_test.c', []),
                                    ('scheduler', SOURCE/'snd_dma.c', []), ('mixer', mixer, []),
                                    ('speech', SOURCE/'aw_speech.c', ['-UAMIGA']),
                                    ('mathlib', SOURCE/'mathlib.c', ['-UAMIGA'])):
            obj = str(directory/(name+'.o'))
            cls._checked(['cc', *FLAGS, *flags, '-I'+str(directory), '-I'+str(SOURCE), '-I'+str(ROOT/'tests'), '-c',
                          str(source), '-o', obj])
            objects.append(obj)
        cls.program = str(directory/'prompt-check')
        cls._checked(['cc', *FLAGS, '-Wl,--gc-sections', '-Wl,--wrap=malloc', *objects, '-lm', '-o', cls.program])

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    @staticmethod
    def _checked(args):
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(' '.join(args)+'\n'+result.stdout+result.stderr)
        return result.stdout

    def test_a_short_sound_joins_what_is_ready_and_leaves_it_as_soon(self):
        for case in PROMPT_CASES:
            with self.subTest(case=case):
                self._checked([self.program, case])

    def test_what_was_heard_before_is_the_same_to_the_bit(self):
        for case in UNCHANGED_CASES:
            with self.subTest(case=case):
                self._checked([self.program, case])

    def test_the_recorded_session_costs_little_more_and_its_worst_frame_nothing(self):
        self._checked([self.program, 'cost'])


if __name__ == '__main__':
    unittest.main()
