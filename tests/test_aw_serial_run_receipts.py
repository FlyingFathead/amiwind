# SPDX-License-Identifier: GPL-3.0-only
"""The runner's receipts, through the real C framing and batch parser (tests/aga_serial_test.c).

Before a run the guest's last batch must be none or a finished batch; frame intervals must be possible readings of
the guest's meter, and two readings of the same run must add up (never back, never moved while the count stands);
every number must be one the guest can write (an unsigned decimal of at most 32 bits, as %lu or
%d prints it); after the run request every malformed or inconsistent receipt is inconclusive and the batch is never
submitted twice. The deadline: a run that must pass gets one a loaded machine cannot reach (SUCCESS_GUARD; a slow
guest still passes); an expiry in the final log collection keeps the terminal state and is inconclusive; a guest that
never completes is inconclusive with one submission. Its upper bound and every wait budget are checked on a virtual
clock (DeadlineClock), which no load on the machine changes.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
BATCH = b"awbatch begin run99 steps 1\nsleep 1\nawbatch end run99\n"
# A finished batch's line with ENDED and COUNT apart by something other than one ASCII space, or a space after it.
SEPARATED = ("ID completed 1  1", "ID completed 1\t1", "ID completed 1\udca01", "ID completed 1 1 ")
EMPTY_FRAME = 20   # "@", eight sequence digits, the operation, "*", eight CRC digits, LF: a request without payload
INVALID = "invalid state: a control byte other than LF"
# The runner's overall deadline for a run that must pass. A run takes well under a second on an idle machine, but a
# loaded one (a whole test suite in parallel) has taken over 6 s; a deadline of 4 s then expired during the final log
# collection and made a correct run inconclusive. A test that waits for the deadline sets its own short one.
SUCCESS_GUARD = 30
PROCESS_GUARD = 30   # the runner process and the fixture, beyond the runner's own deadline


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.binary = Path(cls.tmp.name) / "fixture"
        subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                        "-I", str(SRC), str(ROOT / "tests/aga_serial_test.c"),
                        str(SRC / "aw_exec_rules.c"), "-o", str(cls.binary)], check=True)

    def invoke(self, timeout=SUCCESS_GUARD, mode="ok", **fixture):
        """Run one batch against the fixture in MODE; FIXTURE sets AW_SERIAL_FIXTURE_<KEY>. (exit, receipt,
        submissions). TIMEOUT is the runner's overall deadline; the processes around it get their own longer guard."""
        import pty
        env = dict(os.environ, AW_SERIAL_FIXTURE=mode, AW_SERIAL_FIXTURE_TELL="1")
        env.update({"AW_SERIAL_FIXTURE_" + k.upper(): v for k, v in fixture.items()})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            report = path / "result.json"
            (path / "input.batch").write_bytes(BATCH)
            master, slave = pty.openpty()
            try:
                argv = [sys.executable, "-B", str(ROOT / "tools/aw_serial_run.py"),
                        "--device", os.ttyname(slave), "--timeout", str(timeout),
                        "--report", str(report), "--build", "test-fixture", "--run", str(path / "input.batch")]
                with subprocess.Popen([str(self.binary)], stdin=master, stdout=master, stderr=subprocess.PIPE,
                                      env=env) as peer:
                    os.close(master)
                    master = None
                    try:
                        result = subprocess.run(argv, capture_output=True, timeout=timeout + PROCESS_GUARD)
                    finally:
                        os.close(slave)
                        slave = None
                        told = peer.communicate(timeout=PROCESS_GUARD)[1].decode()
                    self.assertEqual(peer.returncode, 0)
                text = report.read_text() if report.exists() else ""
                self.assertTrue(text, "no receipt written: %s" % result.stderr.decode()[-400:])
                submits = [int(x.split()[1]) for x in told.splitlines() if x.startswith("submits ")]
                return result.returncode, json.loads(text), submits[-1] if submits else None
            finally:
                for fd in (master, slave):
                    if fd is not None:
                        os.close(fd)

    def test_the_previous_batch_must_be_none_or_finished(self):
        for previous in ("-2 1", "old completed -2 1", "old screen 1 1", "old event 1 1", "old not-run 1 1",
                         "old ? 1 1", "old completed 2 1", "old completed 0 1", "old failed 0 2",
                         "old completed +1 1", "old completed 1 65", "o/d completed 1 1", "run99 completed 1 1",
                         "old submitted 0 1", "old completed 1 1 x",
                         # no batch the line names has no steps: the executor refuses one before it runs
                         "old completed 0 0", "old failed 0 0", "old refused 0 0", "old cancelled 0 0"):
            with self.subTest(previous=previous):
                code, r, submits = self.invoke(previous=previous)
                self.assertEqual((code, r["result"], r["run_requested"], submits), (2, "error", False, 0), r)
                self.assertIn("refused to run", r["error"])

    def test_a_finished_previous_batch_allows_the_run(self):
        for previous in ("", "old completed 1 1", "old failed 3 3", "dbgs4-2 cancelled 2 2", "old.1 timed-out 1 1",
                         "check-on hang 1 1", "old refused 1 1"):
            with self.subTest(previous=previous):
                code, r, submits = self.invoke(previous=previous)
                self.assertEqual((code, r["result"], submits), (0, "passed", 1), r)

    def test_frame_intervals_must_be_possible_readings(self):
        for reading in ("2 50 1", "2 0 0", "2 4 1", "2 50 +25", "2 50 51", "0 50 25", "2 4000000001 4000000001",
                        "2 " + "9" * 310 + " 1", "2 50", "2 50 25 1"):
            with self.subTest(reading=reading):
                code, r, submits = self.invoke(intervals="intervals run99 " + reading)
                self.assertEqual((code, r["result"], r["run_requested"], submits), (2, "inconclusive", True, 1), r)
                self.assertNotIn("frame_intervals", r)

    def test_frame_intervals_within_the_rounding_pass(self):
        for reading, mean in (("2 50 25", 25), ("2 3 1", 1.5), ("2 1 0", 0.5), ("1 7 7", 7), ("3 100 34", 33.333)):
            with self.subTest(reading=reading):
                code, r, submits = self.invoke(intervals="intervals run99 " + reading)
                self.assertEqual((code, r["result"], submits), (0, "passed", 1), r)
                n, total, worst = map(int, reading.split())
                self.assertEqual(r["frame_intervals"], dict(count=n, elapsed_ms=total, mean_ms=mean, max_ms=worst))

    def assert_inconclusive(self, r, code, submits):
        self.assertEqual((code, r["result"], r["run_requested"], r["accepted"], submits),
                         (2, "inconclusive", True, True, 1), r)
        self.assertIn("Do not replay", r["advice"])
        self.assertNotIn("terminal", r)

    def test_a_slow_guest_still_passes_within_the_success_guard(self):
        # Every reply held 0.5 s: ten exchanges, about 5 s, longer than the 4 s deadline a loaded machine once
        # exceeded. A run that must pass gets the success guard.
        code, r, submits = self.invoke(previous="old completed 1 1", delay="500")
        self.assertEqual((code, r["result"], r["terminal"], submits), (0, "passed", "completed", 1), r)
        self.assertEqual(r["log_tail"], "test log\n")
        self.assertGreater(r["total_ms"], 4000, r)

    def test_an_expiry_at_the_final_collection_keeps_the_terminal_state_and_is_inconclusive(self):
        # The guest reports the batch completed and then never answers the log request after it: the deadline expires
        # in the final collection. The terminal state is recorded before it; the receipt is inconclusive, without a
        # log tail, and the batch was submitted once.
        timeout = 6
        code, r, submits = self.invoke(timeout=timeout, mode="logstall")
        self.assertEqual((code, r["result"], r["run_requested"], r["accepted"], submits),
                         (2, "inconclusive", True, True, 1), r)
        self.assertEqual((r["terminal"], r["polls"]), ("completed", 2), r)
        self.assertIn("deadline", r["error"])
        self.assertIn("Do not replay", r["advice"])
        for key in ("log_tail", "log_bytes", "log_truncated"):
            self.assertNotIn(key, r)
        self.assertGreaterEqual(r["total_ms"], timeout * 1000 * 0.98, r)

    def test_a_guest_that_never_completes_is_inconclusive_with_one_submission(self):
        # The batch stays running past the deadline: inconclusive, no terminal state, one submission, never replayed.
        timeout = 3
        code, r, submits = self.invoke(timeout=timeout, mode="stall")
        self.assert_inconclusive(r, code, submits)
        self.assertIn("deadline", r["error"])
        self.assertGreaterEqual(r["polls"], 2, r)
        self.assertEqual(r["last"]["batch"], "run99 running 0 1")
        self.assertGreaterEqual(r["total_ms"], timeout * 1000 * 0.98, r)

    def test_meter_readings_outside_the_guest_wire_are_inconclusive(self):
        # The meter (aw_serial_meter.h) writes three unsigned longs, 32 bits on the guest, with %lu and one space:
        # 0..4294967295, no sign, no leading zero, no separator. With one frame the elapsed time and the longest
        # interval are the same sample rounded the same way, so they are equal.
        # "\udca0" is the byte 0xA0, the receipt's Latin-1 no-break space, which str.split() takes for a separator.
        for reading in ("1 7 6", "1 1 0", "9999999999 20 1", "4294967296 20 1",
                        "02 50 25", "2 050 25", "2 50 025", "2  50 25", "2 50 25 ", "2\udca050 25"):
            with self.subTest(reading=reading):
                code, r, submits = self.invoke(intervals="intervals run99 " + reading)
                self.assert_inconclusive(r, code, submits)
                self.assertNotIn("frame_intervals", r)

    def test_memory_readings_outside_the_guest_wire_are_inconclusive(self):
        # free_bytes is AvailMem(MEMF_FAST) and AvailMem(MEMF_CHIP) as two unsigned longs written with %lu
        for free in ("1_000 4294967296", "4294967296 1000", "1000 4294967296", "1_000 1000", "+1000 1000",
                     "01000 1000", "1000 01000", "1000  1000", " 1000 1000", "1000\udca01000"):
            with self.subTest(free=free):
                code, r, submits = self.invoke(free=free)
                self.assert_inconclusive(r, code, submits)

    def test_the_widest_guest_readings_pass(self):
        code, r, submits = self.invoke(intervals="intervals run99 4294967295 20 1", free="4294967295 0")
        self.assertEqual((code, r["result"], submits), (0, "passed", 1), r)
        self.assertEqual(r["frame_intervals"], dict(count=4294967295, elapsed_ms=20, mean_ms=0.0, max_ms=1))
        self.assertEqual((r["fast_free_bytes"]["last"], r["chip_free_bytes"]["last"]), (4294967295, 0))

    def test_step_counts_written_otherwise_than_the_guest_are_refused_or_inconclusive(self):
        # the executor's batch line is "%s %s %d %d": no leading zero
        with self.subTest(previous="old completed 01 1"):
            code, r, submits = self.invoke(previous="old completed 01 1")
            self.assertEqual((code, r["result"], r["run_requested"], submits), (2, "error", False, 0), r)
            self.assertIn("refused to run", r["error"])
        for receipt in ("run99 completed 01 1", "run99 completed 1 01"):
            with self.subTest(receipt=receipt):
                code, r, submits = self.invoke(receipt=receipt)
                self.assert_inconclusive(r, code, submits)

    def test_a_bad_receipt_after_the_run_request_is_inconclusive_and_never_retried(self):
        # Each receipt is judged at the poll that brings it, never by waiting: the fixture's first state reply after
        # the run request is still running and its second brings the receipt (AW_SERIAL_FIXTURE_RECEIPT), so two
        # polls. The run gets the success guard: a loaded machine once spent a 1.5 s deadline at or before the run
        # request (no submission, or no run request at all), and could spend it after the request with the receipt
        # never judged. The error is the receipt check's (batch_line and the poll loop), never the deadline's.
        malformed, steps = "malformed batch state", "impossible batch step count"
        for receipt, error in (("run99 failed 0 1", steps), ("run99 failed 5 1", steps),
                               ("run99 failed -1 1", malformed), ("run99 completed 0 1", steps),
                               ("run99 cancelled x 1", malformed), ("run99 hang 1 2", steps),
                               ("run99 screen 1 1", malformed), ("run99 submitted 0 1", "unexpected final state"),
                               ("run99 failed 1", malformed), ("other failed 1 1", "unmatched batch result"),
                               ("run99 running 7 1", steps)):
            with self.subTest(receipt=receipt):
                code, r, submits = self.invoke(receipt=receipt)
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"], submits),
                                 (2, "inconclusive", True, True, 1), r)
                self.assertIn("Do not replay", r["advice"])
                self.assertEqual((r["error"], r["polls"]), (error, 2), r)

    def test_a_batch_line_with_another_separator_is_refused_or_inconclusive(self):
        # The executor writes "%s %s %d %d": one ASCII space between the fields, none before or after. Two spaces, a
        # tab, the byte 0xA0 ("\udca0", the Latin-1 no-break space) or a trailing space is not its line. Before the
        # run nothing is uploaded: only the handshake and one state request are sent (two empty frames).
        for odd in SEPARATED:
            previous = odd.replace("ID", "old")
            with self.subTest(previous=previous):
                code, r, submits = self.invoke(previous=previous)
                self.assertEqual((code, r["result"], r["run_requested"], submits), (2, "error", False, 0), r)
                # A tab is also a control byte, which the state reply's own check refuses (StateDelimiters).
                self.assertTrue("refused to run" in r["error"] or ("\t" in previous and r["error"] == INVALID), r)
                self.assertNotIn("verified", r)
                self.assertEqual(r["tx_bytes"], 2 * EMPTY_FRAME, r)
            receipt = odd.replace("ID", "run99")
            with self.subTest(receipt=receipt):
                code, r, submits = self.invoke(receipt=receipt)
                self.assert_inconclusive(r, code, submits)

    def test_a_guest_failure_is_still_a_failure(self):
        for receipt in ("run99 failed 1 1", "run99 hang 1 1", "run99 timed-out 1 1", "run99 cancelled 1 1",
                        "run99 refused 1 1"):
            with self.subTest(receipt=receipt):
                code, r, submits = self.invoke(receipt=receipt)
                self.assertEqual((code, r["result"], r["terminal"], submits), (1, "failed", receipt.split()[1], 1), r)


