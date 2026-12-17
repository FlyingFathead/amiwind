"""The line waits of macro entries against the executor's rule for a line condition (SUMMON-MACRO-WAITS-LINE-GONE-BY-74).

A `waitfor line TEXT` (and `assert line`) sees only the lines printed while the step before it and its own step ran
(docs/FS-UAE-DEVELOPMENT.md, Batches; engine/aga/src/aw_exec.c, LINE_NOW and LINE_PREV): a line two steps back is not
seen. Of the lines one command prints together, a second wait after the first never sees them. Up to v0.0.74-dev9
mechanics/spell-effects/summon_takes_attacker waited for Summon Scamp's landed line and then for the summon line the
same command had printed with it; the second wait ran out after 30 s (the v0.0.74-dev9 wave, its console lines 178-181
and the step 20 timeout), while the scamp had taken the mudcrab as its foe at once.

The model here runs an entry's steps one after the other, each with the lines printed while it ran, and the game's
lines as the engine prints them: the summon command's reply (aw_mwhost.c, Summon), the summons' look a frame or more
later (the engage line, then the foe line: aw_mwhost.c, the summons' look), and the status command's counts lines.
The look may come while any step from the command to the first wait on its lines runs: every such case is tried.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SUMMON_ENTRY = os.path.join(ROOT, 'tests', 'macros', 'mechanics', 'spell-effects', 'summon_takes_attacker.awdbg')
SUMMON_COMMAND = 'aw_mwscript_status summon 102 120'
# the summon command's reply, as the v0.0.74-dev9 run printed it (console lines 178 and 180)
SUMMON_REPLY = ['Summon: effect 102 on you for 120 s: landed (creature scamp_summon)',
                'Summon: scamp_summon (effect 102, reference 14680064) by you.']
# the summons' next look: the engage line, then the foe line (console lines 183 and 184)
SUMMON_LOOK = ["Combat: scamp_summon (level 5) attacks; seed 5360666; edict 5, started by a summoned creature takes its "
               "summoner's attacker or target; target mudcrab",
               "Summon: Scamp takes Mudcrab as its foe (its summoner's hit attempt, at once)"]
# the status command's summons lines once the look has come (aw_mwhost.c, the status's summons lines)
STATUS_REPLY = ['Summoned creatures: 1 now; 1 called up, 0 back by the player, 0 ended with their effect, 0 died, 0 with '
                'no creature (12 summoning settings read)',
                "Summons' foes: 1 taken at once (their summoner's hit attempt), 0 on sight (one their summoner fights); "
                'called up by NPCs 0; your friendly hits 0, turned on you 0; your hit attempt record set']
LINE_WAIT = re.compile(r'^(?:waitfor|assert)\s+line\s+"([^"]*)"')

# the entry's steps from its summon command on, as they were up to v0.0.74-dev9 (the file's lines 38-48)
DEV9_STEPS = [(38, 'aw_mwscript_status summon 102 120'),
              (39, 'waitfor line "Summon: effect 102 on you for 120 s: landed" timeout 10'),
              (40, 'waitfor line "(effect 102, reference " timeout 30'),
              (41, 'echo summon takes attacker step 3: the scamp takes the mudcrab as its foe at once'),
              (42, 'waitfor line "as its foe (its summoner\'s hit attempt, at once)" timeout 60'),
              (43, 'waitfor line "started by a summoned creature takes its summoner\'s attacker or target" timeout 10'),
              (44, 'sleep 5'),
              (45, 'aw_mwscript_status'),
              (46, 'waitfor line "Summons\' foes: " timeout 10'),
              (47, 'dbg combat readout off'),
              (48, 'assert health > 0')]


def entry_steps(path):
    """(line number, step) of the entry PATH from its summon command on (comments and blank lines left out)."""
    out, on = [], False
    with open(path, encoding='utf-8') as f:
        for n, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            on = on or line == SUMMON_COMMAND
            if on:
                out.append((n, line))
    return out


def run(steps, look_at):
    """The first line wait of STEPS that never sees its text, as (line number, text), or None: the summons' look
    printed while step LOOK_AT (an index of STEPS) ran. A wait sees the lines of the step before it and its own."""
    seen = [[] for _ in steps]
    for i, (_, step) in enumerate(steps):
        if step == SUMMON_COMMAND:
            seen[i] += SUMMON_REPLY
        elif step == 'aw_mwscript_status':
            seen[i] += STATUS_REPLY
        if i == look_at:
            seen[i] += SUMMON_LOOK
        m = LINE_WAIT.match(step)
        if m and not any(m.group(1) in line for line in (seen[i - 1] if i else []) + seen[i]):
            return steps[i][0], m.group(1)
    return None


def look_places(steps):
    """The steps the look may come in: from the summon command to the first wait on one of the look's lines."""
    out = []
    for i, (_, step) in enumerate(steps):
        out.append(i)
        m = LINE_WAIT.match(step)
        if m and any(m.group(1) in line for line in SUMMON_LOOK):
            break
    return out


class SummonTakesAttackerWaits(unittest.TestCase):

    def test_the_model_finds_the_dev9_timeout(self):
        # the run of 16 December 2026: step 20, the file's line 40, timed out after 30 s
        for k in look_places(DEV9_STEPS):
            self.assertEqual(run(DEV9_STEPS, k), (40, '(effect 102, reference '), k)

    def test_every_line_wait_of_the_entry_sees_its_line(self):
        steps = entry_steps(SUMMON_ENTRY)
        self.assertTrue(steps and steps[0][1] == SUMMON_COMMAND, steps[:1])
        places = look_places(steps)
        self.assertGreaterEqual(len(places), 2, 'the look can come in the command\'s frame or later')
        for k in places:
            self.assertIsNone(run(steps, k), 'the look printed while %r ran' % (steps[k][1],))

    def test_the_entry_still_checks_the_foe_and_the_counts(self):
        waits = [LINE_WAIT.match(s).group(1) for _, s in entry_steps(SUMMON_ENTRY) if LINE_WAIT.match(s)]
        self.assertIn("Scamp takes Mudcrab as its foe (its summoner's hit attempt, at once)", waits)
        self.assertTrue(any(w.startswith('Summoned creatures: 1 now') for w in waits), waits)
        self.assertTrue(any(w.startswith("Summons' foes: 1 taken at once") for w in waits), waits)


if __name__ == '__main__':
    unittest.main()
