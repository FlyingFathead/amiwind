"""Disk-only command metadata must survive normal image staging."""
from pathlib import Path
import json
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import build_aga

# DBG-CATALOGUE-HEADROOM-77: the room config/debug-commands.txt keeps below the engine's cap. The engine refuses a
# command list over AW_DEBUG_CATALOGUE_BYTES (aw_helpwin.h; aw_console.c catalogue_open) and the image step
# (build_aga.py stage_debug_catalogues) stops at the same number, so a merge that crossed it was found only by a gate
# that built the image (v0.0.77-dev2int, gate 18294: 98,304 bytes). HEADROOM is 8 KiB: more than twice the largest
# growth of the list in one dev round on record (3,917 bytes, v0.0.73-dev3 to dev4), so when this test fails the
# merge that tripped it still builds, two more rounds of that size still fit, and the cap is raised (with its cost:
# the pager and the help window hold it while open) or the longest rows are shortened in the next round. 8 KiB is
# also 21 rows of the longest kind (382 bytes and a line end) or about 35 rows of today's mean length.
HEADROOM = 8192
HELPWIN = build_aga.ROOT/'engine'/'aga'/'src'/'aw_helpwin.h'
CATALOGUE = build_aga.ROOT/'config'/'debug-commands.txt'


def engine_cap():
    """AW_DEBUG_CATALOGUE_BYTES as the engine is compiled with it."""
    found = re.search(r'^#define\s+AW_DEBUG_CATALOGUE_BYTES\s+(\d+)L?\b', HELPWIN.read_text(encoding='latin-1'), re.M)
    if not found:
        raise AssertionError('engine/aga/src/aw_helpwin.h has no AW_DEBUG_CATALOGUE_BYTES')
    return int(found.group(1))


def headroom_problem(size, cap, headroom=HEADROOM):
    """None while a command list of SIZE bytes keeps HEADROOM below CAP; else what to do, in one line."""
    if size <= cap - headroom:
        return None
    return ('config/debug-commands.txt is %d bytes: %d left below the engine cap of %d, under the %d kept as '
            'headroom (DBG-CATALOGUE-HEADROOM-77). Raise the cap in both places together (engine/aga/src/aw_helpwin.h '
            'AW_DEBUG_CATALOGUE_BYTES and tools/build_aga.py stage_debug_catalogues; the pager and the help window '
            'hold the list while open) or shorten the longest rows (tools/console_commands_doc.py)'
            % (size, cap - size, cap, headroom))


