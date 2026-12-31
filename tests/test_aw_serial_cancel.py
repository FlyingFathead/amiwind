# SPDX-License-Identifier: GPL-3.0-only
"""A run the serial debug link started never outlives the link, and no other run is touched.

tests/aga_serial_cancel_test.c runs the real adapter (aw_serial_amiga.h with AW_SERIAL_DEBUG=1), remote console,
executor and script reader on simulated frames with a scripted serial.device. One case a run of the fixture:
- the reply to a run request (R, a batch) or a script request (X) written short or failed, then level 0, a
  dedicated server or nothing: the run's step after its sleep never runs, the run ends cancelled, the link is not opened again
  by itself;
- a console run while the link's write fails, and one that starts in the frame the link's batch ends, then level 0:
  both go on to their end;
- controls: the link's batch with the link whole, then level 0 or a dedicated server; the link's script
  cancelled in its second part;
- a practice fight of one player closes nothing: the link's batch goes on to its end in it;
- the keys dbg sendkeycombo holds: its hook is told once at each way the link closes and when a staged script stays
  silent for 30 s, never while the link lives;
- the readout of dbg playstate: its hook is told once at each way the link closes and not of the silence, and its last
  sample counts as read only once a log read of the PC (L, or a range of D) has reached its end.
And the port opened only when asked (another device may be on it: a modem, a MIDI interface): at level 0, the
default, nothing of serial.device is called through start-up, every frame, the console's prints and a simulated
archive round (the archived variables' text built in memory and their values set again; no config file is written or
read); only a level 1 to 3 or the start option -awserial opens it, at the next frame (OPEN_CASES).
Each broken adapter in BROKEN must make its case fail: a check that never fails decides nothing.
"""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
import test_aga_native_source as native
from test_aw_serial_stream import UBSAN, executor_sources

CASES = ("batch-short-level0", "batch-error-dedicated", "batch-short-alone", "script-short-dedicated", "script-error-level0",
         "script-error-alone", "local-same-frame", "local-device-error", "batch-level0", "batch-dedicated",
         "practice-fight", "script-later-part", "held-keys", "play-readout")
OPEN_CASES = ("level0-never-opens", "start-option")
# a broken adapter and the case it must make fail: why -> (the unit, its text, the broken text, the case)
BROKEN = {
    "opened in the frame hook at level 0": ("aw_serial_amiga.h", "    if(!level || !serial_normal()){\n",
                                            "    if(!serial_link)serial_open();\n    if(!level || !serial_normal()){\n",
                                            "level0-never-opens"),
    "opened by a console print": ("aw_serial_amiga.h", "void AW_SerialLog(const char *msg)\n{\n",
                                  "static void serial_open(void);\nvoid AW_SerialLog(const char *msg)\n{\n"
                                  "    if(!serial_link)serial_open();\n", "level0-never-opens"),
    "closed in a practice fight": ("aw_serial_amiga.h", "!serial_duel() && ", "!serial_duel() && !AW_ArenaActive() && ",
                                   "practice-fight"),
    "an archived variable": ("aw_serial_amiga.h", '{"aw_serial_debug","0"}', '{"aw_serial_debug","0",true}',
                             "level0-never-opens"),
    "on by default": ("aw_serial_amiga.h", '{"aw_serial_debug","0"}', '{"aw_serial_debug","2"}', "level0-never-opens"),
    "opened at start-up": ("aw_remote.c", "    Cvar_RegisterVariable(&serial_level);\n",
                           "    Cvar_RegisterVariable(&serial_level);\n    serial_open();\n", "level0-never-opens"),
    "the start option ignored": ("aw_remote.c", '    if(COM_CheckParm("-awserial"))Cvar_Set("aw_serial_debug","2");\n',
                                 "", "start-option"),
    "held keys not told of the close": ("aw_serial_amiga.h", '    if(aw_serial_link_ended)aw_serial_link_ended("serial link closed");\n',
                                        "", "held-keys"),
    "held keys not told of the silence": ("aw_serial_amiga.h",
                                          '        if(aw_serial_link_ended)aw_serial_link_ended("serial link silent");\n',
                                          "", "held-keys"),
    "the play readout not told of the close": ("aw_serial_amiga.h",
                                               "    if(aw_serial_playstate_ended)aw_serial_playstate_ended();\n",
                                               "", "play-readout"),
    "the play readout ended by a silence": ("aw_serial_amiga.h",
                                            '        if(aw_serial_link_ended)aw_serial_link_ended("serial link silent");\n',
                                            "        if(aw_serial_playstate_ended)aw_serial_playstate_ended();\n",
                                            "play-readout"),
    "a range of the log read, not counted": ("aw_serial_wire.h", "            link_read(w,w->logged-a+b);\n", "",
                                             "play-readout"),
    "a part of the log counted as all of it": ("aw_serial_wire.h", "link_read(w,w->logged-a+b);",
                                               "link_read(w,w->logged);", "play-readout"),
    "the last part of the log read, not counted": ("aw_serial_wire.h", "value[9+len]=0;link_read(w,w->logged);",
                                                   "value[9+len]=0;", "play-readout"),
    "an older part read again takes the read back": ("aw_serial_wire.h",
                                                     "if(((end-w->read)&0xffffffffUL)<0x80000000UL)w->read=end;",
                                                     "w->read=end;", "play-readout"),
    "the log's header counted as a read": ("aw_serial_wire.h", "            if(!n){\n                sprintf(value,",
                                           "            if(!n){\n                link_read(w,w->logged);\n"
                                           "                sprintf(value,", "play-readout"),
    "with no link every sample unread": ("aw_remote.c", "    (void)mark;\n    return 1;\n",
                                         "    return !mark;\n", "play-readout"),
}


