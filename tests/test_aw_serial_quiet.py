# SPDX-License-Identifier: GPL-3.0-only
"""The serial debug link, compiled into the default engine, touches nothing until a local step asks for it.

tests/aga_serial_quiet_test.c runs the real adapter (aw_serial_amiga.h and the headers it includes), remote console,
executor and script reader on simulated frames, with a counter of its own: a copy of aw_remote.c is compiled with
the adapter wrapped by tests/aga_serial_count.h, so every allocation, free, file call, exit-list entry, command,
console print, variable write and memory query written in the link's own files is recorded with the file it is
written in, serial.device's calls by the scripted device, and every console print is followed by console.c's calls
of the link (a model of them; CONSOLE_CALLS keeps it equal to console.c) with the link's memory compared before and
after, so a captured print is recorded too. Start-up runs quake.rc as the builder writes it. One case a run:
- level 0 touches nothing: start-up, frames, console prints, the configuration written and read again, a load, a
  practice fight, a cable duel, a dedicated server, the remote console, a listen server, a network game, a demo, shutdown;
- a level a start-up file sets is not used (set back to 0 at aw_startup, with a line); -awserial and a test drive's
  test.cfg are local steps and are used;
- a demo, a network game and a listen server close it for the rest of the run, before the command buffer runs; a
  demo where it starts (cl_demo.c, linked beside the fixture, with playdemo and timedemo): one that starts and ends
  in a frame at level 0, with the remote log on and off, opens nothing afterwards, and an open link is told, closed
  and its run cancelled before the demo is read;
- levels 1 to 3 open it at the next frame, memory before the port; 1 cannot run anything; only 3 captures what the
  stream leaves out; other values open nothing; a device error or a blocked mode closes it and nothing reopens it
  until it is armed again; back at 0 only the link's own request, device, log file, memory and run are let go, then
  not one call, to the end of the run.
Each broken link in BROKEN must make its case fail: a check that never fails decides nothing. HELD names the guards
that another guard also holds: removed alone the case still passes (the other one holds it); removed together with
that other one it fails, and that pair is in BROKEN.
"""
import ast
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/aga/src"
import test_aga_native_source as native
from test_aw_serial_stream import UBSAN, executor_sources
from test_aw_serial_cancel import stub_headers

# the link's own files: what the counter counts, and what a broken link may change
LINK = ("aw_serial_amiga.h", "aw_serial_wire.h", "aw_serial_poll.h", "aw_serial_files.h", "aw_serial_meter.h")
CASES = ("level0-quiet", "startup-file-ignored", "startup-option", "test-drive-level", "demo-latch", "demo-same-frame",
         "demo-same-frame-nolog", "demo-open-link", "levels", "level1-read-only", "error-rearm", "multiplayer-latch",
         "listen-latch", "no-unsolicited-reopen", "practice-and-duel", "return-to-0")
