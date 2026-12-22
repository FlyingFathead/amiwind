"""The opening's target rule looks up the census office's three people once for each call (PI4-OPENING-SHIP-DOCKS-
FRAME-RATE-DROP-73).

aw_opening.c opening_target_from walks every edict each time the prompt or the use key asks for the opening's target.
It asked AW_IntroRole for the clerk, the captain and the hall door guard up to three times for every live edict with a
model, and every one of those calls checks all nine role slots against the edict table (aw_intro.c validate_roles).
They are looked up once, before the loop, and never kept past the call. tests/aga_opening_roles_test.c finds the same
target as the rule before for the papers, the courtyard barrel, the three people and a freed role, and in random scenes,
with three lookups for one call where there were three for each edict.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def target_rule():
    source = (SRC / 'aw_opening.c').read_text(encoding='utf-8', errors='replace')
    start = source.index('static edict_t *opening_target_from(const float *view)\n{')
    return source[start:source.index('\n}\n', start)]


class OpeningRoleLookupTests(unittest.TestCase):
    def test_one_lookup_for_each_call_and_the_same_targets(self):
        import test_aga_native_source as native
        native.NativeSourceTests.compile_run(
            self, 'aga_opening_roles_test.c', [SRC / n for n in ('aw_story.c', 'aw_state.c', 'mathlib.c')],
            cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_the_loop_compares_with_the_people_looked_up_before_it(self):
        rule = target_rule()
        loop_at = rule.index('for(i=1;i<sv.num_edicts;i++){')
        head, loop = rule[:loop_at], rule[loop_at:]
        self.assertIn('clerk=AW_IntroRole(6);captain=AW_IntroRole(7);hall_guard=AW_IntroRole(8);', head)
        self.assertIn('PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73', head)
        self.assertIn('role=e==clerk?6:e==captain?7:e==hall_guard?8:0;', loop)
        self.assertNotIn('AW_IntroRole(', loop)
        # looked up for this call only: nothing of it is kept for the next one
        self.assertIsNone(re.search(r'\bstatic\b', rule[rule.index('{'):]))


if __name__ == '__main__':
    unittest.main()
