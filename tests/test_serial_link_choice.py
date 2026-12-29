# SPDX-License-Identifier: GPL-3.0-only
"""The serial debug link's build choice (SERIAL-LINK-IN-DEFAULT-BUILD-77; engine/aga/Makefile SERIAL_LINK, the builder's
--serial-link, docs/EXPERIMENTAL-SERIAL.md).

The default compiles the link in (-DAW_SERIAL_DEBUG=1 on every compile); SERIAL_LINK=out is the minimal engine without
it, every other command the same; any other value is refused. A change of choice rebuilds every object and the link of
that object folder, the same choice rebuilds nothing: GNU make, run for real with a stand-in compiler that writes its
own command line into the file it was asked to write (and, linking, the objects it was given after it), in a copy of
the Makefile beside the engine sources. (The builder itself always runs make -B and its engine stage is never reused,
tools/build_cache.py NON_REUSABLE.) Direct make takes the choice from its command line or the environment; the
builder passes its own on every make it runs, so a SERIAL_LINK the environment holds never changes what it builds or
what its receipt and static memory verdict say: the builder's make command lines, taken from a builder run under the
opposite inherited value, run for real on objects built with that value.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'engine' / 'aga'
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
DEFINE = '-DAW_SERIAL_DEBUG=1'
# the stand-in compiler: writes its command line to its -o file and names that file in the log; a link (no -c) appends
# the objects it was given, so the executable shows what was compiled into it
FAKE_CC = '''#!/bin/sh
out=""; prev=""; compile=0
for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; [ "$a" = "-c" ] && compile=1; prev="$a"; done
printf '%s\\n' "$*" > "$out"
if [ "$compile" = 0 ]; then for a in "$@"; do case "$a" in *.o) cat "$a" >> "$out";; esac; done; fi
printf '%s\\n' "$out" >> "$AGA_FAKE_CC_LOG"
'''


def inherited_environment(value):
    """os.environ with SERIAL_LINK=VALUE, or without SERIAL_LINK for None (a dict to patch it with)."""
    env = {k: v for k, v in os.environ.items() if k != 'SERIAL_LINK'}
    if value is not None:
        env['SERIAL_LINK'] = value
    return env


def builder_run(asked, inherited):
    """tools/build_aga.py engine with the arguments ASKED, every outside step stood in for (as in
    tests/test_engine_experiment.py), SERIAL_LINK=INHERITED in its environment (None: not there): (every make command it
    ran, the SERIAL_LINK each make's environment held, the receipt, the static memory verdict of the 68040 engine)."""
    import build_aga
    calls = []

    def fake_run(command, cwd=None, env=None, capture=False):
        command = [str(c) for c in command]
        calls.append((command, dict(env or {})))
        tree = Path(cwd) if cwd else None
        if command[0] == 'make':
            (tree / 'build').mkdir(exist_ok=True)
            (tree / ('build/awbench' if 'bench' in command else 'build/AmiQuakeGCC')).write_bytes(b'stand-in')
        elif '-o' in command:
            Path(command[command.index('-o') + 1]).write_bytes(b'hunk')
        return ''
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, inherited_environment(inherited), clear=True):
        out = Path(tmp) / 'engine'
        argv = ['build_aga.py', 'engine', '--out', str(out), '--sdk', tmp, '--jobs', '1', *asked]
        with patch('sys.argv', argv), patch.object(build_aga, 'run', side_effect=fake_run), \
                patch.object(build_aga, 'check_binary'), \
                patch.object(build_aga, 'check_engine_fpu', return_value=None) as fpu, \
                patch.object(build_aga, 'executable_path', side_effect=lambda p: p), \
                patch.object(build_aga, 'write_world_coverage'), patch('builtins.print'):
            build_aga.main()
        record = json.loads((out / 'engine-build.json').read_text(encoding='utf-8'))
        judged = fpu.call_args_list[0].kwargs.get('static_memory_judged')
    makes = [(command, env) for command, env in calls if command[0] == 'make']
    return [c for c, _ in makes], [e.get('SERIAL_LINK') for _, e in makes], record, judged


