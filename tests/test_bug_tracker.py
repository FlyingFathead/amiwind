# SPDX-License-Identifier: GPL-3.0-only
"""One bug tracker: the data, the generated pages and the report pages must agree.

See docs/bugs/README.md. docs/bugs/bugs.json lists every bug exactly once and
docs/BUGS.md is generated from it; every report page has a tracker row; links resolve,
including heading anchors. The hand-written bug journal was merged into the entries on
16 November 2026 (their reports, history and closure steps) and the journal files removed.
"""
import datetime
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import bug_register  # noqa: E402
DOCS = ROOT / 'docs'
REGISTER = DOCS / 'BUGS.md'
# the hand-written bug journals (docs/BUG_JOURNAL.md, docs/journals/BUG_JOURNAL-*.md, BUGS-NOTES-v0.0.29.md) were merged
# into the entries and removed on 16 November 2026; the two checkpoints stay as frozen history
FROZEN = [DOCS / 'history' / 'checkpoints' / 'BUGS-v0.0.29-RC1.md', DOCS / 'history' / 'checkpoints' / 'RC2_ISSUE_CHECKPOINT.md']
FROZEN_BANNER = 'Frozen history:'
LINK = re.compile(r'\]\(([^)\s]+)\)')


def anchor(heading):
    text = re.sub(r'[^\w\- ]', '', heading.strip().lower())
    return text.replace(' ', '-')


def anchors(path):
    seen, out = {}, set()
    in_code = False
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('```'):
            in_code = not in_code
        if in_code:
            continue
        m = re.match(r'#{1,6} (.+)$', line)
        if m:
            a = anchor(m.group(1))
            n = seen.get(a, 0)
            out.add(a if n == 0 else '%s-%d' % (a, n))
            seen[a] = n + 1
    return out


def register_rows():
    """Rows as [id, title, state, fixed_in, status] from docs/bugs/bugs.json."""
    bugs = bug_register.load()
    return [[b['id'], b['title'], b['state'], b['fixed_in'] or '-', b['status'] +
             (' [Report](%s)' % b['report'] if b['report'] else '')] for b in bugs]


FACTS = dict(reported_by='owner', found_date='2026-10-08', found_in='v0.0.32-dev3', where='Vivec Arena preview',
             reproduction='always', duplicate_of=None, persists_in=['v0.0.32-dev3'], severity='medium',
             severity_reason='Visible at the frame edge only.', family='vivec-frame-edge', related=[])
# The build a bug was found in (required for bugs found in a numbered build and for CHIM bugs).
LEGACY_BUILD = dict(name='v0.0.32-dev3', source_commit='91a7eebeaff7ed09d1f248817e9652a2feec9916',
                    engine_commit='91a7eebeaff7ed09d1f248817e9652a2feec9916', world_commit=None, chim_version=None,
                    chim_format=None)
CHIM_BUILD = dict(name='CHIM Preview 1', source_commit='0f467e4b907e28930e323b31a9db2fcfc17c1c47',
                  engine_commit='0d8bf4feacbf6563485e712ffd1ca4201391c25d', world_commit='unknown',
                  chim_version='0.1.0', chim_format='0.4', unknown_reason='the CHIM world receipt records no commit')


def bug(**kw):
    """A complete register entry for unit checks (facts included)."""
    b = dict(id='TEST-BUG-32', title='t', state='open', fixed_in=None, owner_accepted=None, status='s', report=None)
    b.update(FACTS)
    b['build'] = dict(LEGACY_BUILD)
    b['filed'] = dict(FILED)
    b.update(kw)
    return b


# The Filed and Closed records (REGISTER-STATUS-SINCE-NOT-SHOWN-72, 5 December 2026): who filed the entry, when (UTC)
# and in which version; for a fixed or closed one who closed it, when, in which version, the maintainer's approval and
# the explanation.
FILED = {'by': 'maintainer', 'at': '2026-10-09T08:00Z', 'version': 'v0.0.32-dev3'}
FIXED_SINCE = dict(closed={'by': 'developer', 'at': '2026-10-08T10:00Z', 'version': 'v0.0.34', 'approved': 'yes',
                           'why': {'kind': 'fixed'}})
CLOSED_SINCE = dict(closed={'by': 'developer', 'at': '2026-10-09T09:30Z', 'version': 'v0.0.32-dev3',
                            'approved': 'not-asked', 'why': {'kind': 'not-a-bug'}})
DUPLICATE_SINCE = dict(closed=dict(CLOSED_SINCE['closed'], why={'kind': 'duplicate', 'of': 'TEST-ORIG-32'}))
# A place read off the debug HUD of a v0.0.72-dev5 picture (Seyda Neen, Bitter Coast Region).
MAP = dict(id='seyda', type='exterior', game='base')
COORDS = dict(global_xyz=[-10198, -71534, 221], local_xyz=[266, 36, 55], heading=45, pitch=-5, cell='-2,-9',
              region='Bitter Coast Region', aim=dict(name='Table', record='furn_de_table_01', ref='39'), source='hud')
# What was left-clicked in the debug HUD's inspect mode, with its pinned lines (insert if applicable / available).
CLICKED = dict(record='furn_de_table_01', name='Table', ref=39, entity='e1207', model='meshes/f/furn_de_table_01.nif',
               position=[266, 36, 55.5], lines=['ent e1207 obj furn_de_table_01 ref 39',
                                                'model meshes/f/furn_de_table_01.nif pos 266 36 55.5'])


