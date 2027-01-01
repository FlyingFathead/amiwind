# SPDX-License-Identifier: GPL-3.0-only
"""The serial debug link (docs/EXPERIMENTAL-SERIAL.md, SERIAL-DEBUG-BRIDGE-77) is closed and apart in every default build.

- COMPILED IN BY DEFAULT, A MINIMAL BUILD WITHOUT IT (SERIAL-LINK-IN-DEFAULT-BUILD-77): in the engine units the link
  touches (aw_remote.c, aw_remote.h, console.c, aw_script.c, aw_script.h, aw_movie.c, cl_demo.c) every line that names
  it lies inside `#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG`, but for aw_script.c's include of aw_serial_source.h,
  whose other branch is the plain stdio calls the script reader used before; the engine Makefile defines it for the
  default SERIAL_LINK=in and leaves it out for SERIAL_LINK=out (the builder's --serial-link out: the minimal engine,
  whose binary is the engine every build made before; the builder passes its choice on every make, so a SERIAL_LINK the
  environment holds never changes what it builds; tests/test_serial_link_choice.py runs make, and the builder's own
  make with an inherited value); no launcher, configuration or boot file passes its start option or sets its level.
  (Measured costs: docs/performance/DEBUG_COST.md.)
- OPENED ONLY WHEN ASKED: nothing is allocated and no device opened until the level aw_serial_debug (default 0, not
  saved in config.cfg; -awserial sets 2) is 1 to 3 in normal single-player play: serial_open is called only from the
  frame hook, after the level and the play mode are checked. A level set by a start-up file (quake.rc's configuration
  files, before its last line aw_startup) is not used without -awserial: aw_startup sets it back to 0 with a console
  line, and only then do the console, a file run with exec or a test drive's test.cfg set it (the native fixture
  counts every call the link makes: tests/test_aw_serial_quiet.py).
- RECEIVING IS NOT RUNNING: in the wire, the batch parser and the executor are reached only from the R request (an
  awbatch) and the X request (a whole script, through the script reader's preflight); U, B, P and G stage and read
  back (the native fixtures show it: tests/test_aw_serial.py, tests/test_aw_serial_stream.py).
- APART FROM MULTIPLAYER AND THE OTHER BLOCKED MODES: no network, server or client unit names the link, but for
  cl_demo.c's one call where a demo starts; only aw_remote.c includes the adapter and only console.c calls its log; an
  arena fight, a dedicated server and the remote console close it until it is armed again (aw_serial_debug 0, then a
  level); a server with more than one slot or a connection over a network driver closes it for the rest of the run,
  latched in the frame hook before the command buffer runs, so a server's stuffed commands cannot arm it again; a demo
  too, latched where it starts (cl_demo.c CL_PlayDemo_f, which timedemo goes through, before playback is set and before
  any of it is read), since a demo can start and end between two frame hooks while its stuffed lines run after it; the
  frame hook's look at a demo stays as a second guard.

The checks are functions over the files' text, and each one is also run on a deliberately broken sample, which it must
refuse: a check that never refuses decides nothing."""
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
for p in (ROOT / 'src', ROOT / 'tools'):
    if str(p) not in sys.path:
        sys.path.append(str(p))

GUARD = re.compile(r'#\s*if\s+defined\s*\(\s*AW_SERIAL_DEBUG\s*\)\s*&&\s*AW_SERIAL_DEBUG\s*$')
# what names the link in a unit that is not its own: its functions, its headers
NAMES = re.compile(r'AW_Serial\w*|AW_ScriptFromSerial|\bserial_(?:open|poll|frame|close|start|link|text|path|size)\b'
                   r'|aw_serial_\w+\.h')
# the units the link reaches into, and the link's own headers
TOUCHED = ('aw_remote.c', 'aw_remote.h', 'console.c', 'aw_script.c', 'aw_script.h', 'aw_movie.c', 'cl_demo.c')
# the one call a client unit makes: where a demo starts, the link is closed for the rest of the run
DEMO_UNIT, DEMO_CALL = 'cl_demo.c', 'AW_SerialDemoStarted'
OWN = ('aw_serial_amiga.h', 'aw_serial_wire.h', 'aw_serial_poll.h', 'aw_serial_meter.h', 'aw_serial_files.h',
       'aw_serial_source.h')