class Guest:
    """A synthetic guest for the real runner's main, on the real wire codec: it answers each request at once and
    records every request's operation letter. BEFORE is its batch line until a run request, AFTER from then on;
    FIRST and FINAL, when given, change the bytes of its state reply before and after the run request (in a frame with
    its own valid checksum)."""
    def __init__(self, wire, before, after, first=None, final=None):
        self.wire, self.before, self.after, self.first, self.final = wire, before, after, first, final
        self.ops, self.staged, self.run, self.reply = [], b"", False, b""
        self.sent = self.received = 0

    def state(self):
        line = self.after if self.run else self.before
        intervals = "intervals run99 1 7 7\n" if self.run else ""
        text = (f"ticks {len(self.ops)}\nscreen game\nscene fixture\nbatch {line}\n"
                f"free_bytes 900000 200000\n{intervals}end\n").encode("latin1")
        change = self.final if self.run else self.first
        return change(text) if change else text

    def sendall(self, data):
        self.sent += len(data)
        seq, op, payload = self.wire.decode(data)
        self.ops.append(op.decode())
        answers = {b"?": lambda: self.wire.hx(1), b"S": self.state, b"L": lambda: self.wire.hx(0) + b"\n",
                   b"B": lambda: b"", b"P": lambda: self.append(payload),
                   b"G": lambda: self.staged[int(payload, 16):int(payload, 16) + 256], b"R": self.accept}
        self.reply = self.wire.frame(seq, b"A", answers[op]())

    def append(self, payload):
        self.staged += payload
        return self.wire.hx(len(self.staged))

    def accept(self):
        self.run = True
        return b"accepted run99"

    def recv(self, size):
        reply, self.reply = self.reply[:size], self.reply[size:]
        self.received += len(reply)
        return reply


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class GuestRun(unittest.TestCase):
    """The real runner's main against the synthetic guest (no tests of its own)."""
    @classmethod
    def setUpClass(cls):
        if str(ROOT / "tools") not in sys.path:
            sys.path.append(str(ROOT / "tools"))
        import aw_serial
        import aw_serial_run
        cls.wire, cls.runner = aw_serial, aw_serial_run

    def run_main(self, before, after, first=None, final=None):
        """main against a guest whose batch line is BEFORE, then AFTER (its state reply changed by FIRST, then FINAL):
        (exit, receipt, the operations requested)."""
        import contextlib
        import io
        from unittest import mock
        guest = Guest(self.wire, before, after, first, final)
        @contextlib.contextmanager
        def connection(args, deadline):
            yield guest
        with tempfile.TemporaryDirectory() as tmp:
            batch, report = Path(tmp) / "input.batch", Path(tmp) / "result.json"
            batch.write_bytes(BATCH)
            out = io.StringIO()
            with mock.patch.object(self.runner, "connection", connection), contextlib.redirect_stdout(out):
                code = self.runner.main(["--port", "1234", "--timeout", "5", "--report", str(report),
                                         "--build", "test-guest", "--run", str(batch)])
            receipt = json.loads(report.read_text())
            self.assertEqual(out.getvalue(), f"{receipt['result']} {report}\n")
            return code, receipt, guest.ops


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class Separators(GuestRun):
    """The batch line's four fields one ASCII space apart, through the real runner's main and a synthetic guest that
    records every request: before the run anything else refuses it with no upload and no run request; after the run
    request it is inconclusive, with exactly one run request."""
    def test_controls_one_space_apart_pass(self):
        for before in ("", "old completed 1 1"):
            with self.subTest(before=before):
                code, r, ops = self.run_main(before, "run99 completed 1 1")
                self.assertEqual((code, r["result"]), (0, "passed"), r)
                self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])

    def test_a_malformed_previous_batch_line_refuses_the_run_before_any_upload(self):
        lines = [x.replace("ID", "old").replace("\udca0", "\xa0") for x in SEPARATED]
        lines += ["old  completed 1 1", "old\tcompleted 1 1", "old completed\xa01 1", " old completed 1 1", " "]
        for before in lines:
            with self.subTest(before=before):
                code, r, ops = self.run_main(before, "run99 completed 1 1")
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]), (2, "error", False, False), r)
                # A tab is also a control byte, which the state reply's own check refuses before the batch line is read
                # (StateDelimiters); either refusal stops the run here.
                errors = ("malformed batch state, refused to run",) + ((INVALID,) if "\t" in before else ())
                self.assertIn(r["error"], errors)
                self.assertEqual(ops, ["?", "S"])   # no upload, no run request

    def test_a_malformed_batch_line_after_the_run_request_is_inconclusive_with_one_run_request(self):
        lines = [x.replace("ID", "run99").replace("\udca0", "\xa0") for x in SEPARATED]
        lines += ["run99  completed 1 1", "run99\tcompleted 1 1", "run99 completed\xa01 1", " run99 completed 1 1",
                  " "]
        for after in lines:
            with self.subTest(after=after):
                code, r, ops = self.run_main("old completed 1 1", after)
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]),
                                 (2, "inconclusive", True, True), r)
                self.assertIn("Do not replay", r["advice"])
                self.assertNotIn("terminal", r)
                self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S"])
                self.assertEqual(ops.count("R"), 1)


