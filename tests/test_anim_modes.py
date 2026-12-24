# SPDX-License-Identifier: GPL-3.0-only
"""Every animation mode of the original checked (ANIM-ALL-CHARACTERS-57, docs/ANIMKIT.md "Every mode of the original").

The engine's mode list (aw_animpick_rules.inc AW_PickModes, the one `dbg animkit modes` checks in play) is
config/anim-modes.json, row for row; it covers every group of the original's humanoid file and marks the first-person
file's; its verdicts and the hands' poses follow the group rules (tests/aga_animmodes_test.c); the build-side report
(tools/anim_modes.py) finds a mode missing from a table, a section without its key and a stance without its hands'
pose; the check is a subcommand of the kit's command (no new command or setting) and is documented."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(Path(__file__).resolve().parent)]
import anim_coverage  # noqa: E402
import anim_modes  # noqa: E402
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def engine_modes():
    """The engine's list as tests/aga_animmodes_test.c writes it (the C checks pass first)."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'modes.tsv'
        native.NativeSourceTests().compile_run('aga_animmodes_test.c', [SRC / 'aw_animkit_rules.c', SRC / 'aw_anim.c'],
                                               defines=['AW_ANIM_HOST_TEST'], cflags=UBSAN, arguments=[str(out)])
        return anim_modes.parse_engine(out.read_text(encoding='utf-8'))


def awsk(groups, keys=()):
    """A minimal AWSK table (engine aw_skel.h layout): one bone, the GROUPS one frame each, KEYS (group, text)."""
    head = struct.pack('>4sHHIffHH', b'AWSK', 2, 1, len(groups), 8.0, 1.0, len(groups), len(keys))
    body = struct.pack('>h', -1) + b'\0\0' + bytes([0, 0, 0, 0])
    body += b''.join(struct.pack('>24sII', g.encode(), i, i) for i, g in enumerate(groups))
    body += b''.join(struct.pack('>32sHHI', t.encode(), groups.index(g), 0, groups.index(g)) for g, t in keys)
    return head + body


class TheList(unittest.TestCase):
    def test_engine_list_is_the_data_row_for_row(self):
        # the C checks (verdicts, fallbacks, the hands' poses) run first; then its every mode is a row of the data
        rows = [{k: v for k, v in m.items() if k != 'from'} for m in anim_modes.load()['modes']]
        self.assertEqual(engine_modes(), rows)

    def test_list_covers_the_originals_humanoid_files(self):
        doc = anim_modes.load()
        humanoid = [m for m in doc['modes'] if m['kind'] == 'humanoid']
        groups = {m['group'] for m in humanoid}
        self.assertEqual(len(humanoid), 165)
        self.assertEqual(groups, set(doc['groups']['3p']))
        self.assertEqual(len(groups), 139)
        # the first-person file's groups are exactly the rows marked first_person
        self.assertEqual({m['group'] for m in humanoid if m['first_person']}, set(doc['groups']['1p']))
        # every source file's group is a mode (a beast, a woman, the dancers, the werewolf)
        for key in ('3p_beast', '3p_female', '1p_beast', '1p_female', 'own'):
            self.assertTrue(set(doc['groups'][key]) <= groups, key)
        # and every group of the original is catalogued with its hook (tools/anim_coverage.py)
        hooks = dict(anim_coverage.catalogue())
        self.assertEqual(sorted(g for g in groups if g not in hooks), [])
        # each row names the files that have its group
        for m in humanoid:
            self.assertEqual(m['from'], [k for k in anim_modes.SOURCES if m['group'] in doc['groups'].get(k, ())])
        self.assertEqual(sum(m['kind'] == 'creature' for m in doc['modes']), 61)

    def test_every_family_has_its_rule(self):
        doc = anim_modes.load()
        self.assertEqual({m['family'] for m in doc['modes']}, set(doc['families']))
        self.assertEqual(doc['families'], anim_modes.FAMILIES)
        self.assertEqual(doc['kinds'], anim_modes.KINDS)

    def test_hands_contract_is_the_one_the_poses_name(self):
        # the hands' poses are the 28-frame stance contract (tools/prepare_hands.py stance_clips): idle, draw, lower
        # and one swing; a stance clip of its own for a slash or a thrust changes AW_PickHandsPose and this list
        import prepare_hands
        for stance in prepare_hands.STANCES:
            self.assertEqual([c[0] for c in prepare_hands.stance_clips(stance)], ['idle', 'draw', 'lower', 'punch'])
        poses = {m['hands'].split()[0] for m in anim_modes.load()['modes'] if m.get('hands')}
        self.assertTrue(set(prepare_hands.STANCES) <= poses | {'1t', 'bow'}, poses)


