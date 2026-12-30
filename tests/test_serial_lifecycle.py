# SPDX-License-Identifier: GPL-3.0-only
"""The serial debug link opens only when switched on, never stops the game when the port cannot be had, and closes
whole on every way out (NET-FIXES-SERIAL-AND-TCPIP-78).

tests/aga_serial_lifecycle_test.c runs the real adapter (aw_serial_amiga.h with AW_SERIAL_DEBUG=1), remote console,
executor and script reader on simulated frames, over a serial.device that counts and logs every call, refuses a call
out of order, and can be missing, in use, refuse the parameters or hold a request in flight. One case a run:
- level0: nothing of serial.device through start-up and 400 frames at the default level 0;
- on-off-on: switched on, off and on again in play, the port opened at the next frame and closed whole each time;
- missing, busy, setparams, missing-at-start (-awserial): one line, everything given back, no retry by itself, the
  game goes on; switched off for a frame and on again once the cause is gone, it opens;
- quit-pending, error-pending: the game ends (as Sys_Quit and as Sys_Error) with a request in flight: it is aborted
  and waited for, then the device closed, the request and the port given back, in that order;
- closed-then-quit: closed by level 0 first, the end calls nothing more (a second close is harmless).
These held before this change too: the cases pin them. Each broken adapter in BROKEN must make its case fail: a check
that never fails decides nothing.
"""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
import test_aga_native_source as native
from test_aw_serial_stream import UBSAN, executor_sources
from test_aw_serial_cancel import stub_headers

CASES = ("level0", "on-off-on", "missing", "busy", "setparams", "missing-at-start", "quit-pending", "error-pending",
         "closed-then-quit")
A = "aw_serial_amiga.h"
# a broken adapter and the case it must make fail: why -> (its text, the broken text, the case)
BROKEN = {
    "a request in flight not aborted at the close": ("if(!CheckIO(r))AbortIO(r);", "", "quit-pending"),
    "the device left open at the close": ("if(s->opened)CloseDevice(r);", "", "on-off-on"),
    "a device closed that never opened": ("if(s->opened)CloseDevice(r);", "CloseDevice(r);", "busy"),
    "no close at the game's end": ("(!serial_exit && atexit(serial_close))", "0", "error-pending"),
    "tried again every frame after a failure": ("if(!serial_attempt){serial_attempt=level;serial_open();}",
                                                "if(!serial_link){serial_attempt=level;serial_open();}", "missing"),
    "a failure that ends the game": ('Con_Printf("Serial debug unavailable\\n");',
                                     'Con_Printf("Serial debug unavailable\\n");exit(1);', "missing"),
}


def run_case(case, sources, headers):
    """The fixture built with SOURCES and run for CASE (AssertionError when the build or the case fails)."""
    native.NativeSourceTests().compile_run("aga_serial_lifecycle_test.c", sources, defines=["AW_SERIAL_DEBUG=1"],
                                           cflags=[*UBSAN, "-I" + str(headers)], arguments=[case])


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixtures")
class SerialLifecycle(unittest.TestCase):
    def run_case(self, case):
        names = executor_sources()
        self.assertIn("aw_remote.c", names)
        with tempfile.TemporaryDirectory() as tmp:
            stub_headers(Path(tmp))
            run_case(case, [SRC / n for n in names], tmp)

    def test_each_broken_adapter_fails_its_case(self):
        names = executor_sources()
        with tempfile.TemporaryDirectory() as tmp:
            headers = Path(tmp) / "headers"
            headers.mkdir()
            stub_headers(headers)
            for k, (why, (old, new, case)) in enumerate(BROKEN.items()):
                with self.subTest(why=why):
                    broken = Path(tmp) / str(k)   # aw_remote.c beside its adapter, the adapter broken
                    broken.mkdir()
                    for name in ("aw_remote.c", A):
                        text = (SRC / name).read_text(encoding="utf-8")
                        if name == A:
                            self.assertEqual(text.count(old), 1, why)
                            text = text.replace(old, new)
                        (broken / name).write_text(text, encoding="utf-8")
                    with self.assertRaises(AssertionError) as caught:
                        run_case(case, [broken / n if n == "aw_remote.c" else SRC / n for n in names], headers)
                    self.assertIn("Assertion", str(caught.exception))   # the fixture's own check failed, not the build


def _case_test(case):
    def test(self):
        self.run_case(case)
    test.__name__ = "test_" + case.replace("-", "_")
    test.__doc__ = "the case %s of tests/aga_serial_lifecycle_test.c" % case
    return test


for _case in CASES:
    setattr(SerialLifecycle, "test_" + _case.replace("-", "_"), _case_test(_case))


if __name__ == "__main__":
    unittest.main()
