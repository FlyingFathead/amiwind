# SPDX-License-Identifier: GPL-3.0-only
"""tools/lookbook.py, the confirmed look book (CONFIRMED-LOOKBOOK-67; docs/LOOKBOOK.md): the book and its pages are
well formed and their reference pages rendered; the session of all pages is one journey with one step per page; the
judge passes a page whose game answers hold and fails one whose numbers miss, naming the page (the held light away
from the hand: FP-TORCH-OUT-OF-HAND-67), a page the session stopped in and the pages after it; pictures are compared
over their regions; and the code a page guards (its LOOKBOOK markers) may change only with a recorded pass of that
page: a changed block fails here, naming the page and what to run."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))
import lookbook as lb  # noqa: E402
import journey_smoke as js  # noqa: E402
import camera_marks as cm  # noqa: E402

GOOD_GRIP = ('held light: first person, aw_debug_torch (items/torch.mdl); left hand bone 21, 40 hand vertices, 120 '
             'light vertices; attach point 1.5 units from the hand, nearest vertex 0.2 units from the hand')
BAD_GRIP = GOOD_GRIP.replace('nearest vertex 0.2', 'nearest vertex 14.8')
CENSUS_PAGE, PRISON_PAGE = 'CENSUS-OFFICE-WHOLE', 'PRISON-SHIP-UPPER-DECK-WHOLE'
# the engine's own readouts (console logs of the v0.0.73-dev4 and -dev5 census journeys, 11 December 2026): the office's
# room piece the maintainer clicked, edict 3, at its map placement (dev5) and dropped as the town's dead body (dev4)
PIECE = ['EDICT 3:', 'modelindex       2.0', "origin         '112.0 224.0  48.0'", "angles         '  0.0   0.0   0.0'",
         'classname      func_wall', 'model          *1', 'aw_ref         172861.0']
PIECE_DEV4 = [ln.replace("'112.0 224.0  48.0'", "'112.0 224.0 -13.7'") for ln in PIECE]
BODIES = ('dead bodies: %d at rest or falling here (of 32); 2 tracked, 2 fell, 0 came to rest again (0 on a liquid), 0 '
          'not tracked (the list full), 0 looks from inside a solid, 4791 ticks waited for ground; last drop 0 units')

# the three pages of the week of v0.0.79, the engine's own lines (console logs of 31 December 2026 and 1 January 2027)
VIEW_FIRST = 'View: first person (primary first person), distance 48.0 (7.5..200.0), vanity off, death camera on, retry on'
VIEW_DEATH = VIEW_FIRST.replace('View: first person', 'View: death camera')
ARMS_BARE = ('First-person arms: 8 parts, table progs/humanoid_1st.awsk, frame 28, assembled 3 times, last 9.9 ms; slots '
             '6 7 8 9 11 12 13 14')
ARMS_COVERED = ('First-person arms: 6 parts, table progs/humanoid_1st.awsk, frame 28, assembled 3 times, last 99.2 ms; '
                'slots 6 7 11 12 13 14')
HAND_AXE = 'First-person right hand: progs/items/m1458666dbd4cf71e.mdl, stance 1, on the arms\' weapon bone'
HAND_AXE_GUARD = HAND_AXE.replace('the arms\' weapon bone', 'the baked arms\' tag')
HAND_KNIFE = 'First-person right hand: progs/items/m3fc24091e2c60f71.mdl, stance 6, on the baked arms\' tag'
HAND_EMPTY = 'First-person right hand: no item model drawn'
BLOCKING = 'Blocking: hold to block (AmiWind)%s; blocks: you 0, NPCs 0; guards %d'
LYING = 'Body animation: frame 748/2932, group 7, layers 0, kit 1, water 0, torch 0'
DEATH_FRAMES = ('Death view: the last death\'s first frame drew 320 x %d at 0 0, the first one after it %s (screen 320 x '
                '200, viewsize 100)')
DEATH_PAUSE = 'Death question: 1.5 s after the fall (aw_death_pause, 0 to 10, saved).'


def worn_hands(left, right):
    """The worn list (aw_inventory worn) with LEFT and RIGHT in the two hands' places, as the engine prints it."""
    return ['  worn slot 5: %s' % left, '  worn slot 6: %s' % right, '  worn slot 7: common_shoes_01',
            '  worn slot 8: common_shirt_01', '  worn slot 9: common_pants_01', '  right hand: steel war axe',
            '  left hand: -', '  ammunition: -']


IRON_PAIR = ('iron_gauntlet_left', 'iron_gauntlet_right')
CHITIN_PAIR = ('chitin guantlet - left', 'chitin guantlet - right')
GLOVE_PAIR = ('extravagant_glove_left_01', 'extravagant_glove_right_01')
WEEK_ANSWERS = {
    'wrist_bare': [VIEW_FIRST, ARMS_BARE, HAND_AXE], 'wrist_off': [VIEW_FIRST, ARMS_BARE, HAND_AXE],
    'wrist_iron_worn': worn_hands(*IRON_PAIR), 'wrist_chitin_worn': worn_hands(*CHITIN_PAIR),
    'wrist_glove_worn': worn_hands(*GLOVE_PAIR),
    'wrist_iron': [VIEW_FIRST, ARMS_COVERED, HAND_AXE], 'wrist_chitin': [VIEW_FIRST, ARMS_COVERED, HAND_AXE],
    'wrist_glove': [VIEW_FIRST, ARMS_COVERED, HAND_AXE],
    'shield_worn': ['  right hand: steel war axe', '  left hand: steel_shield', '  ammunition: -'],
    'shield_axe_down': [VIEW_FIRST, ARMS_BARE, HAND_AXE], 'shield_axe_after': [VIEW_FIRST, ARMS_BARE, HAND_AXE],
    'shield_rest': [BLOCKING % ('', 0)], 'shield_guard': [BLOCKING % (', guarding', 1)],
    'shield_axe_up': [VIEW_FIRST, ARMS_BARE, HAND_AXE_GUARD], 'shield_knife_down': [VIEW_FIRST, ARMS_BARE, HAND_KNIFE],
    'shield_guard_knife': [BLOCKING % (', guarding', 2)], 'shield_knife_up': [VIEW_FIRST, ARMS_BARE, HAND_KNIFE],
    'death_pause': [DEATH_PAUSE, 'Saved Quicksave (27282 bytes, generation 45).'], 'death_pause_back': [DEATH_PAUSE],
    'death_first_view': [VIEW_DEATH, LYING, DEATH_FRAMES % (200, '0 x 0 at 0 0')],
    'death_first_after': [VIEW_FIRST, DEATH_FRAMES % (200, '320 x 152 at 0 0')],
    'death_lies': [VIEW_DEATH, LYING, DEATH_FRAMES % (200, '0 x 0 at 0 0')],
    'death_lies_still': [VIEW_DEATH, LYING, DEATH_FRAMES % (200, '0 x 0 at 0 0')],
    'death_end': [VIEW_FIRST, DEATH_FRAMES % (200, '320 x 152 at 0 0')],
}
# the state file's values at the same page's probes: the first question 5 s after the blow, the second 13
WEEK_STATES = {'death_first_from': '83.20', 'death_first_to': '88.10', 'death_second_from': '130.00',
               'death_second_to': '142.90', 'death_lies_screen': 'game'}


def spot_answers(marks):
    """{probe: answer} of every spot of a composed session's marks, as the engine answers at the mark: the travel, the
    recall in place, the position (aw_pos cuts the origin to whole units) and the view (its pitch in the 256 steps the
    client gets)."""
    out = {}
    if not marks:
        return out
    by_name = {m['name']: m for m in (cm.parse_line(ln) for ln in marks['lines'])}
    for page, names in marks['pages'].items():
        for name in names:
            m, p = by_name[name], lb.spot_probes(page, name)
            x, y, z = (int(v) for v in m['point'])
            pitch = round(m['pitch'] / 1.40625) * 1.40625
            out[p['go']] = ['Camera mark %s: travelling.' % name]
            out[p['here']] = ['Camera mark %s: in place.' % name]
            out[p['pos']] = ['position %d %d %d / movement 8' % (x, y, z),
                             'scene %s / no exterior coordinate transform' % m['place']]
            out[p['view']] = ['View: first person (primary first person), distance 60.0 (7.5..200.0), vanity off',
                              'First-person view: the original\'s (aw_fp_view 1): its own field 74 degrees high, the arms '
                              'turn 0.50 of the pitch; view pitch %.1f, arms pitch %.1f' % (pitch, pitch / 2)]
    return out


