# SPDX-License-Identifier: GPL-3.0-only
"""Offline bridge coverage. No game, emulator, real serial port or network listener."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import aw_serial as w


class Game:
    """Stand-in for the framed side. Use the client's actual framing and readback."""
    def __init__(self):
        self.log = b"boot\r"
        self.ops = []
        self.commands = []
        self.seq = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def sendall(self, data):
        seq, op, param = w.decode(data)
        assert seq == self.seq
        self.seq += 1
        self.ops.append(op)
        kind = b"A"
        if op == b"?":
            reply = w.hx(1)
        elif op == b"D":
            if param:
                start = int(param[:8], 16)
                reply = self.log[start:start + int(param[8:], 16)]
            else:
                reply = w.hx(len(self.log))*2+w.hx(self.log.count(b"\n"))+w.hx(0)+b"00"
        elif op == b"S":
            reply = b"state OK\n"
        elif op in (b"B", b"U"):
            self.text = b""
            self.token = w.hx(seq)
            reply = b""
        elif op == b"P":
            self.text += param
            reply = w.hx(len(self.text))
        elif op == b"G":
            i = int(param, 16)
            reply = self.text[i:i+256]
        elif op == b"R":
            assert self.token == param
            cmd = self.text.splitlines()[1]
            self.commands.append(cmd)
            if cmd == b"blocked":
                kind, reply = b"E", b"read only"
            else:
                reply = b"accepted " + self.text.split()[2]
                self.log += b"\nOK \x1b\xff\n" if cmd != b"dbg ver" else b"\nAmiWind test\nBuild: fixture\nCHIM engine test\n"
        elif op == b"X":
            reply = b"accepted serial-" + param + b".awdbg"
        else:
            raise AssertionError(op)
        self.pending = w.frame(seq, kind, reply)

    def recv(self, n):
        n = min(n, 7)
        out, self.pending = self.pending[:n], self.pending[n:]
        return out


class Ring(Game):
    """Keeps the last 16 KiB, as aw_serial_wire.h does, and prints on while the client reads. Polls count from 1:
    BEFORE[n] comes before the header of poll n is made, DURING[n] between that header and its first range. RESTART:
    the poll before which the game starts again. EACH: printed before every range, a game that never stops printing."""
    SIZE = 16384

    def __init__(self, before=(), during=(), restart=0, each=b""):
        super().__init__()
        self.before, self.during = dict(before), dict(during)
        self.restart, self.each, self.polls = restart, each, 0

    def sendall(self, data):
        seq, op, param = w.decode(data)
        if op != b"D":
            return super().sendall(data)
        assert seq == self.seq
        self.seq += 1
        self.ops.append(op)
        kind = b"A"
        if param:
            self.log += self.during.pop(self.polls, b"") + self.each
            start = int(param[:8], 16)
            reply = self.log[start:start + int(param[8:], 16)]
            if start < len(self.log) - self.SIZE:
                kind, reply = b"E", b"log range expired"
        else:
            self.polls += 1
            if self.polls == self.restart:
                self.log = b"started again\n"
            self.log += self.before.pop(self.polls, b"")
            start = max(0, len(self.log) - self.SIZE)
            reply = (w.hx(len(self.log)) + w.hx(len(self.log) - start) + w.hx(self.log.count(b"\n")) +
                     w.hx(self.log.count(b"\n", 0, start)) + (b"1" if start else b"0") +
                     (b"1" if start and self.log[start-1:start] != b"\n" else b"0"))
        self.pending = w.frame(seq, kind, reply)


def rows_of(name, count):
    return b"".join(b"%s %05d\n" % (name, i) for i in range(count))