def make_commands(*variables, target='fpu'):
    """make -n -B TARGET in engine/aga: the commands, whitespace-normalised (tests/test_engine_profile.py)."""
    result = subprocess.run(['make', '-n', '-B', target, 'PYTHON=python3', *variables], cwd=ENGINE,
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise AssertionError(result.stdout[-2000:] + result.stderr[-2000:])
    return [' '.join(line.split()) for line in result.stdout.splitlines() if line.strip()]


def compiles(commands):
    return [line for line in commands if ' -c -o obj' in line]


@unittest.skipUnless(shutil.which('make') and shutil.which('sh'), 'GNU make not installed')
class SerialLinkMakeCommands(unittest.TestCase):
    def test_the_default_compiles_the_link_in_and_out_leaves_only_the_define_out(self):
        default, spelled, minimal = make_commands(), make_commands('SERIAL_LINK=in'), make_commands('SERIAL_LINK=out')
        self.assertEqual(default, spelled)
        self.assertTrue(compiles(default))
        for line in compiles(default):
            self.assertEqual(line.count(DEFINE), 1, line)
        self.assertFalse([line for line in minimal if 'AW_SERIAL_DEBUG' in line])
        # every other command is the same: the compiles less the define, and the choice file written for out
        self.assertEqual(len(default), len(minimal))
        for line, other in zip(default, minimal):
            if 'serial-link.choice' in line:
                self.assertEqual(line.replace('"in"', '"out"'), other)
            else:
                self.assertEqual(' '.join(line.replace(DEFINE, '').split()), other)
        # the link step is unchanged (a define only reaches the compiles)
        link = [line for line in default if ' -o build/AmiQuakeGCC ' in line]
        self.assertEqual(len(link), 1)
        self.assertIn(link[0], minimal)

    def test_the_68020_engine_follows_the_choice(self):
        default = compiles(make_commands(target='nofpu'))
        minimal = compiles(make_commands('SERIAL_LINK=out', target='nofpu'))
        self.assertTrue(default)
        self.assertTrue(all(DEFINE in line and ' -c -o obj-nofpu/' in line for line in default))
        self.assertFalse([line for line in minimal if 'AW_SERIAL_DEBUG' in line])

    def test_any_other_value_is_refused(self):
        for value in ('bad', '', 'in out', 'IN', 'off'):
            with self.subTest(value=value):
                result = subprocess.run(['make', '-n', '-B', 'fpu', 'PYTHON=python3', 'SERIAL_LINK=' + value],
                                        cwd=ENGINE, capture_output=True, text=True, timeout=120)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SERIAL_LINK must be in or out, not '%s'" % value, result.stderr)


@unittest.skipUnless(shutil.which('make') and shutil.which('sh'), 'GNU make not installed')
class SerialLinkChoiceRebuilds(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.tree = self.base / 'aga'
        self.tree.mkdir()
        shutil.copyfile(ENGINE / 'Makefile', self.tree / 'Makefile')
        for entry in ENGINE.iterdir():
            if entry.name not in ('Makefile', 'obj', 'obj-nofpu', 'build'):
                (self.tree / entry.name).symlink_to(entry)
        self.cc = self.base / 'cc.sh'
        self.cc.write_text(FAKE_CC, encoding='utf-8', newline='\n')
        self.log = self.base / 'cc.log'

    def make(self, *variables, inherited=None):
        """make fpu for real (the stand-in compiler), SERIAL_LINK=INHERITED in its environment (None: not there): the
        files written, by name."""
        self.log.write_text('', encoding='utf-8')
        result = subprocess.run(['make', '-j4', 'fpu', 'PYTHON=' + sys.executable, 'CC=sh ' + str(self.cc),
                                 'VERSION_FILE=' + str(ROOT / 'VERSION'),
                                 'VERSION_GENERATOR=' + str(ROOT / 'tools' / 'project_version.py'), *variables],
                                cwd=self.tree, env=dict(inherited_environment(inherited), AGA_FAKE_CC_LOG=str(self.log)),
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
        return sorted(line for line in self.log.read_text(encoding='utf-8').splitlines() if line)

    def objects(self):
        return sorted(path for path in (self.tree / 'obj').rglob('*.o'))

    def built_with(self, link):
        """The objects, the choice file and the executable all say LINK."""
        objects = self.objects()
        self.assertTrue(objects)
        with_define = [path for path in objects if DEFINE in path.read_text(encoding='utf-8')]
        self.assertEqual(len(with_define), len(objects) if link == 'in' else 0)
        self.assertFalse([path for path in objects if link == 'out' and 'AW_SERIAL_DEBUG' in path.read_text(encoding='utf-8')])
        self.assertEqual((self.tree / 'obj' / 'serial-link.choice').read_text(encoding='utf-8'), link + '\n')
        executable = (self.tree / 'build' / 'AmiQuakeGCC').read_text(encoding='utf-8')
        self.assertEqual(executable.count(DEFINE), len(objects) if link == 'in' else 0)
        self.assertEqual(executable.count(' -c -o obj/'), len(objects))

    def test_a_change_of_choice_rebuilds_every_object_and_the_same_choice_nothing(self):
        first = self.make()
        objects = self.objects()
        self.assertTrue(objects)
        self.assertEqual(len(first), len(objects) + 1)  # every object and the link
        self.assertIn('build/AmiQuakeGCC', first)
        self.assertTrue(all(DEFINE in path.read_text(encoding='utf-8') for path in objects))
        self.assertEqual((self.tree / 'obj' / 'serial-link.choice').read_text(encoding='utf-8'), 'in\n')
        # the same choice, given or not: nothing is compiled or linked again
        self.assertEqual(self.make(), [])
        self.assertEqual(self.make('SERIAL_LINK=in'), [])
        # the minimal engine: every object and the link again, none with the link
        minimal = self.make('SERIAL_LINK=out')
        self.assertEqual(minimal, first)
        self.assertFalse([path for path in self.objects() if 'AW_SERIAL_DEBUG' in path.read_text(encoding='utf-8')])
        self.assertEqual((self.tree / 'obj' / 'serial-link.choice').read_text(encoding='utf-8'), 'out\n')
        self.assertEqual(self.make('SERIAL_LINK=out'), [])
        # and back: everything once more, with the link
        self.assertEqual(self.make(), first)
        self.assertTrue(all(DEFINE in path.read_text(encoding='utf-8') for path in self.objects()))

    def test_direct_make_takes_the_choice_from_the_environment_too(self):
        first = self.make(inherited='out')
        self.built_with('out')
        self.assertEqual(self.make('SERIAL_LINK=out'), [])
        self.assertEqual(self.make(inherited='in'), first)
        self.built_with('in')
        # a value on the command line wins over the environment's
        self.assertEqual(self.make('SERIAL_LINK=out', inherited='in'), first)
        self.built_with('out')

    def test_the_builder_pins_its_choice_over_an_inherited_value(self):
        for asked, inherited in ((['--serial-link', 'in'], 'out'), ([], 'out'), (['--serial-link', 'out'], 'in'),
                                 ([], 'in'), ([], None), (['--serial-link', 'out'], None)):
            link = 'out' if asked[-1:] == ['out'] else 'in'
            with self.subTest(asked=asked, inherited=inherited):
                commands, environments, record, judged = builder_run(asked, inherited)
                # the environment of every make held the inherited value: the builder copies it, unchanged
                self.assertTrue(commands)
                self.assertEqual(environments, [inherited] * len(commands))
                # every make the builder runs (the engines, the 68060 one and the benchmark) carries its own choice
                self.assertTrue([c for c in commands if 'bench' in c] and [c for c in commands if 'fpu' in c])
                for command in commands:
                    self.assertEqual([p for p in command if p.startswith('SERIAL_LINK=')], ['SERIAL_LINK=' + link])
                self.assertEqual(record['serial_link'], link)
                self.assertEqual(judged, link == 'in')   # the static memory baseline judges the link compiled in
                # for real: objects built with the inherited value (direct make), then the builder's choice from its
                # command line, the environment still holding the inherited value
                before = inherited or 'in'
                self.make(inherited=inherited)
                self.built_with(before)
                engine = next(c for c in commands if 'fpu' in c)   # the 68040 engine's make, the first
                pinned = [p for p in engine if p.startswith('SERIAL_LINK=')]
                written = self.make(*pinned, inherited=inherited)
                self.assertEqual(bool(written), before != link)
                if written:
                    self.assertEqual(len(written), len(self.objects()) + 1)   # every object and the link
                self.built_with(link)


if __name__ == '__main__':
    unittest.main()
