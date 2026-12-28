# SPDX-License-Identifier: GPL-3.0-only
"""Linux PTY round trips through the actual C framing and batch parser."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
BATCH = b"awbatch begin run99 steps 1\n" + b"// repeated comment\n" * 36 + b"sleep 1\nawbatch end run99\n"
# As in tests/test_aw_serial_run_receipts.py: a run that must pass, or must get past its run request, gets a deadline a
# loaded machine cannot reach; the processes around it get their own guard beyond it.
SUCCESS_GUARD = 30
PROCESS_GUARD = 30


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class Hardware(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.binary = Path(cls.tmp.name) / "fixture"
        subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                        "-I", str(SRC), str(ROOT / "tests/aga_serial_test.c"),
                        str(SRC / "aw_exec_rules.c"), "-o", str(cls.binary)], check=True)

    def invoke(self, mode="ok", batch=BATCH, timeout=SUCCESS_GUARD, existing=False):
        import pty
        import termios
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            report = path / "result.json"
            if existing:
                report.write_text("previous")
            master, slave = pty.openpty()
            before = termios.tcgetattr(slave)
            try:
                argv = [sys.executable, "-B", str(ROOT / "tools/aw_serial_run.py"),
                        "--device", os.ttyname(slave), "--timeout", str(timeout),
                        "--report", str(report), "--build", "test-fixture"]
                if batch is not None:
                    (path / "input.batch").write_bytes(batch)
                    argv.extend(["--run", str(path / "input.batch")])
                with subprocess.Popen([str(self.binary)], stdin=master, stdout=master,
                                      env=dict(os.environ, AW_SERIAL_FIXTURE=mode)) as peer:
                    os.close(master)
                    master = None
                    try:
                        result = subprocess.run(argv, capture_output=True, timeout=timeout + PROCESS_GUARD)
                        if mode != "drop":
                            self.assertEqual(before, termios.tcgetattr(slave))
                    finally:
                        os.close(slave)
                        slave = None
                        peer.wait(timeout=PROCESS_GUARD)
                    self.assertEqual(peer.returncode, 0)
                self.assertTrue(report.exists(), result.stderr)
                if existing:
                    self.assertEqual(report.read_text(), "previous")
                    return result.returncode, {}
                self.assertEqual(report.stat().st_mode & 0o077, 0)
                return result.returncode, json.loads(report.read_text())
            finally:
                for fd in (master, slave):
                    if fd is not None:
                        os.close(fd)

    def test_round_trip(self):
        code, r = self.invoke()
        self.assertEqual((code, r["result"]), (0, "passed"), r)
        self.assertTrue(r["verified"] and r["accepted"])
        self.assertEqual(r["polls"], 2)
        self.assertEqual(r["frame_intervals"], dict(count=2, elapsed_ms=50, mean_ms=25, max_ms=25))
        self.assertEqual(r["fast_free_bytes"], dict(first=900000, last=899980, min_sample=899980))
        self.assertEqual(r["chip_free_bytes"]["first"], 200000)
        self.assertEqual(r["log_tail"], "test log\n")
        self.assertFalse(r["log_truncated"])
        self.assertGreater(r["tx_bytes"], 2 * len(BATCH))
        self.assertGreater(r["rx_bytes"], 2 * len(BATCH))

    def test_probe_and_refuse_existing_report(self):
        code, r = self.invoke(batch=None)
        self.assertEqual((code, r["result"], r["run_requested"]), (0, "probed", False))
        self.assertEqual(self.invoke(existing=True)[0], 2)

    def test_no_run(self):
        for mode, batch in (("busy", BATCH), ("legacy", BATCH), ("badcopy", BATCH), ("ok", b"echo raw"),
                            ("ok", BATCH + b"x" * 4096)):
            with self.subTest(mode=mode):
                code, r = self.invoke(mode, batch)
                self.assertEqual((code, r["run_requested"]), (2, False), r)

    def test_no_false_pass(self):
        # The stalled guest waits for the deadline: 3 s, enough to get past the run request on a loaded machine (the
        # check below), not the success guard.
        for mode in ("wrong", "short", "missing", "stall", "drop"):
            with self.subTest(mode=mode):
                code, r = self.invoke(mode, timeout=3 if mode == "stall" else SUCCESS_GUARD)
                self.assertEqual((code, r["result"]), (2, "inconclusive"), r)
                self.assertTrue(r["run_requested"])

    def test_failed_and_truncated(self):
        code, r = self.invoke("fail")
        self.assertEqual((code, r["result"]), (1, "failed"), r)
        code, r = self.invoke("logwrap")
        self.assertTrue(r["log_truncated"])
        self.assertEqual(r["log_bytes"], 1009)
        self.assertEqual(len(r["log_tail"]), 448)


if __name__ == "__main__":
    unittest.main()
