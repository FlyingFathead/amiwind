# SPDX-License-Identifier: GPL-3.0-only
"""Hors preset. Run in a Linux worker. AW_HORS_ID1 enables the real-image native check."""
import hashlib
import inspect
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'tools'))
import import_ess
import build_aga

PRESET = ROOT/'config/hors-super.aws'


class HorsTest(unittest.TestCase):
    def test_native_file_is_the_reviewed_image_payload(self):
        raw = PRESET.read_bytes()
        self.assertEqual(raw[:4], b'AWS4')
        self.assertEqual(struct.unpack_from('<II',raw,4), (len(raw),zlib.crc32(raw[12:])))
        self.assertEqual(raw[52:68].rstrip(b'\0'),b'bmtyravel')
        self.assertEqual(raw[100:132].rstrip(b'\0'),b'Hors')
        self.assertTrue(struct.unpack_from('<H',raw,98)[0]&0x4000)
        for x,y in zip(struct.unpack_from('<6f',raw,132),(29.228104,0,205.958466,283.114491,18.375,0)):
            self.assertAlmostEqual(x,y,places=4)
        with tempfile.TemporaryDirectory() as tmp:
            build_aga.stage_debug_catalogues(Path(tmp))
            self.assertEqual((Path(tmp)/PRESET.name).read_bytes(),raw)

    def test_builder_and_source_package_pin_the_same_reviewed_digest(self):
        # SAVE-IMPORT-57 (review 20261228T090544Z): the source package pins the digest the builder stages by. The
        # builder keeps its own copy (importing tools/release.py would make its data files inputs of the image step)
        import release
        digest = hashlib.sha256(PRESET.read_bytes()).hexdigest()
        self.assertEqual(release.SAVE_FIXTURE_SHA256, {'config/hors-super.aws': digest})
        builder = inspect.getsource(build_aga.stage_debug_catalogues)
        self.assertEqual(re.findall(r"'([0-9a-f]{64})'", builder), [digest])
        self.assertIn("hashlib.sha256(preset).hexdigest() != '%s'" % digest, builder)

    def test_rejects_truncation_and_ambiguous_stacks(self):
        with self.assertRaises(ValueError):
            import_ess.original(b'TES3\xff')
        row=('NPCO',struct.pack('<i32s',20,b'gold_001'))
        self.assertEqual(import_ess.inventory([row]),{'gold_001':20})
        with self.assertRaises(ValueError):
            import_ess.inventory([row,row])

    @unittest.skipUnless(os.environ.get('AW_HORS_ID1'),'needs the built image id1 directory')
    def test_both_modes_with_real_tables(self):
        id1=Path(os.environ['AW_HORS_ID1'])
        src=ROOT/'engine/aga/src'
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'preset'
            units='pcstanding section savemenu actorstate character state save_codec debuguse ledger jhist region format world mappath'
            subprocess.run(['cc','-std=gnu99','-O1','-g','-ffunction-sections','-fdata-sections',
                            '-Wl,--gc-sections','-Wl,--wrap=write','-Wall','-Werror','-Wno-unused-function',
                            '-Wno-unused-variable','-Wno-pointer-sign','-Wno-format-truncation','-Wno-stringop-truncation',
                            '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(src),
                            ROOT/'tests/aga_hors_preset_test.c',*[src/('aw_'+k+'.c') for k in units.split()],
                            '-lm','-o',exe],check=True)
            subprocess.run([exe,PRESET,id1/'character/catalog.awc',id1/'mwscript.awm',id1/'save-content.bin',id1],
                           env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'),check=True)


if __name__=='__main__':
    unittest.main()
