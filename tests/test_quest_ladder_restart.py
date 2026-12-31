# SPDX-License-Identifier: GPL-3.0-only
"""Rung 0 of the main quest in the quest run's verdict (tools/quest_ladder.py, quests/main/opening_restart_to_seyda;
OPENING-PLAYED-FROM-RESTART-75).

The logs here are made: the entry's own steps and its four segments' (tests/macros/quests/main/seg_restart_*.awdbg,
its calls expanded with their words as the executor expands them), each printed as the script executor prints a
completed step, with the lines the game prints while it runs (dbg completegamerestart, the intro's speech lines, dbg
charactermenu, dbg interact, dbg reader, dbg autodialogue and the Event lines of dbg events) in the forms of the
engine's sources (aw_loadfail.c, aw_intro.c, aw_charmenu_rules.c, aw_interact.c, aw_reader.c, aw_autodial_rules.c,
aw_events.c). The ship's guard, who leads the player up the hold's stairs, is a model of his own (Guard). The run as Hors (Nord, Barbarian, the Steed) passes, and so does the same run with another character's
words; a character window that fails, a missing greeting and a run that stops at the ship fail at the stage named.
The kept stage's quick save and load are the console wrappers (mechanics/saves/console_quicksave, console_quickload;
DBG-SAVE-LOAD-CONSOLE-75): their if and else run as the executor runs them (aw_exec.c), the dbg forms on an image
that prints "Console saves:" (aw_save.c save_status, aw_savecmd.c) and the older commands on one that does not; both
pass.
Beside the made logs, the v0.0.76-dev2 run's own log, cut to the lines the verdict reads (Dev2RunTests,
QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76): the whole opening passes on it, and without the papers', the dagger's or the
ring's script lines after their use, or with another outcome of the barrel's use, it fails at that stage.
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
UNTIL = re.compile(r'^until line "([^"]*)" tries (\d+)$')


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


def use_on(what):
    """The use itself, before its effects and its done line (aw_interact.c: "interact: use on LABEL: the focus is it
    (...), N from the eye; the use key's command")."""
    return 'interact: use on %s: the focus is it (an item, plant or object), 30 from the eye; the use key\'s command' % (
        what.split(' (')[0])


INTERACTS = {
    'chargen_shipdoor': ('door used', 'chargen_shipdoor, the hatch', 'map prison, cell Imperial Prison Ship'),
    '113893': ('door used', 'chargen door (reference 113893)', 'map seyda, cell -2,-9'),
    '"chargen class"': ('failed: nothing happened', 'chargen class (reference 172857)', 'map census'),
    '172859': ('book opened', 'chargen statssheet (reference 172859)', 'map census'),
    '172860': ('door opened', 'chargen door hall (reference 172860)', 'map census'),
    '119577': ('item taken', 'chargen dagger (reference 119577)', 'map census'),
    '119665': ('door used', 'chargen_door_back (reference 119665)', 'map census'),
    # QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76: the barrel's use is the opening's own rule (aw_opening.c AW_OpeningUse),
    # the ring taken at the use and its script's box the use's outcome
    '172851': ('message box', 'chargen barrel fatigue (reference 172851)', 'map seyda, cell -2,-9'),
    '113889': ('door used', 'chargen captain door (reference 113889)', 'map seyda, cell -2,-9'),
    '172858': ('dialogue opened', 'chargen captain (reference 172858)', 'map census'),
    '119659': ('door used', 'chargen exit door (reference 119659)', 'map census'),
}
TAKEN = {'172859': 'chargen statssheet', '119577': 'chargen dagger', '172851': 'ring_keley'}
# what the things' own scripts print after the use (Morrowind.esm: CharGenDagger's OnActivate box, then its Activate;
# the ring carried, then CharGen_ring_keley's OnPCAdd box; CharGenStatsSheet's OnPCAdd box once the reader's Take has
# taken the papers), in the forms of aw_events.c
USE_LINES = {
    '119577': ['Event: Message box (by script CharGenDagger on reference 119577; buttons 1: [Ok]; at map census; text: '
               'To equip the dagger: Open your inventory (I))',
               'Event: Item added (id: chargen dagger, count 1, now 1)'],
    '172851': ['Event: Item added (id: ring_keley, count 1, now 1)',
               'Event: Message box (by global script CharGen_ring_keley; buttons 1: [Ok]; at map seyda, cell -2,-9; '
               'text: You now have a magic menu: your powers, spells and magic items.)'],
}
PAPERS_BOX = ('Event: Message box (by script CharGenStatsSheet on reference 172859; buttons 1: [Ok]; at map census; '
              'text: You now have an inventory. Open it (I))')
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
        out = [use_on(what)] + USE_LINES.get(key, []) + [ix(outcome, what, place)]
    elif text == 'dbg reader status':
        out = ['reader: open: "Release Identification" (chargen statssheet, reference 172859), page 1 of 1; Take or '
               'Close']
    elif text == 'dbg reader take':   # a placed book read where it lies, taken (aw_reader.c reader_act)
        out = ['Event: Item added (id: chargen statssheet, count 1, now 1)',
               'reader: take: done: "Release Identification" (chargen statssheet, reference 172859) taken', PAPERS_BOX]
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


class Guard:
    """The ship's second guard, who leads the player up the hold's stairs (Morrowind.esm, CharGenWalkNPC;
    engine/aga/src/aw_intro.c): STATE 50 while he leads, waiting where the player is more than 96 from him, 57 on his
    last steps, 60 at the top (185 174 170 in the original's units), where he says chargenwalk2 once the player is within
    50 of him, the height counted, and stands at 70 from then on. A walk to him brings him on, LEADS of them to the top,
    and ends at talking distance; the walk behind him as the crow flies ends below him. SPEAKS: False for a guard who
    never says the line."""
    TOP = (185 / 4, 174 / 4, 170 / 4)
    TALK = 60                       # where a walk to a person ends, from him
    UNDER = (29, 72, -9)            # where the straight walk behind him left the player on 30 December 2026
    LINE = 'Intro speech: chargenwalk2 (3983 ms)'

    def __init__(self, leads=5, speaks=True):
        self.state, self.leads, self.speaks = 50, leads, speaks

    def heard(self, at):
        """The line, when the player stands AT (local) near enough to the guard at the top."""
        far = at if isinstance(at, (int, float)) else sum((p - q) ** 2 for p, q in zip(at, self.TOP)) ** .5
        if self.state != 60 or not self.speaks or far > 50:
            return []
        self.state = 70
        return [self.LINE]

    def follow(self):
        self.leads -= 1
        if self.state < 60:
            self.state = 60 if self.leads <= 0 else 57 if self.leads == 1 else 50

    def lines(self, text):
        """What the game prints for TEXT, a step that has to do with him; None for any other."""
        if text == 'aw_intro_status':
            return ['Intro active 1 / Jiub 50 / guard %d / prompt 0 / unlocked 1 / failed 0' % self.state]
        if text == 'aw_view walk role 2':
            self.state = 60
            return ['Walk to: following role 2.'] + self.heard(self.UNDER)
        m = re.match(r'dbg goto (ref 397568|point (\S+) (\S+) (\S+)) walk path$', text)
        if not m:
            return None
        if m.group(2) is None:
            self.follow()
            out, what = self.heard(self.TALK), 'chargen boat guard 2 (reference 397568)'
        else:
            out, what = self.heard(tuple(float(x) for x in m.groups()[1:])), 'point %s %s %s' % m.groups()[1:]
        return out + ['goto: done: reached: %s; at map prison, Interior, cell "Imperial Prison Ship", local 47 52 43, '
                      'facing S 170; waypoint-assisted; route grid, 4 of 4 points walked, 0 seams, 0 side steps, 0 times '
                      'round' % what]


def make_log(steps, fail=None, silent=(), stop=None, old=False, guard=None):
    """The console log of a run of the entry with STEPS: every step completed in order, unless a window step FAILs
    (its waitfor then times out and the run ends failed) or STOP (a step's text) is where the run is cut off. An if
    (the save wrappers' 'if line') runs as aw_exec.c runs it: its detail "true, then" or "false, else" from the step
    before's lines, the else step "the then part ran: to its end" after a then part, the branch not taken skipped. An
    until loop on a line runs its steps again until the end sees it, its tries at most, then the run ends failed there;
    one on a map is true after its first try. GUARD: the ship's second guard (Guard). OLD: an image without the console
    saves."""
    guard = guard or Guard()
    lines = ['dbgscript %s started: %d steps from awdbg/%s.awdbg' % (ENTRY, len(steps), ENTRY)]
    n = len(steps)
    # blocks: ['if', part] with part 'then' (its then part runs), 'to-else' (the then part skipped up to the else),
    # 'else' (the else part runs), 'skip' (the then part ran: the else part skipped up to the end) or 'dead' (an if in a
    # skipped part); ['until', its step, the line or None, its tries, this try]
    prev, blocks, i = [], [], 0

    def step(state, text, detail='', secs='0.2'):
        tried = next((b[4] for b in reversed(blocks) if b[0] == 'until'), 1)
        most = next((b[3] for b in reversed(blocks) if b[0] == 'until'), 1)
        lines.append('batch r0 step %d/%d %s in %s s: %s%s%s' % (
            i + 1, n, state, secs, 'try %d/%d: ' % (tried, most) if tried > 1 else '', text,
            ' (%s)' % detail if detail else ''))

    while i < n:
        text = steps[i]
        skipped = any(b[0] == 'if' and b[1] not in ('then', 'else') for b in blocks)
        if text.startswith('if line '):
            if skipped:
                blocks.append(['if', 'dead'])
                step('skipped', text, secs='0.0')
            else:
                ok = any(shlex.split(text[len('if line '):])[0] in x for x in prev)
                step('completed', text, 'true, then' if ok else 'false, else')
                blocks.append(['if', 'then' if ok else 'to-else'])
        elif text == 'else' and blocks and blocks[-1][0] == 'if':
            if blocks[-1][1] == 'then':
                step('completed', text, 'the then part ran: to its end')
                blocks[-1][1] = 'skip'
            else:
                step('skipped', text, secs='0.0')
                blocks[-1][1] = 'else' if blocks[-1][1] == 'to-else' else 'dead'
        elif text == 'end' and blocks and blocks[-1][0] == 'if':
            step('skipped' if blocks[-1][1] == 'dead' else 'completed', text)
            blocks.pop()
        elif skipped:
            step('skipped', text, secs='0.0')
        elif text.startswith('until '):
            m = UNTIL.match(text)
            step('completed', text, 'up to %s tries' % text.split()[-1])
            blocks.append(['until', i, m.group(1) if m else None, int(text.split()[-1]), 1])
        elif text == 'end' and blocks:
            _, start, line, most, tried = blocks[-1]
            if line is None or any(line in x for x in prev):
                step('completed', text, 'true after %d of %d tries: map prison' % (tried, most))
                blocks.pop()
            elif tried >= most:
                step('failed', text, '%s: not true after %d tries: map prison' % (steps[start], most))
                lines.append('dbgscript %s done: failed at step %d of %d' % (ENTRY, i + 1, n))
                return lines
            else:
                step('completed', text, 'false after try %d of %d, again: map prison' % (tried, most))
                blocks[-1][4] += 1
                prev, i = [], start + 1
                continue
        else:
            mine = guard.lines(text)
            unheard = text.startswith('waitfor line "Intro speech: chargenwalk2"') and guard.state != 70
            out = [] if unheard else (mine or []) + ([] if mine and text != 'aw_intro_status' else
                                                     game(text, fail, silent, old))
            lines += out
            if out or not text.startswith(('waitfor ', 'assert ')):   # one of these true at once cuts no look-back
                prev = out
            failed = unheard or (fail and text.startswith('waitfor line "charactermenu: %s' % fail[0]))
            step('timed-out' if failed else 'completed', text)
            if failed:
                lines.append('dbgscript %s done: failed at step %d of %d' % (ENTRY, i + 1, n))
                return lines
        if stop and text == stop:
            return lines
        i += 1
    lines.append('dbgscript %s done: completed %d steps in 900 s' % (ENTRY, n))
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
                                 [SEGMENTS[3]], ['mechanics/saves/equiv_point', 'released'],
                                 ['mechanics/saves/console_quicksave'], ['mechanics/saves/console_quickload'],
                                 ['mechanics/saves/equiv_final', 'released']])   # the point: one echo line each
        self.assertEqual(run_steps(*HORS), expand(ENTRY))
        # nothing given, set or teleported: no preset character, no console map change, no teleport of the goto (its
        # walks only)
        for s in expand(ENTRY):
            self.assertNotRegex(s, r'^(?:dbg aw |aw_debug_|map |coc |dbg tp |.*->)', s)
            if s.startswith(('dbg interact ', 'dbg goto ')):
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

    def ran(self, lines, *starts):
        """The steps of LINES that ran and begin with one of STARTS, in order, without their details."""
        found = (re.match(r'batch r0 step \d+/\d+ completed in \S+ s: (?:try \d+/\d+: )?(.*?)(?: \(.*\))?$', x)
                 for x in lines)
        return [m.group(1) for m in found if m and m.group(1).startswith(starts)]

    def test_the_ship_guard_is_followed_up_the_stairs_until_his_second_line(self):
        person, spot = 'dbg goto ref 397568 walk path', 'dbg goto point 47 52 43 walk path'
        lines = make_log(run_steps(*HORS), guard=Guard(leads=5))
        self.assertEqual(self.verdict(lines).result(), 'PASS')
        # to the guard while he leads, to the spot beside his last place only once he stands there; then the hatch
        self.assertEqual(self.ran(lines, 'dbg goto ', 'dbg interact chargen_shipdoor'),
                         [person] * 5 + [spot, 'dbg interact chargen_shipdoor walk path'])
        self.assertFalse(self.ran(lines, 'aw_view walk role'))
        # his line comes while that walk is waited for, before its done line, and the loop ends in the same try: by his
        # state, read after the walk, never by a line that an inner step's wait may already have passed
        said, use = lines.index(Guard.LINE), next(i for i, x in enumerate(lines) if x.startswith('interact: '))
        ends = [x for x in lines[said:use] if re.search(r': (?:try \d+/\d+: )?end \((?:true|false)', x)]
        self.assertEqual(len(ends), 1, ends)
        self.assertIn('end (true after 6 of 90 tries', ends[0])
        # the spot hears him from the upper deck; below him, where the straight walk ended, nobody does
        far = [sum((p - q) ** 2 for p, q in zip(at, Guard.TOP)) ** .5 for at in ((47, 52, 43), Guard.UNDER)]
        self.assertLess(far[0], 10)
        self.assertGreater(far[1], 50)
        # a guard slower on his way is followed as long
        self.assertEqual(self.verdict(make_log(run_steps(*HORS), guard=Guard(leads=60))).result(), 'PASS')

    def test_a_guard_who_never_says_his_line_stops_the_run_on_the_ship(self):
        lines = make_log(run_steps(*HORS), guard=Guard(speaks=False))
        v = self.verdict(lines)
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('hatch', v.result_line())
        self.assertIn('until line "/ guard 70 /" tries 90: not true after 90 tries', v.result_line())
        self.assertFalse(self.ran(lines, 'dbg interact chargen_shipdoor'))

    def test_the_straight_walk_behind_the_guard_never_hears_him(self):
        # the form up to v0.0.77, as it stopped on 30 December 2026: the model stops it at the same step
        steps = run_steps(*HORS)
        a = steps.index('until line "/ guard 70 /" tries 90')
        z = steps.index('until map seyda tries 3')
        old = steps[:a] + ['aw_view walk role 2', 'waitfor line "Intro speech: chargenwalk2" timeout 180',
                           'aw_view walk off'] + steps[z:]
        lines = make_log(old)
        self.assertIn('timed-out', lines[-2])
        self.assertIn('waitfor line "Intro speech: chargenwalk2" timeout 180', lines[-2])
        self.assertEqual(self.verdict(lines).result(), 'FAIL')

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


# QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76: the v0.0.76-dev2 run of rung 0 (the v0.0.76-dev2 image at 32 MB Fast), its
# console log cut to the macro's run and to the lines the verdict reads, verbatim but for trailing spaces:
# 3007 lines to 361, cut so that the verdict reads it line for line as it reads the whole log, under this ladder and
# the one before it. Every use's start, use and done lines and every Event line are kept whole. The run played all 167
# steps; at the courtyard barrel (chargen barrel fatigue, reference 172851; map seyda, Exterior, cell -2,-9, Bitter
# Coast Region / Seyda Neen, local 112 -70 56, global -10812 -71960 226, facing N 017, tilt 46) the use was the
# opening's own rule: the ring added at the use, CharGen_ring_keley's box, and the use's done line "message box". Up to
# v0.0.76-dev3 the ring stage wanted the done outcome "item taken" and failed the run there (evidence step 6), so a
# batch skipped every rung after it.
DEV2_RUN = """\
dbgscript quests/main/opening_restart_to_seyda.awdbg started: 167 steps from AWCTL:awdbg/quests/main/opening_restart_to_seyda.awdbg
batch dbgs1-1 step 1/51 completed in 0.000 s: echo ladder start: a new game from its very start: every reset New Game makes, then the prison ship at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 2/51 completed in 0.000 s: dbg events on journal quest topic item faction death box dialogue attack at quests/main/opening_restart_to_seyda.awdbg:30
dbg completegamerestart: the running game ended; Hunk 426336 bytes low, 0 high; New Game follows (intro skipped).
batch dbgs1-1 step 3/51 completed in 0.000 s: dbg completegamerestart skipintro at quests/main/opening_restart_to_seyda.awdbg:30
Ship intro started: original name/escort script adapter.
dbg completegamerestart: new game started (intro skipped)
Event: Item added (id: common_shirt_01, count 1, now 1)
Event: Item added (id: common_shoes_01, count 1, now 1)
Event: Item added (id: common_pants_01, count 1, now 1)
batch dbgs1-1 step 4/51 completed in 0.216 s: waitfor line "dbg completegamerestart: new game started" timeout 300 (map prison, scene prison, screen game, not in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 5/51 completed in 1.227 s: waitfor map prison timeout 120 (map prison, scene prison, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
Intro speech: chargenname1 (6543 ms)
batch dbgs1-1 step 6/51 completed in 1.067 s: waitfor loaded timeout 300 (map prison, scene prison, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 7/51 completed in 0.000 s: assert map prison (map prison, scene prison, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 8/51 completed in 0.000 s: assert journal A1_1_FindSpymaster = 0 (journal A1_1_FindSpymaster: stage 0) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 9/51 completed in 0.000 s: assert health > 0 (health 40 of 40) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 10/51 completed in 0.000 s: dbg screenshot r0-ship at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 11/51 completed in 0.000 s: echo ladder name: the name typed at Jiub's question, then the guard's movement hint closed at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 12/51 completed in 0.000 s: dbg charactermenu name Hors at quests/main/opening_restart_to_seyda.awdbg:30
charactermenu: name Hors: done (the name entry took it)
batch dbgs1-1 step 13/51 completed in 4.894 s: waitfor line "charactermenu: name Hors: done" timeout 330 (map prison, scene prison, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 14/51 completed in 0.000 s: dbg charactermenu ok at quests/main/opening_restart_to_seyda.awdbg:30
Intro speech: chargenname2 (8110 ms)
Intro speech: chargenname3 (2912 ms)
Intro speech: chargenwalk1 (2990 ms)
charactermenu: ok: done (the movement hint closed)
batch dbgs1-1 step 15/51 completed in 34.678 s: waitfor line "charactermenu: ok: done" timeout 330 (map prison, scene prison, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 16/51 completed in 0.000 s: echo ladder hatch: leg 1 of 1, behind the guard to the hold, then up through the hatch onto the deck at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 17/51 completed in 0.000 s: aw_view walk role 2 at quests/main/opening_restart_to_seyda.awdbg:30
Intro speech: chargenname4 (2259 ms)
Intro speech: chargenwalk2 (3983 ms)
batch dbgs1-1 step 18/51 completed in 37.461 s: waitfor line "Intro speech: chargenwalk2" timeout 180 (map prison, scene prison, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 19/51 completed in 0.000 s: aw_view walk off at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 20/51 completed in 0.000 s: until map seyda tries 3 (up to 3 tries) at quests/main/opening_restart_to_seyda.awdbg:30
interact: start: door chargen_shipdoor, reference 397569, base game, map prison (Interior) at 20 -7 84; by walk over the path grid
batch dbgs1-1 step 21/51 completed in 0.000 s: dbg interact chargen_shipdoor walk path at quests/main/opening_restart_to_seyda.awdbg:30
Event: Message box (by script CharGenCustomsDoor on reference 397569; buttons 1: [Ok]; at map prison, Interior, cell "Imperial Prison Ship", local 37 53 43, facing S 166 P:0; text: Look up at the hatch and press E to open it. E activates objects and people you are looking at.)
batch dbgs1-1 event messagebox: handler quests/main/seg_box_ok.awdbg
Event: Message box button (by script CharGenCustomsDoor on reference 397569; pressed 1 of 1: [Ok]; at map prison, Interior, cell "Imperial Prison Ship", local 37 53 43, facing S 167 P:0)
interact: use on chargen_shipdoor: the focus is it (a load door), 39 from the eye; the use key's command
interact: done: door used: chargen_shipdoor (reference 397569); at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 695 -486 74, global -8481 -73626 297, facing NE 045 P:0; waypoint-assisted; route grid, 11 of 11 points walked, 0 seams, 13 side steps, 1 time round, local route: 1 plan (13 probes, 1 frames with the keys let go), 0 re-plans, 0 failed approaches remembered, 1 message box waited for, 2 refusals where the player stood (1 recovered)
batch dbgs1-1 step 22/51 completed in 31.277 s: waitfor line "interact: done" timeout 600 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 23/51 completed in 1.002 s: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 24/51 completed in 1.243 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 25/51 completed in 0.000 s: end (true after 1 of 3 tries: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 26/51 completed in 1.065 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 27/51 completed in 1.009 s: waitfor map seyda timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 28/51 completed in 0.000 s: assert map seyda (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:30
batch dbgs1-1 step 29/51 completed in 0.000 s: echo ladder race: down the plank to the dock guard, his greeting, the race window worked at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 30/51 completed in 0.000 s: aw_view walk 661.9 -402.3 at quests/main/opening_restart_to_seyda.awdbg:31
Intro speech: chargenboat1 (4087 ms)
batch dbgs1-1 step 31/51 completed in 3.400 s: waitfor line "Walk to: reached." timeout 60 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 32/51 completed in 0.000 s: aw_view walk 587.0 -354.1 at quests/main/opening_restart_to_seyda.awdbg:31
Intro speech: chargendock1 (3930 ms)
batch dbgs1-1 step 33/51 completed in 5.116 s: waitfor line "Intro speech: chargendock1" timeout 90 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 34/51 completed in 0.000 s: aw_view walk off at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 35/51 completed in 0.000 s: dbg charactermenu race Nord at quests/main/opening_restart_to_seyda.awdbg:31
charactermenu: race Nord: done (the race window took it)
batch dbgs1-1 step 36/51 completed in 3.891 s: waitfor line "charactermenu: race Nord: done" timeout 330 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 37/51 completed in 0.000 s: waitfor screen game timeout 60 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 38/51 completed in 0.000 s: dbg screenshot r0-race-taken at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 39/51 completed in 0.000 s: echo ladder office: leg 1 of 1, the dock guard to his post, then up the pier into the census office at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 40/51 completed in 0.000 s: until line "failed 0 done 1" tries 99 (up to 99 tries) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.010 s: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: end (false after try 1 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
Intro speech: chargendock2 (5681 ms)
batch dbgs1-1 step 41/51 completed in 1.008 s: try 2/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 2/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 2/99: end (false after try 2 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.001 s: try 3/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 3/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 3/99: end (false after try 3 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.008 s: try 4/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 4/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 4/99: end (false after try 4 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.014 s: try 5/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 5/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 5/99: end (false after try 5 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.015 s: try 6/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 6/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 6/99: end (false after try 6 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.003 s: try 7/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 7/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 7/99: end (false after try 7 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.004 s: try 8/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 8/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 8/99: end (false after try 8 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.023 s: try 9/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 9/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 9/99: end (false after try 9 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.017 s: try 10/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 10/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 10/99: end (false after try 10 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.011 s: try 11/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 11/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 11/99: end (false after try 11 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.004 s: try 12/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 12/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 12/99: end (false after try 12 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.010 s: try 13/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 13/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 13/99: end (false after try 13 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.020 s: try 14/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 14/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 14/99: end (false after try 14 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.042 s: try 15/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 15/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 15/99: end (false after try 15 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.009 s: try 16/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 16/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 16/99: end (false after try 16 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.013 s: try 17/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 17/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 17/99: end (false after try 17 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.024 s: try 18/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 18/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 18/99: end (false after try 18 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.018 s: try 19/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 19/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 19/99: end (false after try 19 of 99, again: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 41/51 completed in 1.030 s: try 20/99: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 42/51 completed in 0.000 s: try 20/99: aw_intro_status at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 43/51 completed in 0.000 s: try 20/99: end (true after 20 of 99 tries: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 44/51 completed in 0.000 s: until map census tries 3 (up to 3 tries) at quests/main/opening_restart_to_seyda.awdbg:31
interact: start: door chargen customs door, reference 113893, base game, Exterior cell -2,-9 at global -9978 -72344 248; by walk over the path grid
batch dbgs1-1 step 45/51 completed in 0.000 s: dbg interact ref 113893 walk path at quests/main/opening_restart_to_seyda.awdbg:31
interact: use on chargen customs door: the focus is it (a load door), 15 from the eye; the use key's command
interact: done: door used: chargen customs door (reference 113893); at map census, Interior, cell "Seyda Neen, Census and Excise Office", local -12 -33 64, facing E 090 P:0; waypoint-assisted; route grid, 4 of 4 points walked, 0 seams, 0 side steps, 0 times round, local route: 2 plans (237 probes, 16 frames with the keys let go), 0 re-plans, 0 failed approaches remembered, 2 refusals where the player stood (1 recovered)
batch dbgs1-1 step 46/51 completed in 16.341 s: waitfor line "interact: done" timeout 600 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 47/51 completed in 1.035 s: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 48/51 completed in 1.023 s: waitfor loaded timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 49/51 completed in 0.000 s: end (true after 1 of 3 tries: map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 50/51 completed in 1.003 s: waitfor loaded timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-1 step 51/51 completed in 1.015 s: waitfor map census timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:31
batch dbgs1-2 step 1/31 completed in 0.000 s: echo ladder register: the clerk's registration: the class from the list, the birthsign, the review accepted at quests/main/opening_restart_to_seyda.awdbg:32
interact: start: person chargen class, reference 119636, base game, map census (Interior) at 61 -28 53; by walk over the path grid
batch dbgs1-2 step 2/31 completed in 0.000 s: dbg interact "chargen class" walk path at quests/main/opening_restart_to_seyda.awdbg:32
interact: use on chargen class: the focus is it (a person or creature), 46 from the eye; the use key's command
interact: done: failed: nothing happened: chargen class no window, other scene, item, mover, door, notice or magic effect on the player changed in 4 s after the use (the game's time: 139 frames, each at most 0.1 s of it; 4.1 s by the clock); at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 7 -32 64, facing E 084 P:8; full gameplay; route local, local route: 1 plan (55 probes, 4 frames with the keys let go), 0 re-plans, 0 failed approaches remembered
batch dbgs1-2 step 3/31 completed in 5.233 s: waitfor line "interact: done" timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 4/31 completed in 0.000 s: dbg charactermenu class Barbarian at quests/main/opening_restart_to_seyda.awdbg:32
charactermenu: class Barbarian: done (the class step took it)
batch dbgs1-2 step 5/31 completed in 5.554 s: waitfor line "charactermenu: class Barbarian: done" timeout 330 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 6/31 completed in 0.000 s: dbg charactermenu sign charioteer at quests/main/opening_restart_to_seyda.awdbg:32
charactermenu: sign charioteer: done (the birthsign window took it)
batch dbgs1-2 step 7/31 completed in 8.127 s: waitfor line "charactermenu: sign charioteer: done" timeout 330 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 8/31 completed in 0.000 s: dbg charactermenu review at quests/main/opening_restart_to_seyda.awdbg:32
charactermenu: review: done (the review took the character)
batch dbgs1-2 step 9/31 completed in 6.170 s: waitfor line "charactermenu: review: done" timeout 330 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 10/31 completed in 0.000 s: waitfor screen game timeout 60 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 11/31 completed in 0.000 s: dbg screenshot r0-registered at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 12/31 completed in 0.000 s: echo ladder papers: the release papers read where they lie on the table, then taken with the reader's Take at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 13/31 completed in 0.000 s: assert map census (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 14/31 completed in 0.000 s: assert item chargen statssheet = 0 (item chargen statssheet: 0 carried) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 15/31 completed in 0.000 s: until line "interact: done: book opened" tries 8 (up to 8 tries) at quests/main/opening_restart_to_seyda.awdbg:32
Event: Message box (by script CharGenClassNPC on reference 119636; buttons 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 7 -32 64, facing E 084 P:8; text: Your papers are filled in.  View your character (P)  )
batch dbgs1-2 event messagebox: handler quests/main/seg_box_ok.awdbg
Event: Message box button (by script CharGenClassNPC on reference 119636; pressed 1 of 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 7 -32 64, facing E 084 P:8)
batch dbgs1-2 step 16/31 completed in 2.014 s: sleep 2 at quests/main/opening_restart_to_seyda.awdbg:32
interact: start: item chargen statssheet, reference 172859, base game, map census (Interior) at 37 -46 65; by walk over the path grid
batch dbgs1-2 step 17/31 completed in 0.000 s: dbg interact ref 172859 walk path at quests/main/opening_restart_to_seyda.awdbg:32
interact: use on chargen statssheet: the focus is it (an item, plant or object), 28 from the eye; the use key's command
interact: done: book opened: chargen statssheet (reference 172859); at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 15 -36 64, facing SE 115 P:34; full gameplay; route local, local route: 1 plan (16 probes, 2 frames with the keys let go), 0 re-plans, 0 failed approaches remembered
batch dbgs1-2 step 18/31 completed in 0.796 s: waitfor line "interact: done" timeout 300 (map census, scene census, screen book, not in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 19/31 completed in 0.000 s: end (true after 1 of 8 tries: map census, scene census, screen book, not in play) at quests/main/opening_restart_to_seyda.awdbg:32
reader: open: "Release Identification" (chargen statssheet, reference 172859), page 1 of 1; Take or Close
batch dbgs1-2 step 20/31 completed in 0.000 s: dbg reader status at quests/main/opening_restart_to_seyda.awdbg:32
Event: Item added (id: chargen statssheet, count 1, now 1)
reader: take: done: "Release Identification" (chargen statssheet, reference 172859) taken
batch dbgs1-2 step 21/31 completed in 0.000 s: dbg reader take at quests/main/opening_restart_to_seyda.awdbg:32
Event: Message box (by script CharGenStatsSheet on reference 172859; buttons 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 15 -36 64, facing SE 115 P:34; text: You now have an inventory.  Open it (I) Equip or use an item (E) or (Enter)  )
batch dbgs1-2 step 22/31 completed in 0.000 s: waitfor line "reader: take: done" timeout 10 (map census, scene census, screen messagebox, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 23/31 completed in 0.000 s: waitfor item chargen statssheet = 1 timeout 10 (item chargen statssheet: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 24/31 completed in 0.000 s: echo ladder hall: leg 1 of 1, the hall guard's door, opened once the papers are carried at quests/main/opening_restart_to_seyda.awdbg:32
interact: start: door chargen door hall, reference 172860, base game, map census (Interior) at 65 64 47; by walk over the path grid
batch dbgs1-2 step 25/31 completed in 0.000 s: dbg interact ref 172860 walk path at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 event messagebox: handler quests/main/seg_box_ok.awdbg
Event: Message box button (by script CharGenStatsSheet on reference 172859; pressed 1 of 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 15 -36 64, facing SE 115 P:34)
Event: Message box (by script CharGenClassNPC on reference 119636; buttons 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 19 -29 64, facing NE 035 P:0; text: Read your papers (E) Then choose Take to pick them up.  )
Event: Message box button (by script CharGenClassNPC on reference 119636; pressed 1 of 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 19 -29 64, facing NE 035 P:0)
interact: use on chargen door hall: the focus is it (a hinged door), 45 from the eye, the crosshair on the door at position 2 of 12; the use key's command
interact: done: door opened: chargen door hall (reference 172860); at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 58 35 64, facing N 359 P:0; full gameplay; route local, local route: 1 plan (102 probes, 7 frames with the keys let go), 0 re-plans, 0 failed approaches remembered, 1 message box waited for, 1 point left out by the plan (not walked)
batch dbgs1-2 step 26/31 completed in 2.003 s: waitfor line "interact: done" timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 27/31 completed in 0.000 s: echo ladder dagger: the iron dagger on the back room's table, taken at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 28/31 completed in 0.000 s: assert map census (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
interact: start: item chargen dagger, reference 119577, base game, map census (Interior) at 130 177 67; by walk over the path grid
batch dbgs1-2 step 29/31 completed in 0.000 s: dbg interact ref 119577 walk path at quests/main/opening_restart_to_seyda.awdbg:32
Event: Message box (by script CharGenStuffRoom on reference 172861; buttons 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 73 210 64, facing E 085 P:0; text: You should learn how to do combat. Pick up the dagger on the table by activating it with E.)
batch dbgs1-2 event messagebox: handler quests/main/seg_box_ok.awdbg
Event: Message box button (by script CharGenStuffRoom on reference 172861; pressed 1 of 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 73 210 64, facing E 085 P:0)
interact: use on chargen dagger: the focus is it (an item, plant or object), 32 from the eye, found by the orbit at stand 1 of ring 1, standing, the near corner; the use key's command
Event: Message box (by script CharGenDagger on reference 119577; buttons 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 109 197 64, facing SE 136 P:28; text: To equip the dagger:  Open your inventory (I) Select the dagger (E) or (Enter) (or double-click it)  Ready or sheathe it (F)  )
Event: Item added (id: chargen dagger, count 1, now 1)
batch dbgs1-2 event messagebox: handler quests/main/seg_box_ok.awdbg
interact: done: item taken: chargen dagger (chargen dagger carried 1, was 0); also message box, notice: Picked up Iron Dagger.; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 109 197 64, facing SE 136 P:28; full gameplay; route local, local route: 1 plan (521 probes, 32 frames with the keys let go), 0 re-plans, 0 failed approaches remembered, 1 message box waited for, orbit: the focus at stand 1 of ring 1, standing, the near corner after 3 crosshair positions
Event: Message box button (by script CharGenDagger on reference 119577; pressed 1 of 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 109 197 64, facing SE 136 P:28)
batch dbgs1-2 step 30/31 completed in 5.997 s: waitfor line "interact: done" timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-2 step 31/31 completed in 0.000 s: waitfor line "interact: done: item taken" timeout 1 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:32
batch dbgs1-3 step 1/58 completed in 0.000 s: echo ladder yard: leg 1 of 1, out of the back room into the courtyard at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 2/58 completed in 0.000 s: until map seyda tries 3 (up to 3 tries) at quests/main/opening_restart_to_seyda.awdbg:33
interact: start: door chargen door exit, reference 119665, base game, map census (Interior) at 200 227 76; by walk over the path grid
batch dbgs1-3 step 3/58 completed in 0.000 s: dbg interact ref 119665 walk path at quests/main/opening_restart_to_seyda.awdbg:33
interact: use on chargen door exit: the focus is it (a load door), 25 from the eye; the use key's command
interact: done: door used: chargen door exit (reference 119665); at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 51 -151 61, global -11056 -72286 247, facing NW 315 P:0; full gameplay; route local, local route: 1 plan (100 probes, 7 frames with the keys let go), 0 re-plans, 0 failed approaches remembered
batch dbgs1-3 step 4/58 completed in 7.167 s: waitfor line "interact: done" timeout 600 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 5/58 completed in 1.034 s: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 6/58 completed in 1.021 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 7/58 completed in 0.000 s: end (true after 1 of 3 tries: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 8/58 completed in 1.044 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 9/58 completed in 1.014 s: waitfor map seyda timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 10/58 completed in 0.000 s: echo ladder ring: Fargoth's ring, the Engraved Ring of Healing, taken from the courtyard barrel at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 11/58 completed in 0.000 s: assert map seyda (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 12/58 completed in 0.000 s: assert item ring_keley = 0 (item ring_keley: 0 carried) at quests/main/opening_restart_to_seyda.awdbg:33
interact: start: container chargen barrel fatigue, reference 172851, base game, Exterior cell -2,-9 at global -10781 -71863 185; by walk over the path grid
batch dbgs1-3 step 13/58 completed in 0.000 s: dbg interact ref 172851 walk path at quests/main/opening_restart_to_seyda.awdbg:33
Event: Message box (by script CharGenFatigueBarrel on reference 172851; buttons 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 71 -129 60, global -10976 -72196 242, facing NE 039 P:0; text: You now have a map. It shows where you are and your facing.  Open it (M)  )
batch dbgs1-3 event messagebox: handler quests/main/seg_box_ok.awdbg
Event: Message box button (by script CharGenFatigueBarrel on reference 172851; pressed 1 of 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 71 -129 60, global -10976 -72196 242, facing NE 039 P:0)
interact: use on chargen barrel fatigue: the focus is it (the opening's own object, which the use key asks first), 37 from the eye; the use key's command
Event: Item added (id: ring_keley, count 1, now 1)
Event: Message box (by global script CharGen_ring_keley; buttons 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 112 -70 56, global -10812 -71960 226, facing N 017 P:46; text: You now have a magic menu: your powers, spells and magic items. Choose your active magic there.  Open it (O)  )
batch dbgs1-3 event messagebox: handler quests/main/seg_box_ok.awdbg
interact: done: message box: chargen barrel fatigue (reference 172851); at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 112 -70 56, global -10812 -71960 226, facing N 017 P:46; full gameplay; route local, local route: 1 plan (178 probes, 11 frames with the keys let go), 0 re-plans, 0 failed approaches remembered, 1 message box waited for
Event: Message box button (by global script CharGen_ring_keley; pressed 1 of 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 112 -70 56, global -10812 -71960 226, facing N 017 P:46)
Event: Message box (by global script CharGen_ring_keley; buttons 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 112 -70 56, global -10812 -71960 226, facing N 017 P:46; text: Press R to ready your Active Magic, then click to cast.)
Event: Message box button (by global script CharGen_ring_keley; pressed 1 of 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 112 -70 56, global -10812 -71960 226, facing N 017 P:46)
batch dbgs1-3 step 14/58 completed in 1.840 s: waitfor line "interact: done" timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 15/58 completed in 0.000 s: waitfor item ring_keley = 1 timeout 10 (item ring_keley: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 16/58 completed in 0.000 s: echo ladder captain: leg 1 of 1, the captain's door back into the census office at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 17/58 completed in 0.000 s: until map census tries 3 (up to 3 tries) at quests/main/opening_restart_to_seyda.awdbg:33
interact: start: door chargen door captain, reference 113889, base game, Exterior cell -2,-9 at global -10659 -71945 273; by walk over the path grid
batch dbgs1-3 step 18/58 completed in 0.000 s: dbg interact ref 113889 walk path at quests/main/opening_restart_to_seyda.awdbg:33
interact: use on chargen door captain: the focus is it (a load door), 30 from the eye; the use key's command
Event: Message box (by script CharGenDialogueMessage on reference 172858; buttons 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing S 180 P:0; text: Press E to talk to the Captain. Select topics to ask about them. Don't try persuasion on him. If you're not good at it, he will start to dislike you.)
batch dbgs1-3 event messagebox: handler quests/main/seg_box_ok.awdbg
interact: done: door used: chargen door captain (reference 113889); also message box; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing S 180 P:0; full gameplay; route straight (the target nearer than the path grid)
Event: Message box button (by script CharGenDialogueMessage on reference 172858; pressed 1 of 1: [Ok]; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing S 180 P:0)
batch dbgs1-3 step 19/58 completed in 3.190 s: waitfor line "interact: done" timeout 600 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 20/58 completed in 1.012 s: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 21/58 completed in 1.009 s: waitfor loaded timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 22/58 completed in 0.000 s: end (true after 1 of 3 tries: map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 23/58 completed in 1.008 s: waitfor loaded timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 24/58 completed in 1.014 s: waitfor map census timeout 300 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 25/58 completed in 0.000 s: echo ladder duties: Sellus Gravius: the papers taken, Morrowind, then his duties: the orders and the package at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 26/58 completed in 0.000 s: waitfor alive "chargen captain" timeout 30 (chargen captain: alive (dead count 0)) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 27/58 completed in 0.000 s: assert map census (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
interact: start: person chargen captain, reference 172858, base game, map census (Interior) at 342 -95 49; by walk over the path grid
batch dbgs1-3 step 28/58 completed in 0.000 s: dbg interact ref 172858 walk path at quests/main/opening_restart_to_seyda.awdbg:33
interact: use on chargen captain: the focus is it (a person or creature), 41 from the eye; the use key's command
Event: Topic added (id: Background)
Event: Topic added (id: Morrowind)
Event: Item removed (id: chargen statssheet, count 1, now 0)
Event: Dialogue opened (by the player's activation; speaker: chargen captain, reference 172858; greeting: INFO entry 9256, topic Greeting 1; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing E 086 P:9)
interact: done: dialogue opened: chargen captain (with Sellus Gravius, reference 172858, disposition 50, was 50); at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing E 086 P:9; full gameplay; route straight (the target nearer than the path grid)
batch dbgs1-3 step 29/58 completed in 1.458 s: waitfor line "interact: done" timeout 300 (map census, scene census, screen dialogue, not in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 30/58 completed in 0.000 s: waitfor line "interact: done: dialogue opened" timeout 1 (map census, scene census, screen dialogue, not in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 31/58 completed in 0.000 s: dbg autodialogue guided topic:morrowind at quests/main/opening_restart_to_seyda.awdbg:33
Autodialogue: conversation open (Sellus Gravius), generation 1
Autodialogue step 1/1 topic:morrowind: "Morrowind" at 202 85 104 8, generation 1: pointer 160 100 to 254 89
Autodialogue step 1/1 topic:morrowind: lit under the pointer at 254 89, generation 1: press
Event: Dialogue topic (speaker: chargen captain, reference 172858; topic: Morrowind; answer: INFO entry 17789; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing E 086 P:9)
Event: Topic added (id: Uriel Septim)
Event: Topic added (id: duties)
Autodialogue step 1/1 topic:morrowind: release
Autodialogue step 1/1 topic:morrowind: OK: topic "Morrowind", INFO entry 17789, generation 2
batch dbgs1-3 step 32/58 completed in 0.101 s: waitfor line "Autodialogue: done" timeout 120 (map census, scene census, screen dialogue, not in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 33/58 completed in 0.000 s: waitfor line "Autodialogue: done: OK" timeout 1 (map census, scene census, screen dialogue, not in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 34/58 completed in 0.000 s: dbg autodialogue guided topic:duties at quests/main/opening_restart_to_seyda.awdbg:33
Autodialogue: conversation open (Sellus Gravius), generation 1
Autodialogue step 1/1 topic:duties: "duties" at 202 85 104 8, generation 1: pointer 254 89 to 254 89
Autodialogue step 1/1 topic:duties: lit under the pointer at 254 89, generation 1: press
Event: Dialogue topic (speaker: chargen captain, reference 172858; topic: duties; answer: INFO entry 5471; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing E 086 P:9)
Event: Topic added (id: Caius Cosades)
Event: Topic added (id: Balmora)
Event: Message box notice (by the engine's journal update; no buttons, a timed notice; at map census, Interior, cell "Seyda Neen, Census and Excise Office", local 293 -97 64, facing E 086 P:9; text: Your journal keeps your quests.  Open it (J)  )
Event: Journal notice (text: Your journal has been updated., not shown yet: a held notice first)
Event: Journal updated (id: A1_1_FindSpymaster, index 1)
Event: Journal entry (id: A1_1_FindSpymaster, index 1, text: My orders are to go to the town of Balmora in Vvardenfell District and report to a man named Caius Cosades. To find out where he lives, I should ask in Balmora at the cornerclub called South Wall. When I find Caius Cosades, I must give him a package of documents, and wait for further orders.)
Event: Quest status (id: A1_1_FindSpymaster, name: Report to Caius Cosades, active)
Event: Item added (id: bk_a1_1_directionscaiuscosades, count 1, now 1)
Event: Item added (id: bk_a1_1_caiuspackage, count 1, now 1)
Event: Item added (id: gold_001, count 87, now 87)
Event: Topic added (id: South Wall)
Event: Topic added (id: specific place)
Event: Topic added (id: someone in particular)
Event: Topic added (id: Services)
Event: Topic added (id: my trade)
Event: Topic added (id: little secret)
Event: Topic added (id: latest rumors)
Event: Topic added (id: little advice)
Autodialogue step 1/1 topic:duties: release
Autodialogue step 1/1 topic:duties: OK: topic "duties", INFO entry 5471, generation 2
batch dbgs1-3 step 35/58 completed in 0.482 s: waitfor line "Autodialogue: done" timeout 120 (map census, scene census, screen dialogue, not in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 36/58 completed in 0.000 s: waitfor line "Autodialogue: done: OK" timeout 1 (map census, scene census, screen dialogue, not in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 37/58 completed in 0.000 s: dbg autodialogue guided goodbye at quests/main/opening_restart_to_seyda.awdbg:33
Autodialogue: conversation open (Sellus Gravius), generation 1
Autodialogue step 1/1 button:goodbye: "Goodbye" at 202 179 104 8, generation 1: pointer 254 89 to 254 183
Autodialogue step 1/1 button:goodbye: lit under the pointer at 254 183, generation 1: press
Autodialogue step 1/1 button:goodbye: release
Autodialogue step 1/1 button:goodbye: OK: the conversation closed
batch dbgs1-3 step 38/58 completed in 0.482 s: waitfor line "Autodialogue: done" timeout 120 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 39/58 completed in 0.000 s: waitfor screen game timeout 30 (map census, scene census, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 40/58 completed in 0.000 s: waitfor journal A1_1_FindSpymaster = 1 timeout 30 (journal A1_1_FindSpymaster: stage 1) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 41/58 completed in 0.000 s: assert item bk_a1_1_caiuspackage = 1 (item bk_a1_1_caiuspackage: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 42/58 completed in 0.000 s: assert item bk_a1_1_directionscaiuscosades = 1 (item bk_a1_1_directionscaiuscosades: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 43/58 completed in 0.000 s: dbg screenshot r0-orders at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 44/58 completed in 0.000 s: echo ladder release: leg 1 of 1, out of the census office's door into Seyda Neen, released at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 45/58 completed in 0.000 s: until map seyda tries 3 (up to 3 tries) at quests/main/opening_restart_to_seyda.awdbg:33
interact: start: door CharGen Exit Door, reference 119659, base game, map census (Interior) at 296 -183 76; by walk over the path grid
batch dbgs1-3 step 46/58 completed in 0.000 s: dbg interact ref 119659 walk path at quests/main/opening_restart_to_seyda.awdbg:33
interact: use on CharGen Exit Door: the focus is it (a load door), 30 from the eye; the use key's command
Event: Message box (by script CharGenJournalMessage on reference 113833; buttons 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 266 36 55, global -10198 -71534 221, facing NE 045 P:0; text: Press J to use your journal and review what you've been told. You should probably check out Arrille's Tradehouse up on the left. You're on your own now. Good luck.)
batch dbgs1-3 event messagebox: handler quests/main/seg_box_ok.awdbg
interact: done: door used: CharGen Exit Door (reference 119659); also message box; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 266 36 55, global -10198 -71534 221, facing NE 045 P:0; full gameplay; route local, local route: 1 plan (78 probes, 5 frames with the keys let go), 0 re-plans, 0 failed approaches remembered
Event: Message box button (by script CharGenJournalMessage on reference 113833; pressed 1 of 1: [Ok]; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 266 36 55, global -10198 -71534 221, facing NE 045 P:0)
batch dbgs1-3 step 47/58 completed in 8.334 s: waitfor line "interact: done" timeout 600 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
Saved Autosave 1 (13527 bytes, generation 1).
batch dbgs1-3 step 48/58 completed in 1.449 s: sleep 1 at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 49/58 completed in 1.006 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 50/58 completed in 0.000 s: end (true after 1 of 3 tries: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 51/58 completed in 1.027 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 52/58 completed in 1.043 s: waitfor map seyda timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 53/58 completed in 0.000 s: assert map seyda (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 54/58 completed in 0.000 s: assert journal A1_1_FindSpymaster = 1 (journal A1_1_FindSpymaster: stage 1) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 55/58 completed in 0.000 s: assert item bk_a1_1_caiuspackage = 1 (item bk_a1_1_caiuspackage: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 56/58 completed in 0.000 s: assert health > 0 (health 55 of 55) at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 57/58 completed in 0.000 s: dbg screenshot r0-released at quests/main/opening_restart_to_seyda.awdbg:33
batch dbgs1-3 step 58/58 completed in 0.000 s: echo ladder kept: the journal and the orders over a quicksave and its load outside the census office, the waypoint save seyda_released at quests/main/opening_restart_to_seyda.awdbg:34
batch dbgs1-4 step 1/27 completed in 0.000 s: dbg save status at quests/main/opening_restart_to_seyda.awdbg:35
batch dbgs1-4 step 2/27 completed in 0.000 s: if line "Console saves:" (true, then: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:35
Saved Quicksave (13563 bytes, generation 2).
batch dbgs1-4 step 3/27 completed in 0.000 s: dbg quicksave at quests/main/opening_restart_to_seyda.awdbg:35
batch dbgs1-4 step 4/27 completed in 0.000 s: waitfor line "dbg quicksave: saved slot 0 (Quicksave) file " timeout 120 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:35
batch dbgs1-4 step 5/27 completed in 0.000 s: else (the then part ran: to its end) at quests/main/opening_restart_to_seyda.awdbg:35
batch dbgs1-4 step 6/27 skipped: aw_quicksave
batch dbgs1-4 step 7/27 skipped: waitfor line "Saved Quicksave" timeout 120
batch dbgs1-4 step 8/27 completed in 0.000 s: end at quests/main/opening_restart_to_seyda.awdbg:35
batch dbgs1-4 step 9/27 completed in 0.000 s: dbg save status at quests/main/opening_restart_to_seyda.awdbg:36
batch dbgs1-4 step 10/27 completed in 0.000 s: if line "Console saves:" (true, then: map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:36
batch dbgs1-4 step 11/27 completed in 0.000 s: dbg quickload at quests/main/opening_restart_to_seyda.awdbg:36
Game restored: Hors.
batch dbgs1-4 step 12/27 completed in 1.546 s: waitfor line "Game restored" timeout 300 (map seyda, scene seyda, screen game, not in play) at quests/main/opening_restart_to_seyda.awdbg:36
batch dbgs1-4 step 13/27 completed in 0.000 s: else (the then part ran: to its end) at quests/main/opening_restart_to_seyda.awdbg:36
batch dbgs1-4 step 14/27 skipped: aw_quickload
batch dbgs1-4 step 15/27 skipped: waitfor line "Game restored" timeout 300
batch dbgs1-4 step 16/27 completed in 0.000 s: end at quests/main/opening_restart_to_seyda.awdbg:36
batch dbgs1-4 step 17/27 completed in 1.150 s: waitfor loaded timeout 300 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:37
batch dbgs1-4 step 18/27 completed in 0.000 s: assert map seyda (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:38
batch dbgs1-4 step 19/27 completed in 0.000 s: assert journal A1_1_FindSpymaster = 1 (journal A1_1_FindSpymaster: stage 1) at quests/main/opening_restart_to_seyda.awdbg:39
batch dbgs1-4 step 20/27 completed in 0.000 s: assert item bk_a1_1_caiuspackage = 1 (item bk_a1_1_caiuspackage: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:40
batch dbgs1-4 step 21/27 completed in 0.000 s: assert item bk_a1_1_directionscaiuscosades = 1 (item bk_a1_1_directionscaiuscosades: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:41
batch dbgs1-4 step 22/27 completed in 0.000 s: assert item ring_keley = 1 (item ring_keley: 1 carried) at quests/main/opening_restart_to_seyda.awdbg:42
batch dbgs1-4 step 23/27 completed in 0.000 s: assert item chargen statssheet = 0 (item chargen statssheet: 0 carried) at quests/main/opening_restart_to_seyda.awdbg:43
Report to Caius Cosades (A1_1_FindSpymaster): stage 1 now, active; 11 stages
batch dbgs1-4 step 24/27 completed in 0.000 s: dbg quest A1_1_FindSpymaster at quests/main/opening_restart_to_seyda.awdbg:44
batch dbgs1-4 step 25/27 completed in 0.000 s: waitfor line "stage 1 now, active" timeout 10 (map seyda, scene seyda, screen game, in play) at quests/main/opening_restart_to_seyda.awdbg:45
batch dbgs1-4 step 26/27 completed in 0.000 s: assert health > 0 (health 55 of 55) at quests/main/opening_restart_to_seyda.awdbg:46
batch dbgs1-4 step 27/27 completed in 0.000 s: echo ladder end: rung 0 played from a new game's very start at quests/main/opening_restart_to_seyda.awdbg:47
dbgscript quests/main/opening_restart_to_seyda.awdbg done: completed (167 of 167 steps ended, 0 not completed) in 319.647 s
""".splitlines()
RING_USE = 'interact: use on chargen barrel fatigue: '
RING_LINES = ('Event: Item added (id: ring_keley, ', 'Event: Message box (by global script CharGen_ring_keley;')