LINE_BREAKS =(b"\x85", b"\x0b", b"\x1e", b"\r")   # str.splitlines() ends a line at each; link_state writes LF only


def between(sep):
    """The state reply with SEP in place of the LF that ends its batch line."""
    def change(text):
        assert text.count(b"\nfree_bytes ") == 1, text
        return text.replace(b"\nfree_bytes ", sep + b"free_bytes ")
    return change


def inside(byte):
    """The state reply with BYTE inside its scene name."""
    def change(text):
        assert text.count(b"\nscene fixture\n") == 1, text
        return text.replace(b"\nscene fixture\n", b"\nscene fix" + byte + b"ture\n")
    return change


def unended(text):
    """The state reply without the LF after its last line."""
    return text[:-1]


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class StateDelimiters(GuestRun):
    """The state reply's lines ended by LF only (aw_serial_amiga.h link_state), checked on its bytes before they are
    decoded: another line break or control byte in the first state reply refuses the run before anything is uploaded;
    in the state reply after the run request it is inconclusive, with one upload and one run request. Nothing is sent
    after the refusal and nothing twice."""
    def refused_before(self, change, error=INVALID):
        code, r, ops = self.run_main("old completed 1 1", "run99 completed 1 1", first=change)
        self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]), (2, "error", False, False), r)
        self.assertEqual(r["error"], error)
        self.assertNotIn("verified", r)
        self.assertEqual(ops, ["?", "S"])   # nothing after the refusal: no upload, no run request
        self.assertEqual(r["tx_bytes"], 2 * EMPTY_FRAME, r)

    def inconclusive_after(self, change, error=INVALID):
        code, r, ops = self.run_main("old completed 1 1", "run99 completed 1 1", final=change)
        self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]), (2, "inconclusive", True, True), r)
        self.assertEqual(r["error"], error)
        self.assertIn("Do not replay", r["advice"])
        self.assertNotIn("terminal", r)
        self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S"])   # nothing after the refusal
        self.assertEqual((ops.count("B"), ops.count("R")), (1, 1))         # nothing twice

    def test_control_line_feeds_pass(self):
        code, r, ops = self.run_main("old completed 1 1", "run99 completed 1 1", between(b"\n"), between(b"\n"))
        self.assertEqual((code, r["result"]), (0, "passed"), r)
        self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])

    def test_another_line_break_in_the_first_state_reply_refuses_the_run_before_any_upload(self):
        for sep in LINE_BREAKS:
            with self.subTest(sep=sep):
                self.refused_before(between(sep))

    def test_another_line_break_in_the_final_state_reply_is_inconclusive_with_one_run_request(self):
        for sep in LINE_BREAKS:
            with self.subTest(sep=sep):
                self.inconclusive_after(between(sep))

    def test_any_other_control_byte_or_an_unended_last_line_is_refused_or_inconclusive(self):
        changes = [(f"{sep!r} for the LF", between(sep), INVALID) for sep in (b"\x0c", b"\x1c", b"\x1d", b"\r\n")]
        changes += [(f"{byte!r} in a value", inside(byte), INVALID)
                    for byte in (b"\x00", b"\t", b"\x1b", b"\x7f", b"\x9f")]
        changes += [("no LF after end", unended, "incomplete state")]
        for name, change, error in changes:
            with self.subTest(first=name):
                self.refused_before(change, error)
            with self.subTest(final=name):
                self.inconclusive_after(change, error)


