# SPDX-License-Identifier: GPL-3.0-only
"""Serial console, RAM script, log and position checks with a simulated guest."""
import ast
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
sys.path.insert(0, str(ROOT / "tools"))
import aw_serial as wire
import aw_serial_run as runner
import test_aga_native_source as native

UBSAN = ["-fsanitize=undefined", "-fno-sanitize-recover=all"]


def executor_sources():
    """The engine sources tests/test_exec.py links the executor fixture (tests/aga_exec_test.c) with, read from that
    file's compile_run call, never copied here: a source the fixture comes to need is then linked by both tests (the
    held clock's rules, aw_menudelay_rules.c, were once added to that list only, and this link failed). [] when the
    call is not found."""
    tree = ast.parse((ROOT / "tests/test_exec.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "compile_run" and len(node.args) >= 2
                and isinstance(node.args[0], ast.Constant) and node.args[0].value == "aga_exec_test.c"
                and isinstance(node.args[1], ast.List)):
            return [e.right.value for e in node.args[1].elts
                    if isinstance(e, ast.BinOp) and isinstance(e.right, ast.Constant) and isinstance(e.right.value, str)]
    return []


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux serial fixtures")
class Stream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.binary = cls.root / "fixture"
        subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror","-I",str(SRC),
                        str(ROOT/"tests/aga_serial_test.c"), str(SRC/"aw_exec_rules.c"),
                        "-o",str(cls.binary)],check=True)

    @contextmanager
    def peer(self, mode="ok"):
        sock, guest = socket.socketpair()
        with sock, guest, subprocess.Popen([self.binary],cwd=self.root,stdin=guest,stdout=guest,
                    env=dict(os.environ,AW_SERIAL_FIXTURE=mode)) as proc:
            sock.settimeout(2)
            try:
                yield wire.Link(sock)
            finally:
                sock.shutdown(socket.SHUT_RDWR)
                self.assertEqual(proc.wait(timeout=2),0)

    def test_commands_and_line_sequence(self):
        with self.peer("lines") as link:
            pos, data, *info = link.history()
            self.assertEqual(data, b"x"*512+b"end\na\nb\n")
            self.assertEqual((pos,info),((520,3),[0,False,False]))
            self.assertIn(b"accepted",link.command("dbg goto waypoint r001 walk path"))
            after, data, *info = link.history(pos)
            self.assertEqual(data,b"test log\n")
            self.assertEqual((after,info),((529,4),[3,False,False]))
            self.assertEqual(link.history(after)[1],b"")
            for bad in ("dbg status\nquit","a|b","a>>b","a;b","\x1b","a"*256):
                with self.assertRaises(ValueError):
                    link.command(bad)

    def test_overrun_detected(self):
        with self.peer("overflow") as link:
            pos,data,start,lost,partial = link.history()
            self.assertEqual(data,(b"line\n"*5000)[-16384:])
            self.assertEqual(start,5000-data.count(b"\n"))
            self.assertTrue(lost and partial)
            with self.assertRaisesRegex(ValueError,"log gap"):
                link.history((0,0))
            with self.assertRaisesRegex(ValueError,"expired"):
                link.request(b"D",wire.hx(0)+wire.hx(1))

    def test_script_full_size_and_bad_inputs(self):
        with self.peer() as link:
            self.assertTrue(link.script(b"# script\n"+b"x"*65527).startswith(b"accepted serial-"))
            for invalid in (b"", b"x"*65537, b"a\0", b"bad"):
                with self.assertRaises(ValueError):
                    link.script(invalid)
            t = link.put(b"# script\n",script=True)
            with self.assertRaises(ValueError):
                link.request(b"R",t)
            self.assertTrue(link.request(b"X",t).startswith(b"accepted"))
            with self.assertRaises(ValueError):
                link.request(b"X",t)

    def test_readonly(self):
        with self.peer("readonly") as link:
            self.assertTrue(link.history()[1])
            for op in b"UBPGXR":
                with self.assertRaisesRegex(ValueError,"read only"):
                    link.request(bytes([op]))

    def test_log_files(self):
        with self.peer() as link:
            for key,path in (("qconsole","qconsole.log"),("profile","walk-profile.csv"),
                             ("log:A","logs/A.log"),("combat:A","logs/A/combat.csv"),
                             ("frames:A","logs/A/frames.csv"),("walk:A","logs/writemap/A.csv")):
                content = bytes(range(256))*7 + b"\x00\n"
                f = self.root/path
                f.parent.mkdir(exist_ok=True,parents=True)
                f.write_bytes(content)
                out = io.BytesIO()
                self.assertEqual(link.dump(wire.log_key(key),out),(len(content),wire.zlib.crc32(content)))
                self.assertEqual(out.getvalue(),content)
            for bad in (b"l:../file",b"l:DF0:a",b"c:/",b"l:a\0",b"l:"+b"x"*27,b"f:",b"other"):
                with self.assertRaises(ValueError):
                    link.request(b"F",bad)
            link.request(b"F",b"qconsole")
            with self.assertRaises(ValueError):
                link.request(b"J",wire.hx(512))
            with self.assertRaises(ValueError):
                link.request(b"K")

    def test_track(self):
        data=io.BytesIO()
        s={"screen":"game","ticks":"31","scene":"balmora","global":"-21319 -18232 1214",
           "batch":"r1 running 2 3","heading":"270"}
        runner.sample(data,{"session":"emu1"},s)
        s["screen"]="menu"
        runner.sample(data,{"session":"emu1"},s)
        first,last=map(json.loads,data.getvalue().splitlines())
        self.assertEqual(first["global"],[-21319,-18232,1214])
        self.assertEqual(first["heading"],270)
        self.assertIsNone(last["global"])

    def test_console_loopback(self):
        with socket.socket() as listen:
            listen.bind(("127.0.0.1",0))
            listen.listen(1)
            listen.settimeout(4)
            def serve():
                conn,_=listen.accept()
                with conn:
                    subprocess.run([self.binary],cwd=self.root,stdin=conn,stdout=conn,timeout=6,
                                   env=dict(os.environ, AW_SERIAL_FIXTURE="lines"),check=True)
            th=threading.Thread(target=serve)
            th.start()
            result=subprocess.run([sys.executable,"-B",str(ROOT/"tools/aw_serial.py"),
                "--port",str(listen.getsockname()[1]),"console","--follow","console.txt",
                "--track","live.jsonl","--session","emu2"],input=b"dbg status\n/history\n/quit\n",
                cwd=self.root,capture_output=True,timeout=6)
            th.join(7)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(b"1 dbg status",result.stdout)
            self.assertIn(b"test log\n",result.stdout)
            self.assertTrue((self.root/"console.txt").read_bytes().endswith(b"test log\n"))
            self.assertIn(b"4 529\n",(self.root/"console.txt.lines").read_bytes())
            self.assertEqual(json.loads((self.root/"live.jsonl").read_text().splitlines()[0])["session"],"emu2")