# the one line outside the switch: the script reader's include of its source header (its #else is plain stdio)
SOURCE_INCLUDE = '#include "aw_serial_source.h"'
# the units of the network game: the drivers, the server, the client, the host's commands, QuakeC
NET_UNIT = re.compile(r'(?:net_\w+|sv_\w+|cl_\w+|host_cmd|pr_\w+)\.[ch]$')
START_OPTION = '-awserial'
LEVEL = 'aw_serial_debug'
# the files that may name the start option or the level: the link itself, its docs, its tools and their tests (the
# builder is scanned like every other tool since the link is compiled in by default: what it writes into an image, a
# launcher or an emulator configuration is in its own text)
# (aw_serial_files.h: the link's own macro reader, included only by its wire header aw_serial_wire.h, names the per-macro
# start option
# -awserialexport=NAME, which the armed link alone reads)
# (config/debug-commands.txt: the dbg help catalogue, whose two serial rows name the level as the setting that
# "dbg serial" and "dbg serial poll" change when the player types them; nothing in it runs at start, and
# test_the_debug_catalogue_names_the_level_in_its_serial_rows_only pins those two rows as the only lines)
DEBUG_CATALOGUE = 'config/debug-commands.txt'
START_OPTION_FILES = {'engine/aga/src/aw_serial_amiga.h', 'engine/aga/src/aw_serial_files.h', 'engine/aga/src/aw_remote.c',
                      DEBUG_CATALOGUE, 'docs/EXPERIMENTAL-SERIAL.md',
                      'docs/EXPERIMENTAL_FLAGS.md', 'docs/performance/DEBUG_COST.md', 'tools/aw_serial.py',
                      'tools/aw_serial_run.py', 'tests/test_serial_debug_off.py'}
# the unit that reads the start line has the list of the options a player may type (ENGINE-ARGS-32): start_line_refused
START_LINE = 'engine/aga/src/sys_amiga.c'
START_LINE_ROW = '{"%s", 0, 0, 0}' % START_OPTION
# what the off branch of aw_serial_source.h must be: the stdio calls the script reader made before the link
STDIO = {'script_open(path)': 'fopen(path,"rb")', 'script_missing(f,path)': '(!(f))', 'script_gets': 'fgets',
         'script_seek': 'fseek', 'script_tell': 'ftell', 'script_eof': 'feof', 'script_error': 'ferror',
         'script_close': 'fclose'}
# what the play-mode check must refuse (aw_serial_amiga.h serial_normal)
NORMAL = ('!link_multiplayer()', '!serial_duel()', 'cls.state!=ca_dedicated', '!cls.demoplayback',
          'svs.maxclients==1', '(cls.state!=ca_connected || sv.active)', 'aw_remote.value<=0')
# the files a start option could be written in: scripts, sources, settings, launcher and emulator configurations
TEXT_SUFFIXES = {'', '.py', '.c', '.h', '.s', '.asm', '.i', '.cfg', '.json', '.txt', '.sh', '.ini', '.uae', '.conf',
                 '.fs-uae', '.template', '.in', '.mk'}


def start_line_refused(text):
    """What is wrong in the start line's unit TEXT: it may name the start option once, as its row in the list of the options
    a player may type, never the level, and a start without a line holds the game's name alone."""
    table = re.search(r'aw_start_options\[AW_START_OPTIONS\] = \{\n(.*?)\n\};', text, re.S)
    bad = []
    if text.count(START_OPTION) != 1 or not table or table.group(1).count(START_LINE_ROW) != 1:
        bad.append('the start option outside its one row')
    if LEVEL in text:
        bad.append('the level')
    if not re.search(r'start_argv\[[^\]]*\] = \{"AmiWind", NULL\};', text):
        bad.append('a start without a line holds more than the name')
    return bad


def unguarded(text, allowed=()):
    """The lines of TEXT that name the link outside the switch's #if block (its #else counts as outside), but for the
    lines in ALLOWED: [(n, line)]."""
    stack, bad = [], []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s in allowed and not any(stack):
            continue
        if s.startswith('#'):
            word = s[1:].strip()
            if word.startswith('if'):
                stack.append(bool(GUARD.match(s)))
                continue
            if word.startswith('el'):
                if stack:
                    stack[-1] = False
                continue
            if word.startswith('endif'):
                if stack:
                    stack.pop()
                continue
        if NAMES.search(line) and not any(stack):
            bad.append((n, s))
    return bad


