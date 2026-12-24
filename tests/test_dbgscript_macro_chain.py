# SPDX-License-Identifier: GPL-3.0-only
"""A script chains recorded macros (DBGSCRIPT-MACRO-CHAIN-73).

A macro the recorder writes (aw_macro_rules.c AW_MacroWrite) is a script file that `call` takes. The proof runs
natively in tests/aga_exec_test.c (test_exec.py compiles it with the real executor and dbgscript): two recorded
segments chained by one script, each step waiting for its own replay line, and a segment whose end differs stopping
the chain before the next one. Its segments are the macro library's recorded sample, which test_game_recorder.py holds
equal to what the recorder's writer makes; here, the fixture's copy is held equal to that file, line by line, and the
documentation."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'recorded_sample.awdbg'
FIXTURE = ROOT / 'tests' / 'aga_exec_test.c'


class Chain(unittest.TestCase):
    def test_the_fixture_chains_the_librarys_recorded_sample_as_written(self):
        text = FIXTURE.read_text(encoding='utf-8')
        start = text.index('static const char *const recorded_sample[]={\n')
        body = text[start:text.index('    NULL};\n', start)].split('\n', 1)[1]
        lines = [ast.literal_eval(line.strip().rstrip(',')) for line in body.splitlines() if line.strip()]
        self.assertEqual(''.join(lines), SAMPLE.read_text(encoding='utf-8'))
        # the sample is the recorder's own writing: its steps are the recorder's, its header written by the game
        sample = SAMPLE.read_text(encoding='utf-8')
        self.assertIn('#% kind: recorded\n', sample)
        self.assertIn('dbg recorder begin mechanics/tooling/recorded_sample\n', sample)
        self.assertIn('dbg recorder end mechanics/tooling/recorded_sample\n', sample)
        # the chain and the stop in the fixture
        self.assertIn('"call mechanics/tooling/recorded_next\\necho chain-end\\n"', text)
        self.assertIn('dbgscript t43.awdbg done: timed-out (19 of 19 steps ended, 11 not completed)', text)

    def test_the_fixtures_recorder_replies_as_the_engine_prints_them(self):
        recorder = (ROOT / 'engine' / 'aga' / 'src' / 'aw_recorder.c').read_text(encoding='latin-1')
        self.assertIn('Con_Printf("Recorder: %s begins %s in %s (%lu frames, %d checkpoints%s).\\n",run.name,', recorder)
        self.assertIn('Con_Printf("Recorder: %s frames %lu-%lu done.\\n",run.name,run.play_from,run.play_to);', recorder)
        self.assertIn('Con_Printf("Recorder: %s end: match.\\n",run.name);', recorder)
        writer = (ROOT / 'engine' / 'aga' / 'src' / 'aw_macro_rules.c').read_text(encoding='latin-1')
        self.assertIn('waitfor line Recorder: %s begins timeout 300', writer)
        self.assertIn('waitfor line Recorder: %s end: match timeout 60', writer)

    def test_documented(self):
        doc = (ROOT / 'docs' / 'GAME_RECORDER.md').read_text(encoding='utf-8')
        self.assertIn('a script chains recorded segments with `call TYPE/NAME`', doc)


if __name__ == '__main__':
    unittest.main()
