# SPDX-License-Identifier: GPL-3.0-only
"""Debug costs nothing by default (DEBUG-ZERO-COST-DEFAULT-73, part 1: the shipped settings; docs/performance/
DEBUG_COST.md).

Every debug and automation switch is off in what a player's game starts with:
- the engine's own default of every setting a PLAYTESTING or DIAGNOSTICS row of the console catalogue
  (config/debug-commands.txt) names, and of the test channels (the remote console, the input and load traces, the
  debug torch), is off ("0" or empty; the remote console's folder, period and log copy are not switches: they are
  read only while it is on); a row whose setting is on by default is a game feature that the row lets one
  switch off, and its own text says so ("default 1", "on in a default build", "on, the default");
- the image's start-up settings (config/game.cfg, config/keymaps.cfg and the lines the image step writes itself,
  tools/build_aga.py startup_config) run no debug command and turn no such switch on.

The checks are functions over the files' text, and each one is also run on deliberately broken samples, which it must
refuse: a check that never refuses decides nothing. The frame time and memory of the shipped default against a build
without the debug code (part 2 of the item) are measured in the game, not here."""
import importlib
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
DEBUG_KINDS = ('PLAYTESTING', 'DIAGNOSTICS')
# the test channels' switches, named in no catalogue row of their own (docs/FS-UAE-DEVELOPMENT.md, the remote console;
# the traces; the debug torch, given only by a preview's game config)
CHANNELS = ('aw_remote', 'aw_input_trace', 'aw_loadtrace', 'aw_debug_torch', 'aw_fpucount', 'aw_rcount')
# the remote console's other settings are not switches: where it reads, how often it looks, and whether its copy of
# the console goes to the folder (read only while aw_remote is on: console.c collects a line only when
# AW_RemoteLogging(), aw_remote above 0)
NOT_SWITCHES = ('aw_remote_dir', 'aw_remote_period', 'aw_remote_log')
# what a row says when its setting is on by default: a game feature the row lets one switch off
ON_SAID = re.compile(r'default 1\b|on in a default build|on, the default|\(default on\b')
OFF = ('0', '', 'off', '0.0')


def engine_defaults(texts):
    """{setting: default} of every cvar_t initializer in TEXTS (the engine's units, by name)."""
    found = {}
    for text in texts:
        for decl in re.finditer(r'cvar_t\s+([^;]*?);', text, flags=re.S):
            for d in re.finditer(r'\{\s*"([A-Za-z0-9_]+)"\s*,\s*"([^"]*)"', decl.group(1)):
                found.setdefault(d.group(1), d.group(2))
    return found


def catalogue_rows(text):
    return [line.split('|') for line in text.splitlines() if line and not line.startswith('#') and line.count('|') >= 3]


def debug_switches(rows, defaults):
    """{setting: row text} of the settings the debug rows name (their engine name is a setting), and the channels."""
    names = {}
    for row in rows:
        if row[0] in DEBUG_KINDS and row[2] in defaults:
            names[row[2]] = '|'.join(row[3:])
    for name in CHANNELS:
        if name in defaults:
            names.setdefault(name, '')
    return names


def defaults_refused(switches, defaults):
    """The switches on by default that do not say so: [(setting, default)]."""
    return [(name, defaults[name]) for name, text in sorted(switches.items())
            if defaults[name].strip().lower() not in OFF and not (text and ON_SAID.search(text))]


def config_refused(name, text, switches, defaults, debug_commands):
    """The lines of start-up file NAME that run a debug command or turn a switch on: [(file, line)]."""
    bad = []
    for raw in text.splitlines():
        words = raw.split('//')[0].split()
        if not words or words[0] in ('bind', 'unbind', 'unbindall', 'exec', 'alias'):
            continue   # a key bound to a command turns nothing on; exec and alias run the files checked here
        word = words[0].lower()
        value = words[1].strip('"').lower() if len(words) > 1 else ''
        if word == 'dbg' or word in debug_commands:
            if words[-1].strip('"').lower() not in ('off', '0'):   # a debug command runs only to switch off
                bad.append((name, raw.strip()))
        elif word in switches and value not in OFF and value != defaults.get(word, '').lower():
            bad.append((name, raw.strip()))
    return bad