def function_body(text, name):
    """The body of the C function NAME in TEXT (from its opening brace to the matching one), or ''."""
    m = re.search(r'\b' + re.escape(name) + r'\s*\([^)]*\)\s*\{', text)
    if not m:
        return ''
    depth, at = 0, m.end() - 1
    for i in range(at, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if not depth:
                return text[at + 1:i]
    return ''


def open_refused(adapter, remote, movie):
    """What is wrong with how ADAPTER's text (aw_serial_amiga.h) opens the link, REMOTE's (aw_remote.c) arms it and
    MOVIE's (aw_movie.c) ends the start-up: [reason]. The level is a cvar of default 0 that config.cfg does not keep;
    -awserial sets 2; serial_open is called only from the frame hook, after the level and the play mode are checked;
    the multiplayer latch is evaluated first in every frame, whatever the level; the play mode refuses every blocked
    mode; before aw_startup only -awserial lets a level count, and aw_startup (AW_MovieStartup, first of all) sets a
    level a start-up file set back to 0 unless -awserial was given."""
    bad = []
    if not re.search(r'static cvar_t serial_level=\{"%s","0"\};' % LEVEL, adapter):
        bad.append('the level: a cvar of default 0 that config.cfg does not keep (no archive flag)')
    init = function_body(remote, 'AW_RemoteInit')
    if 'if(COM_CheckParm("%s"))Cvar_Set("%s","2");' % (START_OPTION, LEVEL) not in init:
        bad.append('AW_RemoteInit: -awserial sets the level to 2')
    calls = [m.start() for m in re.finditer(r'\bserial_open\s*\(\s*\)\s*;', adapter)]
    frame = function_body(adapter, 'serial_frame')
    if len(calls) != 1 or 'serial_open();' not in frame:
        bad.append('serial_open: called once, from the frame hook only')
    lines = [s.strip() for s in frame.strip().splitlines()]
    if len(lines) < 2 or not lines[0].startswith('int level=') or not lines[1].startswith('if(link_multiplayer() &&'):
        bad.append('serial_frame: the multiplayer latch first, in every frame, whatever the level')
    if not lines or lines[0] != 'int level=serial_asked();':
        bad.append('serial_frame: the level through serial_asked (no level before start-up without -awserial)')
    asked = ' '.join(function_body(adapter, 'serial_asked').split())
    if ('return serial_started || COM_CheckParm("%s")?level:0;' % START_OPTION not in asked
            or 'int level=serial_level.value==1?1:serial_level.value==2?2:serial_level.value==3?3:0;' not in asked):
        bad.append('serial_asked: 1 to 3, else 0; and 0 before start-up has run, without -awserial')
    done = [s.strip() for s in function_body(adapter, 'AW_SerialStartupDone').strip().splitlines()]
    if (done[:3] != ['if(serial_started)return;', 'serial_started=1;',
                     'if(serial_level.value!=0 && !COM_CheckParm("%s")){' % START_OPTION]
            or 'Cvar_Set("%s","0");' % LEVEL not in done or not any(s.startswith('Con_Printf(') for s in done)):
        bad.append('AW_SerialStartupDone: once; a level a start-up file set is set back to 0 without -awserial, '
                   'with a console line')
    if len(re.findall(r'\bserial_started\s*=', adapter)) != 1:
        bad.append('serial_started: set by AW_SerialStartupDone only')
    startup = [s.strip() for s in function_body(movie, 'AW_MovieStartup').strip().splitlines()
               if not s.strip().startswith('/*')]
    if startup[:3] != ['#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG', 'AW_SerialStartupDone();', '#endif']:
        bad.append('AW_MovieStartup (aw_startup): AW_SerialStartupDone first, before a test drive\'s test.cfg runs')
    steps = [frame.find(x) for x in ('if(!level || !serial_normal()){', 'serial_stop("serial debug stopped");',
                                     'return;', 'serial_open();', 'serial_poll();')]
    if not frame or min(steps) < 0 or steps != sorted(steps):
        bad.append('serial_frame: no level or a blocked mode closes it and returns before it is opened or read')
    if re.search(r'\bserial_close\s*\(', frame):
        bad.append('serial_frame: every close goes through serial_stop, which cancels the run the link started')
    if 'return AW_PitOwnsInput();' not in function_body(adapter, 'serial_duel'):
        bad.append('serial_duel: a duel between two machines, which owns the port and the keys')
    normal = function_body(adapter, 'serial_normal')
    missing = [x for x in NORMAL if x not in normal]
    if missing:
        bad.append('serial_normal: refuses ' + ', '.join(missing))
    mp = function_body(adapter, 'link_multiplayer')
    if ('svs.maxclients>1' not in mp or 'cls.netcon->driver!=0' not in mp or 'serial_networked=1;' not in mp
            or 'cls.demoplayback' not in mp or not mp.strip().endswith('return serial_networked;')):
        bad.append('link_multiplayer: a server with more than one slot, a connection over a network driver, or a '
                   'demo, latched for the rest of the run')
    for name in ('AW_SerialLog', 'AW_SerialFull'):
        if 'serial_normal()' not in function_body(adapter, name):
            bad.append(name + ': only in normal play')
    return bad


# the ways a unit could start demo playback
PLAYBACK_ON = re.compile(r'\bdemoplayback\s*=\s*(?:true|1)\s*;')


def demo_refused(adapter, demo, texts):
    """What is wrong with how a demo closes the link: ADAPTER's text (aw_serial_amiga.h), DEMO's (cl_demo.c), TEXTS
    ({unit: text}, every engine unit): [reason]. AW_SerialDemoStarted latches first, unconditionally, then tells, closes
    the link and cancels its run through serial_stop; cl_demo.c CL_PlayDemo_f calls it, inside the switch, once the demo
    file is open and right before playback is set, before the track header or any message is read; that is the only
    place playback starts, and timedemo goes through CL_PlayDemo_f."""
    bad = []
    body = function_body(adapter, DEMO_CALL)
    started = [s.strip() for s in body.strip().splitlines()]
    if not started or not started[0].startswith('serial_networked=1;'):
        bad.append(DEMO_CALL + ': the latch first, whatever the level and the remote log say')
    if 'serial_stop(' not in body or re.search(r'\bserial_close\s*\(', body):
        bad.append(DEMO_CALL + ': an open link closed through serial_stop, which cancels the run it started')
    if len(re.findall(r'\bserial_networked\s*=\s*1\s*;', adapter)) != 2:
        bad.append('serial_networked: set by link_multiplayer and ' + DEMO_CALL + ' only')
    play = function_body(demo, 'CL_PlayDemo_f')
    lines = [s.strip() for s in play.splitlines() if s.strip() and not s.strip().startswith('/*')]
    at = lines.index('cls.demoplayback = true;') if 'cls.demoplayback = true;' in lines else -1
    if at < 3 or lines[at - 3:at] != ['#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG', DEMO_CALL + ' ();', '#endif']:
        bad.append('CL_PlayDemo_f: ' + DEMO_CALL + ' right before playback is set, inside the switch')
    steps = [play.find(x) for x in ('COM_FOpenFile', DEMO_CALL, 'cls.demoplayback = true;', 'CL_ReadDemoTrack')]
    if min(steps) < 0 or steps != sorted(steps) or len(re.findall(r'\b%s\s*\(' % DEMO_CALL, demo)) != 1:
        bad.append('CL_PlayDemo_f: once, after the demo file is open, before its track header or a message is read')
    starts = sorted(unit for unit, text in texts.items() for _ in PLAYBACK_ON.finditer(text))
    if starts != [DEMO_UNIT] or not PLAYBACK_ON.search(play):
        bad.append('demo playback starts in cl_demo.c CL_PlayDemo_f only: %r' % starts)
    timed = function_body(demo, 'CL_TimeDemo_f')
    if not 0 <= timed.find('CL_PlayDemo_f ();') < timed.find('cls.timedemo = true;'):
        bad.append('CL_TimeDemo_f: through CL_PlayDemo_f')
    return bad


def source_refused(source):
    """What is wrong with the off branch of aw_serial_source.h's text: [reason]. It must be the plain stdio calls."""
    directives = [s.strip() for s in source.splitlines() if s.strip().startswith('#')]
    if not directives or not GUARD.match(directives[0]) or directives[-1] != '#endif':
        return ['the header is not split by the switch']
    parts = re.split(r'(?m)^#else\s*$', source)
    if len(parts) != 2:
        return ['the header has not exactly one #else']
    off = parts[1].rsplit('#endif', 1)[0]
    found = dict(re.findall(r'(?m)^#define\s+(\w+(?:\([^)]*\))?)\s+(.+?)\s*$', off))
    if found != STDIO:
        return ['the off branch is not the plain stdio calls: %r' % found]
    return []


RUNS = re.compile(r'AW_Exec(?:Submit|ParseBatch|Stage|FromFile)\b|AW_ScriptFromSerial\b|Cbuf_\w+')


def run_refused(wire):
    """The requests of link_request in WIRE's text that reach the parser, the script reader or the executor other than
    R (an awbatch, the executor's parser) and X (a whole script, the script reader's preflight): [op]."""
    body = function_body(wire, 'link_request')
    parts = re.split(r"\n\s*case '(.)':", body)
    bad = []
    for i in range(1, len(parts) - 1, 2):
        op, code = parts[i], parts[i + 1]
        if op not in 'RX' and RUNS.search(code):
            bad.append(op)
        if op == 'R' and 'AW_ScriptFromSerial' in code or op == 'X' and re.search(r'AW_Exec(?:Submit|ParseBatch)', code):
            bad.append(op)
    if RUNS.search(parts[0]):
        bad.append('before the requests')
    for op in 'RX':
        if op not in parts[1::2]:
            bad.append('no %s request' % op)
    return bad


def reach_refused(texts):
    """{unit: text} -> what reaches the link where it must not: [(unit, reason)]."""
    bad = []
    for unit, text in sorted(texts.items()):
        if unit in OWN:
            continue
        if NET_UNIT.match(unit) and (NAMES.search(text) or 'AW_SERIAL_DEBUG' in text):
            # but for where a demo starts: that one call, nothing else of the link
            if not (unit == DEMO_UNIT and set(NAMES.findall(text)) == {DEMO_CALL}
                    and len(re.findall(r'\b%s\s*\(' % DEMO_CALL, text)) == 1):
                bad.append((unit, 'a network game unit names the link'))
        if re.search(r'\b%s\s*\(' % DEMO_CALL, text) and unit not in (DEMO_UNIT, 'aw_remote.h'):
            bad.append((unit, 'tells the link a demo starts'))
        if re.search(r'#\s*include\s+"aw_serial_amiga\.h"', text) and unit != 'aw_remote.c':
            bad.append((unit, 'includes the adapter'))
        if re.search(r'#\s*include\s+"aw_serial_(?:wire|poll|meter|files)\.h"', text):
            bad.append((unit, 'includes a header only the adapter includes'))
        if re.search(r'#\s*include\s+"aw_serial_source\.h"', text) and unit != 'aw_script.c':
            bad.append((unit, 'includes the script reader\'s source header'))
        if re.search(r'\bAW_Serial(?:Log|Full)\s*\(', text) and unit not in ('console.c', 'aw_remote.h'):
            bad.append((unit, 'calls the link\'s log'))
        if re.search(r'\bAW_ScriptFromSerial\s*\(', text) and unit not in ('aw_script.c', 'aw_script.h'):
            bad.append((unit, 'calls the serial script entry'))
        if re.search(r'\bserial_(?:open|poll|frame|close|start|stop)\s*\(', text) and unit != 'aw_remote.c':
            bad.append((unit, 'calls the link'))
        if re.search(r'\bAW_SerialStartupDone\s*\(', text) and unit not in ('aw_movie.c', 'aw_remote.h'):
            bad.append((unit, 'ends the link\'s start-up'))
    return bad


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8', errors='replace')


class CompiledInByDefaultMinimalWithout(unittest.TestCase):
    def test_every_line_naming_the_link_is_inside_the_switch(self):
        for unit in TOUCHED:
            with self.subTest(unit=unit):
                text = read('engine/aga/src/' + unit)
                self.assertTrue(NAMES.search(text), 'the link is no longer in %s: update TOUCHED' % unit)
                self.assertEqual(unguarded(text, (SOURCE_INCLUDE,) if unit == 'aw_script.c' else ()), [])
        self.assertEqual([u for u in TOUCHED if u != 'aw_script.c' and SOURCE_INCLUDE in read('engine/aga/src/' + u)],
                         [])

    def test_the_script_reader_is_plain_stdio_by_default(self):
        self.assertEqual(source_refused(read('engine/aga/src/aw_serial_source.h')), [])

    def test_the_stdio_check_refuses_broken_samples(self):
        good = read('engine/aga/src/aw_serial_source.h')
        for old, new in (('#define script_gets fgets', '#define script_gets serial_gets'),
                         ('#define script_close fclose', ''),
                         ('#define script_open(path) fopen(path,"rb")', '#define script_open(path) fopen(path,"r")')):
            bad = good.replace(old, new)
            self.assertNotEqual(bad, good)
            self.assertTrue(source_refused(bad), old)
        self.assertTrue(source_refused(good.replace('#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG', '#if 1', 1)))

    def test_the_guard_check_refuses_broken_samples(self):
        good = '#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG\n    serial_frame();\n#endif\n'
        self.assertEqual(unguarded(good), [])
        self.assertTrue(unguarded('void f(void)\n{\n    serial_frame();\n}\n'))
        self.assertTrue(unguarded('#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG\n#else\n    serial_open();\n#endif\n'))
        self.assertTrue(unguarded('#ifdef AW_SERIAL_DEBUG\n    AW_SerialLog (msg);\n#endif\n'))
        self.assertTrue(unguarded('#include "aw_serial_amiga.h"\n'))

    def test_the_default_defines_the_switch_and_the_minimal_build_does_not(self):
        make = read('engine/aga/Makefile')
        self.assertRegex(make, r'(?m)^EXTRA_DEFINES \?=\s*$')
        self.assertRegex(make, r'(?m)^SERIAL_LINK \?= in$')
        # the one line that defines it, for SERIAL_LINK=in only (the comments name no define)
        self.assertEqual([line for line in make.splitlines() if 'AW_SERIAL_DEBUG' in line],
                         ['ENGINE_DEFINES += $(if $(filter in,$(SERIAL_LINK)),-DAW_SERIAL_DEBUG=1)'])
        import build_aga
        self.assertNotIn('serialdebug', build_aga.ENGINE_EXPERIMENTS)
        for asked in (types.SimpleNamespace(), types.SimpleNamespace(engine_experiment=['serialdebug']),
                      types.SimpleNamespace(serial_link='out'), types.SimpleNamespace(serial_link='in')):
            with self.subTest(asked=asked):
                # the define comes from the Makefile's choice only, never from EXTRA_DEFINES
                self.assertFalse([v for v in build_aga.engine_experiment_variables(asked) if 'AW_SERIAL_DEBUG' in v])
                # pinned on every make, in and out alike: an inherited SERIAL_LINK never decides
                self.assertEqual(build_aga.serial_link_variables(asked),
                                 ['SERIAL_LINK=' + getattr(asked, 'serial_link', 'in')])
        with self.assertRaises(SystemExit):
            build_aga.serial_link(types.SimpleNamespace(serial_link='out', engine_experiment=['serialdebug']))

    def test_no_launcher_configuration_or_boot_file_passes_the_start_option(self):
        found = []
        for top in ('tools', 'config', 'engine', 'src', 'resources', 'build.sh'):
            base = ROOT / top
            files = [base] if base.is_file() else [p for p in base.rglob('*') if p.is_file()] if base.is_dir() else []
            for p in files:
                rel = p.relative_to(ROOT).as_posix()
                if rel in START_OPTION_FILES or '__pycache__' in rel or p.suffix.lower() not in TEXT_SUFFIXES:
                    continue
                if p.stat().st_size > 8 << 20:
                    continue
                try:
                    text = p.read_text(encoding='utf-8')
                except (UnicodeDecodeError, OSError):
                    continue
                if rel == START_LINE:
                    found += ['%s: %s' % (rel, bad) for bad in start_line_refused(text)]
                elif START_OPTION in text or LEVEL in text:
                    found.append(rel)
        self.assertEqual(found, [])

    def test_the_start_line_check_refuses_broken_samples(self):
        good = read(START_LINE)
        self.assertEqual(start_line_refused(good), [])
        name = '= {"AmiWind", NULL};'
        self.assertEqual(good.count(name), 1)
        for bad in (good.replace(name, '= {"AmiWind", "%s", NULL};' % START_OPTION),
                    good.replace(name, '= {"AmiWind", "-heapmb", "20", NULL};'),
                    good.replace(START_LINE_ROW, '{"-other", 0, 0, 0}'),
                    good.replace(START_LINE_ROW, '{"-other", 0, 0, 0}') + 'static char *x = "%s";\n' % START_OPTION,
                    good + '/* %s */\n' % START_OPTION,
                    good + 'void f(void) { Cvar_Set("%s", "1"); }\n' % LEVEL):
            self.assertNotEqual(bad, good)
            self.assertTrue(start_line_refused(bad))

    def test_the_debug_catalogue_names_the_level_in_its_serial_rows_only(self):
        # the catalogue may name the level only as the handler of "dbg serial" (typed by the player, never run at
        # start) and the start option only in that row's help; any other line naming either fails
        named = [line for line in read(DEBUG_CATALOGUE).splitlines() if START_OPTION in line or LEVEL in line]
        self.assertEqual([line.split('|')[:3] for line in named], [['DIAGNOSTICS', 'serial', LEVEL]])


class OpenedOnlyWhenAsked(unittest.TestCase):
    def test_the_level_and_the_play_mode_come_first(self):
        self.assertEqual(open_refused(read('engine/aga/src/aw_serial_amiga.h'), read('engine/aga/src/aw_remote.c'),
                                      read('engine/aga/src/aw_movie.c')), [])

    def test_the_open_check_refuses_broken_samples(self):
        good = read('engine/aga/src/aw_serial_amiga.h')
        remote = read('engine/aga/src/aw_remote.c')
        movie = read('engine/aga/src/aw_movie.c')
        broken = {
            'a start-up file level used': ('return serial_started || COM_CheckParm("-awserial")?level:0;',
                                           'return level;'),
            'a start-up file level kept': ('        Cvar_Set("aw_serial_debug","0");\n', '        ;\n'),
            'kept silently': ('        Con_Printf("Serial debug level %s from a start-up file not used', '        ("'),
            'the level read before start-up': ('    int level=serial_asked();',
                                               '    int level=serial_level.value==1?1:serial_level.value==2?2:'
                                               'serial_level.value==3?3:0;'),
            'start-up ended twice': ('    if(serial_started)return;\n', ''),
            'start-up ended elsewhere': ('static int serial_asked(void)\n{\n',
                                         'static int serial_asked(void)\n{\n    serial_started=1;\n'),
            'no demo latch': ('svs.maxclients>1 || cls.demoplayback ||', 'svs.maxclients>1 ||'),
            'archived': ('{"aw_serial_debug","0"}', '{"aw_serial_debug","0",true}'),
            'on by default': ('{"aw_serial_debug","0"}', '{"aw_serial_debug","2"}'),
            'latch skipped at level 0': ('    if(link_multiplayer() && !serial_told && (level || serial_link)){',
                                         '    if(level && link_multiplayer() && !serial_told){'),
            'no duel check': ('!serial_duel() && ', ''),
            'never a duel': ('    return AW_PitOwnsInput();\n', '    return 0;\n'),
            'no demo check': ('!cls.demoplayback &&', '1 &&'),
            'no latch': ('        serial_networked=1;\n', '        ;\n'),
            'opened before the check': ('    if(!level || !serial_normal()){',
                                        '    serial_open();\n    if(!level || !serial_normal()){'),
            'no multiplayer check': ('return !link_multiplayer() && ', 'return '),
            'log in any mode': ('serial_level.value>0 && aw_remote_log.value>0 && serial_normal())',
                                'serial_level.value>0 && aw_remote_log.value>0)'),
            'closed without the cancel': ('serial_stop("serial permission changed");', 'serial_close();'),
        }
        for why, (old, new) in broken.items():
            with self.subTest(why=why):
                bad = good.replace(old, new, 1)
                self.assertNotEqual(bad, good)
                self.assertTrue(open_refused(bad, remote, movie))
        self.assertTrue(open_refused(good.replace('svs.maxclients>1', 'svs.maxclients>8'), remote, movie))
        self.assertTrue(open_refused(good, remote.replace('Cvar_Set("aw_serial_debug","2")', 'Cvar_Set("x","2")'),
                                     movie))
        # aw_startup ends the start-up first of all, before the test drive's test.cfg; and never elsewhere
        call = '    AW_SerialStartupDone();\n'
        for bad in (movie.replace(call, ''),
                    movie.replace(call, '').replace('    if(AW_TestBootExec())return;\n',
                                                    call + '    if(AW_TestBootExec())return;\n')):
            self.assertNotEqual(bad, movie)
            self.assertTrue(open_refused(good, remote, bad))

    def test_a_demo_closes_it_where_it_starts(self):
        texts = {p.name: p.read_text(encoding='utf-8', errors='replace')
                 for p in SRC.iterdir() if p.suffix in ('.c', '.h')}
        self.assertEqual(demo_refused(read('engine/aga/src/aw_serial_amiga.h'), read('engine/aga/src/cl_demo.c'),
                                      texts), [])

    def test_the_demo_check_refuses_broken_samples(self):
        good = read('engine/aga/src/aw_serial_amiga.h')
        demo = read('engine/aga/src/cl_demo.c')
        texts = {p.name: p.read_text(encoding='utf-8', errors='replace')
                 for p in SRC.iterdir() if p.suffix in ('.c', '.h')}
        latch = '    serial_networked=1;   /* latched first, whatever the level and the remote log say */\n'
        stop = '    if(serial_link || serial_run[0])serial_stop("serial debug stopped: a demo");\n'
        self.assertEqual(good.count(latch), 1)
        self.assertEqual(good.count(stop), 1)
        for why, bad in {
                'not latched': good.replace(latch, ''),
                'latched only at a level': good.replace(latch, '    if(serial_asked())serial_networked=1;\n'),
                'latched only with the remote log on': good.replace(latch,
                                                                    '    if(aw_remote_log.value>0)serial_networked=1;\n'),
                'latched after the close': good.replace(latch, '').replace(stop, stop + latch),
                'closed without the cancel': good.replace(stop, '    if(serial_link)serial_close();\n'),
                'left open': good.replace(stop, ''),
        }.items():
            with self.subTest(why=why):
                self.assertNotEqual(bad, good)
                self.assertTrue(demo_refused(bad, demo, dict(texts, **{'aw_serial_amiga.h': bad})))
        on = '\tcls.demoplayback = true;\n'
        start = demo.index('#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG\n', demo.index('void CL_PlayDemo_f'))
        block = demo[start:demo.index(on)]
        track = '    if (!CL_ReadDemoTrack(cls.demofile, &cls.forcetrack)) {\n'
        self.assertEqual(demo.count(track), 1)
        for why, bad in {
                'no call': demo.replace(block, ''),
                'after playback is set': demo.replace(block, '').replace(on, on + block),
                'after the track header': demo.replace(block, '').replace(track, block + track),
                'outside the switch': demo.replace(block, '\tAW_SerialDemoStarted ();\n'),
                'twice': demo.replace(block, block + block),
                'timedemo on its own': demo.replace('    CL_PlayDemo_f ();\n', '    cls.demoplayback = true;\n', 1),
        }.items():
            with self.subTest(why=why):
                self.assertNotEqual(bad, demo)
                self.assertTrue(demo_refused(good, bad, dict(texts, **{DEMO_UNIT: bad})))
        # playback started anywhere else
        self.assertTrue(demo_refused(good, demo, dict(texts, **{'host.c': texts['host.c'] + '\ncls.demoplayback = true;\n'})))


class ReceivingIsNotRunning(unittest.TestCase):
    def test_only_the_run_request_reaches_the_executor(self):
        self.assertEqual(run_refused(read('engine/aga/src/aw_serial_wire.h')), [])

    def test_the_run_check_refuses_broken_samples(self):
        good = read('engine/aga/src/aw_serial_wire.h')
        bad = good.replace("        case 'P':\n", "        case 'P':\n            AW_ExecSubmit(AW_ExecStage(\"\",\"serial\"));\n")
        self.assertNotEqual(bad, good)
        self.assertEqual(run_refused(bad), ['P'])
        bad = good.replace("        case 'G':\n", "        case 'G':\n            AW_ScriptFromSerial(draft,1,1,value,1);\n")
        self.assertNotEqual(bad, good)
        self.assertEqual(run_refused(bad), ['G'])
        self.assertIn('no R request', run_refused(good.replace("case 'R':", "case 'Y':")))
        self.assertIn('no X request', run_refused(good.replace("case 'X':", "case 'Y':")))


class ApartFromMultiplayer(unittest.TestCase):
    def test_no_other_unit_reaches_the_link(self):
        texts = {p.name: p.read_text(encoding='utf-8', errors='replace')
                 for p in SRC.iterdir() if p.suffix in ('.c', '.h')}
        self.assertEqual(reach_refused(texts), [])
        self.assertIn('net_dgrm.c', texts)

    def test_the_reach_check_refuses_broken_samples(self):
        self.assertEqual(reach_refused({'console.c': 'AW_SerialLog (msg);', 'aw_remote.c': 'serial_open();'}), [])
        self.assertTrue(reach_refused({'net_dgrm.c': '#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG\n#endif\n'}))
        self.assertTrue(reach_refused({'sv_user.c': 'AW_SerialLog (msg);'}))
        self.assertTrue(reach_refused({'host.c': '#include "aw_serial_amiga.h"\n'}))
        self.assertTrue(reach_refused({'aw_remote.c': '#include "aw_serial_wire.h"\n'}))
        self.assertTrue(reach_refused({'aw_exec.c': 'serial_poll();'}))
        self.assertTrue(reach_refused({'aw_exec.c': '#include "aw_serial_source.h"\n'}))
        self.assertTrue(reach_refused({'host.c': '#include "aw_serial_files.h"\n'}))
        self.assertTrue(reach_refused({'aw_exec.c': 'AW_ScriptFromSerial(t,1,1,w,1);'}))
        self.assertTrue(reach_refused({'host.c': 'AW_SerialFull ();'}))
        self.assertEqual(reach_refused({'aw_movie.c': 'AW_SerialStartupDone();'}), [])
        self.assertTrue(reach_refused({'host.c': 'AW_SerialStartupDone();'}))
        # where a demo starts: that one call in cl_demo.c, nothing else of the link there, and nowhere else
        demo = '#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG\n\tAW_SerialDemoStarted ();\n#endif\n'
        self.assertEqual(reach_refused({'cl_demo.c': demo}), [])
        self.assertTrue(reach_refused({'cl_demo.c': demo + demo}))
        self.assertTrue(reach_refused({'cl_demo.c': demo + 'AW_SerialLog (msg);\n'}))
        self.assertTrue(reach_refused({'cl_main.c': demo}))
        self.assertTrue(reach_refused({'host.c': 'AW_SerialDemoStarted ();'}))


if __name__ == '__main__':
    unittest.main()
