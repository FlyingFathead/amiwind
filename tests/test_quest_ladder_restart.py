# SPDX-License-Identifier: GPL-3.0-only
"""Rung 0 of the main quest in the quest run's verdict (tools/quest_ladder.py, quests/main/opening_restart_to_seyda;
OPENING-PLAYED-FROM-RESTART-75).

The logs here are made: the entry's own steps and its four segments' (tests/macros/quests/main/seg_restart_*.awdbg,
its calls expanded with their words as the executor expands them), each printed as the script executor prints a
completed step, with the lines the game prints while it runs (dbg completegamerestart, the intro's speech lines, dbg
charactermenu, dbg interact, dbg reader, dbg autodialogue and the Event lines of dbg events) in the forms of the
engine's sources (aw_loadfail.c, aw_intro.c, aw_charmenu_rules.c, aw_interact.c, aw_reader.c, aw_autodial_rules.c,
aw_events.c). The run as Hors (Nord, Barbarian, the Steed) passes, and so does the same run with another character's
words; a character window that fails, a missing greeting and a run that stops at the ship fail at the stage named.
The kept stage's quick save and load are the console wrappers (mechanics/saves/console_quicksave, console_quickload;
DBG-SAVE-LOAD-CONSOLE-75): their if and else run as the executor runs them (aw_exec.c), the dbg forms on an image
that prints "Console saves:" (aw_save.c save_status, aw_savecmd.c) and the older commands on one that does not; both
pass.
"""
import re
import shlex
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import quest_ladder as ql  # noqa: E402
import macro_library as ml  # noqa: E402

ENTRY = 'quests/main/opening_restart_to_seyda'
MACROS = ROOT / 'tests' / 'macros'
SEGMENTS = ('quests/main/seg_restart_ship', 'quests/main/seg_restart_pier', 'quests/main/seg_restart_register',
            'quests/main/seg_restart_release')
HORS = ('Hors', 'Nord', 'Barbarian', 'charioteer')


def body(name):
    """The steps of the library entry NAME as written (no comments, no header, no handler lines)."""
    out = []
    for raw in (MACROS / (name + '.awdbg')).read_text(encoding='utf-8').splitlines():
        s = raw.strip()
        if s and not s.startswith('#') and not s.startswith('on '):
            out.append(s)
    return out


def expand(name, words=()):
    out = []
    for s in body(name):
        for i, w in enumerate(words, 1):
            s = s.replace('$%d' % i, w)
        if s.startswith('call '):
            parts = shlex.split(s)
            out += expand(parts[1], parts[2:])
        else:
            out.append(s)
    return out


def run_steps(name, race, clas, sign):
    """The entry's steps, its segments' calls given CHARACTER's words in place of the entry's own (any other call, the
    save wrappers', with its own)."""
    words = {SEGMENTS[0]: (name,), SEGMENTS[1]: (race,), SEGMENTS[2]: (clas, sign), SEGMENTS[3]: ()}
    out = []
    for s in body(ENTRY):
        if s.startswith('call '):
            parts = shlex.split(s)
            out += expand(parts[1], words.get(parts[1], tuple(parts[2:])))
        else:
            out.append(s)
    return out


def ix(outcome, what, place):
    return 'interact: done: %s: %s; at %s; waypoint-assisted; route grid, 4 points' % (outcome, what, place)


INTERACTS = {
    'chargen_shipdoor': ('door used', 'chargen_shipdoor, the hatch', 'map prison, cell Imperial Prison Ship'),
    '113893': ('door used', 'chargen door (reference 113893)', 'map seyda, cell -2,-9'),
    '"chargen class"': ('failed: nothing happened', 'chargen class (reference 172857)', 'map census'),
    '172859': ('book opened', 'chargen statssheet (reference 172859)', 'map census'),
    '172860': ('door opened', 'chargen door hall (reference 172860)', 'map census'),
    '119577': ('item taken', 'chargen dagger (reference 119577)', 'map census'),
    '119665': ('door used', 'chargen_door_back (reference 119665)', 'map census'),
    '172851': ('item taken', 'barrel (reference 172851)', 'map seyda, cell -2,-9'),
    '113889': ('door used', 'chargen captain door (reference 113889)', 'map seyda, cell -2,-9'),
    '172858': ('dialogue opened', 'chargen captain (reference 172858)', 'map census'),
    '119659': ('door used', 'chargen exit door (reference 119659)', 'map census'),
}
TAKEN = {'172859': 'chargen statssheet', '119577': 'chargen dagger', '172851': 'ring_keley'}
WINDOWS = {'name': 'the name entry took it', 'ok': 'the movement hint closed', 'race': 'the race window took it',
           'class': 'the class step took it', 'sign': 'the birthsign window took it',
           'review': 'the review took the character'}
