# SPDX-License-Identifier: GPL-3.0-only
"""dbg printstats and dbg printinventory (engine/aga/src/aw_printstats.c, aw_printstats_rules.c;
DBG-PRINT-INVENTORY-STATS-77): natively (tests/aga_printstats_test.c: every section in its order under its rule line,
the header, one key line a fact into the log, the selected spell marked, mark and compare around what a save and its
load change by themselves and what they must keep), and the wiring: read only, nothing a frame and nothing held but the
marks, both commands registered at start-up and in the dbg catalogue, its page, the development page and the debug-cost
page, the save's name read from the save module, and the round-trip macro that marks both prints, saves, loads and
waits for both compares to say equal (SAVE-STATE-PARITY-73)."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-Wall', '-Wshadow', '-Wno-unused-function', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all']
# the real rules the prints use: the cast's chance, the effect times, the breath, the stance and the item table
UNITS = ['aw_printstats.c', 'aw_printstats_rules.c', 'aw_fxrow_rules.c', 'aw_cast_rules.c', 'aw_breath_rules.c',
         'aw_fight_rules.c', 'aw_state.c']
MACRO = ROOT / 'tests/macros/mechanics/saves/print_round_trip.awdbg'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_both_prints_their_key_lines_and_the_compare(self):
        native.NativeSourceTests().compile_run('aga_printstats_test.c', [SRC / u for u in UNITS], cflags=UBSAN)


class Wiring(unittest.TestCase):
    def test_registered_at_start_up(self):
        prints = code('aw_printstats.c')
        self.assertIn('Cmd_AddCommand("aw_printstats",printstats_command);', prints)
        self.assertIn('Cmd_AddCommand("aw_printinventory",printinventory_command);', prints)
        self.assertRegex(code('aw_debug.c'), r'void AW_PrintStatsInit\(void\);AW_PrintStatsInit\(\);')
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertRegex(makefile, r'\baw_printstats\.c\b')
        self.assertRegex(makefile, r'\baw_printstats_rules\.c\b')
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        self.assertLessEqual({'engine/aga/src/aw_printstats.c', 'engine/aga/src/aw_printstats.h',
                              'engine/aga/src/aw_printstats_rules.c', 'tests/aga_printstats_test.c',
                              'tests/test_dbg_print_stats.py',
                              'tests/macros/mechanics/saves/print_round_trip.awdbg'}, listed)

    def test_read_only_nothing_a_frame_nothing_held_but_the_marks(self):
        prints = code('aw_printstats.c')
        # nothing that changes the game: no item, spell, effect, standing, save or cast written
        for call in ('AW_ItemAdd(', 'AW_ItemMark(', 'AW_ItemInstSet(', 'AW_ItemInstMake(', 'AW_CastSelect(',
                     'AW_StateSet(', 'aw_state_fact_set', 'AW_EffectsAdd', 'AW_StandingSet', 'AW_SaveWrite',
                     'AW_LedgerStolenAdd', 'AW_ResetRegister'):
            self.assertNotIn(call, prints)
        # the file's own state: the work block's pointer and the two marks, nothing else
        statics = re.findall(r'^static (?!void|int|float|const|uint32_t|char \*\w+\()[^(\n]*;', prints, flags=re.M)
        self.assertEqual(statics, ['static pr_t *pr;', 'static char *marks[2];static long mark_bytes[2];'])
        # no hook: nothing of it runs in a frame
        self.assertNotRegex(prints, r'aw_\w+_(frame|hook)\s*=')
        self.assertIn('AW_TryCalloc(1,sizeof(*pr))', prints)
        self.assertIn('free(pr->buf);free(pr);pr=NULL;', prints)

    def test_the_save_name_is_read_from_the_save_module(self):
        save = code('aw_save.c')
        body = save[save.index('int AW_SaveGameLabel(char *out,int size){'):]
        body = body[:body.index('\n}\n')]
        # copied out, never written; the label's last two bytes (the debug-use mark) never copied
        self.assertIn('n<(int)sizeof(world.label)-2', body)
        self.assertNotRegex(body, r'world\.label\[[^\]]*\]\s*=')
        self.assertIn('int AW_SaveGameLabel(char *out,int size);', code('aw_printstats.c'))

    def test_catalogue_page_and_docs(self):
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
        for word, handler in (('printstats', 'aw_printstats'), ('printinventory', 'aw_printinventory')):
            rows = [r for r in catalogue if r.startswith('PLAYTESTING|%s|%s|' % (word, handler))]
            self.assertEqual(len(rows), 1, word)
            self.assertIn('[keys / mark / compare / clear]', rows[0])
            self.assertIn('DEBUG.TXT', rows[0])
            self.assertIn('| `dbg %s` |' % word, (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        page = (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Printing the character and the inventory', page)
        self.assertIn('[Printing the character and the inventory](#printing-the-character-and-the-inventory)', page)
        section = page[page.index('### Printing the character and the inventory'):page.index('### Go to and use')]
        for words in ('CHARACTER', 'ATTRIBUTES', 'SKILLS', 'HEALTH MAGICKA FATIGUE', 'STANCE', 'ACTIVE EFFECTS',
                      'DISEASES AND', 'KNOWN SPELLS', 'POWERS', 'ABILITIES', 'FACTIONS', 'CRIME', 'MARK',
                      'WEREWOLF AND VAMPIRE', 'WORN', 'IN HAND', 'CARRIED', 'GOLD', 'TOTALS',
                      'debug snapshots, not game state', 'dbg logs live on', 'mechanics/saves/print_round_trip'):
            self.assertIn(words, section)
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertRegex(cost, r'\| Printing the character and the inventory .*\| `dbg printstats`, `dbg printinventory`')

    def test_section_headings_in_the_order_of_the_print(self):
        prints = code('aw_printstats.c')
        order = [prints.index(h) for h in ('"CHARACTER"', '"ATTRIBUTES"', '"SKILLS"', '"HEALTH MAGICKA FATIGUE"',
                                             '"STANCE"', '"ACTIVE EFFECTS"')]
        self.assertEqual(order, sorted(order))
        run = prints[prints.index('static void printstats(void){'):]
        calls = [run.index(c) for c in ('"DISEASES AND CURSES"', '"KNOWN SPELLS"', '"POWERS"', '"ABILITIES"',
                                         'factions();crime();mark();were();')]
        self.assertEqual(calls, sorted(calls))

    def test_the_round_trip_macro(self):
        steps = [s for s in MACRO.read_text(encoding='utf-8').splitlines() if s and not s.startswith('#')]
        at = {s: i for i, s in enumerate(steps)}
        for step in ('dbg printstats mark', 'dbg printinventory mark', 'call mechanics/saves/console_quicksave',
                     'call mechanics/saves/console_quickload', 'dbg printstats compare',
                     'waitfor line "dbg printstats compare: equal" timeout 30', 'dbg printinventory compare',
                     'waitfor line "dbg printinventory compare: equal" timeout 30', 'dbg cast spell "fireball"'):
            self.assertIn(step, at, step)
        self.assertLess(at['dbg cast spell "fireball"'], at['dbg printstats mark'])
        self.assertLess(at['dbg printinventory mark'], at['call mechanics/saves/console_quicksave'])
        self.assertLess(at['call mechanics/saves/console_quickload'], at['dbg printstats compare'])
        # each wait is the step right after its command (a line two steps back is not seen)
        self.assertEqual(at['dbg printstats compare'] + 1, at['waitfor line "dbg printstats compare: equal" timeout 30'])
        self.assertEqual(at['dbg printinventory compare'] + 1,
                         at['waitfor line "dbg printinventory compare: equal" timeout 30'])
        header = MACRO.read_text(encoding='utf-8')
        self.assertIn('#% todo: SAVE-STATE-PARITY-73, DBG-PRINT-INVENTORY-STATS-77', header)


if __name__ == '__main__':
    unittest.main()
