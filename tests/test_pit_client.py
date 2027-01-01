# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline only. Synthetic coordinates, no game files or serial devices."""
import contextlib
import io
import struct
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pit_client as p  # noqa: E402

# Nonces and content from the project's aga_pit_wire_test.c.
H, G, ID = 0x1200ff00, 0x00c000d9, 0x34340011
CID = "34340011"


def reference(op, seq, body, sender=H, target=G):
    # Separate, byte-by-byte encoder following aw_pit_wire.c.
    u = lambda n, size: n.to_bytes(size, "little")
    data = bytes([209, op])+u(sender,4)+u(target,4)+u(seq,2)+body
    x = 65535
    for b in data:
        x ^= b << 8
        for _ in range(8):
            x = ((x << 1) ^ (4129 if x & 32768 else 0)) & 65535
    out, mark = bytearray(1), 0
    for b in data+u(x,2):
        if b == 0:
            out[mark] = len(out)-mark
            mark = len(out)
        out.append(b)
    out[mark] = len(out)-mark
    out.append(0)
    return bytes(out)


def offer(seq=1, content=ID):
    return reference(1, seq, struct.pack("<I",content), target=0)


def view(seq=2, tick=0, phase=1, dst=G, x=10, hp=10, flags=0, src=H):
    def player(px, yaw, health, bits):
        values = (int(px*256), -73, 256)
        xyz = b"".join(n.to_bytes(3, "little", signed=True) for n in values)
        return xyz + struct.pack("<HhHhB",yaw,-112,health*16,-25,bits)
    return reference(4, seq, struct.pack("<IB",tick,phase)+player(-10,0,hp,8 if hp==0 else 0)
                     +player(x,32768,10,flags),src,dst)


def taunt(seq=2, slot=19, index=0x1234, src=H, dst=G):
    return reference(6, seq, struct.pack("<HH", slot, index), src, dst)


def capture():
    # A fabricated 13-tick guest win. An example of the format, not a game run.
    return offer()+b"".join(view(i+2, i, 3 if i==13 else 1, hp=0 if i==13 else 10,
                                  flags=1 if 0<i<13 else 0) for i in range(14))


def unpack(record):
    return p.decode(record[:-1])


def connected():
    g = p.Guest(CID, 0, G)
    g.accept(unpack(offer()), 0)
    assert g.poll(0) == reference(2, 1, struct.pack("<I", ID), G, H)
    return g