DUTIES = ['Event: Item added (id: bk_a1_1_caiuspackage, count 1, now 1)',
          'Event: Item added (id: bk_a1_1_directionscaiuscosades, count 1, now 1)',
          'Event: Item added (id: gold_001, count 87, now 87)',
          'Event: Journal notice (text: Your journal has been updated., shown)',
          'Event: Journal updated (id: A1_1_FindSpymaster, index 1)']


SAVED_AT = ('file saves/p1a2b3c4d/m00a.aws; character Hors; game 16 Last Seed (09:31, day 1); map seyda (Seyda Neen); '
            'cell CELL -2,-9; region Bitter Coast Region; local XYZ 266 36 74')


def game(text, fail=None, silent=(), old=False):
    """The lines the game prints while the step TEXT runs; FAIL: (step word, why) for a window step that fails;
    SILENT: lines the game does not print in this run; OLD: an image without the console saves (no "Console saves:"
    line in dbg save status, aw_save.c)."""
    w = text.split()
    out = []
    if text == 'dbg save status':
        out = ['Last save: none this session']
        if not old:
            out.append('Console saves: dbg quicksave, dbg quickload, dbg savegame, dbg loadgame; manual slots used 0 of 4')
    elif text == 'dbg quicksave':   # the game's own line first, then the command's (aw_savecmd.c save_slot)
        out = ['Saved Quicksave (204800 bytes, generation 1).', 'dbg quicksave: saved slot 0 (Quicksave) ' + SAVED_AT]
    elif text == 'dbg quickload':
        out = ['dbg quickload: loading slot 0 (Quicksave) ' + SAVED_AT, 'Game restored: Quicksave']
    elif text.startswith('dbg completegamerestart'):
        out = ['dbg completegamerestart: the running game ended; Hunk 4096 bytes low, 8192 high; New Game follows '
               '(intro skipped).', 'Ship intro started: original name/escort script adapter.',
               'dbg completegamerestart: new game started (intro skipped)']
    elif text.startswith('dbg charactermenu '):
        step, word = w[2], (' ' + w[3] if len(w) > 3 else '')
        if step == 'ok':
            out.append('Intro speech: chargenwalk1 (4200 ms)')
        if fail and fail[0] == step:
            out.append('charactermenu: %s%s: FAILED: %s' % (step, word, fail[1]))
        else:
            out.append('charactermenu: %s%s: done (%s)' % (step, word, WINDOWS[step]))
    elif text.startswith('waitfor line "Intro speech: '):
        out = ['Intro speech: %s (3100 ms)' % w[4].rstrip('"')]
    elif text.startswith('aw_view walk role'):
        out = ['Walk to: following role %s.' % w[3]]
    elif text == 'aw_view walk off':
        out = ['Walk to: off.']
    elif text.startswith('aw_view walk '):
        out = ['Walk to: %s %s.' % (w[2], w[3]), 'Walk to: reached.']
    elif text == 'aw_intro_status':
        out = ['Opening ship references disabled 0 (ship disabled 0)',
               'Dock guard at 330 -180 40 / leg 3 / route started 1 failed 0 done 1 / retries 0 / from the post 1 / '
               'box in solid 0 / waits 0 / route fixed / settled at the start 0']
    elif text.startswith('dbg interact '):
        args = shlex.split(text)[2:]
        key = args[1] if args[0] == 'ref' else '"%s"' % args[0] if ' ' in args[0] else args[0]
        outcome, what, place = INTERACTS[key]
        out = [ix(outcome, what, place)]
        if key in TAKEN:
            if outcome == 'item taken':
                out.append('Event: Item added (id: %s, count 1, now 1)' % TAKEN[key])
    elif text == 'dbg reader status':
        out = ['reader: open: "Identification papers" (chargen statssheet, reference 172859), page 1 of 1; Take']
    elif text == 'dbg reader take':
        out = ['reader: take: done: "Identification papers" (chargen statssheet, reference 172859) Take',
               'Event: Item added (id: chargen statssheet, count 1, now 1)']
    elif text.startswith('dbg autodialogue guided '):
        sid = w[3]
        out = ['Autodialogue: conversation open (chargen captain), generation 1']
        if sid == 'goodbye':
            out.append('Autodialogue step 1/1 goodbye: OK: the conversation closed')
        else:
            topic = {'topic:morrowind': ('Morrowind', 7001), 'topic:duties': ('duties', 7002)}[sid]
            out.append('Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d' % (sid, topic[0], topic[1]))
            if sid == 'topic:duties':
                out += DUTIES
        out.append('Autodialogue: done: OK')
    elif text == 'aw_quicksave':
        out = ['Saved Quicksave (slot 0)']
    elif text == 'aw_quickload':
        out = ['Game restored: Quicksave']
    elif text.startswith('dbg quest '):
        out = ['Report to Caius Cosades (A1_1_FindSpymaster): stage 1 now, active; 1 entry']
    return [x for x in out if not any(x.startswith(s) for s in silent)]


