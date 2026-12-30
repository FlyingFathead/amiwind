# SPDX-License-Identifier: GPL-2.0-or-later
"""Linux-only isolated Arena cable fixture. No engine or actual device."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TESTS = Path(__file__).resolve().parent
SRC = TESTS.parent / "engine/aga/src"


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixture")
class PitSerial(unittest.TestCase):
    def test_duplex(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "devices").mkdir()
            (path / "proto").mkdir()
            (path / "proto/exec.h").write_text("")
            # The debug stub needs two additional fields for a second request.
            stub = (TESTS / "aga_serial_device_stub.h").read_text()
            head = "unsigned short io_Command;"
            if "io_Device" not in stub:
                stub = stub.replace(head, "void *io_Device, *io_Unit; " + head)
            (path / "devices/serial.h").write_text(stub)
            exe = path / "pit-serial"
            subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            "-I", str(path), "-I", str(SRC), str(SRC / "aw_pit_serial.c"),
                            str(TESTS / "aga_pit_serial_test.c"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
