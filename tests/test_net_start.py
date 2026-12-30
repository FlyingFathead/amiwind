# SPDX-License-Identifier: GPL-3.0-only
"""The engine's network layer starts only on a request, never ends the game, and shuts down whole (NET-UDP-INIT-CRASH-32,
NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77, NET-FIXES-SERIAL-AND-TCPIP-78).

tests/aga_net_start_test.c runs the real net_main.c, net_dgrm.c, net_bsd.c, net_loop.c, net_vcr.c and the Amiga UDP
driver net_amigaudp.c with common.c over a stand-in bsdsocket.library (tests/aga_net_socket_stub.h, behind the
exec/exec.h, proto/exec.h and proto/socket.h written here) that counts every call, refuses a call made without the
library open, and at CloseLibrary any socket not given back. Sys_Error ends a run as it ends the game. One build and one
run a case:
- quiet-stack, quiet-no-stack: nothing of the network through start-up, the map's own "connect local", a local game and
  the commands that change nothing, with a TCP/IP stack and without one;
- noudp, nolan: nothing even after listen 1, a connection and a search, and the request says why;
- connect, listen, dedicated: the controls, each request the first call of the run (a dedicated server at start-up);
- no-stack, unknown-name, bind-refused, port-busy: console lines, the library given back, the local game goes on, and
  the same request works once the cause is gone;
- shutdown (and every case's end): every active connection and the test command's socket closed once before the
  drivers and the library go, every socket on the free list once; a second shutdown calls nothing.
Before the repair each case fails (the network opened at every start-up; an unknown name, a refused socket or a port in
use ended the game; the shutdown skipped every connection after the first); for noudp and nolan only the reason line was
missing: nothing of the network was called with either option before either.
"""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
import test_aga_native_source as native
from test_aw_serial_stream import UBSAN

CASES = ("quiet-stack", "quiet-no-stack", "noudp", "nolan", "connect", "listen", "dedicated", "shutdown", "no-stack",
         "unknown-name", "bind-refused", "port-busy")
UNITS = ("common.c", "net_main.c", "net_dgrm.c", "net_bsd.c", "net_loop.c", "net_vcr.c", "net_amigaudp.c")


def stub_headers(folder):
    """The exec and bsdsocket.library headers of a host build in FOLDER, each one tests/aga_net_socket_stub.h."""
    for name in ("exec", "proto"):
        (folder / name).mkdir()
    for name in ("exec/exec.h", "proto/exec.h", "proto/socket.h"):
        (folder / name).write_text('#include "%s"\n' % (ROOT / "tests/aga_net_socket_stub.h"))


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixtures")
class NetworkOnlyOnRequest(unittest.TestCase):
    def run_case(self, case):
        with tempfile.TemporaryDirectory() as tmp:
            stub_headers(Path(tmp))
            native.NativeSourceTests().compile_run("aga_net_start_test.c", [SRC / n for n in UNITS],
                                                   cflags=[*UBSAN, "-I" + tmp], arguments=[case])


def _case_test(case):
    def test(self):
        self.run_case(case)
    test.__name__ = "test_" + case.replace("-", "_")
    test.__doc__ = "the case %s of tests/aga_net_start_test.c" % case
    return test


for _case in CASES:
    setattr(NetworkOnlyOnRequest, "test_" + _case.replace("-", "_"), _case_test(_case))


def outside_debug(code):
    """CODE without its #ifdef DEBUG ... #endif blocks (checks of the engine's own calls, never in a shipped build)."""
    kept, depth = [], 0
    for line in code.splitlines():
        word = line.strip()
        if depth:
            if word.startswith("#if"):
                depth += 1
            elif word.startswith("#endif"):
                depth -= 1
            continue
        if word == "#ifdef DEBUG":
            depth = 1
            continue
        kept.append(line)
    return "\n".join(kept)


class Wiring(unittest.TestCase):
    def test_no_network_failure_ends_the_game(self):
        """Neither the UDP driver nor the datagram layer ends the game over what the stack or another machine does."""
        for name in ("net_amigaudp.c", "net_dgrm.c"):
            code = outside_debug((SRC / name).read_text(encoding="utf-8"))
            self.assertNotIn("Sys_Error", code, name)

    def test_map_and_load_reach_the_network_only_as_connect_local(self):
        """A map, a changelevel and a loaded game join their own server through "connect local" (net_main.c answers it
        from the loopback before anything else, the quiet cases above); nothing outside the network layer starts a
        driver, a search or a listener (the multiplayer menu of the original is not in AmiWind)."""
        host_cmd = (SRC / "host_cmd.c").read_text(encoding="utf-8")
        self.assertIn('Cmd_ExecuteString ("connect local", src_command);', host_cmd)
        self.assertIn('CL_EstablishConnection ("local");', host_cmd)
        self.assertIn("cls.netcon = NET_Connect (host);", (SRC / "cl_main.c").read_text(encoding="utf-8"))
        net_main = (SRC / "net_main.c").read_text(encoding="utf-8")
        connect = net_main[net_main.index("qsocket_t *NET_Connect (char *host)"):]
        self.assertLess(connect.index('if (Q_strcasecmp (host, "local") == 0)'), connect.index("NET_StartDrivers"))
        words = ("NET_Slist_f", "Datagram_", "UDP_", "NET_StartDrivers", "slistInProgress", "NET_Listen")
        for unit in sorted(SRC.glob("*.c")):
            if unit.name.startswith("net_"):
                continue
            code = unit.read_text(encoding="utf-8", errors="replace")
            for word in words:
                self.assertNotIn(word, code, "%s names %s" % (unit.name, word))

    def test_outside_debug_drops_only_debug_blocks(self):
        code = "a\n#ifdef DEBUG\nSys_Error\n#if X\nb\n#endif\n#endif\nc\n"
        self.assertEqual(outside_debug(code), "a\nc")

    def test_every_case_is_run(self):
        fixture = (ROOT / "tests/aga_net_start_test.c").read_text(encoding="utf-8")
        for case in CASES:
            self.assertIn('"%s"' % case, fixture)


if __name__ == "__main__":
    unittest.main()