class Wire(unittest.TestCase):
    def test_framing(self):
        raw = capture()
        s = p.Stream()
        events = [e for b in raw for e in s.feed(bytes([b]))]
        self.assertEqual(len(events), 15)
        self.assertEqual(events[1]["host"]["xyz"], [-10,-73/256,1])
        self.assertEqual(events[1]["guest"]["fatigue"], -25/16)
        self.assertEqual(events[1]["guest"]["pitch"], -112)
        self.assertEqual(events[-1]["end_offset"], len(raw))
        self.assertEqual([len(offer()),len(view())],[20,57])
        self.assertEqual(events[-1]["phase"],"guest_win")

    def test_recovery(self):
        bad = bytearray(offer())
        bad[1] ^= 1
        result = []
        p.replay(io.BytesIO(b"\x7f\0"+bad+b"\x09"*5000+b"\0\0"+offer()+b"\x03"),result.append)
        self.assertEqual([e.get("reason", e["kind"]) for e in result],
                         ["bad_cobs","bad_crc","oversize","offer","truncated"])

    def test_range_and_tag(self):
        for bad in (view(phase=0), view(flags=16), view(x=32001), view(src=0),
                    reference(2,3,b"abc"), reference(9,1,b"abcd"),
                    reference(3,3,bytes([255])+bytes(6),G,H),offer(content=0)):
            with self.assertRaises(ValueError):
                unpack(bad)

    def test_taunt_log(self):
        raw = view()+taunt()+view(3, 1, hp=8)
        out = []
        p.replay(io.BytesIO(raw), out.append)
        t = out[1]
        self.assertEqual((t["kind"], t["role"], t["paired"], t["wire_bytes"]), ("taunt", "host", True, 20))
        self.assertEqual((t["slot"], t["race"], t["female"], t["attack_index"]), (19, 9, True, 0x1234))
        self.assertNotIn("order", t)
        self.assertNotIn("sequence_gap", out[2])
        self.assertEqual((out[2]["tick_delta"], out[2]["hp_delta"]["host"]), (1, -2))
        ctl = reference(3, 0, bytes(7), G, H)
        obs = p.Observer()
        obs.note(unpack(ctl))
        t = obs.note(unpack(taunt(0, 0, 65535, G, H)))
        self.assertEqual((t["role"], t["race"], t["female"], t["attack_index"]), ("guest", 0, False, 65535))
        for bad in (taunt(slot=20), taunt(dst=0), taunt(src=0), reference(6, 2, bytes(3))):
            with self.assertRaises(ValueError):
                unpack(bad)

    def test_taunt_pairing(self):
        for before in (b"", view(3), view(src=11), view(dst=11), view(phase=2),
                       view()+taunt(), view()+view(), view()+b"\x7f\0", view(2, 2)+view(3, 1)):
            out = []
            p.replay(io.BytesIO(before+taunt()), out.append)
            self.assertFalse(out[-1]["paired"])
            self.assertIsNone(out[-1]["role"])
        obs = p.Observer()
        obs.note(unpack(view()))
        obs.note(unpack(reference(3, 5, bytes(7), G, H)), transmitted=True)
        self.assertTrue(obs.note(unpack(taunt()))["paired"])
        self.assertFalse(obs.note(unpack(taunt(seq=99)))["paired"])
        self.assertNotIn("order", obs.note(unpack(view(3))))

    def test_order(self):
        obs = p.Observer()
        obs.note(unpack(view(65535)))
        self.assertNotIn("sequence_gap", obs.note(unpack(view(0))))
        self.assertEqual(obs.note(unpack(view(0)))["order"],"duplicate")
        self.assertEqual(obs.note(unpack(view(65533)))["order"],"old")
        e = obs.note(unpack(view(3,2,hp=6)))
        self.assertEqual((e["sequence_gap"],e["tick_delta"],e["hp_delta"]["host"]),(2,2,-4))
        self.assertEqual(obs.note(unpack(view(4,1)))["order"],"older_tick")

    def test_content(self):
        with tempfile.TemporaryDirectory() as t:
            paths = [Path(t)/str(i) for i in range(4)]
            for i,path in enumerate(paths):
                path.write_bytes(bytes([i,0,7]))
            nums = list(b"test")+[n for i in range(4) for n in [3,i,0,7]]
            h = 0x811c9dc5
            for n in nums:
                h = (h ^ n)*0x1000193 % (2**32)
            self.assertEqual(p.content_id("test", paths),f"{h:08x}")


