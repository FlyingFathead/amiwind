# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
spec = importlib.util.spec_from_file_location("aw_serial", ROOT / "tools/aw_serial.py")
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
GOOD = b"awbatch begin route steps 1\ndbg status\nawbatch end route\n"


class Serial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.binary = Path(cls.tmp.name) / "wire"
        subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(SRC),
                        str(ROOT / "tests/aga_serial_test.c"), str(SRC / "aw_exec_rules.c"),
                        "-o", str(cls.binary)], check=True)

    def setUp(self):
        self.sock, peer = socket.socketpair()
        self.sock.settimeout(2)
        with peer:
            self.proc = subprocess.Popen([self.binary], stdin=peer, stdout=peer)
        self.link = wire.Link(self.sock)

    def tearDown(self):
        self.sock.close()
        self.assertEqual(self.proc.wait(timeout=2), 0)

    def test_upload_and_explicit_run(self):
        token = self.link.put(GOOD)
        self.assertEqual(wire.Link(self.sock).get(), GOOD)
        self.link = wire.Link(self.sock)
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")
        self.assertEqual(self.link.request(b"R", token), b"accepted route")
        with self.assertRaisesRegex(ValueError, "wrong or incomplete"):
            self.link.request(b"R", token)
        self.assertEqual(self.link.request(b"S"), b"submits 1\n")

    def test_replay_after_lost_reply(self):
        token = self.link.put(GOOD)
        run = wire.frame(self.link.seq, b"R", token)
        self.sock.sendall(run + run)
        with self.sock.makefile("rb") as stream:
            self.assertEqual(wire.decode(stream.readline())[1:], (b"A", b"accepted route"))
            self.assertEqual(wire.decode(stream.readline())[1:], (b"E", b"sequence"))
        self.assertEqual(wire.Link(self.sock).request(b"S"), b"submits 1\n")

    def test_corrupt_and_torn_then_bytewise_resync(self):
        token = self.link.put(GOOD)
        run = wire.frame(self.link.seq, b"R", token)
        self.sock.sendall(run[:-1] + b"@" + b"0"*1200 + b"\n" + run.replace(b"R", b"S"))
        self.sock.sendall(run[:14])
        for x in wire.frame(0, b"?"):
            self.sock.sendall(bytes([x]))
        with self.sock.makefile("rb") as stream:
            self.assertEqual(wire.decode(stream.readline()), (0, b"A", wire.hx(self.link.seq)))
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")

    def test_truncated_or_wrong_digest(self):
        self.link.request(b"B", wire.hx(len(GOOD)) + wire.hx(zlib.crc32(GOOD)))
        self.link.request(b"P", GOOD[:-1])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.link.request(b"R", wire.hx(1))
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.link.request(b"P", b"x")
        with self.assertRaises(ValueError):
            self.link.get()
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")

    def test_parser_and_executor_refusal(self):
        with self.assertRaisesRegex(ValueError, "no end line"):
            self.link.request(b"R", self.link.put(GOOD.split(b"awbatch end")[0]))
        with self.assertRaisesRegex(ValueError, "executor refused"):
            self.link.request(b"R", self.link.put(GOOD.replace(b"route", b"refused")))
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")

    def test_size_and_stale_token(self):
        old = self.link.put(GOOD)
        self.link.put(b"x"*4096)
        self.assertEqual(self.link.get(), b"x"*4096)
        with self.assertRaises(ValueError):
            self.link.request(b"R", old)
        with self.assertRaises(ValueError):
            self.link.request(b"B", wire.hx(4097) + wire.hx(0))
        with self.assertRaises(ValueError):
            self.link.put(b"bad\0input")

    def test_command_and_log(self):
        self.assertTrue(self.link.command("dbg status").startswith(b"accepted ser_"))
        self.assertEqual(self.link.request(b"L"), wire.hx(515) + b"\n" + b"x"*445 + b"end")
        with self.assertRaises(ValueError):
            self.link.command("dbg status\nquit")
        self.assertEqual(self.link.request(b"S"), b"submits 1\n")


if __name__ == "__main__":
    unittest.main()
