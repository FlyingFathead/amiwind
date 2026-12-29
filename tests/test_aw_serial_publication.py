# SPDX-License-Identifier: GPL-3.0-only
"""The log dump is held back unless one invocation asks for it, and a valid wire checksum alone does not verify the
file being published.

HeldBack: without the opt-in, the dump command is refused before it opens the port or the device, and save_dump and
the command dispatch refuse it before any request, file or folder. Switch: only the exact opt-in on the command line,
or enabled=True itself in a direct call, runs it. Publication, Barriers and Survival run the dump's publication with
the opt-in. Barriers: another file put on a name the dump uses, at the moments its publication runs (os.link wrapped
once: before it starts and right after it), and a correct publication that removes no name."""
import argparse
import contextlib
import errno
import io
import os
import pathlib
import select
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import zlib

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
    """Without the opt-in, the dump command exits nonzero with the held-back message, whatever else follows it,
    and touches nothing: no connection to the port, no byte on the device and its settings unchanged, no file in
    the working folder."""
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


class Publication(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = pathlib.Path(temp.name) / "walk.csv"
        self.tmp = self.dest.with_name("walk.csv.partial")
        self.payload = b"diagnostic\n" * 52
        self.link = object.__new__(wire.Link)
        self.link.request = unittest.mock.Mock(side_effect=[
            wire.hx(len(self.payload)), self.payload[:512], self.payload[512:],
            wire.hx(zlib.crc32(self.payload))])

    def save(self):
        with contextlib.redirect_stdout(None), contextlib.redirect_stderr(io.StringIO()):
            wire.save_dump(self.link, "walk:probe", self.dest, enabled=True)

    def test_the_dispatch_with_the_opt_in_publishes(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            wire.dispatch(argparse.Namespace(action="dump", name="walk:probe", enable_dump=True,
                                             output=str(self.dest)), self.link)
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertEqual(out.getvalue(), f"{len(self.payload)} bytes, crc32={zlib.crc32(self.payload):08x} "
                                         f"{self.dest}\n")

    def test_one_byte_changed_after_close(self):
        original = wire.private
        @contextlib.contextmanager
        def bad_disk(path):
            with original(path) as stream:
                yield stream
            with open(path, "r+b") as f:
                f.write(b"!")
        with unittest.mock.patch.object(wire, "private", bad_disk):
            with self.assertRaisesRegex(ValueError, "readback"):
                self.save()
        self.assertFalse(self.dest.exists())
        self.assertNotEqual(self.tmp.read_bytes(), self.payload)

    def test_wrong_guest_crc(self):
        self.link.request.side_effect = [
            wire.hx(len(self.payload)), self.payload[:512], self.payload[512:], b"00000000"]
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.save()
        self.assertFalse(self.dest.exists())

    def test_no_clobber(self):
        self.dest.write_bytes(b"old")
        with self.assertRaises(ValueError):
            self.save()
        self.assertEqual(self.dest.read_bytes(), b"old")
        self.link.request.assert_not_called()

    def test_existing_partial_untouched(self):
        self.tmp.write_bytes(b"previous partial")
        with self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(self.tmp.read_bytes(), b"previous partial")
        self.link.request.assert_not_called()

    def test_success(self):
        self.save()
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertFalse(self.tmp.exists())


class Barriers(unittest.TestCase):
    setUp = Publication.setUp
    save = Publication.save
    other = b"0123456789\n" * 52   # as long as the dump (572 bytes), other bytes

    def success(self):
        return f"{len(self.payload)} bytes, crc32={zlib.crc32(self.payload):08x} {self.dest}\n"

    def run_save(self, before=None, after=None):
        """save_dump with its first os.link wrapped: BEFORE(src, dst) at its entry, AFTER(src, dst) right after it.
        Returns the exception it raised (None), its output and its error output."""
        real, calls = os.link, []
        def barrier(src, dst, *args, **kwargs):
            first = not calls
            calls.append(dst)
            if first and before:
                before(src, dst)
            result = real(src, dst, *args, **kwargs)
            if first and after:
                after(src, dst)
            return result
        out, err, raised = io.StringIO(), io.StringIO(), None
        with unittest.mock.patch.object(wire.os, "link", barrier), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            try:
                wire.save_dump(self.link, "walk:probe", self.dest, enabled=True)
            except (OSError, ValueError) as exc:
                raised = exc
        self.assertTrue(calls, "the dump was not published with a hard link")
        return raised, out.getvalue(), err.getvalue()

    def put_other(self, name):
        """another program's file moved onto NAME (os.replace)"""
        other = self.dest.with_name("unrelated.bin")
        other.write_bytes(self.other)
        os.replace(other, name)

    def test_another_file_on_the_partial_name_when_the_link_starts(self):
        raised, out, _ = self.run_save(before=lambda src, dst: self.put_other(self.tmp))
        self.assertIsNone(raised)
        self.assertEqual(out, self.success())
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertEqual(self.tmp.read_bytes(), self.other)

    def test_another_file_on_the_partial_name_right_after_the_link(self):
        raised, out, _ = self.run_save(after=lambda src, dst: self.put_other(self.tmp))
        self.assertIsNone(raised)
        self.assertEqual(out, self.success())
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertEqual(self.tmp.read_bytes(), self.other)

    def test_a_correct_publication_removes_no_name(self):
        # The staging folder is left, with a warning; a removal that would fail shows that none is tried.
        with unittest.mock.patch.object(wire.os, "unlink", side_effect=PermissionError(errno.EACCES, "denied")) as unlink:
            raised, out, err = self.run_save()
        self.assertIsNone(raised)
        self.assertEqual(out, self.success())
        self.assertEqual(self.dest.read_bytes(), self.payload)
        unlink.assert_not_called()
        self.assertIn("warning: published and checked; ", err)
        self.assertNotIn("denied", err)

    def test_a_destination_made_while_the_dump_runs_survives(self):
        raised, out, _ = self.run_save(before=lambda src, dst: self.dest.write_bytes(b"late"))
        self.assertIsInstance(raised, FileExistsError)
        self.assertNotIn("crc32", out)
        self.assertEqual(self.dest.read_bytes(), b"late")
        self.assertEqual(self.tmp.read_bytes(), self.payload)   # the bytes received are kept

    def test_a_partial_name_taken_while_the_dump_runs_is_not_replaced(self):
        def both(src, dst):
            self.dest.write_bytes(b"late")
            self.put_other(self.tmp)
        raised, out, err = self.run_save(before=both)
        self.assertIsInstance(raised, FileExistsError)
        self.assertNotIn("crc32", out)
        self.assertEqual(self.dest.read_bytes(), b"late")
        self.assertEqual(self.tmp.read_bytes(), self.other)
        staged = pathlib.Path(err.split("the bytes received are in ", 1)[1].split("\n", 1)[0])
        self.assertNotEqual(staged.parent, self.dest.parent)
        self.assertEqual(staged.read_bytes(), self.payload)

    def test_a_file_put_into_the_staging_folder_is_not_removed(self):
        seen = []
        def other_on_the_staged_name(src, dst):
            seen.append(pathlib.Path(src))
            self.put_other(src)
        raised, out, err = self.run_save(after=other_on_the_staged_name)
        self.assertIsNone(raised)
        self.assertEqual(out, self.success())
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertEqual(seen[0].read_bytes(), self.other)
        self.assertIn("warning", err)

    def test_names_in_the_way_are_refused_before_any_request(self):
        for case in ("the destination", "the partial name"):
            with self.subTest(case=case):
                self.setUp()
                os.symlink(self.dest.with_name("nowhere"), self.dest if case == "the destination" else self.tmp)
                with self.assertRaises((OSError, ValueError)), contextlib.redirect_stderr(io.StringIO()):
                    self.save()
                self.link.request.assert_not_called()
                self.assertEqual(sorted(p.name for p in self.dest.parent.iterdir()),
                                 ["walk.csv" if case == "the destination" else "walk.csv.partial"])

    def test_the_published_name_is_read_back_before_success(self):
        def scribble(name):
            with open(name, "r+b") as f:
                f.write(b"!")
        def copy_on(name):
            other = self.dest.with_name("copy.bin")
            other.write_bytes(self.payload)
            os.replace(other, name)
        cases = {
            "the staged file replaced when the link starts": dict(before=lambda src, dst: self.put_other(src)),
            "the published name replaced right after the link": dict(after=lambda src, dst: self.put_other(dst)),
            "the published name replaced by a copy right after the link": dict(after=lambda src, dst: copy_on(dst)),
            "the published file written to right after the link": dict(after=lambda src, dst: scribble(dst)),
        }
        for case, barrier in cases.items():
            with self.subTest(case=case):
                self.setUp()
                raised, out, _ = self.run_save(**barrier)
                self.assertIsInstance(raised, ValueError)
                self.assertIn("not the file read back", str(raised))
                self.assertNotIn("crc32", out)
                self.assertTrue(self.dest.exists())   # what is under the published name is left as it is


class Waited(Exception):
    """An open that was still waiting when the bounded guard rang (Survival.bounded)."""


class Survival(unittest.TestCase):
    """Every race leaves the bytes received somewhere it names, and says what is there.

    The same fixture as Barriers (walk:probe, 572 bytes). Each case asserts the bytes on every name that is left (the
    published name, the partial name, the staging folder), the exception, the output and the error output, line by
    line. KEPT is the line naming a dump kept after its publication's link that reads back as the bytes received,
    STILL the line after it; FILE names the dump's file kept unverified when it does not or whether it does is not
    known, CHANGED, WRITTEN and UNREAD the line after it. Before the link, FILE_AS and FILE name the dump's file kept
    unverified as the partial name or in the staging folder, DIFFERS, P_WRITTEN and P_UNREAD the line after it. COPY
    names a copy that does not read back as the bytes received, DIFFERS the line after it. The bytes received are the
    count made as they arrived, never what a file holds. RESCUED starts the name of a copy made through the dump's own
    open handle (the documented prefix), and TRIES is how many copies are made at most. left_lines are the two lines
    naming the staging folder that is left. YS are other bytes as long as the dump, written in place."""
    setUp = Publication.setUp
    other = Barriers.other
    success = Barriers.success
    run_save = Barriers.run_save
    put_other = Barriers.put_other
    KEPT = "the dump is kept, unverified, in "
    STILL = "it still reads back as the bytes received"
    FILE = "the dump's file is kept, unverified, in "
    FILE_AS = "the dump's file is kept, unverified, as "
    CHANGED = "it no longer reads back as the bytes received: it was changed in place"
    WRITTEN = "it was written to while it was read back: whether it still holds the bytes received is not known"
    UNREAD = ("it could not be read back ([Errno 5] input/output error): whether it still holds the bytes received is "
              "not known")
    DIFFERS = "it does not read back as the bytes received"
    P_WRITTEN = "it was written to while it was read back: whether it holds the bytes received is not known"
    P_UNREAD = ("it could not be read back ([Errno 5] input/output error): whether it holds the bytes received is not "
                "known")
    COPY = "an unverified copy of the dump's file as it remained is in "
    RESCUED = "rescued-"
    TRIES = 3
    YS = b"Y" * 572

    def stage(self):
        """The one staging folder left beside the published name."""
        folders = [p for p in self.dest.parent.iterdir() if p.name.startswith(".aw_serial-")]
        self.assertEqual(len(folders), 1, "the staging folder is not kept")
        return folders[0]

    def listing(self):
        return sorted(p.name for p in self.dest.parent.iterdir() if not p.name.startswith(".aw_serial-"))

    def left_lines(self, stage, name):
        """The documented lines for the staging folder STAGE that is left, NAME the dump's published or kept name."""
        return (f"{stage} is left: it may still hold a second name (a hard link) of {name}, which this tool never "
                f"removes, as no look can prove that name still holds this file when it is removed\n"
                f"a hard link is no independent backup: a write through either name changes both, the bytes stay "
                f"readable through it after {name} is removed (sensitive data too) and use space until every name "
                f"is gone; look at what {stage} holds before removing anything from it\n")

    def assert_one_private_file_under_two_names(self, staged, name):
        a, b = os.lstat(staged), os.lstat(name)
        self.assertTrue(os.path.samestat(a, b), "not one file under two names")
        self.assertEqual(a.st_nlink, 2)
        self.assertEqual(stat.S_IMODE(a.st_mode), 0o600)

    @contextlib.contextmanager
    def removals(self, act=None):
        """os.unlink, os.remove and os.rmdir wrapped: every call recorded (which, and the path), and ACT() once right
        before the first file removal, if there is one. Yields the list of calls."""
        calls, reals = [], {name: getattr(os, name) for name in ("unlink", "remove", "rmdir")}
        def wrap(name):
            def hook(path, *args, **kwargs):
                first = name != "rmdir" and not any(call[0] != "rmdir" for call in calls)
                calls.append((name, str(path)))
                if first and act:
                    act()
                return reals[name](path, *args, **kwargs)
            return hook
        with contextlib.ExitStack() as stack:
            for name in reals:
                stack.enter_context(unittest.mock.patch.object(wire.os, name, wrap(name)))
            yield calls

    def kept_path(self, err, line=KEPT):
        """The path a line of ERR names after LINE, checked to be inside the staging folder."""
        found = [x[len(line):] for x in err.splitlines() if x.startswith(line)]
        self.assertEqual(len(found), 1, err)
        path = pathlib.Path(found[0])
        self.assertEqual(path.parent, self.stage())
        return path

    def assert_failed_after_the_link(self, raised, out, err, holds, public, still=True):
        """Failed, nothing printed as published, PUBLIC under the published name, the dump kept in the staging folder
        and named (holding HOLDS), with the line that says whether it reads back as the bytes received: as the dump
        when it STILL does, as the dump's file when it was changed in place."""
        self.assertIsInstance(raised, ValueError)
        self.assertIn(f"{self.dest} is not the file read back", str(raised))
        self.assertEqual(out, "")
        line = self.KEPT if still else self.FILE
        path = self.kept_path(err, line)
        self.assertEqual(err, f"{line}{path}\n{self.STILL if still else self.CHANGED}\n")
        self.assertEqual(path.read_bytes(), holds)
        self.assertEqual(self.dest.read_bytes(), public)
        self.assertEqual(self.listing(), [self.dest.name])   # no partial name after the link
        return path

    def published_read(self, act, *, call=1, after=False):
        """wire.read_back wrapped: ACT() at the entry of its CALL-th read of a stream while the published name
        exists (after the fstat of that open file, before its first read), or right after that read when AFTER
        (before it returns, or raises for a file longer than the dump). ACT runs once."""
        real, seen, done = wire.read_back, [], []
        def hook(stream, size):
            if os.path.lexists(self.dest):
                seen.append(stream)
            mine = len(seen) == call and seen[-1] is stream and not done
            if mine and not after:
                done.append(act())
            try:
                return real(stream, size)
            finally:
                if mine and after:
                    done.append(act())
        return unittest.mock.patch.object(wire, "read_back", hook)

    def rewrite(self, data):
        """the published file written in place (the same file, opened by name and written from its start)"""
        with open(self.dest, "r+b") as f:
            f.write(data)
            f.truncate()

    def lengthen(self):
        with open(self.dest, "ab") as f:
            f.write(b"!")

    def bad_guest_crc(self):
        self.link.request.side_effect = [
            wire.hx(len(self.payload)), self.payload[:512], self.payload[512:], b"00000000"]

    def test_control_the_published_dump_and_the_staging_folder_left(self):
        with self.removals() as calls:
            raised, out, err = self.run_save()
        self.assertEqual(calls, [], "a name was removed")
        self.assertIsNone(raised)
        stage = self.stage()
        self.assertEqual((out, err), (self.success(),
                                      "warning: published and checked; " + self.left_lines(stage, self.dest)))
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertEqual(self.listing(), ["walk.csv"])
        self.assertEqual(sorted(p.name for p in stage.iterdir()), ["walk.csv"])
        self.assert_one_private_file_under_two_names(stage / "walk.csv", self.dest)

    def test_control_a_failed_dump_is_kept_as_the_partial_name(self):
        self.bad_guest_crc()
        with self.removals() as calls:
            raised, out, err = self.run_save()
        self.assertEqual(calls, [], "a name was removed")
        self.assertIsInstance(raised, ValueError)
        self.assertIn("checksum", str(raised))
        stage = self.stage()
        self.assertEqual((out, err), ("", f"the bytes received are kept as {self.tmp}\n"
                                          + self.left_lines(stage, self.tmp)))
        self.assertEqual(self.tmp.read_bytes(), self.payload)
        self.assertEqual(self.listing(), ["walk.csv.partial"])
        self.assertEqual(sorted(p.name for p in stage.iterdir()), ["walk.csv"])
        self.assert_one_private_file_under_two_names(stage / "walk.csv", self.tmp)

    def other_on_the_staging_name_at_a_removal(self):
        """ACT for removals: another file put on the staging name right before the first removal. Returns ACT and the
        list of names it put a file on."""
        put = []
        def act():
            target = self.stage() / self.dest.name
            put.append(target)
            self.put_other(target)
        return act, put

    def assert_kept(self, put, calls):
        for target in put:
            self.assertTrue(target.exists(), f"{target}, put there by another program, was removed")
        self.assertEqual(calls, [], "a name was removed")

    def test_another_file_on_the_staging_name_at_its_removal_after_a_correct_publication_is_kept(self):
        # Where the staging name used to be removed after its check, another program puts a file on it: no name is
        # removed, so that file is never taken for the dump's, and success is only what was checked.
        act, put = self.other_on_the_staging_name_at_a_removal()
        with self.removals(act) as calls:
            raised, out, err = self.run_save()
        self.assert_kept(put, calls)
        self.assertIsNone(raised)
        stage = self.stage()
        self.assertEqual((out, err), (self.success(),
                                      "warning: published and checked; " + self.left_lines(stage, self.dest)))
        self.assertEqual(self.dest.read_bytes(), self.payload)
        self.assertEqual((stage / self.dest.name).read_bytes(), self.payload)

    def test_another_file_on_the_staging_name_at_its_removal_after_a_bad_guest_checksum_is_kept(self):
        self.bad_guest_crc()
        act, put = self.other_on_the_staging_name_at_a_removal()
        with self.removals(act) as calls:
            raised, out, err = self.run_save()
        self.assert_kept(put, calls)
        self.assertIsInstance(raised, ValueError)
        self.assertIn("checksum", str(raised))
        stage = self.stage()
        self.assertEqual((out, err), ("", f"the bytes received are kept as {self.tmp}\n"
                                          + self.left_lines(stage, self.tmp)))
        self.assertEqual(self.tmp.read_bytes(), self.payload)
        self.assertEqual((stage / self.dest.name).read_bytes(), self.payload)
        self.assertEqual(self.listing(), ["walk.csv.partial"])

    def test_another_file_on_the_staging_name_right_after_the_link_survives_both_ways(self):
        # The staging name given to another file right after the publication's link, or after the partial link of a
        # bad guest checksum: that file stays, the dump's name holds the bytes received, and the lines say only what
        # the folder may hold.
        for bad in (False, True):
            with self.subTest(bad_guest_checksum=bad):
                self.setUp()
                if bad:
                    self.bad_guest_crc()
                with self.removals() as calls:
                    raised, out, err = self.run_save(after=lambda src, dst: self.put_other(src))
                self.assertEqual(calls, [], "a name was removed")
                stage = self.stage()
                self.assertEqual((stage / self.dest.name).read_bytes(), self.other)
                name = self.tmp if bad else self.dest
                self.assertEqual(name.read_bytes(), self.payload)
                if bad:
                    self.assertIsInstance(raised, ValueError)
                    self.assertEqual((out, err), ("", f"the bytes received are kept as {self.tmp}\n"
                                                      + self.left_lines(stage, self.tmp)))
                else:
                    self.assertIsNone(raised)
                    self.assertEqual((out, err), (self.success(),
                                                  "warning: published and checked; " + self.left_lines(stage, self.dest)))

    def test_a_write_through_the_staging_name_changes_the_published_file(self):
        # What the warning says: the second name is no independent backup.
        raised, out, err = self.run_save()
        self.assertIsNone(raised)
        with open(self.stage() / self.dest.name, "r+b") as f:
            f.write(b"!")
        self.assertEqual(self.dest.read_bytes(), b"!" + self.payload[1:])
        self.assertIn("a write through either name changes both", err)

    def test_the_published_name_removed_leaves_the_bytes_under_the_staging_name(self):
        # What the warning says: the bytes stay readable through the second name, and use space.
        raised, out, err = self.run_save()
        self.assertIsNone(raised)
        os.unlink(self.dest)   # by the user, after the dump: the test's own removal
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.payload)
        self.assertIn(f"the bytes stay readable through it after {self.dest} is removed (sensitive data too)", err)

    def test_the_published_name_replaced_right_after_the_link(self):
        raised, out, err = self.run_save(after=lambda src, dst: self.put_other(dst))
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertEqual(path, self.stage() / "walk.csv")   # the staging file itself, never removed

    def test_the_published_name_replaced_by_a_copy_right_after_the_link(self):
        def copy_on(src, dst):
            other = self.dest.with_name("copy.bin")
            other.write_bytes(self.payload)
            os.replace(other, dst)
        raised, out, err = self.run_save(after=copy_on)
        self.assert_failed_after_the_link(raised, out, err, self.payload, self.payload)

    def test_the_staged_file_replaced_when_the_link_starts(self):
        # The link then publishes the other file, by name; the dump's own bytes are only in its open handle.
        raised, out, err = self.run_save(before=lambda src, dst: self.put_other(src))
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertNotEqual(path.name, "walk.csv")   # a copy beside the other file, which is left as it is
        self.assertEqual((self.stage() / "walk.csv").read_bytes(), self.other)

    def test_the_published_name_replaced_on_entry_to_its_read_back(self):
        # After the fstat of the open published file and before its bytes are read: its handle still reads the dump,
        # and the staging name, looked up before and after the dump's own handle is read, still holds it.
        with self.published_read(lambda: self.put_other(self.dest)):
            raised, out, err = self.run_save()
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertEqual(path, self.stage() / "walk.csv")

    def test_the_published_and_staging_names_replaced_on_entry_to_its_read_back(self):
        # No name holds the dump any more: its own handle gives a copy, and the other files are left as they are.
        def both():
            self.put_other(self.dest)
            self.put_other(self.stage() / self.dest.name)
        with self.published_read(both):
            raised, out, err = self.run_save()
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertTrue(path.name.startswith(self.RESCUED), path)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)

    def test_the_staging_name_replaced_while_the_kept_dump_is_read_back(self):
        # The published name holds another file after the link; while the dump's own handle is read back to say what
        # is kept, the staging name is given to another file too. It is looked up again after that read: the dump's
        # own handle gives a copy, and the other file is left on the staging name.
        with self.published_read(lambda: self.put_other(self.stage() / self.dest.name)):
            raised, out, err = self.run_save(after=lambda src, dst: self.put_other(dst))
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertTrue(path.name.startswith(self.RESCUED), path)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)

    def test_a_read_error_while_the_kept_dump_is_read_back_is_not_called_a_change(self):
        def eio():
            raise OSError(errno.EIO, "input/output error")
        with self.published_read(eio):
            raised, out, err = self.run_save(after=lambda src, dst: self.put_other(dst))
        staged = self.stage() / self.dest.name
        self.assertIsInstance(raised, ValueError)
        self.assertIn(f"{self.dest} is not the file read back", str(raised))
        self.assertEqual((out, err), ("", f"{self.FILE}{staged}\n{self.UNREAD}\n"))
        self.assertEqual(staged.read_bytes(), self.payload)
        self.assertEqual(self.dest.read_bytes(), self.other)
        self.assertEqual(self.listing(), [self.dest.name])

    def rewrite_staged(self, data):
        """the dump's file written in place through the staging name (the same file, from its start)"""
        with open(self.stage() / self.dest.name, "r+b") as f:
            f.write(data)
            f.truncate()

    def test_the_kept_dump_rewritten_in_place_right_after_its_read_back_is_not_called_the_bytes_received(self):
        # The published name holds another file after the link. Right after the dump's file is read back through
        # its own handle, to say what is kept, it is rewritten in place through the staging name with as many other
        # bytes: the read saw the bytes received, the look after it sees the write, so whether the file still holds
        # them is not known. The control, with no write, keeps the dump and says so.
        for written in (False, True):
            with self.subTest(written=written):
                self.setUp()
                act = (lambda: self.rewrite_staged(self.YS)) if written else (lambda: None)
                with self.published_read(act, after=True):
                    raised, out, err = self.run_save(after=lambda src, dst: self.put_other(dst))
                staged = self.stage() / self.dest.name
                self.assertIsInstance(raised, ValueError)
                self.assertIn(f"{self.dest} is not the file read back", str(raised))
                self.assertEqual((out, err), ("", f"{self.FILE}{staged}\n{self.WRITTEN}\n" if written else
                                                  f"{self.KEPT}{staged}\n{self.STILL}\n"))
                self.assertEqual(staged.read_bytes(), self.YS if written else self.payload)
                self.assertEqual(self.dest.read_bytes(), self.other)
                self.assertEqual(self.listing(), [self.dest.name])

    def test_a_copy_of_a_dump_rewritten_after_the_link_is_not_called_the_dump(self):
        # Right after the link the dump's file is rewritten in place with other bytes and both names are given to
        # other files: the copy made through the dump's own handle holds those bytes, and is named as what it is.
        def hook(src, dst):
            with open(src, "r+b") as f:
                f.write(self.YS)
            self.put_other(src)
            self.put_other(dst)
        raised, out, err = self.run_save(after=hook)
        self.assertIsInstance(raised, ValueError)
        self.assertIn(f"{self.dest} is not the file read back", str(raised))
        copy = self.kept_path(err, self.COPY)
        self.assertEqual((out, err), ("", f"{self.COPY}{copy}\n{self.DIFFERS}\n"))
        self.assertTrue(copy.name.startswith(self.RESCUED), copy)
        self.assertEqual(copy.read_bytes(), self.YS)
        self.assertEqual(self.dest.read_bytes(), self.other)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)

    def reading(self, act, *, after):
        """wire.read_back wrapped: ACT() once, at the entry of its first read (AFTER false) or right after it (before
        it returns, or raises for a file longer than the dump)."""
        real, done = wire.read_back, []
        def hook(stream, size):
            mine = not done
            if mine and not after:
                done.append(act())
            try:
                return real(stream, size)
            finally:
                if mine and after:
                    done.append(act())
        return unittest.mock.patch.object(wire, "read_back", hook)

    def partial_rewritten(self, *names):
        """AFTER for run_save with a bad guest checksum: the dump's file rewritten in place with YS right after the
        partial link, then each of NAMES ("staged", "partial") given to another file."""
        def hook(src, dst):
            with open(src, "r+b") as f:
                f.write(self.YS)
            for name in names:
                self.put_other(src if name == "staged" else dst)
        return hook

    def test_a_bad_guest_checksum_the_dump_rewritten_and_both_names_replaced_is_named_as_a_copy(self):
        # Right after the partial link the dump's file is rewritten in place with other bytes, then both names are
        # given to other files: both other files are left, and the copy made through the dump's own handle holds the
        # bytes written in place. It is checked against the bytes received as they arrived, not against that handle,
        # so it is named as an unverified copy of the dump's file as it remained.
        self.bad_guest_crc()
        raised, out, err = self.run_save(after=self.partial_rewritten("staged", "partial"))
        self.assertIsInstance(raised, ValueError)
        self.assertIn("checksum", str(raised))
        copy = self.kept_path(err, self.COPY)
        self.assertEqual((out, err), ("", f"{self.tmp} holds another file\n{self.COPY}{copy}\n{self.DIFFERS}\n"))
        self.assertTrue(copy.name.startswith(self.RESCUED), copy)
        self.assertEqual(copy.read_bytes(), self.YS)
        self.assertEqual(self.tmp.read_bytes(), self.other)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)
        self.assertEqual(self.listing(), ["walk.csv.partial"])

    def test_a_bad_guest_checksum_and_the_dump_rewritten_is_not_kept_as_the_bytes_received(self):
        # Right after the partial link the dump's file is rewritten in place with other bytes; the partial name
        # still holds it, or is given to another file and the staging name still holds it. The name is the dump's
        # file, kept unverified, and the next line says it does not read back as the bytes received.
        for case in ("the partial name holds it", "the staging name holds it"):
            with self.subTest(case=case):
                self.setUp()
                self.bad_guest_crc()
                names = () if case == "the partial name holds it" else ("partial",)
                raised, out, err = self.run_save(after=self.partial_rewritten(*names))
                self.assertIsInstance(raised, ValueError)
                self.assertIn("checksum", str(raised))
                stage = self.stage()
                staged = stage / self.dest.name
                if names:
                    self.assertEqual((out, err), ("", f"{self.tmp} holds another file\n"
                                                      f"{self.FILE}{staged}\n{self.DIFFERS}\n"))
                    self.assertEqual(self.tmp.read_bytes(), self.other)
                else:
                    self.assertEqual((out, err), ("", f"{self.FILE_AS}{self.tmp}\n{self.DIFFERS}\n"
                                                      + self.left_lines(stage, self.tmp)))
                    self.assert_one_private_file_under_two_names(staged, self.tmp)
                    self.assertEqual(self.tmp.read_bytes(), self.YS)
                self.assertEqual(staged.read_bytes(), self.YS)
                self.assertEqual(sorted(p.name for p in stage.iterdir()), ["walk.csv"])
                self.assertEqual(self.listing(), ["walk.csv.partial"])

    def test_a_bad_guest_checksum_and_a_write_or_an_error_at_the_partial_read_back(self):
        # The partial name holds the dump's file; right after it is read back through the dump's own handle it is
        # rewritten in place (the look after the read sees the write), or its read fails: whether it holds the bytes
        # received is not known, and a read error is never called a change. The control: no write, no error.
        def eio():
            raise OSError(errno.EIO, "input/output error")
        cases = {"written": (lambda: self.rewrite_staged(self.YS), True, self.YS, self.P_WRITTEN),
                 "unread": (eio, False, self.payload, self.P_UNREAD),
                 "control": (lambda: None, True, self.payload, None)}
        for case, (act, after, holds, line) in cases.items():
            with self.subTest(case=case):
                self.setUp()
                self.bad_guest_crc()
                with self.reading(act, after=after):
                    raised, out, err = self.run_save()
                self.assertIsInstance(raised, ValueError)
                self.assertIn("checksum", str(raised))
                stage = self.stage()
                first = (f"{self.FILE_AS}{self.tmp}\n{line}\n" if line else
                         f"the bytes received are kept as {self.tmp}\n")
                self.assertEqual((out, err), ("", first + self.left_lines(stage, self.tmp)))
                self.assertEqual(self.tmp.read_bytes(), holds)
                self.assert_one_private_file_under_two_names(stage / self.dest.name, self.tmp)

    def test_other_bytes_read_back_while_the_staging_name_is_given_away_never_name_that_file(self):
        # After the link the published name holds another file and the dump's file is written in place with other
        # bytes, as many or one more. Right after the dump's own handle reads it back, before the mismatch is
        # returned, the staging name is given to another file too. Both other files are left and none is named for
        # the dump: the copy made through the handle holds the bytes written in place and is named as an unverified
        # copy, never as the bytes received. The control, the swap alone, keeps the bytes received in the copy.
        for data in (None, self.YS, self.YS + b"Y"):
            with self.subTest(written=len(data) if data else "nothing"):
                self.setUp()
                def hook(src, dst):
                    self.put_other(dst)
                    if data:
                        with open(src, "r+b") as f:
                            f.write(data)
                with self.published_read(lambda: self.put_other(self.stage() / self.dest.name), after=True):
                    raised, out, err = self.run_save(after=hook)
                self.assertIsInstance(raised, ValueError)
                self.assertIn(f"{self.dest} is not the file read back", str(raised))
                line = self.COPY if data else self.KEPT
                copy = self.kept_path(err, line)
                self.assertEqual((out, err), ("", f"{line}{copy}\n{self.DIFFERS if data else self.STILL}\n"))
                self.assertTrue(copy.name.startswith(self.RESCUED), copy)
                self.assertEqual(copy.read_bytes(), data or self.payload)
                self.assertEqual(self.dest.read_bytes(), self.other)
                self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)
                self.assertEqual(self.listing(), [self.dest.name])

    def test_a_bad_guest_checksum_other_bytes_read_back_while_the_staging_name_is_given_away(self):
        # The same before the link: a bad guest checksum, the partial name given to another file right after its
        # link and the dump's file written in place with other bytes, as many or one more; right after the dump's
        # own handle reads it back through the staging name, that name is given to another file too. Both other
        # files are left, and the copy is named as what it reads back as. The control: the swap alone.
        for data in (None, self.YS, self.YS + b"Y"):
            with self.subTest(written=len(data) if data else "nothing"):
                self.setUp()
                self.bad_guest_crc()
                def hook(src, dst):
                    self.put_other(dst)
                    if data:
                        with open(src, "r+b") as f:
                            f.write(data)
                with self.reading(lambda: self.put_other(self.stage() / self.dest.name), after=True):
                    raised, out, err = self.run_save(after=hook)
                self.assertIsInstance(raised, ValueError)
                self.assertIn("checksum", str(raised))
                if data:
                    copy = self.kept_path(err, self.COPY)
                    lines = f"{self.COPY}{copy}\n{self.DIFFERS}\n"
                else:
                    copy = self.kept_path(err, "the bytes received are in ")
                    lines = f"the bytes received are in {copy}\n"
                self.assertEqual((out, err), ("", f"{self.tmp} holds another file\n{lines}"))
                self.assertTrue(copy.name.startswith(self.RESCUED), copy)
                self.assertEqual(copy.read_bytes(), data or self.payload)
                self.assertEqual(self.tmp.read_bytes(), self.other)
                self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)
                self.assertEqual(self.listing(), ["walk.csv.partial"])

    def test_other_bytes_read_back_from_the_published_name_while_it_is_given_away(self):
        # Right after the link the dump's file is written in place with other bytes, as many or one more; right after
        # the published name is read back, before the mismatch is returned, that name is given to another file. The
        # failure says what is on the name, never that the other file holds other bytes or is longer: the name is
        # looked at after every read. The dump's file, changed in place, is kept unverified in the staging folder.
        for data in (self.YS, self.YS + b"Y"):
            with self.subTest(written=len(data)):
                self.setUp()
                def hook(src, dst):
                    with open(dst, "r+b") as f:
                        f.write(data)
                with self.published_read(lambda: self.put_other(self.dest), after=True):
                    raised, out, err = self.run_save(after=hook)
                self.assertIsInstance(raised, ValueError)
                self.assertEqual(str(raised), f"{self.dest} is not the file read back (the name was given to another "
                                              f"file while it was read back); it is left as it is")
                staged = self.stage() / self.dest.name
                self.assertEqual((out, err), ("", f"{self.FILE}{staged}\n{self.CHANGED}\n"))
                self.assertEqual(staged.read_bytes(), data)
                self.assertEqual(self.dest.read_bytes(), self.other)
                self.assertEqual(self.listing(), [self.dest.name])

    def test_a_write_seen_after_the_read_and_the_staging_name_given_away_right_after_that_look(self):
        # After the link the published name holds another file. Right after the dump's own handle reads it back, the
        # dump's file is written in place with other bytes, and right after the look that ends that read the staging
        # name is given to another file. The name is looked up again before it is named: the other file is never
        # named for the dump, and the copy made through the handle is named as what it is.
        real, armed = wire.lstat_or_none, {}
        def look(path):
            result = real(path)
            if armed.pop(pathlib.Path(path), False):   # once, at the first look at the staging name after the link
                self.put_other(path)
            return result
        def hook(src, dst):
            self.put_other(dst)
            armed[pathlib.Path(src)] = True
        with unittest.mock.patch.object(wire, "lstat_or_none", look), \
                self.published_read(lambda: self.rewrite_staged(self.YS), after=True):
            raised, out, err = self.run_save(after=hook)
        self.assertIsInstance(raised, ValueError)
        self.assertIn(f"{self.dest} is not the file read back", str(raised))
        copy = self.kept_path(err, self.COPY)
        self.assertEqual((out, err), ("", f"{self.COPY}{copy}\n{self.DIFFERS}\n"))
        self.assertTrue(copy.name.startswith(self.RESCUED), copy)
        self.assertEqual(copy.read_bytes(), self.YS)
        self.assertEqual(self.dest.read_bytes(), self.other)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)

    def test_a_bad_guest_checksum_and_the_partial_name_lost_while_it_is_read_back(self):
        # The partial name holds the dump's file after its link; right after it is read back through the dump's own
        # handle it is given to another file, or moved away. The line says what is on it now, and the staging name,
        # which still holds the dump's file, is named.
        cases = {"holds another file": lambda: self.put_other(self.tmp),
                 "is gone": lambda: os.rename(self.tmp, self.dest.with_name("moved.bin"))}
        for seen, act in cases.items():
            with self.subTest(seen=seen):
                self.setUp()
                self.bad_guest_crc()
                with self.reading(act, after=True):
                    raised, out, err = self.run_save()
                self.assertIsInstance(raised, ValueError)
                self.assertIn("checksum", str(raised))
                staged = self.stage() / self.dest.name
                self.assertEqual((out, err), ("", f"{self.tmp} {seen}\nthe bytes received are in {staged}\n"))
                self.assertEqual(staged.read_bytes(), self.payload)

    def made_then_failed(self, unreadable=None):
        """AFTER for run_save: the first link is made, then reports EIO (a link can be made and its success still be
        reported as an error); from then on a lookup of the path UNREADABLE fails with EIO, when one is given. Returns
        AFTER, the os.lstat patch and the error the link raised."""
        error, real, broken = OSError(errno.EIO, "input/output error"), os.lstat, []
        def lstat(path, *args, **kwargs):
            if broken and unreadable is not None and pathlib.Path(path) == unreadable:
                raise OSError(errno.EIO, "input/output error")
            return real(path, *args, **kwargs)
        def after(src, dst):
            broken.append(True)
            raise error
        return after, unittest.mock.patch.object(wire.os, "lstat", lstat), error

    def test_a_publication_link_made_that_reports_an_error(self):
        # The publication's link is made, then reports an error. The published name holds the dump's file: that is
        # said, nothing is reported as published or removed, no partial name is made, and the dump is kept in the
        # staging folder as after the link. When the published name cannot be looked up then, that is said, and the
        # dump is kept as the partial name, as before the publication.
        for unreadable in (False, True):
            with self.subTest(lookup_fails=unreadable):
                self.setUp()
                after, patch, error = self.made_then_failed(self.dest if unreadable else None)
                with self.removals() as calls, patch:
                    raised, out, err = self.run_save(after=after)
                self.assertEqual(calls, [], "a name was removed")
                self.assertIs(raised, error)
                stage = self.stage()
                staged = stage / self.dest.name
                tail = "; it is not confirmed as published and is left as it is\n"
                if unreadable:
                    self.assertEqual((out, err), ("", f"{self.dest} could not be looked up ({error}) after its link "
                                                      f"reported an error ({error}): whether it holds the dump's file "
                                                      f"is not known{tail}the bytes received are kept as {self.tmp}\n"
                                                      + self.left_lines(stage, self.tmp)))
                    self.assertEqual(self.listing(), [self.dest.name, self.tmp.name])
                    self.assertEqual(self.tmp.read_bytes(), self.payload)
                else:
                    self.assertEqual((out, err), ("", f"{self.dest} holds the dump's file although its link reported "
                                                      f"an error ({error}){tail}{self.KEPT}{staged}\n{self.STILL}\n"))
                    self.assertEqual(self.listing(), [self.dest.name])
                    self.assert_one_private_file_under_two_names(staged, self.dest)
                self.assertEqual(self.dest.read_bytes(), self.payload)

    def test_a_bad_guest_checksum_and_a_partial_link_made_that_reports_an_error(self):
        # The partial name's link is made, then reports an error. The partial name holds the dump's file: that is
        # said, and it is checked and named as any kept name. When it cannot be looked up then, that is said, and the
        # staging name, which holds the dump's file, is named.
        for unreadable in (False, True):
            with self.subTest(lookup_fails=unreadable):
                self.setUp()
                self.bad_guest_crc()
                after, patch, error = self.made_then_failed(self.tmp if unreadable else None)
                with self.removals() as calls, patch:
                    raised, out, err = self.run_save(after=after)
                self.assertEqual(calls, [], "a name was removed")
                self.assertIsInstance(raised, ValueError)
                self.assertIn("checksum", str(raised))
                stage = self.stage()
                staged = stage / self.dest.name
                if unreadable:
                    lines = (f"{self.tmp} could not be looked up ({error}) after its link reported an error ({error}): "
                             f"whether it holds the dump's file is not known\nthe bytes received are in {staged}\n")
                else:
                    lines = (f"{self.tmp} holds the dump's file although its link reported an error ({error})\n"
                             f"the bytes received are kept as {self.tmp}\n" + self.left_lines(stage, self.tmp))
                self.assertEqual((out, err), ("", lines))
                self.assert_one_private_file_under_two_names(staged, self.tmp)
                self.assertEqual(self.tmp.read_bytes(), self.payload)
                self.assertEqual(self.listing(), [self.tmp.name])

    @contextlib.contextmanager
    def bounded(self, seconds=3.0):
        """The bounded guard: SIGALRM after SECONDS, and again every SECONDS, raises Waited in whatever is waiting
        then, so an open that must never wait fails the test instead of hanging it. Skipped without named pipes or an
        interval timer in this thread."""
        if not hasattr(os, "mkfifo") or not hasattr(signal, "setitimer") or \
                threading.current_thread() is not threading.main_thread():
            self.skipTest("no named pipe or interval timer here")
        def ring(signum, frame):
            raise Waited(f"an open was still waiting after {seconds} s")
        previous = signal.signal(signal.SIGALRM, ring)
        signal.setitimer(signal.ITIMER_REAL, seconds, seconds)
        try:
            yield
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)

    def put_pipe(self, name):
        """a named pipe with no writer moved onto NAME (os.replace): an open of it for reading that waits never
        returns"""
        pipe = self.dest.with_name("pipe")
        os.mkfifo(pipe, 0o600)
        os.replace(pipe, name)

    def opening(self, which, act):
        """os.open wrapped: ACT() once, right before the first open for reading only of a path WHICH(path) is true
        for: after every lookup of that name, before the open itself."""
        real, done = os.open, []
        def hook(path, flags, *args, **kwargs):
            if not done and not flags & (os.O_WRONLY | os.O_RDWR) and which(path):
                done.append(act())
            return real(path, flags, *args, **kwargs)
        return unittest.mock.patch.object(wire.os, "open", hook)

    def is_staged(self, path):
        path = pathlib.Path(path)
        return path.name == self.dest.name and path.parent.name.startswith(".aw_serial-")

    def test_no_open_waits_on_a_pipe_put_on_the_published_name(self):
        # After the link the published name is given to a named pipe with no writer: before it is looked up to be
        # read back, or between that lookup and the open. The open never waits on it (the bounded guard would
        # interrupt it): the pipe is left as it is, nothing is reported as published, and the dump is kept in the
        # staging folder.
        cases = {"before the lookup": ("it holds another file",
                                       dict(after=lambda src, dst: self.put_pipe(dst)), contextlib.nullcontext),
                 "between the lookup and the open": ("it is another file", {}, lambda: self.opening(
                     lambda path: pathlib.Path(path) == self.dest, lambda: self.put_pipe(self.dest)))}
        for when, (seen, barrier, patch) in cases.items():
            with self.subTest(when=when):
                self.setUp()
                with self.bounded(), patch():
                    raised, out, err = self.run_save(**barrier)
                self.assertIsInstance(raised, ValueError)
                self.assertEqual(str(raised), f"{self.dest} is not the file read back ({seen}); it is left as it is")
                staged = self.stage() / self.dest.name
                self.assertEqual((out, err), ("", f"{self.KEPT}{staged}\n{self.STILL}\n"))
                self.assertTrue(stat.S_ISFIFO(os.lstat(self.dest).st_mode))
                self.assertEqual(staged.read_bytes(), self.payload)
                self.assertEqual(self.listing(), [self.dest.name])

    def test_no_open_waits_on_a_pipe_put_on_the_staging_name(self):
        # Right after the dump's file is made, its staging name is given to a named pipe with no writer: before the
        # lookup that comes before the dump's own handle is opened, or between that lookup and the open. The open
        # never waits on it: no request is made, the pipe is left as it is, and the message says that the bytes
        # received could not be kept (none had arrived).
        original = wire.private
        @contextlib.contextmanager
        def private(path):
            with original(path) as stream:
                self.put_pipe(path)
                yield stream
        cases = {"before the lookup": ("it holds another file", lambda: unittest.mock.patch.object(
                     wire, "private", private)),
                 "between the lookup and the open": ("it is another file", lambda: self.opening(
                     self.is_staged, lambda: self.put_pipe(self.stage() / self.dest.name)))}
        for when, (seen, patch) in cases.items():
            with self.subTest(when=when):
                self.setUp()
                with self.bounded(), patch():
                    raised, out, err = self.run_plain()
                self.assertIsInstance(raised, ValueError)
                stage = self.stage()
                staged = stage / self.dest.name
                self.assertEqual(str(raised), f"{staged} is not the file this dump wrote ({seen})")
                self.link.request.assert_not_called()
                self.assertEqual((out, err), ("", f"{stage} kept: it holds no file or one this dump did not write\n"
                                                  f"the bytes received could not be kept: the dump's file could not "
                                                  f"be opened again\n"))
                self.assertTrue(stat.S_ISFIFO(os.lstat(staged).st_mode))
                self.assertEqual(self.listing(), [])

    def taking_copies(self, count):
        """tempfile.mkstemp wrapped: each of the first COUNT files it makes has its name given to another file right
        after it is made, while the dump's handle on it stays open. Returns the patch and the list of names made."""
        real, made = tempfile.mkstemp, []
        def mkstemp(*args, **kwargs):
            fd, path = real(*args, **kwargs)
            made.append(pathlib.Path(path))
            if len(made) <= count:
                self.put_other(path)
            return fd, path
        return unittest.mock.patch.object(wire.tempfile, "mkstemp", mkstemp), made

    def unverified(self, path):
        return f"{path} could not be verified (holds another file): it is left as it is\n"

    def test_a_copy_whose_name_is_taken_right_after_it_is_made_is_never_named(self):
        # No name holds the dump (after the link: both names given to other files; before it, a bad guest checksum
        # and the staging name given to another file when the partial link starts), so a copy is made. Its name is
        # taken right after it is made: that name is left as it is, and a fresh copy is read back through its own
        # name, with both handles still open, before it is named.
        def both(src, dst):
            self.put_other(dst)
            self.put_other(src)
        for case in ("after the link", "before the link"):
            with self.subTest(case=case):
                self.setUp()
                patch, made = self.taking_copies(1)
                if case == "after the link":
                    with patch:
                        raised, out, err = self.run_save(after=both)
                    self.assertEqual(len(made), 2, err)
                    self.assertEqual(err, f"{self.unverified(made[0])}{self.KEPT}{made[1]}\n{self.STILL}\n")
                    self.assertIn(f"{self.dest} is not the file read back", str(raised))
                    self.assertEqual(self.dest.read_bytes(), self.other)
                else:
                    self.bad_guest_crc()
                    with patch:
                        raised, out, err = self.run_save(before=lambda src, dst: self.put_other(src))
                    self.assertEqual(len(made), 2, err)
                    self.assertEqual(err, f"{self.tmp} holds another file\n{self.unverified(made[0])}"
                                          f"the bytes received are in {made[1]}\n")
                    self.assertIn("checksum", str(raised))
                    self.assertEqual(self.tmp.read_bytes(), self.other)
                self.assertIsInstance(raised, ValueError)
                self.assertEqual(out, "")
                self.assertEqual([p.parent for p in made], [self.stage()] * 2)
                self.assertEqual(made[0].read_bytes(), self.other)      # the other program's file, left
                self.assertEqual(made[1].read_bytes(), self.payload)    # the copy named holds the bytes received
                self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)

    def test_no_copy_is_named_when_no_name_of_its_own_holds_it(self):
        # Every copy's name taken right after it is made: after TRIES copies the message says none could be
        # verified, names no copy, and every other file is left as it is.
        def both(src, dst):
            self.put_other(dst)
            self.put_other(src)
        patch, made = self.taking_copies(100)
        with patch:
            raised, out, err = self.run_save(after=both)
        self.assertEqual(len(made), self.TRIES, err)
        self.assertIsInstance(raised, ValueError)
        self.assertEqual(out, "")
        self.assertEqual(err, "".join(self.unverified(p) for p in made)
                         + f"the bytes received could not be kept: no copy could be verified through its name "
                           f"({self.TRIES} tries)\n")
        for p in made:
            self.assertEqual(p.read_bytes(), self.other)
        self.assertEqual(self.dest.read_bytes(), self.other)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.other)

    def test_the_published_file_rewritten_in_place_before_read_back_returns(self):
        # A hard link cannot keep the bytes apart from a change made in place: both names show it, and it says so.
        with self.published_read(lambda: self.rewrite(self.other), after=True):
            raised, out, err = self.run_save()
        self.assert_failed_after_the_link(raised, out, err, self.other, self.other, still=False)

    def test_the_published_file_lengthened_in_place_before_read_back_returns(self):
        with self.published_read(self.lengthen, after=True):
            raised, out, err = self.run_save()
        path = self.assert_failed_after_the_link(raised, out, err, self.payload + b"!", self.payload + b"!",
                                                 still=False)
        self.assertEqual(path, self.stage() / "walk.csv")
        self.assertIn("it was written to", str(raised))

    def test_the_published_file_touched_before_read_back_returns(self):
        def touch():
            st = os.stat(self.dest)
            os.utime(self.dest, ns=(st.st_atime_ns, st.st_mtime_ns - 1000000000))
        with self.published_read(touch, after=True):
            raised, out, err = self.run_save()
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.payload)
        self.assertEqual(path, self.stage() / "walk.csv")
        self.assertIn("it was written to", str(raised))

    def test_the_published_file_written_to_right_after_the_link(self):
        def scribble(src, dst):
            with open(dst, "r+b") as f:
                f.write(b"!")
        raised, out, err = self.run_save(after=scribble)
        changed = b"!" + self.payload[1:]
        self.assert_failed_after_the_link(raised, out, err, changed, changed, still=False)

    def test_a_bad_guest_checksum_and_the_partial_name_replaced_right_after_its_link(self):
        self.bad_guest_crc()
        raised, out, err = self.run_save(after=lambda src, dst: self.put_other(dst))
        self.assertIsInstance(raised, ValueError)
        self.assertIn("checksum", str(raised))
        staged = self.stage() / "walk.csv"
        self.assertEqual((out, err), ("", f"{self.tmp} holds another file\nthe bytes received are in {staged}\n"))
        self.assertEqual(staged.read_bytes(), self.payload)
        self.assertEqual(self.tmp.read_bytes(), self.other)
        self.assertEqual(self.listing(), ["walk.csv.partial"])

    def run_plain(self):
        """save_dump as it is: the exception it raised (None), its output and its error output."""
        out, err, raised = io.StringIO(), io.StringIO(), None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                wire.save_dump(self.link, "walk:probe", self.dest, enabled=True)
            except (OSError, ValueError) as exc:
                raised = exc
        return raised, out.getvalue(), err.getvalue()

    def assert_copied_before_the_link(self, raised, out, err, first):
        """A bad guest checksum, FIRST the error output's first line, then the copy the dump's own handle made in the
        staging folder named, holding the bytes received; the other file is left on the staging name."""
        self.assertIsInstance(raised, ValueError)
        self.assertIn("checksum", str(raised))
        copy = self.kept_path(err, "the bytes received are in ")
        self.assertEqual((out, err), ("", f"{first}the bytes received are in {copy}\n"))
        self.assertTrue(copy.name.startswith(self.RESCUED), copy)
        self.assertEqual(copy.read_bytes(), self.payload)
        self.assertEqual((self.stage() / "walk.csv").read_bytes(), self.other)
        return copy

    def test_a_bad_guest_checksum_and_the_staging_name_replaced_when_the_partial_link_starts(self):
        # The link then puts the other file on the partial name; the staging name is looked up again before it is
        # named, and holds the other file: the dump's own handle gives the copy.
        self.bad_guest_crc()
        raised, out, err = self.run_save(before=lambda src, dst: self.put_other(src))
        self.assert_copied_before_the_link(raised, out, err, f"{self.tmp} holds another file\n")
        self.assertEqual(self.tmp.read_bytes(), self.other)
        self.assertEqual(self.listing(), ["walk.csv.partial"])

    def test_a_bad_guest_checksum_the_partial_name_taken_and_the_staging_name_replaced(self):
        # The partial link fails (the name is taken), and the staging name holds another file by then.
        def both(src, dst):
            self.put_other(dst)
            self.put_other(src)
        self.bad_guest_crc()
        raised, out, err = self.run_save(before=both)
        self.assert_copied_before_the_link(raised, out, err, "")
        self.assertEqual(self.tmp.read_bytes(), self.other)
        self.assertEqual(self.listing(), ["walk.csv.partial"])

    def long_names(self):
        """The fixture with the longest destination name whose partial name still fits (NAME_MAX, 255 bytes)."""
        limit = os.pathconf(self.dest.parent, "PC_NAME_MAX")
        self.dest = self.dest.with_name("w" * (limit - len(".partial") - len(".csv")) + ".csv")
        self.tmp = self.dest.with_name(self.dest.name + ".partial")
        self.assertEqual(len(self.tmp.name), limit)

    def test_a_copy_for_the_longest_name_that_fits(self):
        # Both names given to other files right after the link, so only the dump's own handle holds the bytes: the
        # copy's short name fits where the name of the dump does.
        self.long_names()
        def both(src, dst):
            self.put_other(dst)
            self.put_other(src)
        raised, out, err = self.run_save(after=both)
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertTrue(path.name.startswith(self.RESCUED), path)

    def test_a_staging_name_that_cannot_be_looked_up_after_the_link_is_not_taken_for_the_dump(self):
        # The published name replaced right after the link, and the lookup of the staging name fails (EIO), not "no
        # file": the dump's own handle gives the copy, and the failure is never taken for the dump's file.
        real, gone = os.lstat, []
        def lstat(path, *args, **kwargs):
            p = pathlib.Path(path)
            if gone and p.name == self.dest.name and p.parent.name.startswith(".aw_serial-"):
                raise OSError(errno.EIO, "input/output error", str(path))
            return real(path, *args, **kwargs)
        def replaced(src, dst):
            gone.append(True)
            self.put_other(dst)
        with unittest.mock.patch.object(wire.os, "lstat", lstat):
            raised, out, err = self.run_save(after=replaced)
        path = self.assert_failed_after_the_link(raised, out, err, self.payload, self.other)
        self.assertTrue(path.name.startswith(self.RESCUED), path)

    def test_a_check_that_fails_still_names_a_copy(self):
        # keep_partial (before the link) and keep_stage (after it) raising: the failure is printed, the staging
        # folder is left, and the dump's own handle gives a copy that is named.
        cases = {"keep_partial": dict(bad=True, barrier={}),
                 "keep_stage": dict(bad=False, barrier=dict(after=lambda src, dst: self.put_other(dst)))}
        for check, case in cases.items():
            with self.subTest(check=check):
                self.setUp()
                if case["bad"]:
                    self.bad_guest_crc()
                with unittest.mock.patch.object(wire, check, side_effect=RuntimeError("a broken check")):
                    # before the link the broken keep_partial makes no link at all: no barrier to count
                    raised, out, err = self.run_save(**case["barrier"]) if case["barrier"] else self.run_plain()
                self.assertIsInstance(raised, ValueError)
                copy = self.kept_path(err, "the bytes received are in ")
                self.assertEqual((out, err), ("", f"the dump's files could not be checked: a broken check; "
                                                  f"{self.stage()} is left as it is\n"
                                                  f"the bytes received are in {copy}\n"))
                self.assertTrue(copy.name.startswith(self.RESCUED), copy)
                self.assertEqual(copy.read_bytes(), self.payload)

    def test_a_check_that_fails_after_the_dump_is_rewritten_names_an_unverified_copy(self):
        # keep_partial rewrites the dump's file in place with other bytes, then raises: the copy made through the
        # dump's own handle holds those bytes and is named as what it is, never as the bytes received.
        def broken(*args):
            self.rewrite_staged(self.YS)
            raise RuntimeError("a broken check")
        self.bad_guest_crc()
        with unittest.mock.patch.object(wire, "keep_partial", side_effect=broken):
            raised, out, err = self.run_plain()
        self.assertIsInstance(raised, ValueError)
        copy = self.kept_path(err, self.COPY)
        self.assertEqual((out, err), ("", f"the dump's files could not be checked: a broken check; "
                                          f"{self.stage()} is left as it is\n{self.COPY}{copy}\n{self.DIFFERS}\n"))
        self.assertTrue(copy.name.startswith(self.RESCUED), copy)
        self.assertEqual(copy.read_bytes(), self.YS)
        self.assertEqual((self.stage() / self.dest.name).read_bytes(), self.YS)