def make_log(steps, fail=None, silent=(), stop=None, old=False):
    """The console log of a run of the entry with STEPS: every step completed in order, unless a window step FAILs
    (its waitfor then times out and the run ends failed) or STOP (a step's text) is where the run is cut off. An if
    (the save wrappers' 'if line') runs as aw_exec.c runs it: its detail "true, then" or "false, else" from the step
    before's lines, the else step "the then part ran: to its end" after a then part, the branch not taken skipped.
    OLD: an image without the console saves."""
    lines = ['dbgscript %s started: %d steps from awdbg/%s.awdbg' % (ENTRY, len(steps), ENTRY)]
    # branch: None outside an if; 'then' (its then part runs), 'to-else' (the then part skipped up to the else), 'else'
    # (the else part runs), 'skip' (the then part ran: the else part skipped up to the end)
    prev, branch = [], None
    for k, text in enumerate(steps, 1):
        detail = ''
        if text.startswith('if line '):
            ok = any(shlex.split(text[len('if line '):])[0] in x for x in prev)
            branch, detail = ('then', 'true, then') if ok else ('to-else', 'false, else')
            out = []
        elif text == 'else' and branch is not None:
            if branch == 'then':
                detail, branch = 'the then part ran: to its end', 'skip'
            else:
                lines.append('batch r0 step %d/%d skipped in 0.0 s: else' % (k, len(steps)))
                branch = 'else'
                continue
            out = []
        elif text == 'end' and branch is not None:
            branch, out = None, []
        elif branch in ('to-else', 'skip'):
            lines.append('batch r0 step %d/%d skipped in 0.0 s: %s' % (k, len(steps), text))
            continue
        else:
            out = game(text, fail, silent, old)
        lines += out
        prev = out
        failed = fail and text.startswith('waitfor line "charactermenu: %s' % fail[0])
        state = 'timed-out' if failed else 'completed'
        lines.append('batch r0 step %d/%d %s in 0.2 s: %s%s' % (k, len(steps), state, text,
                                                               ' (%s)' % detail if detail else ''))
        if failed:
            lines.append('dbgscript %s done: failed at step %d of %d' % (ENTRY, k, len(steps)))
            return lines
        if stop and text == stop:
            return lines
    lines.append('dbgscript %s done: completed %d steps in 900 s' % (ENTRY, len(steps)))
    return lines