def before_free(line):
    """The state reply with LINE (bytes, its LF included) put right before its free_bytes line."""
    def change(text):
        assert text.count(b"\nfree_bytes ") == 1, text
        return text.replace(b"\nfree_bytes ", b"\n" + line + b"free_bytes ")
    return change


def ticks(value):
    """The state reply with VALUE (bytes) as its ticks."""
    def change(text):
        assert text.startswith(b"ticks ") and text.count(b"ticks ") == 1, text
        return b"ticks " + value + text[text.index(b"\n"):]
    return change


def extra_end(text):
    """The state reply with a line "end " (end and one space) before its last line."""
    assert text.endswith(b"\nend\n"), text
    return text[:-4] + b"end \nend\n"


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class StateKeys(GuestRun):
    """Every line of the state reply is a KEY VALUE pair as link_state writes it: a key from the line's first byte (so
    never empty), never the terminator "end", and ticks a number the guest can write ("ticks %lu"), whether or not the
    samples are tracked. A key holds no space of any kind (0xA0 included). A line that is not refuses the run before
    anything is uploaded in the first state reply, and makes it inconclusive, with one upload and one run request, in
    the state reply after the run request."""
    refused_before = StateDelimiters.refused_before
    inconclusive_after = StateDelimiters.inconclusive_after
    KEY = "invalid state key"

    def test_controls_pass(self):
        # an empty batch value before the first batch, and keys the runner does not read, with a value
        for name, before, change in (("no batch yet", "", None),
                                     ("an extension key", "old completed 1 1", before_free(b"weather clear\n")),
                                     ("an extension key with an empty value", "old completed 1 1",
                                      before_free(b"note \n")),
                                     ("a Latin-1 extension key and value, 0xA0 in the value", "old completed 1 1",
                                      before_free(b"m\xe9t\xe9o caf\xe9 \xa0au lait\n")),
                                     ("the widest ticks", "old completed 1 1", ticks(b"4294967295"))):
            with self.subTest(case=name):
                code, r, ops = self.run_main(before, "run99 completed 1 1", change, change)
                self.assertEqual((code, r["result"]), (0, "passed"), r)
                self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])

    def test_a_second_batch_line_without_a_key_is_refused_or_inconclusive(self):
        # With a leading space the line has an empty key and "batch run99 running 0 1" as its value; without it, the
        # second batch line is a repeated key (the control: refused the same way, as "ambiguous state").
        for name, line, error in (("one space, then a second batch line", b" batch run99 running 0 1\n", self.KEY),
                                  ("a line of one space", b" \n", self.KEY),
                                  ("the second batch line as it is", b"batch run99 running 0 1\n",
                                   "ambiguous state")):
            with self.subTest(first=name):
                self.refused_before(before_free(line), error)
            with self.subTest(final=name):
                self.inconclusive_after(before_free(line), error)

    def test_a_key_holding_another_space_is_refused_or_inconclusive(self):
        # 0xA0 (the Latin-1 no-break space) is no separator of link_state's and no part of a key: a second batch line
        # behind it, or a key that ends in it, is refused as it is, never kept as an extension key or stripped.
        for name, line in (("0xA0, then a second batch line", b"\xa0batch run99 running 0 1\n"),
                           ("0xA0 right after batch, before the space", b"batch\xa0 run99 running 0 1\n"),
                           ("0xA0 inside a key", b"wea\xa0ther clear\n")):
            with self.subTest(first=name):
                self.refused_before(before_free(line), self.KEY)
            with self.subTest(final=name):
                self.inconclusive_after(before_free(line), self.KEY)

    def test_end_as_a_key_is_refused_or_inconclusive(self):
        with self.subTest(first="end and a space before the last line"):
            self.refused_before(extra_end, self.KEY)
        with self.subTest(final="end and a space before the last line"):
            self.inconclusive_after(extra_end, self.KEY)

    def test_ticks_the_guest_cannot_write_are_refused_or_inconclusive(self):
        for value in (b"xx2", b"", b"-1", b"+1", b"01", b"1 2", b"1  ", b"4294967296", b"1_000", b"\xa01"):
            with self.subTest(first=value):
                self.refused_before(ticks(value), "invalid ticks")
            with self.subTest(final=value):
                self.inconclusive_after(ticks(value), "invalid ticks")


