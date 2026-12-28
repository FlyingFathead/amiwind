# SPDX-License-Identifier: GPL-3.0-only
"""Serial console, RAM script, log and position checks with a simulated guest."""
import ast
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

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