class RestartRungZero(unittest.TestCase):
    def verdict(self, lines):
        v = ql.verdict(lines)
        self.assertIsNotNone(v, 'no run of %s read' % ENTRY)
        return v

    def test_the_entry_is_in_the_ladder_with_its_stages(self):
        self.assertIn(ENTRY, ql.QUESTS)
        ids = [s['id'] for s in ql.QUESTS[ENTRY]['stages']]
        marked = [ql.MARK.match(s).group('stage') for s in run_steps(*HORS) if ql.MARK.match(s)]
        self.assertEqual(ids, marked, 'every stage of the ladder is marked in the macro, in order')
        self.assertEqual([s['kind'] for s in ql.QUESTS[ENTRY]['stages'] if s['id'] in ('name', 'race', 'register')],
                         ['chargen'] * 3)

    def test_the_run_calls_its_segments_with_the_default_character(self):
        calls = [shlex.split(s)[1:] for s in body(ENTRY) if s.startswith('call ')]
        self.assertEqual(calls, [[SEGMENTS[0], 'Hors'], [SEGMENTS[1], 'Nord'], [SEGMENTS[2], 'Barbarian', 'charioteer'],
                                 [SEGMENTS[3]], ['mechanics/saves/console_quicksave'],
                                 ['mechanics/saves/console_quickload']])
        self.assertEqual(run_steps(*HORS), expand(ENTRY))
        # nothing given, set or teleported: no preset character, no console map change, no teleport of the goto
        for s in expand(ENTRY):
            self.assertNotRegex(s, r'^(?:dbg aw |aw_debug_|map |coc |dbg tp |dbg goto |.*->)', s)
            if s.startswith('dbg interact '):
                self.assertTrue(s.endswith(' walk path'), s)

    def test_hors_passes_with_every_stage(self):
        v = self.verdict(make_log(run_steps(*HORS)))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual([w[0] for w in v.windows], ['name', 'race', 'register'])
        self.assertEqual(v.windows[0][1], 'name Hors, ok')
        self.assertEqual(v.windows[1][1], 'race Nord')
        self.assertEqual(v.windows[2][1], 'class Barbarian, sign charioteer, review')
        self.assertIn('character windows played: name (name Hors, ok), race (race Nord)', v.result_line())
        self.assertEqual(len(v.legs), 6)
        self.assertTrue(all(lg['kind'] == 'waypoint-assisted' for lg in v.legs), v.legs)
        self.assertEqual(ql.main.__name__, 'main')

    def test_the_kept_save_takes_the_console_forms_and_the_older_commands(self):
        """DBG-SAVE-LOAD-CONSOLE-75: on an image with the console saves the kept stage's save and load are dbg
        quicksave and dbg quickload (their lines name the slot and the file), on an older image aw_quicksave and
        aw_quickload; either way the quicksave written and the game restored hold the stage, and the waypoint save
        seyda_released is the same quicksave rung 1 can take."""
        for old, ran, skipped in ((False, ('dbg quicksave', 'dbg quickload'), ('aw_quicksave', 'aw_quickload')),
                                  (True, ('aw_quicksave', 'aw_quickload'), ('dbg quicksave', 'dbg quickload'))):
            lines = make_log(run_steps(*HORS), old=old)
            v = self.verdict(lines)
            self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
            for s in ran:
                self.assertTrue(any(x.startswith('batch r0 step ') and ' completed in ' in x and x.endswith(': ' + s)
                                    for x in lines), (old, s))
            for s in skipped:
                self.assertTrue(any(x.startswith('batch r0 step ') and ' skipped in ' in x and x.endswith(': ' + s)
                                    for x in lines), (old, s))
            self.assertEqual(sum(1 for x in lines if x.startswith('Saved Quicksave ')), 1, old)
            self.assertEqual(sum(1 for x in lines if x.startswith('Game restored')), 1, old)
            self.assertEqual(any(x.startswith('dbg quicksave: saved slot 0 (Quicksave) file saves/p') for x in lines),
                             not old)
        # the stage fails when the load never restores the game, on either image
        for old in (False, True):
            v = self.verdict(make_log(run_steps(*HORS), old=old, silent=('Game restored',)))
            self.assertEqual(v.result(), 'FAIL', old)

    def test_another_character_runs_the_same_segments(self):
        v = self.verdict(make_log(run_steps('Ilvi', 'Dark_Elf', 'Battlemage', 'The_Lady')))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual(v.windows[1][1], 'race Dark_Elf')
        self.assertEqual(v.windows[2][1], 'class Battlemage, sign The_Lady, review')

    def test_a_window_that_fails_names_its_stage_and_why(self):
        why = 'the race window closed with race row 3, not 2'
        v = self.verdict(make_log(run_steps(*HORS), fail=('race', why)))
        self.assertEqual(v.result(), 'FAIL')
        rung, stage, detail = v.fail
        self.assertEqual((rung, stage), (None, 'race'))
        self.assertIn('charactermenu: race Nord: FAILED: ' + why, detail)
        self.assertIn('QUEST RESULT FAIL (stage race, outside the ladder)', v.result_line())

    def test_a_class_step_that_fails_stops_at_the_register(self):
        v = self.verdict(make_log(run_steps(*HORS), fail=('class', '96 keys pressed and the class step has not taken it')))
        self.assertEqual(v.fail[:2], (None, 'register'))

    def test_no_greeting_before_the_race_window_fails_the_stage(self):
        v = self.verdict(make_log(run_steps(*HORS), silent=('Intro speech: chargendock1',)))
        self.assertEqual(v.result(), 'FAIL')
        self.assertEqual(v.fail[:2], (None, 'race'))
        self.assertIn("the dock guard's greeting", v.fail[2])

    def test_no_restart_line_fails_the_start(self):
        v = self.verdict(make_log(run_steps(*HORS), silent=('dbg completegamerestart: new game started',)))
        self.assertEqual(v.fail[:2], (0, 'start'))

    def test_a_run_cut_off_on_the_ship_fails_where_it_stopped(self):
        v = self.verdict(make_log(run_steps(*HORS), stop='dbg charactermenu ok'))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('did not end', v.fail[2])

    def test_the_duties_rungs_are_the_talks(self):
        v = self.verdict(make_log(run_steps(*HORS)))
        duties = [(r, ok) for s, r, ok, d in v.report if s == 'duties']
        self.assertEqual(duties, [(1, True), (2, True), (3, True), (4, True), (5, True), (6, True), (7, True),
                                  (8, True)])


