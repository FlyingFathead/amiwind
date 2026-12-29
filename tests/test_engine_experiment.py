# SPDX-License-Identifier: GPL-3.0-only
"""--engine-experiment NAME (docs/EXPERIMENTAL_FLAGS.md): an experimental engine compile switch reaches the engine
stage and the make command only when asked, and is recorded in engine-build.json; a default build's engine command,
make command and receipt are unchanged. widecoord = AW_EXP_WIDECOORD (CHIM-FRAME-COORD-RANGE-33), the spike's switch:
wide coordinates are the default since v0.0.36 (tools/build.py --coord-range, tests/test_coord_range.py).
serialdebug changes nothing since the serial debug link is compiled in by default (SERIAL-LINK-IN-DEFAULT-BUILD-77):
--serial-link out is the minimal engine without it (make SERIAL_LINK=out), recorded as serial_link; the builder passes
its choice (SERIAL_LINK=in or out) on every make it runs, whatever SERIAL_LINK its environment holds."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


class EngineExperimentTests(unittest.TestCase):
    def test_only_an_asked_switch_changes_the_engine_stage(self):
        import build
        tools = {name: '/tools/' + name for name in ('qbsp', 'vis', 'light', 'qcc', 'ffmpeg', 'xdftool', 'rdbtool')}
        for extra in ([], ['--engine-experiment', 'widecoord'], ['--engine-experiment', 'serialdebug'],
                      ['--serial-link', 'out'], ['--serial-link', 'in']):
            args = build.parser().parse_args(['--hands', 'sprites', *extra])
            args.data_files, args.sdk, args.upstream_archive = Path('/d'), Path('/sdk'), Path('/u.tar.gz')
            engine = [str(part) for part in dict(build.commands(args, tools, Path('/private/run')))['engine']]
            dry = [str(part) for part in dict(build.dry_run_commands(args, Path('/private/run')))['engine']]
            if extra[:1] == ['--engine-experiment']:
                self.assertEqual(engine[engine.index('--engine-experiment') + 1], extra[1])
            else:
                self.assertNotIn('--engine-experiment', engine)
            if extra == ['--serial-link', 'out']:
                # the minimal engine: asked on the engine stage of a build and of a dry run
                for command in (engine, dry):
                    self.assertEqual(command[command.index('--serial-link') + 1], 'out')
                self.assertEqual(build.resolve_serial_link(args), {'link': 'out', 'selected_by': '--serial-link'})
            else:
                # the default (the link compiled in) adds nothing: the engine command line is unchanged
                self.assertNotIn('--serial-link', engine)
                self.assertNotIn('--serial-link', dry)
                self.assertEqual(build.resolve_serial_link(args), {'link': 'in', 'selected_by': 'shipped default'})
        with self.assertRaises(SystemExit), patch('sys.stderr'):
            build.parser().parse_args(['--engine-experiment', 'everything'])
        with self.assertRaises(SystemExit), patch('sys.stderr'):
            build.parser().parse_args(['--serial-link', 'off'])
        args = build.parser().parse_args(['--serial-link', 'out', '--engine-experiment', 'serialdebug'])
        with self.assertRaises(ValueError):
            build.resolve_serial_link(args)

    def test_the_make_command_and_receipt(self):
        import build_aga
        self.assertEqual(build_aga.ENGINE_EXPERIMENTS, {'widecoord': '-DAW_EXP_WIDECOORD'})
        self.assertEqual(sorted(build_aga.RETIRED_EXPERIMENTS), ['serialdebug'])
        calls, environments = [], []

        def fake_run(command, cwd=None, env=None, capture=False):
            command = [str(c) for c in command]
            calls.append(command)
            if command[0] == 'make':
                environments.append((env or {}).get('SERIAL_LINK'))
            tree = Path(cwd) if cwd else None
            if command[0] == 'make' and 'bench' in command:
                (tree / 'build').mkdir(exist_ok=True)
                (tree / 'build/awbench').write_bytes(b'bench')
            elif command[0] == 'make':
                (tree / 'build').mkdir(exist_ok=True)
                (tree / 'build/AmiQuakeGCC').write_bytes(b'engine')
            elif '-o' in command:
                Path(command[command.index('-o') + 1]).write_bytes(b'hunk')
            return ''
        runs = [(asked, None) for asked in ([], ['--engine-experiment', 'widecoord'], ['--engine-experiment', 'serialdebug'],
                                            ['--serial-link', 'out'], ['--serial-link', 'in'],
                                            ['--serial-link', 'out', '--check-profiles'])]
        # a SERIAL_LINK the environment holds, the opposite of the choice: the choice still decides
        runs += [([], 'out'), (['--serial-link', 'in'], 'out'), (['--serial-link', 'out'], 'in'),
                 (['--serial-link', 'out', '--check-profiles'], 'in')]
        for asked, inherited in runs:
            calls.clear()
            environments.clear()
            env = {k: v for k, v in os.environ.items() if k != 'SERIAL_LINK'}
            env.update({'SERIAL_LINK': inherited} if inherited else {})
            with self.subTest(asked=asked, inherited=inherited), tempfile.TemporaryDirectory() as tmp, \
                    patch.dict(os.environ, env, clear=True):
                out = Path(tmp) / 'engine'
                argv = ['build_aga.py', 'engine', '--out', str(out), '--sdk', tmp, '--jobs', '1', *asked]
                printed = []
                with patch('sys.argv', argv), patch.object(build_aga, 'run', side_effect=fake_run), \
                        patch.object(build_aga, 'check_binary'), \
                        patch.object(build_aga, 'check_engine_fpu', return_value=None) as fpu, \
                        patch.object(build_aga, 'executable_path', side_effect=lambda p: p), \
                        patch.object(build_aga, 'write_world_coverage'), \
                        patch('builtins.print', side_effect=lambda *a, **k: printed.append(' '.join(map(str, a)))):
                    build_aga.main()
                engines = [command for command in calls if command[0] == 'make' and 'fpu' in command]
                # the 68040 engine and the 68060 engine (and with --check-profiles every other profile and c-explicit)
                self.assertGreaterEqual(len(engines), 2)
                make = engines[0]
                record = json.loads((out / 'engine-build.json').read_text())
                out_link = asked[:2] == ['--serial-link', 'out']
                self.assertEqual(record['serial_link'], 'out' if out_link else 'in')
                # every make (the engines and the benchmark) carries the choice, the default's included
                makes = [command for command in calls if command[0] == 'make']
                self.assertTrue([command for command in makes if 'bench' in command])
                for command in makes:
                    self.assertEqual([part for part in command if part.startswith('SERIAL_LINK=')],
                                     ['SERIAL_LINK=out' if out_link else 'SERIAL_LINK=in'])
                self.assertEqual(environments, [inherited] * len(makes))   # the environment did hold it
                # the static memory baseline judges the default engine only (the link compiled in)
                judged = [call.kwargs.get('static_memory_judged') for call in fpu.call_args_list]
                self.assertEqual(judged[0], not out_link and asked != ['--engine-experiment', 'widecoord'])
                self.assertTrue(any(line.startswith('Serial debug link: ' + ('left out' if out_link else 'compiled in'))
                                    for line in printed), printed)
                if asked == ['--engine-experiment', 'widecoord']:
                    self.assertIn('EXTRA_DEFINES=' + build_aga.ENGINE_EXPERIMENTS['widecoord'], make)
                    self.assertEqual(record['engine_experiments'], ['widecoord'])
                else:
                    # wide coordinates are the engine source's default: no define (tests/test_coord_range.py); the
                    # retired serialdebug adds nothing and says so
                    self.assertFalse([part for part in make if part.startswith('EXTRA_DEFINES=')])
                    self.assertNotIn('engine_experiments', record)
                if asked == ['--engine-experiment', 'serialdebug']:
                    self.assertTrue(any('serialdebug' in line and 'changes nothing' in line for line in printed))
        calls.clear()
        with tempfile.TemporaryDirectory() as tmp:
            argv = ['build_aga.py', 'engine', '--out', str(Path(tmp) / 'engine'), '--sdk', tmp, '--jobs', '1',
                    '--serial-link', 'out', '--engine-experiment', 'serialdebug']
            with patch('sys.argv', argv), patch.object(build_aga, 'run', side_effect=fake_run), patch('sys.stdout'), \
                    self.assertRaises(SystemExit):
                build_aga.main()
        self.assertFalse([command for command in calls if command[0] == 'make'])

    def test_the_makefile_takes_the_switches_for_both_cpu_targets(self):
        text = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn('EXTRA_DEFINES ?=', text)
        self.assertEqual(text.count('-DUSE_FAST_RECIPROCAL=1 $(EXTRA_DEFINES)'), 2)
        # the serial debug link's choice reaches every compile through ENGINE_DEFINES (CFLAGS and d_sprite.c's rule)
        self.assertIn('SERIAL_LINK ?= in', text)
        self.assertIn('ENGINE_DEFINES += $(if $(filter in,$(SERIAL_LINK)),-DAW_SERIAL_DEBUG=1)', text)


if __name__ == '__main__':
    unittest.main()