class Pair(unittest.TestCase):
    def test_no_unsolicited(self):
        g = p.Guest(CID,0,G)
        g.accept(unpack(view()),0)
        self.assertIsNone(g.poll(0))
        with self.assertRaisesRegex(ValueError,"differs"):
            g.accept(unpack(offer(content=7)),1)
        self.assertIsNone(g.poll(1))

    def test_local_confirmation(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for args in (["--port","COM1"],["--spar","--port","COM1"],["--read","-","--expect",CID]):
                with self.assertRaises(SystemExit):
                    p.main(args)

    def test_serial_speed(self):
        # MULTIPLAYER-ARENA-DUEL-76: the port is opened at the speed asked for, 38400 when none is; no other speed
        opened = []

        class FakeSerial:
            @staticmethod
            def Serial(port, baud, **kwargs):  # noqa: N802
                opened.append((port, baud, kwargs["bytesize"], kwargs["parity"], kwargs["stopbits"]))
                raise OSError("no port in a test")
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, {"serial": FakeSerial}), \
                contextlib.redirect_stderr(io.StringIO()):
            for n, speed in enumerate(([], ["--baud", "19200"], ["--baud", "9600"])):
                with self.assertRaises(OSError):
                    p.main(["--port", "X", "--cable-connected", "--log", str(Path(d)/str(n)), *speed])
            with self.assertRaises(SystemExit):
                p.main(["--port", "X", "--cable-connected", "--log", str(Path(d)/"9"), "--baud", "57600"])
        self.assertEqual(opened, [("X", baud, 8, "N", 1) for baud in (38400, 19200, 9600)])

    def test_host_guard(self):
        g = connected()
        for raw in (view(dst=22),view(src=11),view(seq=1),view(seq=0)):
            g.accept(unpack(raw),.1)
            self.assertIsNone(g.poll(.1))
        g.accept(unpack(view()),.2)
        self.assertEqual(g.poll(.2), reference(3,2,bytes.fromhex("7f7f0080000001"),G,H))
        self.assertIsNone(g.poll(.3))

    def test_no_catch_up(self):
        g = connected()
        g.accept(unpack(offer(2)),.01)
        self.assertIsNone(g.poll(.01))
        self.assertEqual(unpack(g.poll(.051))["kind"],"ready")
        g.accept(unpack(view(3,x=50)),.11)
        e = unpack(g.poll(.11))
        self.assertEqual((e["forward"],e["attack"],e["yaw"]),(127,False,32768))
        g.accept(unpack(view(4,2)),.12)
        g.accept(unpack(view(5,3,flags=4)),.121)
        g.accept(unpack(view(6,1)),.122)
        self.assertIsNone(g.poll(.122))
        e = unpack(g.poll(.17))
        self.assertEqual((e["forward"],e["attack"]),(0,False))
        self.assertIsNone(g.poll(.24))

    def test_taunt_is_log_only(self):
        g = p.Guest(CID, 0, G)
        g.accept(unpack(taunt()), 29)
        self.assertIsNone(g.poll(29))
        self.assertEqual(g.status(30), "pair_timeout")
        g = connected()
        g.accept(unpack(view()), .1)
        g.accept(unpack(taunt()), .11)
        self.assertEqual(g.poll(.11), reference(3, 2, bytes.fromhex("7f7f0080000001"), G, H))
        g.accept(unpack(taunt(seq=45)), .25)
        self.assertIsNone(g.poll(.25))
        self.assertEqual(g.status(.27), "delayed")
        g.accept(unpack(view(3, 1)), .3)
        self.assertEqual(unpack(g.poll(.3))["kind"], "control")
        g.accept(unpack(taunt(seq=3)), 2.2)
        self.assertEqual(g.status(2.31), "link_lost")

    def test_pause(self):
        g = connected()
        self.assertEqual(g.status(30),"pair_timeout")
        g.accept(unpack(view()),1)
        self.assertEqual(g.status(1.161),"delayed")
        self.assertIsNone(g.poll(1.2))
        g.accept(unpack(view(3,0)),1.3)
        self.assertEqual(len(g.poll(1.31)),23)
        g.accept(unpack(view(4,1)),3.31)
        self.assertEqual(g.status(3.31),"link_lost")
        self.assertIsNone(g.poll(3.31))

    def test_outcome(self):
        for phase in (2,3,4):
            g = connected()
            for i in range(13):
                g.accept(unpack(view(2+i,i)),(i+1)*.06)
                self.assertTrue(unpack(g.poll((i+1)*.06))["attack"])
            g.accept(unpack(view(15,13,phase)),1)
            self.assertEqual(g.poll(1),reference(5,15,bytes([13,0,0,0]),G,H))
            g.accept(unpack(view(16,14)),1.1)
            self.assertIsNone(g.poll(1.1))
            g.accept(unpack(view(17,13,phase)),1.2)
            self.assertEqual(unpack(g.poll(1.2))["kind"],"result_ack")
            self.assertEqual(g.status(3),"complete")

    def test_emulator_stream(self):
        # Private in-memory peer pair. No emulator, network service or port.
        import socket
        a, b = socket.socketpair()
        with a, b:
            a.settimeout(.25)
            wire = p.Loopback(b)
            a.sendall(capture())
            a.shutdown(socket.SHUT_WR)
            out, raw = [], io.BytesIO()
            self.assertEqual(p.live(wire, None, out.append, record=raw), 0)
            self.assertEqual(raw.getvalue(),capture())
            self.assertEqual(out[-2]["phase"], "guest_win")
            self.assertEqual(out[-1]["kind"],"stream_closed")
            self.assertEqual(wire.write(offer()),20)
            self.assertEqual(a.recv(80),offer())

    def test_fake_endpoint(self):
        class Fake:
            in_waiting = 64
            now = 0.0
            def __init__(self):
                self.incoming = offer()
                self.sent = []
            def read(self,n):
                self.now += .06
                b,self.incoming = self.incoming[:n],self.incoming[n:]
                return b
            def write(self,data):
                e = unpack(data)
                self.sent.append(e["kind"])
                if e["kind"]=="ready":
                    self.incoming = view(dst=e["src"])
                if e["kind"]=="control":
                    self.incoming = view(3,1,4,dst=e["src"])
                return len(data)
        port, log = Fake(), []
        self.assertEqual(p.live(port,CID,log.append,lambda:port.now),0)
        self.assertEqual(port.sent, ["ready","control","result_ack"])
        self.assertEqual(log[-1]["kind"],"complete")
        port, log = Fake(), []
        port.incoming=capture()
        read = port.read
        def bounded(n):
            if not port.incoming:
                raise KeyboardInterrupt()
            return read(n)
        port.read=bounded
        with self.assertRaises(KeyboardInterrupt):
            p.live(port,None,log.append,lambda:port.now)
        self.assertEqual(port.sent,[])
        self.assertEqual(len(log),15)


if __name__=="__main__":
    unittest.main()