def meter(line):
    """The state reply with LINE (bytes, its LF included) as its only frame meter line, right before free_bytes."""
    def change(text):
        text = b"\n".join(x for x in text.split(b"\n") if not x.startswith(b"intervals "))
        assert text.count(b"\nfree_bytes ") == 1, text
        return text.replace(b"\nfree_bytes ", b"\n" + line + b"free_bytes ")
    return change


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class StateIntervals(GuestRun):
    """The frame meter's line (aw_serial_meter.h serial_meter_text: "intervals %s %lu %lu %lu", a batch ID, frames,
    elapsed and longest, in milliseconds) is checked in every state reply that has it. Before the run it is an earlier
    batch's: one the meter cannot have written refuses the run before anything is uploaded; a valid one is checked and
    never counted for the new batch. After the run request a malformed one is inconclusive, with one run request."""
    refused_before = StateDelimiters.refused_before
    inconclusive_after = StateDelimiters.inconclusive_after
    BAD = "invalid interval readings"
    READINGS = ("1 xx 7", "01 7 7", "1 4294967296 7", "1 7 6", "0 50 25", "2 50 1", "2 0 0", "1 7", "1 7 7 7",
                "1  7 7", "1 7 7 ", "1 4000000001 4000000001", "1\xa07 7")

    def test_an_earlier_batch_meter_the_guest_cannot_write_refuses_the_run_before_any_upload(self):
        for reading in self.READINGS:
            with self.subTest(first=reading):
                self.refused_before(meter(b"intervals old " + reading.encode("latin1") + b"\n"), self.BAD)
        for line in (b"intervals o/d 1 7 7\n", b"intervals  1 7 7\n", b"intervals old\n"):
            with self.subTest(first=line):
                self.refused_before(meter(line), self.BAD)

    def test_a_malformed_meter_after_the_run_request_is_inconclusive_with_one_run_request(self):
        for reading in self.READINGS:
            with self.subTest(final=reading):
                self.inconclusive_after(meter(b"intervals run99 " + reading.encode("latin1") + b"\n"), self.BAD)

    def test_valid_or_absent_earlier_readings_pass_and_are_never_counted_for_the_new_batch(self):
        mine = dict(count=1, elapsed_ms=7, mean_ms=7, max_ms=7)   # the guest's "intervals run99 1 7 7" after the run
        for name, first in (("absent", None), ("one frame", meter(b"intervals old 1 7 7\n")),
                            ("two frames", meter(b"intervals old 2 50 25\n")),
                            ("the widest", meter(b"intervals old 4294967295 20 1\n")),
                            ("the meter's limit", meter(b"intervals old 1 4000000000 4000000000\n"))):
            with self.subTest(first=name):
                code, r, ops = self.run_main("old completed 1 1", "run99 completed 1 1", first=first)
                self.assertEqual((code, r["result"]), (0, "passed"), r)
                self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])
                self.assertEqual(r["frame_intervals"], mine)


def running(line):
    """The state reply of the run still running (its batch line "run99 running 0 1"), LINE as its meter line."""
    def change(text):
        assert text.count(b"\nbatch run99 completed 1 1\n") == 1, text
        return meter(line)(text.replace(b"\nbatch run99 completed 1 1\n", b"\nbatch run99 running 0 1\n"))
    return change