A = "aw_serial_amiga.h"
DEMO = "cl_demo.c"   # the game's demo unit, linked beside the fixture (a broken link may change it too)
FRAME_TOP = "    int level=serial_asked();\n"
DEMO_LATCH = "    serial_networked=1;   /* latched first, whatever the level and the remote log say */\n"
DEMO_STOP = '    if(serial_link || serial_run[0])serial_stop("serial debug stopped: a demo");\n'
# a broken link and the case it must make fail: why -> ((unit, its text, the broken text), ..., the case)
BROKEN = {
    # the counter sees each kind of call on its own
    "opened in the frame hook at level 0": ((A, FRAME_TOP, FRAME_TOP + "    if(!serial_link)serial_open();\n"),
                                            "level0-quiet"),
    "allocates at level 0": ((A, FRAME_TOP, FRAME_TOP + "    {static void *held;if(!held)held=AW_TryCalloc(1,16);}\n"),
                             "level0-quiet"),
    "reads a file at level 0": ((A, FRAME_TOP, FRAME_TOP + "    {static FILE *f;if(!f)f=fopen(\"quake.rc\",\"rb\");}\n"),
                                "level0-quiet"),
    "queues a command at level 0": ((A, FRAME_TOP, FRAME_TOP + "    if(!level)Cbuf_AddText(\"\");\n"), "level0-quiet"),
    "asks exec for memory at level 0": ((A, FRAME_TOP, FRAME_TOP + "    (void)AvailMem(MEMF_FAST);\n"), "level0-quiet"),
    "prints at level 0": ((A, FRAME_TOP, FRAME_TOP + "    if(!level)Con_Printf(\"\");\n"), "level0-quiet"),
    # the level
    "no level check": ((A, "    if(!level || !serial_normal()){\n", "    if(!serial_normal()){\n"), "level0-quiet"),
    "any number is a level": ((A, "    int level=serial_level.value==1?1:serial_level.value==2?2:serial_level.value==3?3:0;\n",
                               "    int level=(int)serial_level.value;\n"), "levels"),
    "suppressed prints captured below level 3": ((A, "serial_link && serial_level.value==3 &&",
                                                  "serial_link && serial_level.value>0 &&"), "levels"),
    "level 1 runs commands": ((A, "s->wire.readonly=serial_level.value==1;", "s->wire.readonly=0;"),
                              "level1-read-only"),
    "logged after level 0": ((A, "if(serial_link && msg && serial_level.value>0 && ", "if(serial_link && msg && "),
                             "return-to-0"),
    # start-up
    "a start-up file's level used": ((A, "    return serial_started || COM_CheckParm(\"-awserial\")?level:0;\n",
                                      "    return level;\n"), "startup-file-ignored"),
    "a start-up file's level not set back": ((A, "        Cvar_Set(\"aw_serial_debug\",\"0\");\n", ""),
                                             "startup-file-ignored"),
    "the start option ignored": (("aw_remote.c", '    if(COM_CheckParm("-awserial"))Cvar_Set("aw_serial_debug","2");\n',
                                  ""), "startup-option"),
    # the play modes and the latch
    "no demo latch": ((A, "svs.maxclients>1 || cls.demoplayback ||", "svs.maxclients>1 ||"), "demo-latch"),
    "the latch forgets": ((A, "        serial_networked=1;\n", "        ;\n"), "multiplayer-latch"),
    # where a demo starts
    "a demo's start not latched": ((A, DEMO_LATCH, ""), "demo-same-frame"),
    "a demo's start latched only at a level": ((A, DEMO_LATCH, "    if(serial_asked())serial_networked=1;\n"),
                                               "demo-same-frame"),
    "a demo's start latched only with the remote log on": ((A, DEMO_LATCH,
                                                            "    if(aw_remote_log.value>0)serial_networked=1;\n"),
                                                           "demo-same-frame-nolog"),
    "the demo unit does not tell the link": ((DEMO, "\tAW_SerialDemoStarted ();\n", ""), "demo-same-frame"),
    # timedemo sets demonum -1 before it plays the demo through CL_PlayDemo_f
    "only playdemo tells the link": ((DEMO, "\tAW_SerialDemoStarted ();\n",
                                      "\tif (cls.demonum != -1)\n\t\tAW_SerialDemoStarted ();\n"),
                                     "demo-same-frame-nolog"),
    "a demo's start leaves the link open": ((A, DEMO_STOP, ""), "demo-open-link"),
    "a demo's start keeps the link's run": ((A, DEMO_STOP, "    if(serial_link)serial_close();\n"), "demo-open-link"),
    "closed in a practice fight": ((A, "!serial_duel() && ", "!serial_duel() && !AW_ArenaActive() && "), "practice-and-duel"),
    "open in a cable duel": ((A, "!serial_duel() && ", ""), "practice-and-duel"),
    "opened by itself after a cable duel": (("aw_remote.c", "    serial_frame();\n",
                                             "    {extern int AW_PitOwnsInput(void);if(!AW_PitOwnsInput())serial_frame();}\n"),
                                            "practice-and-duel"),
    "open on a dedicated server": ((A, "cls.state!=ca_dedicated && ", ""), "no-unsolicited-reopen"),
    "open while connected without a local server": ((A, "(cls.state!=ca_connected || sv.active) && ", ""),
                                                    "no-unsolicited-reopen"),
    "opened beside the remote console": ((A, " && aw_remote.value<=0;", ";"), "no-unsolicited-reopen"),
    "reopened by itself after a blocked mode": ((A, "        serial_attempt=level?-1:0;\n",
                                                 "        serial_attempt=0;\n"), "no-unsolicited-reopen"),
    "retried after a device error": (("aw_serial_poll.h", '    serial_stop("serial debug I/O error");\n',
                                      '    serial_stop("serial debug I/O error");serial_attempt=0;\n'), "error-rearm"),
    # back at 0
    "the device left open": ((A, "        if(s->opened)CloseDevice(r);\n", ""), "return-to-0"),
    "the log file left open": ((A, "    link_file_close(&s->wire);link_discard(&s->wire);\n",
                                "    link_discard(&s->wire);\n"), "return-to-0"),
    "the link's run not cancelled": ((A, "    if(cancel)AW_ExecCancel(why);\n", ""), "return-to-0"),
    # the guards HELD below, removed with their twin
    "a cable duel: neither the play mode nor the poll": ((A, "!serial_duel() && ", ""),
                                                        ("aw_remote.c", "     if(AW_PitOwnsInput())return;}\n", "     }\n"),
                                                        "practice-and-duel"),
    "demo: neither the latch nor the play mode": ((A, "svs.maxclients>1 || cls.demoplayback ||", "svs.maxclients>1 ||"),
                                                  (A, "!cls.demoplayback &&", "1 &&"), "demo-latch"),
    "several players: neither the latch nor the play mode": ((A, "svs.maxclients>1 || cls.demoplayback ||",
                                                              "cls.demoplayback ||"),
                                                             (A, "svs.maxclients==1 && ", ""), "listen-latch"),
    "remote console: neither the frame hook nor the poll": ((A, " && aw_remote.value<=0;", ";"),
                                                            ("aw_serial_poll.h",
                                                             '    if(aw_remote.value>0){serial_stop("serial debug stopped");return;}\n',
                                                             ""), "no-unsolicited-reopen"),
}
# a guard another one also holds: why -> ((unit, text, broken text), the case it passes alone, what holds it)
HELD = {
    "the poll's cable duel check": (("aw_remote.c", "     if(AW_PitOwnsInput())return;}\n", "     }\n"),
                                    "practice-and-duel", "the link's play mode keeps it shut in a duel"),
    "the play mode's demo check": ((A, "!cls.demoplayback &&", "1 &&"), "demo-latch",
                                   "the latch, evaluated first in serial_normal, closes it for a demo"),
    "the play mode's one-player check": ((A, "svs.maxclients==1 && ", ""), "listen-latch",
                                         "the latch, evaluated first in serial_normal, closes it for more than one slot"),
    "the poll's remote console check": (("aw_serial_poll.h",
                                         '    if(aw_remote.value>0){serial_stop("serial debug stopped");return;}\n', ""),
                                        "no-unsolicited-reopen",
                                        "the frame hook's play mode closes it and returns before the poll"),
}
# console.c's calls of the link, which the fixture's console model makes: (a line of Con_Printf, how often)
CONSOLE_CALLS = (("if (AW_SerialFull ())", 1), ("AW_SerialLog (msg);", 3))
# the calls the counter must see in the link's files: memory, files, the exit list, commands, prints, variables
EFFECT = re.compile(r"^(?:f(?:open|read|write|seek|tell|gets|puts|printf|close|flush|putc|getc|eof|error)|malloc|calloc|"
                    r"realloc|free|open|read|write|lseek|close|remove|rename|unlink|atexit|AW_Try\w+|Cbuf_\w+|"
                    r"Cmd_ExecuteString|AW_Exec(?:Stage|ParseBatch|Submit|Cancel|FromFile)|AW_ScriptFromSerial|"
                    r"AvailMem|Con_Printf|Cvar_Set\w*)$")