def without(lines, *starts):
    return [t for t in lines if not t.startswith(starts)]


class Dev2RunTests(unittest.TestCase):
    """The ladder judges rung 0 by what the game did in the v0.0.76-dev2 run: the papers, the dagger and the ring each by
    what their own scripts do in the master (the reader's Take and CharGenStatsSheet's box; CharGenDagger's box and its
    Activate; the ring carried and CharGen_ring_keley's box), every effect after the use itself. Never by loosening: a
    run without those lines, with them before the use, or with another outcome of the barrel's use fails the stage."""

    def verdict(self, lines):
        v = ql.verdict(lines, ENTRY)
        self.assertIsNotNone(v, 'no run of %s read' % ENTRY)
        return v

    def rows(self, v, stage):
        return {r: (ok, d) for s, r, ok, d in v.report if s == stage}

    def test_the_cut_is_the_runs_own_lines(self):
        self.assertEqual(len(DEV2_RUN), 361)
        self.assertTrue(DEV2_RUN[0].startswith('dbgscript %s.awdbg started: ' % ENTRY), DEV2_RUN[0])
        self.assertTrue(DEV2_RUN[-1].startswith('dbgscript %s.awdbg done: completed ' % ENTRY), DEV2_RUN[-1])
        use = DEV2_RUN.index(next(t for t in DEV2_RUN if t.startswith(RING_USE)))
        done = next(i for i, t in enumerate(DEV2_RUN) if t.startswith('interact: done: message box: chargen barrel'))
        self.assertEqual([t[:len(RING_LINES[0])] for t in DEV2_RUN[use + 1:use + 2]], [RING_LINES[0]])
        self.assertTrue(DEV2_RUN[use + 2].startswith(RING_LINES[1]), DEV2_RUN[use + 2])
        self.assertLess(use + 2, done)
        self.assertIn('local 112 -70 56, global -10812 -71960 226, facing N 017 P:46', DEV2_RUN[done])

    def test_the_dev2_run_passes_rung_zero(self):
        v = self.verdict(DEV2_RUN)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIsNone(v.fail)
        self.assertEqual([w[0] for w in v.windows], ['name', 'race', 'register'])
        self.assertEqual(len(v.legs), 6)
        ring = self.rows(v, 'ring')
        self.assertEqual(sorted(ring), [1, 2, 6])
        self.assertTrue(all(ok for ok, _ in ring.values()), ring)
        self.assertTrue(ring[6][1].startswith('message box; the ring carried; CharGen_ring_keley\'s box once it is '
                                              'carried'), ring[6][1])
        self.assertIn(', each after the use (the master: CONT "chargen barrel fatigue" (reference 172851', ring[6][1])
        for stage, start in (('papers', 'book opened; the papers taken with the reader\'s Take'),
                             ('dagger', 'item taken; CharGenDagger\'s box at the use')):
            self.assertTrue(self.rows(v, stage)[6][0], stage)
            self.assertTrue(self.rows(v, stage)[6][1].startswith(start), self.rows(v, stage)[6][1])
        self.assertEqual(sorted(r for r, (ok, _) in self.rows(v, 'duties').items() if ok), [1, 2, 3, 4, 5, 6, 7, 8])
        self.assertTrue(self.rows(v, 'kept')[9][0])

    def assert_fails(self, lines, stage, words):
        v = self.verdict(lines)
        self.assertEqual(v.result(), 'FAIL', '\n'.join(v.lines()))
        self.assertEqual(v.fail[:2], (6, stage), v.fail)
        self.assertIn(words, v.fail[2])

    def test_the_ring_needs_its_scripts_lines_after_the_use(self):
        self.assert_fails(without(DEV2_RUN, RING_LINES[0]), 'ring', 'no Event line for the ring carried after the use')
        self.assert_fails(without(DEV2_RUN, RING_LINES[1]), 'ring', 'no Event line for CharGen_ring_keley\'s box')
        # the same lines printed before the use are not the use's
        moved = without(DEV2_RUN, *RING_LINES)
        at = next(i for i, t in enumerate(moved) if t.startswith(RING_USE))
        moved[at:at] = [t for t in DEV2_RUN if t.startswith(RING_LINES)]
        self.assert_fails(moved, 'ring', 'no Event line for the ring carried after the use')

    def test_another_outcome_of_the_barrels_use_fails(self):
        for outcome in ('container opened', 'notice', 'failed: nothing happened'):
            lines = [t.replace('interact: done: message box: chargen barrel', 'interact: done: %s: chargen barrel' %
                               outcome) for t in DEV2_RUN]
            self.assert_fails(lines, 'ring', '(expected: item taken or message box, ring_keley)')

    def test_the_dagger_and_the_papers_need_their_scripts_lines(self):
        self.assert_fails(without(DEV2_RUN, 'Event: Message box (by script CharGenDagger '), 'dagger',
                          'no Event line for CharGenDagger\'s box at the use (OnActivate: its MessageBox, then '
                          'Activate) after the use')
        self.assert_fails(without(DEV2_RUN, 'Event: Item added (id: chargen dagger, '), 'dagger',
                          'no Event line for the dagger carried')
        self.assert_fails(without(DEV2_RUN, 'reader: take: done: '), 'papers',
                          'no Event line for the papers taken with the reader\'s Take')
        self.assert_fails(without(DEV2_RUN, 'Event: Message box (by script CharGenStatsSheet '), 'papers',
                          'no Event line for CharGenStatsSheet\'s box')


if __name__ == '__main__':
    unittest.main()