def in_turn(*changes):
    """CHANGES applied one to each state reply in turn, the last one to every reply after it."""
    left = list(changes)
    def change(text):
        return (left.pop(0) if len(left) > 1 else left[0])(text)
    return change


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class IntervalsBetweenPolls(GuestRun):
    """The meter's readings of one run, poll after poll. aw_serial_meter.h keeps one meter per run, cleared when the run
    is accepted; each sample adds an interval of zero or more and counts it. So the count, the elapsed time and the
    longest interval never go down, and while the count stands neither of the others moves; the frames added hold no
    more time than their number times the longest interval, and a new longest interval is no longer than the time
    added (both within the rounding), and so for the time carried across every poll since the first reading, never
    taken afresh from each rounding; after a reading every reply carries the meter. Readings of the run that break
    this are contradictory timing: inconclusive, with one run request, the readings kept in the receipt and none as
    the run's timing. An earlier batch's reading before the run is never compared with the run's."""
    FIRST = b"intervals run99 4 80 30\n"   # the run's first reading, while its batch is still running
    EARLIER = dict(count=4, elapsed_ms=80, mean_ms=20, max_ms=30)
    READINGS = [[1, 4, 80, 30]]   # the receipt's readings of the run before the later one: poll, count, elapsed, max
    RUN = ["?", "S", "L", "B", "P", "G", "R", "S", "S"]

    def two_polls(self, later, first=None):
        """main with the run still running at the first poll (meter FIRST) and completed at the second (meter LATER,
        the reading's three numbers, or a whole meter line as bytes)."""
        line = later if isinstance(later, bytes) else b"intervals run99 " + later.encode() + b"\n"
        return self.run_main("old completed 1 1", "run99 completed 1 1", first=first,
                             final=in_turn(running(self.FIRST), meter(line)))

    def polls(self, *readings):
        """main with the run still running at every poll but the last, each poll's meter one of READINGS (three
        numbers each), the last one completed."""
        lines = [b"intervals run99 " + x.encode() + b"\n" for x in readings]
        return self.run_main("old completed 1 1", "run99 completed 1 1",
                             final=in_turn(*[running(x) for x in lines[:-1]], meter(lines[-1])))

    def test_time_carried_across_polls_that_no_frames_can_hold_is_inconclusive(self):
        # Each pair of polls is within its own rounding, but the time is carried. Three frames of at most 30.5 ms
        # cannot add the 93 ms between 80 and 173 (at most 1 ms more for the two roundings); and three new longest
        # intervals, each one frame of at least 39.5, 49.5 and 59.5 ms, need 148.5 ms where 147 came. The first
        # reading's own frames bound it too: two of at most 30.5 ms and two more of at most 40.5 ms hold 142 ms,
        # where 143 needs 142.5 (and 144 more still).
        for readings, carried, read in ((("4 80 30", "5 111 30", "6 142 30", "7 173 30"), [283, 344], [345, 347]),
                                        (("4 80 30", "5 119 40", "6 168 50", "7 227 60"), [456, 458], [453, 455]),
                                        (("2 61 30", "4 143 40"), [200, 284], [285, 287]),
                                        (("2 61 30", "4 144 40"), [200, 284], [287, 289])):
            with self.subTest(readings=readings):
                code, r, ops = self.polls(*readings)
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]),
                                 (2, "inconclusive", True, True), r)
                self.assertEqual(r["error"], "contradictory interval readings")
                self.assertIn("Do not replay", r["advice"])
                self.assertNotIn("terminal", r)
                self.assertEqual((ops, ops.count("R"), r["polls"]),
                                 (self.RUN + ["S"] * (len(readings) - 2), 1, len(readings)))
                seen = [[p + 1] + list(map(int, x.split())) for p, x in enumerate(readings)]
                (_, n, total, worst), (_, n0, total0, worst0) = seen[-1], seen[-2]
                self.assertEqual(r["frame_intervals_conflict"], dict(
                    earlier=dict(count=n0, elapsed_ms=total0, mean_ms=round(total0 / n0, 3), max_ms=worst0),
                    later=dict(count=n, elapsed_ms=total, mean_ms=round(total / n, 3), max_ms=worst),
                    later_poll=len(readings), readings=seen[:-1], elapsed_half_ms=dict(carried=carried, read=read)))
                for key in ("frame_intervals", "frame_meter"):
                    self.assertNotIn(key, r)

    def test_time_carried_across_polls_that_frames_can_hold_passes(self):
        # The same counts and longest intervals with times the frames can hold: 80, 111, 141, 171 at 30 ms; 80, 120,
        # 170, 230 with a new longest interval of 40, 50 and 60 ms each time; 61 then 142 ms, two frames of about
        # 30.4 ms and two of about 40.4.
        for readings, elapsed in ((("4 80 30", "5 111 30", "6 141 30", "7 171 30"), [341, 343]),
                                  (("4 80 30", "5 120 40", "6 170 50", "7 230 60"), [459, 461]),
                                  (("2 61 30", "4 142 40"), [283, 284])):
            with self.subTest(readings=readings):
                code, r, ops = self.polls(*readings)
                self.assertEqual((code, r["result"], r["terminal"], r["polls"]),
                                 (0, "passed", "completed", len(readings)), r)
                self.assertEqual(ops, self.RUN + ["S"] * (len(readings) - 2) + ["L"])
                n, total, worst = map(int, readings[-1].split())
                self.assertEqual(r["frame_intervals"], dict(count=n, elapsed_ms=total, mean_ms=round(total / n, 3),
                                                            max_ms=worst))
                self.assertEqual(r["frame_meter"], dict(
                    readings=[[p + 1] + list(map(int, x.split())) for p, x in enumerate(readings)],
                    elapsed_half_ms=elapsed))
                self.assertNotIn("frame_intervals_conflict", r)

    def test_a_reading_that_goes_back_or_moves_with_the_same_count_is_inconclusive(self):
        # Each later reading is possible on its own; against 4 80 30 one number goes back (the count, the elapsed
        # time, the longest interval, or all three) or one moves while the count stands.
        for later in ("2 100 60", "5 70 30", "5 90 25", "4 85 30", "1 7 7", "4 80 31"):
            with self.subTest(later=later):
                code, r, ops = self.two_polls(later)
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]),
                                 (2, "inconclusive", True, True), r)
                self.assertEqual(r["error"], "contradictory interval readings")
                self.assertIn("Do not replay", r["advice"])
                self.assertNotIn("terminal", r)
                self.assertEqual((ops, ops.count("R"), r["polls"]), (self.RUN, 1, 2))
                n, total, worst = map(int, later.split())
                self.assertEqual(r["frame_intervals_conflict"], dict(
                    earlier=self.EARLIER, later_poll=2, readings=self.READINGS,
                    later=dict(count=n, elapsed_ms=total, mean_ms=round(total / n, 3), max_ms=worst)))
                for key in ("frame_intervals", "frame_meter"):
                    self.assertNotIn(key, r)

    def test_more_time_than_the_added_frames_can_hold_is_inconclusive(self):
        # Each later reading is possible on its own and none goes back, but against 4 80 30: one more frame of at most
        # about 30 ms cannot add 50 ms, nor two add 70; and a new longest interval of 50 ms cannot come from 1 ms more.
        # The receipt keeps the elapsed time, in half milliseconds, carried from 80 (159 to 161) and read.
        for later, carried, read in (("5 130 30", [159, 222], [259, 261]), ("6 150 30", [159, 283], [299, 301]),
                                     ("5 81 50", [258, 262], [161, 163])):
            with self.subTest(later=later):
                code, r, ops = self.two_polls(later)
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]),
                                 (2, "inconclusive", True, True), r)
                self.assertEqual(r["error"], "contradictory interval readings")
                self.assertNotIn("terminal", r)
                self.assertEqual((ops, ops.count("R"), r["polls"]), (self.RUN, 1, 2))
                n, total, worst = map(int, later.split())
                self.assertEqual(r["frame_intervals_conflict"], dict(
                    earlier=self.EARLIER, later_poll=2, readings=self.READINGS,
                    later=dict(count=n, elapsed_ms=total, mean_ms=round(total / n, 3), max_ms=worst),
                    elapsed_half_ms=dict(carried=carried, read=read)))
                for key in ("frame_intervals", "frame_meter"):
                    self.assertNotIn(key, r)

    def test_a_meter_lost_after_a_reading_is_inconclusive(self):
        # After the run's first reading every reply carries its meter line: one without it, whether the run goes on
        # (and the line comes back) or ends there, has lost the meter.
        lost = meter(b"")
        for name, replies, polls in (
                ("lost while running, back at the end", (running(self.FIRST), running(b""), meter(
                    b"intervals run99 5 110 30\n")), 2),
                ("lost at the end", (running(self.FIRST), lost), 2)):
            with self.subTest(case=name):
                code, r, ops = self.run_main("old completed 1 1", "run99 completed 1 1", final=in_turn(*replies))
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]),
                                 (2, "inconclusive", True, True), r)
                self.assertEqual(r["error"], "interval readings lost")
                self.assertIn("Do not replay", r["advice"])
                self.assertNotIn("terminal", r)
                self.assertEqual((ops, ops.count("R"), r["polls"]), (self.RUN, 1, polls))
                self.assertEqual(r["frame_intervals_conflict"], dict(earlier=self.EARLIER, later=None, later_poll=2,
                                                                     readings=self.READINGS))
                for key in ("frame_intervals", "frame_meter"):
                    self.assertNotIn(key, r)
                self.assertNotIn("intervals", r["last"])

    def test_a_meter_that_starts_after_the_first_poll_passes(self):
        # Before the run's first frame its meter writes no line: a reading may first come at a later poll.
        code, r, ops = self.run_main("old completed 1 1", "run99 completed 1 1", final=in_turn(
            running(b""), meter(b"intervals run99 5 110 30\n")))
        self.assertEqual((code, r["result"], r["terminal"], r["polls"]), (0, "passed", "completed", 2), r)
        self.assertEqual(ops, self.RUN + ["L"])
        self.assertEqual(r["frame_intervals"], dict(count=5, elapsed_ms=110, mean_ms=22, max_ms=30))

    def test_readings_that_add_up_pass(self):
        # More frames and more time; the same reading again (no frame between the polls); one more frame of no
        # measurable length (the elapsed time and the longest interval stand); one more frame of about 30 ms after
        # rounding; one more frame of 50 ms that is the new longest interval.
        for later, mean in (("5 110 30", 22), ("6 200 120", 33.333), ("4 80 30", 20), ("5 80 30", 16),
                            ("5 111 30", 22.2), ("5 130 50", 26)):
            with self.subTest(later=later):
                code, r, ops = self.two_polls(later)
                self.assertEqual((code, r["result"], r["terminal"], r["polls"]), (0, "passed", "completed", 2), r)
                self.assertEqual(ops, self.RUN + ["L"])
                n, total, worst = map(int, later.split())
                self.assertEqual(r["frame_intervals"], dict(count=n, elapsed_ms=total, mean_ms=mean, max_ms=worst))
                self.assertEqual(r["frame_meter"]["readings"],
                                 self.READINGS + ([[2, n, total, worst]] if later != "4 80 30" else []))
                self.assertNotIn("frame_intervals_conflict", r)

    def test_an_impossible_later_reading_is_refused_on_its_own(self):
        code, r, ops = self.two_polls("5 110 10")
        self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]), (2, "inconclusive", True, True), r)
        self.assertEqual(r["error"], "invalid interval readings")
        self.assertNotIn("terminal", r)
        self.assertEqual((ops, ops.count("R")), (self.RUN, 1))
        self.assertNotIn("frame_intervals_conflict", r)

    def test_another_batch_reading_is_never_compared_with_the_run(self):
        # Before the run the meter still holds the last batch's readings, larger than the run's first one or equal
        # to its later one: never the run's earlier reading.
        for name, before in (("larger in every number", b"intervals old 9 900 300\n"),
                             ("the run's later reading", b"intervals old 5 110 30\n")):
            with self.subTest(before=name):
                code, r, ops = self.two_polls("5 110 30", first=meter(before))
                self.assertEqual((code, r["result"], r["polls"]), (0, "passed", 2), r)
                self.assertEqual(ops, self.RUN + ["L"])
                self.assertEqual(r["frame_intervals"], dict(count=5, elapsed_ms=110, mean_ms=22, max_ms=30))
                self.assertNotIn("frame_intervals_conflict", r)
        # After the run request another batch's meter line is no reading of the run: refused as such, not compared.
        with self.subTest(later="another batch"):
            code, r, ops = self.two_polls(b"intervals other 2 100 60\n")
            self.assertEqual((code, r["result"], r["run_requested"]), (2, "inconclusive", True), r)
            self.assertEqual(r["error"], "timing belongs to another batch")
            self.assertEqual((ops, ops.count("R")), (self.RUN, 1))
            self.assertNotIn("frame_intervals_conflict", r)


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class ZeroSteps(GuestRun):
    """A batch the line names has 1 to 64 steps (the executor refuses one without steps before it runs, aw_exec.c):
    a finished previous batch of 0 steps is not a state the guest writes, and refuses the run before any upload."""
    def test_a_previous_batch_of_no_steps_refuses_the_run_before_any_upload(self):
        for before in ("old completed 0 0", "old failed 0 0", "old refused 0 0", "old timed-out 0 0"):
            with self.subTest(before=before):
                code, r, ops = self.run_main(before, "run99 completed 1 1")
                self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]), (2, "error", False, False), r)
                self.assertEqual(r["error"], "impossible batch step count, refused to run")
                self.assertEqual(ops, ["?", "S"])   # no upload, no run request

    def test_controls_one_and_sixty_four_steps_pass(self):
        for before in ("old completed 1 1", "old completed 64 64"):
            with self.subTest(before=before):
                code, r, ops = self.run_main(before, "run99 completed 1 1")
                self.assertEqual((code, r["result"]), (0, "passed"), r)
                self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])