class LocalConsole(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name)/'console'
        self.guest = Game()
        self.options = SimpleNamespace(port=1234, device=None, follow=str(self.target), version_report=False)

    def session(self, commands, key=b"abc", script=None):
        a,b = socket.socketpair()
        c,d = socket.socketpair()
        with a,b,c,d,patch.object(w.socket, "create_connection",return_value=self.guest) as start:
            a.sendall(key+b"\r\n"+commands)
            a.shutdown(socket.SHUT_WR)
            w.terminal_session(self.options,c,b,"abc",script)
            self.assertEqual(start.call_count,int(key==b"abc"))
            b.shutdown(socket.SHUT_WR)
            return a.makefile("rb").read()

    def test_commands_and_raw_capture(self):
        result = self.session(b"dbg status\r\n/history\n/state\r\0/quit\nnever\n")
        self.assertEqual(self.guest.commands,[b"dbg status"])
        self.assertIn(b"accepted ser_",result)
        self.assertIn(b"1 dbg status",result)
        self.assertIn(b"state OK",result)
        self.assertIn(b"OK \\x1b\\xff\r\n",result)
        self.assertNotIn(b"\x1b",result)
        self.assertEqual(self.target.read_bytes(),b"boot\r\nOK \x1b\xff\n")
        self.assertEqual(self.target.with_suffix(".lines").read_bytes(),
                         b"first 1 discarded 0 partial 0\n1 6\n2 12\nstopped\n")
        text = self.target.with_suffix(".session").read_bytes()
        self.assertIn(b"> dbg status",text)
        self.assertIn(b"PC session start",text)
        self.assertNotIn(b"> abc",text)

    def timeline(self):
        content = self.target.with_suffix(".timeline").read_bytes()
        self.assertNotIn(b"\x1b", content)
        rows = [json.loads(s) for s in content.splitlines()]
        elapsed = [r["elapsed_ms"] for r in rows]
        self.assertEqual(sorted(elapsed), elapsed)
        self.assertGreaterEqual(elapsed[0], 0)
        for row in rows:
            self.assertRegex(row["utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$")
        return rows

    def test_bridge_timing(self):
        self.session(b"dbg status\n/state\n/quit\n")
        rows = self.timeline()
        self.assertEqual([r["event"] for r in rows[:4]], ["OPEN", "TX", "ACK", "READY"])
        self.assertEqual(rows[-1]["reason"], "/quit")
        self.assertEqual([r["text"] for r in rows if r["event"] == "INPUT"],
                         ["dbg status", "/state", "/quit"])
        sent = [r for r in rows if r["event"] == "TX"]
        ack = [r for r in rows if r["event"] == "ACK"]
        self.assertEqual(ack[-1]["reply"], "state OK\n")
        self.assertEqual([r["op"] for r in sent], list("?BPGRS"))
        self.assertEqual([r["seq"] for r in sent], [r["seq"] for r in ack])
        for a, b in zip(sent, ack):
            self.assertAlmostEqual(b["rtt_ms"], b["elapsed_ms"] - a["elapsed_ms"])
        accepted, = [r for r in rows if r["event"] == "ACCEPTED"]
        self.assertGreaterEqual(accepted["command_ms"], sum(r["rtt_ms"] for r in ack[1:5]))
        self.assertIn("accepted ser_", accepted["reply"])
        self.assertEqual(self.guest.ops,
                         [b"?", b"D", b"D", b"B", b"P", b"G", b"R", b"D", b"D", b"S"])

    def test_timeline_history_partial_lines_and_offsets(self):
        self.guest.log = b"x"*512 + b"y\nboot\r"
        self.session(b"dbg status\n/quit\n")
        rx = [r for r in self.timeline() if r["event"] == "RX"]
        raw = self.target.read_bytes()
        self.assertEqual([r["line"] for r in rx], [1, 1, 2, 2, 3])
        self.assertEqual([r["complete"] for r in rx], [False, True, False, True, True])
        self.assertEqual([r["initial"] for r in rx], [True, True, True, False, False])
        self.assertEqual(rx[0]["end"], 512)
        self.assertNotEqual(rx[0]["seq"], rx[1]["seq"])
        self.assertEqual(rx[1]["elapsed_ms"], rx[2]["elapsed_ms"])
        self.assertEqual(b"".join(r["text"].encode("latin-1") for r in rx), raw)
        for row in rx:
            self.assertEqual(row["text"].encode("latin-1"), raw[row["start"]:row["end"]])

    def test_timestamps_follow_final_recv_even_with_wall_clock_change(self):
        mono = 0
        recv = self.guest.recv
        self.guest.log = b"x"*511 + b"\ny\n"

        def receive(n):
            nonlocal mono
            part = recv(n)
            if part.endswith(b"\n"):
                mono += 7_000_000
            return part

        self.guest.recv = receive
        with patch.object(w.time, "monotonic_ns", side_effect=lambda: mono), \
                patch.object(w.time, "time_ns", side_effect=lambda: 1800000000000000000 - mono):
            self.session(b"dbg status\n/quit\n")
        rows = self.timeline()
        rx = [r for r in rows if r["event"] == "RX"]
        self.assertEqual([r["elapsed_ms"] for r in rx], [21, 28, 70, 70])
        self.assertLess(rx[1]["utc"], rx[0]["utc"])
        self.assertTrue(all(r["rtt_ms"] == 7 for r in rows if "rtt_ms" in r))
        self.assertEqual(next(r["command_ms"] for r in rows if r["event"] == "ACCEPTED"), 28)

    def play(self, guest, idle=0, commands=("dbg status", "/quit")):
        """A session that first polls IDLE times with nothing typed, then takes COMMANDS. What the operator saw."""
        self.guest, words, out = guest, list(commands), []
        def receive(timeout):
            if guest.polls <= idle:
                w.time.sleep(timeout)
                return None
            return words.pop(0).encode() + b"\n"

        controller = SimpleNamespace(receive=receive, sendall=out.append, unsent=lambda: None)
        with patch.object(w.socket, "create_connection", return_value=guest):
            w.paired_terminal(self.options, None, controller, w.TerminalInput(), [], None)
        return b"".join(out)

    def test_a_gap_is_said_once_and_the_session_goes_on(self):
        """The game prints 24000 bytes, more than its ring holds: before a poll's header, or between header and range;
        with nothing typed, or as the answer to an accepted command."""
        burst = rows_of(b"burst", 2000)
        overrun, expired = "log overrun or guest restart", "log range expired"
        for name, guest, idle, reason in (
                ("overrun, nothing typed", Ring(before={2: burst}), 2, overrun),
                ("overrun after the acceptance", Ring(before={2: burst}), 0, overrun),
                ("expired, nothing typed", Ring(before={2: b"x\n"}, during={2: burst}), 2, expired),
                ("expired after the acceptance", Ring(during={2: burst}), 0, expired)):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                self.target = Path(folder) / "console"
                self.options.follow = str(self.target)
                seen = self.play(guest, idle)
                raw = self.target.read_bytes()
                # 341 whole lines of 12 bytes fit in 4096. From there on every byte is there, to the last one printed.
                self.assertTrue(raw.startswith(b"boot\rburst 01659\n"), raw[:40])
                self.assertTrue(guest.log.endswith(raw[5:]))
                line = guest.log.count(b"\n", 0, len(guest.log) - len(raw) + 5) + 1
                index = self.target.with_suffix(".lines").read_bytes().splitlines()
                self.assertEqual([r for r in index if not r[:1].isdigit()],
                                 [b"first 1 discarded 0 partial 0", b"gap 5", b"resumed %d partial 0" % line, b"stopped"])
                self.assertEqual(index[3], b"%d 17" % line)
                self.assertEqual(sum(r[:1].isdigit() for r in index), raw.count(b"\n"))
                rows = self.timeline()
                self.assertEqual([(r["start"], r["reason"]) for r in rows if r["event"] == "GAP"], [(5, reason)])
                rx = [r for r in rows if r["event"] == "RX"]
                self.assertEqual(b"".join(r["text"].encode("latin-1") for r in rx), raw)
                self.assertEqual([r["start"] for r in rx[1:]], [r["end"] for r in rx[:-1]])
                self.assertEqual((rx[1]["start"], rx[1]["line"]), (5, line))
                self.assertEqual(seen.count(b"GAP. "), 1)
                self.assertEqual(self.target.with_suffix(".session").read_bytes().count(b"GAP. "), 1)
                self.assertNotIn(b"Capture incomplete", seen)
                self.assertEqual(guest.commands, [b"dbg status"])
                events = [r["event"] for r in rows]
                self.assertEqual((events.count("ACCEPTED"), events.count("ERROR")), (1, 0))
                self.assertEqual((events[-1], rows[-1]["reason"]), ("CLOSE", "/quit"))

    def test_a_restarted_game_is_a_gap(self):
        guest = Ring(restart=3)
        guest.log = b"boot line one\nboot line two\nboot\r"
        seen = self.play(guest, idle=3)
        self.assertEqual(self.target.read_bytes(),
                         b"boot line one\nboot line two\nboot\rstarted again\n\nOK \x1b\xff\n")
        self.assertEqual(self.target.with_suffix(".lines").read_bytes(),
                         b"first 1 discarded 0 partial 0\n1 14\n2 28\ngap 33\nresumed 1 partial 0\n"
                         b"1 47\n2 48\n3 54\nstopped\n")
        self.assertEqual(seen.count(b"GAP. "), 1)
        self.assertEqual(guest.commands, [b"dbg status"])

    def test_a_whole_window_after_a_gap_must_add_up(self):
        """The game started again and its whole log fits in one read, but its header counts no line ending in it."""
        class Miscounted(Ring):
            def sendall(self, data):
                seq, op, param = w.decode(data)
                super().sendall(data)
                if op == b"D" and not param and self.polls >= self.restart:
                    size = w.hx(len(self.log))
                    self.pending = w.frame(seq, b"A", size + size + w.hx(0) + w.hx(0) + b"00")

        guest = Miscounted(restart=3)
        guest.log = b"boot line one\nboot\r"
        with self.assertRaisesRegex(ValueError, "log line sequence mismatch"):
            self.play(guest, idle=6)
        self.assertEqual(self.target.read_bytes(), b"boot line one\nboot\r")
        index = self.target.with_suffix(".lines").read_bytes()
        self.assertIn(b"\ngap 19\n", index)
        self.assertNotIn(b"resumed", index)
        self.assertEqual(guest.commands, [])

    def test_a_gap_that_outruns_the_next_read_too_is_said_once(self):
        # Each range costs another 16 KiB, so nothing can be read until the game falls quiet.
        guest = Ring(before={2: rows_of(b"burst", 2000)}, each=rows_of(b"noise", 1400))
        guest.log = b""
        polled = guest.sendall

        def sendall(data):
            if guest.polls == 5:
                guest.each = b""
            polled(data)

        guest.sendall = sendall
        seen = self.play(guest, idle=6)
        raw = self.target.read_bytes()
        self.assertTrue(raw.startswith(b"noise ") and guest.log.endswith(raw))
        self.assertEqual(seen.count(b"GAP. "), 1)
        index = self.target.with_suffix(".lines").read_bytes().splitlines()
        self.assertEqual([r.split()[0] for r in index if not r[:1].isdigit()], [b"gap", b"resumed", b"stopped"])
        rows = self.timeline()
        self.assertEqual(sum(r["event"] == "GAP" for r in rows), 1)
        self.assertEqual(b"".join(r["text"].encode("latin-1") for r in rows if r["event"] == "RX"), raw)
        self.assertEqual(guest.commands, [b"dbg status"])

    def test_a_gap_in_one_endless_line_is_partial(self):
        guest = Ring(before={2: b"z" * 20000})
        self.play(guest)
        index = self.target.with_suffix(".lines").read_bytes()
        self.assertIn(b"gap 5\nresumed 3 partial 1\n", index)
        self.assertEqual(self.target.read_bytes(), b"boot\r" + b"z" * 4096)
        self.assertEqual(guest.commands, [b"dbg status"])

    def test_a_gap_without_a_capture_is_said_too(self):
        self.options.follow = None
        guest = Ring(before={2: rows_of(b"burst", 2000)})
        seen = self.play(guest)
        self.assertEqual(seen.count(b"GAP. "), 1)
        self.assertIn(b"burst 01999", seen)
        self.assertEqual(guest.commands, [b"dbg status"])

    def test_a_broken_window_still_ends_the_session(self):
        """Only a gap goes on. A refusal that is not about the ring, a wrong count and a lost link end it as before."""
        class Broken(Ring):
            def sendall(self, data):
                seq, op, param = w.decode(data)
                super().sendall(data)
                if op == b"D" and param and self.polls == 2:
                    self.pending = w.frame(seq, b"E", b"sequence") if self.why == "refused" else \
                        w.frame(seq, b"A", b"?" * int(param[8:], 16))
                    if self.why == "lost":
                        self.pending = b""

        for why, error in (("refused", w.CaptureIncomplete), ("count", w.CaptureIncomplete),
                           ("lost", w.CaptureIncomplete)):
            with self.subTest(why), tempfile.TemporaryDirectory() as folder:
                self.target = Path(folder) / "console"
                self.options.follow = str(self.target)
                guest = Broken()
                guest.why = why
                with self.assertRaises(error):
                    self.play(guest)
                self.assertNotIn(b"GAP", self.target.with_suffix(".session").read_bytes())
                self.assertIn(b"Do not resend", self.target.with_suffix(".session").read_bytes())

    def test_the_strict_followers_still_stop_at_a_gap(self):
        for guest, words in ((Ring(before={2: rows_of(b"burst", 2000)}), "log gap: "),
                             (Ring(before={2: b"x\n"}, during={2: rows_of(b"burst", 2000)}), "log range expired")):
            with self.subTest(words), patch.object(w.socket, "create_connection", return_value=guest):
                with w.terminal_link(self.options) as (link, _):
                    cursor = link.history()[0]
                    with self.assertRaisesRegex(ValueError, words):
                        link.history(cursor)

    def test_no_timeline_without_capture(self):
        self.options.follow = None
        self.session(b"dbg status\n/quit\n")
        self.assertEqual(list(self.target.parent.iterdir()), [])
        self.assertEqual(self.guest.commands, [b"dbg status"])

    def test_existing_timeline_stops_before_open(self):
        path = self.target.with_suffix(".timeline")
        path.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            self.session(b"/quit\n")
        self.assertEqual(path.read_bytes(), b"existing")
        self.assertEqual(list(self.target.parent.iterdir()), [path])
        self.assertFalse(self.guest.ops)

    def test_refused_command_and_script_payload_privacy(self):
        self.session(b"blocked\n/script check.awdbg\n/quit\n", script=("check.awdbg", b"private script\n"))
        rows = self.timeline()
        self.assertEqual([r["op"] for r in rows if r["event"] == "REFUSED"], ["R"])
        self.assertEqual(next(r["reply"] for r in rows if r["event"] == "REFUSED"), "read only")
        self.assertEqual(sum(r["event"] == "ACCEPTED" for r in rows), 1)
        self.assertNotIn("private script", str(rows))
        self.assertNotIn('"abc"', json.dumps(rows))

    def test_report(self):
        self.options.version_report=True
        result=self.session(b"/quit\n")
        self.assertEqual(self.guest.commands,[b"dbg ver"])
        self.assertIn(b"AmiWind test\r\nBuild: fixture\r\nCHIM engine test",result)

    def test_wrong_code_no_link_or_file(self):
        self.assertIn(b"refused",self.session(b"dbg status\n",b"wrong"))
        self.assertEqual(list(self.target.parent.iterdir()), [])
        self.assertFalse(self.guest.ops)

    def test_split_telnet_and_cr(self):
        reader=w.TerminalInput()
        replies=[]
        data=(b"\xff\xfb\x01\xff\xfd\x03\xff\xfa\x18abc\n\xff\xf0dbg vef\x7fr\r\n"
              b"two\r\0three\nno\x1bcommand\n"+b"x"*256+b"\nlast\n")
        lines=[v for b in data for v in reader.feed(bytes([b]),replies.append)]
        self.assertEqual(lines,["dbg ver","two","three",None,None,"last"])
        self.assertEqual(replies,[b"\xff\xfe\x01",b"\xff\xfc\x03"])

    def test_local_only(self):
        for value in ("0.0.0.0:2323","[::]:2323","192.0.2.1:2323","localhost:2323",
                      "127.0.0.1:0","127.0.0.1:65536","::1:1234"):
            with self.assertRaises(ValueError):
                w.terminal_address(value)
        self.assertEqual(w.terminal_address("127.0.0.1:2323"),("127.0.0.1",2323))
        self.assertEqual(w.terminal_address("[::1]:2323"),("::1",2323))
        self.options.listen="127.0.0.1:1234"
        with self.assertRaises(ValueError):
            w.terminal_bridge(self.options)

    def test_refusal_then_state_no_retry(self):
        data=self.session(b"blocked\n/state\n/quit\n")
        self.assertIn(b"Refused by game: read only",data)
        self.assertIn(b"state OK",data)
        self.assertEqual(self.guest.commands,[b"blocked"])

    def test_half_line(self):
        self.session(b"dbg status")
        self.assertFalse(self.guest.commands)

    def test_no_arbitrary_host_files(self):
        data=self.session(b"/script /tmp/never\n/script check.awdbg\n/quit\n",
                          script=("check.awdbg",b"dbg status\n"))
        self.assertIn(b"Refused.",data)
        self.assertIn(b"accepted serial-",data)
        self.assertEqual(self.guest.ops.count(b"X"),1)

    def test_existing_log_untouched(self):
        index=self.target.with_suffix(".lines")
        index.write_bytes(b"previous")
        with self.assertRaises(ValueError):
            self.session(b"/quit\n")
        self.assertFalse(self.target.exists())
        self.assertEqual(index.read_bytes(),b"previous")
        self.assertFalse(self.guest.ops)

    def test_busy(self):
        a,b=socket.socketpair()
        with a,b,patch.object(w.select,"select") as select:
            listener=SimpleNamespace(accept=lambda:(b,None))
            select.return_value=([listener],[],[])
            self.assertIsNone(w.terminal_read(listener,object(),0))
            self.assertIn(b"Busy",a.recv(90))

    def test_link_is_local_and_profile_is_in_transcript(self):
        result = self.session(b"/link\n/quit\n")
        self.assertEqual(result.count(b"Serial handshake OK."), 2)
        self.assertIn(b"8 data bits, no parity, 1 stop bit", result)
        self.assertIn(b"Emulator loopback. No physical UART readback.", result)
        self.assertEqual(self.guest.ops, [b"?", b"D", b"D"])
        self.assertEqual(self.target.read_bytes(), self.guest.log)
        text = self.target.with_suffix(".session").read_bytes()
        for s in (b"38400 baud, 8N1", b"> /link", b"PC session ended", b"/quit.",
                  b"Amiga port state unconfirmed.", b"handshake took"):
            self.assertIn(s, text)
        self.assertNotIn(b"abc", text)

    def test_eof_ends_session_without_game_command(self):
        self.session(b"")
        self.assertIn(b"terminal EOF", self.target.with_suffix(".session").read_bytes())
        self.assertFalse(self.guest.commands)

    def test_no_success_on_failed_handshake(self):
        self.guest.recv = lambda n: b""
        with self.assertRaises(EOFError):
            self.session(b"/quit\n")
        text = self.target.with_suffix(".session").read_bytes()
        self.assertIn(b"open or handshake failed (EOFError)", text)
        self.assertEqual([r["event"] for r in self.timeline()], ["OPEN", "TX", "ERROR", "CLOSE"])
        self.assertNotIn(b"handshake OK", text)
        self.assertEqual(self.target.read_bytes(), b"")
        self.assertEqual(self.target.with_suffix(".lines").read_bytes(), b"incomplete EOFError\n")

    def test_operator_interrupt_during_session(self):
        with patch.object(w.Link, "history", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.session(b"")
        self.assertIn(b"operator interrupt during session", self.target.with_suffix(".session").read_bytes())
        self.assertEqual(self.target.with_suffix(".lines").read_bytes(), b"stopped by operator\n")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux pseudo-terminal")
    def test_linux_profile_readback_and_restore(self):
        import termios
        import aw_serial_run as run
        master, slave = os.openpty()
        try:
            old = termios.tcgetattr(slave)
            with run.serial_port(os.ttyname(slave)) as fd:
                self.assertIn(b"readback OK", w.terminal_tty_profile(fd))
                config = termios.tcgetattr(fd)
                for field, flag in ((0, termios.IXON), (0, termios.IXOFF), (2, termios.CSTOPB),
                                    (2, termios.PARENB), (2, termios.CRTSCTS)):
                    bad = config.copy()
                    bad[field] |= flag
                    with patch.object(termios, "tcgetattr", return_value=bad), self.assertRaises(ValueError):
                        w.terminal_tty_profile(fd)
                config[4] = termios.B9600
                with patch.object(termios, "tcgetattr", return_value=config), self.assertRaises(ValueError):
                    w.terminal_tty_profile(fd)
            self.assertEqual(old, termios.tcgetattr(slave))
        finally:
            os.close(slave)
            os.close(master)

if __name__=="__main__":
    unittest.main()