# The census office's script (CharGenClassNPC, reference 119636; the original's states 17 to 20, the box's words
# AmiWind's, engine/aga/src/aw_tutorial_table.inc): PAPERS_BOX_AFTER seconds after the review its box comes up, the
# script waits while it is up (menumode), the run's message box handler answers it only while a sleep or a wait runs
# (aw_exec.c handles events then), and the papers are enabled once it is answered. The walk to them and the use take
# PAPERS_WALK seconds.
PAPERS_BOX_AFTER = 1.0
PAPERS_WALK = 5.0
PAPERS_MISSING = ('interact: done: failed: missing reference: chargen statssheet is taken or disabled now; at map census, '
                  'Interior, cell "Seyda Neen, Census and Excise Office", local 31 -23 64, facing E 099; '
                  'waypoint-assisted; route none')
UNTIL = re.compile(r'^until line "([^"]*)" tries (\d+)$')
LINE_WAIT = re.compile(r'^waitfor line "([^"]*)" timeout (\d+)$')


def papers_part(steps):
    """The steps of STEPS (the register segment's, expanded) from the review's done line to the reader's status: the
    stage papers' use of the papers."""
    start = next(i for i, s in enumerate(steps) if s.startswith('waitfor line "charactermenu: review: done'))
    return steps[start + 1:steps.index('dbg reader status')]


def run_papers(steps, box_after=PAPERS_BOX_AFTER):
    """STEPS (papers_part) run as the executor runs them against the census office's script, the clock from the review's
    done line: a sleep its seconds, a line wait till its line (the lines of the step before it and its own, aw_exec.c)
    or its timeout; the script's box at BOX_AFTER, answered at the first moment from then on that a sleep or a wait
    runs, the papers there from then on; an until loop's body again until its end sees its line, its tries at most.
    'passed' when the book opened, else the step that failed and how."""
    t, answered, pending, prev, i, loops, opened = 0.0, None, None, [], 0, [], False
    while i < len(steps):
        s, out, spent = steps[i], [], 0.0
        m, w = UNTIL.match(s), LINE_WAIT.match(s)
        if m:
            loops.append([i, m.group(1), int(m.group(2)), 1])
        elif s == 'end' and loops:
            start, text, tries, k = loops[-1]
            if not any(text in x for x in prev):
                if k >= tries:
                    return 'end: %s not seen after %d tries' % (text, tries)
                loops[-1][3] = k + 1
                i, prev = start + 1, []
                continue
            loops.pop()
        elif s.startswith('sleep '):
            spent = float(s.split()[1])
        elif s == 'dbg interact ref 172859 walk path':
            if answered is not None and answered <= t:
                pending = (t + PAPERS_WALK, ix('book opened', 'chargen statssheet (reference 172859)', 'map census'))
            else:
                out = [PAPERS_MISSING]
        elif w:
            if pending and w.group(1) in pending[1]:
                spent, out, pending = pending[0] - t, [pending[1]], None
            elif not any(w.group(1) in x for x in prev):
                return '%s: timed out' % s
        if (s.startswith('sleep ') or w) and spent > 0 and answered is None and t + spent >= box_after:
            answered = max(t, box_after)
        opened = opened or any(x.startswith('interact: done: book opened') for x in out)
        t += spent
        prev = out
        i += 1
    return 'passed' if opened else 'the book never opened'


