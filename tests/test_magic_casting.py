# SPDX-License-Identifier: GPL-3.0-only
"""MAGIC-CAST-TRACKER-74: tools/magic_casting.py: the catalog, the batch sessions the engine takes (no line over 255
characters, comments included), the verdict on synthetic console logs (the Scroll of Icarian Flight passing, failing
with no change, a scroll not used up, a read missing, a script the engine refused), the sealed ledger and its check's
refusals."""
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

import magic_casting as mc  # noqa: E402

ICARIAN = 'sc_icarianflight'


def cast(cid):
    return next(c for c in mc.catalog() if c['id'].lower() == cid)


def fake_run(folder, text, plan, tries, details, printed=None, states=None, stamp=None, image=None):
    """A run folder of the harness for the session TEXT: script.txt, logs/console.log with one step line for every
    step of the script (DETAILS {script line: what the step saw}, PRINTED {script line: lines printed before its step
    line}, STATES {script line: its end state}), SESSION-REPORT.json."""
    folder = Path(folder)
    (folder / 'logs').mkdir(parents=True)
    (folder / 'script.txt').write_text(text, encoding='utf-8')
    lines, body, inside = [], [], 0
    for line in text.split('\n'):
        if line.startswith('awdbg '):
            inside = int(line.split()[2])
            continue
        if inside:
            body.append(line)
            inside -= 1
    steps = [(no, x) for no, x in enumerate(body, 1) if x.strip() and not x.startswith('#')]
    for k, (no, x) in enumerate(steps, 1):
        lines += (printed or {}).get(no, [])
        detail = (details or {}).get(no)
        lines.append('batch dbgs1-%d step %d/%d %s in 0.000 s: %s%s at %s:%d' % (
            1 + (k - 1) // 64, (k - 1) % 64 + 1, min(64, len(steps)), (states or {}).get(no, 'completed'), x,
            (' (%s)' % detail) if detail else '', plan['script'], no))
    (folder / 'logs' / 'console.log').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (folder / 'SESSION-REPORT.json').write_text(json.dumps({
        'image': image or 'ws8/build/2026_12_15_v0.0.74-dev5_full-v0.0.74-dev5_de10711/image',
        'stamp_end': stamp or '2026-12-15 17:20 +0200 / 2026-12-15 15:20 UTC'}), encoding='utf-8')
    return folder


def icarian_run(folder, before=35, during=1035, after=35, left='6', used_state='completed', used_after=0):
    text, plan, tries = mc.batch_text('test-icarian', [[cast(ICARIAN)]])
    t = tries[0]
    r = {p: no for p, no in t['reads']['before']}
    d = {p: no for p, no in t['reads']['during']}
    a = {p: no for p, no in t['reads']['after']}
    details = {t['give'] + 1: 'item %s: 1 carried' % ICARIAN, r['item ' + ICARIAN]: 'item %s: 1 carried' % ICARIAN,
               r['skill acrobatics']: 'Acrobatics %d' % before,
               t['used']: 'item %s: %d carried' % (ICARIAN, used_after),
               d['skill acrobatics']: 'Acrobatics %d' % during, a['skill acrobatics']: 'Acrobatics %d' % after}
    printed = {plan['head']['place']: ['goto: done: failed: not found: no placed magiccast_place; at map gym, '
                                       'Interior, cell "Stats Gym", local 100 -20 17, facing E 090 P:0']}
    if left is not None:
        printed[t['report_during']] = [' effect 83 arg 20 magnitude 1000 %s s left (an item\'s)' % left]
    return fake_run(folder, text, plan, tries, details, printed, {t['used']: used_state})


PLACE = ['goto: done: failed: not found: no placed magiccast_place; at map gym, Interior, cell "Stats Gym", '
         'local 100 -20 17, facing E 090 P:0']


def counts(name, cost, chance, cast_n=0, failed=0, refused=0):
    return 'Selected: %s, cost %d, chance %d %%; %d cast, %d failed, %d refused, %d landed' % (
        name, cost, chance, cast_n, failed, refused, cast_n)


def spell_run(folder, cid, values, cast_n=1, failed=0, refused=0, chance=100, magicka=(100, 70), second=None,
              extra=None):
    """A run of one spell or power try: VALUES {probe: (before, during, after)} for the player's reads (a skill or
    attribute) and the partner's (partner GetHealth ...), the counts after the cast (CAST_N, FAILED, REFUSED), the
    magicka before and after; a power's second cast's counts SECOND (cast, refused)."""
    c = cast(cid)
    text, plan, tries = mc.batch_text('test-' + cid.replace(' ', '-'), [[c]])
    t = tries[0]
    details, printed = {}, {plan['head']['place']: PLACE}
    printed[t['select']] = ['Selected %s: cost %d, chance %d %%.' % (c['name'], c['cost'], chance)]
    printed[t['report_before']] = [counts(c['name'], c['cost'], chance)]
    first = counts(c['name'], c['cost'], chance, cast_n, failed, refused)
    if c['kind'] == 'power':
        printed[t['report_first']] = [first]
        s = second or (0, 1)
        printed[t['report_during']] = [counts(c['name'], c['cost'], chance, cast_n + s[0], failed, refused + s[1])]
    else:
        printed[t['report_during']] = [first]
    for phase, at in (('before', 0), ('during', 1), ('after', 2)):
        for probe, no in t['reads'][phase]:
            if probe == 'magicka':
                v = magicka[0 if phase == 'before' else 1]
                details[no] = 'magicka %d of 100' % v
            elif probe.startswith('partner '):
                v = (extra or {}).get(probe, values.get(probe))
                if v is not None and v[at] is not None:
                    w = probe.split()
                    printed[no] = ['%s%s -> %s' % (w[1].lower(), (' ' + w[2]) if len(w) > 2 else '', v[at])]
            elif probe in values:
                details[no] = '%s %d' % (probe.split()[1].capitalize(), values[probe][at])
    return fake_run(folder, text, plan, tries, details, printed), text, t