# serial.device's calls, counted by the fixture's device
DEVICE = {"CreateMsgPort", "DeleteMsgPort", "CreateIORequest", "DeleteIORequest", "OpenDevice", "CloseDevice", "DoIO",
          "SendIO", "CheckIO", "WaitIO", "AbortIO"}


def quake_rc():
    """quake.rc as tools/build_aga.py writes it into the boot folder, or ''."""
    text = (ROOT / "tools/build_aga.py").read_text(encoding="utf-8")
    m = re.search(r"\(boot/'id1/quake\.rc'\)\.write_text\(('(?:[^'\\]|\\.)*')", text)
    return ast.literal_eval(m.group(1)) if m else ""


def called(text):
    """The names TEXT calls (a name and an opening parenthesis), comments and strings left out."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    return set(re.findall(r"(?<![\w.>])([A-Za-z_]\w*)\s*\(", text))


def uncounted(links, count):
    """The effect calls in LINKS ({file: text}) that COUNT's macros and the device do not count: [(file, name)]."""
    counted = set(re.findall(r"(?m)^#define\s+(\w+)\(", count)) | DEVICE
    return sorted((f, n) for f, t in links.items() for n in called(t) if EFFECT.match(n) and n not in counted)


def console_refused(console):
    """What differs between console.c Con_Printf's calls of the link and the fixture's model: [reason]."""
    body = re.search(r"void Con_Printf \(char \*fmt, \.\.\.\)\n\{(.*?)\n\}\n", console, re.S)
    if not body:
        return ["no Con_Printf"]
    bad = ["%s %d times, not %d" % (line, body.group(1).count(line), n) for line, n in CONSOLE_CALLS
           if body.group(1).count(line) != n]
    if console.count("AW_Serial") != sum(n for _, n in CONSOLE_CALLS):
        bad.append("console.c calls the link outside Con_Printf")
    first = body.group(1).find("if (!want)")
    full = body.group(1).find(CONSOLE_CALLS[0][0])
    if not 0 <= first < full < body.group(1).find("return;", first):
        bad.append("AW_SerialFull is not asked in the stream-off branch")
    return bad