class Report(unittest.TestCase):
    def run_folder(self, tmp, humanoid, hands, creature=None):
        progs = Path(tmp) / 'actor-library' / 'id1' / 'progs'
        progs.mkdir(parents=True)
        (progs / 'humanoid.awsk').write_bytes(humanoid)
        (progs / 'humanoid_1st.awsk').write_bytes(hands)
        if creature:
            (progs / 'k_000000000000.awsk').write_bytes(creature)
        return Path(tmp)

    def test_report_finds_the_gaps(self):
        doc = anim_modes.load()
        groups = [g for g in doc['groups']['3p'] if g != 'hit5']
        keys = [(m['group'], m['variant'] + ' start') for m in doc['modes']
                if m['kind'] == 'humanoid' and m['variant'] and m['group'] in groups
                and not (m['group'] == 'weapononehand' and m['variant'] == 'slash')]
        creature = awsk(['idle', 'walkforward', 'attack1'])
        with tempfile.TemporaryDirectory() as tmp:
            run = self.run_folder(tmp, awsk(groups, sorted(set(keys))), awsk(['1h', 'sps']), creature)
            rep = anim_modes.report(run)
            gaps = {(g['kind'], g['group'], g.get('variant', ''), g['gap']) for g in rep['gaps']}
            self.assertIn(('npc', 'hit5', '', 'missing'), gaps)
            self.assertIn(('npc', 'weapononehand', 'slash', 'no key'), gaps)
            self.assertNotIn(('npc', 'weapononehand', 'chop', 'no key'), gaps)
            self.assertIn(('player_1p', 'idlehh', '', 'no first-person pose'), gaps)
            self.assertIn(('player_1p', 'weapononehand', 'slash', 'no first-person pose'), gaps)
            self.assertNotIn(('player_1p', 'idle1h', '', 'no first-person pose'), gaps)
            self.assertNotIn(('player_1p', 'spellcast', 'self', 'no first-person pose'), gaps)
            npc = {(r['group'], r['variant']): r for r in rep['kinds']['npc']['modes']}
            # ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the wander idles are played (the Wander package); the inventory
            # picture's poses are still the player's only
            self.assertNotIn('not_played', npc[('idle2', '')])
            self.assertEqual(npc[('inventoryhandtohand', '')].get('not_played'),
                             anim_coverage.pending_for('inventoryhandtohand'))
            self.assertEqual(rep['kinds']['npc_beast'], {'table': 'progs/humanoid_kna.awsk', 'error': 'not in this run'})
            crea = rep['creatures']['progs/k_000000000000.awsk']
            table = {r['group']: r['table'] for r in crea['modes']}
            self.assertEqual((table['attack1'], table['attack2'], table['runforward']), ('present', 'missing', 'missing'))
            page = anim_modes.markdown(rep)
            self.assertIn('| npc (', page)
            self.assertIn('hit5', page)
            self.assertEqual(anim_modes.main(['report', str(run), '--check']), 1)

    def test_creature_section_judged_against_its_original(self):
        # a creature's cast its own files have (their 'self start') and its table lacks is a gap; a section its files
        # never had (no 'touch start') is not a mode of its original
        doc = anim_modes.load()
        tab = (['idle', 'spellcast'], {'spellcast': ['equip start']})
        rows = anim_modes.creature_rows(doc, tab, ['idle', 'spellcast'], {'spellcast': ['self start', 'self stop']})
        by = {(r['group'], r['variant']): r for r in rows}
        self.assertEqual((by[('spellcast', 'self')]['original'], by[('spellcast', 'self')]['table']), (True, 'no key'))
        self.assertEqual((by[('spellcast', 'touch')]['original'], by[('spellcast', 'touch')]['table']), (False, 'no key'))
        self.assertEqual((by[('idle', '')]['original'], by[('idle', '')]['table']), (True, 'present'))
        self.assertFalse(by[('attack1', '')]['original'])

    def test_a_later_place_holds_the_key(self):
        # the beast file's second spellcast (spellcast_2) holds the casts' keys; the engine's key_frame reads them there
        tab = (['spellcast', 'spellcast_2'], {'spellcast': ['equip start'], 'spellcast_2': ['self start']})
        self.assertEqual(anim_modes.holds(tab, 'spellcast', 'self'), 'present')
        self.assertEqual(anim_modes.holds(tab, 'spellcast', 'touch'), 'no key')
        self.assertEqual(anim_modes.holds(tab, 'spellcast', 'equip'), 'present')


class Shipped(unittest.TestCase):
    def test_check_is_a_subcommand_of_the_kit(self):
        kit = (SRC / 'aw_animkit.c').read_text(encoding='utf-8')
        self.assertIn('if(argc>=2 && !strcmp(argv[1],"modes")){modes_command();return;}', kit)
        start = kit.index('static void modes_command(void) {')
        body = kit[start:kit.index('\n}\n', start)]
        for word in ('Cmd_AddCommand', 'Cvar_RegisterVariable', 'malloc', 'Z_Malloc', 'Hunk_Alloc'):
            self.assertNotIn(word, body)     # only while typed: no record, no setting, nothing allocated
        self.assertIn('AW_PickModes(kind,modes_visit,&c)', body)
        line = next(l for l in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                    if l.startswith('PLAYTESTING|animkit|'))
        self.assertIn('modes [all / player / 1p / play]', line)

    def test_tool_ships_and_is_documented(self):
        files = json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8'))
        for path in ('tools/anim_modes.py', 'config/anim-modes.json', 'tests/aga_animmodes_test.c',
                     'tests/test_anim_modes.py'):
            self.assertIn(path, files)
        page = (ROOT / 'docs/ANIMKIT.md').read_text(encoding='utf-8')
        for item in ('## Every mode of the original', 'dbg animkit modes', 'tools/anim_modes.py', 'config/anim-modes.json'):
            self.assertIn(item, page)
        self.assertIn('`dbg animkit modes`', (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
