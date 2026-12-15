# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (tools/quest_ladder.py; DBG-PLAYTHROUGH-73).

The logs here are made: the quest macro's own steps (tests/macros/quests/main/opening_seyda_to_caius.awdbg, read as
the game reads it: if, until with its tries, the handlers of on) are played against a small model of the game that
prints the lines the game prints (the step lines of the script executor, dbg goto and dbg interact, dbg autodialogue
and the Event lines of dbg events), in the forms of engine/aga/src/aw_exec.c, aw_interact.c, aw_autodial_rules.c and
aw_events.c. One run passes; the broken ones fail at each rung of the ladder, and the first rung without its evidence
is the one named.
"""
import io
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import quest_ladder as ql  # noqa: E402

QUEST = 'quests/main/opening_seyda_to_caius'
MACRO = ROOT / 'tests' / 'macros' / (QUEST + '.awdbg')
HANDLER = ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'stop_on_event.awdbg'
ORIGIN = QUEST + '.awdbg'

# the road's targets: map, cell, region, local and global position (the macro's place rows), and how a run gets there
# in this model: a target in the map the player is in is walked to along the grid, one in another map teleported to
PLACES = {
    363698: ('activator', 'active_sign_balmora_01', 'seyda', '-2,-9', 'Bitter Coast Region', '-40 1132 70', '-11425 -67150 283'),
    363600: ('activator', 'active_sign_balmora_02', 'seyda', '-1,-9', 'Bitter Coast Region', '2330 441 264', '-1944 -69915 1057'),
    341492: ('activator', 'active_sign_balmora_02', 'seyda', '0,-9', 'Ascadian Isles Region', '3282 1084 184', '1867 -67343 737'),
    6130: ('activator', 'active_sign_balmora_01', 'rcm1_m7', '-1,-7', 'Ascadian Isles Region', '588 -990 324', '-1740 -57208 1297'),
    363568: ('activator', 'active_sign_balmora_02', 'rcm1_m7', '-1,-7', 'Ascadian Isles Region', '-139 232 242', '-4652 -52319 970'),
    341563: ('activator', 'active_sign_balmora_02', 'rcm1_m4', '-1,-4', 'Ascadian Isles Region', '-431 649 159', '-5822 -26072 636'),
    363253: ('activator', 'active_sign_balmora_01', 'rcm1_m3', '-1,-3', 'West Gash Region', '-760 376 242', '-7137 -18972 971'),
    323901: ('activator', 'active_sign_balmora_01', 'balmora', '-2,-3', 'West Gash Region', '2571 -1635 210', '-10194 -18828 843'),
    32637: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-2,-2', 'West Gash Region', '1305 -90 141', '-15259 -12649 564'),
    67647: ('person', 'caius cosades', 'bmcaius', None, None, '-8 -48 18', None),
}
# the conversation, run by run (dbg autodialogue guided ...): the topic the window reports, an INFO entry of the
# dialogue table, and the Event lines its answer's script prints
TALKS = (
    ('Report to Caius Cosades', 4101, []),
    ('Report to Caius Cosades', 4102, ['Event: Item removed (id: bk_a1_1_caiuspackage, count 1, now 0)']),
    ('Report to Caius Cosades', 4104, [
        'Event: Journal updated (id: A1_1_FindSpymaster, index 14)',
        'Event: Journal entry (id: A1_1_FindSpymaster, index 14, text: I have joined the Blades.)',
        'Event: Quest status (id: A1_1_FindSpymaster, name: Report to Caius Cosades, active)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Faction rank changed (id: Blades, rank 0, was -1)']),
    ('orders', 4210, [
        'Event: Journal updated (id: A1_1_FindSpymaster, index 18)',
        'Event: Journal entry (id: A1_1_FindSpymaster, index 18, text: Caius gave me 200 drakes.)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Item added (id: gold_001, count 200, now 287)']),
    ('orders', 4212, []),
    ('orders', 4213, [
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 1)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 1, text: Caius told me to see Hasphat Antabolis.)',
        'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, active)',
        'Event: Journal notice (text: Your journal has been updated., shown)']),
    (None, -1, []),
)


def script_lines(path):
    """The steps of a script file as the game reads them: (file line, text), comments and blank lines left out."""
    out = []
    for no, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        t = raw.strip()
        if t and not t.startswith('#') and not t.startswith('//'):
            out.append((no, t))
    return out


def blocks(steps, i=0, closing=False):
    """The steps as a tree: ('step', no, text), ('if', no, text, body, end), ('until', no, text, body, end)."""
    out = []
    while i < len(steps):
        no, t = steps[i]
        if t in ('end', 'endif'):
            if closing:
                return out, i
            raise ValueError('end without its block at line %d' % no)
        if t.startswith('if ') or t.startswith('until '):
            body, j = blocks(steps, i + 1, True)
            out.append((t.split(' ', 1)[0], no, t, body, steps[j][0]))
            i = j + 1
            continue
        out.append(('step', no, t))
        i += 1
    return out, i


class Stop(Exception):
    pass


class MadeRun:
    """The macro played against the model. CHANGE maps (step text, its occurrence from 1) to what differs there:
    out (the lines it prints instead), game (the model's state set after it), event (an event while it waits, whose
    handler stops the run). HOSTILE: the road legs (by reference) where someone fights the player on the first try.
    CUT: the log ends after that many step lines, with no done line."""

    def __init__(self, change=None, hostile=(), cut=None):
        self.change, self.hostile, self.cut = change or {}, set(hostile), cut
        self.lines = ['dbgscript %s started: 155 steps from awdbg/%s' % (ORIGIN, ORIGIN)]
        self.game = {'map': 'seyda', 'journal': {}, 'items': {}, 'alive': True, 'screen': 'game', 'faction': {}}
        self.seen = {}
        self.k = 0
        self.ended = 0
        self.talk = 0
        self.prev = []
        self.handlers = {}
        self.failed = None

    # -- the log --
    def step_line(self, no, text, state, detail='', secs=0.1, tries=None):
        self.k += 1
        if self.cut is not None and self.k > self.cut:
            raise Stop()
        shown = 'try %d/%d: %s' % (tries[0], tries[1], text) if tries and tries[0] > 1 else text
        self.lines.append('batch q1 step %d/64 %s in %.1f s: %s%s at %s:%d' % (
            (self.k - 1) % 64 + 1, state, secs, shown, ' (%s)' % detail if detail else '', ORIGIN, no))

    def say(self, lines):
        self.lines += lines
        return lines

    # -- the model --
    def events(self, out):
        """The model's state after the Event lines printed."""
        for x in out:
            m = re.match(r'^Event: Journal updated \(id: (\S+), index (\d+)\)', x)
            if m:
                self.game['journal'][m.group(1)] = int(m.group(2))
            m = re.match(r'^Event: Item (?:added|removed) \(id: (\S+), count \d+, now (\d+)\)', x)
            if m:
                self.game['items'][m.group(1)] = int(m.group(2))

    def place(self, ref):
        kind, oid, m, cell, region, local, glob = PLACES[ref]
        if cell:
            return 'map %s, Exterior, cell %s (%s), local %s, global %s, facing N' % (m, cell, region, local, glob)
        return 'map %s, Interior, cell "Balmora, Caius Cosades\' House", local %s, facing E' % (m, local)

    def command(self, text, n):
        g = self.game
        if text.startswith('echo '):
            return [text[5:]]
        if text == 'dbg aw hors':
            g.update(map='seyda', screen='game', alive=True)
            g['journal']['A1_1_FindSpymaster'] = 1
            g['items'].update({'bk_a1_1_caiuspackage': 1, 'gold_001': 87})
            return ['Event: Journal updated (id: A1_1_FindSpymaster, index 1)',
                    'Event: Item added (id: bk_a1_1_caiuspackage, count 1, now 1)',
                    'Created Hors: Nord, Barbarian, The Steed; walked out of the census office.']
        m = re.match(r'^dbg (goto|interact) ref (\d+) (\w+) path$', text)
        if m:
            verb, ref = m.group(1), int(m.group(2))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            how = 'waypoint-assisted' if mp == g['map'] else 'teleport-assisted'
            route = 'grid, 14 of 14 points walked, 0 seams, 0 side steps, 0 times round' if how != 'teleport-assisted' \
                else 'teleport fallback (the target is in map %s)' % mp
            start = '%s: start: %s %s, reference %d, base, %s; by auto, over the path grid' % (
                verb, kind, oid, ref, 'map %s (Interior) at %s' % (mp, local) if not cell else
                'Exterior cell %s at global %s' % (cell, glob))
            g['map'] = mp
            if verb == 'goto':
                done = 'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; %s; route %s' % (
                    oid, self.place(ref), how, route)
            elif kind == 'door':
                g['map'] = 'bmcaius'
                done = 'interact: done: door used: %s (reference %d); at %s; %s; route %s' % (
                    oid, ref, self.place(67647), how, route)
            else:
                g['screen'] = 'dialogue'
                done = 'interact: done: dialogue opened: %s (Caius Cosades, disposition 50); at %s; full gameplay; ' \
                       'route straight' % (oid, self.place(ref))
            return [start, done]
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            topic, entry, events = TALKS[self.talk]
            self.talk += 1
            sid = ql.step_id(word) if word != 'goodbye' else 'button:goodbye'
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (Caius Cosades), generation 1']
            if topic is None:
                g['screen'] = 'game'
                out.append('Autodialogue step 1/1 %s: OK: the conversation closed' % sid)
            else:
                out.append('Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (sid, topic, entry))
            out.append('Autodialogue: done: OK (1 step, Caius Cosades)')
            return out + events
        if text == 'aw_quicksave':
            self.saved = {'journal': dict(g['journal']), 'items': dict(g['items'])}
            return ['Saved Quicksave (204800 bytes, generation 9).']
        if text == 'aw_quickload':
            g['journal'], g['items'] = dict(self.saved['journal']), dict(self.saved['items'])
            return ['Game restored: Hors.']
        if text.startswith('dbg fightallhostiles'):
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy 1: cliff racer (reference 9001, creature), 300 units away',
                    'dbg fightallhostiles: OK: all enemies down after 12.0 s: 1 enemy, 1 killed, 0 failed: 9 swings, '
                    '6 hits, 3 misses, 40 health dealt, 8 taken, 1 blocked, 0 heals; once']
        if text.startswith('dbg events'):
            return ['Events: %s' % text[11:]]
        if text.startswith('dbg autoheal'):
            return ['dbg autoheal: %s' % text[13:]]
        if text == 'dbg screen':
            return ['aw-screen 1 {"r":"report","seq":7,"top":"%s"}' % self.game['screen']]
        return []

    def condition(self, cond, out):
        """True or False and what was seen, for a waitfor, assert, if or until condition."""
        g = self.game
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        c = re.sub(r' tries \d+$', '', c)
        w = c.split(' ', 1)
        kind, arg = w[0], (w[1] if len(w) > 1 else '')
        if kind == 'line':
            want = arg.strip('"')
            return any(want in x for x in out), 'the lines since the step before'
        if kind == 'loaded':
            return True, 'map %s, in play' % g['map']
        if kind == 'map':
            return arg in g['map'], 'map %s' % g['map']
        if kind == 'screen':
            return g['screen'] == arg, 'screen %s' % g['screen']
        if kind == 'alive':
            return g['alive'], '%s: %s' % (arg.strip('"'), 'alive (dead count 0)' if g['alive'] else 'dead')
        if kind == 'hostile':
            return bool(g.get('hostile')), 'hostile' if g.get('hostile') else 'no one fights the player'
        if kind == 'health':
            return True, 'health 80 of 80'
        if kind in ('journal', 'item'):
            ident, op, num = arg.rsplit(' ', 2)
            have = (g['journal'] if kind == 'journal' else g['items']).get(ident, 0)
            ok = {'=': have == float(num), '>=': have >= float(num), '>': have > float(num), '<': have < float(num),
                  '<=': have <= float(num), '!=': have != float(num)}[op]
            return ok, ('journal %s: stage %d' % (ident, have) if kind == 'journal' else '%s: %d carried' % (ident, have))
        raise AssertionError('no model for the condition: ' + cond)

    def handler(self, event, no, text, n):
        """EVENT while TEXT waits: its handler (the on line's macro) runs and stops the run."""
        name, words = self.handlers[event]
        self.lines.append('batch q1 event %s: handler %s' % (event, name))
        self.lines.append('batch q1.on-%s-1 accepted: 4 steps, the handler of %s for step %d/64 of q1, within 3000 s'
                          % (event, event, (self.k % 64) + 1))
        hsteps = script_lines(HANDLER)
        for i, (hno, ht) in enumerate(hsteps, 1):
            ht = ht.replace('$1', words)
            state, detail = 'completed', ''
            if ht.startswith('echo '):
                self.lines.append(ht[5:])
            elif ht == 'dbg screen':
                self.lines.append('aw-screen 1 {"r":"report","seq":8,"top":"%s"}' % event)
            elif ht.startswith('assert '):
                state, detail = 'failed', 'assert failed: map %s, screen %s' % (self.game['map'], event)
            self.lines.append('batch q1.on-%s-1 step %d/%d %s in 0.1 s: %s%s at %s:%d' % (
                event, i, len(hsteps), state, ht, ' (%s)' % detail if detail else '', HANDLER.name, hno))
        self.lines.append('batch q1.on-%s-1 done: failed (3 completed, 1 failed) in 1.3 s' % event)
        self.step_line(no, text, 'failed', 'handler %s step %d/%d failed: assert screen stopped-by-%s' % (
            name, len(hsteps), len(hsteps), words), secs=20.0)
        self.failed = (no, text)
        raise Stop()

    def run_step(self, no, text, tries=None):
        self.seen[text] = n = self.seen.get(text, 0) + 1    # its occurrence, the tries of an until counted
        ch = self.change.get((text, n), {})
        if text.startswith('on '):     # read before the run (aw_script.c check_handlers): no step of its own
            w = text.split()
            self.handlers[w[1]] = (w[3], ' '.join(w[4:]))
            return
        if text.startswith('sleep '):
            self.step_line(no, text, 'completed', secs=float(text.split()[1]), tries=tries)
            self.prev = []
            return
        if text.startswith(('waitfor ', 'assert ')):
            if 'event' in ch:
                self.handler(ch['event'], no, text, n)
            ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
            if ok:
                self.step_line(no, text, 'completed', seen, secs=0.5, tries=tries)
            else:
                timeout = re.search(r' timeout ([0-9.]+)$', text)
                detail = ('not true after %s s (timeout %s s): %s' % (timeout.group(1), timeout.group(1), seen)
                          if text.startswith('waitfor') else 'assert failed: %s' % seen)
                self.step_line(no, text, 'failed', detail, secs=float(timeout.group(1)) if timeout else 0.1,
                               tries=tries)
                self.failed = (no, text)
                raise Stop()
            if text.startswith('assert '):   # a waitfor's lines came while it waited: the next step sees them too
                self.prev = []
            return
        out = self.command(text, n)        # the model goes on as the game would, whatever this run prints
        out = ch.get('out', out)
        self.events(out)
        if 'game' in ch:
            for k, v in ch['game'].items():
                if isinstance(v, dict):
                    self.game[k].update(v)
                else:
                    self.game[k] = v
        self.say(out)
        self.step_line(no, text, 'completed', secs=0.1, tries=tries)
        self.prev = list(out)

    def play(self, tree):
        for node in tree:
            if node[0] == 'step':
                self.run_step(node[1], node[2])
            elif node[0] == 'if':
                _, no, text, body, end = node
                ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
                self.step_line(no, text, 'completed', '%s, %s: %s' % ('true' if ok else 'false',
                                                                       'then' if ok else 'else', seen))
                if ok:
                    self.play(body)
                else:
                    for b in body:
                        self.step_line(b[1], b[2], 'skipped')
                self.step_line(end, 'end', 'completed')
            else:
                _, no, text, body, end = node
                tries = int(re.search(r' tries (\d+)$', text).group(1))
                self.step_line(no, text, 'completed')
                for t in range(1, tries + 1):
                    ref = re.search(r' ref (\d+) ', ' '.join(b[2] for b in body if b[0] == 'step'))
                    self.game['hostile'] = bool(t == 1 and ref and int(ref.group(1)) in self.hostile)
                    first = len(self.lines)
                    for b in body:
                        if b[0] == 'step':
                            self.run_step(b[1], b[2], (t, tries))
                        else:
                            self.play([b])
                    said = [x for x in self.lines[first:] if not x.startswith('batch ')]
                    ok, seen = self.condition(text.split(' ', 1)[1], said)
                    if ok:
                        self.step_line(end, 'end', 'completed', 'true after %d of %d tries: %s' % (t, tries, seen))
                        break
                    if t == tries:
                        self.step_line(end, 'end', 'failed', '%s: not true after %d tries: %s' % (text, tries, seen))
                        self.failed = (end, text)
                        raise Stop()
                    self.step_line(end, 'end', 'completed', 'false after try %d of %d, again: %s' % (t, tries, seen))
                self.prev = []

    def log(self):
        tree, _ = blocks(script_lines(MACRO))
        try:
            self.play(tree)
            self.lines.append('dbgscript %s done: completed (155 of 155 steps ended, 0 not completed) in 2104.6 s'
                              % ORIGIN)
        except Stop:
            if self.failed:
                self.lines.append('batch q1 step %d/64 not-run: dbg events off' % 64)
                self.lines.append('dbgscript %s done: failed (%d of 155 steps ended, 1 not completed); step %d: %s '
                                  'in 812.4 s' % (ORIGIN, self.k, self.k, self.failed[1]))
        return self.lines


