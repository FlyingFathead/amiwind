# SPDX-License-Identifier: GPL-3.0-only
"""The remote console's look period (CONSOLE-HOST-CHANNEL-FAST-73, the faster look; docs/performance/CONSOLE-CHANNEL.md
"A faster look"): aw_remote_period S, how often the game looks for the command file while the remote console is on.

Natively (tests/aga_remote_test.c, run by tests/test_aga_native_source.py's two remote console tests): the default
half second, a period set at once from the last look, its range in whole milliseconds, the state file's poll_ms line,
the long-work heartbeat's own half second, nothing at all with the remote console off. Here: the engine keeps the
default and reads the period only after the remote console's own test; the harness's option writes the setting only
when asked and only a number in its range; the pages and the cost row name it."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REMOTE = ROOT / 'engine' / 'aga' / 'src' / 'aw_remote.c'


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


class Engine(unittest.TestCase):
    def setUp(self):
        self.code = uncommented(REMOTE.read_text(encoding='latin-1'))

    def test_the_default_is_the_half_second(self):
        self.assertIn('static cvar_t aw_remote_period={"aw_remote_period","0.5"};', self.code)
        self.assertIn('#define REMOTE_PERIOD .5', self.code)
        self.assertIn('#define REMOTE_PERIOD_MIN_MS 50', self.code)
        self.assertIn('#define REMOTE_PERIOD_MAX_MS 5000', self.code)
        self.assertIn('Cvar_RegisterVariable(&aw_remote_period);', self.code)

    def test_off_reads_nothing(self):
        poll = self.code[self.code.index('void AW_RemotePoll(void)'):]
        poll = poll[:poll.index('\n}\n')]
        self.assertLess(poll.index('if(aw_remote.value<=0)'), poll.index('poll_ms()'))
        # the heartbeat keeps the fixed half second
        busy = self.code[self.code.index('void AW_RemoteBusy(double now)'):]
        busy = busy[:busy.index('\n}\n')]
        self.assertIn('next_busy=now+REMOTE_PERIOD;', busy)
        self.assertNotIn('poll_ms', busy)


class Harness(unittest.TestCase):
    def setUp(self):
        self.code = (ROOT / 'tools' / 'engine_smoke.py').read_text(encoding='utf-8')

    def test_the_option_writes_the_setting_only_when_asked(self):
        self.assertIn("ap.add_argument('--remote-period', type=remote_period, default=None, metavar='S',", self.code)
        self.assertIn("period_line = 'aw_remote_period %s\\\\n' % format(args.remote_period, 'g') "
                      "if args.remote_period is not None else ''", self.code)
        self.assertIn("printf 'aw_remote 1\\\\n{period_line}{trace_line}' > /tmp/autoexec.cfg", self.code)

    def test_the_range_and_the_plain_number(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            import engine_smoke
        finally:
            sys.path.pop(0)
        for text, line in (('0.05', 'aw_remote_period 0.05\\n'), ('.1', 'aw_remote_period 0.1\\n'),
                           ('2', 'aw_remote_period 2\\n'), ('5.0', 'aw_remote_period 5\\n')):
            self.assertEqual('aw_remote_period %s\\n' % format(engine_smoke.remote_period(text), 'g'), line)
        for text in ('0.01', '0.0499', '5.01', '6', 'nan', 'inf', '-1', 'fast', ''):
            with self.assertRaises(Exception, msg=text):
                engine_smoke.remote_period(text)

    def test_out_of_range_is_refused_before_anything_runs(self):
        for value in ('0.01', '6', 'nan'):
            ran = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'engine_smoke.py'),
                                  '--remote-period', value], capture_output=True, text=True, timeout=60)
            self.assertEqual(ran.returncode, 2, value)
            self.assertIn('argument --remote-period', ran.stderr, value)


class Pages(unittest.TestCase):
    def test_the_pages_and_the_cost_row_name_it(self):
        page = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('The console setting `aw_remote_period S` sets how often the remote console looks', page)
        channel = (ROOT / 'docs' / 'performance' / 'CONSOLE-CHANNEL.md').read_text(encoding='utf-8')
        self.assertIn('\n## A faster look\n', channel)
        self.assertIn('(pending:', channel[channel.index('## A faster look'):])
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        rows = [r for r in cost.splitlines() if r.startswith("| The remote console's look period ")]
        self.assertEqual(len(rows), 1)
        self.assertIn('`aw_remote_period S`', rows[0])


if __name__ == '__main__':
    unittest.main()