def stub_headers(folder):
    """The exec and serial.device headers of a host build in FOLDER: devices/serial.h is tests/aga_serial_device_stub.h."""
    for name in ("devices", "exec", "proto"):
        (folder / name).mkdir()
    (folder / "devices/serial.h").write_text('#include "%s"\n' % (ROOT / "tests/aga_serial_device_stub.h"))
    (folder / "exec/memory.h").write_text("")
    (folder / "proto/exec.h").write_text("")


def run_case(case, sources, headers):
    """The fixture built with SOURCES and run for CASE (AssertionError when the build or the case fails)."""
    native.NativeSourceTests().compile_run("aga_serial_cancel_test.c", sources, defines=["AW_SERIAL_DEBUG=1", "AW_PIT_LINK=1"],
                                           cflags=[*UBSAN, "-I" + str(headers)], arguments=[case])


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixtures")
class LinkRunNeverOutlivesTheLink(unittest.TestCase):
    def test_every_close_cancels_the_link_run_and_only_it(self):
        names = executor_sources()
        self.assertIn("aw_remote.c", names)
        with tempfile.TemporaryDirectory() as tmp:
            stub_headers(Path(tmp))
            for case in CASES:   # one build a case, so each case's result is its own
                with self.subTest(case=case):
                    run_case(case, [SRC / n for n in names], tmp)


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixtures")
class PortOpenedOnlyWhenAsked(unittest.TestCase):
    def test_level_0_never_touches_the_port_and_only_a_level_or_the_start_option_opens_it(self):
        names = executor_sources()
        self.assertIn("aw_remote.c", names)
        with tempfile.TemporaryDirectory() as tmp:
            stub_headers(Path(tmp))
            for case in OPEN_CASES:
                with self.subTest(case=case):
                    run_case(case, [SRC / n for n in names], tmp)

    def test_each_broken_adapter_fails_its_case(self):
        names = executor_sources()
        with tempfile.TemporaryDirectory() as tmp:
            headers = Path(tmp) / "headers"
            headers.mkdir()
            stub_headers(headers)
            for k, (why, (unit, old, new, case)) in enumerate(BROKEN.items()):
                with self.subTest(why=why):
                    broken = Path(tmp) / str(k)   # aw_remote.c beside its adapter and wire, one of them broken
                    broken.mkdir()
                    for name in ("aw_remote.c", "aw_serial_amiga.h", "aw_serial_wire.h"):
                        text = (SRC / name).read_text(encoding="utf-8")
                        if name == unit:
                            self.assertEqual(text.count(old), 1, why)
                            text = text.replace(old, new)
                        (broken / name).write_text(text, encoding="utf-8")
                    with self.assertRaises(AssertionError) as caught:
                        run_case(case, [broken / n if n == "aw_remote.c" else SRC / n for n in names], headers)
                    self.assertRegex(str(caught.exception), r"aga_\w+_test\.c:\d+: \w+: Assertion")   # not the build


if __name__ == "__main__":
    unittest.main()
