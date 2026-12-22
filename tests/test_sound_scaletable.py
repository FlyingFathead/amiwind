"""The 8-bit mix's scale table at 16 bits (ENGINE-STATIC-BUFFER-AUDIT-75).

snd_mix.c's snd_scaletable held 32,768 bytes of .bss as int; its 8,192 entries (a sample byte times a volume step
times 8) all fit a signed 16-bit word, so it is short now (16,384 bytes). These checks run the real mixer natively:
every entry, the paint sums of every byte at every step, and the mixed output of the generic transfers and of the
Amiga ones (AHI 16-bit and the audio.device 8-bit split) against the hashes the 32-bit table gave on the base commit
(v0.0.75-dev12, 336e02e83). A source check keeps every declaration of the table at 16 bits, so that no unit reads it
with another width.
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
FIXTURE = ROOT/'tests/aga_scaletable_test.c'
FLAGS = ['-std=gnu89', '-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all',
         '-ffunction-sections', '-fdata-sections']
# The Amiga transfers pack negative samples into longwords with left shifts (snd_mix.c S_TransferPaintBuffer), which
# GCC defines as two's complement: the shift check is left out for that build only.
AMIGA_FLAGS = FLAGS + ['-fno-sanitize=shift', '-DAMIGA']
AMIGA_STUB = """/* Exec declarations for the Linux mixer fixture only. */
typedef unsigned long ULONG;
#define MEMF_PUBLIC 1
#define MEMF_FAST 4
void *AllocMem(ULONG,ULONG);
void FreeMem(void *,ULONG);
"""
# Output hashes of the base commit's 32-bit table (v0.0.75-dev12, 336e02e83): the 16-bit table mixes the same bytes.
GOLDEN = {
    's16-r0': 'cbf5a159ea078f11', 'u8-r0': '7b3de16c350653c3', 'mono16-r0': 'a2cb8f55a2c9b17d',
    's16-r1': 'a6eb67b7922b4491', 'u8-r1': 'c7fb3d2d7548636e', 'mono16-r1': '2f705d0a4b09e7f6',
    's16-r2': '0e84f466aae8f0e3', 'u8-r2': '24ba616cc8712cdb', 'mono16-r2': '4e29786c9588e7ef',
    's16-r3': '94a2fe10326f4acf', 'u8-r3': 'e8bfcc246d08dcf3', 'mono16-r3': '29bd4d1917fbc68c',
    'amiga-ahi16-r0': 'bc1354c5d6a2d207', 'amiga-paula8-r0': '58f1657f94eb89e5',
    'amiga-ahi16-r1': 'be413e5616ff3227', 'amiga-paula8-r1': '4d42140b3bc7eee8',
    'amiga-ahi16-r2': 'd82b3e77b5e20137', 'amiga-paula8-r2': 'af101e7165815b23',
    'amiga-ahi16-r3': '94a2fe10326f4acf', 'amiga-paula8-r3': '569df43878ef3463',
}


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class ScaleTableMixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        directory = Path(cls.scratch.name)
        (directory/'proto').mkdir()
        (directory/'exec').mkdir()
        (directory/'proto/exec.h').write_text('/* empty: the fixture declares what the mixer uses */\n')
        (directory/'exec/memory.h').write_text(AMIGA_STUB)
        cls.programs = {}
        for name, flags, includes in (('native', FLAGS, []), ('amiga', AMIGA_FLAGS, ['-I'+str(directory)])):
            objects = []
            for part, source in (('fixture', FIXTURE), ('mixer', SOURCE/'snd_mix.c')):
                obj = directory/(name+'-'+part+'.o')
                cls._checked(['cc', *flags, *includes, '-I'+str(SOURCE), '-c', str(source), '-o', str(obj)])
                objects.append(str(obj))
            exe = directory/(name+'-scaletable')
            cls._checked(['cc', *flags, '-Wl,--gc-sections', *objects, '-lm', '-o', str(exe)])
            cls.programs[name] = str(exe)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    @staticmethod
    def _checked(args):
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(' '.join(args)+'\n'+result.stdout+result.stderr)
        return result.stdout

    def run_case(self, program, case):
        result = subprocess.run([self.programs[program], case], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        return result.stdout

    def test_every_entry_is_the_byte_times_the_step_in_16_bits(self):
        out = self.run_case('native', 'table')
        self.assertIn('table: 0 of 8192 entries differ; lowest -31744, highest 31496', out)

    def test_the_mixer_adds_exactly_the_entries_at_every_step(self):
        self.assertIn('paint: 0 of 8192 sums differ', self.run_case('native', 'paint'))

    def test_the_mixed_output_is_the_32_bit_tables_byte_for_byte(self):
        seen = {}
        for program in ('native', 'amiga'):
            for line in self.run_case(program, 'mix').splitlines():
                parts = line.split()
                if len(parts) == 3 and parts[0] == 'hash':
                    seen[parts[1]] = parts[2]
        self.assertEqual(len(seen), 20, seen)
        self.assertEqual(seen, GOLDEN)

    def test_every_declaration_of_the_table_is_16_bit(self):
        declaration = re.compile(r'(?:^|;)\s*(?:extern\s+)?((?:\w+\s+)+)snd_scaletable\s*\[\s*32\s*\]\s*\[\s*256\s*\]')
        found = []
        for folder in (SOURCE, ROOT/'tests'):
            for path in sorted(folder.rglob('*.[ch]')):
                for number, line in enumerate(path.read_text(errors='replace').splitlines(), 1):
                    match = declaration.search(line)
                    if match:
                        found.append((path.name, number, match.group(1).split()))
        names = {name for name, _number, _words in found}
        self.assertTrue({'sound.h', 'snd_mix.c'} <= names, found)
        for name, number, words in found:
            self.assertEqual(words, ['short'], '%s:%d declares the table as %s, not short' % (name, number, words))


if __name__ == '__main__':
    unittest.main()
