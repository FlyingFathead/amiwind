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