def judge(lines):
    v = ql.verdict(lines)
    return v, v.result_line() if v else None


def goto(ref, outcome, how='waypoint-assisted'):
    """A goto run's lines that end with OUTCOME (a reason after failed:)."""
    kind, oid, mp, cell, region, local, glob = PLACES[ref]
    return ['goto: start: %s %s, reference %d, base, Exterior cell %s at global %s; by auto, over the path grid'
            % (kind, oid, ref, cell, glob),
            'goto: done: %s: %s after 31 s; at map seyda, Exterior, cell 0,-9 (Ascadian Isles Region), local 3200 '
            '1000 180, global 1500 -67600 720, facing W; %s; route grid, 3 of 14 points walked, 0 seams, 2 side '
            'steps, 1 time round' % (outcome, oid, how)]


class LadderTests(unittest.TestCase):
    def assertFails(self, lines, rung, stage, *words):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        prefix = 'QUEST RESULT FAIL rung %d %s (stage %s): ' % (rung, ql.RUNGS[rung], stage)
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)
        return v

    def test_the_macros_stages_are_the_verdicts(self):
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in script_lines(MACRO)
                 if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[QUEST]['stages']])
        legs = [t for _, t in script_lines(MACRO) if t.startswith('echo ladder road: leg ')]
        self.assertEqual(len(legs), ql.QUESTS[QUEST]['stages'][1]['legs'])

    def test_a_good_run_passes(self):
        lines = MadeRun().log()
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 9 legs, 5 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([lg['outcome'] for lg in v.legs], ['reached'] * 8 + ['door used'])
        self.assertEqual([lg['kind'] for lg in v.legs].count('teleport-assisted'), 4)
        self.assertEqual(len(v.infos), 6)
        self.assertIn('topic:report to caius cosades: topic "Report to Caius Cosades", INFO entry 4101',
                      v.infos[0]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('road', 2), ('report', 1), ('report', 8), ('orders', 6), ('hasphat', 7),
                            ('kept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['result'], 'PASS')

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, none = Path(d) / 'good.log', Path(d) / 'bad.log', Path(d) / 'none.log'
            good.write_text('\n'.join(MadeRun().log()) + '\n', encoding='utf-8')
            bad.write_text('\n'.join(MadeRun(change={('aw_quickload', 1): {
                'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log()) + '\n', encoding='utf-8')
            none.write_text('Created Hors: Nord, Barbarian, The Steed; walked out of the census office.\n',
                            encoding='utf-8')
            for path, code, word in ((good, 0, 'QUEST RESULT PASS'), (bad, 1, 'QUEST RESULT FAIL rung 9'),
                                     (none, 2, 'QUEST RESULT NONE')):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(ql.main([str(path)]), code)
                self.assertIn(word, out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(ql.main([str(bad), '--json']), 1)
            self.assertIn('"rung": 9', out.getvalue())

    def test_a_retried_leg_and_a_fight_still_pass(self):
        lines = MadeRun(hostile=[363600], change={
            ('dbg goto ref 341492 auto path', 1): {'out': goto(341492, 'failed: blocked')}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertEqual([(lg['fights'], lg['tries']) for lg in v.legs[:4]], [(0, 1), (1, 1), (0, 2), (0, 1)])
        self.assertIn('leg 3: reached, waypoint-assisted', '\n'.join(v.lines()))

    def test_rung_0_the_start_state(self):
        self.assertFails(MadeRun(change={('dbg aw hors', 1): {'game': {'journal': {'A1_1_FindSpymaster': 0}}}}).log(),
                         0, 'start', 'assert journal A1_1_FindSpymaster = 1', 'stage 0')
        self.assertFails(MadeRun(change={('dbg aw hors', 1): {'out': ['dbg aw hors: not in a game']}}).log(),
                         0, 'start', 'waitfor line "Created Hors"')
        # the line alone is not the start state: a log that ends after it, before the state checks after the load,
        # fails rung 0 naming what was not checked (DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74)
        self.assertFails(MadeRun(cut=4).log(), 0, 'start', 'no completed check after the load of the journal '
                         'A1_1_FindSpymaster at 1, the package bk_a1_1_caiuspackage carried')
        self.assertFails(MadeRun(cut=8).log(), 0, 'start', 'no completed check after the load of the package '
                         'bk_a1_1_caiuspackage carried')
        self.assertTrue(any(t.startswith('Created Hors: ') for t in MadeRun(cut=4).log()))   # the line was there

    def test_rung_1_the_npc_present_in_its_cell(self):
        self.assertFails(MadeRun(change={('dbg interact ref 32637 auto path', 1): {'game': {'alive': False}}}).log(),
                         1, 'report', 'waitfor alive "caius cosades"', 'dead')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: failed: missing reference: caius cosades is not alive in its scene now (dead, disabled or '
            'not placed); at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; '
            'full gameplay; route none']}}).log(), 1, 'report', 'failed: missing reference')

    def test_rung_2_the_approach(self):
        v = self.assertFails(MadeRun(change={('dbg goto ref 6130 auto path', i): {'out': goto(6130, 'failed: no route')}
                                             for i in range(1, 5)}).log(),
                             2, 'road', 'leg 4 of 9', 'not true after 4 tries', 'goto: done: failed: no route')
        self.assertEqual(v.legs[3]['tries'], 4)
        self.assertFails(MadeRun(change={('waitfor line "goto: done" timeout 600', 6): {'event': 'death'}}).log(),
                         2, 'road', 'leg 6 of 9', 'interrupted by death')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades 120 units away after 30 s; at map bmcaius, Interior, '
            'cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; waypoint-assisted; route grid, 2 of 5 '
            'points walked, 0 seams, 0 side steps, 2 times round']}}).log(), 2, 'report', 'failed: not reached')
        self.assertFails(MadeRun(cut=60).log(), 2, 'road', 'of 9 legs')

    def test_rung_3_the_dialogue_window(self):
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: nothing happened: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: nothing happened')
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': [
            'Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the speaker)']}}).log(),
            3, 'orders', 'no conversation open')

    def test_rung_4_the_topic_offered(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:report_to_caius_cosades', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:report to caius cosades',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 topic:report to caius cosades: TARGET NOT FOUND: expected topic:report '
            'to caius cosades, not in the conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}
        ).log(), 4, 'report', 'TARGET NOT FOUND')

    def test_rung_5_the_info_picked(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 2',
            'Autodialogue: done: FAILED step 1/1 choice:1: HOVER FAILED: choice:1 not lit under the pointer at 210 '
            '120 (generation 2, pointer 210 120)']}}).log(), 5, 'report', 'HOVER FAILED')
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 3): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 choice:1: TARGET NOT FOUND: expected choice:1, not in the '
            'conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}).log(), 5, 'hasphat',
            'TARGET NOT FOUND')

    def test_rung_6_its_script_run(self):
        talk = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 2',
                'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4102, generation 3',
                'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': talk}}).log(),
                         6, 'report', 'waitfor item bk_a1_1_caiuspackage = 0')
        # the answer that sets the journal also joins the Blades: neither happened, so its script did not run
        talk2 = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 3',
                 'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4104, generation 4',
                 'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 2): {'out': talk2}}).log(),
                         6, 'report', 'the Blades joined')

    def test_rung_7_the_journal_index(self):
        talk = [
            'Autodialogue: guided, 1 step: topic:orders', 'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
            'Autodialogue: done: OK (1 step, Caius Cosades)',
            'Event: Item added (id: gold_001, count 200, now 287)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': talk}}).log(),
                         7, 'orders', 'waitfor journal A1_1_FindSpymaster = 18', 'stage 14')

    def test_rung_8_the_notice(self):
        talk = [x for x in ['Autodialogue: guided, 1 step: topic:orders',
                            'Autodialogue: conversation open (Caius Cosades), generation 1',
                            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                            'Autodialogue: done: OK (1 step, Caius Cosades)'] + TALKS[3][2]
                if not x.startswith('Event: Journal notice')]
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertIn('dbgscript %s done: completed' % ORIGIN, lines[-1])
        self.assertFails(lines, 8, 'orders', 'no Journal notice line after')

    def test_rung_9_kept_over_a_save(self):
        self.assertFails(MadeRun(change={('aw_quickload', 1): {
            'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log(),
            9, 'kept', 'assert journal A1_2_AntabolisInformant = 1')
        self.assertFails(MadeRun(change={('aw_quickload', 1): {'out': ['Load refused: no quicksave']}}).log(),
                         9, 'kept', 'Game restored')

    def test_no_run_and_another_run_after_it(self):
        self.assertIsNone(ql.verdict(['batch x step 1/1 completed in 0.1 s: echo ladder start: x']))
        lines = MadeRun(change={('dbg aw hors', 1): {'game': {'journal': {'A1_1_FindSpymaster': 0}}}}).log()
        v, line = judge(lines + MadeRun().log())
        self.assertTrue(line.startswith('QUEST RESULT PASS'), line)   # the last run in the log is judged


if __name__ == '__main__':
    unittest.main()
