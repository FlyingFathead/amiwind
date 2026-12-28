# SPDX-License-Identifier: GPL-3.0-only
"""The log dump is held back in this build.

HeldBack: the dump command is refused before it opens the port or the device, and save_dump and the command dispatch
refuse it before any request, file or folder. The dump's publication cases (Publication, Barriers, Survival) are not
on this branch: they live on v0.0.77-serialr3 with the dump code."""
import argparse
import io
import os
import pathlib
import select
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock

TOOLS = pathlib.Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import aw_serial as wire


class Recorder:
    """A link that records every call made on it and answers none (each call fails after it is recorded)."""
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append(name)
            raise AssertionError(f"link.{name} was called")
        return call


class HeldBack(unittest.TestCase):
    """The dump command exits nonzero with the held-back message, whatever follows it, and touches nothing: no
    connection to the port, no byte on the device and its settings unchanged, no file in the working folder."""
    FORMS = (["qconsole"], ["qconsole", "-o", "qconsole.log"], ["walk:walk01", "--output", "trail.csv"],
             ["log:walk01"], [], ["-h"], ["--help"])

    def refused(self, target, form):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, "-B", str(TOOLS / "aw_serial.py"), *target, "dump", *form],
                                    cwd=tmp, capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0, result)
            self.assertIn(b"held back in this build", result.stderr)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(os.listdir(tmp), [], "a file was written")

    def test_dump_on_the_loopback_port_is_refused_without_a_connection(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen(8)
            for form in self.FORMS:
                with self.subTest(form=form):
                    self.refused(["--port", str(server.getsockname()[1])], form)
                    self.assertEqual(select.select([server], [], [], 0)[0], [], "the client connected")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty")
    def test_dump_on_a_serial_device_is_refused_without_a_byte_or_a_setting_changed(self):
        import pty
        import termios
        master, slave = pty.openpty()
        try:
            settings = termios.tcgetattr(slave)
            for form in self.FORMS:
                with self.subTest(form=form):
                    self.refused(["--device", os.ttyname(slave)], form)
                    self.assertEqual(select.select([master], [], [], 0)[0], [], "bytes were sent on the device")
                    self.assertEqual(termios.tcgetattr(slave), settings)
        finally:
            os.close(master)
            os.close(slave)

    # save_dump and the dispatch called directly, on a link made without its handshake over either transport: each
    # raises the held-back error, sends nothing and makes no file or folder. A link that did send would wait one
    # second for a reply that never comes and fail with that instead.
    def direct(self, call, link, folder):
        dest = pathlib.Path(folder) / "qconsole.log"
        if call == "save_dump":
            run = lambda: wire.save_dump(link, "qconsole", dest)
        else:
            run = lambda: wire.dispatch(argparse.Namespace(action="dump", name="qconsole", output=str(dest)), link)
        try:
            run()
        except Exception as exc:   # anything else than the held-back error fails below, with what it was
            raised = exc
        else:
            raised = None
        self.assertIsInstance(raised, ValueError, repr(raised))
        self.assertIn("held back in this build", str(raised))
        self.assertEqual(os.listdir(folder), [], "a file or folder was made")

    @staticmethod
    def link_over(transport):
        link = object.__new__(wire.Link)
        link.sock, link.seq = transport, 1
        return link

    def test_save_dump_and_the_dispatch_on_a_socket_send_nothing(self):
        for call in ("save_dump", "dispatch"):
            with self.subTest(call=call), tempfile.TemporaryDirectory() as folder:
                ours, peer = socket.socketpair()
                with ours, peer:
                    ours.settimeout(1)
                    self.direct(call, self.link_over(ours), folder)
                    self.assertEqual(select.select([peer], [], [], 0)[0], [], "bytes were sent on the socket")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty")
    def test_save_dump_and_the_dispatch_on_a_serial_device_send_nothing(self):
        import pty
        from aw_serial_run import Transport
        for call in ("save_dump", "dispatch"):
            with self.subTest(call=call), tempfile.TemporaryDirectory() as folder:
                master, slave = pty.openpty()
                try:
                    transport = Transport(slave, time.monotonic() + 1)
                    self.direct(call, self.link_over(transport), folder)
                    self.assertEqual(transport.sent, 0)
                    self.assertEqual(select.select([master], [], [], 0)[0], [], "bytes were sent on the device")
                finally:
                    os.close(master)
                    os.close(slave)

    def test_the_shipped_callables_make_no_request_and_no_output(self):
        # save_dump, the dispatch of the dump action and the dispatch of an action the tool does not know, on a link
        # that records every call: each is refused before any call on the link, with nothing on the standard output
        # or the error output and no file or folder.
        cases = {
            "save_dump": (lambda link, dest: wire.save_dump(link, "walk:probe", dest), "held back in this build"),
            "dispatch dump": (lambda link, dest: wire.dispatch(
                argparse.Namespace(action="dump", name="walk:probe", output=str(dest)), link), "held back in this build"),
            "dispatch of an unknown action": (lambda link, dest: wire.dispatch(
                argparse.Namespace(action="fetch", name="walk:probe", output=str(dest), follow=None), link),
                "unknown action: fetch"),
        }
        for case, (call, message) in cases.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                link, out, err = Recorder(), io.TextIOWrapper(io.BytesIO()), io.TextIOWrapper(io.BytesIO())
                with unittest.mock.patch.object(sys, "stdout", out), unittest.mock.patch.object(sys, "stderr", err):
                    try:
                        call(link, pathlib.Path(folder) / "walk.csv")
                    except Exception as exc:   # anything else than the refusal fails below, with what it was
                        raised = exc
                    else:
                        raised = None
                    out.flush()
                    err.flush()
                self.assertEqual(link.calls, [], "calls on the link")
                self.assertIsInstance(raised, ValueError, repr(raised))
                self.assertIn(message, str(raised))
                self.assertEqual((out.buffer.getvalue(), err.buffer.getvalue()), (b"", b""))
                self.assertEqual(os.listdir(folder), [], "a file or folder was made")


if __name__ == "__main__":
    unittest.main()