def answers_for(journey, overrides=None, marks=None):
    """A console log answering every probe of a composed journey as a good run would."""
    overrides = overrides or {}
    good = {}
    spots = spot_answers(marks)
    for name, pr in journey['probes'].items():
        cmd = pr['command']
        if name in spots:
            good[name] = spots[name]
        elif name in WEEK_ANSWERS:
            good[name] = WEEK_ANSWERS[name]
        elif name == 'census_bodies':
            good[name] = [BODIES % 1, '  body ref 288981 edict 3: falling, root 0.2 over its ground at 45.5']
        elif name == 'census_piece':
            good[name] = PIECE
        elif name.startswith('overflow_'):   # the frames at the spot: no shortage line
            good[name] = ['position 0 0 0 / movement 8']
        elif cmd.startswith('aw_inventory worn') and name.startswith('worn_'):
            good[name] = ['  right hand: -', '  left hand: aw_debug_torch']
        elif cmd.startswith('aw_inventory worn'):
            item = {'torch': 'aw_debug_torch', 'lantern': 'light_de_lantern_02', 'candle': 'light_com_candle_05_64',
                    'robe': 'common_shirt_01 common_robe_01'}[name.split('_')[0]]
            good[name] = ['  worn slot 9: %s' % item if name.startswith('robe') else '  right hand: -',
                          '  left hand: %s' % item]
        elif cmd == 'aw_hands':
            good[name] = ['hands state 2 goal 2 frame 0 torch 1 / time 9000', 'attack button 0 latched 0']
        elif cmd == 'aw_camera held':
            good[name] = [GOOD_GRIP]
        elif cmd == 'aw_camera' and name.startswith('view_'):
            # a still named up (the census ceiling) looks up, every other first-person still down at the hands
            up = '_up_' in name
            good[name] = ['View: %s person (primary first person), distance 60.0 (7.5..200.0), vanity off' % (
                'first' if '_first' in name else 'third'),
                'First-person view: the original\'s (aw_fp_view 1): its own field 74 degrees high, the arms turn 0.50 '
                'of the pitch; view pitch %s' % ('-60.0, arms pitch -30.0' if up else '40.0, arms pitch 20.0')]
        elif cmd == 'aw_camera':
            good[name] = ['View: third person', 'Assembled body: 9 parts (scale 1.000 x 1.000), table t; slots 0 1 3',
                          'First-person arms: 3 parts, table x, frame 0, assembled 1 times, last 2.0 ms; slots 1 2']
        elif cmd == 'aw_pos':
            good[name] = ['position 120 340 64 / movement 3']
        elif cmd == 'aw_blockers':
            good[name] = ['position 120 340 64 / movement 3', 'dir 0 frac 1000 solid 0/0 hit none normal 0 0 0']
        elif cmd == 'aw_ui_palette':   # MENU-COLOURS-GAME-PALETTE: the game palette, on the window the page opened
            screen = {'inventory': 'inventory', 'map': 'map', 'journal': 'journal', 'play': 'game'}.get(
                name.split('_', 1)[1], 'window')
            good[name] = ['UI palette: game palette; screen: %s' % screen]
            if screen == 'journal':   # JOURNAL-LOOK-NOT-ORIGINAL-75: the game palette with the journal's three inks;
                # READING-PAPER-BACKGROUNDS-75: and the reading paper's 26 entries while the journal shows the book
                good[name] = ["UI palette: game palette (unshifted) with the reading paper's 26 entries (225-253) and "
                              "the journal's header red, link blue and link-over blue (window inks 240, 236 and 253); "
                              "screen: journal",
                              'Reading paper: 26 bank entries shown (reading/paper-bank.txt, 225-253); 100023 bytes '
                              'held, 100023 at most']
        else:
            good[name] = ['%s -> 1' % cmd]
    good.update(overrides)
    lines = []
    for step in journey['steps']:
        lines.append('%s STEP %d' % (js.MARK, step['step']))
        for name, pr in journey['probes'].items():
            if pr['step'] == step['step'] and pr['kind'] == 'console':
                lines.append('%s PROBE %s' % (js.MARK, name))
                lines += good[name]
    return '\n'.join(lines) + '\n'


def fake_run(d, scripts, overrides=None, result='PASS script, maps/seyda-chim.chim running, 300 s', stop_step=None,
             placed='composed', states=None):
    """A session's logs. STATES: other values of the state file at the probes of WEEK_STATES. PLACED: the marks file its prep.log says it placed as saves/camera-marks.txt (fsuae_session.py
    --id1-place): 'composed' the composed one, a sha256 another, None no line."""
    meta = json.loads((Path(scripts) / 'lookbook.json').read_text(encoding='utf-8'))
    run = Path(d)
    (run / 'logs').mkdir(parents=True, exist_ok=True)
    (run / 'shots').mkdir(parents=True, exist_ok=True)
    prep = ['id1-file=default.cfg 00ff']
    if placed and meta.get('marks'):
        prep.append('id1-place=saves/camera-marks.txt %s' % (meta['marks']['sha256'] if placed == 'composed' else placed))
    (run / 'prep.log').write_text('\n'.join(prep) + '\n', encoding='utf-8')
    steps = []
    for s in meta['journey']['steps']:
        steps.append('10:00:00 cmd echo %s STEP %d' % (js.MARK, s['step']))
        for name, pr in meta['journey']['probes'].items():
            if pr['step'] == s['step'] and name in WEEK_STATES:
                steps += ['10:00:00 cmd echo %s PROBE %s' % (js.MARK, name), '10:00:00 state %s: %s' % (
                    pr['command'].split()[1], dict(WEEK_STATES, **(states or {}))[name])]
        if stop_step and s['step'] == stop_step:
            break
    steps.append('10:05:00 smoke RESULT %s' % result)
    (run / 'logs' / 'steps.log').write_text('\n'.join(steps) + '\n', encoding='utf-8')
    console = answers_for(meta['journey'], overrides, meta.get('marks'))
    if stop_step:
        cut = console.index('%s STEP %d' % (js.MARK, stop_step + 1)) if '%s STEP %d' % (js.MARK, stop_step + 1) in console \
            else len(console)
        console = console[:cut]
    (run / 'logs' / 'console.log').write_text(console, encoding='utf-8')
    return run


class BookTests(unittest.TestCase):
    def test_the_book_is_well_formed(self):
        book = lb.load_book()
        self.assertEqual(lb.check_book(book), [])
        ids = [p['id'] for p in book['pages']]
        for first in ('HELD-LIGHT-IN-HAND', 'ROBE-WORN', 'TELEPORT-ARRIVALS', 'DOCK-GUARD-POST', 'INVENTORY-HINT-PER-KIND',
                      'CLIFF-RACER-WHOLE', 'GAUNTLETS-COVER-WRISTS', 'WEAPON-BESIDE-RAISED-SHIELD',
                      'PLAYER-DEATH-FULL-SCREEN'):
            self.assertIn(first, ids)
        self.assertGreaterEqual(len(book['seeds']), 10)

    def test_every_page_has_its_rendered_reference_page(self):
        self.assertEqual(lb.render(lb.load_book(), check=True), [])

    def test_no_line_of_a_page_ends_in_a_blank(self):
        # a history note is cut at 600 characters, and the cut fell after "also plays " on the player's death page
        cut = 'x' * 588 + ' also plays the sound'
        self.assertTrue(cut[:600].endswith(' also plays '))
        page = next(p for p in lb.load_book()['pages'] if p['id'] == 'PLAYER-DEATH-FULL-SCREEN')
        text = lb.render_page(page, [], {page['register'][0]: {'title': 'T', 'state': 'open', 'found_in': 'v1', 'history': [
            {'at': '2026-10-10', 'note': cut}]}}, '0')
        self.assertIn('- 2026-10-10 ' + cut[:599] + '\n', text)
        # the pages in the tree too: check does not compare the register history, so it is read here
        for path in sorted((ROOT / lb.DOC_DIR).glob('*.md')):
            lines = path.read_text(encoding='utf-8').splitlines()
            self.assertEqual([n for n, ln in enumerate(lines, 1) if ln != ln.rstrip()], [], path.name)
        word = 'x' * 592 + ' also plays the sound'     # a cut inside a word, no note and no date: as they were
        self.assertEqual(lb.event_line('2026-10-10', word), '- 2026-10-10 ' + 'x' * 592 + ' also pl')
        self.assertEqual((lb.event_line('2026-10-10', ''), lb.event_line('', ' a  b ')), ('- 2026-10-10', '- - a b'))

    def test_the_marked_code_is_as_its_pages_last_passed_it(self):
        problems, changed = lb.check_guards(lb.load_book())
        self.assertEqual(problems, [])
        self.assertEqual([lb.changed_message(c) for c in changed], [])

    def test_the_held_light_page_reads_the_engines_grip_line(self):
        # the page picks the number after "nearest vertex"; the engine's dbg camera held prints it there
        page = (ROOT / 'tests/lookbook/held_light_in_hand.txt').read_text(encoding='utf-8')
        self.assertIn('after nearest vertex', page)
        view = (ROOT / 'engine/aga/src/aw_view.c').read_text(encoding='utf-8')
        self.assertIn('nearest vertex %.1f units from the hand', view)
        self.assertIn('if(!Q_strcasecmp(a,"held")){held_report();return;}', view)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('VIDEO|camera held|aw_camera|', catalogue)