def broken_tree(folder, changes):
    """FOLDER/link: the link's files with CHANGES ((unit, text, broken text), ...) made; FOLDER/remote: aw_remote.c
    and the demo unit cl_demo.c (changed too when a change names them); FOLDER/wrap: the wrapper the copy of
    aw_remote.c includes as its adapter. Returns (the copy of aw_remote.c, the wrapper folder); the copy of cl_demo.c
    lies beside the copy of aw_remote.c."""
    link, remote, wrap = folder / "link", folder / "remote", folder / "wrap"
    for d in (link, remote, wrap):
        d.mkdir()
    for name, target in [(n, link) for n in LINK] + [("aw_remote.c", remote), (DEMO, remote)]:
        text = (SRC / name).read_text(encoding="utf-8")
        for unit, old, new in changes:
            if unit == name:
                if text.count(old) != 1:
                    raise AssertionError("%s: %r is not there exactly once" % (name, old))
                text = text.replace(old, new)
        (target / name).write_text(text, encoding="utf-8")
    (wrap / "aw_serial_amiga.h").write_text(
        '#include "%s"\n#include "%s"\n#include "%s"\n' % (ROOT / "tests/aga_serial_count.h", link / "aw_serial_amiga.h",
                                                          ROOT / "tests/aga_serial_uncount.h"), encoding="utf-8")
    return remote / "aw_remote.c", wrap


