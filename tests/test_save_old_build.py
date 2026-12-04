# SPDX-License-Identifier: GPL-3.0-only
"""Old saves keep loading (the save contract's rule 7; SAVE-STATE-FIXED-CAPS-66): a save written by the v0.0.71
release's codec (tests/saves/v0.0.71-codec.json: its bytes as hex text with their SHA-256, made once by
tests/aga_save_old_build_test.c "write" compiled against the sources of 0978884, the commit of the v0.0.71 release
image) is read by this tree's codec, every part as it was
built: the character, 41 kinds of item and an instance, 300 packed actor rows, 300 change entries, the actor block, the
world change list (objects, moved objects, drops, containers, stolen pairs, ranks, values, facts, locals, global
scripts, actors and their records, refill stamps, idents, content files), the dated journal and the explored map. The
loaded game saved again by this tree gives the very same bytes. Synthetic data only.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine/aga/src'
FIXTURE = ROOT / 'tests/saves/v0.0.71-codec.json'
# the fixture as the v0.0.71 codec wrote it: a newer writer must never replace it
FIXTURE_SHA256 = 'f80aaf8b52467a947004abe5d6c0a41aaa00cda8a46158f0b04db8f9e87c0bbf'
SOURCES = ('aw_ledger.c', 'aw_ledger_drops.c', 'aw_save_codec.c', 'aw_story.c', 'aw_state.c', 'aw_inventory.c',
           'aw_jhist.c', 'aw_mapfog.c')


def fixture_bytes():
    doc = json.loads(FIXTURE.read_text(encoding='ascii'))
    return doc, bytes.fromhex(''.join(doc['hex']))


class OldBuildSaveTests(unittest.TestCase):
    def test_the_fixture_is_the_v0071_codecs(self):
        doc, data = fixture_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), FIXTURE_SHA256)
        self.assertEqual(doc['sha256'], FIXTURE_SHA256)
        self.assertEqual(doc['bytes'], len(data))
        self.assertEqual(data[:4], b'AWS4')
        self.assertEqual(int.from_bytes(data[4:8], 'little'), len(data))

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
    def test_a_v0071_save_loads_whole_and_saves_again_the_same(self):
        from test_aga_native_source import NativeSourceTests
        with tempfile.TemporaryDirectory(prefix='amiwind-old-save-') as tmp:
            save = Path(tmp) / 'v0.0.71-codec.aws'
            save.write_bytes(fixture_bytes()[1])
            NativeSourceTests.compile_run(self, 'aga_save_old_build_test.c', [SRC / n for n in SOURCES],
                                          defines=['AW_INVENTORY_RULES_ONLY'],
                                          cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                                  '-Wno-unused-parameter', '-fsanitize=undefined,address',
                                                  '-fno-sanitize-recover=all'],
                                          arguments=['check', str(save)])


if __name__ == '__main__':
    unittest.main()
