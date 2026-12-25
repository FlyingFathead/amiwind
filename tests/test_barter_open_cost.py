# SPDX-License-Identifier: GPL-3.0-only
"""BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: the first Barter page of a place held one frame of seconds (4467 ms, 4184.5
ms of it disk, in the v0.0.76-dev2 run of mechanics/barter/barter_open_cost), and the frame's file list named only the
settings files: the reads of the files the engine keeps open (the area tables' narrow loads in id1/areas.awa, the actor
table in id1/mwscript.awm) are disk wait it does not name, and no counter split the page's cost. The page's open now
prints its cost by phases (the window's words, the two persons, each side's stock read and then its kinds and prices,
the window drawn), each with its milliseconds, the disk wait in them, the actor table's reads and the narrow loads, and
the offer and the close their own line (aw_dialwin.c bw_open, bw_key); the macro reads both lines at the first page
and the second. Source checks only, seconds; this module fails before the change (no such lines)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
MACRO = ROOT / 'tests' / 'macros' / 'mechanics' / 'barter' / 'barter_open_cost.session'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


class BarterOpenCostTests(unittest.TestCase):
    def setUp(self):
        self.src = code('aw_dialwin.c')

    def test_the_open_prints_its_cost_by_phases(self):
        b = body(self.src, 'static void bw_open(void){')
        self.assertIn('Barter: page open in %d ms (disk %d ms, actor reads %lu in %d ms, narrow loads %lu in %d ms, '
                      'searches "\n                "%lu)', b)
        for phase in ('"words"', '"persons"', '"merchant-stock"', '"player-stock"', '"merchant-prices"',
                      '"player-prices"', '"window"'):
            self.assertIn(phase, b)
        # the marks are taken around the words, the persons and each side, and at the end
        self.assertEqual(b.count('bw_cost_now('), 5)
        self.assertIn('bw_fill(s,tmp,&player,&npc,&stocked[s])', b)

    def test_the_stock_read_is_marked_apart_from_the_kinds_and_prices(self):
        b = body(self.src, 'static int bw_fill(')
        stock = b.index('AW_MwscriptStock(')
        mark = b.index('bw_cost_now(stocked)')
        loop = b.index('for(i=0;i<n;i++)')
        self.assertLess(stock, mark)
        self.assertLess(mark, loop)

    def test_a_mark_reads_the_clock_the_disk_wait_and_the_two_counters_only(self):
        b = body(self.src, 'static void bw_cost_now(')
        self.assertIn('#define bw_disk_wait() (aw_wait_time[AW_WAIT_DISK])', self.src)
        for part in ('Sys_FloatTime()', 'bw_disk_wait()', 'AW_ActorStateStats()->reads', 'AW_AreaStats(a)',
                     'AW_MwscriptActorWait()', 'AW_AreaNarrowSeconds()', 'AW_AreaFallbacks()'):
            self.assertIn(part, b)
        self.assertNotRegex(b, r'\bf(open|read|seek)\b|COM_F|AW_InventoryRead')

    def test_the_actor_table_and_the_narrow_loads_keep_their_time(self):
        host = code('aw_mwhost.c')
        reader = body(host, 'static int actor_read(void *context,uint32_t offset,void *out,uint32_t bytes){')
        # the disk wait around the one seek and read, whatever their answer; the answer as before (0 on a good read)
        self.assertIn('#define actor_disk_wait() (aw_wait_time[AW_WAIT_DISK])', host)
        self.assertIn('double w=actor_disk_wait();', reader)
        self.assertIn('bad=!actor_file || fseek(actor_file,actor_base+(long)offset,SEEK_SET) || '
                      'fread(out,1,bytes,actor_file)!=bytes;', reader)
        self.assertLess(reader.index('bad='), reader.index('actor_wait+=actor_disk_wait()-w;'))
        self.assertTrue(reader.rstrip().endswith('return bad;\n}'))
        self.assertIn('double AW_MwscriptActorWait(void){return actor_wait;}', host)
        self.assertIn('disk reads %lu (%d ms of disk wait in all)', host)
        inv = code('aw_inventory.c')
        narrow = body(inv, 'static const area_t *area_narrow(unsigned long n){')
        self.assertIn('ok=area_read_at(n,&got);area_narrow_seconds+=Sys_FloatTime()-t0;', narrow)
        self.assertIn('double AW_AreaNarrowSeconds(void){return area_narrow_seconds;}', inv)
        self.assertIn('%lu narrow loads (%d ms in all)', inv)

    def test_the_offer_and_the_close_print_theirs(self):
        b = body(self.src, 'static int bw_key(int k,int mouse_x,int mouse_y){')
        self.assertIn('bw_action_cost("offer",&from,1)', b)
        self.assertIn('bw_action_cost("close",&from,1)', b)
        self.assertIn('bw_action_cost("take",&from,0)', b)
        a = body(self.src, 'static void bw_action_cost(')
        self.assertIn('Barter: %s in %d ms (disk %d ms, actor reads %lu in %d ms, narrow loads %lu in %d ms, searches %lu)',
                      a)
        self.assertIn('always || ms>=20', a)

    def test_the_macro_reads_both_lines_at_each_page(self):
        steps = [line for line in MACRO.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
        buys = [i for i, line in enumerate(steps) if line.startswith('cmd dbg barter buy ')]
        self.assertEqual(len(buys), 2)
        for i in buys:
            after = steps[i + 1:i + 6]
            self.assertIn('saw 30 Barter: page open in', after)
            self.assertIn('saw 30 Barter: offer in', after)


if __name__ == '__main__':
    unittest.main()
