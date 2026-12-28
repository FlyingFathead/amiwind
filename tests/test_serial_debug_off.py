# SPDX-License-Identifier: GPL-3.0-only
"""The serial debug link (docs/EXPERIMENTAL-SERIAL.md, SERIAL-DEBUG-BRIDGE-77) is off and apart in every default build.

- COMPILED OUT BY DEFAULT: in the engine units the link touches (aw_remote.c, aw_remote.h, console.c, aw_script.c,
  aw_script.h) every line that names it lies inside `#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG`, but for
  aw_script.c's include of aw_serial_source.h, whose other branch is the plain stdio calls the script reader used
  before; the engine Makefile defines nothing for it; the builder adds the define only for `--engine-experiment
  serialdebug`; no launcher, configuration or boot file passes its start option or sets its level. (A default
  engine's measured cost: docs/performance/DEBUG_COST.md.)
- OPENED ONLY WHEN ASKED: compiled in, nothing is allocated and no device opened until the level aw_serial_debug
  (default 0, not saved in config.cfg; -awserial sets 2) is 1 to 3 in normal single-player play: serial_open is called
  only from the frame hook, after the level and the play mode are checked.
- RECEIVING IS NOT RUNNING: in the wire, the batch parser and the executor are reached only from the R request (an
  awbatch) and the X request (a whole script, through the script reader's preflight); U, B, P and G stage and read
  back (the native fixtures show it: tests/test_aw_serial.py, tests/test_aw_serial_stream.py).
- APART FROM MULTIPLAYER AND THE OTHER BLOCKED MODES: no network, server or client unit names the link; only
  aw_remote.c includes the adapter and only console.c calls its log; an arena fight, a dedicated server, a demo and
  the remote console close it until it is armed again (aw_serial_debug 0, then a level); a server with more than one
  slot or a connection over a network driver closes it for the rest of the run, latched in the frame hook before the
  command buffer runs, so a server's stuffed commands cannot arm it again.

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
TOUCHED = ('aw_remote.c', 'aw_remote.h', 'console.c', 'aw_script.c', 'aw_script.h')
OWN = ('aw_serial_amiga.h', 'aw_serial_wire.h', 'aw_serial_poll.h', 'aw_serial_meter.h', 'aw_serial_files.h',
       'aw_serial_source.h')
# the one line outside the switch: the script reader's include of its source header (its #else is plain stdio)
SOURCE_INCLUDE = '#include "aw_serial_source.h"'
# the units of the network game: the drivers, the server, the client, the host's commands, QuakeC
NET_UNIT = re.compile(r'(?:net_\w+|sv_\w+|cl_\w+|host_cmd|pr_\w+)\.[ch]$')
START_OPTION = '-awserial'
LEVEL = 'aw_serial_debug'
# the files that may name the start option or the level: the link itself, its docs, its tools and their tests, and
# the builder's help
START_OPTION_FILES = {'engine/aga/src/aw_serial_amiga.h', 'engine/aga/src/aw_remote.c', 'docs/EXPERIMENTAL-SERIAL.md',
                      'docs/EXPERIMENTAL_FLAGS.md', 'docs/performance/DEBUG_COST.md', 'tools/build_aga.py',
                      'tools/build_parser.py', 'tools/aw_serial.py', 'tools/aw_serial_run.py',
                      'tests/test_serial_debug_off.py'}
# what the off branch of aw_serial_source.h must be: the stdio calls the script reader made before the link
STDIO = {'script_open(path)': 'fopen(path,"rb")', 'script_missing(f,path)': '(!(f))', 'script_gets': 'fgets',
         'script_seek': 'fseek', 'script_tell': 'ftell', 'script_eof': 'feof', 'script_error': 'ferror',
         'script_close': 'fclose'}
# what the play-mode check must refuse (aw_serial_amiga.h serial_normal)
NORMAL = ('!link_multiplayer()', '!AW_ArenaActive()', 'cls.state!=ca_dedicated', '!cls.demoplayback',
          'svs.maxclients==1', '(cls.state!=ca_connected || sv.active)', 'aw_remote.value<=0')
# the files a start option could be written in: scripts, sources, settings, launcher and emulator configurations
TEXT_SUFFIXES = {'', '.py', '.c', '.h', '.s', '.asm', '.i', '.cfg', '.json', '.txt', '.sh', '.ini', '.uae', '.conf',
                 '.fs-uae', '.template', '.in', '.mk'}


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


def open_refused(adapter, remote):
    """What is wrong with how ADAPTER's text (aw_serial_amiga.h) opens the link, REMOTE's (aw_remote.c) arms it:
    [reason]. The level is a cvar of default 0 that config.cfg does not keep; -awserial sets 2; serial_open is called
    only from the frame hook, after the level and the play mode are checked; the multiplayer latch is evaluated first
    in every frame, whatever the level; the play mode refuses every blocked mode."""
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
    steps = [frame.find(x) for x in ('if(!level || !serial_normal()){', 'serial_stop("serial debug stopped");',
                                     'return;', 'serial_open();', 'serial_poll();')]
    if not frame or min(steps) < 0 or steps != sorted(steps):
        bad.append('serial_frame: no level or a blocked mode closes it and returns before it is opened or read')
    if re.search(r'\bserial_close\s*\(', frame):
        bad.append('serial_frame: every close goes through serial_stop, which cancels the run the link started')
    normal = function_body(adapter, 'serial_normal')
    missing = [x for x in NORMAL if x not in normal]
    if missing:
        bad.append('serial_normal: refuses ' + ', '.join(missing))
    mp = function_body(adapter, 'link_multiplayer')
    if ('svs.maxclients>1' not in mp or 'cls.netcon->driver!=0' not in mp or 'serial_networked=1;' not in mp
            or not mp.strip().endswith('return serial_networked;')):
        bad.append('link_multiplayer: a server with more than one slot, or a connection over a network driver, '
                   'latched for the rest of the run')
    for name in ('AW_SerialLog', 'AW_SerialFull'):
        if 'serial_normal()' not in function_body(adapter, name):
            bad.append(name + ': only in normal play')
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
            bad.append((unit, 'a network game unit names the link'))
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
    return bad


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8', errors='replace')


class CompiledOutByDefault(unittest.TestCase):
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

    def test_nothing_defines_the_switch_by_default(self):
        make = read('engine/aga/Makefile')
        self.assertRegex(make, r'(?m)^EXTRA_DEFINES \?=\s*$')
        self.assertNotIn('AW_SERIAL_DEBUG', make)
        import build_aga
        self.assertEqual(build_aga.ENGINE_EXPERIMENTS['serialdebug'], '-DAW_SERIAL_DEBUG=1')
        default = build_aga.engine_experiment_variables(types.SimpleNamespace())
        self.assertFalse([v for v in default if 'AW_SERIAL_DEBUG' in v], default)
        asked = build_aga.engine_experiment_variables(types.SimpleNamespace(engine_experiment=['serialdebug']))
        self.assertTrue([v for v in asked if '-DAW_SERIAL_DEBUG=1' in v], asked)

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
                if START_OPTION in text or LEVEL in text:
                    found.append(rel)
        self.assertEqual(found, [])


class OpenedOnlyWhenAsked(unittest.TestCase):
    def test_the_level_and_the_play_mode_come_first(self):
        self.assertEqual(open_refused(read('engine/aga/src/aw_serial_amiga.h'), read('engine/aga/src/aw_remote.c')), [])

    def test_the_open_check_refuses_broken_samples(self):
        good = read('engine/aga/src/aw_serial_amiga.h')
        remote = read('engine/aga/src/aw_remote.c')
        broken = {
            'archived': ('{"aw_serial_debug","0"}', '{"aw_serial_debug","0",true}'),
            'on by default': ('{"aw_serial_debug","0"}', '{"aw_serial_debug","2"}'),
            'latch skipped at level 0': ('    if(link_multiplayer() && !serial_told && (level || serial_link)){',
                                         '    if(level && link_multiplayer() && !serial_told){'),
            'no arena check': ('!AW_ArenaActive() && ', ''),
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
                self.assertTrue(open_refused(bad, remote))
        self.assertTrue(open_refused(good.replace('svs.maxclients>1', 'svs.maxclients>8'), remote))
        self.assertTrue(open_refused(good, remote.replace('Cvar_Set("aw_serial_debug","2")', 'Cvar_Set("x","2")')))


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


if __name__ == '__main__':
    unittest.main()