class ComposeTests(unittest.TestCase):
    def test_all_active_session_pages_are_one_session(self):
        book = lb.load_book()
        with tempfile.TemporaryDirectory() as d:
            ids = lb.write_session(book, d)
            meta = json.loads((Path(d) / 'lookbook.json').read_text(encoding='utf-8'))
            self.assertEqual(len(meta['journey']['parts']), 1)
            self.assertEqual(list(meta['pages'].values()), ids)
            text = (Path(d) / 'lookbook-session.txt').read_text(encoding='utf-8')
            self.assertIn('cmd aw_debug_hors 0', text)                 # the prelude once, first
            self.assertLess(text.index('aw_debug_hors'), text.index('%s STEP 1' % js.MARK))
            self.assertIn('shot lookbook-held-light-in-hand-torch-first-down', text)
            self.assertNotIn('\nstill ', text)
            self.assertEqual([p['id'] for p in book['pages'] if p['kind'] == 'session' and p['status'] == 'active'], ids)
            self.assertNotIn('INVENTORY-HINT-PER-KIND', ids)               # a draft is not run

    def test_a_resumed_session_starts_at_the_page_after_a_stop(self):
        book = lb.load_book()
        with tempfile.TemporaryDirectory() as d:
            ids = lb.write_session(book, d, start='ROBE-WORN')
            self.assertEqual(ids[0], 'ROBE-WORN')
            self.assertNotIn('HELD-LIGHT-IN-HAND', ids)

    def test_near_and_known(self):
        page = {'id': 'X-PAGE', 'kind': 'session', 'steps': 'x.txt', 'known': 'FP-TORCH-OUT-OF-HAND-67'}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'tests/lookbook').mkdir(parents=True)
            (root / 'tests/lookbook/x.txt').write_text('probe gap aw_camera held\npick g gap after nearest vertex\n'
                                                       'expect g near 1 0.5\nstill a-b\n', encoding='utf-8')
            lines, stills = lb.page_lines(page, root)
        self.assertEqual(stills, ['a-b'])
        self.assertIn('expect known FP-TORCH-OUT-OF-HAND-67 g >= 0.5', lines)
        self.assertIn('expect known FP-TORCH-OUT-OF-HAND-67 g <= 1.5', lines)
        self.assertIn('shot lookbook-x-page-a-b', lines)

    def test_the_page_words_part_and_step_are_refused(self):
        page = {'id': 'X-PAGE', 'kind': 'session', 'steps': 'x.txt'}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'tests/lookbook').mkdir(parents=True)
            (root / 'tests/lookbook/x.txt').write_text('part B\nwait 2\n', encoding='utf-8')
            with self.assertRaises(lb.BookError):
                lb.page_lines(page, root)


class JudgeBase(unittest.TestCase):
    def run_book(self, overrides=None, known=False, mark=None, **kw):
        book = lb.load_book()
        if not known:   # the judge's own verdicts, without the book's known gaps (KnownGapTests below has them)
            for p in book['pages']:
                p.pop('known', None)
        if mark:        # (page id, register id): a known gap set by the test itself, whatever the book carries now
            next(p for p in book['pages'] if p['id'] == mark[0])['known'] = mark[1]
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = td.name
        scripts = Path(d) / 'scripts'
        lb.write_session(book, scripts)
        run = fake_run(Path(d) / 'run', scripts, overrides, **kw)
        ok, lines = lb.judge(book, [(str(scripts), str(run))], Path(d) / 'out')
        report = json.loads((Path(d) / 'out' / 'LOOKBOOK-REPORT.json').read_text(encoding='utf-8'))
        return ok, lines, report