class CatalogTests(unittest.TestCase):
    def test_counts_and_icarian_flight(self):
        data = mc.load(mc.CATALOG)
        self.assertEqual(data['counts'], {'scroll': 134, 'spell': 924, 'power': 20})
        c = cast(ICARIAN)
        self.assertEqual(c['kind'], 'scroll')
        self.assertEqual(c['effects'], [{'effect': 83, 'skill': 20, 'attribute': -1, 'range': 'self', 'area': 0,
                                         'duration': 7, 'min': 1000, 'max': 1000}])

    def test_catalog_in_its_written_form(self):
        self.assertEqual(mc.catalog_text(mc.catalog()), (mc.ROOT / mc.CATALOG).read_text(encoding='utf-8'))


class BatchTests(unittest.TestCase):
    def test_icarian_flight_comes_first(self):
        plan = mc.batch_plan()
        first = next(iter(plan.values()))
        self.assertEqual(first[0][0]['id'].lower(), ICARIAN)

    def test_every_batch_the_engine_takes(self):
        """No line of any batch's script over 255 characters (a comment's included: the engine refuses the whole
        script for one), every script under 64 KiB, every step read by the macro library's step reader."""
        for path, text in mc.batch_files().items():
            self.assertEqual(mc.check_steps(text), [], path)
            body = text.split('\n')
            self.assertTrue(all(len(x) <= mc.LINE_MAX for x in body if not x.startswith('# magiccast ')), path)

    def test_committed_batches_are_current(self):
        files = mc.batch_files()
        for path, text in files.items():
            self.assertEqual((mc.ROOT / path).read_text(encoding='utf-8'), text, path)

    def test_batches_are_listed_source_files(self):
        """Every batch is a listed source file of the release, and the release's file check takes it as plain text
        (a .session outside the macro library was refused as an unexpected file type)."""
        import release
        listed = set(json.loads((mc.ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        allowed = set(release.allowed_files(mc.ROOT))
        for path in mc.batch_files():
            self.assertIn(path, listed)
            self.assertIn(path, allowed)

    def test_long_comment_is_wrapped(self):
        """A try whose comment line is long (the Scroll of Lord Mhas' Vengeance: six bound items, 262 characters in
        one line, refused whole by the engine on 2026-12-15) is written as several comment lines."""
        c = cast('sc_lordmhasvengeance')
        text, plan, tries = mc.batch_text('test-long', [[c]])
        self.assertEqual(mc.script_problems(text), [])
        self.assertIn('# try 1: Scroll of Lord Mhas', text)

    def test_line_over_the_limit_refused(self):
        script = ['dbg ver', '# ' + 'x' * 254, 'sleep 1']
        text = 'awdbg magic/t %d\n%s\nscript magic/t\n' % (len(script), '\n'.join(script))
        bad = mc.script_problems(text)
        self.assertEqual(len(bad), 1)
        self.assertIn('256 characters, over 255', bad[0])
        self.assertIn('script magic/t line 2', bad[0])
        self.assertTrue(mc.check_steps(text))

    def test_generator_refuses_a_step_over_the_limit(self):
        c = dict(cast(ICARIAN), id='sc_' + 'x' * 260)
        with self.assertRaises(ValueError):
            mc.batch_text('test-refused', [[c]])

    def test_awdbg_count_must_hold(self):
        self.assertTrue(mc.script_problems('awdbg magic/t 3\ndbg ver\n'))

    def test_touch_spell_session(self):
        """A spell cast on touch (Heal Companion, Restore Health 6-15 on touch): a new gym partner, its health
        lowered and read with the console's getter, the spell learnt and selected, god mode off for the cast only,
        whether the effect is on the partner read during and after; the engine takes the script."""
        text, plan, tries = mc.batch_text('test-touch', [[cast('heal companion')]])
        self.assertEqual(mc.check_steps(text), [])
        body = [x for x in text.split('\n') if x and not x.startswith('#')]
        want = ['dbg despawn all', 'dbg gym spawn vori', 'sleep 3', 'dbg give spell "heal companion"', 'sleep 1',
                'vori->ModCurrentHealth -30', 'vori->GetHealth', 'dbg cast spell "heal companion"',
                'waitfor line "Selected " timeout 5', 'dbg cast spell', 'assert magicka >= 0', 'dbg godmode off',
                'dbg cast now', 'sleep 3', 'assert magicka >= 0', 'dbg godmode on', 'sleep 1', 'vori->GetEffect 75',
                'dbg cast spell', 'sleep 6', 'vori->GetHealth', 'vori->GetEffect 75', 'dbg cast spell']
        start = body.index('dbg despawn all')
        self.assertEqual(body[start:start + len(want)], want)
        self.assertIn('dbg maxstats', body)
        t = tries[0]
        self.assertEqual(t['partner'][0], 'vori')
        self.assertEqual([p for p, _ in t['reads']['after']], ['partner GetHealth', 'partner GetEffect 75'])

    def test_groups_cover_every_cast(self):
        """Every cast of the catalog with an id the console can type is in exactly one batch."""
        seen = {}
        for name, rounds in mc.batch_plan().items():
            for r in rounds:
                for c in r:
                    key = (c['kind'], c['id'].lower())
                    self.assertNotIn(key, seen, name)
                    seen[key] = name
        want = {(c['kind'], c['id'].lower()) for c in mc.catalog() if c['effects'] and mc.batchable(c)}
        self.assertEqual(set(seen), want)

    def test_a_long_effect_is_not_waited_for_and_is_taken_off(self):
        c = cast('aralor\'s intervention')   # Fortify Personality 5 for 2880 s on touch
        self.assertTrue(mc.lingers(c['effects'][0]))
        self.assertEqual(mc.seconds(c), 1)
        text, plan, tries = mc.batch_text('test-long', [[c]])
        self.assertIn('player->RemoveSpellEffects "aralor\'s intervention"', text)


class VerdictTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def judged(self, **kw):
        run = icarian_run(self.dir / 'run', **kw)
        batch, judged, place, sha = mc.verdict(run)
        return judged[0], place

    def test_icarian_flight_passes(self):
        j, place = self.judged()
        self.assertEqual(j['result'], mc.PASS)
        self.assertEqual(j['rule']['result'], mc.PASS)
        e = j['effects'][0]
        self.assertEqual(e['result'], mc.PASS)
        self.assertIn('Acrobatics 35 before, 1035 during (+1000), 35 after', e['numbers'])
        self.assertTrue(place.startswith('map gym, Interior'))

    def test_no_change_fails(self):
        j, _ = self.judged(during=35)
        self.assertEqual(j['result'], mc.FAILED)
        self.assertEqual(j['effects'][0]['result'], mc.FAILED)
        self.assertIn('up by 1000 expected', j['effects'][0]['why'])

    def test_not_back_after_its_end_fails(self):
        j, _ = self.judged(after=1035)
        self.assertEqual(j['effects'][0]['result'], mc.FAILED)
        self.assertIn('not back', j['effects'][0]['why'])

    def test_scroll_not_used_up_fails(self):
        j, _ = self.judged(used_state='timed-out', used_after=1)
        self.assertEqual(j['rule']['result'], mc.FAILED)
        self.assertEqual(j['result'], mc.FAILED)

    def test_a_missing_read_is_never_a_pass(self):
        run = icarian_run(self.dir / 'run')
        log = run / 'logs' / 'console.log'
        log.write_text('\n'.join(x for x in log.read_text(encoding='utf-8').split('\n')
                                 if 'Acrobatics 1035' not in x) + '\n', encoding='utf-8')
        batch, judged, place, sha = mc.verdict(run)
        self.assertEqual(judged[0]['effects'][0]['result'], mc.UNMEASURED)
        self.assertEqual(judged[0]['result'], mc.UNMEASURED)

    def test_refused_script_reads_as_never_reached(self):
        """The engine refused the whole script (a line over 255 characters): no step ran, nothing is a pass."""
        text, plan, tries = mc.batch_text('test-icarian', [[cast(ICARIAN)]])
        run = self.dir / 'refused'
        (run / 'logs').mkdir(parents=True)
        (run / 'script.txt').write_text(text, encoding='utf-8')
        (run / 'logs' / 'console.log').write_text('dbgscript magic/test-icarian.awdbg refused: line 91 is longer '
                                                  'than 255 characters (nothing of it runs)\n', encoding='utf-8')
        batch, judged, place, sha = mc.verdict(run)
        self.assertEqual(judged[0]['result'], mc.UNMEASURED)
        self.assertEqual(judged[0]['rule']['why'], 'the run never reached this try (no step of it ran)')
        self.assertIn('line 91 is longer than 255', batch['refused'])
        with self.assertRaises(SystemExit) as cm:   # a harness failure is no try: nothing sealed
            mc.record(run, 'v0.0.74-dev5', 'de107114e', path=self.dir / 'casts.json')
        self.assertIn('no cast was tried', str(cm.exception))
        self.assertFalse((self.dir / 'casts.json').exists())


class GetterTests(unittest.TestCase):
    """An effect the script functions read (Get<Effect>: Chameleon here) judged by the function's answers."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_of(self, values, magnitude=50, plan_edit=None):
        cid = 'sc_golnaraseyemaze'   # Chameleon 25-75 for 60 s on self
        text, plan, tries = mc.batch_text('test-getter', [[cast(cid)]])
        if plan_edit:
            text, tries = plan_edit(text, tries)
        t = tries[0]
        details = {t['give'] + 1: 'item %s: 1 carried' % cid, t['used']: 'item %s: 0 carried' % cid}
        details.update({no: 'item %s: 1 carried' % cid for p, no in t['reads']['before'] if p.startswith('item ')})
        printed = {plan['head']['place']: PLACE,
                   t['report_during']: [' effect 40 arg -1 magnitude %d 55 s left (an item\'s)' % magnitude]}
        for at, phase in enumerate(('before', 'during', 'after')):
            for p, no in t['reads'][phase]:
                if p == 'player GetChameleon' and values[at] is not None:
                    printed[no] = ['getchameleon -> %d' % values[at]]
        run = fake_run(tempfile.mkdtemp(dir=self.dir) + '/run', text, plan, tries, details, printed)
        return mc.verdict(run)[1][0]['effects'][0]

    def test_session_reads_the_function(self):
        text, plan, tries = mc.batch_text('test-getter', [[cast('sc_golnaraseyemaze')]])
        self.assertEqual(text.count('\nplayer->GetChameleon\n'), 3)
        self.assertEqual(mc.check_steps(text), [])

    def test_a_shield_and_its_resistance_never_share_a_round(self):
        def fake(cid, effect):
            return {'id': cid, 'kind': 'scroll', 'name': cid, 'effects': [
                {'effect': effect, 'skill': -1, 'attribute': -1, 'range': 'self', 'area': 0, 'duration': 30,
                 'min': 20, 'max': 20}]}
        self.assertTrue(mc.domains(fake('a', 4)) & mc.domains(fake('b', 90)))   # Fire Shield, Resist Fire
        self.assertFalse(mc.domains(fake('a', 4)) & mc.domains(fake('b', 91)))  # Fire Shield, Resist Frost

    def test_chameleon_ran_with_its_magnitude_but_is_no_pass(self):
        """The function reads the magnitude on the actor, never what it does: not a pass on its own."""
        e = self.run_of((0, 50, 0))
        self.assertEqual(e['result'], mc.UNMEASURED, e)
        self.assertIn('ran with its magnitude', e['why'])
        self.assertIn('GetChameleon 0 before, 50 during (+50), 0 after', e['numbers'])

    def test_no_change_fails(self):
        e = self.run_of((0, 0, 0))
        self.assertEqual(e['result'], mc.FAILED, e)

    def test_not_back_fails(self):
        e = self.run_of((0, 50, 50))
        self.assertEqual(e['result'], mc.FAILED, e)
        self.assertIn('not back', e['why'])

    def test_no_answer_is_not_measured(self):
        self.assertEqual(self.run_of((0, None, 0))['result'], mc.UNMEASURED)

    def test_a_run_made_before_the_reads_is_judged_by_what_it_read(self):
        """A batch written before the function was read: its try plan names no GetChameleon, so the effect is judged
        by its active effect line, as then."""
        def strip(text, tries):
            lines = []
            for line in text.split('\n'):
                if line.startswith('# magiccast try '):
                    t = json.loads(line[len('# magiccast try '):])
                    for phase in t['reads']:
                        t['reads'][phase] = [x for x in t['reads'][phase] if not x[0].startswith('player ')]
                    line = '# magiccast try ' + json.dumps(t, separators=(',', ':'))
                lines.append(line)
            return '\n'.join(lines), tries
        e = self.run_of((0, 50, 0), plan_edit=strip)
        self.assertEqual(e['result'], mc.UNMEASURED)
        self.assertIn('landed with magnitude 50', e['numbers'])


RESIST_LINE = 'Resistance: %d resistible effects landed on, %d resisted in full, %d reduced; last effect 45 at 0 %%'
SWING_LINE = 'Combat: Vori -> you: chance 34 roll 75 miss (dodges) (thrust, swing 72%)'


class PartnerHeldTests(unittest.TestCase):
    """A Paralyze on the gym partner judged by what it does (no swing while it holds), and a magnitude below the
    scroll's judged by dbg cast spell's resistance counts (scrolls-partner-1 on v0.0.74-dev5: a Paralyze read 1 while
    the partner kept swinging; a touch Paralyze read 0 while on the partner)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_of(self, cid, values, extra):
        run, t = self.make_run(cid, values, extra)
        return mc.verdict(run)[1][0]['effects'], t

    def make_run(self, cid, values, extra):
        c = cast(cid)
        text, plan, tries = mc.batch_text('test-' + cid, [[c]])
        t = tries[0]
        details = {t['give'] + 1: 'item %s: 1 carried' % cid, t['used']: 'item %s: 0 carried' % cid}
        details.update({no: 'item %s: 1 carried' % cid for p, no in t['reads']['before'] if p.startswith('item ')})
        printed = {plan['head']['place']: PLACE}
        for phase, at in (('before', 0), ('during', 1), ('after', 2)):
            for probe, no in t['reads'][phase]:
                v = values.get(probe)
                if v is not None and v[at] is not None:
                    w = probe.split()
                    printed[no] = ['%s%s -> %s' % (w[1].lower(), (' ' + w[2]) if len(w) > 2 else '', v[at])]
        for key, lines in extra(t).items():
            printed[key] = printed.get(key, []) + lines
        return fake_run(tempfile.mkdtemp(dir=self.dir) + '/run', text, plan, tries, details, printed), t

    def porphyry(self, held, after):
        values = {'partner GetParalysis': (0, 1, 0), 'partner GetEffect 45': (None, 1, 0)}
        return self.run_of('sc_sertisesporphyry', values, lambda t: {t['held'][1]: [SWING_LINE] * held,
                                                                     t['wait'][1]: [SWING_LINE] * after})

    def test_the_session_waits_while_it_holds(self):
        text, plan, tries = mc.batch_text('test-held', [[cast('sc_sertisesporphyry')]])   # Paralyze 15 s on target
        t = tries[0]
        self.assertEqual(t['held'][0], 12)
        self.assertLess(t['report_during'], t['held'][1])
        self.assertLess(t['held'][1], t['wait'][1])
        self.assertEqual(mc.check_steps(text), [])

    def test_a_partner_that_swings_while_held_fails(self):
        effects, t = self.porphyry(held=15, after=4)
        self.assertEqual(effects[0]['result'], mc.FAILED, effects[0])
        self.assertIn('swung 15 times in the 12 s it was held', effects[0]['numbers'])

    def test_a_held_partner_passes(self):
        effects, t = self.porphyry(held=0, after=4)
        self.assertEqual(effects[0]['result'], mc.PASS, effects[0])

    def test_no_fight_at_all_is_not_measured(self):
        effects, t = self.porphyry(held=0, after=0)
        self.assertEqual(effects[0]['result'], mc.UNMEASURED, effects[0])

    def soulrot(self, before, now):
        """Drathis' Soulrot: Paralyze 1 for 5 s on touch, read 0 while the effect is on the partner."""
        values = {'partner GetParalysis': (0, 0, 0), 'partner GetEffect 45': (None, 1, 0)}
        return self.run_of('sc_drathissoulrot', values, lambda t: {t['give']: [RESIST_LINE % before],
                                                                   t['report_during']: [RESIST_LINE % now]})[0]

    def test_less_than_its_magnitude_after_a_resistance_is_not_measured(self):
        e = next(x for x in self.soulrot((18, 1, 8), (22, 1, 9)) if x['effect'] == 45)
        self.assertEqual(e['result'], mc.UNMEASURED, e)
        self.assertIn('1 effect(s) of the cast met', e['why'])

    def test_less_than_its_magnitude_with_no_resistance_fails(self):
        e = next(x for x in self.soulrot((18, 1, 8), (22, 1, 8)) if x['effect'] == 45)
        self.assertEqual(e['result'], mc.FAILED, e)

    def domination(self, cid, on):
        values = {'partner GetEffect 118': (None, on, 0), 'partner GetEffect 119': (None, on, 0)}
        effects, t = self.run_of(cid, values, lambda t: {})
        return {x['effect']: x for x in effects if x['effect'] in (118, 119)}

    def test_command_creature_on_a_person_fails(self):
        """scrolls-partner-2 on v0.0.74-dev5: the Scroll of Supreme Domination's Command Creature read 1 on the
        partner, a person, from whom OpenMW drops it."""
        e = self.domination('sc_supremedomination', 1)
        self.assertEqual(e[118]['result'], mc.FAILED, e[118])
        self.assertIn('spelleffects.cpp:537-542', e[118]['why'])
        self.assertEqual(e[119]['result'], mc.UNMEASURED, e[119])

    def test_command_creature_not_on_a_person_is_no_failure(self):
        """The same run: the Scroll of Greater Domination left neither effect on the partner; Command Creature's
        absence is right on a person, Command Humanoid's is a failure."""
        e = self.domination('sc_greaterdomination', 0)
        self.assertEqual(e[118]['result'], mc.UNMEASURED, e[118])
        self.assertEqual(e[119]['result'], mc.FAILED, e[119])

    def test_calm_creature_not_on_a_person_is_no_failure(self):
        """scrolls-partner-3 on v0.0.74-dev5: the Scroll of Dedres' Masterful Eye's Calm Creature was not on the
        partner, a person; OpenMW drops a Creature effect from a person (spelleffects.cpp:56-66, 595-607)."""
        effects, t = self.run_of('sc_dedresmasterfuleye', {'partner GetEffect 50': (None, 0, 0)}, lambda t: {})
        e = next(x for x in effects if x['effect'] == 50)
        self.assertEqual(e['result'], mc.UNMEASURED, e)
        self.assertIn('spelleffects.cpp:56-66, 595-607', e['why'])

    def gonar(self):
        """scrolls-partner-2 on v0.0.74-dev5: the Scroll of Gonar's Goad's Frenzy Creature on the partner, a person."""
        return self.make_run('sc_gonarsgoad', {'partner GetEffect 52': (None, 1, 0)}, lambda t: {})[0]

    def test_a_creature_effect_on_a_person_fails(self):
        e = next(x for x in mc.verdict(self.gonar())[1][0]['effects'] if x['effect'] == 52)
        self.assertEqual(e['result'], mc.FAILED, e)
        self.assertIn('spelleffects.cpp:56-66, 591-594', e['why'])

    def test_a_humanoid_effect_on_a_person_is_judged_as_before(self):
        """Frenzy Humanoid (the Scroll of Monden's Instigator) acts on a person: it landed and ended, not read yet."""
        effects, t = self.run_of('sc_mondensinstigator', {'partner GetEffect 51': (None, 1, 0)}, lambda t: {})
        self.assertEqual(effects[0]['result'], mc.UNMEASURED, effects[0])
        self.assertIn('it landed on the partner and ended', effects[0]['why'])

    def test_rejudge_seals_the_run_again_in_place(self):
        """A run sealed by an older verdict (here: one without the one-kind rule) is judged again from its own folder:
        the row is written anew in its place with its own version, commit and date, and the ledger check holds."""
        run, ledger = self.gonar(), self.dir / 'casts.json'
        icarian = mc.record(icarian_run(self.dir / 'icarian'), 'v0.0.74-dev5', 'de107114e', path=ledger)
        with unittest.mock.patch.dict(mc.ONE_KIND, clear=True):
            old = mc.record(run, 'v0.0.74-dev5', 'de107114e', path=ledger)
        self.assertEqual(old[0]['result'], mc.UNMEASURED)
        count, changed = mc.rejudge(run, path=ledger)
        rows, bad = mc.ledger(ledger)
        self.assertEqual(bad, [])
        self.assertEqual((count, len(changed), len(rows)), (1, 1, 2))
        self.assertEqual(rows[0], icarian[0])
        self.assertEqual(rows[1]['result'], mc.FAILED)
        self.assertEqual((rows[1]['version'], rows[1]['commit'], rows[1]['date']),
                         (old[0]['version'], old[0]['commit'], old[0]['date']))
        self.assertEqual(mc.rejudge(run, path=ledger)[1], [])   # judged again: nothing changes

    def test_rejudge_of_a_run_not_sealed_refused(self):
        with self.assertRaises(SystemExit):
            mc.rejudge(self.gonar(), path=self.dir / 'casts.json')


class DeathTests(unittest.TestCase):
    """The player killed by his own cast (scrolls-self-2 on v0.0.74-dev5: the Scroll of the Ninth Barrier's Poison):
    the session raises his health before such a cast, and a death in a run makes every read after it uncounted."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_cast_that_can_kill_raises_the_health_first(self):
        c = cast('sc_ninthbarrier')
        loss = mc.health_loss(c)
        self.assertGreaterEqual(loss, 100)    # Poison 5 for 20 s: more than a new character's health
        text, plan, tries = mc.batch_text('test-death', [[c]])
        t = tries[0]
        self.assertIn('\nplayer->ModHealth %d\nassert health >= 0\n' % (loss + mc.HEALTH_SPARE), text)
        self.assertLess(t['health_up'][1], t['cast'])
        self.assertEqual(mc.check_steps(text), [])
        self.assertNotIn('ModHealth', mc.batch_text('test-safe', [[cast(ICARIAN)]])[0])

    def test_it_never_shares_a_round_with_a_health_read(self):
        poison = mc.domains(cast('sc_ninthbarrier'))
        heal = next(c for c in mc.catalog() if c['kind'] == 'scroll' and
                    any(e['effect'] == 75 and e['range'] == 'self' for e in c['effects']))
        self.assertTrue(poison & mc.domains(heal))

    def run_with_death(self):
        text, plan, tries = mc.batch_text('test-died', [[cast(ICARIAN)], [cast('sc_golnaraseyemaze')]])
        t, t2 = tries
        r = {p: no for p, no in t['reads']['before']}
        d = {p: no for p, no in t['reads']['during']}
        a = {p: no for p, no in t['reads']['after']}
        details = {t['give'] + 1: 'item %s: 1 carried' % ICARIAN, r['item ' + ICARIAN]: 'item %s: 1 carried' % ICARIAN,
                   r['skill acrobatics']: 'Acrobatics 35', t['used']: 'item %s: 0 carried' % ICARIAN,
                   d['skill acrobatics']: 'Acrobatics 1035', a['skill acrobatics']: 'Acrobatics 35'}
        printed = {plan['head']['place']: PLACE,
                   t['report_during']: [' effect 83 arg 20 magnitude 1000 6 s left (an item\'s)'],
                   t['wait'][1]: ['You have died.']}
        return fake_run(self.dir / 'run', text, plan, tries, details, printed), t, t2

    def test_no_read_after_a_death_counts(self):
        run, t, t2 = self.run_with_death()
        batch, judged, place, sha = mc.verdict(run)
        self.assertEqual(batch['died'], t['wait'][1])
        one, two = judged
        self.assertEqual(one['rule']['result'], mc.PASS)            # used up before the death: it stands
        self.assertEqual(one['effects'][0]['result'], mc.UNMEASURED)  # its after read came after the death
        self.assertIn('died', one['effects'][0]['why'])
        self.assertEqual(one['result'], mc.UNMEASURED)
        self.assertEqual(two['result'], mc.UNMEASURED)
        self.assertIn('died before this try', two['rule']['why'])
        self.assertIn('the player died', '\n'.join(mc.verdict_lines(batch, judged, place)))

    def test_the_tries_after_a_death_are_not_sealed(self):
        run, t, t2 = self.run_with_death()
        rows = mc.record(run, 'v0.0.74-dev5', 'de107114e', path=self.dir / 'casts.json')
        self.assertEqual([r['cast'] for r in rows], [ICARIAN])


class SpellVerdictTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def judged(self, cid, values, **kw):
        run, text, t = spell_run(tempfile.mkdtemp(dir=self.dir) + '/run', cid, values, **kw)
        return mc.verdict(run)[1][0]

    def test_touch_restore_on_the_partner_passes(self):
        j = self.judged('heal companion', {'partner GetHealth': (31, None, 41),
                                           'partner GetEffect 75': (None, 0, 0)}, magicka=(100, 97))
        self.assertEqual(j['rule']['result'], mc.PASS, j['rule'])
        e = j['effects'][0]
        self.assertEqual(e['result'], mc.PASS, e)
        self.assertIn('Health 31 before (lowered by 30), 41 after', e['numbers'])

    def test_touch_restore_without_a_change_fails(self):
        j = self.judged('heal companion', {'partner GetHealth': (31, None, 31),
                                           'partner GetEffect 75': (None, 0, 0)}, magicka=(100, 97))
        self.assertEqual(j['effects'][0]['result'], mc.FAILED)
        self.assertEqual(j['result'], mc.FAILED)

    def test_no_partner_answer_is_not_measured(self):
        j = self.judged('heal companion', {}, magicka=(100, 97))
        self.assertEqual(j['effects'][0]['result'], mc.UNMEASURED)

    def test_self_spell_pays_its_cost_and_passes(self):
        j = self.judged('iron will', {'attribute willpower': (100, 110, 100)})
        self.assertEqual(j['rule']['result'], mc.PASS, j['rule'])
        self.assertIn('magicka 100 before, 70 after (paid 30)', j['rule']['numbers'])
        self.assertEqual(j['effects'][0]['result'], mc.PASS, j['effects'][0])
        self.assertEqual(j['result'], mc.PASS)

    def test_self_spell_paying_the_wrong_cost_fails(self):
        j = self.judged('iron will', {'attribute willpower': (100, 110, 100)}, magicka=(100, 100))
        self.assertEqual(j['rule']['result'], mc.FAILED)
        self.assertIn('paid 0 for a cost of 30', j['rule']['why'])

    def test_a_failed_roll_leaves_the_effects_unread(self):
        j = self.judged('iron will', {'attribute willpower': (100, 100, 100)}, cast_n=0, failed=1, chance=60)
        self.assertEqual(j['rule']['result'], mc.PASS, j['rule'])
        self.assertEqual(j['effects'][0]['result'], mc.UNMEASURED)
        self.assertIn('did not land', j['effects'][0]['why'])

    def test_a_failed_roll_at_full_chance_fails(self):
        j = self.judged('iron will', {'attribute willpower': (100, 100, 100)}, cast_n=0, failed=1, chance=100)
        self.assertEqual(j['rule']['result'], mc.FAILED)

    def test_power_once_a_day(self):
        values = {'attribute luck': (100, 120, 100)}
        j = self.judged('luck_of_the_emperor', values, magicka=(100, 100))
        self.assertEqual(j['rule']['result'], mc.PASS, j['rule'])
        self.assertIn('the second cast: 0 cast, 1 refused', j['rule']['numbers'])
        self.assertEqual(j['effects'][0]['result'], mc.PASS)
        j = self.judged('luck_of_the_emperor', values, magicka=(100, 100), second=(1, 0))
        self.assertEqual(j['rule']['result'], mc.FAILED)
        self.assertIn('not refused', j['rule']['why'])


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.ledger = self.dir / 'casts.json'
        self.run = icarian_run(self.dir / 'run')

    def tearDown(self):
        self.tmp.cleanup()

    def test_sealed_row_written_and_read_back(self):
        rows = mc.record(self.run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)
        self.assertEqual(len(rows), 1)
        back, bad = mc.ledger(self.ledger)
        self.assertEqual(bad, [])
        self.assertEqual(back[0]['result'], mc.PASS)
        self.assertEqual(back[0]['seal'], mc.seal_of(back[0]))
        self.assertEqual(back[0]['version'], 'v0.0.74-dev5')

    def test_edited_row_refused(self):
        mc.record(self.run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)
        text = self.ledger.read_text(encoding='utf-8')
        self.ledger.write_text(text.replace('1035 during', '1036 during'), encoding='utf-8')
        rows, bad = mc.ledger(self.ledger)
        self.assertTrue(any('the seal does not hold' in b for b in bad), bad)

    def test_typed_result_refused(self):
        mc.record(self.run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)
        rows, _ = mc.ledger(self.ledger)
        row = dict(rows[0], result=mc.FAILED)
        row['seal'] = mc.seal_of(row)
        self.ledger.write_text(mc.ledger_text([row]), encoding='utf-8')
        _, bad = mc.ledger(self.ledger)
        self.assertTrue(any('does not follow from its parts' in b for b in bad), bad)

    def test_same_run_twice_refused(self):
        mc.record(self.run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)
        with self.assertRaises(SystemExit):
            mc.record(self.run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)

    def test_hand_form_refused(self):
        mc.record(self.run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)
        data = json.loads(self.ledger.read_text(encoding='utf-8'))
        self.ledger.write_text(json.dumps(data, indent=2), encoding='utf-8')
        _, bad = mc.ledger(self.ledger)
        self.assertTrue(any('not in the form the tool writes' in b for b in bad), bad)

    def test_a_run_that_stopped_seals_only_the_tries_it_reached(self):
        """Two tries; the run's console holds the steps of the first only: one row, the second is no try."""
        text, plan, tries = mc.batch_text('test-two', [[cast(ICARIAN)], [cast('sc_celerity')]])
        run = fake_run(self.dir / 'two', text, plan, tries, {})
        log = run / 'logs' / 'console.log'
        cut = tries[1]['give']
        keep = [x for x in log.read_text(encoding='utf-8').split('\n') if x and int(x.rsplit(':', 1)[1]) < cut]
        log.write_text('\n'.join(keep) + '\n', encoding='utf-8')
        rows = mc.record(run, 'v0.0.74-dev5', 'de107114e', path=self.ledger)
        self.assertEqual([r['cast'] for r in rows], ['sc_icarianflight'])

    def test_version_against_the_image_refused(self):
        with self.assertRaises(SystemExit):
            mc.record(self.run, 'v0.0.74-dev4', 'de107114e', path=self.ledger)
        with self.assertRaises(SystemExit):
            mc.record(self.run, 'v0.0.74-dev5', '7b698c2c0', path=self.ledger)


class ParityTests(unittest.TestCase):
    """docs/magic-parity.json's sightings in play come from the passed tries; a failed try is a part known missing; a
    sighting typed after the tracker began is refused; the typed ones before it are kept, marked by hand."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self, **kw):
        ledger = self.dir / ('casts-%d.json' % len(list(self.dir.glob('casts-*'))))
        mc.record(icarian_run(Path(tempfile.mkdtemp(dir=self.dir)) / 'run', **kw), 'v0.0.74-dev5', 'de107114e',
                  path=ledger)
        return mc.ledger(ledger)[0]

    def test_a_pass_is_a_sighting(self):
        facts = mc.parity_facts(self.rows())
        self.assertEqual(list(facts), [83])
        p = facts[83]['play'][0]
        self.assertEqual((p['version'], p['date'], p['from'], p['casts']), ('v0.0.74-dev5', '2026-12-15', 'casts', 1))
        self.assertIn('Scroll of Icarian Flight', p['seen'])
        self.assertIn('Acrobatics 35 before, 1035 during (+1000)', p['seen'])
        self.assertEqual(facts[83]['missing'], [])

    def test_a_failure_is_a_missing_part(self):
        facts = mc.parity_facts(self.rows(during=35))
        self.assertEqual(facts[83]['play'], [])
        self.assertIn('1 cast failed it in the casting tracker', facts[83]['missing'][0])
        import magic_parity as mp
        engine = {'effect': 83, 'stat': None, 'summon': False, 'per_second': False, 'harmful': False, 'resists': [],
                  'resisted_by': [], 'named': [{'file': 'aw_effects.c', 'function': 'f', 'how': ['read']}]}
        row = {'engine': engine, 'masters': {'sources': dict.fromkeys(mp.SOURCES, 0)}}
        state, missing = mp.state_of(row, {'play': [{'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'seen': 'x'}],
                                           'cast_missing': facts[83]['missing']})
        self.assertEqual(state, 'partial')

    def test_the_last_try_counts(self):
        """A pass and then a failure of the same scroll: the failure is its state."""
        ledger = self.dir / 'casts.json'
        mc.record(icarian_run(self.dir / 'a'), 'v0.0.74-dev5', 'de107114e', path=ledger)
        mc.record(icarian_run(self.dir / 'b', during=35), 'v0.0.74-dev5', 'de107114e', path=ledger)
        facts = mc.parity_facts(mc.ledger(ledger)[0])
        self.assertEqual(facts[83]['play'], [])
        self.assertTrue(facts[83]['missing'])

    def test_hand_sightings(self):
        import magic_parity as mp
        rows = [{'openmw': 'Levitate', 'reference': []}]
        old = {'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'seen': 'x'}
        new = dict(old, date='2026-12-16')
        self.assertEqual(mp.check_evidence({'effects': {'Levitate': {'play': [old]}}}, rows, {}), [])
        bad = mp.check_evidence({'effects': {'Levitate': {'play': [new]}}}, rows, {})
        self.assertTrue(bad and 'casting tracker' in bad[0], bad)
        data = mp.load_json(mp.DATA)
        typed = [p for r in data['rows'] for p in r['play'] if p.get('from') != 'casts']
        self.assertTrue(typed and all(p.get('hand') is True for p in typed))


if __name__ == '__main__':
    unittest.main()
