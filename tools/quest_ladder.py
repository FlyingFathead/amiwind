#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (DBG-PLAYTHROUGH-73; tests/macros/README.md, "Quest runs"): reads the console log of a
quest macro's run and names the first rung of the quest failure ladder that failed, or passes the run.

  python3 tools/quest_ladder.py RUN/logs/console.log [--quest NAME] [--json]

The ladder, in order; the first rung without its evidence is the failure's kind:

  0  the start state (the character, and the journal and the items a stage begins with, each checked after the load)
  1  NPC present, enabled, in the expected cell
  2  approach possible (the road and the last steps to the speaker)
  3  dialogue window open
  4  topic offered
  5  INFO picked (the topic asked and its answer's INFO entry)
  6  its script run (the answer's effects: items, factions)
  7  journal index changed
  8  Journal Updated notice shown
  9  state kept over a save and its load

A quest macro marks its stages with steps `echo ladder STAGE: what it does`; QUESTS below holds, per macro, what
each stage must show, read from the master (Morrowind.esm) and named there. The log is the game's console log
(tools/engine_smoke.py copies it to RUN/logs/console.log): the script's step lines, the lines of dbg goto, dbg
interact and dbg autodialogue, and the `Event:` lines of dbg events. The verdict looks at the last run of the macro
in the log: a stage the run went through must show the evidence of every rung it has; in the stage where the run
stopped, the failing step decides the rung (an interruption by an event the macro has no answer for, a death or an
arrest, counts as a failure of the step it interrupted), unless a rung before it already lacks its evidence. It
also writes each road leg's way (full gameplay, waypoint-assisted or teleport-assisted), place and time, the INFO
entries picked and each stage's step time.

Exit 0: PASS; 1: FAIL (the rung named); 2: no run of a known quest macro in the log.
"""
import argparse
import json
import re
import sys
from pathlib import Path

RUNGS = {
    0: 'the start state',
    1: 'NPC present, enabled, in the expected cell',
    2: 'approach possible',
    3: 'dialogue window open',
    4: 'topic offered',
    5: 'INFO picked',
    6: 'its script run',
    7: 'journal index changed',
    8: 'Journal Updated notice shown',
    9: 'state kept over a save and its load',
}

# THE QUESTS: per macro, its stages in order. A talk stage's steps are the autodialogue steps with the topic the
# window must report for each; effects are Event lines its answers' scripts print; journal the index they set.
QUESTS = {
    'quests/main/opening_seyda_to_caius': {
        'title': 'the main quest\'s opening: Report to Caius Cosades (A1_1_FindSpymaster), up to the orders to see '
                 'Hasphat Antabolis (A1_2_AntabolisInformant)',
        'stages': (
            {'id': 'start', 'kind': 'start',
             'lines': ((r'^Created Hors: ', 'the preset character out of the census office (dbg aw hors)'),),
             'state': ((r'^(?:assert|waitfor) journal A1_1_FindSpymaster = 1(?: timeout [0-9.]+)?$',
                        'the journal A1_1_FindSpymaster at 1'),
                       (r'^(?:assert|waitfor) item bk_a1_1_caiuspackage = 1(?: timeout [0-9.]+)?$',
                        'the package bk_a1_1_caiuspackage carried')),
             'master':'A1_1_FindSpymaster 1 (the orders and the package from Sellus Gravius), '
                       'bk_a1_1_caiuspackage carried'},
            {'id': 'road', 'kind': 'road', 'legs': 9},
            {'id': 'report', 'kind': 'talk', 'speaker': 'caius cosades', 'map': 'bmcaius', 'approach': True,
             'steps': (('topic:report_to_caius_cosades', 'report to caius cosades'),
                       ('choice:1', 'report to caius cosades'),
                       ('choice:1', 'report to caius cosades')),
             'effects': ((r'^Event: Item removed \(id: bk_a1_1_caiuspackage, count 1\b',
                          'the package taken: RemoveItem "bk_A1_1_CaiusPackage" 1'),
                         (r'^Event: Faction rank changed \(id: blades, rank 0\b', 'the Blades joined: PCJoinFaction')),
             'journal': ('A1_1_FindSpymaster', 14),
             'master': 'DIAL "Report to Caius Cosades", speaker caius cosades: INFO 26751152351377319357 (Choice '
                       'Yes 1, No 2), INFO 43741759216181215 (Choice 1: RemoveItem "bk_A1_1_CaiusPackage" 1; Choice '
                       'Yes 3, No 4), INFO 1987530856903725209 (Choice 3: Journal A1_1_FindSpymaster 14, '
                       'PCJoinFaction Blades)'},
            {'id': 'orders', 'kind': 'talk', 'speaker': 'caius cosades',
             'steps': (('topic:orders', 'orders'),),
             'effects': ((r'^Event: Item added \(id: gold_001, count 200\b', '200 gold: player->additem gold_001 200'),),
             'journal': ('A1_1_FindSpymaster', 18),
             'master': 'DIAL "orders", speaker caius cosades, A1_1_FindSpymaster 14, PCLevel below 4: INFO '
                       '2090431221919117613 (Journal A1_1_FindSpymaster 18, player->additem gold_001 200); from '
                       'level 4 INFO 2064717508185713751 gives index 22'},
            {'id': 'hasphat', 'kind': 'talk', 'speaker': 'caius cosades',
             'steps': (('topic:orders', 'orders'), ('choice:1', 'orders')),
             'effects': (),
             'journal': ('A1_2_AntabolisInformant', 1),
             'master': 'DIAL "orders", speaker caius cosades, A1_1_FindSpymaster 18: INFO 16539151961972116834 '
                       '(Choice "Continue" 1), INFO 14520215453172227671 (Choice 1: Journal A1_2_AntabolisInformant '
                       '1, StartScript Sleepers, which prints no event)'},
            {'id': 'kept', 'kind': 'kept',
             'lines': ((r'^Saved Quicksave ', 'the quicksave written'), (r'^Game restored: ', 'the quicksave loaded'))},
            {'id': 'end', 'kind': 'end'},
        ),
    },
}

FAIL_STATES = ('failed', 'timed-out', 'hang', 'cancelled', 'refused')
KINDS = ('full gameplay', 'waypoint-assisted', 'teleport-assisted')
STEP = re.compile(r'^batch (?P<batch>\S+) step (?P<k>\d+)/(?P<n>\d+) (?P<state>[a-z-]+)(?: in (?P<secs>[0-9.]+) s)?: '
                  r'(?P<rest>.*)$')
TAIL = re.compile(r'^(?P<body>.*?)(?: at (?P<origin>\S+):(?P<line>\d+))?(?P<again>, again)?$')
START = re.compile(r'^dbgscript (?P<name>\S+) started: (?P<steps>\d+) steps from ')
DONE = re.compile(r'^dbgscript (?P<name>\S+) done: (?P<state>[a-z-]+) (?P<rest>.*)$')
REFUSED = re.compile(r'^dbgscript (?P<name>\S+) refused: (?P<why>.*)$')
HANDLER = re.compile(r'^batch (?P<batch>\S+) event (?P<event>[a-z]+): handler (?P<handler>\S+)')
MARK = re.compile(r'^(?:try \d+/\d+: )?echo ladder (?P<stage>[a-z]+):\s*(?P<what>.*)$')
LEG = re.compile(r'\bleg (?P<n>\d+) of (?P<of>\d+)\b')
IX_DONE = re.compile(r'^(?P<verb>goto|interact): done: (?P<outcome>failed: (?:not found|missing reference|not reached|'
                     r'no route|blocked|out of reach|refused|interrupted|nothing happened)|[a-z ]+?): (?P<rest>.*)$')
AD_OPEN = re.compile(r'^Autodialogue: conversation open \((?P<who>.*)\), generation \d+$')
# a step's id as the run prints it: the screen report's id, in lower case, with spaces where the macro wrote '_'
AD_OK = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>.+?): OK: (?:topic "(?P<topic>[^"]*)", INFO entry '
                   r'(?P<entry>-?\d+)|the conversation closed)')
AD_DONE = re.compile(r'^Autodialogue: done: (?P<result>OK|FAILED|STOPPED)\b(?P<rest>.*)$')
AD_RESULTS = r'(?P<kind>TARGET NOT FOUND|HOVER FAILED|WRONG SELECTION|WRONG OUTCOME|NOT OPENED|STOPPED)'
AD_FAIL_STEP = re.compile(r'^Autodialogue: done: FAILED step \d+/\d+ (?P<step>.+?): ' + AD_RESULTS + ': ')
AD_FAIL = re.compile(r'^Autodialogue: done: FAILED: ' + AD_RESULTS + ': ')
AD_REFUSED = re.compile(r'^Autodialogue: REFUSED: (?P<why>.*)$')
JOURNAL = re.compile(r'^Event: Journal (?:updated|index set) \(id: (?P<quest>[^,]+), index (?P<index>-?\d+)')
NOTICE = re.compile(r'^Event: Journal notice \(text: (?P<text>.*), (?P<shown>shown|not shown yet[^)]*)\)$')


def step_id(word):
    """An autodialogue step as the run prints it (topic:report_to_caius_cosades -> topic:report to caius cosades)."""
    return word.casefold().replace('_', ' ')


def split_detail(body):
    """A step line's body: its text and the detail in brackets at its end (the executor's form TEXT (DETAIL))."""
    if not body.endswith(')'):
        return body, ''
    depth = 0
    for i in range(len(body) - 1, -1, -1):
        if body[i] == ')':
            depth += 1
        elif body[i] == '(':
            depth -= 1
            if depth == 0:
                if i > 0 and body[i - 1] == ' ':
                    return body[:i - 1], body[i + 1:-1]
                return body, ''
    return body, ''


def ix_parts(rest):
    """A goto or interact done line after its outcome: detail, place, the run's kind, route."""
    detail, place, kind, route = rest, '', '', ''
    i = rest.find('; at ')
    if i >= 0:
        detail, tail = rest[:i], rest[i + 5:]
        j = tail.rfind('; route ')
        if j >= 0:
            tail, route = tail[:j], tail[j + 8:]
        for k in KINDS:
            if tail.endswith('; ' + k):
                tail, kind = tail[:-len(k) - 2], k
                break
        place = tail
    return detail, place, kind, route


class Step:
    def __init__(self, no, m):
        rest = TAIL.match(m.group('rest'))
        self.no = no
        self.batch = m.group('batch')
        self.state = m.group('state')
        self.secs = float(m.group('secs') or 0)
        self.again = bool(rest.group('again'))
        text, self.detail = split_detail(rest.group('body'))
        self.text = re.sub(r'^try \d+/\d+: ', '', text)
        self.handler = '.on-' in self.batch

    def failed(self):
        return self.state in FAIL_STATES and not self.again

    def shown(self):
        return '%s%s' % (self.text, ' (%s)' % self.detail if self.detail else '')


class Stage:
    def __init__(self, sid, what, no):
        self.id, self.what, self.first = sid, what, no
        self.lines = []       # (line number, text) of every line in the stage, step lines included
        self.steps = []       # its main steps
        self.legs = []        # road: [n, marker, lines, steps]

    def secs(self):
        return sum(s.secs for s in self.steps)


def read_run(lines, quest=None):
    """The last run of a known quest macro in LINES: (name, stages in order, the first failure, the handler events,
    the done line, the refusal), or None."""
    start = None
    for no, line in enumerate(lines):
        m = START.match(line)
        if m:
            name = m.group('name')[:-6] if m.group('name').endswith('.awdbg') else m.group('name')
            if (quest and name == quest) or (not quest and name in QUESTS):
                start = (no, name)
        m = REFUSED.match(line)
        if m:
            name = m.group('name')[:-6] if m.group('name').endswith('.awdbg') else m.group('name')
            if (quest and name == quest) or (not quest and name in QUESTS):
                start = (no, name)
    if start is None:
        return None
    first, name = start
    run = {'name': name, 'stages': [], 'failure': None, 'events': [], 'done': None, 'refused': None}
    stage = None
    for no in range(first, len(lines)):
        line = lines[no]
        m = REFUSED.match(line)
        if m and no == first:
            run['refused'] = m.group('why')
            break
        if START.match(line) and no != first:
            break
        m = DONE.match(line)
        if m:
            run['done'] = (m.group('state'), m.group('rest'))
            break
        m = HANDLER.match(line)
        if m:
            run['events'].append((no, m.group('event'), m.group('handler'), stage.id if stage else 'start'))
        s = None
        m = STEP.match(line)
        if m:
            s = Step(no, m)
            mk = MARK.match(s.text) if s.state == 'completed' and not s.handler else None
            if mk:
                if not stage or stage.id != mk.group('stage'):
                    stage = Stage(mk.group('stage'), mk.group('what'), no)
                    run['stages'].append(stage)
                elif not stage.what:
                    stage.what = mk.group('what')
                lg = LEG.search(mk.group('what'))
                if stage.id == 'road' and lg:
                    stage.legs.append([int(lg.group('n')), mk.group('what'), [], []])
        if stage is None:   # the steps before the first marker (the handlers' "on" lines) belong to the start
            stage = Stage('start', '', no)
            run['stages'].append(stage)
        stage.lines.append((no, line))
        if stage.legs:
            stage.legs[-1][2].append((no, line))
        if s and not s.handler:
            stage.steps.append(s)
            if stage.legs:
                stage.legs[-1][3].append(s)
            if s.failed() and run['failure'] is None:
                run['failure'] = (stage.id, s)
    return run


def texts(stage):
    return [t for _, t in stage.lines]


def ix_lines(lines, verb=None):
    out = []
    for t in lines:
        m = IX_DONE.match(t)
        if m and (verb is None or m.group('verb') == verb):
            out.append((m.group('verb'), m.group('outcome'),) + ix_parts(m.group('rest')) + (t,))
    return out


def completed(stage, prefix):
    return [s for s in stage.steps if s.text.startswith(prefix) and s.state == 'completed']


class Verdict:
    def __init__(self, quest, run):
        self.quest, self.run = quest, run
        self.report = []       # (stage, rung or None, yes/no, evidence)
        self.fail = None       # (rung, stage, detail)
        self.legs = []
        self.infos = []

    def no(self, rung, stage, detail):
        if self.fail is None:
            self.fail = (rung, stage, detail)
        self.report.append((stage, rung, False, detail))

    def yes(self, rung, stage, detail):
        self.report.append((stage, rung, True, detail))

    def judge(self):
        if self.run['refused'] is not None:
            self.no(0, 'start', 'the script was refused: %s' % self.run['refused'])
            return self
        stages = {s.id: s for s in self.run['stages']}
        failure = self.run['failure']
        for spec in self.quest['stages']:
            st = stages.get(spec['id'])
            if st is None:     # a stage the run never reached: the stage where it stopped (judged) says why
                if failure is None and self.run['done'] is not None:
                    self.no(None, spec['id'], 'the stage never started (no completed "echo ladder %s:" step)'
                            % spec['id'])
                break
            stopped = failure is not None and failure[0] == spec['id']
            # a stage the run went through, or the last one of a log that ends without its done line: every rung
            # it has must show its evidence; the stage where a step failed: that step decides, after the rungs before
            getattr(self, 'stage_' + spec['kind'])(spec, st, failure[1] if stopped else None)
            if self.fail or stopped:
                break
        if self.fail is None and failure is not None:
            self.no(None, failure[0], 'step failed: %s' % failure[1].shown())
        if self.fail is None and self.run['done'] is None:
            self.no(None, self.run['stages'][-1].id if self.run['stages'] else 'start',
                    'the run did not end (no "dbgscript ... done" line)')
        if self.fail is None and self.run['done'][0] != 'completed':
            self.no(None, self.run['stages'][-1].id if self.run['stages'] else 'start',
                    'dbgscript done: %s %s' % self.run['done'])
        return self

    def interrupted(self, step):
        """The event whose handler stopped STEP, if one did."""
        if not step.detail.startswith('handler '):
            return ''
        events = [event for no, event, handler, sid in self.run['events'] if no < step.no]
        return ': interrupted by %s, which the run has no answer for' % (events[-1] if events else 'an event')

    # ---- the stages ----
    def stage_start(self, spec, st, failed):
        if failed is not None:
            return self.no(0, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in texts(st))]
        if missing:
            return self.no(0, st.id, 'no line for %s' % ', '.join(missing))
        # the game's state as well as the line: each state check a completed step after the load (a log that ends
        # between the line and them shows the line alone)
        loaded = completed(st, 'waitfor loaded')
        after = [s for s in st.steps if loaded and s.no > loaded[0].no and s.state == 'completed']
        missing = [what for rx, what in spec.get('state', ()) if not any(re.search(rx, s.text) for s in after)]
        if missing:
            return self.no(0, st.id, 'no completed check after the load of %s' % ', '.join(missing))
        got = [t for t in texts(st) if any(re.search(rx, t) for rx, _ in spec.get('lines', ()))]
        self.yes(0, st.id, '; '.join(got[:1] + [s.shown() for s in st.steps if s.text.startswith('assert ')]) +
                 ' (the master: %s)' % spec['master'])

    def stage_road(self, spec, st, failed):
        for n, what, lines, steps in st.legs:
            dones = ix_lines([t for _, t in lines])
            last = dones[-1] if dones else None
            self.legs.append({'leg': n, 'what': what, 'outcome': last[1] if last else 'no done line',
                              'kind': last[4] if last else '', 'place': last[3] if last else '',
                              'route': last[5] if last else '', 'seconds': round(sum(s.secs for s in steps), 1),
                              'tries': sum(1 for s in steps if s.text.startswith(('dbg goto', 'dbg interact'))
                                           and s.state != 'skipped'),
                              'fights': sum(1 for s in steps if s.text.startswith('dbg fightallhostiles')
                                            and s.state != 'skipped')})
        if failed is not None:
            leg = st.legs[-1] if st.legs else None
            dones = ix_lines([t for _, t in leg[2]]) if leg else []
            return self.no(2, st.id, '%sstep failed: %s%s; the last done line: %s' % (
                'leg %d of %d: ' % (leg[0], spec['legs']) if leg else '', failed.shown(), self.interrupted(failed),
                dones[-1][6] if dones else 'none'))
        bad = [lg for lg in self.legs if lg['outcome'] not in ('reached', 'door used')]
        if len(st.legs) != spec['legs'] or bad:
            return self.no(2, st.id, '%d of %d legs%s' % (len(st.legs), spec['legs'], ''.join(
                '; leg %d ended %s' % (lg['leg'], lg['outcome']) for lg in bad)))
        kinds = {}
        for lg in self.legs:
            kinds[lg['kind']] = kinds.get(lg['kind'], 0) + 1
        self.yes(2, st.id, '%d legs: %s' % (len(self.legs), ', '.join('%d %s' % (v, k) for k, v in sorted(kinds.items()))))

    def stage_talk(self, spec, st, failed):
        """A conversation's stage: rungs 1 to 3 (when the stage walks up to the speaker) and 4 to 8. Where a step
        failed, it decides the rung, after the rungs before it; a stage the run went through shows them all."""
        lines = texts(st)
        rung, why = self.classify(spec, st, failed) if failed is not None else (None, '')
        if spec.get('approach'):
            if rung is None or rung > 1:
                alive = completed(st, 'waitfor alive')
                where = completed(st, 'assert map ' + spec['map'])
                if not alive or not where:
                    return self.no(1, st.id, 'no completed %s' % ' and '.join(
                        w for w, ok in (('waitfor alive "%s"' % spec['speaker'], alive),
                                        ('assert map %s' % spec['map'], where)) if not ok))
                self.yes(1, st.id, '%s; %s' % (alive[-1].shown(), where[-1].shown()))
            done = ix_lines(lines, 'interact')
            if rung is None or rung > 2:
                if not done or done[-1][1].startswith('failed'):
                    return self.no(2, st.id, done[-1][6] if done else 'no interact done line')
                self.yes(2, st.id, done[-1][6])
            if rung is None or rung > 3:
                if done[-1][1] != 'dialogue opened':
                    return self.no(3, st.id, done[-1][6])
        oks = [m for m in (AD_OK.match(t) for t in lines) if m and m.group('topic') is not None]
        opened = [t for t in lines if AD_OPEN.match(t)]
        if rung is None or rung > 3:
            if not opened:
                return self.no(3, st.id, 'no "Autodialogue: conversation open" line')
            self.yes(3, st.id, opened[0])
        steps = [(step_id(sid), topic) for sid, topic in spec['steps']]
        if rung is None or rung > 4:
            topics = [(i, sid) for i, (sid, _) in enumerate(steps) if not sid.startswith('choice:')]
            for i, sid in topics:
                if i >= len(oks) or oks[i].group('step') != sid:
                    return self.no(4, st.id, 'no OK line for %s' % sid)
            self.yes(4, st.id, ', '.join(sid for _, sid in topics))
        if rung is None or rung > 5:
            for i, (sid, topic) in enumerate(steps):
                if i >= len(oks):
                    if rung is None:
                        return self.no(5, st.id, 'no OK line for step %d, %s' % (i + 1, sid))
                    break
                m = oks[i]
                if m.group('step') != sid or m.group('topic').casefold() != topic or int(m.group('entry')) < 0:
                    return self.no(5, st.id, '%s (expected %s, topic "%s")' % (m.group(0), sid, topic))
            picked = ['%s: topic "%s", INFO entry %s' % (m.group('step'), m.group('topic'), m.group('entry'))
                      for m in oks[:len(steps)]]
            self.infos += [{'stage': st.id, 'picked': p} for p in picked]
            self.yes(5, st.id, '; '.join(picked) + ' (entries of the dialogue table; the master: %s)' % spec['master'])
        if rung is None or rung > 6:
            for rx, what in spec['effects']:
                if not any(re.search(rx, t, re.I) for t in lines):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            self.yes(6, st.id, '; '.join(what for _, what in spec['effects']) or
                     'no effect beyond the journal that prints an Event line')
        quest, index = spec['journal']
        jline = None
        for no, t in st.lines:
            m = JOURNAL.match(t)
            if m and m.group('quest').casefold() == quest.casefold() and int(m.group('index')) == index:
                jline = (no, t)
                break
        if rung is None or rung > 7:
            if jline is None:
                seen = [t for t in lines if JOURNAL.match(t)]
                return self.no(7, st.id, 'no Event line for %s index %d%s' % (
                    quest, index, '; seen: %s' % seen[-1] if seen else ''))
            self.yes(7, st.id, jline[1])
        if rung is None or rung > 8:
            notice = [t for no, t in st.lines if no > jline[0] and NOTICE.match(t)]
            if not notice:
                return self.no(8, st.id, 'no Journal notice line after: %s' % jline[1])
            self.yes(8, st.id, notice[0])
        if rung is not None:
            self.no(rung, st.id, why)

    def classify(self, spec, st, failed):
        """The rung of a talk stage's failing step, and why: its own kind and the lines it waited for."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith(('waitfor alive', 'assert map')):
            return 1, why
        if t.startswith(('assert journal', 'assert item', 'assert health')) and not ix_lines(before, 'interact'):
            return 0, why     # the state the stage begins with
        if t.startswith(('waitfor line "interact: done', 'dbg interact')):
            done = ix_lines(before, 'interact')
            if not done:
                return 2, why + '; no interact done line'
            if done[-1][1] in ('failed: not found', 'failed: missing reference'):
                return 1, why + '; ' + done[-1][6]
            return (2 if done[-1][1].startswith('failed') else 3), why + '; ' + done[-1][6]
        if t.startswith(('waitfor line "Autodialogue: done', 'dbg autodialogue')):
            done = [x for x in before if AD_DONE.match(x) or AD_REFUSED.match(x)]
            last = done[-1] if done else ''
            m = AD_FAIL_STEP.match(last) or AD_FAIL.match(last)
            if AD_REFUSED.match(last) or (m and m.group('kind') == 'NOT OPENED'):
                return 3, why + '; ' + last
            if m and m.group('kind') == 'TARGET NOT FOUND' and m.re is AD_FAIL_STEP \
                    and m.group('step').startswith(('topic:', 'link:')):
                return 4, why + '; ' + last
            return 5, why + '; ' + (last or 'no Autodialogue done line')
        if t.startswith(('waitfor item', 'assert item')):
            return 6, why
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        if t.startswith('waitfor screen'):
            return 3, why + '; the window did not close'
        return 5, why

    def stage_kept(self, spec, st, failed):
        if failed is not None:
            return self.no(9, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        missing = [what for rx, what in spec['lines'] if not any(re.search(rx, t) for t in texts(st))]
        if missing:
            return self.no(9, st.id, 'no line for %s' % ', '.join(missing))
        checks = [s for s in st.steps if s.text.startswith(('assert ', 'waitfor alive'))]
        self.yes(9, st.id, '; '.join(s.shown() for s in checks))

    def stage_end(self, spec, st, failed):
        if failed is not None:
            self.no(None, st.id, 'step failed: %s' % failed.shown())

    # ---- the result ----
    def result_line(self):
        if self.fail:
            rung, stage, detail = self.fail
            if rung is None:
                return 'QUEST RESULT FAIL (stage %s, outside the ladder): %s' % (stage, detail)
            return 'QUEST RESULT FAIL rung %d %s (stage %s): %s' % (rung, RUNGS[rung], stage, detail)
        walked = sum(1 for lg in self.legs if lg['kind'] != 'teleport-assisted')
        return 'QUEST RESULT PASS: rungs 0 to 9 held; the road %d legs, %d without a teleport' % (len(self.legs), walked)

    def lines(self):
        out = ['QUEST %s: %s' % (self.run['name'], self.quest['title'])]
        for st in self.run['stages']:
            what = '%d legs' % len(st.legs) if st.legs else st.what or 'before the first marker'
            out.append('stage %s: %s (%.1f s of steps)' % (st.id, what, st.secs()))
        for lg in self.legs:
            out.append('  leg %d: %s, %s, %.1f s, %d tr%s%s; at %s; route %s' % (
                lg['leg'], lg['outcome'], lg['kind'] or 'no kind', lg['seconds'], lg['tries'],
                'y' if lg['tries'] == 1 else 'ies', ', %d fight%s' % (lg['fights'], '' if lg['fights'] == 1 else 's')
                if lg['fights'] else '', lg['place'] or 'unknown', lg['route'] or 'unknown'))
        for no, event, handler, sid in self.run['events']:
            out.append('event %s in stage %s: handler %s' % (event, sid, handler))
        for stage, rung, ok, detail in self.report:
            out.append('%s rung %s%s: %s: %s' % (stage, rung if rung is not None else '-',
                                                ' ' + RUNGS[rung] if rung is not None else '', 'yes' if ok else 'NO',
                                                detail))
        out.append(self.result_line())
        return out

    def as_json(self):
        rung, stage, detail = self.fail if self.fail else (None, None, None)
        return {'quest': self.run['name'], 'result': 'FAIL' if self.fail else 'PASS', 'rung': rung,
                'rung_name': RUNGS.get(rung) if rung is not None else None, 'stage': stage, 'detail': detail,
                'stages': [{'stage': s.id, 'what': '%d legs' % len(s.legs) if s.legs else s.what,
                            'step_seconds': round(s.secs(), 1)}
                           for s in self.run['stages']],
                'legs': self.legs, 'infos': self.infos,
                'events': [{'event': e, 'handler': h, 'stage': s} for _, e, h, s in self.run['events']],
                'ladder': [{'stage': s, 'rung': r, 'ok': ok, 'evidence': d} for s, r, ok, d in self.report]}


def verdict(lines, quest=None):
    """The verdict of the last quest run in LINES (a list of console lines), or None when there is none."""
    run = read_run(lines, quest)
    if run is None:
        return None
    return Verdict(QUESTS[run['name']], run).judge()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('log', type=Path, help='the run\'s console log (RUN/logs/console.log)')
    p.add_argument('--quest', choices=sorted(QUESTS), help='the quest macro (default: the last one the log ran)')
    p.add_argument('--json', action='store_true', help='the verdict as JSON')
    a = p.parse_args(argv)
    try:
        lines = a.log.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError as e:
        print('QUEST RESULT NONE: %s' % e)
        return 2
    v = verdict(lines, a.quest)
    if v is None:
        print('QUEST RESULT NONE: no run of %s in %s' % (a.quest or 'a known quest macro (%s)' % ', '.join(sorted(QUESTS)),
                                                       a.log))
        return 2
    print(json.dumps(v.as_json(), indent=1) if a.json else '\n'.join(v.lines()))
    return 1 if v.fail else 0


if __name__ == '__main__':
    sys.exit(main())