class JudgeTests(JudgeBase):
    def test_a_good_run_passes_every_page(self):
        ok, lines, report = self.run_book()
        self.assertTrue(ok, '\n'.join(lines))
        self.assertTrue(lines[-1].startswith('LOOKBOOK RESULT PASS'), lines[-1])
        self.assertTrue(all(p['state'] == 'PASS' for p in report['pages']))
        # no reference picture yet: the stills are kept and named, not counted
        self.assertTrue(any('no reference picture yet' in s['line'] for p in report['pages'] for s in p['stills']))

    def test_a_light_away_from_the_hand_fails_its_page(self):
        ok, lines, report = self.run_book({'torch_grip_first': [BAD_GRIP]})
        self.assertFalse(ok)
        self.assertIn('LOOKBOOK RESULT FAIL 1 of', lines[-1])
        self.assertIn('HELD-LIGHT-IN-HAND', lines[-1])
        page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any('torch_gap_first <= torch_gap_third+0.5' in c and 'read 14.8' in c for c in page['checks']),
                        page['checks'])
        self.assertEqual(next(p for p in report['pages'] if p['page'] == 'ROBE-WORN')['state'], 'PASS')

    def test_an_old_engine_without_the_readout_fails_the_grip_checks(self):
        usage = ['Usage: dbg camera [first | third | toggle | ... | die]']
        over = {n: usage for n in ('torch_grip_first', 'torch_grip_third', 'lantern_grip_first', 'lantern_grip_third',
                                   'candle_grip_first')}
        ok, lines, report = self.run_book(over)
        self.assertFalse(ok)
        page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any('no number' in c for c in page['checks']))

    def test_the_title_art_palette_in_a_window_fails_the_menu_colours_page(self):
        # MENU-PALETTE-RED-CAST-68: after a start from the title menu by a console command the inventory and the map were
        # drawn through the title art's own palette (v0.0.68-dev7 and before); the page fails on that answer, and on an
        # engine without the readout; the other pages are not touched
        title = ['UI palette: title art palette (gfx/menu.awb); screen: inventory']
        ok, lines, report = self.run_book({'palette_inventory': title})
        self.assertFalse(ok)
        page = next(p for p in report['pages'] if p['page'] == 'MENU-COLOURS-GAME-PALETTE')
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any('title art' in c and c.startswith('FAIL') for c in page['checks']), page['checks'])
        self.assertEqual(next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')['state'], 'PASS')
        # JOURNAL-LOOK-NOT-ORIGINAL-75: the journal shown through the plain game palette (no header red, no link blues:
        # the engine before v0.0.75's journal colours) fails the page too
        plain = ['UI palette: game palette; screen: journal']
        ok, lines, report = self.run_book({'palette_journal': plain})
        self.assertFalse(ok)
        page = next(p for p in report['pages'] if p['page'] == 'MENU-COLOURS-GAME-PALETTE')
        self.assertTrue(any("header red" in c and c.startswith('FAIL') for c in page['checks']), page['checks'])
        # READING-PAPER-BACKGROUNDS-75: the journal's inks without the reading paper (the engine of v0.0.75-dev12, or an
        # image without the paper: the plain pages) fails the page; the other windows' steps pass as before
        inks = ["UI palette: game palette (unshifted) with the journal's header red, link blue and link-over blue "
                "(window inks 240, 236 and 253); screen: journal"]
        ok, lines, report = self.run_book({'palette_journal': inks})
        self.assertFalse(ok)
        page = next(p for p in report['pages'] if p['page'] == 'MENU-COLOURS-GAME-PALETTE')
        failed = [c for c in page['checks'] if c.startswith('FAIL')]
        self.assertTrue(failed and all('palette_journal' in c for c in failed), page['checks'])
        self.assertTrue(any("26 entries" in c for c in failed) and any('26 bank entries' in c for c in failed), failed)
        unknown = ['Unknown command "aw_ui_palette"']
        names = ('palette_inventory', 'palette_map', 'palette_journal', 'palette_stats', 'palette_magic', 'palette_play')
        ok, lines, report = self.run_book({n: unknown for n in names})
        self.assertFalse(ok)
        self.assertEqual(next(p for p in report['pages'] if p['page'] == 'MENU-COLOURS-GAME-PALETTE')['state'], 'FAIL')

    def test_a_light_not_lit_fails_its_page(self):
        ok, lines, report = self.run_book({'torch_hands': ['hands state 0 goal 0 frame 0 torch 0 / time 9000']})
        self.assertFalse(ok)
        page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
        self.assertTrue(any('torch_lit == 1' in c and c.startswith('FAIL') for c in page['checks']))

    def test_a_stop_fails_its_page_and_the_pages_after_it_did_not_run(self):
        ok, lines, report = self.run_book(stop_step=1, result='FAIL walkto 1 2: not reached in 30 s')
        self.assertFalse(ok)
        states = {p['page']: p['state'] for p in report['pages']}
        self.assertEqual(states['HELD-LIGHT-IN-HAND'], 'FAIL')
        self.assertEqual(states['ROBE-WORN'], 'NOT RUN')
        self.assertIn('stopped in this page', next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')['stop'])

    def test_a_fall_after_a_teleport_fails_its_page(self):
        ok, lines, report = self.run_book({'viv_pos1': ['position 120 340 20 / movement 3']})
        self.assertFalse(ok)
        self.assertEqual(next(p for p in report['pages'] if p['page'] == 'TELEPORT-ARRIVALS')['state'], 'FAIL')

    def test_a_still_in_the_wrong_camera_mode_fails_its_page_by_number(self):
        # the idle vanity camera turned a "first" still into a third-person view (2026-11-18): the mode is read before
        # every first- or third-person still, and a wrong one fails the page even when it carries a known gap
        vanity = ['View: vanity orbit (primary first person), distance 60.0 (7.5..200.0), vanity on']
        for known in (False, True):
            ok, lines, report = self.run_book({'view_held_light_in_hand_candle_first_down': vanity}, known=known)
            page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
            self.assertFalse(ok)
            self.assertEqual(page['state'], 'FAIL')
            self.assertTrue(any('View: first person' in c and c.startswith('FAIL') for c in page['checks']), page['checks'])
        with tempfile.TemporaryDirectory() as d:
            lb.write_session(lb.load_book(), d)
            text = (Path(d) / 'lookbook-session.txt').read_text(encoding='utf-8')
        shot = text.index('shot lookbook-held-light-in-hand-torch-first-down')
        self.assertLess(text.rindex('JOURNEY PROBE view_held_light_in_hand_torch_first_down', 0, shot), shot)
        self.assertLess(text.rindex('JOURNEY PROBE worn_held_light_in_hand_torch_first_down', 0, shot), shot)
        self.assertIn('cmd aw_camera vanity off', text)

    def test_a_first_person_still_of_the_hands_looks_down_by_number(self):
        # the maintainer's routine, step 3: the pitch read back; a view not looking down fails the page
        level = ['View: first person (primary first person), distance 60.0, vanity off',
                 'First-person view: the original\'s (aw_fp_view 1): view pitch 0.0, arms pitch 0.0']
        ok, lines, report = self.run_book({'view_held_light_in_hand_lantern_first_steep': level}, known=True)
        page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
        self.assertFalse(ok)
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any('pitch_held_light_in_hand_lantern_first_steep >= 30' in c and c.startswith('FAIL')
                            for c in page['checks']), page['checks'])

    def test_every_still_line_carries_its_variables(self):
        ok, lines, report = self.run_book()
        page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
        line = next(s['line'] for s in page['stills'] if 'torch-first-down' in s['line'])
        for want in ('engine', 'View: first person', 'pitch 40', 'left hand aw_debug_torch', 'local'):
            self.assertIn(want, line)

    def test_a_known_gap_reports_and_does_not_stop(self):
        # a page with a known gap (set here by the test: HELD-LIGHT-IN-HAND carried FP-TORCH-OUT-OF-HAND-67 until its
        # fix, and the book's mark was taken out when it closed): the miss is KNOWN, not counted
        mark = ('HELD-LIGHT-IN-HAND', 'FP-TORCH-OUT-OF-HAND-67')
        ok, lines, report = self.run_book({'torch_grip_first': [BAD_GRIP]}, known=True, mark=mark)
        self.assertTrue(ok, '\n'.join(lines))
        page = next(p for p in report['pages'] if p['page'] == 'HELD-LIGHT-IN-HAND')
        self.assertEqual(page['state'], 'KNOWN')
        self.assertIn('known gaps: HELD-LIGHT-IN-HAND', lines[-1])
        # when its checks pass, the page says the gap closed
        ok, lines, report = self.run_book(known=True, mark=mark)
        self.assertTrue(any('closed: take the known mark out' in ln for ln in lines), lines)
        # a stop in a known page still fails the run
        ok, lines, report = self.run_book(known=True, mark=mark, stop_step=1,
                                          result='FAIL walkto 1 2: not reached in 30 s')
        self.assertFalse(ok)

    def test_a_journey_page_reads_the_journey_result(self):
        book = lb.load_book()
        page = next(p for p in book['pages'] if p['id'] == 'DOCK-GUARD-POST')
        good = 'PASS step 1 (the opening): expect fight_ship == 1\nPASS step 2 (x): y\nJOURNEY RESULT PASS 2/2\n'
        lines, fails = lb.journey_page(page, good)
        self.assertEqual((len(lines), fails), (1, []))
        lines, fails = lb.journey_page(page, good.replace('PASS step 1', 'FAIL step 1'))
        self.assertEqual(len(fails), 1)


def page_of(report, pid):
    return next(p for p in report['pages'] if p['page'] == pid)


class WeekTests(JudgeBase):
    """The pages of the gauntlets over the wrists, the weapon beside the raised shield and the player's death on the whole
    screen: each passes on the engine's lines after its repair and fails on the lines before it, without touching the
    other pages."""

    def verdict(self, pid, overrides, want, **kw):
        ok, lines, report = self.run_book(overrides, **kw)
        page = page_of(report, pid)
        self.assertFalse(ok)
        self.assertEqual(page['state'], 'FAIL', page['checks'])
        self.assertIn('LOOKBOOK RESULT FAIL 1 of', lines[-1])     # this page alone
        failed = [c for c in page['checks'] if c.startswith('FAIL')]
        for w in want:
            self.assertTrue(any(w in c for c in failed), (w, failed))
        return failed

    def test_the_pages_read_lines_that_the_engine_prints(self):
        view = (ROOT / 'engine/aga/src/aw_view.c').read_text(encoding='utf-8')
        for line in ('First-person arms: %d parts', 'First-person right hand: no item model drawn',
                     "Death view: the last death's first frame drew %d x %d at %d %d, the first one after it %d x %d",
                     'Death question: %.1f s after the fall', 'Body animation: frame %d/%d, group %d'):
            self.assertIn(line, view)
        combat = (ROOT / 'engine/aga/src/aw_combat.c').read_text(encoding='utf-8')
        self.assertIn('AW_CombatGuarding()?", guarding":""', combat)
        self.assertIn('Cmd_AddCommand("aw_combat_cmd",command)', combat)
        # the longest pause of the second death is one the engine takes
        self.assertIn('cmd aw_camera deathpause 10\n', (ROOT / 'tests/lookbook/player_death_full_screen.txt')
                      .read_text(encoding='utf-8'))

    def test_the_bare_wrist_under_the_cuff_fails_its_page(self):
        # the v0.0.79-dev3 image: with iron gauntlets on, the arms still drew eight places (session of 1 January 2027)
        before = [VIEW_FIRST, ARMS_BARE, HAND_AXE]
        pid = 'GAUNTLETS-COVER-WRISTS'
        self.verdict(pid, {'wrist_iron': before, 'wrist_chitin': before, 'wrist_glove': before},
                     ('wrist_iron_parts == 6: read 8', 'has wrist_iron ms;', 'wrist_chitin_parts == 6', 'has wrist_glove'))
        # one kind alone is enough, and so are arms that stay covered when the pair is off
        self.verdict(pid, {'wrist_glove': before}, ('wrist_glove_parts == 6',))
        self.verdict(pid, {'wrist_off': [VIEW_FIRST, ARMS_COVERED, HAND_AXE]}, ('wrist_off_parts == 8',))

    def test_a_pair_left_on_from_before_fails_its_page(self):
        # the arms draw the same six places with any pair on: only the worn list tells that the next one never went on
        pid = 'GAUNTLETS-COVER-WRISTS'
        names = lambda probe, pair: tuple('has %s worn slot %d: %s' % (probe, slot, piece)
                                          for slot, piece in zip((5, 6), pair))
        for probe, pair, stale in (('wrist_chitin_worn', CHITIN_PAIR, IRON_PAIR),
                                   ('wrist_glove_worn', GLOVE_PAIR, CHITIN_PAIR)):
            want = names(probe, pair)
            failed = self.verdict(pid, {probe: worn_hands(*stale)}, want)
            self.assertEqual(len(failed), 2, failed)     # the names alone: every number of the arms still passes
            # one hand of the pair left over is enough, and so are the two pieces in each other's places
            self.assertEqual(len(self.verdict(pid, {probe: worn_hands(pair[0], stale[1])}, want[1:])), 1)
            self.assertEqual(len(self.verdict(pid, {probe: worn_hands(pair[1], pair[0])}, want)), 2)
        # the iron pair through the whole page: both later pairs fail, the iron one does not
        failed = self.verdict(pid, {'wrist_chitin_worn': worn_hands(*IRON_PAIR), 'wrist_glove_worn': worn_hands(*IRON_PAIR)},
                              names('wrist_chitin_worn', CHITIN_PAIR) + names('wrist_glove_worn', GLOVE_PAIR))
        self.assertEqual(len(failed), 4, failed)
        # nothing in the hands' places at all
        self.verdict(pid, {'wrist_iron_worn': ['  right hand: steel war axe', '  left hand: -']},
                     names('wrist_iron_worn', IRON_PAIR))

    def test_an_empty_hand_beside_the_raised_shield_fails_its_page(self):
        # v0.0.79-dev2 and -dev3: nothing in the right hand while the shield is up (session of 1 January 2027)
        before = [VIEW_FIRST, ARMS_BARE, HAND_EMPTY]
        pid = 'WEAPON-BESIDE-RAISED-SHIELD'
        self.verdict(pid, {'shield_axe_up': before, 'shield_knife_up': before},
                     ('lacks shield_axe_up', 'shield_axe_up_stance == 1', 'lacks shield_knife_up',
                      'shield_knife_up_stance == 6'))
        self.verdict(pid, {'shield_knife_up': before}, ('lacks shield_knife_up',))
        # a shield that never went up is no check, and neither are guard arms that could not be loaded
        self.verdict(pid, {'shield_guard': [BLOCKING % ('', 0)]}, ('has shield_guard',))
        self.verdict(pid, {'shield_rest': [BLOCKING % ('', 0), 'First-person block appearance or equipped shield '
                                           'unavailable; retaining the current view.']}, ('lacks shield_rest',))

    def test_a_death_in_a_cut_picture_or_an_early_question_fails_its_page(self):
        pid = 'PLAYER-DEATH-FULL-SCREEN'
        # v0.0.79-dev1 and before: no pause word, no line of the death's picture, the question with the fall
        usage = ['Usage: dbg camera [first | third | toggle | ... | die]']
        self.verdict(pid, {'death_pause': usage, 'death_pause_back': usage,
                           'death_first_view': [VIEW_DEATH, LYING], 'death_first_after': [VIEW_FIRST],
                           'death_lies': [VIEW_DEATH, LYING], 'death_lies_still': [VIEW_DEATH, LYING],
                           'death_end': [VIEW_FIRST]},
                     ('death_pause_secs == 1.5', "has death_first_view the last death's first frame drew 320 x 200",
                      'death_lies_screen == game', 'death_second_to >= death_second_from+11'),
                     states={'death_lies_screen': 'death', 'death_second_to': '139.10'})
        # the picture cut by the bars in the death's first frame, the rest as it is now
        self.verdict(pid, {'death_first_view': [VIEW_DEATH, LYING, DEATH_FRAMES % (152, '0 x 0 at 0 0')]},
                     ("first frame drew 320 x 200 at 0 0",))
        # the first-person death view
        self.verdict(pid, {'death_lies': [VIEW_FIRST, LYING]}, ('has death_lies View: death camera',))
        # the question while the body still falls: another frame two seconds later, or the question up already
        self.verdict(pid, {'death_lies_still': [VIEW_DEATH, LYING.replace('748', '752'),
                                                DEATH_FRAMES % (200, '0 x 0 at 0 0')]},
                     ('death_lies_still_frame == death_lies_frame',))
        self.verdict(pid, None, ('death_lies_screen == game',), states={'death_lies_screen': 'death'})
        # the shipped pause grown long, and a load that leaves the whole screen without its bars
        self.verdict(pid, None, ('death_first_to <= death_first_from+10',), states={'death_first_to': '95.00'})
        self.verdict(pid, {'death_first_after': [VIEW_FIRST, DEATH_FRAMES % (200, '320 x 200 at 0 0')]},
                     ('death_first_after_high <= 180',))


class SpotTests(JudgeBase):
    """RENDER-OVERFLOW-GUARD-73: the pages at the maintainer's spots of PRISON-SHIP-UPPER-DECK-WORLD-GONE-73 and
    CENSUS-FLOOR-CEILING-NOT-DRAWN-73. The camera goes to the register entry's own place rows (never a typed spot), the
    page fails on the surfaces missing there (the room piece moved off its placement; any frame short of surfaces or
    edges), and a session that did not place the composed marks fails every spot page."""

    def compose(self, pages=(CENSUS_PAGE, PRISON_PAGE)):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        ids = lb.write_session(lb.load_book(), td.name, list(pages))
        return Path(td.name), ids

    def test_the_spots_are_the_registers_place_rows(self):
        d, ids = self.compose()
        self.assertEqual(ids, [CENSUS_PAGE, PRISON_PAGE])
        meta = json.loads((d / 'lookbook.json').read_text(encoding='utf-8'))
        raw = (d / lb.MARKS_FILE).read_bytes()
        self.assertEqual(meta['marks']['sha256'], hashlib.sha256(raw).hexdigest())
        marks = cm.parse(raw, lb.MARKS_FILE)
        entries = cm.register_entries()
        want = [cm.register_mark(entries, 'census-hole', 'CENSUS-FLOOR-CEILING-NOT-DRAWN-73'),
                cm.register_mark(entries, 'census-hall', 'CENSUS-FLOOR-CEILING-NOT-DRAWN-73', 1),
                cm.register_mark(entries, 'prison-deck', 'PRISON-SHIP-UPPER-DECK-WORLD-GONE-73'),
                cm.register_mark(entries, 'prison-stairs', 'PRISON-SHIP-UPPER-DECK-WORLD-GONE-73', 1)]
        self.assertEqual(meta['marks']['lines'], want)
        self.assertEqual([(m['name'], m['place'], m['point'], m['yaw'], m['pitch']) for m in marks], [
            ('census-hole', 'census', [82, 205, 64], 28, 68), ('census-hall', 'census', [51, 193, 64], 38, 29),
            ('prison-deck', 'prison', [-39, 310, 43], 291, 4), ('prison-stairs', 'prison', [-18, 345, 43], 277, 0)])
        # no spot is typed in a page: the page files name the marks only
        for f in ('census_office_whole.txt', 'prison_ship_upper_deck_whole.txt'):
            text = (ROOT / 'tests/lookbook' / f).read_text(encoding='utf-8')
            for point in ('82 205', '51 193', '-39 310', '-18 345'):
                self.assertNotIn(point, text)
        journey = (d / 'lookbook-journey.txt').read_text(encoding='utf-8').splitlines()
        for want_line in ('probe spot_prison_ship_upper_deck_whole_prison_deck_go aw_cam recall prison-deck',
                          'until server prison 150',
                          'expect has spot_census_office_whole_census_hole_here Camera mark census-hole: in place',
                          'expect has spot_census_office_whole_census_hole_pos scene census /',
                          'expect spot_prison_ship_upper_deck_whole_prison_deck_x >= -40',
                          'expect spot_prison_ship_upper_deck_whole_prison_deck_z <= 44',
                          'expect spot_census_office_whole_census_hole_pitch >= 66.5',
                          'expect has spot_census_office_whole_census_hall_view View: first person',
                          'cmd r_reportsurfout 1', 'cmd r_reportedgeout 1',
                          'probe overflow_prison_ship_upper_deck_whole_prison_deck aw_pos', 'cmd r_reportsurfout 0',
                          'expect census_piece_z >= 47.5', 'expect census_bodies_here >= 1'):
            self.assertIn(want_line, journey)
        # the recall is checked before the frame window and the still at the spot
        self.assertLess(journey.index('expect has spot_prison_ship_upper_deck_whole_prison_deck_here Camera mark '
                                      'prison-deck: in place'),
                        journey.index('probe overflow_prison_ship_upper_deck_whole_prison_deck aw_pos'))
        session = (d / 'lookbook-session.txt').read_text(encoding='utf-8')
        for want_line in ('cmd aw_cam recall prison-deck', 'cmd r_reportsurfout 1',
                          'shot lookbook-prison-ship-upper-deck-whole-prison-deck-first',
                          '--id1-place camera-marks.txt=saves/camera-marks.txt'):
            self.assertIn(want_line, session)
        self.assertEqual(meta['overflow'][PRISON_PAGE], [
            {'label': 'prison-deck', 'secs': 10, 'probe': 'overflow_prison_ship_upper_deck_whole_prison_deck'},
            {'label': 'prison-stairs', 'secs': 10, 'probe': 'overflow_prison_ship_upper_deck_whole_prison_stairs'}])

    def test_a_session_of_pages_without_spots_writes_no_marks(self):
        d, _ = self.compose(('ROBE-WORN',))
        self.assertFalse((d / lb.MARKS_FILE).exists())
        self.assertIsNone(json.loads((d / 'lookbook.json').read_text(encoding='utf-8'))['marks'])

    def test_good_answers_pass_both_pages(self):
        ok, lines, report = self.run_book()
        self.assertTrue(ok, '\n'.join(lines))
        for pid, windows in ((CENSUS_PAGE, 4), (PRISON_PAGE, 2)):   # the census spots look at floor and ceiling
            page = page_of(report, pid)
            self.assertEqual(page['state'], 'PASS', page['checks'])
            self.assertTrue(any(c.startswith('PASS marks:') for c in page['checks']), page['checks'])
            self.assertEqual(sum(c.startswith('PASS overflow') for c in page['checks']), windows, page['checks'])

    def test_a_ceiling_still_not_looking_up_fails_its_page(self):
        level = ['View: first person (primary first person), distance 60.0 (7.5..200.0), vanity off',
                 'First-person view: the original\'s (aw_fp_view 1): view pitch 0.0, arms pitch 0.0']
        ok, lines, report = self.run_book({'view_census_office_whole_census_hall_up_first': level})
        self.assertFalse(ok)
        page = page_of(report, CENSUS_PAGE)
        self.assertEqual(page['state'], 'FAIL', page['checks'])
        self.assertTrue(any(c.startswith('FAIL') and 'pitch_census_office_whole_census_hall_up_first <= -45' in c
                            for c in page['checks']), page['checks'])

    def test_the_dev4_census_office_fails_its_page(self):
        # v0.0.73-dev4: the town's body kept in the list across the load, the room piece dropped 61.7 units
        ok, lines, report = self.run_book({'census_piece': PIECE_DEV4})
        self.assertFalse(ok)
        self.assertIn('LOOKBOOK RESULT FAIL 1 of', lines[-1])
        page = page_of(report, CENSUS_PAGE)
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any(c.startswith('FAIL') and 'census_piece_z >= 47.5' in c and 'read -13.7' in c
                            for c in page['checks']), page['checks'])
        self.assertEqual(page_of(report, PRISON_PAGE)['state'], 'PASS')
        # another piece in edict 3 is no check of the clicked one
        other = [ln.replace('172861.0', '172862.0') for ln in PIECE]
        ok, lines, report = self.run_book({'census_piece': other})
        self.assertEqual(page_of(report, CENSUS_PAGE)['state'], 'FAIL')

    def test_no_body_in_the_list_is_no_check_of_the_census_fault(self):
        ok, lines, report = self.run_book({'census_bodies': [BODIES % 0]})
        page = page_of(report, CENSUS_PAGE)
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any(c.startswith('FAIL') and 'census_bodies_here >= 1' in c for c in page['checks']))

    def test_a_frame_short_of_surfaces_or_edges_fails_its_page_never_a_warning(self):
        # v0.0.72 to v0.0.73-dev3 at the maintainer's camera: "Short 4784 surfaces" every frame
        short = ['position -39 310 43 / movement 8'] + ['Short 4784 surfaces'] * 3 + ['Short 4790 surfaces']
        probe = 'overflow_prison_ship_upper_deck_whole_prison_deck'
        mark = (PRISON_PAGE, 'PRISON-SHIP-UPPER-DECK-WORLD-GONE-73')
        for known in (False, True):      # a page-level known gap never makes it a report
            ok, lines, report = self.run_book({probe: short}, known=known, mark=mark if known else None)
            self.assertFalse(ok)
            page = page_of(report, PRISON_PAGE)
            self.assertEqual(page['state'], 'FAIL')
            self.assertIn('FAIL overflow prison-deck (10 s, r_reportsurfout and r_reportedgeout on): 4 frames short of '
                          'surfaces (up to 4790 surfaces), 0 frames short of edges', '\n'.join(page['checks']))
        edges = ['Short roughly 212 edges', 'Short roughly 230 edges']
        ok, lines, report = self.run_book({'overflow_census_office_whole_census_hall': edges})
        page = page_of(report, CENSUS_PAGE)
        self.assertEqual(page['state'], 'FAIL')
        self.assertTrue(any('2 frames short of edges (up to 230 edges)' in c for c in page['checks']), page['checks'])
        # other words with "short" in them are no shortage of the frame
        ok, lines, report = self.run_book({probe: ['the walk ended short of its point', 'Shortcut keys: 3']})
        self.assertEqual(page_of(report, PRISON_PAGE)['state'], 'PASS')
        # a window the console log does not hold is not read, and no pass
        ok, line = lb.overflow_check({'label': 'x', 'secs': 10, 'probe': 'overflow_x_x'}, {})
        self.assertFalse(ok)
        self.assertIn('not read', line)

    def test_a_session_without_the_composed_marks_fails_every_spot_page(self):
        # the session of 2026-12-12 at both regression spots was started without them, and the camera never moved
        for placed, want in ((None, 'no id1-place=saves/camera-marks.txt line'), ('0' * 64, 'places sha256 000000000000')):
            ok, lines, report = self.run_book(placed=placed)
            self.assertFalse(ok)
            for pid in (CENSUS_PAGE, PRISON_PAGE):
                page = page_of(report, pid)
                self.assertEqual(page['state'], 'FAIL')
                self.assertTrue(any(c.startswith('FAIL marks:') and want in c for c in page['checks']), page['checks'])
            self.assertEqual(page_of(report, 'ROBE-WORN')['state'], 'PASS')

    def test_a_spot_the_camera_did_not_reach_fails_its_page(self):
        p = lb.spot_probes(PRISON_PAGE, 'prison-stairs')
        cases = {
            p['here']: ['Camera mark prison-stairs: travel unavailable here (no map on this disk holds it, or play is '
                        'restricted); position unchanged.'],
            p['pos']: ['position 120 340 64 / movement 3', 'scene prison / no exterior coordinate transform'],
            p['view']: ['View: third person (primary first person), distance 60.0, vanity off',
                        'First-person view: view pitch 0.0, arms pitch 0.0'],
        }
        for name, answer in cases.items():
            with self.subTest(probe=name):
                ok, lines, report = self.run_book({name: answer},
                                                  mark=(PRISON_PAGE, 'PRISON-SHIP-UPPER-DECK-WORLD-GONE-73'), known=True)
                self.assertFalse(ok)
                self.assertEqual(page_of(report, PRISON_PAGE)['state'], 'FAIL')
        # on another map
        q = lb.spot_probes(CENSUS_PAGE, 'census-hole')
        ok, lines, report = self.run_book({q['pos']: ['position 82 205 64 / movement 8',
                                                      'global 1 2 3 / scene seyda / cell -2,-9']})
        self.assertEqual(page_of(report, CENSUS_PAGE)['state'], 'FAIL')

    def test_a_mark_the_register_cannot_place_is_refused(self):
        book = lb.load_book()
        page = json.loads(json.dumps(next(p for p in book['pages'] if p['id'] == CENSUS_PAGE)))
        page['marks'].append({'name': 'tax', 'register': 'TAXMAN-BODY-NO-GROUND-UNDER-IT-73'})
        with self.assertRaisesRegex(lb.BookError, 'mark tax: .*no heading'):
            lb.page_marks(page)
        book['pages'] = [p if p['id'] != CENSUS_PAGE else page for p in book['pages']]
        problems = lb.check_book(book)
        self.assertTrue(any('mark tax' in p and 'no heading' in p for p in problems), problems)
        # a mark of an entry the page does not name, a mark no spot visits, one name on two pages
        book = lb.load_book()
        census = next(p for p in book['pages'] if p['id'] == CENSUS_PAGE)
        prison = next(p for p in book['pages'] if p['id'] == PRISON_PAGE)
        census['marks'].append({'name': 'extra', 'register': 'PRISON-SHIP-UPPER-DECK-WORLD-GONE-73'})
        prison['marks'][0]['name'] = 'census-hole'
        problems = '\n'.join(lb.check_book(book))
        self.assertIn('mark extra is the place of PRISON-SHIP-UPPER-DECK-WORLD-GONE-73, which is not one of the page', problems)
        self.assertIn('mark extra is not visited by a "spot extra" step', problems)
        self.assertIn('mark census-hole is also a mark of page %s' % CENSUS_PAGE, problems)

    def test_the_spot_and_overflow_words_are_checked(self):
        page = {'id': 'X-PAGE', 'kind': 'session', 'steps': 'x.txt', 'marks': []}
        for text, want in (('spot nowhere\n', 'not one of its marks'), ('overflow a 0\n', 'overflow LABEL SECS'),
                           ('overflow a 500\n', 'overflow LABEL SECS'), ('overflow a 5\noverflow a 5\n', 'twice')):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as d:
                (Path(d) / 'tests/lookbook').mkdir(parents=True)
                (Path(d) / 'tests/lookbook/x.txt').write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(lb.BookError, want):
                    lb.page_lines(page, Path(d))