def run_case(case, folder, headers, changes=()):
    """The counted fixture built with the link changed by CHANGES and run for CASE (AssertionError when the build or
    the case fails)."""
    remote, wrap = broken_tree(folder, changes)
    names = executor_sources()
    native.NativeSourceTests().compile_run(
        "aga_serial_quiet_test.c", [remote if n == "aw_remote.c" else SRC / n for n in names] + [remote.parent / DEMO],
        defines=["AW_SERIAL_DEBUG=1", "AW_PIT_LINK=1"], cflags=[*UBSAN, "-I" + str(wrap), "-I" + str(headers)],
        arguments=[case, quake_rc()])


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native fixtures")
class LinkTouchesNothingUntilAsked(unittest.TestCase):
    def test_every_case(self):
        self.assertIn("aw_remote.c", executor_sources())
        self.assertNotIn(DEMO, executor_sources())   # linked once, as the copy a broken link may change
        with tempfile.TemporaryDirectory() as tmp:
            headers = Path(tmp) / "headers"
            headers.mkdir()
            stub_headers(headers)
            for k, case in enumerate(CASES):   # one build a case, so each case's result is its own
                with self.subTest(case=case):
                    (Path(tmp) / str(k)).mkdir()
                    run_case(case, Path(tmp) / str(k), headers)

    def test_each_broken_link_fails_its_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            headers = Path(tmp) / "headers"
            headers.mkdir()
            stub_headers(headers)
            for k, (why, (*changes, case)) in enumerate(BROKEN.items()):
                with self.subTest(why=why):
                    (Path(tmp) / str(k)).mkdir()
                    with self.assertRaises(AssertionError) as caught:
                        run_case(case, Path(tmp) / str(k), headers, changes)
                    self.assertIn("Assertion", str(caught.exception))   # the fixture's own check failed, not the build

    def test_each_held_guard_has_its_pair_in_broken(self):
        pairs = {tuple(map(tuple, v[:-1])) for v in BROKEN.values() if len(v) == 3}
        for why, (change, case, holder) in HELD.items():
            with self.subTest(why=why):
                self.assertTrue(any(tuple(change) in p for p in pairs), why)
                self.assertTrue(holder)


class CounterSeesWhatTheLinkCalls(unittest.TestCase):
    def test_every_effect_call_of_the_link_is_counted(self):
        count = (ROOT / "tests/aga_serial_count.h").read_text(encoding="utf-8")
        links = {n: (SRC / n).read_text(encoding="utf-8") for n in LINK}
        self.assertEqual(uncounted(links, count), [])
        undone = set(re.findall(r"(?m)^#define\s+(\w+)\(", count)) - set(
            re.findall(r"(?m)^#undef\s+(\w+)", (ROOT / "tests/aga_serial_uncount.h").read_text(encoding="utf-8")))
        self.assertEqual(undone, set())   # the rest of aw_remote.c is compiled as in the game

    def test_the_count_check_refuses_broken_samples(self):
        count = (ROOT / "tests/aga_serial_count.h").read_text(encoding="utf-8")
        self.assertEqual(uncounted({"x.h": "free(p);OpenDevice(a,0,r,0);"}, count), [])
        self.assertEqual(uncounted({"x.h": "fputc(c,f);"}, count), [("x.h", "fputc")])
        self.assertEqual(uncounted({"x.h": "Cbuf_AddText(t);"}, count.replace("#define Cbuf_AddText(", "#define X(")),
                         [("x.h", "Cbuf_AddText")])
        self.assertEqual(uncounted({"x.h": '/* fputc(c,f); */ s="fputc(";'}, count), [])

    def test_the_console_model_is_console_c(self):
        self.assertEqual(console_refused((SRC / "console.c").read_text(encoding="utf-8")), [])

    def test_the_console_check_refuses_broken_samples(self):
        good = (SRC / "console.c").read_text(encoding="utf-8")
        for old, new in (("AW_SerialLog (msg);", "AW_SerialLog (msg);AW_SerialLog (msg);"),
                         ("if (AW_SerialFull ())", "if (1)"),
                         ("void Con_Printf (char *fmt, ...)\n{", "void Con_Printf (char *fmt, ...)\n{\n\tAW_SerialLog (fmt);")):
            bad = good.replace(old, new, 1)
            self.assertNotEqual(bad, good, old)
            self.assertTrue(console_refused(bad), old)
        self.assertTrue(console_refused(good + "\nvoid f(void){AW_SerialLog (\"x\");}\n"))

    def test_quake_rc_runs_the_start_up_files_before_aw_startup(self):
        rc = quake_rc().splitlines()
        self.assertEqual(rc[-1], "aw_startup")
        self.assertTrue([line for line in rc if line == "exec autoexec.cfg"])
        self.assertEqual([line for line in rc[:-1] if line == "aw_startup"], [])


if __name__ == "__main__":
    unittest.main()