class Clock:
    """A virtual monotonic clock in place of the runner's time module: no wall time passes, so no load on the machine
    changes what it shows. SLEEPS records each poll sleep as (when, how long)."""
    START = 1000.0

    def __init__(self):
        self.now, self.sleeps = self.START, []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append((self.now, seconds))
        self.now += max(0, seconds)

    @staticmethod
    def time_ns():
        return 0


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux tty runner")
class DeadlineClock(GuestRun):
    """The overall deadline as the real Transport keeps it, on a virtual clock (Clock): an upper bound as well as a
    lower one, with no wall-clock ceiling to break under load. The runner's main runs over its real Transport on a
    socket pair; the synthetic guest answers inside the runner's own select, each reply DELAY of virtual time after the
    request, or never. Checked on every run: each wait budget given to select is at least 0 and at most the
    per-exchange cap (CAP) and what is left of the overall deadline; each poll sleep is at most what is left; the
    runner never waits past the deadline; and the receipt's total is exactly the virtual time spent."""
    DELAY = 0.05   # virtual seconds from a request to its reply
    CAP = 8        # aw_serial_run.Transport: one exchange waits at most this long

    def run_clock(self, after, timeout, quiet=lambda op, run: False):
        """main on the virtual clock against a guest whose last batch is "old completed 1 1", AFTER from the run
        request on, and which never answers a request QUIET(op, run) names. Returns (exit, receipt, the operations
        requested, the clock, the overall deadline Transport was given, the wait budgets as (when, budget))."""
        import contextlib
        import io
        import socket
        import types
        from unittest import mock
        guest = Guest(self.wire, "old completed 1 1", after)
        clock, budgets, deadlines, pending = Clock(), [], [], bytearray()
        ours, theirs = socket.socketpair()
        for end in (ours, theirs):
            end.setblocking(False)

        def select(readers, writers, errors, wait):
            budgets.append((clock.now, wait))
            if writers:
                return [], writers, []   # a write never waits
            while True:   # the request the runner wrote
                try:
                    chunk = theirs.recv(65536)
                except BlockingIOError:
                    break
                if not chunk:
                    break
                pending.extend(chunk)
            if b"\n" in pending:
                end = pending.index(b"\n") + 1
                request = bytes(pending[:end])
                del pending[:end]
                op = self.wire.decode(request)[1].decode()
                if quiet(op, guest.run):
                    guest.ops.append(op)
                else:
                    guest.sendall(request)
                    reply = guest.recv(65536)
                    if self.DELAY <= max(0, wait):
                        clock.now += self.DELAY
                        theirs.sendall(reply)
                        return readers, [], []
            clock.now += max(0, wait)   # nothing before the budget runs out
            return [], [], []

        @contextlib.contextmanager
        def connection(args, deadline):
            deadlines.append(deadline)
            yield self.runner.Transport(ours.fileno(), deadline)

        fake_time = types.SimpleNamespace(monotonic=clock.monotonic, sleep=clock.sleep, time_ns=clock.time_ns)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                batch, report = Path(tmp) / "input.batch", Path(tmp) / "result.json"
                batch.write_bytes(BATCH)
                out = io.StringIO()
                with mock.patch.object(self.runner, "connection", connection), \
                        mock.patch.object(self.runner, "time", fake_time), \
                        mock.patch.object(self.runner, "select", types.SimpleNamespace(select=select)), \
                        contextlib.redirect_stdout(out):
                    code = self.runner.main(["--port", "1234", "--timeout", str(timeout), "--report", str(report),
                                             "--build", "test-guest", "--run", str(batch)])
                receipt = json.loads(report.read_text())
        finally:
            ours.close()
            theirs.close()
        self.assertEqual(len(deadlines), 1)
        self.assertEqual(deadlines[0], Clock.START + timeout)
        return code, receipt, guest.ops, clock, deadlines[0], budgets

    def assert_within(self, r, clock, deadline, budgets):
        """Every wait and sleep within the deadline and the cap, the runner done by the deadline, the total exact."""
        self.assertTrue(budgets)
        for at, wait in budgets:
            self.assertGreaterEqual(wait, 0, (at, wait))
            self.assertLessEqual(wait, min(self.CAP, deadline - at) + 1e-9, (at, wait, deadline))
        for at, seconds in clock.sleeps:
            self.assertGreaterEqual(seconds, 0, (at, seconds))
            self.assertLessEqual(seconds, max(0, deadline - at) + 1e-9, (at, seconds, deadline))
        self.assertLessEqual(clock.now, deadline + 1e-9, (clock.now, deadline))
        self.assertAlmostEqual(r["total_ms"], (clock.now - Clock.START) * 1000, delta=0.01)

    def test_a_run_that_passes_spends_only_the_guest_time(self):
        code, r, ops, clock, deadline, budgets = self.run_clock("run99 completed 1 1", timeout=30)
        self.assertEqual((code, r["result"]), (0, "passed"), r)
        self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])
        self.assert_within(r, clock, deadline, budgets)
        self.assertAlmostEqual(r["total_ms"], self.DELAY * 1000 * len(ops), delta=0.01)   # no wait but the guest's

    def test_a_guest_that_never_completes_gives_up_exactly_at_the_deadline(self):
        timeout = 6
        code, r, ops, clock, deadline, budgets = self.run_clock("run99 running 0 1", timeout)
        self.assertEqual((code, r["result"], r["run_requested"], r["accepted"]), (2, "inconclusive", True, True), r)
        self.assertNotIn("terminal", r)
        self.assertIn("deadline", r["error"])
        self.assertEqual(ops.count("R"), 1)
        self.assert_within(r, clock, deadline, budgets)
        self.assertAlmostEqual(clock.now, deadline, delta=1e-9)   # the whole budget, and not a moment past it
        self.assertAlmostEqual(r["total_ms"], timeout * 1000, delta=0.01)

    def test_an_unanswered_final_collection_gives_up_exactly_at_the_deadline(self):
        timeout = 6
        code, r, ops, clock, deadline, budgets = self.run_clock("run99 completed 1 1", timeout,
                                                                quiet=lambda op, run: op == "L" and run)
        self.assertEqual((code, r["result"], r["terminal"]), (2, "inconclusive", "completed"), r)
        self.assertIn("deadline", r["error"])
        self.assertNotIn("log_tail", r)
        self.assertEqual(ops, ["?", "S", "L", "B", "P", "G", "R", "S", "L"])
        self.assert_within(r, clock, deadline, budgets)
        self.assertAlmostEqual(clock.now, deadline, delta=1e-9)
        self.assertAlmostEqual(r["total_ms"], timeout * 1000, delta=0.01)

    def test_an_unanswered_request_gives_up_at_the_per_exchange_cap(self):
        # A long overall deadline: one exchange still waits no longer than the cap.
        code, r, ops, clock, deadline, budgets = self.run_clock("run99 completed 1 1", 60,
                                                                quiet=lambda op, run: op == "?")
        self.assertEqual((code, r["result"], r["run_requested"]), (2, "error", False), r)
        self.assertEqual(ops, ["?"])
        self.assert_within(r, clock, deadline, budgets)
        self.assertAlmostEqual(clock.now, Clock.START + self.CAP, delta=1e-9)
        self.assertAlmostEqual(r["total_ms"], self.CAP * 1000, delta=0.01)


if __name__ == "__main__":
    unittest.main()
