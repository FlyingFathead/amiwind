# SPDX-License-Identifier: GPL-3.0-or-later
from contextlib import contextmanager
import importlib.util
import os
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

    def test_full_script_roundtrip_no_execution(self):
        for n in (1, 255, 256, 257, 4097, 65536):
            payload = (b"# script " + b"q"*n)[:n]
            self.link.stage_script(payload)
            self.assertEqual(self.link.receive_script(), payload)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "local.awdbg"
            wire.save_script(self.link, path)
            self.assertEqual(path.read_bytes(), payload)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                wire.save_script(self.link, path)
            self.assertEqual(path.read_bytes(), payload)
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")
        self.link.put(GOOD)
        with self.assertRaises(wire.Refused):
            self.link.receive_script()
        self.link.request(b"U", wire.hx(3) + wire.hx(zlib.crc32(b"foo")))
        with self.assertRaises(wire.Refused):
            self.link.receive_script()
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")

    def test_macro_export_requires_local_approval(self):
        with self.assertRaisesRegex(wire.Refused, "not enabled"):
            self.link.receive_script("routes/lap01")
        for name in ("", "../escape", "routes/../file", "other:", "routes//x", "a/b.awdbg",
                     "/x", "a/", "a/b\x00x", "x/"+58*"y", "A/route", "routes\\file"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.link.receive_script(name)
                with self.assertRaisesRegex(wire.Refused, "bad macro name"):
                    self.link.request(b"M", name.encode())
        self.assertEqual(self.link.request(b"S"), b"submits 0\n")

    @contextmanager
    def approved(self, folder, mode=""):
        env = dict(os.environ, AW_SERIAL_FIXTURE_EXPORT="-awserialexport=routes/lap01")
        if mode:
            env["AW_SERIAL_FIXTURE"] = mode
        else:
            env.pop("AW_SERIAL_FIXTURE", None)
        guest, host = socket.socketpair()
        with host:
            host.settimeout(2)
            with guest:
                proc = subprocess.Popen([self.binary], stdin=guest, stdout=guest, cwd=folder, env=env)
            try:
                yield wire.Link(host)
            finally:
                host.close()
                self.assertEqual(proc.wait(timeout=2), 0)

    def test_completed_guest_macro(self):
        with tempfile.TemporaryDirectory() as folder:
            macro = Path(folder) / "awdbg/routes/lap01.awdbg"
            macro.parent.mkdir(parents=True)
            contents = b"# script\n"*6700
            macro.write_bytes(contents)
            with self.approved(folder) as link:
                with self.assertRaises(wire.Refused):
                    link.receive_script("routes/unapproved")
                with self.assertRaises(wire.Refused):
                    link.request(b"F", b"routes/lap01")
                for data in (contents, b"z"*65536, b"y"*512):
                    macro.write_bytes(data)
                    self.assertEqual(link.receive_script("routes/lap01"), data)
                out = Path(folder) / "saved.awdbg"
                for data in (b"", b"binary\0", b"a"*65537):
                    macro.write_bytes(data)
                    with self.assertRaises(wire.Refused):
                        wire.save_script(link, out, "routes/lap01")
                    self.assertFalse(out.exists())
                macro.write_bytes(contents)
                wire.save_script(link, out, "routes/lap01")
                self.assertEqual(out.read_bytes(), contents)
                self.assertEqual(link.request(b"S"), b"submits 0\n")
            for mode in ("readonly", "macro-busy", "exec-busy"):
                with self.approved(folder, mode) as link:
                    with self.assertRaises(wire.Refused):
                        link.receive_script("routes/lap01")

    def test_received_data_checks_before_publication(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "drop.awdbg"
            for answers in ([b"00000003", b"ab"], [b"00000003", b"abcd"],
                            [b"00000003", b"abc", b"00000000"], [b"00010001"],
                            [b"00000003", b"a\0b", wire.hx(zlib.crc32(b"a\0b"))]):
                with patch.object(self.link, "request", side_effect=answers):
                    with self.assertRaises(ValueError):
                        wire.save_script(self.link, path, "routes/lap01")
                self.assertFalse(path.exists())
            def race(macro):
                path.write_bytes(b"other")
                return b"received"
            with patch.object(self.link, "receive_script", side_effect=race):
                with self.assertRaises(FileExistsError):
                    wire.save_script(self.link, path)
            self.assertEqual(path.read_bytes(), b"other")


if __name__ == "__main__":
    unittest.main()