class FakeGuest:
    """A guest on the loopback port, on the real wire codec, for one connection: it answers the handshake and the dump
    requests (F, J, K) for the logs it is given, refuses anything else, and records every request op it is sent."""
    def __init__(self, logs):
        self.logs, self.requests = logs, []
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(8)
        self.port = self.server.getsockname()[1]
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        self.server.settimeout(60)
        try:
            conn, _ = self.server.accept()
        except OSError:
            return
        data = b""
        with conn, conn.makefile("rb") as requests:
            for line in requests:
                seq, op, payload = wire.decode(line)
                self.requests.append(op)
                if op == b"?":
                    body = wire.hx(1)
                elif op == b"F" and payload in self.logs:
                    data = self.logs[payload]
                    body = wire.hx(len(data))
                elif op == b"J":
                    at = int(payload, 16)
                    body = data[at:at + 512]
                elif op == b"K":
                    body = wire.hx(zlib.crc32(data))
                else:
                    conn.sendall(wire.frame(seq, b"E", b"not served here"))
                    continue
                conn.sendall(wire.frame(seq, b"A", body))

    def waiting(self):
        """True when a connection waits on the port that this guest has not taken."""
        return select.select([self.server], [], [], 0)[0] != []


class Switch(unittest.TestCase):
    """The held-back dump runs only when one invocation asks for it: DUMP_OPT_IN, the exact word, on the command line
    of that run (before or after the word dump), or enabled=True itself in a direct call. Nothing else turns it on: a
    word that only looks like it, a value after "--", an environment variable, a value that is only true, an earlier
    run. Any other command refuses the word."""
    payload = b"diagnostic\n" * 52

    def client(self, args, cwd, env=None):
        return subprocess.run([sys.executable, "-B", str(TOOLS / "aw_serial.py"), *args], cwd=cwd,
                              capture_output=True, timeout=60, env=env)

    def test_the_command_with_the_opt_in_downloads_one_log_in_that_run_only(self):
        # The real client against a guest on the loopback port, the opt-in after or before the word dump: the log is
        # downloaded, published and checked, with the warning that names the staging folder. The next run, without
        # the opt-in, is refused before it connects.
        for where in ("after dump", "before dump"):
            with self.subTest(opt_in=where):
                self.one_run_with_the_opt_in(where)

    def test_another_command_refuses_the_opt_in(self):
        with socket.socket() as server, tempfile.TemporaryDirectory() as tmp:
            server.bind(("127.0.0.1", 0))
            server.listen(8)
            result = self.client(["--port", str(server.getsockname()[1]), "state", wire.DUMP_OPT_IN], tmp)
            self.assertEqual(result.returncode, 2, result)
            self.assertIn(b"unrecognized arguments: " + wire.DUMP_OPT_IN.encode(), result.stderr)
            self.assertEqual(os.listdir(tmp), [])
            self.assertEqual(select.select([server], [], [], 0)[0], [], "the client connected")

    def one_run_with_the_opt_in(self, where):
        guest = FakeGuest({b"qconsole": self.payload})
        words = ["dump", wire.DUMP_OPT_IN] if where == "after dump" else [wire.DUMP_OPT_IN, "dump"]
        try:
            with tempfile.TemporaryDirectory() as tmp:
                result = self.client(["--port", str(guest.port), *words, "qconsole", "-o", "qconsole.log"], tmp)
                guest.thread.join(60)
                self.assertEqual(result.returncode, 0, result)
                self.assertEqual(result.stdout, f"{len(self.payload)} bytes, crc32={zlib.crc32(self.payload):08x} "
                                                f"qconsole.log\n".encode())
                self.assertTrue(result.stderr.startswith(b"warning: published and checked; "), result.stderr)
                folder = pathlib.Path(tmp)
                self.assertEqual((folder / "qconsole.log").read_bytes(), self.payload)
                stages = [p for p in folder.iterdir() if p.name.startswith(".aw_serial-")]
                self.assertEqual(len(stages), 1)
                self.assertEqual(sorted(p.name for p in folder.iterdir() if p not in stages), ["qconsole.log"])
                again = self.client(["--port", str(guest.port), "dump", "qconsole", "-o", "again.log"], tmp)
                self.assertEqual(again.returncode, 2, again)
                self.assertIn(b"held back in this build", again.stderr)
                self.assertFalse((folder / "again.log").exists())
                self.assertFalse(guest.waiting(), "the run without the opt-in connected")
        finally:
            guest.server.close()
        self.assertEqual(guest.requests, [b"?", b"F", b"J", b"J", b"K"])

    def test_only_the_exact_opt_in_runs_the_dump(self):
        # A word that only looks like the opt-in, the opt-in as a value after "--", or an environment that might be
        # meant to turn it on: refused before any connection, with nothing written.
        env = dict(os.environ, AW_SERIAL_DUMP="1", AW_SERIAL_ENABLE_DUMP="1", ENABLE_DUMP="1", AW_DUMP="1")
        forms = {
            "no opt-in, with an environment": (["qconsole", "-o", "q.log"], env),
            "an abbreviation": (["--enable", "qconsole", "-o", "q.log"], None),
            "with a value": ([wire.DUMP_OPT_IN + "=1", "qconsole", "-o", "q.log"], None),
            "in capitals": ([wire.DUMP_OPT_IN.upper(), "qconsole", "-o", "q.log"], None),
            "with an underscore": (["--enable_dump", "qconsole", "-o", "q.log"], None),
            "as a value after --": (["qconsole", "-o", "q.log", "--", wire.DUMP_OPT_IN], None),
        }
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen(8)
            port = str(server.getsockname()[1])
            for case, (form, environment) in forms.items():
                with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                    result = self.client(["--port", port, "dump", *form], tmp, environment)
                    self.assertEqual(result.returncode, 2, result)
                    self.assertEqual(result.stdout, b"")
                    self.assertIn(b"held back in this build", result.stderr)
                    self.assertEqual(os.listdir(tmp), [], "a file was written")
                    self.assertEqual(select.select([server], [], [], 0)[0], [], "the client connected")

    def test_the_direct_calls_run_only_with_true_itself(self):
        # save_dump and the dispatch with a value that is not True itself: refused before any call on the link,
        # with no file or folder. The opt-in is given only by name.
        for value in (False, None, 0, 1, "yes", [True]):
            with self.subTest(enabled=value), tempfile.TemporaryDirectory() as folder:
                link = Recorder()
                dest = pathlib.Path(folder) / "q.log"
                calls = (lambda: wire.save_dump(link, "qconsole", dest, enabled=value),
                         lambda: wire.dispatch(argparse.Namespace(action="dump", name="qconsole", enable_dump=value,
                                                                  output=str(dest)), link))
                for call in calls:
                    with self.assertRaises(wire.DumpHeldBack):
                        call()
                self.assertEqual(link.calls, [], "calls on the link")
                self.assertEqual(os.listdir(folder), [], "a file or folder was made")
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(TypeError):
            wire.save_dump(Recorder(), "qconsole", pathlib.Path(folder) / "q.log", True)


if __name__ == "__main__":
    unittest.main()
