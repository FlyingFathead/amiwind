"""The engine's fixed memory held for nothing, trimmed (ENGINE-STATIC-BUFFER-AUDIT-75).

The game's heap and cache are sized from the Fast RAM left free at start (docs/REAL_HARDWARE.md), so every byte of
static storage the engine reserves for the whole game is a byte the cache never gets. These checks compile a unit
natively and read its static storage from the object's symbol sizes (nm -S): a buffer that is now shared, or taken
only while its feature runs, must not come back as a static reservation. The m68k figures are in the comment at each
place in the engine source.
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


def tree_project_version():
    """This tree's tools/project_version.py, loaded from its file (the version headers a unit includes)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('amiwind_tree_project_version', ROOT/'tools/project_version.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def static_symbols(unit, defines=()):
    """{symbol: bytes} of the static storage (.bss and .data, local and global) of SOURCE/unit, compiled natively."""
    with tempfile.TemporaryDirectory() as scratch:
        tree_project_version().generate_native(ROOT/'VERSION', Path(scratch))
        obj = Path(scratch)/'unit.o'
        result = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *defines, '-I'+scratch, '-I'+str(SOURCE), '-c',
                                 str(SOURCE/unit), '-o', str(obj)], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError('cc %s failed:\n%s' % (unit, result.stdout+result.stderr))
        listing = subprocess.run(['nm', '-S', str(obj)], capture_output=True, text=True, check=True).stdout
    out = {}
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[2] in 'bBdD':
            out[parts[3]] = int(parts[1], 16)
    return out


def named(symbols, base):
    """the symbols for a C name: the name itself and its function-local copies (name.N)"""
    return {k: v for k, v in symbols.items() if re.fullmatch(re.escape(base)+r'(\.\d+)?', k)}


@unittest.skipIf(os.name == 'nt', 'native objects are read in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('nm'), 'a Linux C compiler and nm are required')
class StaticBufferTests(unittest.TestCase):
    def test_test_drive_files_share_one_buffer(self):
        # test.cfg and cmd.cfg each had a static buffer (8,224 + 8,192 bytes on m68k); one of 8,224 serves both
        symbols = static_symbols('aw_testbox.c')
        big = {k: v for k, v in symbols.items() if v >= 8192}
        self.assertEqual(big, {'drive_text': 8192+32}, 'the drive files hold more than one buffer: %s' % big)

    def test_actors_hash_holds_no_static_rows(self):
        # "chim actors hash" kept its lines and sort keys static (76,800 + 2,400 bytes on m68k); taken when run now
        symbols = static_symbols('aw_actors.c')
        self.assertEqual({**named(symbols, 'lines'), **named(symbols, 'refs')}, {})

    def test_remote_console_holds_no_static_buffer(self):
        # the remote console's log buffer and command text (8,192 + 4,100 bytes on m68k) are held only while it is on
        symbols = static_symbols('aw_remote.c')
        self.assertEqual({k: v for k, v in symbols.items() if v >= 4096}, {})

    def test_npc_parts_table_not_static(self):
        # the assembled residents' table of residents from parts (91,392 bytes on m68k) is held only while they are on;
        # the part entities (ents, drawn every frame) stay static
        symbols = static_symbols('aw_npc_parts.c')
        self.assertEqual({k: v for k, v in named(symbols, 'cache').items() if v >= 4096}, {})
        self.assertTrue(named(symbols, 'ents'))

    def test_head_preview_holds_no_static_workspace(self):
        # the character screen's head preview: its meshes and depth buffer (78,732 + 26,352 bytes on m68k) are held
        # only while a preview is
        symbols = static_symbols('aw_head.c')
        self.assertEqual({k: v for k, v in {**named(symbols, 'mesh'), **named(symbols, 'depth')}.items() if v >= 4096},
                         {})


if __name__ == '__main__':
    unittest.main()
