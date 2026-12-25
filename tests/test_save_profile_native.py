# SPDX-License-Identifier: GPL-3.0-only
"""RECORDER-PLAYBACK-SAVE-NO-FOLDER-61: a save after a recording's or a macro's playback made on another machine.

The recorder loads the recording's character with the profile it had where the recording was made (aw_save.c
AW_SaveLoadBytes); on another machine that profile's folder is not there, and the save after the playback went to a
folder that did not exist: it was not written and nothing said so. The real save path (tests/aga_save_profile_test.c
over engine/aga/src/aw_save.c): a profile without its folder gets it made and labelled and the save is written and
reads back; a folder already there keeps its own label; a save file that cannot be opened is refused with a line that
says so."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


@unittest.skipIf(os.name == 'nt', 'Native fixtures run in Linux Docker')
@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class SaveProfileFolderTests(unittest.TestCase):
    def test_a_save_makes_its_profile_folder_and_says_a_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'saves' / 'p00000002').mkdir(parents=True)
            (work / 'saves' / 'p00000002' / 'name.txt').write_bytes(b'Kept label')
            (work / 'saves' / 'p00000009').write_bytes(b'a file where the folder would be')
            binary = work / 'save-profile'
            built = subprocess.run(['cc', '-std=gnu99', '-O1', '-g', '-ffunction-sections', '-fdata-sections',
                                    '-Wl,--gc-sections', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                    '-I' + str(SRC), str(ROOT / 'tests' / 'aga_save_profile_test.c'),
                                    *(str(SRC / n) for n in ('aw_character.c', 'aw_state.c', 'aw_save_codec.c',
                                                             'aw_debuguse.c',
                                                             'aw_ledger.c', 'aw_jhist.c')),
                                    '-lm', '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(binary), str(work)], capture_output=True, text=True, timeout=300)
            made = sorted(p.name for p in (work / 'saves').iterdir())
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('save profile folders: ok', run.stdout)
        self.assertIn('p00abcdef', made)
        self.assertIn('refused: Save refused: the save file ', run.stdout)

    def test_the_recorder_loads_the_recordings_profile(self):
        # why a folder can be missing: the recorder's load keeps the recording's profile, not this machine's
        save = (SRC / 'aw_save.c').read_text(encoding='latin-1')
        at = save.index('int AW_SaveLoadBytes(const unsigned char *raw,int size,uint32_t profile,uint32_t sequence)')
        self.assertIn('candidate.profile=profile;', save[at:save.index('\n}\n', at)])
        make = save[save.index('static int make_profile(void)'):]
        make = make[:make.index('\n}\n')]
        self.assertIn('if(world.profile){', make)
        self.assertLess(make.index('if(world.profile){'), make.index('profile_label(directory);'))


if __name__ == '__main__':
    unittest.main()