class ShippedDefaults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defaults = engine_defaults((f.read_text(encoding='latin-1') for f in sorted(SRC.glob('*.c'))))
        cls.rows = catalogue_rows((ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8'))
        cls.switches = debug_switches(cls.rows, cls.defaults)
        # a debug row's engine name that is a command, not a setting (dbg's own words run through the catalogue)
        cls.commands = {row[2].lower() for row in cls.rows if row[0] in DEBUG_KINDS and row[2] not in cls.defaults}

    def test_the_lists_are_read(self):
        # what the checks stand on: the catalogue's debug rows, the engine's settings, the channels
        self.assertGreater(len(self.rows), 300)
        self.assertGreater(len(self.defaults), 300)
        self.assertGreater(len(self.switches), 8)
        for name in ('aw_remote', 'aw_input_trace', 'aw_debug_torch'):
            self.assertIn(name, self.switches)
        for name in NOT_SWITCHES:
            self.assertIn(name, self.defaults)
            self.assertNotIn(name, self.switches)
        self.assertIn('aw_recorder', self.commands)

    def test_every_debug_switch_is_off_in_the_engine(self):
        self.assertEqual(defaults_refused(self.switches, self.defaults), [])
        self.assertEqual(self.defaults['aw_remote'], '0')
        # the log copy's setting is read only while the channel is on: every console line reaches it behind that test
        console = (SRC / 'console.c').read_text(encoding='latin-1')
        before = re.findall(r'([^\n]*\n[^\n]*)AW_RemoteLog \(msg\)', console)
        self.assertGreaterEqual(len(before), 1)
        for text in before:
            self.assertIn('if (AW_RemoteLogging ())', text)
        self.assertIn('int AW_RemoteLogging(void){return aw_remote.value>0;}',
                      (SRC / 'aw_remote.c').read_text(encoding='latin-1'))

    def test_the_image_starts_with_every_debug_switch_off(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            build_aga = importlib.import_module('build_aga')
        finally:
            sys.path.pop(0)
        files = {
            'config/game.cfg': (ROOT / 'config' / 'game.cfg').read_text(encoding='utf-8'),
            'config/keymaps.cfg': (ROOT / 'config' / 'keymaps.cfg').read_text(encoding='utf-8'),
            # the lines the image step writes itself around the converted default.cfg (its one start map)
            'id1/default.cfg (the image step)': build_aga.startup_config('map seyda\n'),
        }
        bad = []
        for name, text in files.items():
            bad += config_refused(name, text, self.switches, self.defaults, self.commands)
        self.assertEqual(bad, [])
        self.assertIn('aw_debug_torch 0', files['config/game.cfg'])

    def test_the_checks_refuse_the_broken_cases(self):
        defaults = {'aw_x': '1', 'aw_y': '0', 'aw_z': '1', 'aw_remote': '0'}
        rows = catalogue_rows('AWDC1\nPLAYTESTING|x|aw_x|[on/off] a test switch\n'
                              'DIAGNOSTICS|y|aw_y|[on/off] a trace\n'
                              'DIAGNOSTICS|z|aw_z|[on/off] a body rule (on in a default build; off: the old one)\n'
                              'VIDEO|w|aw_w|[0-9] not a debug row\n'
                              'PLAYTESTING|gym|aw_gym_cmd|[on/off] the gym\n')
        switches = debug_switches(rows, defaults)
        self.assertEqual(sorted(switches), ['aw_remote', 'aw_x', 'aw_y', 'aw_z'])
        # on by default without saying so: refused; said in its own text: a game feature
        self.assertEqual(defaults_refused(switches, defaults), [('aw_x', '1')])
        commands = {'aw_gym_cmd'}
        refused = config_refused('cfg', 'aw_remote 1\naw_y 1 // a trace on\ndbg hud on\naw_gym_cmd on\n'
                                        'aw_y 0\naw_z 1\nbind F5 "dbg hud on"\naw_w 7\ndbg hud off\n',
                                 switches, defaults, commands)
        self.assertEqual(refused, [('cfg', 'aw_remote 1'), ('cfg', 'aw_y 1 // a trace on'), ('cfg', 'dbg hud on'),
                                   ('cfg', 'aw_gym_cmd on')])


if __name__ == '__main__':
    unittest.main()