class PapersOnceTheScriptLaysThem(unittest.TestCase):
    """OPENING-PLAYED-FROM-RESTART-75: on the v0.0.75-dev4 image the register segment ran `dbg interact ref 172859` at
    once after the review, before the census office's script had laid the papers: "missing reference: chargen
    statssheet is taken or disabled now" (map census, Interior, "Seyda Neen, Census and Excise Office", local 31 -23
    64, facing E 099, tilt 15), and its `waitfor line "interact: done: book opened" timeout 1` timed out while the
    script's box came and was answered. The segment now waits for the script (a sleep, in which the box is answered)
    and uses the papers again until the book opens, a bounded number of tries; never a debug enable."""

    OLD = ['waitfor screen game timeout 60', 'dbg screenshot r0-registered',
           'echo ladder papers: the release papers read where they lie on the table, then taken with the reader\'s Take',
           'assert map census', 'assert item chargen statssheet = 0', 'dbg interact ref 172859 walk path',
           'waitfor line "interact: done" timeout 300', 'waitfor line "interact: done: book opened" timeout 1']

    def test_the_model_finds_the_dev4_failure(self):
        self.assertEqual(run_papers(self.OLD), 'waitfor line "interact: done: book opened" timeout 1: timed out')

    def test_the_segment_waits_for_the_script_and_opens_the_book(self):
        part = papers_part(expand(SEGMENTS[2], ('Barbarian', 'charioteer')))
        self.assertEqual(run_papers(part), 'passed')
        # a slower script still within the tries; one that never lays them ends the loop, bounded
        self.assertEqual(run_papers(part, box_after=9.0), 'passed')
        self.assertEqual(run_papers(part, box_after=1000.0),
                         'end: interact: done: book opened not seen after 8 tries')
        # the use is never right after the review: a sleep comes first in its loop, and nothing enables the papers
        use = part.index('dbg interact ref 172859 walk path')
        self.assertEqual(part[use - 1], 'sleep 2')
        self.assertTrue(UNTIL.match(part[use - 2]), part[use - 2])
        for s in part:
            self.assertNotRegex(s.lower(), r'enable|aw_mwscript|->', s)

    def test_a_try_before_the_papers_then_the_book_passes_the_stage(self):
        lines = make_log(run_steps(*HORS))
        at = next(k for k, x in enumerate(lines) if x.startswith('interact: done: book opened'))
        lines[at:at] = [PAPERS_MISSING,
                        'batch r0 step 60/99 completed in 0.2 s: try 1/8: waitfor line "interact: done" timeout 300',
                        'batch r0 step 61/99 completed in 0.0 s: try 1/8: end (false after try 1 of 8, again: map '
                        'census, scene census, screen game, in play)',
                        'batch r0 step 58/99 completed in 2.0 s: try 2/8: sleep 2']
        v = ql.verdict(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))


class CompleteRestartIsANewGame(unittest.TestCase):
    """The library's rule: a quick save needs a New Game or a load first; dbg completegamerestart is a New Game (every
    reset New Game makes, then the new game), so the entry that starts on the debug map and quick saves after it is
    accepted, and god mode turned on before it is turned off by it."""

    def test_quicksave_after_the_restart(self):
        start = {'kind': 'map', 'map': 'seyda'}
        self.assertEqual(ml.quicksave_character_problems('x', ['dbg completegamerestart skipintro', 'aw_quicksave'],
                                                         start), [])
        self.assertEqual(ml.quicksave_character_problems('x', ['dbg completegamerestart', 'aw_quicksave'], start), [])
        self.assertTrue(ml.quicksave_character_problems('x', ['aw_quicksave'], start))

    def test_god_mode_before_the_restart_is_lost(self):
        self.assertTrue(ml.god_reset_problems('x', ['dbg god on', 'dbg completegamerestart skipintro']))
        self.assertEqual(ml.god_reset_problems('x', ['dbg completegamerestart skipintro', 'dbg god on']), [])

    def test_the_library_accepts_rung_zero(self):
        lib = ml.Library(ROOT)
        problems = [p for p in lib.check() if 'restart' in p]
        self.assertEqual(problems, [])
        for name in (ENTRY,) + SEGMENTS:
            self.assertIsNotNone(lib.get(name), name)
        self.assertEqual(lib.get(ENTRY)['header']['saves'], ['seyda_released'])
        self.assertEqual([lib.get(s)['header'].get('args') for s in SEGMENTS],
                         [['NAME'], ['RACE'], ['CLASS', 'SIGN'], None])


if __name__ == '__main__':
    unittest.main()