class ConsoleGuest:
    """A guest that answers at once and keeps every call with its time: an empty log, S, and console commands
    (COMMAND_RESULTS: one result or exception per command, then accepted).

    SILENT_AFTER (a number of requests) or SILENT_AFTER_COMMAND: the guest goes silent then, and every later request
    is kept and times out at once (a real link waits for its timeout, eight seconds on the emulator port)."""

    def __init__(self, *command_results, delay=0.0, silent_after=None, silent_after_command=False):
        self.calls = []
        self.command_results = list(command_results)
        self.delay = delay   # seconds each command takes
        self.silent_after = silent_after
        self.silent_after_command = silent_after_command
        self.silent = False

    def answer(self, kind, arg):
        self.calls.append((time.monotonic(), kind, arg))
        if self.silent or (self.silent_after is not None and len(self.calls) > self.silent_after):
            self.silent = True
            raise TimeoutError("the guest did not answer")

    def history(self, cursor=None):
        self.answer("history", None)
        return (0, 0), b"", 0, False, False

    def request(self, op, payload=b""):
        self.answer("request", op)
        if op == b"S":
            return b"ticks 31\nscreen menu\nscene start\nbatch \nend\n"
        raise AssertionError(f"unexpected request {op!r}")

    def command(self, text):
        self.answer("command", text)
        self.silent = self.silent_after_command
        time.sleep(self.delay)
        result = self.command_results.pop(0) if self.command_results else b"accepted ser_test"
        if isinstance(result, Exception):
            raise result
        return result

    def sent(self):
        return [(kind, arg) for _, kind, arg in self.calls if kind != "history"]

    def polls(self, after, before):
        return sum(1 for at, kind, _ in self.calls if kind == "history" and after < at < before)