class BugTrackerTest(unittest.TestCase):
    def test_live_register_round_trips_complete_issue_history(self):
        records = [bug(title='A "quoted" Nord and Khajiit',
                       status='Preserve source checks, native limits and maintainer acceptance.',
                       reports=[{'version': 'v0.0.32', 'at': '2026-10-09', 'note': 'First finding'},
                                {'version': 'v0.0.39-rc2', 'at': '2026-10-13',
                                 'note': 'Repeated finding: ääkköset and a \\ path are data.'}],
                       tags=['performance']),
                   bug(id='TEST-SECOND-32', state='closed', fixed_in=None,
                       owner_accepted=None, status='Expected behavior; retain its evidence.')]
        text = bug_register.live_text(records)
        self.assertEqual(json.loads(text), records)
        self.assertEqual(list(json.loads(text)[0]), list(records[0]))
        self.assertEqual(len(text.splitlines()), len(records) + 2)
        self.assertTrue(text.endswith('\n'))
        self.assertNotIn('\r', text)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bugs.json'
            bug_register.save(records, path=path)
            loaded = bug_register.load(path=path)
            self.assertEqual(loaded, records)
            self.assertEqual(path.read_bytes(), text.encode('utf-8'))
            self.assertEqual(bug_register.live_text(loaded), text)
        self.assertEqual(bug_register.live_text([]), '[]\n')

    def test_bugs_json_is_valid(self):
        self.assertEqual(bug_register.validate(bug_register.load()), [])

    def test_register_markdown_is_generated_from_json(self):
        text = REGISTER.read_text(encoding='utf-8')
        self.assertEqual(bug_register.rendered(text, bug_register.load()), text,
                         'docs/BUGS.md is stale: run tools/bug_register.py render')

    def test_every_report_page_is_in_the_release_list(self):
        # the gate stages only tools/release-files.json: a page left out is missing in the gate (gates 4499/4500)
        self.assertEqual(bug_register.unshipped_pages(bug_register.load()), [])
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / 'tools').mkdir()
            (Path(temp) / 'tools' / 'release-files.json').write_text('["docs/bugs/A-1.md"]', encoding='utf-8')
            bugs = [{'id': 'A-1', 'report': 'bugs/A-1.md'}, {'id': 'B-2', 'report': 'bugs/B-2.md'},
                    {'id': 'C-3', 'report': None}]
            self.assertEqual(bug_register.unshipped_pages(bugs, root=Path(temp)), ['docs/bugs/B-2.md'])

    def test_report_pages_are_linked_from_json(self):
        for b in bug_register.load():
            page = DOCS / 'bugs' / (b['id'] + '.md')
            self.assertEqual(b['report'], 'bugs/%s.md' % b['id'] if page.is_file() else None, b['id'])

    def test_every_report_page_is_registered(self):
        ids = {r[0] for r in register_rows()}
        pages = sorted(p.stem for p in (DOCS / 'bugs').glob('*.md') if p.name not in bug_register.GENERATED_PAGES)
        self.assertEqual([p for p in pages if p not in ids], [], 'report pages without a register row')

    def test_closure_steps_are_checked(self):
        # the closure schema (16 November 2026): steps {stage, who, where, when, how, why} in time order; a bug fixed in
        # v0.0.66 or later needs a shipped step naming fixed_in and a confirmed step; older fixed bugs keep their state
        step = dict(stage='fixed in source', who='a gated commit', where='v0.0.66-dev2 (505a6332)', when='2026-11-13',
                    how='tests.test_x', why='the check passes')
        shipped = dict(step, stage='shipped', where='v0.0.66-dev2 (3988c6e4)', when='2026-11-15')
        seen = dict(step, stage='confirmed in play', where='v0.0.66-dev5 (abc1234)', when='2026-11-15', how='journey step 3')
        old = bug(id='TEST-OLD-32', state='fixed', fixed_in='v0.0.40', persists_in='fixed in v0.0.40', **FIXED_SINCE)
        self.assertEqual(bug_register.validate([old]), [])
        new = bug(id='TEST-NEW-66', state='fixed', fixed_in='v0.0.66-dev2', persists_in='fixed in v0.0.66-dev2',
                  fixed_date='2026-11-13', **FIXED_SINCE)
        self.assertTrue(any('"shipped" closure step' in e for e in bug_register.validate([new])))
        self.assertTrue(any('"confirmed ..." closure step' in e for e in bug_register.validate([dict(new, closure=[step, shipped])])))
        self.assertEqual(bug_register.validate([dict(new, closure=[step, shipped, seen])]), [])
        wrong = dict(shipped, where='v0.0.66-dev3 (c0ab8f11)')
        self.assertTrue(any('must name fixed_in' in e for e in bug_register.validate([dict(new, closure=[step, wrong, seen])])))
        for bad in ([dict(step, stage='done')], [dict(step, where='commit 505a6332')], [dict(step, when='13 Nov')],
                    [seen, step], [{k: v for k, v in step.items() if k != 'why'}]):
            self.assertTrue(bug_register.validate([dict(bug(), closure=bad)]), 'bad closure passed: %r' % bad)
        open_shipped = dict(bug(), closure=[step, shipped])
        self.assertEqual(bug_register.validate([open_shipped]), [])
        self.assertEqual(bug_register.state_cell(open_shipped), 'open (shipped, awaiting confirmation)')
        self.assertEqual(bug_register.state_cell(dict(new, closure=[step, shipped, seen])), 'fixed (confirmed in play)')
        b = bug()
        bug_register.add_step(b, **seen)
        bug_register.add_step(b, **step)
        self.assertEqual([s['stage'] for s in b['closure']], ['fixed in source', 'confirmed in play'])
        with self.assertRaises(ValueError):
            bug_register.add_step(b, **step)
        bug_register.add_history(b, '2026-11-14', 'The cause: a stale table.', 'v0.0.66-dev2')
        self.assertEqual(bug_register.validate([b]), [])
        self.assertTrue(any('history' in e for e in bug_register.validate([dict(bug(), history=[{'at': 'yesterday', 'note': 'x'}])])))
        kinds = [k for _, k, _ in bug_register.events(b)]
        self.assertEqual(kinds, ['reported', 'fixed in source', 'history', 'confirmed in play'])
        self.assertIn('## Timeline', bug_register.timeline_block(b))
        self.assertIn('| fixed in source | a gated commit |', bug_register.timeline_block(b))
        # a regression keeps the steps of the fix that did not hold as history
        fixed = dict(new, closure=[step, shipped, seen])
        bug_register.reopen(fixed, 'v0.0.66-dev9', '2026-11-16')
        self.assertNotIn('closure', fixed)
        self.assertEqual(len(fixed['history']), 3)

    def test_register_links_resolve(self):
        problems = []
        for r in register_rows():
            for target in LINK.findall(' '.join(r)):
                if target.startswith(('http://', 'https://')):
                    continue
                path, _, frag = target.partition('#')
                dest = (REGISTER.parent / path).resolve() if path else REGISTER
                if not dest.is_file():
                    problems.append('%s: missing %s' % (r[0], target))
                elif frag and dest.suffix == '.md' and frag not in anchors(dest):
                    problems.append('%s: missing anchor %s' % (r[0], target))
        self.assertEqual(problems, [])

    def test_report_pages_link_back_to_register_ids(self):
        for p in (DOCS / 'bugs').glob('*.md'):
            if p.name in bug_register.GENERATED_PAGES:
                continue
            first = p.read_text(encoding='utf-8').splitlines()[0]
            self.assertTrue(first.startswith('# %s' % p.stem), 'report title must start with its ID: %s' % p.name)

    def test_fixed_in_is_never_a_development_line(self):
        # ENTITY-TRACKER-HARVEST-32 was once marked fixed in "v0.0.32-dev" (a branch): a fix only
        # in source stays open until a numbered build ships it (docs/bugs/README.md).
        self.assertEqual([b['id'] for b in bug_register.load()
                          if any(b[k] and bug_register.DEV_LINE_RE.match(b[k]) for k in ('fixed_in', 'owner_accepted'))], [])
        base = bug(id='TEST-DEV-32', state='fixed', fixed_in='v0.0.32-dev', persists_in='fixed in v0.0.32-dev',
                   **FIXED_SINCE)
        self.assertTrue(bug_register.validate([base]))
        self.assertTrue(bug_register.validate([dict(base, fixed_in='v0.0.31-dev2', owner_accepted='v0.0.32-dev')]))
        self.assertEqual(bug_register.validate([dict(base, fixed_in='v0.0.31-dev2',
                                                     persists_in='fixed in v0.0.31-dev2')]), [])
        self.assertEqual(bug_register.validate([dict(base, fixed_in='v0.0.31', persists_in='fixed in v0.0.31')]), [])

    def test_fix_record_fields(self):
        # TRACKER-DONE-VIEW-66: a fixed bug may carry the fix commit, the fix date and the planning item
        base = bug(id='TEST-FIXREC-32', state='fixed', fixed_in='v0.0.31', persists_in='fixed in v0.0.31', **FIXED_SINCE)
        full = dict(base, fix_commit='abcdef0123', fixed_date='2026-11-13', todo='SOME-ITEM-66')
        self.assertEqual(bug_register.validate([full]), [])
        for field, wrong in (('fix_commit', 'XYZ'), ('fix_commit', 'abc'), ('fixed_date', '13 Nov'), ('todo', 'lower-case')):
            self.assertTrue(bug_register.validate([dict(full, **{field: wrong})]), (field, wrong))
        # only a fixed bug carries them
        self.assertTrue(bug_register.validate([bug(id='TEST-FIXREC-33', fix_commit='abcdef0123')]))
        # the fields survive the register's round trip and are shown on the bug page's fact table
        self.assertEqual(json.loads(bug_register.live_text([full]))[0]['fix_commit'], 'abcdef0123')
        table = bug_register.facts_table(full, {}, {})
        # the Status row is since the Closed record (REGISTER-STATUS-SINCE-NOT-SHOWN-72); the "Fixed on" row is gone
        for row in ('| Fix commit | `abcdef0123` |', '| Status | Fixed, since 8 October 2026, in v0.0.34 |',
                    '| Planning item | `SOME-ITEM-66` |'):
            self.assertIn(row, table)
        self.assertNotIn('Fixed on', table)
        self.assertNotIn('Fix commit', bug_register.facts_table(base, {}, {}))
        # a fix that did not hold takes its record with it
        back = dict(full)
        bug_register.reopen(back, 'v0.0.66', '2026-11-14', None, None)
        self.assertFalse({'fix_commit', 'fixed_date', 'todo'} & set(back))

    def test_owner_acceptance_can_be_cleared_when_a_bug_is_reported_again(self):
        # a fixed and accepted bug reported again is opened again: set ID --state open --owner-accepted none
        source = (Path(__file__).resolve().parents[1] / 'tools' / 'bug_register.py').read_text(encoding='utf-8')
        self.assertIn("b['owner_accepted'] = None if args.owner_accepted == 'none' else args.owner_accepted", source)

    def test_tags_are_checked_and_listed(self):
        base = bug(id='TEST-TAG-31')
        self.assertEqual(bug_register.validate([dict(base, tags=['performance'])]), [])
        for bad in (['perf'], [], ['performance', 'performance'], 'performance'):
            self.assertTrue(bug_register.validate([dict(base, tags=bad)]), bad)
        listed = bug_register.table([dict(base, tags=['performance']), dict(base, id='TEST-NOTAG-31')])
        section = listed.split('### Tagged performance', 1)[1]
        self.assertIn('TEST-TAG-31', section)
        self.assertNotIn('TEST-NOTAG-31', section)

    # Project requirement, 9 October 2026: who, what, when, where, how, which version, reproduction,
    # duplicate, persistence, severity, and links between bugs of the same kind.
    def test_bugs_from_v0030_must_carry_every_fact(self):
        bare = {k: v for k, v in bug().items() if k not in bug_register.FACTS}
        for missing in bug_register.FACTS:
            errors = bug_register.validate([{k: v for k, v in bug().items() if k != missing}])
            self.assertTrue(any(missing in e for e in errors), missing)
        self.assertTrue(bug_register.validate([dict(bare, id='NEW-BUG-30')]), 'a v0.0.30 bug without facts passed')
        self.assertTrue(bug_register.validate([dict(bare, id='NEW-BUG-33')]), 'a v0.0.33 bug without facts passed')
        for old in ('OLD-BUG-29', 'AW-20260928-01', 'AW25-01', 'ENTITY-EXHAUSTION-007', 'CFG-01'):
            self.assertEqual(bug_register.validate([dict(bare, id=old)]), [], old)
        self.assertEqual(bug_register.validate([bug()]), [])
        missing = [b['id'] for b in bug_register.load()
                   if bug_register.needs_facts(b) and any(k not in b for k in bug_register.FACTS)]
        self.assertEqual(missing, [], 'bugs found from v0.0.30 on without every fact')

    def test_fact_values_are_checked(self):
        bad = dict(reported_by=['someone', 'gate:', 'Owner', ''], found_date=['8 October 2026', '2026-13-01', ''],
                   found_in=['0.0.32', 'dev3', ''], where=['', 'a|b', 'x' * (bug_register.LINE_MAX + 1), 'two\nlines'],
                   reproduction=['often', None], persists_in=[[], ['v0.0.32 dev3'], 'fixed in v0.0.31', 'v0.0.31'],
                   severity=['blocker', 'unknown', None], severity_reason=['', 'a|b'], family=['nope', None],
                   related=['TEST-BUG-32', ['ZZZ-NOPE-32'], ['TEST-BUG-32']])
        for key, values in bad.items():
            for v in values:
                self.assertTrue(bug_register.validate([bug(**{key: v})]), '%s=%r passed' % (key, v))
        for good in (dict(reported_by='gate:stair-walk'), dict(found_date='unknown', found_in='unknown'),
                     dict(found_in='v0.0.32-dev'), dict(persists_in='unknown'),
                     dict(persists_in=['v0.0.31', 'v0.0.32-dev3']), dict(reproduction='once'),
                     dict(state='fixed', fixed_in='v0.0.31', persists_in='fixed in v0.0.31', **FIXED_SINCE)):
            self.assertEqual(bug_register.validate([bug(**good)]), [], good)
        self.assertTrue(bug_register.validate([bug(state='fixed', fixed_in='v0.0.31', persists_in=['v0.0.31'])]))

    def test_duplicate_of_names_a_registered_bug_and_closes_it(self):
        orig = bug(id='TEST-ORIG-32')
        self.assertEqual(bug_register.validate([orig, bug(state='closed', duplicate_of='TEST-ORIG-32',
                                                          **DUPLICATE_SINCE)]), [])
        self.assertTrue(bug_register.validate([orig, bug(duplicate_of='TEST-ORIG-32')]), 'open duplicate passed')
        self.assertTrue(bug_register.validate([bug(state='closed', duplicate_of='TEST-NONE-32')]))
        self.assertTrue(bug_register.validate([bug(state='closed', duplicate_of='TEST-BUG-32')]))
        bugs = bug_register.load()
        ids = {b['id'] for b in bugs}
        self.assertEqual([b['id'] for b in bugs if b.get('duplicate_of') not in ids | {None}], [])

    def test_related_links_are_both_ways_and_outside_the_family(self):
        a = bug(id='TEST-A-32', related=['TEST-B-32'])
        b = bug(id='TEST-B-32', family='audio', related=['TEST-A-32'])
        self.assertEqual(bug_register.validate([a, b]), [])
        self.assertTrue(bug_register.validate([a, dict(b, related=[])]), 'one-way link passed')
        self.assertTrue(bug_register.validate([a, dict(b, family=a['family'])]), 'same-family link passed')
        fixed = [dict(a), dict(b, related=[])]
        bug_register.symmetric(fixed)
        self.assertEqual(fixed[1]['related'], ['TEST-A-32'])
        same = [dict(a), dict(b, family=a['family'])]
        bug_register.symmetric(same)
        self.assertEqual([x['related'] for x in same], [[], []])

    def test_families_are_defined_and_used(self):
        families = bug_register.load_families()
        self.assertEqual(bug_register.validate_families(families), [])
        keys = {f['key'] for f in families}
        self.assertEqual([b['id'] for b in bug_register.load()
                          if bug_register.needs_facts(b) and b.get('family') not in keys], [])
        for name in ('vivec-frame-edge', 'stairs-collision', 'distance-drawing', 'seyda-recorded', 'console-input',
                     'build-speed', 'heap-memory', 'lighting-night', 'audio', 'tracker-tooling'):
            self.assertIn(name, keys)
        self.assertTrue(bug_register.validate_families(families + [families[0]]), 'duplicate family key passed')

    def test_generated_parts_are_in_sync(self):
        bugs, families = bug_register.load(), bug_register.load_families()
        stale = [p.relative_to(ROOT).as_posix() for p, text in bug_register.outputs(bugs, families).items()
                 if p.read_text(encoding='utf-8') != text]
        self.assertEqual(stale, [], 'stale generated parts: run tools/bug_register.py render')

    def test_pages_carry_fact_table_and_category_section(self):
        by_id = {b['id']: b for b in bug_register.load()}
        for b in by_id.values():
            if not (b['report'] and bug_register.needs_facts(b)):
                continue
            text = (DOCS / b['report']).read_text(encoding='utf-8')
            lines = text.split('\n')
            under = lines[2:]
            if under[0] == bug_register.PERS_BEGIN:  # a persisting bug carries its report lines first
                under = under[under.index(bug_register.PERS_END) + 2:]
            self.assertEqual(under[0], bug_register.FACTS_BEGIN, '%s: fact table must sit under the title' % b['id'])
            rows = bug_register.parse_fact_table(text)
            build = b.get('build') or {}
            # the status rows head every facts table (REGISTER-STATUS-SINCE-NOT-SHOWN-72); the place rows sit directly
            # under Where, "not recorded" when the entry has none (REGISTER-COORDINATES-ROW-72)
            # (Status, Last checked, Status reason, Filed, Closed; Reopened when it came back; the Filed row replaced
            # Reported by)
            # "Clicked on" follows Coordinates only when the entry has a clicked target (insert if applicable / available)
            expected = ['Fact'] + list(bug_register.STATUS_ROWS) + (['Reopened'] if b.get('reopenings') else []) + [
                'Where', 'Map', 'Coordinates'] + (['Clicked on'] if b.get('clicked_on') else []) + [
                'First noticed', 'Reproduction', 'Duplicate of', 'Persists in', 'Severity', 'Family']
            # the row of docs/complete-game.json it belongs to, next to Family (TRACKER-FEATURE-LINKING-72)
            expected += ['Feature'] if b.get('feature') else []
            # the fix rows the register writes right after Family (bug_register fact_rows: fix commit, the planning
            # item); the first fixed entry with a report page to carry them was BUILD-HDF-BUFFERS-32 in v0.0.66-dev7,
            # and this test did not know them; the fix date is the Status row's since
            expected += ['Fix commit'] if b.get('fix_commit') else []
            expected += ['Planning item'] if b.get('todo') else []
            # the optional rows the register writes after Family (bug_register fact_rows; TEST-FACT-ROWS-WAITING-51)
            expected += ['Waiting on'] if b.get('waiting_on') else []
            expected += ['Deferred by the maintainer'] if b.get('deferred') else []
            expected += ['Regression guard'] if b.get('guard') or b.get('reopenings') else []
            expected += ['Regression window'] if b.get('reopenings') else []
            expected += ['CHIM'] if 'chim' in b else []
            if build:
                expected += ['Playtest version', 'From commit', 'CHIM engine version']
                expected += ['Unknown because'] if build.get('unknown_reason') else []
                expected += ['Build note'] if build.get('note') else []
            expected += ['Platform or emulator'] if b.get('platform') else []
            self.assertEqual(list(rows), expected, b['id'])
            self.assertTrue(rows['Severity'].startswith(b['severity'] + ':'), b['id'])
            self.assertEqual(text.count(bug_register.CAT_HEADING), 1, b['id'])
            self.assertTrue(text.rstrip().endswith(bug_register.CAT_END),
                            '%s: the category section must end the page' % b['id'])
            section = text[text.index(bug_register.CAT_HEADING):]
            for other in by_id.values():
                if other['id'] != b['id'] and (other.get('family') == b['family'] or other['id'] in b['related']):
                    self.assertIn(other['id'], section, '%s does not list %s' % (b['id'], other['id']))

    def test_page_render_replaces_a_hand_table_and_is_stable(self):
        families = {f['key']: f for f in bug_register.load_families()}
        a = bug(id='TEST-A-32', report='bugs/TEST-A-32.md', title='First')
        b = bug(id='TEST-B-32', report='bugs/TEST-B-32.md', title='Second', reproduction='sometimes')
        by_id = {'TEST-A-32': a, 'TEST-B-32': b}
        hand = ('# TEST-A-32: First\n\n| | |\n| --- | --- |\n| Reported by | owner |\n| Severity | high |\n\n'
                '## Status: 8 October 2026\n\nOpen.\n\n## Prevention\n\nNone.\n')
        once = bug_register.rendered_page(hand, a, [a, b], by_id, families)
        self.assertEqual(bug_register.rendered_page(once, a, [a, b], by_id, families), once)
        # the Filed row replaced Reported by (REGISTER-STATUS-SINCE-NOT-SHOWN-72): the hand table's row is gone
        self.assertEqual(once.count('| Filed |'), 1)
        self.assertNotIn('| Reported by |', once)
        self.assertNotIn('| Severity | high |', once)
        self.assertIn('| First noticed | 8 October 2026, in v0.0.32-dev3 |', once)
        self.assertIn('- [TEST-B-32](TEST-B-32.md): Second', once)
        self.assertLess(once.index('## Prevention'), once.index(bug_register.CAT_HEADING))
        self.assertEqual(bug_register.parse_fact_table(hand)['Severity'], 'high')

    def test_hand_written_fact_table_is_imported(self):
        # The v0.0.32 release wrote fact tables by hand (free text); backfill --pages reads them.
        rows = bug_register.parse_fact_table(
            '# TEST-A-32: t\n\n| | |\n| --- | --- |\n| Reported by | stair walkability gate (branch) |\n'
            '| First noticed | 8 October 2026, v0.0.32-dev2 maps |\n| Where | Addamasartus cave |\n'
            '| Reproduction | always (gate) |\n| Duplicate of | none (family: TEST-B-32) |\n'
            '| Persists in | v0.0.32 (shipped as is) |\n| Severity | low (a 1-unit step) |\n\n## Status\n')
        got = bug_register.facts_from_table(rows, bug(id='TEST-A-32', reported_by='gate:stair-walk'),
                                            {'TEST-A-32', 'TEST-B-32'})
        self.assertEqual(got, dict(reported_by='gate:stair-walk', found_date='2026-10-08', found_in='v0.0.32-dev2',
                                   where='Addamasartus cave', reproduction='always', duplicate_of=None,
                                   persists_in=['v0.0.32-dev2', 'v0.0.32'], severity='low',
                                   severity_reason='A 1-unit step.', related=['TEST-B-32']))
        owner = bug_register.facts_from_table({'Reported by': 'Harry (maintainer playtest)',
                                               'Persists in': 'unknown (not reproduced)'}, bug(), set())
        self.assertEqual((owner['reported_by'], owner['persists_in']), ('owner', 'unknown'))

    def test_generated_links_resolve(self):
        problems = []
        readme = DOCS / 'bugs' / 'README.md'
        text = readme.read_text(encoding='utf-8')
        block = text[text.index(bug_register.FAM_BEGIN):text.index(bug_register.FAM_END)]
        pages = [(readme, block)]
        for b in bug_register.load():
            if b['report']:
                page = DOCS / b['report']
                t = page.read_text(encoding='utf-8')
                for begin, end in ((bug_register.FACTS_BEGIN, bug_register.FACTS_END),
                                   (bug_register.CAT_BEGIN, bug_register.CAT_END)):
                    if begin in t:
                        pages.append((page, t[t.index(begin):t.index(end)]))
        for page, part in pages:
            for target in LINK.findall(part):
                path, _, frag = target.partition('#')
                dest = (page.parent / path).resolve() if path else page
                if not dest.is_file():
                    problems.append('%s: missing %s' % (page.name, target))
                elif frag and frag not in anchors(dest):
                    problems.append('%s: missing anchor %s' % (page.name, target))
        self.assertEqual(problems, [])

    def test_register_shows_severity_found_in_and_families(self):
        text = REGISTER.read_text(encoding='utf-8')
        # the Status and Last checked columns are the pages' first rows (REGISTER-STATUS-SINCE-NOT-SHOWN-72)
        self.assertIn('| ID | Issue | Status | Last checked | Severity | Found in | State |', text)
        self.assertIn('### Bugs by family', text)
        readme = (DOCS / 'bugs' / 'README.md').read_text(encoding='utf-8')
        bugs = bug_register.load()
        for f in bug_register.load_families():
            if any(b.get('family') == f['key'] for b in bugs):
                self.assertIn('`%s`' % f['key'], readme)
        self.assertNotIn('Current families:', readme, 'the hand-written families table is back')

    def test_tracker_files_fit_the_release_size_limits(self):
        # The register outgrew the 256 KiB text limit when the facts were added (gate preflight,
        # 9 October 2026): warn at 75 % of each file's limit, before the release preflight fails.
        sys.path.insert(0, str(ROOT / 'tools'))
        import release
        self.assertEqual(release.TEXT_LIMIT, 1048576)       # raised from 256 KiB on 2026-11-05
        self.assertEqual(release.LARGE_TEXT_LIMIT, 16777216)
        files = [REGISTER, *sorted(p for p in (DOCS / 'bugs').iterdir() if p.is_file()),
                 *sorted((DOCS / 'bugs' / 'archive').glob('*.json'))]
        files += sorted((DOCS / 'releases' / 'patches').glob('PATCH-v*.json'))  # whitespace baselines (RELEASE-PATCH-SIZE-33)
        # 2026-10-11 coordinator: bugs.json warned at 85 % until the second archive rotation
        # (TRACKER-REGISTER-SIZE-36); 2026-10-16 the one archive warned at 85 % too (TRACKER-REGISTER-SIZE-33).
        # 2026-10-20: the 2026-10-20 register audit took the one archive to 89 % of its 256 KiB limit; the
        # archive is now one file per found-in range (ARCHIVES in tools/bug_register.py) and the rotation
        # reaches v0.0.35, so bugs.json is back under 75 % (66 %) and every archive under 35 %. Every tracker
        # file warns at 75 % again; the hard limits (256 KiB, 1 MiB for the two named files) are unchanged.
        # A file over the line: split its archive range or move the rotation on, never raise the share.
        # 2026-10-24 02:46 +0300 / 2026-10-23 23:46 UTC, v0.0.48 final: bugs.json alone warns at 80 % until the
        # live register is split into per-bug files, planned for v0.0.49 (TRACKER-REGISTER-SIZE-36: the rotation
        # already reaches v0.0.47, the last release, and bugs.json stands at 74.9 %, every bug in it open,
        # persisting or found in v0.0.48). Every other tracker file stays at 75 %; the hard limits are unchanged.
        # 2026-10-25 07:36 +0200 / 2026-10-25 05:36 UTC, the maintainer ("well surely we can be at like 95% max of
        # the text size?" / "you could warn but pass over 75%"): over 75 % of its limit a tracker file is named as a
        # warning and the test passes; over 95 % it fails (the CHIM tracker stood at 74.7 %, and one bug tagged CHIM
        # took it over the 75 % line and failed a gate); the hard limits are unchanged.
        def row(p):
            return '%s %d of %d' % (p.name, p.stat().st_size, release.text_limit(p.relative_to(ROOT).as_posix()))

        def over(p, share):
            return p.stat().st_size > share * release.text_limit(p.relative_to(ROOT).as_posix())
        near = [row(p) for p in files if over(p, 0.75) and not over(p, 0.95)]
        if near:
            print('WARNING: tracker files over 75 %% of the release text limit (tools/release.py): %s'
                  % ', '.join(near), file=sys.stderr)
        big = [row(p) for p in files if over(p, 0.95)]
        self.assertEqual(big, [], 'tracker files over 95 % of the release text limit (tools/release.py)')

    def test_old_fixed_bugs_rotate_into_the_frozen_archive(self):
        live = json.loads(bug_register.DATA.read_text(encoding='utf-8'))
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for p in bug_register.RETIRED_ARCHIVES:
            self.assertFalse(p.is_file(), '%s is retired: run bug_register.py render' % p.name)
            self.assertNotIn(p.relative_to(ROOT).as_posix(), listed)
        self.assertEqual(sorted(p.name for p in (DOCS / 'bugs' / 'archive').iterdir()),
                         sorted(p.name for p, _ in bug_register.ARCHIVES), 'an archive file outside ARCHIVES')
        lasts = [last for _, last in bug_register.ARCHIVES]
        self.assertEqual(lasts, sorted(set(lasts)), 'archive ranges must rise')
        self.assertEqual(bug_register.ARCHIVE_UP_TO, lasts[-1])
        order, previous = [b['id'] for b in live], -1
        for path, last in bug_register.ARCHIVES:
            old = json.loads(path.read_text(encoding='utf-8'))
            self.assertTrue(old, '%s is empty' % path.name)
            self.assertIn(path.relative_to(ROOT).as_posix(), listed)
            for b in old:
                self.assertIn(b['state'], ('fixed', 'closed'))
                self.assertTrue(bug_register.archivable(b), '%s in %s is open, persisting or too new' % (b['id'], path.name))
                self.assertEqual(bug_register.archive_for(b), path, b['id'])
                n = bug_register.found_series(b)
                self.assertLessEqual(n, last)
                if previous >= 0:
                    self.assertGreater(n, previous, b['id'])
                self.assertTrue(b['report'] is None or (DOCS / b['report']).is_file(), b['id'])
            order += [b['id'] for b in old]
            previous = last
        # load(): bugs.json, then every archive in ARCHIVES order; no ID lost, none twice.
        self.assertEqual([b['id'] for b in bug_register.load()], order)
        self.assertEqual(len(order), len(set(order)), 'an ID is in more than one register file')
        self.assertEqual([b['id'] for b in live if bug_register.archivable(b)], [],
                         'bugs.json holds a fixed bug first found in v0.0.%d or earlier: run bug_register.py render'
                         % bug_register.ARCHIVE_UP_TO)

    def test_rotation_into_several_archives_keeps_every_bug_once(self):
        # TRACKER-REGISTER-SIZE-33: the one archive passed its warning line; the rotation now spreads the
        # archived bugs over one file per found-in range and retires the old single file.
        def rec(bug_id, found, state='fixed', **kw):
            return dict(id=bug_id, state=state, found_in=found, title=bug_id, **kw)
        two = [{'version': 'v0.0.33', 'at': '2026-10-09'}, {'version': 'v0.0.36-dev3', 'at': '2026-10-11'}]
        bugs = [rec('OPEN-ROT-32', 'v0.0.32', state='open'), rec('OLD-ROT-27', 'v0.0.27-rc1'),
                rec('A-ROT-32', 'v0.0.32-dev'), rec('B-ROT-33', 'v0.0.33', state='closed'),
                rec('C-ROT-35', 'v0.0.35'), rec('NEW-ROT-36', 'v0.0.36'), rec('PERS-ROT-33', 'v0.0.33', reports=two),
                rec('D-ROT-31', 'v0.0.31'), rec('E-ROT-34', 'v0.0.34-rc1')]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data, retired = tmp / 'bugs.json', tmp / 'archive' / 'bugs-old.json'
            archives = ((tmp / 'archive' / 'a-31.json', 31), (tmp / 'archive' / 'a-33.json', 33),
                        (tmp / 'archive' / 'a-35.json', 35))
            retired.parent.mkdir()
            retired.write_text(bug_register.archive_text([bugs[1]]), encoding='utf-8')
            data.write_text(bug_register.live_text([b for b in bugs if b['id'] != 'OLD-ROT-27']), encoding='utf-8')
            before = bug_register.load(data, archives, (retired,), rotate=True)
            self.assertEqual(sorted(b['id'] for b in before), sorted(b['id'] for b in bugs))
            bug_register.save(before, data, archives, (retired,), rotate=True)
            self.assertFalse(retired.is_file(), 'the retired archive is still there')
            files = {p.name: [b['id'] for b in json.loads(p.read_text(encoding='utf-8'))]
                     for p in [data] + [p for p, _ in archives]}
            self.assertEqual(files, {'bugs.json': ['OPEN-ROT-32', 'NEW-ROT-36', 'PERS-ROT-33'],
                                     'a-31.json': ['D-ROT-31', 'OLD-ROT-27'],
                                     'a-33.json': ['A-ROT-32', 'B-ROT-33'],
                                     'a-35.json': ['C-ROT-35', 'E-ROT-34']})
            after = bug_register.load(data, archives, (retired,), rotate=True)
            self.assertEqual([b['id'] for b in after], sum(files.values(), []))
            self.assertEqual(sorted(json.dumps(b, sort_keys=True) for b in after),
                             sorted(json.dumps(b, sort_keys=True) for b in bugs), 'a record changed in the rotation')
            # A second save changes nothing (the split is stable).
            texts = {p: p.read_text(encoding='utf-8') for p in [data] + [p for p, _ in archives]}
            bug_register.save(after, data, archives, (retired,), rotate=True)
            self.assertEqual({p: p.read_text(encoding='utf-8') for p in texts}, texts)
        with self.assertRaises(ValueError):
            bug_register.archive_for(rec('X-ROT-40', 'v0.0.40'), archives)

    def test_rotation_rule(self):
        base = dict(id='BUILD-ROT-33', state='fixed', found_in='v0.0.33-rc1')
        self.assertTrue(bug_register.archivable(base))
        self.assertTrue(bug_register.archivable(dict(base, state='closed')))
        self.assertFalse(bug_register.archivable(dict(base, state='open')))
        # the rotation reaches v0.0.59 since 3 November 2026 (bugs-v0.0.59.json); later series stay live
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.36')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.40')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.42')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.47')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.51')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.54')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.57-dev5')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.58')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.58-dev4')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.59')))
        self.assertTrue(bug_register.archivable(dict(base, found_in='v0.0.59-dev1')))
        self.assertFalse(bug_register.archivable(dict(base, found_in='v0.0.60')))
        self.assertFalse(bug_register.archivable(dict(base, found_in='v0.0.60-dev1')))
        self.assertFalse(bug_register.archivable(dict(base, found_in='v0.0.36'), up_to=35))
        self.assertFalse(bug_register.archivable(dict(base, found_in='unknown', id='AW-20261010-01')))
        two = [{'version': 'v0.0.33', 'at': '2026-10-09'}, {'version': 'v0.0.36-dev3', 'at': '2026-10-11'}]
        self.assertFalse(bug_register.archivable(dict(base, reports=two)), 'a persisting bug stays in bugs.json')
        live, old = bug_register.split([base, dict(base, id='BUILD-ROT-60', found_in='v0.0.60')])
        self.assertEqual([b['id'] for b in live], ['BUILD-ROT-60'])
        self.assertEqual([b['id'] for b in old], ['BUILD-ROT-33'])

    def test_status_cell_keeps_open_bugs_whole(self):
        # 2026-10-31: docs/BUGS.md lists every bug, archived ones too, and reached 95.06 % of its 1 MiB limit; a fixed
        # or closed bug's Status is cut in the table, never an open one's, and the whole text stays in the data
        long_text = ' '.join(['word%d' % i for i in range(80)])
        n = bug_register.STATUS_CELL_DONE
        self.assertEqual(bug_register.status_cell({'state': 'open', 'status': long_text}), long_text)
        done = bug_register.status_cell({'state': 'fixed', 'status': long_text, 'report': 'bugs/X.md'},
                                        page='# X\n\n' + long_text + '\n')
        self.assertTrue(done.endswith('(more on its page)'), done)
        self.assertLessEqual(len(done.split(' ... ')[0]), n)
        self.assertTrue(long_text.startswith(done.split(' ... ')[0]))
        self.assertTrue(bug_register.status_cell({'state': 'closed', 'status': long_text}).endswith(
            '(more in the register data)'))
        self.assertEqual(bug_register.status_cell({'state': 'fixed', 'status': 'short'}), 'short')

    def test_whitespace_baselines_get_the_named_limit(self):
        # RELEASE-PATCH-SIZE-33: docs/releases/patches/PATCH-v<version>.json lists every file of the published
        # base release; the v0.0.33-dev1 baseline (1,811 files) passed 256 KiB.
        sys.path.insert(0, str(ROOT / 'tools'))
        import release
        self.assertEqual(release.text_limit('docs/releases/patches/PATCH-v0.0.33-dev1.json'), 16777216)
        self.assertEqual(release.text_limit('docs/releases/patches/PATCH-v0.0.32.json'), 16777216)
        # since v0.0.55 a baseline at the docs/ root is not a baseline (the layout test refuses it there)
        self.assertEqual(release.text_limit('docs/PATCH-v0.0.33-dev1.json'), release.TEXT_LIMIT)
        self.assertEqual(release.text_limit('docs/bugs/bugs.json'), 16777216)
        # the CHIM inclusion ledger grows with every packaged build (287 KB on 16 October 2026)
        self.assertEqual(release.text_limit('amiwind-toolkit/chim-inclusion.js'), 16777216)
        # a 1.5 MiB hand-written page is over its limit; a 2 MiB bugs.json is within its own
        self.assertGreater(int(1.5 * 1048576), release.text_limit('docs/bugs/SOME-BUG-60.md'))
        self.assertLessEqual(2 * 1048576, release.text_limit('docs/bugs/bugs.json'))
        self.assertEqual(release.text_limit('docs/PATCH-NOTES.md'), release.TEXT_LIMIT)
        self.assertEqual(release.text_limit('tools/PATCH-v0.0.33.json'), release.TEXT_LIMIT)
        self.assertEqual(release.text_limit('README.md'), release.TEXT_LIMIT)

    def test_tracker_files_ship_in_release(self):
        shipped = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        files = [REGISTER, *FROZEN, *sorted((DOCS / 'bugs').iterdir())]
        missing = [p.relative_to(ROOT).as_posix() for p in files
                   if p.is_file() and p.relative_to(ROOT).as_posix() not in shipped]
        self.assertEqual(missing, [], 'tracker files missing from tools/release-files.json')

    # CHIM Engine tracker (maintainer request, 9 October 2026): docs/bugs/CHIM_TRACKER.md, generated with
    # the register; every CHIM bug on it, CHIM- IDs always marked.
    def test_chim_tracker_is_generated_and_lists_every_chim_bug(self):
        bugs = bug_register.load()
        page = DOCS / 'bugs' / 'CHIM_TRACKER.md'
        self.assertTrue(page.is_file(), 'docs/bugs/CHIM_TRACKER.md missing: run tools/bug_register.py render')
        text = page.read_text(encoding='utf-8')
        want = bug_register.chim_tracker(bugs, '', bug_register.chim_version())
        self.assertEqual(text, want, 'docs/bugs/CHIM_TRACKER.md is stale: run tools/bug_register.py render')
        chim = [b for b in bugs if 'chim' in b]
        self.assertTrue(chim)
        missing = [b['id'] for b in chim if '[%s](%s.md)' % (b['id'], b['id']) not in text and
                   '| %s |' % b['id'] not in text]
        self.assertEqual(missing, [], 'CHIM bugs missing from the CHIM Engine tracker')
        unmarked = [b['id'] for b in bugs if bug_register.must_be_chim(b) and 'chim' not in b]
        self.assertEqual(unmarked, [], 'CHIM- IDs or chim-streamer bugs without their CHIM part')
        for key, title in bug_register.CHIM_PARTS:
            self.assertIn('\n## %s\n' % title, text)
        self.assertIn('[CHIM Engine tracker](bugs/CHIM_TRACKER.md)', REGISTER.read_text(encoding='utf-8'))
        self.assertIn('bugs/CHIM_TRACKER.md', (DOCS / 'WORLD_STREAMER.md').read_text(encoding='utf-8'))
        outputs = bug_register.outputs(bugs, bug_register.load_families())
        self.assertIn('docs/bugs/CHIM_TRACKER.md', [p.relative_to(ROOT).as_posix() for p in outputs],
                      'render does not write the CHIM tracker with the register')

    def test_reports_are_valid_and_persisting_bugs_are_listed(self):
        bugs = bug_register.load()
        self.assertEqual([e for e in bug_register.validate(bugs) if 'report' in e and 'needs version' in e], [])
        base = bug(id='BUILD-REPORT-TEST-36')
        for bad in ([{'version': 'dev3', 'at': '2026-10-11 00:43 +0300'}],
                    [{'version': 'v0.0.36-dev3', 'at': '11 October 2026'}],
                    [{'version': 'v0.0.36-dev3', 'at': '2026-10-11 00:43'}],
                    [{'version': 'v0.0.36-dev3', 'at': '2026-10-11'}, {'version': 'v0.0.32', 'at': '2026-10-08'}]):
            self.assertTrue(bug_register.validate([dict(base, reports=bad)]), 'bad reports passed: %r' % bad)
        ok = [{'version': 'v0.0.32', 'at': '2026-10-08'}, {'version': 'v0.0.36-dev3', 'at': '2026-10-11 00:43 +0300'}]
        self.assertEqual(bug_register.validate([dict(base, reports=ok)]), [])
        lines = bug_register.report_lines(dict(base, reports=ok))
        self.assertEqual(lines[0], 'Reported with v0.0.32 at 2026-10-08 (time not recorded)')
        self.assertEqual(lines[1], 'Reported with v0.0.36-dev3 at 2026-10-11 00:43 +0300')
        text = REGISTER.read_text(encoding='utf-8')
        self.assertIn('### Persisting, not resolved', text)
        section = text.split('### Persisting, not resolved')[1].split('### All bugs')[0]
        counts = [len(b['reports']) for b in bug_register.persisting(bugs)]
        self.assertEqual(counts, sorted(counts, reverse=True))
        # PERSISTING IS FOR OPEN BUGS ONLY (REGISTER-STATUS-SINCE-NOT-SHOWN-72, 5 December 2026: the banner headed 70
        # fixed or closed pages and the list's first line was a closed bug): a resolved bug reported two or more times
        # says how often it was reported before the fix, or before it was closed, and is not on the list
        for b in bugs:
            many = len(b.get('reports') or []) >= 2
            if many and b['state'] == 'open':
                self.assertIn('[%s](' % b['id'], section, '%s has 2+ reports but is not in the persisting section' % b['id'])
            else:
                self.assertNotIn('[%s](' % b['id'], section, '%s is %s: not persisting' % (b['id'], b['state']))
            if many and b['report']:
                page = (DOCS / b['report']).read_text(encoding='utf-8')
                persisting = 'PERSISTING: reported %d times; something has to be done' % len(b['reports'])
                if b['state'] == 'open':
                    self.assertIn(persisting, page)
                else:
                    # the heading, not the word: the block's own marker comment and a report's note may say it
                    self.assertNotIn('PERSISTING: reported', page, b['id'])
                    self.assertIn('Reported %d times before %s' % (len(b['reports']), 'the fix' if b['state'] == 'fixed'
                                                                   else 'it was closed'), page, b['id'])
                for line in bug_register.report_lines(b):
                    self.assertIn(line, page)
        tracker = (DOCS / 'bugs' / 'CHIM_TRACKER.md').read_text(encoding='utf-8')
        listed = tracker.split('## Latest changes')[0]
        for b in bugs:
            if 'chim' in b and len(b.get('reports') or []) >= 2:
                if b['state'] == 'open':
                    self.assertIn('Persisting, not resolved', tracker)
                    self.assertIn('[%s](' % b['id'], listed)
                else:
                    self.assertNotIn('[%s](' % b['id'], listed, '%s is %s: not persisting' % (b['id'], b['state']))

    def test_persisting_banner_and_list_are_for_open_bugs_only(self):
        families = {f['key']: f for f in bug_register.load_families()}
        two = [{'version': 'v0.0.32', 'at': '2026-10-08'}, {'version': 'v0.0.33', 'at': '2026-10-09 10:00 +0300'}]
        still = bug(id='TEST-OPEN-32', reports=two, report='bugs/TEST-OPEN-32.md')
        fixed = bug(id='TEST-FIXED-32', state='fixed', fixed_in='v0.0.34', persists_in='fixed in v0.0.34', reports=two,
                    report='bugs/TEST-FIXED-32.md', **FIXED_SINCE)
        closed = bug(id='TEST-CLOSED-32', state='closed', reports=two, report='bugs/TEST-CLOSED-32.md', **CLOSED_SINCE)
        bugs = [still, fixed, closed]
        by_id = {b['id']: b for b in bugs}
        self.assertEqual([b['id'] for b in bug_register.persisting(bugs)], ['TEST-OPEN-32'])
        self.assertTrue(bug_register.is_persisting(still))
        self.assertFalse(bug_register.is_persisting(fixed) or bug_register.is_persisting(closed))
        section = '\n'.join(bug_register.persisting_section(bugs))
        self.assertIn('TEST-OPEN-32', section)
        self.assertNotIn('TEST-FIXED-32', section)
        self.assertNotIn('TEST-CLOSED-32', section)
        for b, heading in ((still, 'PERSISTING: reported 2 times; something has to be done'),
                           (fixed, 'Reported 2 times before the fix'), (closed, 'Reported 2 times before it was closed')):
            page = bug_register.rendered_page('# %s: t\n' % b['id'], b, bugs, by_id, families)
            self.assertIn('## ' + heading, page, b['id'])
            # the heading, not the word: the block's own marker comment says it on every page that lists reports
            self.assertEqual('PERSISTING: reported' in page, b['state'] == 'open', b['id'])
            self.assertIn('- Reported with v0.0.33 at 2026-10-09 10:00 +0300', page)
            # the reports block sits under the title, before the facts, as before
            self.assertLess(page.index(heading), page.index(bug_register.FACTS_BEGIN))
        self.assertNotIn('TEST-FIXED-32', bug_register.table(bugs).split('### All bugs')[0])

    def test_chim_ids_must_carry_their_part(self):
        chim = bug(id='CHIM-TEST-33', family='chim-streamer', build=dict(CHIM_BUILD))
        self.assertTrue(any('carries "chim"' in e for e in bug_register.validate([chim])), 'unmarked CHIM- ID passed')
        self.assertTrue(bug_register.validate([dict(chim, id='CHIMNEY-TEST-33', family='chim-streamer')]),
                        'unmarked chim-streamer bug passed')
        self.assertEqual(bug_register.validate([dict(chim, chim='streaming')]), [])
        self.assertTrue(bug_register.validate([dict(chim, chim='physics')]), 'unknown CHIM part passed')
        self.assertEqual(bug_register.validate([dict(chim, id='STAIRS-TEST-33', family='stairs-collision',
                                                     chim='stairs')]), [], 'an opted-in bug failed')
        self.assertTrue(bug_register.validate([dict(chim, chim='builder', build=dict(LEGACY_BUILD))]),
                        'a CHIM bug without a CHIM version passed')

    def test_bugs_merged_from_other_branches_appear_on_the_chim_tracker(self):
        # A branch registers CHIM-ZONE-FULL-33 before this mechanism existed (no chim, no build): after the
        # merge, render marks it and the page lists it; the build record is still demanded.
        merged = bug(id='CHIM-ZONE-FULL-33', title='Chunk loads fail when the CHIM zone is full', family='heap-memory',
                     where='CHIM engine zone cache, chunk loads', found_in='v0.0.33-dev', persists_in=['v0.0.33-dev'],
                     report='bugs/CHIM-ZONE-FULL-33.md')
        del merged['build']
        stairs = bug(id='CHIM-STAIRGATE-SLOW-33', title='The stair gate is slow on CHIM worlds', family='build-speed',
                     where='stair walkability gate on CHIM worlds', found_in='v0.0.33-dev', tags=['performance'])
        del stairs['build']
        bugs = [bug(), merged, stairs]
        self.assertEqual(bug_register.mark_chim(bugs), ['CHIM-ZONE-FULL-33', 'CHIM-STAIRGATE-SLOW-33'])
        self.assertEqual((merged['chim'], stairs['chim']), ('streaming', 'performance'))
        self.assertEqual(bug_register.mark_chim(bugs), [], 'marking is not idempotent')
        errors = bug_register.validate(bugs)
        self.assertTrue(any('CHIM-ZONE-FULL-33: missing build' in e for e in errors), errors)
        merged['build'] = dict(CHIM_BUILD, name=bug_register.BUILD_SOURCE, source_commit='f95cf75',
                               engine_commit='f95cf75', world_commit='f95cf75', chim_format='0.5')
        del merged['build']['unknown_reason']
        stairs['build'] = dict(merged['build'])
        page = bug_register.chim_tracker(bugs, '# Bug journal\n\n## CHIM-ZONE-FULL-33: found, 9 October 2026\n\nx\n',
                                         '0.1.0', pages=Path(tempfile.gettempdir()) / 'no-such-pages')
        part = page.split('\n## Engine streaming and memory\n', 1)[1].split('\n## ', 1)[0]
        self.assertIn('[CHIM-ZONE-FULL-33](CHIM-ZONE-FULL-33.md)', part)
        self.assertIn('source: CHIM 0.1.0, format 0.5, engine f95cf75', part)
        self.assertIn('CHIM-STAIRGATE-SLOW-33', page.split('\n## Performance\n', 1)[1])
        latest = page.split('## Latest changes', 1)[1].split('\n## ', 1)[0]
        self.assertIn('[CHIM-ZONE-FULL-33](CHIM-ZONE-FULL-33.md): reported in v0.0.33-dev', latest)
        self.assertIn('2 CHIM bugs: 2 open, 0 fixed, 0 closed.', page)
        self.assertNotIn('TEST-BUG-32', page)

    def test_chim_tracker_shortens_closed_statuses_only(self):
        # TRACKER-CHIM-PAGE-SIZE-48: the page reached 75 % of its release text limit at v0.0.48-rc1
        long = 'Fixed in v0.0.48 (24 October 2026): the cause. More detail. Even more detail.'
        self.assertEqual(bug_register.tracker_status({'state': 'fixed', 'status': long}),
                         'Fixed in v0.0.48 (24 October 2026): the cause. (full text: its page)')
        self.assertEqual(len(bug_register.tracker_status({'state': 'fixed', 'status': 'x' * 900})), 300 + 22)
        self.assertEqual(bug_register.tracker_status({'state': 'open', 'status': long}), long)
        self.assertEqual(bug_register.tracker_status({'state': 'closed', 'status': 'Closed.'}), 'Closed.')
        # persisting at v0.0.52-dev1 (95 % of the limit): an open status past 500 characters ends at a sentence
        sentence = 'Open (26 October 2026): the cause is known. ' + 'Details follow here. ' * 30
        cell = bug_register.tracker_status({'state': 'open', 'status': sentence})
        self.assertTrue(cell.endswith('. (full text: the register)'), cell)
        self.assertLessEqual(len(cell), 500 + 26)
        self.assertEqual(len(bug_register.tracker_status({'state': 'open', 'status': 'x' * 900})), 500 + 26)

    # Project requirement, 9 October 2026: every bug says which build it was found in.
    def test_playtest_bugs_must_name_their_build(self):
        bare = bug(id='TEST-PLAY-33', found_in='v0.0.33-dev1', persists_in=['v0.0.33-dev1'])
        del bare['build']
        self.assertTrue(any('missing build' in e for e in bug_register.validate([bare])), 'playtest bug without build')
        for v in ('v0.0.32', 'v0.0.30-rc1', 'v0.0.33-dev2'):
            self.assertTrue(bug_register.validate([dict(bare, found_in=v, persists_in=[v])]), v)
        self.assertEqual(bug_register.validate([dict(bare, found_in='v0.0.33-dev', persists_in=['v0.0.33-dev'])]), [],
                         'a finding on a development line needs no build record')
        self.assertEqual(bug_register.validate([dict(bare, id='OLD-PLAY-29', found_in='v0.0.29-dev2')]), [])
        good = dict(bare, build=dict(LEGACY_BUILD, name='v0.0.33-dev1'))
        self.assertEqual(bug_register.validate([good]), [])
        self.assertEqual(bug_register.validate([dict(bare, build=dict(CHIM_BUILD))]), [])
        bad = [dict(LEGACY_BUILD, source_commit='unknown'),                       # unknown without a reason
               dict(LEGACY_BUILD, unknown_reason='no reason needed'),             # a reason without an unknown
               dict(LEGACY_BUILD, world_commit='0d8bf4f'),                        # a world in a legacy build
               dict(CHIM_BUILD, chim_format=None),                                # half a CHIM build
               dict(LEGACY_BUILD, source_commit='HEAD'), dict(LEGACY_BUILD, name=''),
               dict(CHIM_BUILD, chim_version='0.1'), dict(CHIM_BUILD, chim_format='v0.4'),
               dict(LEGACY_BUILD, path='/private/where'), {k: v for k, v in LEGACY_BUILD.items() if k != 'engine_commit'}]
        for b in bad:
            self.assertTrue(bug_register.validate([dict(bare, build=b)]), b)
        self.assertEqual([b['id'] for b in bug_register.load() if bug_register.needs_build(b) and 'build' not in b], [])

    def test_owner_game_reports_name_their_platform(self):
        dev = dict(LEGACY_BUILD, name='v0.0.36-dev5')
        bare = bug(id='TEST-PLAT-36', found_in='v0.0.36-dev5', persists_in=['v0.0.36-dev5'], reported_by='owner',
                   family='actors-npc', build=dev)
        self.assertTrue(any('missing platform' in e for e in bug_register.validate([bare])), 'maintainer report, no platform')
        self.assertEqual(bug_register.validate([dict(bare, platform='FS-UAE 3.1.66, JIT')]), [])
        self.assertEqual(bug_register.validate([dict(bare, reported_by='developer')]), [], 'only the maintainer reports')
        self.assertEqual(bug_register.validate([dict(bare, family='build-speed')]), [], 'builder families are exempt')
        self.assertEqual(bug_register.validate([dict(bare, id='TEST-PLAT-35', found_in='v0.0.35-dev2',
                                                     persists_in=['v0.0.35-dev2'], build=dict(dev, name='v0.0.35-dev2'))]),
                         [], 'from v0.0.36 on')
        for v in ('unknown', 'not in game'):
            self.assertTrue(bug_register.validate([dict(bare, platform=v)]), v + ' without a reason')
            self.assertEqual(bug_register.validate([dict(bare, platform=v, platform_reason='not recorded')]), [])
        self.assertTrue(bug_register.validate([dict(bare, platform='FS-UAE', platform_reason='x')]), 'reason only for unknown')
        self.assertTrue(bug_register.validate([dict(bare, platform='a' + chr(10) + 'b')]), 'one line')
        # one line, no |, only the generous cap against a pasted page (the tight caps were removed on 2026-11-12)
        self.assertTrue(bug_register.validate([dict(bare, platform='x' * (bug_register.LINE_MAX + 1))]), 'the cap')
        self.assertEqual(bug_register.validate([dict(bare, platform='x' * 300)]), [], 'a long platform line is fine')
        table = bug_register.facts_table(dict(bare, platform='FS-UAE 3.1.66, JIT'), {}, {})
        self.assertIn('| Platform or emulator | FS-UAE 3.1.66, JIT |', table)
        self.assertEqual([b['id'] for b in bug_register.load() if bug_register.needs_platform(b) and not b.get('platform')], [])

    def test_build_record_comes_from_the_receipt(self):
        preview = {'version': '0.0.32', 'source_commit': '0f467e4b907e28930e323b31a9db2fcfc17c1c47',
                   'chim_preview': {'name': 'AmiWind CHIM Preview 1 (v0.0.32 + CHIM Balmora)', 'chim_version': '0.1.0',
                                    'chim_world_format': '0.4', 'base_image': 'v0.0.32 release image (private place)',
                                    'engine': {'branch': 'v0.0.33-chim-engine',
                                               'commit': '0d8bf4feacbf6563485e712ffd1ca4201391c25d'},
                                    'chim_world': {'source': 'a private container run'}}}
        got = bug_register.build_from_receipt(preview, {'chim_version': '0.1.0'})
        self.assertEqual(got, dict(CHIM_BUILD, unknown_reason='the build receipt does not record world commit'))
        self.assertNotIn('private', json.dumps(got))
        dev = {'version': '0.0.32-dev3', 'source_commit': '91a7eebeaff7ed09d1f248817e9652a2feec9916'}
        self.assertEqual(bug_register.build_from_receipt(dev), LEGACY_BUILD)
        mini = {'version': '0.0.33-dev1', 'miniwind': {'description': 'x'}, 'source_commit': 'abcdef1',
                'builder': 'chim', 'chim_version': '0.1.0', 'world_format': '0.5'}
        self.assertEqual(bug_register.build_from_receipt(mini),
                         dict(name='MiniWind v0.0.33-dev1', source_commit='abcdef1', engine_commit='abcdef1',
                              world_commit='abcdef1', chim_version='0.1.0', chim_format='0.5'))
        old = bug_register.build_from_receipt({'version': '0.0.31'})
        self.assertEqual((old['name'], old['source_commit'], old['chim_version']), ('v0.0.31', 'unknown', None))
        self.assertIn('source commit', old['unknown_reason'])
        b = bug(build=got)
        self.assertEqual(bug_register.validate([b]), [])
        rows = dict(bug_register.build_rows(b))
        self.assertEqual(rows['CHIM engine version'], 'CHIM 0.1.0, engine 0d8bf4f, world format 0.4')
        self.assertEqual(rows['From commit'], 'source 0f467e4, engine 0d8bf4f, CHIM world unknown')
        self.assertEqual(bug_register.found_in_cell(dict(b, found_in='v0.0.33-dev')), 'v0.0.33-dev (CHIM Preview 1)')

    # Frames on bug pages follow the documentation image convention (docs/images, release-listed).
    def test_frames_on_bug_pages_are_listed_public_images(self):
        self.assertEqual(bug_register.image_problems(bug_register.load()), [])
        with tempfile.TemporaryDirectory() as tmp:
            pages, images = Path(tmp) / 'bugs', Path(tmp) / 'images'
            pages.mkdir()
            images.mkdir()
            good = 'amiwind-v0.0.33-chim-specks-bridge.png'
            (images / good).write_bytes(bug_register.IMAGE_MAGIC['.png'][0] + b'x' * 100)
            (images / 'amiwind-v0.0.33-big.png').write_bytes(bug_register.IMAGE_MAGIC['.png'][0] + b'x' * 1048577)
            (images / 'amiwind-v0.0.33-fake.png').write_bytes(b'not a png')
            text = ('# TEST-BUG-32: t\n\n![Specks, CHIM Preview 1, Balmora bridge](../images/%s)\n\n'
                    '```markdown\n![example](images/x.png)\n```\n' % good)
            (pages / 'TEST-BUG-32.md').write_text(text, encoding='utf-8')
            b = bug(report='bugs/TEST-BUG-32.md')
            rel = 'docs/images/' + good
            listed = ({rel}, set(), {rel}, {rel})
            self.assertEqual(bug_register.image_problems([b], pages, images, listed), [])
            self.assertEqual(bug_register.bug_images(b, pages), [good])
            for media, word in (((set(), set(), {rel}, {rel}), 'DOCUMENTATION_IMAGES'),
                                (({rel}, set(), set(), {rel}), 'release-files.json'),
                                (({rel}, set(), {rel}, set()), '.gitignore')):
                problems = bug_register.image_problems([b], pages, images, media)
                self.assertTrue(problems and word in problems[0], (word, problems))
            for ref, word in (('images/TEST-BUG-32/a.png', 'live in docs/images'), ('../images/Bad_Name.png', 'name'),
                              ('../images/amiwind-v0.0.33-gone.png', 'missing'),
                              ('../images/amiwind-v0.0.33-big.png', 'limit'),
                              ('../images/amiwind-v0.0.33-fake.png', 'not a PNG')):
                (pages / 'TEST-BUG-32.md').write_text('# TEST-BUG-32: t\n\n![f](%s)\n' % ref, encoding='utf-8')
                problems = bug_register.image_problems([b], pages, images, listed)
                self.assertTrue(any(word in p for p in problems), (ref, problems))
            (pages / 'TEST-BUG-32.md').write_text(text, encoding='utf-8')
            page = bug_register.chim_tracker([dict(b, id='TEST-BUG-32', chim='rendering')], '# Bug journal\n', '0.1.0',
                                             pages=pages)
            self.assertIn('[TEST-BUG-32](TEST-BUG-32.md) ([1 frame](../images/%s))' % good, page)

    def test_chim_changes_are_newest_first_and_capped(self):
        # since 16 November 2026 the CHIM tracker's latest changes are the CHIM bugs' own dated events (the hand-written
        # journal's headings before: journal_changes, kept for the frozen journals)
        chim = bug(id='CHIM-A-33', chim='format', history=[{'at': '2026-10-%02d' % d, 'note': 'fact %d' % d}
                                                             for d in range(9, 30)])
        bugs = [chim, bug(id='TEST-B-32', history=[{'at': '2026-10-31', 'note': 'not a CHIM bug'}])]
        got = bug_register.chim_changes(bugs)
        self.assertEqual(len(got), 10)
        self.assertEqual([g[0] for g in got[:2]], ['2026-10-29', '2026-10-28'])
        self.assertTrue(all(g[1]['id'] == 'CHIM-A-33' for g in got))
        self.assertEqual(got[0][2:], ('history', 'fact 29'))
        journal = '# Bug journal\n\n' + ''.join('## Entry %d, 9 October 2026\n\n%s\n\n' % (i, 'CHIM-A-33' if i % 2 else 'TEST-B-32')
                                               for i in range(30))
        self.assertEqual(len(bug_register.journal_changes(bugs, journal)), 10)

    def test_a_deferral_to_a_version_expires_with_it(self):
        # REGISTER-DEFERRAL-EXPIRES-53: "deferred ... to v0.0.52" is no reason inside v0.0.52 or later
        def late(identifier, deferred):
            return {'id': identifier, 'title': identifier, 'state': 'open', 'deferred': deferred,
                    'persists_in': ['v0.0.40', 'v0.0.45', 'v0.0.50']}
        bugs = [late('NOW-01', '2026-10-20: deferred to v0.0.53, after the doors'),
                late('PAST-01', '2026-10-20: deferred to v0.0.52, after the doors'),
                late('NEXT-01', '2026-10-20: deferred to v0.0.54, after the doors'),
                late('NONE-01', '2026-10-20: after the doors')]
        for version in ('0.0.53-dev2', '0.0.53-rc1', '0.0.53', 'v0.0.53'):
            rows = {b['id']: r for b, r in bug_register.long_persisting(bugs, None, version)}
            self.assertIsNone(rows['NOW-01'], version)
            self.assertIsNone(rows['PAST-01'], version)
            self.assertIn('deferred by the maintainer', rows['NEXT-01'])
            self.assertIn('deferred by the maintainer', rows['NONE-01'])
        self.assertEqual(bug_register.deferral_expired(bugs[0], '0.0.53-dev1'), 'v0.0.53')
        # an earlier version, or no version given, keeps the deferral
        rows = {b['id']: r for b, r in bug_register.long_persisting(bugs, None, '0.0.52-dev3')}
        self.assertIsNone(rows['PAST-01'])
        self.assertIn('deferred by the maintainer', rows['NOW-01'])
        self.assertTrue(all(r for _, r in bug_register.long_persisting(bugs)))
        # a place on the release TODO list still counts
        rows = {b['id']: r for b, r in bug_register.long_persisting(bugs, '- [ ] NOW-01 re-triage', '0.0.53')}
        self.assertEqual(rows['NOW-01'], 'on the release TODO list')

    # REGISTER-STATUS-SINCE-NOT-SHOWN-72 (5 December 2026): the filing and the closing are two typed records of the entry
    # (who as a role, when in UTC, the version; a closing also the maintainer's approval and the explanation), never only
    # a sentence in its free-text status.
    def test_filed_and_closed_records_are_typed_and_required(self):
        orig = bug(id='TEST-ORIG-32')
        fixed = bug(id='TEST-FIX-32', state='fixed', fixed_in='v0.0.34', persists_in='fixed in v0.0.34', **FIXED_SINCE)
        closed = bug(id='TEST-CLOSE-32', state='closed', **CLOSED_SINCE)
        self.assertEqual(bug_register.validate([orig, fixed, closed]), [])

        def refused(b, word, others=(orig,)):
            errors = bug_register.validate(list(others) + [b])
            self.assertTrue(any(word in e for e in errors), '%s passed: %r' % (word, errors))
        # every entry carries its Filed record; a fixed or closed one its Closed record, an open one none
        refused({k: v for k, v in orig.items() if k != 'filed'}, 'filed record')
        refused({k: v for k, v in fixed.items() if k != 'closed'}, 'closed record')
        refused({k: v for k, v in closed.items() if k != 'closed'}, 'closed record')
        refused(dict(orig, id='TEST-OPENED-32', **CLOSED_SINCE), 'only a fixed or closed entry')
        c = CLOSED_SINCE['closed']
        for key in ('by', 'at', 'version', 'approved', 'why'):
            refused(dict(closed, closed={k: v for k, v in c.items() if k != key}), 'closed is {')
        for key, wrong in (('by', 'Somebody'), ('at', '9 October 2026'), ('at', '2026-10-09 09:30'), ('version', '0.0.32'),
                           ('approved', 'maybe'), ('why', {'kind': 'wontfix'}), ('why', 'not-a-bug'),
                           ('commit', 'XYZ'), ('gate', 0), ('colour', 'red')):
            refused(dict(closed, closed=dict(c, **{key: wrong})), 'closed')
        refused(dict(closed, closed=dict(c, why={'kind': 'not-a-bug', 'note': 'a | b'})), 'why note')
        for key, wrong in (('by', 'owner'), ('at', 'yesterday'), ('version', 'dev5'), ('colour', 'red')):
            refused(dict(orig, filed=dict(FILED, **{key: wrong})), 'filed')
        # written at the change (the UTC time, no backfill source): the role, the version and the approval are named
        refused(dict(orig, filed=dict(FILED, by='not-recorded')), 'names the role')
        refused(dict(closed, closed=dict(c, approved='not-recorded')), 'approved')
        refused(dict(closed, closed=dict(c, version='unknown')), 'names the role and the version')
        # a backfilled one may say not recorded
        old = {'by': 'not-recorded', 'at': 'unknown', 'version': 'unknown', 'approved': 'not-recorded',
               'why': {'kind': 'not-recorded'}}
        self.assertEqual(bug_register.validate([dict(closed, closed=old)]), [])
        self.assertEqual(bug_register.validate([dict(orig, filed=dict(FILED, by='not-recorded', at='2026-10-09',
                                                                      source='register history'))]), [])
        refused(dict(orig, filed=dict(FILED, source='a guess')), 'source')
        # a closing by the maintainer is his approval
        refused(dict(closed, closed=dict(c, by='maintainer', approved='no')), 'approved yes')
        # the explanation: fixed for a fixed entry, one of the rest for a closed one; a duplicate names its original
        refused(dict(fixed, closed=dict(c, why={'kind': 'not-a-bug'})), '"fixed"')
        refused(dict(closed, closed=dict(c, why={'kind': 'fixed'})), 'was not fixed')
        refused(dict(closed, closed=dict(c, why={'kind': 'duplicate'})), 'duplicate')
        refused(dict(closed, duplicate_of='TEST-ORIG-32'), 'duplicate')
        refused(dict(closed, closed=dict(c, why={'kind': 'not-a-bug', 'of': 'TEST-ORIG-32'})), 'names "of"')
        self.assertEqual(bug_register.validate([orig, dict(closed, duplicate_of='TEST-ORIG-32', **DUPLICATE_SINCE)]), [])
        refused(dict(closed, duplicate_of='TEST-ORIG-32', closed=dict(c, why={'kind': 'duplicate', 'of': 'TEST-FIX-32'})),
                'duplicate_of', (orig, fixed))
        self.assertEqual(bug_register.validate([orig, dict(closed, closed=dict(c, why={'kind': 'superseded',
                                                                                         'of': 'TEST-ORIG-32'}))]), [])
        for kind in ('superseded', 'outdated', 'not-recorded'):
            self.assertEqual(bug_register.validate([dict(closed, closed=dict(c, why={'kind': kind}))]), [], kind)
        refused(dict(closed, closed=dict(c, why={'kind': 'superseded', 'of': 'TEST-NONE-32'})), 'another registered ID')
        # an open entry stores only a judgement; a fixed or closed one none (its explanation is in the Closed record)
        judged = {'kind': 'cannot-reproduce', 'at': '2026-12-05 16:00 +0200', 'version': 'v0.0.72-dev5',
                  'note': 'three journeys past the table drew it'}
        self.assertEqual(bug_register.validate([dict(orig, status_reason=judged)]), [])
        refused(dict(orig, status_reason={'kind': 'cannot-reproduce'}), 'judged')
        refused(dict(orig, status_reason={'kind': 'seen-in-newest'}), 'status_reason')
        refused(dict(closed, status_reason=judged), 'only an open entry')
        refused(dict(fixed, status_reason={'kind': 'fixed-confirmed'}), 'only an open entry')
        # the last look at the fault, typed
        look = {'at': '2026-12-05 16:00 +0200', 'version': 'v0.0.72-dev5', 'how': 'in play', 'seen': False}
        self.assertEqual(bug_register.validate([dict(orig, last_checked=look)]), [])
        for wrong in (dict(look, how='glanced'), dict(look, seen='no'), dict(look, at='5 December'), {'at': look['at']},
                      dict(look, note='a | b'), dict(look, by='x')):
            refused(dict(orig, last_checked=wrong), 'last_checked')
        # the old regressions list is refused until backfill-since has turned it into reopenings
        refused(dict(orig, regressions=[{'version': 'v0.0.52', 'at': '2026-10-26', 'was': 'fixed',
                                         'fixed_in': 'v0.0.45'}]), 'backfill-since')
        # every entry of the register carries its Filed record, every fixed and closed one its Closed record
        reg = bug_register.load()
        self.assertEqual([b['id'] for b in reg if 'filed' not in b], [])
        self.assertEqual([b['id'] for b in reg if b['state'] in ('fixed', 'closed') and 'closed' not in b], [])
        self.assertEqual([b['id'] for b in reg if 'regressions' in b], [])

    # The status rows (REGISTER-STATUS-SINCE-NOT-SHOWN-72, decided 5 December 2026): Status, Last checked, Status reason,
    # Filed and Closed head every page's facts table, generated from typed fields only; Status and Last checked are the
    # register tables' columns too.
    def test_status_rows_come_from_typed_fields_only(self):
        rel = {'dates': {'v0.0.58': '2026-11-02', 'v0.0.59': '2026-11-04', 'v0.0.60': '2026-11-05',
                         'v0.0.61': '2026-11-07', 'v0.0.58-dev3': '2026-11-01'},
               'finals': ['v0.0.58', 'v0.0.59', 'v0.0.60', 'v0.0.61']}
        self.assertEqual(bug_register.STATUS_ROWS, ('Status', 'Last checked', 'Status reason', 'Filed', 'Closed'))

        def rows(b, by_id=None):
            return dict(bug_register.status_rows(b, by_id or {}, rel))
        # the census table: reported once in v0.0.58-dev3, never looked at again: Unknown from the third release on
        census = bug(id='TEST-TABLE-58', found_date='2026-11-01', found_in='v0.0.58-dev3', persists_in=['v0.0.58-dev3'])
        r = rows(census)
        # one rule, bug_register.STALE_IS_UNKNOWN: Unknown since the third release without a look, or Open as reported
        # the Status cell names the kind of Unknown; plain "Unknown" never appears (5 December 2026)
        self.assertEqual(r['Status'], 'Unknown (stale), since 7 November 2026, in v0.0.61'
                         if bug_register.STALE_IS_UNKNOWN else 'Open, since 1 November 2026, in v0.0.58-dev3')
        self.assertEqual(r['Last checked'], '1 November 2026, in v0.0.58-dev3, a report (time not recorded)')
        # the stale reason names the version of the last look, the releases since and what the last look was
        self.assertEqual(r['Status reason'], 'Not seen or checked since v0.0.58-dev3 (3 releases); the last look: '
                                             'first noticed, 1 November 2026.')
        self.assertEqual(bug_register.status_group(census, rel),
                         'unknown-stale' if bug_register.STALE_IS_UNKNOWN else 'open')
        # derived when the register is rendered, never stored: the entry keeps state open and no status_reason
        self.assertEqual((census['state'], 'status_reason' in census), ('open', False))
        self.assertEqual(r['Filed'], 'By the maintainer, on 9 October 2026 at 08:00 UTC, in v0.0.32-dev3')
        self.assertEqual(r['Closed'], 'Not closed')
        self.assertEqual(bug_register.reason_kind(census, rel), 'stale')
        # two releases later it is still Open; a sighting in a later line makes a stale one Open again
        fresh = dict(census, found_in='v0.0.59-dev1', found_date='2026-11-03')
        self.assertEqual(rows(fresh)['Status'], 'Open, since 3 November 2026, in v0.0.59-dev1')
        self.assertEqual(bug_register.reason_kind(fresh, rel), 'seen-in-newest')
        again = dict(census, reports=[{'version': 'v0.0.61', 'at': '2026-11-08 10:15 +0200'}])
        self.assertEqual(rows(again)['Status'], 'Open, since 1 November 2026, in v0.0.58-dev3')
        self.assertEqual(rows(again)['Last checked'], '8 November 2026 08:15 UTC, in v0.0.61, a report')
        self.assertEqual(bug_register.status_group(again, rel), 'open')
        # a judged open entry is Unknown since the judgement, until a newer sighting
        judged = dict(fresh, status_reason={'kind': 'cannot-reproduce', 'at': '2026-11-06', 'version': 'v0.0.60',
                                            'note': 'Three walks past it drew it.'})
        r = rows(judged)
        self.assertEqual(r['Status'], 'Unknown (cannot reproduce), since 6 November 2026, in v0.0.60')
        self.assertEqual(bug_register.status_group(judged, rel), 'unknown-judged')
        little = dict(fresh, status_reason={'kind': 'not-enough-information', 'at': '2026-11-06',
                                            'version': 'v0.0.60'})
        self.assertEqual(rows(little)['Status'], 'Unknown (not enough information), since 6 November 2026, in v0.0.60')
        self.assertEqual(rows(little)['Status reason'],
                         'Not enough information to check it (judged 6 November 2026, in v0.0.60).')
        self.assertEqual(bug_register.status_group(little, rel), 'unknown-judged')
        for x in (census, judged, little):
            self.assertNotEqual(rows(x)['Status'].split(',')[0], 'Unknown')
        self.assertEqual(r['Status reason'], 'Cannot be reproduced (judged 6 November 2026, in v0.0.60). Three walks '
                                             'past it drew it.')
        seen = dict(judged, reports=[{'version': 'v0.0.61', 'at': '2026-11-08'}])
        self.assertEqual(rows(seen)['Status'], 'Open, since 3 November 2026, in v0.0.59-dev1')
        # a check that did not see it
        checked = dict(fresh, last_checked={'at': '2026-11-06 12:00 +0200', 'version': 'v0.0.60', 'how': 'in play',
                                            'seen': False})
        self.assertEqual(rows(checked)['Last checked'],
                         '6 November 2026 10:00 UTC, in v0.0.60, in play, the fault not seen')
        self.assertEqual(bug_register.reason_kind(checked, rel), 'reported-not-reproduced')
        # a fix on its way, open
        step = dict(stage='fixed in source', who='a gated commit', where='v0.0.61-dev2 (529b5854, gate 15600)',
                    when='2026-11-06', how='gate 15600', why='the table is drawn')
        self.assertEqual(rows(dict(fresh, closure=[step]))['Status reason'],
                         'Fixed in source in v0.0.61-dev2 (529b5854, gate 15600), 6 November 2026; not in a release yet.')
        # fixed and closed: since their Closed record, which the Closed row shows
        shipped = dict(step, stage='shipped', where='v0.0.61 (abc1234)', when='2026-11-07')
        played = dict(step, stage='confirmed in play', where='v0.0.61 (abc1234)', when='2026-11-08')
        closing = {'by': 'developer', 'at': '2026-11-08T12:03Z', 'version': 'v0.0.61', 'approved': 'yes',
                   'why': {'kind': 'fixed', 'note': 'the leg joins are closed'}, 'commit': '529b5854', 'gate': 15600}
        fixed = bug(id='TEST-FIXED-58', state='fixed', fixed_in='v0.0.61', persists_in='fixed in v0.0.61',
                    closure=[step, shipped, played], closed=closing)
        r = rows(fixed)
        self.assertEqual(r['Status'], 'Fixed, since 8 November 2026, in v0.0.61')
        self.assertEqual(r['Last checked'], '8 November 2026, in v0.0.61, in play, the fault not seen (time not recorded)')
        self.assertEqual(r['Status reason'], 'The fix is confirmed: confirmed in play, v0.0.61 (abc1234), 8 November 2026.')
        self.assertEqual(r['Closed'], 'By the developer, on 8 November 2026 at 12:03 UTC, in v0.0.61; approved by the '
                                      'maintainer; fixed: the leg joins are closed (529b585, gate 15600)')
        self.assertEqual(rows(dict(fixed, closed=dict(closing, approved='no')))['Closed'].split('; ')[1],
                         'not approved by the maintainer yet')
        self.assertEqual(rows(dict(fixed, closed=dict(closing, approved='not-asked')))['Closed'].split('; ')[1],
                         'the maintainer was not asked')
        self.assertEqual(rows(dict(fixed, closed=dict(closing, by='maintainer')))['Closed'],
                         'By the maintainer, on 8 November 2026 at 12:03 UTC, in v0.0.61; fixed: the leg joins are '
                         'closed (529b585, gate 15600)')
        unknown = {'by': 'not-recorded', 'at': 'unknown', 'version': 'unknown', 'approved': 'not-recorded',
                   'why': {'kind': 'fixed'}}
        r = rows(dict(fixed, closed=unknown, closure=[]))
        self.assertEqual(r['Status'], 'Fixed (date and version not recorded)')
        self.assertEqual(r['Closed'], 'By someone not recorded, on a date not recorded, in a version not recorded; the '
                                      'maintainer\'s approval not recorded; fixed')
        self.assertEqual(rows(dict(fixed, closed=dict(unknown, version='v0.0.61')))['Status'],
                         'Fixed, in v0.0.61 (date not recorded)')
        orig = bug(id='TEST-ORIG-32', report='bugs/TEST-ORIG-32.md')
        dup = bug(id='TEST-DUP-32', state='closed', duplicate_of='TEST-ORIG-32', **DUPLICATE_SINCE)
        r = rows(dup, {'TEST-ORIG-32': orig})
        self.assertEqual(r['Status'], 'Closed, since 9 October 2026, in v0.0.32-dev3')
        self.assertEqual(r['Status reason'], 'Closed: a duplicate of [TEST-ORIG-32](TEST-ORIG-32.md).')
        self.assertTrue(r['Closed'].endswith('the maintainer was not asked; a duplicate of [TEST-ORIG-32](TEST-ORIG-32.md)'),
                        r['Closed'])
        lost = dict(dup, duplicate_of=None, closed=dict(unknown, why={'kind': 'not-recorded'}))
        self.assertEqual(rows(lost)['Status'], 'Closed (date and version not recorded)')
        self.assertEqual(rows(lost)['Status reason'], 'Not recorded when it was closed.')
        self.assertTrue(rows(lost)['Closed'].endswith('; explanation not recorded'), rows(lost)['Closed'])
        self.assertEqual(rows(dict(census, filed={'by': 'not-recorded', 'at': '2026-10-07', 'version': 'v0.0.30',
                                                  'source': 'register history'}))['Filed'],
                         'By someone not recorded, on 7 October 2026, time not recorded, in v0.0.30')
        # never from the free-text status
        self.assertEqual(rows(dict(census, status='Fixed long ago, closed, whatever')), rows(census))
        # the register's tables carry Status and Last checked
        table = bug_register.table([census, fixed])
        self.assertIn('| Status | Last checked |', table)
        self.assertIn(bug_register.status_text(fixed), table)
        self.assertIn(bug_register.last_checked_text(fixed), table)
        # the page: the status rows first, on a page without the facts too
        old = {k: v for k, v in bug(id='OLD-BUG-29', state='fixed', fixed_in='v0.0.29', report='bugs/OLD-BUG-29.md',
                                    **FIXED_SINCE).items() if k not in bug_register.FACTS}
        page = bug_register.rendered_page('# OLD-BUG-29: t\n', old, [old], {'OLD-BUG-29': old}, {}, rel)
        self.assertEqual(list(bug_register.parse_fact_table(page))[:6], ['Fact'] + list(bug_register.STATUS_ROWS))
        # every page of the register shows them
        for b in bug_register.load():
            if b['report']:
                text = (DOCS / b['report']).read_text(encoding='utf-8')
                self.assertEqual(list(bug_register.parse_fact_table(text))[1:6], list(bug_register.STATUS_ROWS), b['id'])
        # the counts keep the Unknown kinds apart, inside the open count (an Unknown entry is open, never closed)
        judged = dict(fresh, id='TEST-JUDGED-58', status_reason={'kind': 'cannot-reproduce', 'at': '2026-11-06',
                                                                 'version': 'v0.0.60'})
        again = dict(census, id='TEST-AGAIN-58', reports=[{'version': 'v0.0.61', 'at': '2026-11-08'}])
        closed = bug(id='TEST-SHUT-58', state='closed', **CLOSED_SINCE)
        group = [census, again, judged, fixed, closed]
        self.assertEqual([bug_register.status_group(x, rel) for x in group],
                         ['unknown-stale' if bug_register.STALE_IS_UNKNOWN else 'open', 'open', 'unknown-judged',
                          'fixed', 'closed'])
        self.assertEqual(bug_register.counts_line(group, rel),
                         '5 bugs: 3 open (Open %d, Unknown (stale) %d, Unknown (judged) 1), 1 fixed, 1 closed.'
                         % ((1, 1) if bug_register.STALE_IS_UNKNOWN else (2, 0)))
        self.assertEqual(bug_register.STATUS_GROUPS, ('open', 'unknown-stale', 'unknown-judged', 'fixed', 'closed'))
        self.assertEqual(sorted(bug_register.UNKNOWN_WORDS.values()),
                         ['Unknown (cannot reproduce)', 'Unknown (not enough information)', 'Unknown (stale)'])
        # the register table carries the kind in the Status column, never a plain "Unknown"
        table = bug_register.table([census, judged])
        self.assertNotIn('| Unknown, ', table)
        self.assertIn('| Unknown (cannot reproduce), since 6 November 2026, in v0.0.60 |', table)

    # THE CLOSED RECORD has one writer (REGISTER-STATUS-SINCE-NOT-SHOWN-72): who (a role), now in UTC, the version, the
    # maintainer's approval and the explanation; anything missing or wrong is refused and the entry stays untouched
    def test_closed_record_is_written_by_the_tool_and_refuses_what_is_wrong(self):
        b = bug(id='TEST-CLOSE-58', fix_commit='529b5854')
        rec = bug_register.closed_record(b, 'developer', 'yes', 'v0.0.72-dev5', {'kind': 'fixed'}, gate=16162,
                                         state='fixed')
        self.assertEqual(sorted(rec), ['approved', 'at', 'by', 'commit', 'gate', 'version', 'why'])
        self.assertTrue(bug_register.UTC_AT_RE.match(rec['at']), rec['at'])
        self.assertEqual((rec['by'], rec['version'], rec['approved'], rec['commit'], rec['gate']),
                         ('developer', 'v0.0.72-dev5', 'yes', '529b5854', 16162))
        self.assertIs(b['closed'], rec)
        judged = bug(id='TEST-CLOSE2-58', status_reason={'kind': 'cannot-reproduce', 'at': '2026-11-06',
                                                         'version': 'v0.0.60'})
        bug_register.closed_record(judged, 'maintainer', 'not-asked', 'v0.0.72', {'kind': 'outdated'}, state='closed')
        self.assertNotIn('status_reason', judged)
        for args, kw in ((('Somebody', 'yes', 'v1', {'kind': 'fixed'}), {'state': 'fixed'}),
                         (('developer', 'maybe', 'v1', {'kind': 'fixed'}), {'state': 'fixed'}),
                         (('developer', 'yes', 'v1', {'kind': 'outdated'}), {'state': 'fixed'}),
                         (('developer', 'yes', 'v1', {'kind': 'fixed'}), {'state': 'closed'}),
                         (('developer', 'yes', 'v1', {'kind': 'not-recorded'}), {'state': 'closed'}),
                         (('developer', 'yes', 'v1', {'kind': 'fixed'}), {'state': 'open'}),
                         (('developer', 'yes', 'v1', {'kind': 'fixed'}), {'state': 'fixed', 'gate': '16162'}),
                         (('developer', 'yes', 'v1', {'kind': 'fixed'}), {'state': 'fixed', 'gate': 0})):
            untouched = bug(id='TEST-CLOSE3-58')
            with self.assertRaises(ValueError, msg=repr((args, kw))):
                bug_register.closed_record(untouched, *args, **kw)
            self.assertNotIn('closed', untouched)

    def test_backfill_since_derives_from_the_entry_and_is_idempotent(self):
        # bug_register.py backfill-since: the Filed and Closed records from the entry's own data and the register's own
        # history; "not recorded" where neither has it, never guessed; never an existing record overwritten; the old
        # regressions lists become reopenings; run twice, the second run changes nothing
        step = dict(stage='fixed in source', who='a gated commit', where='v0.0.66-dev2 (505a6332)', when='2026-11-13',
                    how='gate 1', why='the check passes')
        shipped = dict(step, stage='shipped', where='v0.0.66-dev2 (3988c6e4)', when='2026-11-15 10:00 +0200')
        seen = dict(step, stage='confirmed by the maintainer', where='v0.0.66-dev3 (3988c6e4)', when='2026-11-16')

        def bare(**kw):
            b = bug(**kw)
            b.pop('filed')
            return b

        def fixed(i, fixed_in='v0.0.40', **kw):
            return bare(id='TEST-F%d-32' % i, state='fixed', fixed_in=fixed_in, persists_in='fixed in ' + fixed_in, **kw)
        kept = dict(FIXED_SINCE['closed'])
        bugs = [bare(id='TEST-ORIG-32', reported_by='review'),                   # a review names no role
                fixed(1, 'v0.0.66-dev2', closure=[step, shipped, seen]),          # its last confirmed step
                fixed(3),                                                         # the register's history
                fixed(5, 'v0.0.42', reported_by='gate:stair-walk'),               # before the history: not recorded
                fixed(6, closed=kept),                                            # kept
                bare(id='TEST-C1-32', state='closed', duplicate_of='TEST-ORIG-32'),  # the history, a duplicate
                bare(id='TEST-C2-32', state='closed'),                            # before the history: not recorded
                bare(id='TEST-R1-32', reported_by='developer',
                     regressions=[{'version': 'v0.0.52', 'at': '2026-10-26 10:00 +0200', 'was': 'fixed',
                                   'fixed_in': 'v0.0.45', 'by': 'abc1234', 'note': 'holes again'}],
                     history=[{'at': '2026-10-20', 'note': 'Before the regression: fixed in source, v0.0.45 '
                                                           '(036b90a7; a gated commit; gate 1: x)'}])]
        everyone = {'TEST-F3-32': ('open', None), 'TEST-C1-32': ('open', None), 'TEST-C2-32': ('closed', None),
                    'TEST-F5-32': ('fixed', 'v0.0.42'), 'TEST-ORIG-32': ('open', None)}
        snapshots = [('2026-10-07', 'v0.0.30', dict(everyone)),
                     ('2026-10-10', 'v0.0.33-dev1', dict(everyone, **{'TEST-F3-32': ('fixed', 'v0.0.39'),
                                                                      'TEST-C1-32': ('closed', None),
                                                                      'TEST-R1-32': ('open', None)})),
                     ('2026-10-12', 'v0.0.38', dict(everyone, **{'TEST-F3-32': ('fixed', 'v0.0.40'),
                                                                 'TEST-C1-32': ('closed', None),
                                                                 'TEST-R1-32': ('open', None)}))]
        changed = bug_register.backfill_since(bugs, snapshots)
        by_id = {b['id']: b for b in bugs}
        nr, unk = 'not-recorded', 'unknown'
        # filed: the role of reported_by; when and the version from the first snapshot that holds it, unknown when the
        # oldest snapshot read holds it already
        self.assertEqual(by_id['TEST-ORIG-32']['filed'], {'by': nr, 'at': unk, 'version': unk})
        self.assertEqual(by_id['TEST-F3-32']['filed'], {'by': 'maintainer', 'at': unk, 'version': unk,
                                                        'source': 'report facts'})
        self.assertEqual(by_id['TEST-F5-32']['filed']['by'], 'build-check')
        self.assertEqual(by_id['TEST-R1-32']['filed'], {'by': 'developer', 'at': '2026-10-10', 'version': 'v0.0.33-dev1',
                                                        'source': 'register history'})
        # closed: the history (fixed in v0.0.39 first, then in v0.0.40: in its state since the third snapshot); else the
        # last confirmed step; who is never guessed; the maintainer's confirmation is his approval; the fix's commit
        self.assertEqual(by_id['TEST-F1-32']['closed'], {'by': nr, 'at': '2026-11-16', 'version': 'v0.0.66-dev3',
                                                         'approved': 'yes', 'why': {'kind': 'fixed'},
                                                         'commit': '505a6332', 'source': 'closure step'})
        self.assertEqual(by_id['TEST-F3-32']['closed'], {'by': nr, 'at': '2026-10-12', 'version': 'v0.0.38',
                                                         'approved': nr, 'why': {'kind': 'fixed'},
                                                         'source': 'register history'})
        self.assertEqual(by_id['TEST-F5-32']['closed'], {'by': nr, 'at': unk, 'version': unk, 'approved': nr,
                                                         'why': {'kind': 'fixed'}})
        self.assertEqual(by_id['TEST-F6-32']['closed'], kept)
        self.assertEqual(by_id['TEST-C1-32']['closed'], {'by': nr, 'at': '2026-10-10', 'version': 'v0.0.33-dev1',
                                                         'approved': nr, 'why': {'kind': 'duplicate', 'of': 'TEST-ORIG-32'},
                                                         'source': 'register history'})
        # closed before the history read, no explanation recorded: it stays Closed, "not recorded when it was closed"
        self.assertEqual(by_id['TEST-C2-32']['closed']['why'], {'kind': nr})
        self.assertEqual(bug_register.status_since(by_id['TEST-C2-32'])[0], 'Closed')
        # the regressions list became a reopening, the closing it reopens a closed-history record
        r1 = by_id['TEST-R1-32']
        self.assertNotIn('regressions', r1)
        self.assertEqual(r1['closed_history'], [{'n': 1, 'by': nr, 'at': unk, 'version': 'v0.0.45', 'approved': nr,
                                                 'why': {'kind': 'fixed'}, 'source': 'regressions list',
                                                 'commit': '036b90a7'}])
        self.assertEqual(r1['reopenings'], [{
            'n': 1, 'at': '2026-10-26T08:00Z', 'version': 'v0.0.52', 'by': nr, 'seen_in': 'not recorded', 'was': 'fixed',
            'closing': 1, 'window': {'closed_version': 'v0.0.45', 'closed_commit': '036b90a7', 'seen_version': 'v0.0.52',
                                     'seen_commit': unk},
            'what': 'holes again', 'source': 'regressions list', 'cause': 'abc1234'}])
        self.assertEqual(bug_register.validate(bugs), [])
        self.assertEqual(sorted(changed), sorted(by_id))
        self.assertEqual(bug_register.backfill_since(bugs, snapshots), {}, 'a second run changed something')
        source = (ROOT / 'tools' / 'bug_register.py').read_text(encoding='utf-8')
        self.assertIn("add_parser('backfill-since'", source)

    # A reopening is appended and the closing it reopens kept (REGISTER-REGRESSIONS-UNIFIED-72, 5 December 2026): each
    # cycle (filed, closed, came back, closed again) stays on the page with its regression window, and neither list is
    # ever rewritten.
    def test_reopened_twice_keeps_every_closing_and_its_window(self):
        rel = {'dates': {}, 'finals': ['v0.0.46', 'v0.0.52', 'v0.0.55', 'v0.0.58']}
        first = {'by': 'developer', 'at': '2026-10-20T12:03Z', 'version': 'v0.0.46', 'approved': 'yes',
                 'why': {'kind': 'fixed'}, 'commit': '036b90a7', 'gate': 100}
        b = bug(id='TEST-BACK-46', state='fixed', fixed_in='v0.0.46', persists_in='fixed in v0.0.46', closed=dict(first))
        self.assertEqual(bug_register.validate([b]), [])
        place = {'map': dict(MAP), 'coordinates': dict(COORDS)}
        e1 = bug_register.reopen(b, 'v0.0.52', '2026-10-25', by='a1b2c3d', role='tester', seen_in='v0.0.52',
                                 commit='abc12345', what='the holes are back', place=place)
        self.assertEqual(e1, {'n': 1, 'at': '2026-10-25', 'version': 'v0.0.52', 'by': 'tester', 'seen_in': 'v0.0.52',
                              'was': 'fixed', 'closing': 1,
                              'window': {'closed_version': 'v0.0.46', 'closed_commit': '036b90a7',
                                         'seen_version': 'v0.0.52', 'seen_commit': 'abc12345'},
                              'what': 'the holes are back', 'cause': 'a1b2c3d', 'map': MAP, 'coordinates': COORDS})
        self.assertEqual((b['state'], b['fixed_in'], 'closed' in b, b['severity']), ('open', None, False, 'high'))
        self.assertEqual(b['closed_history'], [dict(first, n=1)])
        self.assertEqual(bug_register.validate([b]), [])
        r = dict(bug_register.status_rows(b, {}, rel))
        self.assertEqual(r['Status'], 'Open, since 25 October 2026, in v0.0.52')
        self.assertEqual(r['Status reason'], 'Came back (reopened 1 time; last between v0.0.46 and v0.0.52).')
        self.assertEqual(r['Closed'], 'Not closed')
        # closed again, and back again: the first reopening and the first closing stay as they were
        second = dict(first, at='2026-11-02T09:00Z', version='v0.0.55', commit='def45678', gate=200)
        b.update(state='fixed', fixed_in='v0.0.55', persists_in='fixed in v0.0.55', closed=dict(second))
        self.assertEqual(bug_register.validate([b]), [])
        before = json.loads(json.dumps(b))
        bug_register.reopen(b, 'v0.0.58', '2026-11-04 14:03 +0200', role='maintainer', commit='0123abcd')
        self.assertEqual([x['n'] for x in b['reopenings']], [1, 2])
        self.assertEqual(b['reopenings'][0], before['reopenings'][0])
        self.assertEqual(b['closed_history'], before['closed_history'] + [dict(second, n=2)])
        self.assertEqual(b['reopenings'][1]['at'], '2026-11-04T12:03Z')
        self.assertEqual(b['reopenings'][1]['seen_in'], '0123abcd')
        self.assertEqual(b['reopenings'][1]['window'], {'closed_version': 'v0.0.55', 'closed_commit': 'def45678',
                                                        'seen_version': 'v0.0.58', 'seen_commit': '0123abcd'})
        self.assertEqual(bug_register.validate([b]), [])
        self.assertEqual(bug_register.append_only_problems([before], [b]), [])
        rows = bug_register.parse_fact_table(bug_register.facts_table(b, {b['id']: b}, {}, rel))
        self.assertEqual(list(rows)[1:7], ['Status', 'Last checked', 'Status reason', 'Filed', 'Closed', 'Reopened'])
        self.assertEqual(rows['Reopened'], '&bull; 25 October 2026, time not recorded, version v0.0.52<br>'
                                           '&bull; 4 November 2026, 12:03 UTC, version v0.0.58')
        self.assertEqual(rows['Status reason'], 'Came back (reopened 2 times; last between v0.0.55 and v0.0.58).')
        self.assertEqual(rows['Regression guard'], 'No guard recorded: no look book page and no REGRESSION marker '
                                                   'names it')
        self.assertEqual(rows['Regression window'], 'Came back between v0.0.46 (036b90a) and v0.0.52 (abc1234)<br>'
                                                    'Came back between v0.0.55 (def4567) and v0.0.58 (0123abc)')
        self.assertNotIn('Reopened', bug_register.parse_fact_table(bug_register.facts_table(bug(), {}, {}, rel)))
        block = bug_register.timeline_block(b)
        self.assertIn(bug_register.REOPENED_HEAD, block)
        self.assertIn('| 2 | 4 November 2026, 12:03 UTC | v0.0.58 | Came back between v0.0.55 (def4567) and v0.0.58 '
                      '(0123abc) | not recorded | Came back in v0.0.58. |', block)
        self.assertEqual([s['kind'] for s in bug_register.sightings(b)],
                         ['noticed', 'filed', 'fixed', 'came back', 'fixed', 'came back'])
        # the regressions command lists it with its windows and its guard (none)
        listed = bug_register.regressions_list([b, bug(id='TEST-NEVER-32')])
        self.assertEqual([x['id'] for x in listed], ['TEST-BACK-46'])
        self.assertIsNone(listed[0]['guard'])
        self.assertEqual([x['window_text'] for x in listed[0]['reopenings']],
                         ['Came back between v0.0.46 (036b90a) and v0.0.52 (abc1234)',
                          'Came back between v0.0.55 (def4567) and v0.0.58 (0123abc)'])
        self.assertTrue(bug_register.regressions_text(listed)[0].startswith(
            'TEST-BACK-46 (open, came back 2 times; guard: no guard)'))
        # append only: a rewrite or a removal of reopening 1 or of a closing is refused against the earlier register
        old = [json.loads(json.dumps(b))]
        rewritten = json.loads(json.dumps(b))
        rewritten['reopenings'][0]['what'] = 'something else'
        self.assertEqual(bug_register.append_only_problems(old, [rewritten]),
                         ['TEST-BACK-46: reopenings 1 was changed (a record is never edited; a new event is appended)'])
        gone = json.loads(json.dumps(b))
        gone['closed_history'] = gone['closed_history'][1:]
        self.assertIn('TEST-BACK-46: closed_history 2 was removed', bug_register.append_only_problems(old, [gone]))
        self.assertTrue(bug_register.append_only_problems(old, []))
        # numbered with no gap, the closing it names, the window from that closing, a role, a what
        r2 = b['reopenings'][1]
        for wrong in (dict(r2, n=3), dict(r2, closing=5), dict(r2, window=dict(r2['window'], closed_version='v0.0.50')),
                      dict(r2, window=dict(r2['window'], seen_version='v0.0.57')), dict(r2, by='Somebody'),
                      dict(r2, was='gone'), {k: v for k, v in r2.items() if k != 'what'}):
            self.assertTrue(bug_register.validate([dict(b, reopenings=[b['reopenings'][0], wrong])]), wrong)
        # a closing older than the last return is refused: the entry is open until it is closed again
        early = dict(b, state='fixed', fixed_in='v0.0.58', persists_in='fixed in v0.0.58',
                     closed=dict(second, at='2026-11-01T09:00Z'))
        self.assertTrue(any('came back on' in e for e in bug_register.validate([early])))
        # the command line: reopen names who saw it, set --state fixed or closed names who closed it and the approval
        source = (ROOT / 'tools' / 'bug_register.py').read_text(encoding='utf-8')
        for name in ("add_parser('regressions'", "add_parser('append-only'"):
            self.assertIn(name, source)
        with self.assertRaises(SystemExit):
            bug_register.main(['reopen', 'TEST-BACK-46', '--version', 'v0.0.58', '--at', '2026-11-04'])

    # REGISTER-COORDINATES-ROW-72 (5 December 2026): the place a bug was seen, read off the debug HUD, as typed fields:
    # the map the engine loaded (its id, interior or exterior, the game it comes from) and the coordinates (global and
    # local position, the camera's heading and tilt, the cell, the region, the object aimed at, where the numbers came from)
    def test_map_and_coordinates_are_typed_and_shown_under_where(self):
        good = bug(map=dict(MAP), coordinates=dict(COORDS))
        self.assertEqual(bug_register.validate([good]), [])
        for ok in (dict(MAP, type='interior', game='tribunal', id='ri71c3339d8b'), dict(MAP, game='bloodmoon'),
                   dict(MAP, file='maps/seyda.chim'), dict(id='seyda')):
            self.assertEqual(bug_register.validate([bug(map=ok)]), [], ok)
        for bad in (dict(MAP, type='inside'), dict(MAP, game='morrowind2'), dict(MAP, id='Seyda Neen'), dict(MAP, id=''),
                    dict(MAP, name='Seyda Neen'), {}, 'seyda', dict(MAP, file='a|b')):
            self.assertTrue(bug_register.validate([bug(map=bad)]), 'bad map passed: %r' % (bad,))
        interior = {k: v for k, v in COORDS.items() if k not in ('global_xyz', 'region')}
        for ok in (interior, dict(source='console', local_xyz=[1.5, -2, 3]), dict(source='session', cell='Seyda Neen, '
                                                                                  'Census and Excise Office', pitch=30)):
            self.assertEqual(bug_register.validate([bug(coordinates=ok)]), [], ok)
        for bad in (dict(COORDS, global_xyz=[1, 2]), dict(COORDS, local_xyz=['a', 2, 3]), dict(COORDS, local_xyz=[1, True, 3]),
                    dict(COORDS, heading=360), dict(COORDS, heading=-1), dict(COORDS, heading=4.5), dict(COORDS, pitch=91),
                    dict(COORDS, source='a guess'), {k: v for k, v in COORDS.items() if k != 'source'},
                    dict(COORDS, x=1), dict(COORDS, cell='a|b'), dict(COORDS, region='two\nlines'),
                    dict(source='hud'), dict(COORDS, aim={}), dict(COORDS, aim=dict(name='Table', owner='x')), []):
            self.assertTrue(bug_register.validate([bug(coordinates=bad)]), 'bad coordinates passed: %r' % (bad,))
        rows = bug_register.parse_fact_table(bug_register.facts_table(good, {}, {}))
        names = list(rows)
        self.assertEqual(names[names.index('Where') + 1:names.index('Where') + 3], ['Map', 'Coordinates'])
        self.assertEqual(rows['Map'], '`seyda` (exterior, the base game)')
        self.assertEqual(rows['Coordinates'], 'global -10198 -71534 221; local 266 36 55; facing NE 045, tilt P:-5; '
                                              'cell -2,-9; Bitter Coast Region; aimed at Table (`furn_de_table_01`, '
                                              'reference 39); from a picture\'s debug HUD')
        bare = bug_register.parse_fact_table(bug_register.facts_table(bug(), {}, {}))
        self.assertEqual((bare['Map'], bare['Coordinates']), ('not recorded', 'not recorded'))
        self.assertEqual(bug_register.map_text(dict(MAP, type='interior', game='tribunal', file='maps/r1.chim')),
                         '`seyda` (interior, Tribunal; map file `maps/r1.chim`)')

    # REGISTER-COORDINATES-ROW-72 (5 December 2026): what was left-clicked in the debug HUD's inspect mode is typed too,
    # "clicked_on", on the entry and on each sighting and return; it is not always there (insert if applicable /
    # available), and an entry without it stays valid. The row follows Coordinates; the record id and the game name lead.
    def test_clicked_on_is_typed_optional_and_shown_after_coordinates(self):
        good = bug(map=dict(MAP), coordinates=dict(COORDS), clicked_on=dict(CLICKED))
        self.assertEqual(bug_register.validate([good]), [])
        self.assertEqual(bug_register.validate([bug(map=dict(MAP), coordinates=dict(COORDS))]), [])
        for ok in (dict(record='furn_de_table_01'), dict(name='Fargoth'), dict(ref='39'), dict(entity='e4'),
                   dict(position=[1.5, -2, 3]), dict(lines=['one pinned line'])):
            self.assertEqual(bug_register.validate([bug(clicked_on=ok)]), [], ok)
        for bad in ({}, 'Table', [], dict(CLICKED, owner='x'), dict(CLICKED, record='a|b'), dict(CLICKED, ref=-1),
                    dict(CLICKED, ref=True), dict(CLICKED, name='two\nlines'), dict(CLICKED, model='a`b'),
                    dict(CLICKED, position=[1, 2]), dict(CLICKED, position=[1, 'b', 3]), dict(CLICKED, lines=[]),
                    dict(CLICKED, lines='one'), dict(CLICKED, lines=['a\tb']), dict(CLICKED, lines=['x'] * 11),
                    dict(CLICKED, lines=['x' * 129])):
            self.assertTrue(bug_register.validate([bug(clicked_on=bad)]), 'bad clicked_on passed: %r' % (bad,))
        rows = bug_register.parse_fact_table(bug_register.facts_table(good, {}, {}))
        names = list(rows)
        self.assertEqual(names[names.index('Where') + 1:names.index('Where') + 4], ['Map', 'Coordinates', 'Clicked on'])
        self.assertEqual(rows['Clicked on'], '`furn_de_table_01`, Table, reference 39; entity e1207; model '
                                             '`meshes/f/furn_de_table_01.nif`; position 266 36 55.5; pinned lines: '
                                             '`ent e1207 obj furn_de_table_01 ref 39`<br>'
                                             '`model meshes/f/furn_de_table_01.nif pos 266 36 55.5`')
        self.assertNotIn('Clicked on', bug_register.parse_fact_table(bug_register.facts_table(bug(), {}, {})))
        # a sighting and a return carry it too; one without it stays valid and shows "-" in the column
        with_k = {'version': 'v0.0.72-dev5', 'at': '2026-12-05 15:00 +0200', 'who': 'maintainer', 'map': dict(MAP),
                  'coordinates': dict(COORDS), 'clicked_on': dict(CLICKED)}
        without = {'version': 'v0.0.72-dev5', 'at': '2026-12-05 15:30 +0200', 'who': 'journey'}
        b = bug(found_date='2026-11-29', found_in='v0.0.70', persists_in=['v0.0.70', 'v0.0.72-dev5'],
                reports=[with_k, without], platform='FS-UAE 3.1.66, JIT')
        self.assertEqual(bug_register.validate([b]), [])
        self.assertTrue(bug_register.validate([dict(b, reports=[dict(with_k, clicked_on={}), without])]))
        self.assertEqual(bug_register.SIGHTING_COLUMNS.index('clicked_on'),
                         bug_register.SIGHTING_COLUMNS.index('coordinates') + 1)
        self.assertIn('| Clicked on |', bug_register.SIGHTING_HEAD)
        seen = [r for r in bug_register.sightings(b) if r['kind'] == 'seen again']
        self.assertEqual([r['clicked_on'] for r in seen],
                         ['`furn_de_table_01`, Table, reference 39; entity e1207; model '
                          '`meshes/f/furn_de_table_01.nif`; position 266 36 55.5', '-'])
        block = bug_register.timeline_block(b)
        self.assertIn('position 266 36 55.5 | maintainer | - |', block)
        self.assertIn('| v0.0.72-dev5 | seen again | - | - | - | - | journey | - |', block)

    # TRACKER-FEATURE-LINKING-72 (5 December 2026): "feature" names the one row of docs/complete-game.json an entry belongs
    # to (a feature, a part or an outside part, complete_game.py row_keys); a key that names no row is refused, an entry
    # filed on or after FEATURE_REQUIRED_FROM must carry one, the page shows it next to Family, and the batch links many
    # entries at once, all or nothing.
    def test_feature_names_one_row_of_the_complete_game(self):
        doc = json.loads((DOCS / 'complete-game.json').read_text(encoding='utf-8'))
        rows = bug_register.feature_rows()
        self.assertEqual(list(rows), [r['key'] for g in ('features', 'children', 'outside') for r in doc.get(g) or []])
        import complete_game
        if hasattr(complete_game, 'row_keys'):
            self.assertEqual(list(rows), complete_game.row_keys(complete_game.load()))
        self.assertTrue(all(len(k) <= bug_register.FEATURE_MAX and bug_register.FEATURE_RE.match(k) for k in rows))
        feature, outside = doc['features'][0]['key'], doc['outside'][0]['key']
        for key in (feature, outside):
            self.assertEqual(bug_register.validate([bug(feature=key)]), [], key)
        for bad in ('', 'Tooling', 'no row', 'quest--main', '-tooling', 'tooling-', 'x' * 49, 12, None, [outside],
                    'not-a-row-of-the-game'):
            self.assertTrue(bug_register.validate([bug(feature=bad)]), 'bad feature passed: %r' % (bad,))
        # an unread row list passes nothing
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(bug_register.feature_rows(Path(tmp) / 'missing.json'))
            broken = Path(tmp) / 'broken.json'
            broken.write_text('{"features": [{"name": "no key"}]}', encoding='utf-8')
            self.assertIsNone(bug_register.feature_rows(broken))
        self.assertIn('unchecked', ' '.join(bug_register.validate_feature(bug(feature=outside), None, 'X')))
        # the ratchet, by the Filed record's UTC date
        day = datetime.date.fromisoformat(bug_register.FEATURE_REQUIRED_FROM)
        on = dict(FILED, at=day.isoformat() + 'T00:00Z')
        before = dict(FILED, at=(day - datetime.timedelta(days=1)).isoformat() + 'T23:59Z')
        self.assertEqual(bug_register.validate([bug(filed=before)]), [])
        self.assertTrue(any('without a feature' in e for e in bug_register.validate([bug(filed=on)])))
        self.assertEqual(bug_register.validate([bug(filed=on, feature=outside)]), [])
        # only a Filed record the tool wrote at the filing (a UTC time, no backfill source) is held to it: a record
        # backfill-since derived from the history after that day is not (the old tool filed it; the batch links it)
        backfilled = dict(on, source='register history')
        self.assertEqual([bug_register.feature_required(x) for x in (
            {}, {'filed': {'at': 'unknown'}}, {'filed': dict(before)}, {'filed': {'at': day.isoformat()}}, {'filed': on},
            {'filed': backfilled})],
            [False, False, False, False, True, False])
        self.assertEqual(bug_register.validate([bug(filed=backfilled)]), [])
        # the row, next to Family; none without a feature
        table = bug_register.parse_fact_table(bug_register.facts_table(bug(feature=outside), {}, {}))
        names = list(table)
        self.assertEqual(names[names.index('Family') + 1], 'Feature')
        self.assertEqual(table['Feature'], '%s (`%s`)' % (rows[outside], outside))
        self.assertNotIn('Feature', bug_register.parse_fact_table(bug_register.facts_table(bug(), {}, {})))
        # the batch: all or nothing
        a, b = bug(id='TEST-FEAT-A-72'), bug(id='TEST-FEAT-B-72', feature=outside)
        by_id = {a['id']: a, b['id']: b}
        for plan in ({}, [], {a['id']: 3}, {a['id']: feature, 'TEST-NOT-THERE-72': feature},
                     {a['id']: feature, b['id']: 'not-a-row-of-the-game'}, {a['id']: 'Bad Key'}):
            with self.assertRaises(ValueError):
                bug_register.link_features(by_id, plan)
            self.assertNotIn('feature', a, 'a refused batch wrote: %r' % (plan,))
            self.assertEqual(b['feature'], outside, 'a refused batch wrote: %r' % (plan,))
        self.assertEqual(bug_register.link_features(by_id, {a['id']: feature, b['id']: feature}),
                         'feature: 2 entries named: 1 linked, 1 moved to another row, 0 already on their row')
        self.assertEqual((a['feature'], b['feature']), (feature, feature))
        self.assertIn('2 already on their row', bug_register.link_features(by_id, {a['id']: feature, b['id']: feature}))
        with self.assertRaises(ValueError):          # a row list without that key
            bug_register.link_features(by_id, {a['id']: outside}, rows={})

    # REGISTER-REGRESSIONS-UNIFIED-72 (5 December 2026): every sighting is typed (version, date, build, place, who) and the
    # page lists them in order: noticed, seen again, fixed, came back.
    def test_sightings_are_typed_and_listed_in_order(self):
        seen = [{'version': 'v0.0.70', 'at': '2026-11-30 10:00 +0200', 'build': 'v0.0.70', 'who': 'maintainer',
                 'map': dict(MAP), 'coordinates': dict(COORDS), 'note': 'still there'},
                {'version': 'v0.0.72-dev5', 'at': '2026-12-05 15:00 +0200', 'who': 'journey'}]
        closing = {'n': 1, 'by': 'developer', 'at': '2026-12-01T10:00Z', 'version': 'v0.0.71', 'approved': 'yes',
                   'why': {'kind': 'fixed'}, 'commit': '036b90a7'}
        back = {'n': 1, 'at': '2026-12-05T14:00Z', 'version': 'v0.0.72-dev5', 'by': 'maintainer', 'seen_in': 'v0.0.72-dev5',
                'was': 'fixed', 'closing': 1, 'window': {'closed_version': 'v0.0.71', 'closed_commit': '036b90a7',
                                                         'seen_version': 'v0.0.72-dev5', 'seen_commit': 'unknown'},
                'what': 'The table is gone again.', 'map': dict(MAP)}
        # found after the platform rule began: the entry names the platform it was seen on
        b = bug(found_date='2026-11-29', found_in='v0.0.70', persists_in=['v0.0.70', 'v0.0.72-dev5'], reports=seen,
                filed=dict(FILED, at='2026-11-29T09:00Z', version='v0.0.70'), closed_history=[closing], reopenings=[back],
                platform='FS-UAE 3.1.66, JIT')
        self.assertEqual(bug_register.validate([b]), [])
        for bad in (dict(seen[0], who='Somebody'), dict(seen[0], map=dict(MAP, type='inside')),
                    dict(seen[0], coordinates=dict(COORDS, heading=400)), dict(seen[0], build='a|b'),
                    dict(seen[0], place='here')):
            self.assertTrue(bug_register.validate([dict(b, reports=[bad, seen[1]])]), 'bad sighting passed: %r' % (bad,))
        rows = bug_register.sightings(b)
        self.assertEqual([r['kind'] for r in rows], ['noticed', 'filed', 'seen again', 'fixed', 'seen again', 'came back'])
        self.assertEqual(rows[2]['map'], '`seyda` (exterior, the base game)')
        self.assertEqual((rows[3]['build'], rows[3]['who'], rows[3]['note']),
                         ('036b90a', 'the developer', 'fixed; approved by the maintainer'))
        self.assertEqual((rows[5]['build'], rows[5]['who'], rows[5]['map']),
                         ('v0.0.72-dev5', 'the maintainer', '`seyda` (exterior, the base game)'))
        block = bug_register.timeline_block(b)
        self.assertIn('Sightings, oldest first', block)
        self.assertIn(bug_register.SIGHTING_HEAD, block)
        self.assertIn('| 2026-11-30 10:00 +0200 | v0.0.70 | seen again | v0.0.70 | `seyda` (exterior, the base game) | '
                      'global -10198 -71534 221', block)
        self.assertLess(block.index('Sightings, oldest first'), block.index('Reopened, oldest first'))
        self.assertLess(block.index('Reopened, oldest first'), block.index('Dated events'))

    # REGISTER-REGRESSIONS-UNIFIED-72: an entry names what guards it against coming back (its look book page, the test a
    # REGRESSION marker in the code names), checked both ways against tests/lookbook/pages.json and the markers
    def test_regression_guard_is_typed_and_checked_both_ways(self):
        guard = {'lookbook': ['HELD-LIGHT-IN-HAND'], 'tests': ['tests/test_fp_held_item.py::OnePlacement.test_x']}
        self.assertEqual(bug_register.validate([bug(guard=guard)]), [])
        for bad in ({}, {'lookbook': 'HELD-LIGHT-IN-HAND'}, {'lookbook': []}, {'tests': ['nottests/x.py']},
                    {'tests': ['tests/test_b.py', 'tests/test_a.py']}, {'lookbook': ['lower-case']}, {'pages': ['X-Y']}):
            self.assertTrue(bug_register.validate([bug(guard=bad)]), 'bad guard passed: %r' % (bad,))
        pages = [{'id': 'HELD-LIGHT-IN-HAND', 'register': ['TEST-A-32']}, {'id': 'ROBE-WORN', 'register': []}]
        markers = [{'entry': 'TEST-A-32', 'test': 'tests/test_fp_held_item.py', 'test_name': 'OnePlacement.test_x'},
                   {'entry': 'TEST-A-32', 'test': 'tests/test_fp_held_item.py', 'test_name': 'OnePlacement.test_x'}]
        a = bug(id='TEST-A-32', guard=guard)
        self.assertEqual(bug_register.guard_problems([a], pages, markers), [])
        for wrong, word in ((dict(a, guard=None), 'HELD-LIGHT-IN-HAND'),                 # the page names it, not the entry
                            (dict(a, guard={'lookbook': ['HELD-LIGHT-IN-HAND']}), 'test_fp_held_item'),  # the marker
                            (dict(a, guard=dict(guard, lookbook=['ROBE-WORN'])), 'ROBE-WORN'),  # the page does not
                            (dict(a, guard=dict(guard, tests=guard['tests'] + ['tests/test_z.py'])), 'test_z'),  # no marker
                            (dict(a, guard=dict(guard, lookbook=['NO-SUCH-PAGE'])), 'NO-SUCH-PAGE')):
            if wrong.get('guard') is None:
                wrong = {k: v for k, v in wrong.items() if k != 'guard'}
            problems = bug_register.guard_problems([wrong], pages, markers)
            self.assertTrue(any(word in p for p in problems), (word, problems))
        bare = bug(id='TEST-A-32')
        self.assertEqual(bug_register.sync_guards([bare], pages, markers), ['TEST-A-32'])
        self.assertEqual(bare['guard'], guard)
        self.assertEqual(bug_register.sync_guards([bare], pages, markers), [], 'not idempotent')
        row = bug_register.parse_fact_table(bug_register.facts_table(bare, {}, {}))['Regression guard']
        self.assertIn('[HELD-LIGHT-IN-HAND](../lookbook/HELD-LIGHT-IN-HAND.md)', row)
        self.assertIn('`tests/test_fp_held_item.py::OnePlacement.test_x`', row)
        self.assertIn('(../LOOKBOOK.md#regression-markers)', row)
        # the register and the code agree today
        self.assertEqual(bug_register.guard_problems(bug_register.load()), [])

    def test_frozen_trackers_are_marked(self):
        for p in FROZEN:
            self.assertTrue(p.is_file(), p)
            head = '\n'.join(p.read_text(encoding='utf-8').splitlines()[:6])
            self.assertIn(FROZEN_BANNER, head, 'frozen tracker lacks banner: %s' % p.name)


if __name__ == '__main__':
    unittest.main()