class DebugCatalogueHeadroomTests(unittest.TestCase):
    def test_the_command_list_keeps_its_headroom_below_the_engine_cap(self):
        problem = headroom_problem(CATALOGUE.stat().st_size, engine_cap())
        self.assertIsNone(problem, problem)

    def test_the_headroom_line_fires_one_byte_past_it(self):
        cap = engine_cap()
        self.assertIsNone(headroom_problem(cap - HEADROOM, cap))
        self.assertIn('headroom', headroom_problem(cap - HEADROOM + 1, cap))
        self.assertIn('headroom', headroom_problem(cap, cap))
        # the case it is for: v0.0.75-dev13's list (90,306 bytes) under the cap of then (98,304) is caught, eight
        # dev rounds before the list crossed that cap
        self.assertIn('90306 bytes', headroom_problem(90306, 98304))
        self.assertIsNone(headroom_problem(90112, 98304))

    def test_the_image_step_stops_at_the_engine_cap_and_not_before(self):
        cap = engine_cap()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'config').mkdir()
            for name in ('debug-commands.txt', 'shroompicker.txt', 'camera-marks.txt', 'teleport-names.txt',
                         'mwconsole-help.txt', 'mwconsole-functions.txt', 'gym-kits.txt', 'amiwind-credits.txt', 'hors-super.aws',
                         'arena-duel.awb'):
                shutil.copyfile(build_aga.ROOT/'config'/name, root/'config'/name)
            raw = CATALOGUE.read_bytes()
            filler = b'#' + b'.' * 254 + b'\n'
            pad = raw + filler * ((cap - len(raw)) // len(filler))
            pad += b'#' * (cap - len(pad) - 1) + b'\n'
            self.assertEqual(len(pad), cap)
            with patch.object(build_aga, 'ROOT', root):
                (root/'config'/'debug-commands.txt').write_bytes(pad)
                target = root/'at'
                target.mkdir()
                self.assertEqual(build_aga.stage_debug_catalogues(target)['debug-commands.txt']['bytes'], cap)
                (root/'config'/'debug-commands.txt').write_bytes(pad + b'\n')   # cap + 1
                target = root/'over'
                target.mkdir()
                with self.assertRaisesRegex(ValueError, 'size: debug-commands.txt'):
                    build_aga.stage_debug_catalogues(target)
                self.assertEqual(list(target.iterdir()), [])


class DebugCataloguePackageTests(unittest.TestCase):
    def test_both_runtime_catalogues_are_copied_byte_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            receipt = build_aga.stage_debug_catalogues(target, debug_luma=True)
            self.assertEqual(set(receipt), {'debug-commands.txt', 'shroompicker.txt', 'camera-marks.txt',
                                            'teleport-names.txt', 'mwconsole-help.txt', 'mwconsole-functions.txt',
                                            'gym-kits.txt', 'amiwind-credits.txt', 'hors-super.aws', 'arena-duel.awb'})
            for name, record in receipt.items():
                self.assertEqual((target/name).read_bytes(),
                                 (build_aga.ROOT/'config'/name).read_bytes())
                self.assertEqual(record['bytes'], (target/name).stat().st_size)
                self.assertEqual(record['sha256'], build_aga.digest(target/name))

    def test_disabled_keeps_explanatory_routes_but_omits_startup_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            build_aga.stage_debug_catalogues(target)
            build_aga.stage_game_config(target)
            self.assertIn(b'|aw_interiorluma_set|', (target/'debug-commands.txt').read_bytes())
            commands = (target/'default-game.cfg').read_text().splitlines()
            self.assertFalse(any(line.startswith('aw_interiorluma ') for line in commands))
            self.assertFalse(any(line.startswith('aw_exteriorluma ') for line in commands))
            self.assertIn('aw_torch_strength 0.7', commands)
            build_aga.stage_game_config(target, debug_luma=True)
            self.assertEqual((target/'default-game.cfg').read_bytes(), (build_aga.ROOT/'config/game.cfg').read_bytes())
            # 1.0 since v0.0.51: interiors are baked with their cell sunlight (INTERIOR-SUNLIGHT-UNBAKED-51)
            self.assertIn('aw_interiorluma 1.0', (target/'default-game.cfg').read_text().splitlines())

    def test_engine_cli_flag_reaches_compiler_and_receipt(self):
        for flag, debug in ((None,True),("--disallow-luma-controls",False),("--no-luma-controls",False),("--debug-luma",True),("--interior-brightness",True)):
            with self.subTest(debug=debug), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)/'out'
                tree = out/'runtime'
                (tree/'build').mkdir(parents=True)
                (tree/'build/AmiQuakeGCC').write_bytes(b'fixture engine')
                (tree/'build/AmiWindCheck').write_bytes(b'fixture checker')
                (tree/'build/awbench').write_bytes(b'fixture benchmark')
                (tree/'build/AmiWindFPU').write_bytes(b'fixture loader')
                (tree/'build/AmiWindCPU').write_bytes(b'fixture selector')
                argv = ['build_aga.py','engine','--sdk',tmp,'--out',str(out),'--jobs','1']
                if flag:
                    argv.append(flag)
                with patch.object(sys,'argv',argv), patch.object(build_aga,'check_native_versions'), \
                     patch.object(build_aga,'new_output',return_value=out), \
                     patch.object(build_aga,'stage_runtime',return_value=(tree,{})), \
                     patch.object(build_aga,'run') as run, patch.object(build_aga,'check_binary'), \
                     patch.object(build_aga,'check_engine_fpu',return_value={'passed':True}) as fpu, \
                     patch.object(build_aga,'write_world_coverage'), patch.object(build_aga,'executable_path',side_effect=str):
                    build_aga.main()
                # 68040 builds run the FPU check (ENGINE-FPU-UNIMPL-31), and the 68060 engine they also build
                # (AmiWind060, docs/68060.md) its own 68060 check
                self.assertEqual([call.args[-1] for call in fpu.call_args_list], ['68040', '68060'])
                self.assertIn('engine_68060', json.loads((out/'engine-build.json').read_text()))
                self.assertEqual(json.loads((out/'engine-build.json').read_text())['fpu_unimplemented_check'], {'passed':True})
                make = run.call_args_list[0].args[0]
                compiler = next(arg for arg in make if arg.startswith('CC='))
                self.assertEqual('-DAMIWIND_DEBUG_LUMA=1' in compiler, debug)
                self.assertIs(json.loads((out/'engine-build.json').read_text())['debug_luma'], debug)
                # The owners' hardware benchmark is built with every engine (docs/HARDWARE-BENCHMARK.md).
                self.assertTrue(any('bench' in call.args[0] for call in run.call_args_list))
                self.assertEqual((out/'awbench').read_bytes(), b'fixture benchmark')
                self.assertIn('hardware_benchmark_sha256', json.loads((out/'engine-build.json').read_text()))

    def test_engine_build_fails_on_compiler_warnings(self):
        warning = 'src/example.c:1:1: warning: example [-Wexample]\n'
        for extra, expect_failure in (([], True), (['--allow-compiler-warnings'], False)):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)/'out'
                tree = out/'runtime'
                (tree/'build').mkdir(parents=True)
                (tree/'build/AmiQuakeGCC').write_bytes(b'fixture engine')
                (tree/'build/AmiWindCheck').write_bytes(b'fixture checker')
                (tree/'build/awbench').write_bytes(b'fixture benchmark')
                (tree/'build/AmiWindFPU').write_bytes(b'fixture loader')
                (tree/'build/AmiWindCPU').write_bytes(b'fixture selector')
                argv = ['build_aga.py','engine','--sdk',tmp,'--out',str(out),'--jobs','1',*extra]
                with patch.object(sys,'argv',argv), patch.object(build_aga,'check_native_versions'), \
                     patch.object(build_aga,'new_output',return_value=out), \
                     patch.object(build_aga,'stage_runtime',return_value=(tree,{})), \
                     patch.object(build_aga,'run',return_value=warning), patch.object(build_aga,'check_binary'), \
                     patch.object(build_aga,'check_engine_fpu',return_value={'passed':True}), \
                     patch.object(build_aga,'write_world_coverage'), patch.object(build_aga,'executable_path',side_effect=str):
                    if expect_failure:
                        with self.assertRaises(SystemExit):
                            build_aga.main()
                        self.assertFalse((out/'engine-build.json').exists())
                    else:
                        build_aga.main()
                        self.assertTrue((out/'engine-build.json').exists())

    def test_missing_or_invalid_catalogue_stops_before_partial_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'config').mkdir()
            target = root/'id1'
            target.mkdir()
            (root/'config/debug-commands.txt').write_bytes(b'AWDC1\n')
            with patch.object(build_aga, 'ROOT', root):
                with self.assertRaises(FileNotFoundError):
                    build_aga.stage_debug_catalogues(target)
                self.assertEqual(list(target.iterdir()), [])
                (root/'config/shroompicker.txt').write_bytes(b'OLD\n')
                with self.assertRaisesRegex(ValueError, 'header'):
                    build_aga.stage_debug_catalogues(target)
                self.assertEqual(list(target.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