class Timed(io.StringIO):
    """Text output that keeps the time of every write."""

    def __init__(self):
        super().__init__()
        self.writes = []

    def write(self, text):
        self.writes.append((time.monotonic(), text))
        return super().write(text)

    def first(self, words):
        return next((at for at, text in self.writes if words in text), None)


@unittest.skipUnless(sys.platform.startswith("linux"), "select on a pipe")
class ConsoleInput(unittest.TestCase):
    """The interactive console with its input WRITER HELD OPEN (os.pipe), read through a buffered text reader as
    sys.stdin is. The writer is closed when the stream has returned, by a case that closes it on purpose, or at
    SAFETY, far past every case's end, so a reader that waits for a line feed cannot hang the suite (by_safety then
    fails the case)."""

    SAFETY = 8.0
    LIMIT = getattr(wire, "CONSOLE_LINE_MAX", 8192)

    def console(self, writes, duration=None, guest=None, first=b"", track=None):
        """WRITES: (seconds after the start, bytes, or None to close the writer). FIRST: bytes in the pipe before the
        stream starts (the writer stays open). before[at] is taken just before a write, written[at] after it: the
        reader may act on the bytes before written[at] is set, so a lower bound on what it does uses before[at]."""
        guest = guest or ConsoleGuest()
        r, w = os.pipe()
        reader = os.fdopen(r, "r")
        done = threading.Event()
        before, written, closed = {}, {}, {}
        if first:
            os.write(w, first)

        def writer():
            start = time.monotonic()
            for at, data in writes:
                if done.wait(max(0.0, start + at - time.monotonic())):
                    break
                if data is None:
                    closed["on_purpose"] = time.monotonic()
                    os.close(w)
                    return
                before[at] = time.monotonic()
                os.write(w, data)
                written[at] = time.monotonic()
            done.wait(max(0.0, start + self.SAFETY - time.monotonic()))
            closed["by_safety"] = not done.is_set()
            os.close(w)

        out, err = Timed(), Timed()
        thread = threading.Thread(target=writer, daemon=True)
        try:
            with mock.patch.object(sys, "stdin", reader), redirect_stdout(out), redirect_stderr(err):
                begin = time.monotonic()
                thread.start()
                wire.stream(guest, interactive=True, duration=duration, track=track,
                            meta={"session": "console-test"} if track is not None else None)
                end = time.monotonic()
        finally:
            done.set()
            thread.join(self.SAFETY + 2)
            reader.close()
        return SimpleNamespace(guest=guest, out=out, err=err, begin=begin, took=end - begin, before=before,
                               written=written, by_safety=closed.get("by_safety", False),
                               closed=closed.get("on_purpose"))

    def test_one_write_of_three_commands_sends_all_three_in_order_then_quit_ends_at_once(self):
        run = self.console([(0, b"dbg a\ndbg b\ndbg c\n/quit\n")], duration=4)
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [("command", "dbg a"), ("command", "dbg b"), ("command", "dbg c")])
        self.assertLess(run.took, 3.0)   # /quit, not the end at 4 s

    def test_the_reviewers_write_of_a_command_state_and_quit(self):
        run = self.console([(0, b"dbg status\n/state\n/quit\n")], duration=4)
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [("command", "dbg status"), ("request", b"S")])
        self.assertLess(run.took, 3.0)

    def test_quit_ends_at_once_and_no_later_line_is_sent(self):
        run = self.console([(0, b"dbg a\n/quit\ndbg b\n/state\n")], duration=4)
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [("command", "dbg a")])
        self.assertLess(run.took, 3.0)

    @staticmethod
    def requests(run):
        return [(kind, arg) for _, kind, arg in run.guest.calls]

    def test_quit_alone_ends_with_no_request_to_a_silent_guest(self):
        # The guest answers the first log poll, then goes silent: a queued /quit must end the console locally.
        run = self.console([], first=b"/quit\n", guest=ConsoleGuest(silent_after=1))
        self.assertFalse(run.by_safety)
        self.assertEqual(self.requests(run), [("history", None)])
        self.assertLess(run.took, 3.0)

    def test_quit_alone_while_tracking_ends_with_no_request_to_a_silent_guest(self):
        track = io.BytesIO()
        run = self.console([], first=b"/quit\n", guest=ConsoleGuest(silent_after=2), track=track)
        self.assertFalse(run.by_safety)
        self.assertEqual(self.requests(run), [("history", None), ("request", b"S")])
        self.assertEqual(len(track.getvalue().splitlines()), 1)
        self.assertLess(run.took, 3.0)

    def test_a_command_then_quit_in_one_write_ends_with_no_request_after_the_command(self):
        for data in (b"dbg status\n/quit\n", b"dbg status\n\n  /quit \n"):
            with self.subTest(data=data):
                run = self.console([], first=data, guest=ConsoleGuest(silent_after_command=True))
                self.assertFalse(run.by_safety)
                # the log poll before the command is kept; nothing after the command
                self.assertEqual(self.requests(run), [("history", None), ("history", None), ("command", "dbg status")])
                self.assertLess(run.took, 3.0)

    def test_a_command_then_quit_in_one_write_while_tracking_ends_with_no_request_after_the_command(self):
        track = io.BytesIO()
        run = self.console([], first=b"dbg status\n/quit\n", guest=ConsoleGuest(silent_after_command=True),
                           track=track)
        self.assertFalse(run.by_safety)
        calls = self.requests(run)
        self.assertEqual(calls[-1], ("command", "dbg status"))   # nothing after the command
        self.assertEqual(calls.count(("command", "dbg status")), 1)
        self.assertEqual(calls[:3], [("history", None), ("request", b"S"), ("history", None)])
        self.assertLess(run.took, 3.0)

    def test_a_line_completed_after_the_end_is_not_sent(self):
        run = self.console([(0, b"dbg sta"), (1.6, b"tus\n")], duration=1)
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [])
        self.assertGreaterEqual(run.took, 0.99)
        self.assertLess(run.took, 1.5)   # ended at its end, not when the line was completed

    def test_a_line_completed_before_the_end_is_sent_once(self):
        run = self.console([(0, b"dbg sta"), (0.3, b"tus\n")], duration=2.5)
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [("command", "dbg status")])
        sent_at = next(at for at, kind, _ in run.guest.calls if kind == "command")
        self.assertGreaterEqual(sent_at, run.before[0.3])   # not before the line feed was being written
        self.assertLess(sent_at, run.begin + 2.5)

    def test_no_line_is_started_at_or_after_the_end_also_one_typed_before_it(self):
        # Three lines in one write; each command takes 0.9 s, so the second starts before the end at 1.5 s and the
        # third would start after it.
        run = self.console([(0, b"dbg a\ndbg b\ndbg c\n")], duration=1.5, guest=ConsoleGuest(delay=0.9))
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [("command", "dbg a"), ("command", "dbg b")])
        started = [at for at, kind, _ in run.guest.calls if kind == "command"]
        self.assertLess(started[-1], run.begin + 1.5)
        self.assertLess(run.took, 3.5)

    def test_the_log_is_polled_while_a_line_is_partly_typed(self):
        run = self.console([(0, b"dbg sta"), (0.8, b"tus\n/quit\n")], duration=5)
        self.assertFalse(run.by_safety)
        self.assertGreaterEqual(run.guest.polls(run.written[0] + 0.05, run.before[0.8]), 3)
        self.assertEqual(run.guest.sent(), [("command", "dbg status")])
        self.assertLess(run.took, 4.0)

    def test_a_line_over_the_bound_is_refused_before_its_line_feed_and_the_stream_goes_on(self):
        run = self.console([(0, b"x" * (self.LIMIT + 1)), (0.6, b"yyyy\ndbg status\n/quit\n")], duration=5)
        self.assertFalse(run.by_safety)
        refused = f"longer than {self.LIMIT} bytes refused"
        self.assertEqual(run.err.getvalue().count(refused), 1, run.err.getvalue())
        self.assertLess(run.err.first(refused), run.before[0.6])   # held to the bound, not grown to the line feed
        self.assertEqual(run.guest.sent(), [("command", "dbg status")])   # the rest of the long line is dropped
        self.assertLess(run.took, 4.0)

    def test_a_complete_line_over_the_bound_is_refused_and_one_at_the_bound_is_passed_on(self):
        run = self.console([(0, b"x" * (self.LIMIT + 1) + b"\ndbg a\n" + b"y" * self.LIMIT + b"\ndbg b\n/quit\n")],
                           duration=5)
        self.assertFalse(run.by_safety)
        errors = run.err.getvalue()
        self.assertEqual(errors.count(f"longer than {self.LIMIT} bytes refused"), 1, errors)
        self.assertIn("expected one printable ASCII command", errors)   # the line at the bound reached the check
        self.assertEqual(run.guest.sent(), [("command", "dbg a"), ("command", "dbg b")])
        self.assertLess(run.took, 4.0)

    def test_input_that_ends_inside_a_line_is_not_sent(self):
        run = self.console([(0, b"dbg status\ndbg sta"), (0.4, None)], duration=5)
        self.assertEqual(run.guest.sent(), [("command", "dbg status")])
        self.assertIn("ended inside a line", run.err.getvalue())
        self.assertLess(run.took, 4.0)   # the end of the input ends the stream

    def test_a_refused_command_is_never_sent_again(self):
        run = self.console([(0, b"dbg a\ndbg b\n/quit\n")], duration=4,
                           guest=ConsoleGuest(wire.Refused("busy")))
        self.assertFalse(run.by_safety)
        self.assertEqual(run.guest.sent(), [("command", "dbg a"), ("command", "dbg b")])
        self.assertIn("Guest refused: busy", run.err.getvalue())
        self.assertLess(run.took, 3.0)


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native executor")
class ScriptExecution(unittest.TestCase):
    def test_the_executor_sources_are_read_from_the_executor_test(self):
        names = executor_sources()
        self.assertTrue({"aw_exec.c", "aw_exec_rules.c", "aw_remote.c", "aw_script.c"} <= set(names), names)
        self.assertTrue(all((SRC / n).is_file() for n in names), names)

    def test_real_script_parts_and_preflight(self):
        # Enable the RAM reader in the script unit, without serial.device in the remote mock: aw_script.c alone is
        # compiled with the switch; the rest is the executor test's own link (its sources and compile_run's companions).
        names = executor_sources()
        self.assertIn("aw_script.c", names)
        flags = ["cc", "-std=gnu89", "-ffunction-sections", "-fdata-sections", *UBSAN,
                 "-include", str(ROOT/"tests/aga_test_files.h"), "-I"+str(SRC)]
        with tempfile.TemporaryDirectory() as tmp:
            obj = Path(tmp)/"script.o"
            subprocess.run([*flags,"-DAW_SERIAL_DEBUG=1","-c",str(SRC/"aw_script.c"),"-o",str(obj)],check=True)
            native.NativeSourceTests().compile_run("aga_exec_test.c",
                                                   [obj if n == "aw_script.c" else SRC/n for n in names],
                                                   defines=["AW_SERIAL_SCRIPT_TEST"], cflags=UBSAN)