class PictureTests(unittest.TestCase):
    def test_png_round_trip_and_compare(self):
        rows = [bytes((x * 7 + y) % 256 for x in range(30 * 3)) for y in range(20)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'a.png'
            lb.write_png(p, 30, 20, rows)
            w, h, back = lb.read_png(p)
            self.assertEqual((w, h), (30, 20))
            self.assertEqual(back, rows)
            self.assertEqual(lb.compare(rows, back), (0.0, 0.0))
            other = [bytes(255 - v for v in r) for r in rows]
            mean, share = lb.compare(rows, other)
            self.assertGreater(mean, 50)
            self.assertGreater(share, 0.5)
            self.assertEqual(lb.crop(rows, 2, 3, 4, 5), [r[6:18] for r in rows[3:8]])

    def test_a_still_against_its_reference(self):
        rows = [bytes(((x // 3) * 5 + y) % 256 for x in range(40 * 3)) for y in range(30)]
        entry = {'name': 'pic', 'regions': [[10, 5, 20, 10]], 'reference': True, 'max_mean': 4, 'max_changed': 0.02}
        with tempfile.TemporaryDirectory() as d:
            root, shots = Path(d), Path(d) / 'shots'
            lb.write_png(shots / (lb.shot_name('X-PAGE', 'pic') + '.png'), 40, 30, rows)
            for f in lb.reference_files('X-PAGE', 'pic', entry, root):
                lb.write_png(f, 20, 10, lb.crop(rows, 10, 5, 20, 10))
            self.assertEqual(lb.judge_still('X-PAGE', entry, shots, root)[0], 'PASS')
            moved = [r[6:] + r[:6] for r in rows]
            lb.write_png(shots / (lb.shot_name('X-PAGE', 'pic') + '.png'), 40, 30, moved)
            state, line = lb.judge_still('X-PAGE', entry, shots, root)
            self.assertEqual(state, 'FAIL', line)
            self.assertEqual(lb.judge_still('X-PAGE', dict(entry, name='gone'), shots, root)[0], 'MISSING')


MARKED = '''int other(void){return 0;}
/* LOOKBOOK HELD-LIGHT-IN-HAND: confirmed by the maintainer 2026-11-07 on v0.0.61; a change here must pass this page */
int grip(void){return 4;}
/* LOOKBOOK HELD-LIGHT-IN-HAND end */
'''


class MarkerTests(unittest.TestCase):
    def tree(self, text=MARKED):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = Path(td.name)
        (d / 'engine/aga/src').mkdir(parents=True)
        (d / 'engine/aga/src/aw_x.c').write_text(text, encoding='utf-8')
        (d / 'tests/lookbook').mkdir(parents=True)
        book = json.loads((ROOT / lb.BOOK).read_text(encoding='utf-8'))
        # the marks are read from the files of the pages' code lists: the test file is one of the held light's
        next(p for p in book['pages'] if p['id'] == 'HELD-LIGHT-IN-HAND')['code'].append(
            {'file': 'engine/aga/src/aw_x.c', 'functions': ['grip']})
        (d / lb.BOOK).write_text(json.dumps(book), encoding='utf-8')
        return d

    def test_a_marked_block_without_its_record_and_then_recorded(self):
        d = self.tree()
        book = lb.load_book(d)
        problems, changed = lb.check_guards(book, d)
        self.assertEqual(len(problems), 1)
        self.assertIn('has no guard record', problems[0])
        report = {'result': 'LOOKBOOK RESULT PASS 1/1 pages',
                  'pages': [{'page': 'HELD-LIGHT-IN-HAND', 'state': 'PASS', 'session': 'run1'}],
                  'blocks': [{'page': b['page'], 'file': b['file'], 'sha256': b['sha256']} for b in lb.scan_markers(d)]}
        (d / 'r').mkdir()
        (d / 'r' / 'LOOKBOOK-REPORT.json').write_text(json.dumps(report), encoding='utf-8')
        self.assertEqual(lb.record('HELD-LIGHT-IN-HAND', d / 'r' / 'LOOKBOOK-REPORT.json', d), 1)
        self.assertEqual(lb.check_guards(book, d), ([], []))

    def test_a_change_to_the_marked_block_fails_naming_the_page(self):
        d = self.tree()
        book = lb.load_book(d)
        block = lb.scan_markers(d)[0]
        (d / lb.GUARDS).write_text(json.dumps({'schema': 1, 'blocks': [
            {'page': block['page'], 'file': block['file'], 'index': 0, 'sha256': block['sha256']}]}), encoding='utf-8')
        self.assertEqual(lb.check_guards(book, d), ([], []))
        (d / 'engine/aga/src/aw_x.c').write_text(MARKED.replace('return 4;', 'return 9;'), encoding='utf-8')
        problems, changed = lb.check_guards(book, d)
        self.assertEqual(problems, [])
        self.assertEqual(len(changed), 1)
        msg = lb.changed_message(changed[0])
        self.assertIn('LOOKBOOK HELD-LIGHT-IN-HAND', msg)
        self.assertIn('--pages HELD-LIGHT-IN-HAND', msg)
        self.assertIn('docs/lookbook/HELD-LIGHT-IN-HAND.md', msg)
        # a pass made on the old code does not record the new one
        report = {'pages': [{'page': 'HELD-LIGHT-IN-HAND', 'state': 'PASS'}],
                  'blocks': [{'page': block['page'], 'file': block['file'], 'sha256': block['sha256']}]}
        (d / 'old.json').write_text(json.dumps(report), encoding='utf-8')
        with self.assertRaises(lb.BookError):
            lb.record('HELD-LIGHT-IN-HAND', d / 'old.json', d)
        # neither does a failed run
        report['pages'][0]['state'] = 'FAIL'
        report['blocks'][0]['sha256'] = lb.scan_markers(d)[0]['sha256']
        (d / 'failed.json').write_text(json.dumps(report), encoding='utf-8')
        with self.assertRaises(lb.BookError):
            lb.record('HELD-LIGHT-IN-HAND', d / 'failed.json', d)

    def test_malformed_markers(self):
        cases = {
            MARKED.replace('/* LOOKBOOK HELD-LIGHT-IN-HAND end */\n', ''): 'has no end line',
            MARKED.replace('HELD-LIGHT-IN-HAND:', 'NO-SUCH-PAGE:').replace('HELD-LIGHT-IN-HAND end', 'NO-SUCH-PAGE end'):
                'is no page of the book',
            MARKED.replace('2026-11-07 on v0.0.61', '2026-11-09 on v0.0.63'): 'none of the page\'s confirmations',
            MARKED.replace('confirmed by the maintainer', 'checked'): 'not of the form',
        }
        for text, want in cases.items():
            d = self.tree(text)
            problems, _ = lb.check_guards(lb.load_book(d), d)
            self.assertTrue(any(want in p for p in problems), (want, problems))

    def test_marks_are_read_from_the_pages_code_lists_only(self):
        d = self.tree()
        (d / 'engine/aga/src/aw_other.c').write_text(MARKED, encoding='utf-8')
        self.assertEqual([b['file'] for b in lb.scan_markers(d)], ['engine/aga/src/aw_x.c'])

    def test_a_record_whose_block_is_gone(self):
        d = self.tree('int nothing(void){return 0;}\n')
        (d / lb.GUARDS).write_text(json.dumps({'schema': 1, 'blocks': [
            {'page': 'HELD-LIGHT-IN-HAND', 'file': 'engine/aga/src/aw_x.c', 'index': 0, 'sha256': 'x'}]}), encoding='utf-8')
        problems, _ = lb.check_guards(lb.load_book(d), d)
        self.assertTrue(any('has no marked block' in p for p in problems), problems)


# Regression markers (PLAYER-READY-MOVEMENT-39 is the first): code that broke before and was fixed (docs/LOOKBOOK.md "Regression markers")
REG_MARKED = '''int other(void){return 0;}
/* REGRESSION ONE-REG-61: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99); guarded by tests/test_guarded.py; a change here must keep that test passing */
int clock(void){return 4;}
/* REGRESSION ONE-REG-61 end */
'''
GUARDED = '''import unittest


class Guard(unittest.TestCase):
    def test_the_clock(self):
        pass
'''


class RegressionMarkerTests(unittest.TestCase):
    def test_every_regression_marker_names_its_entry_and_a_test_the_suite_runs(self):
        # the tree itself: every marker of the form, its entry in the register, its test a module the suite runs
        problems, blocks = lb.check_regressions()
        self.assertEqual(problems, [])
        # the third-person stance that broke in v0.0.66-dev4 and went unseen for five versions is marked in the view and
        # in the group choice, each with the test that fails on the old code
        stance = [b for b in blocks if b['entry'] == 'PLAYER-READY-MOVEMENT-39']
        self.assertEqual({b['file'] for b in stance}, {'engine/aga/src/aw_view.c', 'engine/aga/src/aw_animpick_rules.inc'})
        self.assertTrue(all(b['broke_in'] == 'v0.0.66-dev4' and 'ec909e212' in b['broke_by'] for b in stance), stance)
        self.assertIn('tests/test_tp_stances.py', {b['test'] for b in stance})

    def tree(self, text=REG_MARKED, test=GUARDED, listed=True, file='engine/aga/src/aw_y.c'):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = Path(td.name)
        (d / file).parent.mkdir(parents=True, exist_ok=True)
        (d / file).write_text(text, encoding='utf-8')
        (d / 'tests').mkdir(exist_ok=True)
        if test is not None:
            (d / 'tests/test_guarded.py').write_text(test, encoding='utf-8')
        (d / 'tools').mkdir(exist_ok=True)
        (d / 'tools/release-files.json').write_text(json.dumps(['tests/test_guarded.py'] if listed else []),
                                                    encoding='utf-8')
        (d / 'docs/bugs').mkdir(parents=True)
        (d / 'docs/bugs/bugs.json').write_text(json.dumps([
            {'id': 'ONE-REG-61', 'title': 'a stance glides', 'state': 'fixed', 'fixed_in': 'v0.0.71-dev1',
             'regressions': [{'version': 'v0.0.66-dev4'}]},
            {'id': 'TWO-REG-62', 'title': 'a regression of the robe', 'state': 'fixed', 'fixed_in': 'v0.0.62'},
            {'id': 'OPEN-REG-63', 'title': 'a regression not fixed yet', 'state': 'open'},
            {'id': 'PLAIN-64', 'title': 'a plain fault', 'state': 'fixed', 'fixed_in': 'v0.0.64'}]), encoding='utf-8')
        return d

    def test_a_good_marker(self):
        d = self.tree()
        problems, blocks = lb.check_regressions(d)
        self.assertEqual(problems, [])
        self.assertEqual(len(blocks), 1)
        b = blocks[0]
        self.assertEqual((b['entry'], b['first'], b['last'], b['broke_in'], b['broke_by'], b['fixed_in'], b['fix'],
                          b['test']), ('ONE-REG-61', 2, 4, 'v0.0.66-dev4', ['ec909e212', '26075634f'], 'v0.0.71-dev1',
                                       ['dfcf8aa99'], 'tests/test_guarded.py'))
        # any source of engine/, tools/ or src/, a Python one too (its own comment form), no page's code list needed
        d = self.tree(REG_MARKED.replace('/* ', '# ').replace(' */', ''), file='tools/some_tool.py')
        self.assertEqual(len(lb.check_regressions(d)[1]), 1)

    def test_the_named_test_must_exist_and_run(self):
        cases = {
            'does not exist': dict(test=None),
            'not on tools/release-files.json': dict(listed=False),
            'has no test in it': dict(test='import unittest\n'),
            'not in that module': dict(text=REG_MARKED.replace('test_guarded.py;', 'test_guarded.py::Guard.test_gone;')),
        }
        for want, kw in cases.items():
            problems, _ = lb.check_regressions(self.tree(**kw))
            self.assertTrue(any(want in p for p in problems), (want, problems))
        named = REG_MARKED.replace('test_guarded.py;', 'test_guarded.py::Guard.test_the_clock;')
        problems, blocks = lb.check_regressions(self.tree(text=named))
        self.assertEqual(problems, [])
        self.assertEqual(blocks[0]['test_name'], 'Guard.test_the_clock')

    def test_malformed_markers(self):
        cases = {
            REG_MARKED.replace('/* REGRESSION ONE-REG-61 end */\n', ''): 'has no end line',
            REG_MARKED.replace('ONE-REG-61:', 'NO-SUCH-61:').replace('ONE-REG-61 end', 'NO-SUCH-61 end'):
                'not in the register',
            REG_MARKED.replace('; guarded by tests/test_guarded.py', ''): 'not of the form',
            REG_MARKED.replace('by ec909e212, 26075634f', 'by someone'): 'not of the form',
            REG_MARKED.replace('/* REGRESSION ONE-REG-61: broke', '/* broke'): 'end without its begin',
        }
        for text, want in cases.items():
            problems, _ = lb.check_regressions(self.tree(text))
            self.assertTrue(any(want in p for p in problems), (want, problems))

    def test_the_report_lists_fixed_regressions_without_a_marker(self):
        d = self.tree()
        rows = lb.regression_report(d)
        # the marked one is not listed; the fixed regression without a marker is; an open one and a plain fault are not
        self.assertEqual([r[0] for r in rows], ['TWO-REG-62'])
        self.assertEqual(rows[0][3], 'no REGRESSION marker')
        # a marker whose test does not run does not count as guarded
        rows = lb.regression_report(self.tree(test=None))
        self.assertEqual({r[0]: r[3] for r in rows}['ONE-REG-61'], 'its marker names no test the suite runs')
        code, lines = lb.regression_lines(d, report=True)
        self.assertEqual(code, 0)
        self.assertIn('REPORT TWO-REG-62 (fixed, fixed in v0.0.62): no REGRESSION marker', lines)
        self.assertTrue(lines[-1].startswith('regressions ok: 1 markers of 1 entries, 0 problems; report only: 1 '), lines)
        self.assertEqual(lb.regression_lines(self.tree(test=None))[0], 1)


if __name__ == '__main__':
    unittest.main()
