# SPDX-License-Identifier: GPL-3.0-only
"""The table of every escort and follow package of the three masters (ESCORT-FOLLOW-QUESTS-IN-PLAY-74;
tools/escort_table.py, config/escort-table.json, its section of docs/FOLLOWERS.md).

The reading runs on a master written here: a dialogue answer's AiFollow with a point outdoors for an actor placed in a
room (its destination the open world, through a door), its journal and the actor's script that reads the end; a
script's AiFollowCell; an actor record's own follow of another actor with the editor's "no point" (the largest float);
a follower of that follower. The kept table is checked for its form and its counts without the masters; with the
player's own masters (AMIWIND_DATA_FILES, or /owned in the build containers) it is rebuilt and must equal the kept one."""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import escort_table as et  # noqa: E402
from test_mwscript import record, sub, scpt, cell_exterior, cell_interior  # noqa: E402

FLT_MAX = 3.4028234663852886e38


def dial(name, kind):
    return record('DIAL', sub('NAME', name), sub('DATA', bytes([kind])))


def info(ident, speaker='', result='', extra=()):
    parts = [sub('INAM', ident), sub('PNAM', ''), sub('NNAM', ''),
             sub('DATA', struct.pack('<iibbbb', 0, 0, 0, 0, 0, 0))]
    if speaker:
        parts.append(sub('ONAM', speaker))
    parts += list(extra)
    if result:
        parts.append(sub('BNAM', result.encode('cp1252')))
    return record('INFO', *parts)


def stage(ident, index, title=None):
    parts = [sub('INAM', ident), sub('PNAM', ''), sub('NNAM', ''),
             sub('DATA', struct.pack('<iibbbb', 0, index, 0, 0, 0, 0))]
    if title:
        parts += [sub('NAME', title.encode('cp1252')), sub('QSTN', b'\x01')]
    else:
        parts.append(sub('NAME', 'stage %d' % index))
    return record('INFO', *parts)


def actor(tag, ident, name, script='', follow=None):
    parts = [sub('NAME', ident), sub('FNAM', name)]
    if script:
        parts.append(sub('SCRI', script))
    if follow:
        target, xyz = follow
        parts.append(sub('AI_F', struct.pack('<3fh', *xyz, 0) + target.encode('cp1252').ljust(32, b'\0') + b'\x01\0'))
    return record(tag, *parts)


ESCORT_SCRIPT = '''Begin escortTestScript
if ( GetCurrentAIPackage == 3 )
    if ( GetAIPackageDone == 1 )
        Journal TEST_Escort 20
    endif
endif
End'''

CELL_SCRIPT = '''Begin cellTestScript
if ( GetJournalIndex TEST_Escort == 20 )
    "escort_test"->AiFollowCell player "Test Room" 0 10 20 30
endif
End'''


class EscortTableReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='aw-escort-table-')
        folder = Path(cls.tmp.name)
        (folder / 'Morrowind.esm').write_bytes(b''.join([
            record('TES3', sub('HEDR', b'\0' * 300)),
            scpt('escortTestScript', ESCORT_SCRIPT), scpt('cellTestScript', CELL_SCRIPT),
            actor('NPC_', 'escort_test', 'Escort Test', script='escortTestScript'),
            actor('CREA', 'guar_test', 'Test Guar', follow=('escort_test', (FLT_MAX, FLT_MAX, FLT_MAX))),
            actor('CREA', 'rat_test', 'Test Rat', follow=('guar_test', (FLT_MAX, FLT_MAX, FLT_MAX))),
            dial('escort me', 0),
            info('1001', speaker='escort_test', result='AiFollow player 0 -4000 0 0\nJournal TEST_Escort 10'),
            dial('TEST_Escort', 4), stage('2001', 0, 'A Test Escort'), stage('2002', 10), stage('2003', 20),
            cell_interior('Test Room', [(1, 'escort_test', (0, 0, 0)), (2, 'escort_test_marker', (100, 100, 0))]),
            cell_exterior(0, 0, [(3, 'guar_test', (800, 0, 0)), (4, 'rat_test', (900, 0, 0))])]))
        cls.m, cls.rows = et.build(folder)
        cls.doc = et.table(cls.m, cls.rows)
        cls.by_id = {r['id']: r for r in cls.rows}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_answers_follow_goes_out_of_its_room(self):
        r = self.by_id['info:1001:1']
        self.assertEqual((r['call'], r['target'], r['xyz'], r['duration']), ('AiFollow', 'player', [-4000.0, 0.0, 0.0], 0.0))
        self.assertEqual(r['actor_from'], "the answer's speaker")
        a, = r['actors']
        self.assertEqual((a['id'], a['name'], a['script']), ('escort_test', 'Escort Test', 'escortTestScript'))
        self.assertEqual(a['placed'][0]['cell'], 'Test Room')
        self.assertFalse(a['destination']['interior'])
        self.assertEqual((r['door'], a['door']), ('yes', 'yes'))
        self.assertEqual((r['quest'], r['quest_title'], r['line']), ('TEST_Escort', 'A Test Escort', 'side'))
        self.assertEqual(r['ends'], ['its point reached outdoors (no cell named)'])
        self.assertIn('getaipackagedone', r['actor_script']['reads'])
        self.assertIn(('TEST_Escort', 20, ['getaipackagedone', 'getcurrentaipackage']),
                      [(j['journal'], j['stage'], j['when']) for j in r['actor_script']['journal_sets']])
        # one entry a journal: named first by the answer (it sets 10), its actor's script sets 20
        answer, = r['journals']
        self.assertEqual((answer['id'], answer['from'], answer['sets']), ('TEST_Escort', 'answer', [10, 20]))

    def test_the_scripts_follow_cell_names_its_room(self):
        r = self.by_id['script:cellTestScript:1']
        self.assertEqual((r['call'], r['cell'], r['xyz']), ('AiFollowCell', 'Test Room', [10.0, 20.0, 30.0]))
        self.assertEqual(r['actor_from'], 'the call names it')
        self.assertEqual(r['actors'][0]['destination']['cell'], 'Test Room')
        self.assertEqual(r['door'], 'no')                     # placed in the room it names
        self.assertEqual(r['source']['when'], {'journals': ['TEST_Escort == 20']})

    def test_a_records_follow_without_a_point_and_a_follower_of_a_follower(self):
        guar = self.by_id['record:guar_test:1']
        self.assertIsNone(guar['xyz'])                       # the largest float: no point
        self.assertEqual(guar['door'], 'route')
        self.assertEqual(guar['target'], 'escort_test')
        self.assertTrue(guar.get('follows_a_follower'))       # escort_test follows the player
        rat = self.by_id['record:rat_test:1']
        self.assertFalse(rat.get('follows_a_follower'))       # guar_test follows no one's follow of the player

    def test_no_text_of_the_game_is_kept(self):
        text = et.text_of(self.doc)
        for words in ('Journal TEST_Escort', 'GetAIPackageDone', 'Begin escortTestScript', 'stage 10'):
            self.assertNotIn(words, text)


class KeptTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(et.OUT.read_text(encoding='utf-8'))

    def test_its_form(self):
        self.assertEqual(sorted(self.doc), ['kinds', 'masters', 'note', 'quests', 'rows'])
        self.assertEqual(self.doc['kinds'], et.ENGINE)       # the engine paths of the tool, written with the rows
        self.assertEqual(sorted(self.doc['masters']), sorted(et.MASTERS))
        ids = [r['id'] for r in self.doc['rows']]
        self.assertEqual(len(ids), len(set(ids)))
        for r in self.doc['rows']:
            with self.subTest(row=r['id']):
                self.assertIn(r['call'], et.ENGINE)
                self.assertIn(r['source']['kind'], ('script', 'info', 'record'))
                self.assertIn(r['master'], et.MASTERS)
                self.assertIn(r['door'], et.DOOR_ORDER)
                self.assertIn(r['line'], et.LINE_ORDER)
                self.assertTrue(r['xyz'] is None or (len(r['xyz']) == 3 and all(abs(v) < et.NOWHERE for v in r['xyz'])))
        rows = set(ids)
        for q in self.doc['quests']:
            self.assertTrue(set(q['rows']) <= rows, q)

    def test_its_counts(self):
        # the counts of the masters' table (Morrowind.esm, Tribunal.esm, Bloodmoon.esm as the game merges them)
        per, lines = et.counts(self.doc)
        self.assertEqual({m: c['rows'] for m, c in per.items()},
                         {'Morrowind.esm': 161, 'Tribunal.esm': 32, 'Bloodmoon.esm': 44})
        self.assertEqual(per['Morrowind.esm']['kinds'], {'AiEscort': 2, 'AiFollow': 136, 'AiFollowCell': 23})
        self.assertEqual(lines, {'main': 6, 'tribunal': 4, 'bloodmoon': 22, 'guilds': 45, 'side': 113})

    def test_the_page_section_is_the_tables(self):
        page = (ROOT / 'docs' / 'FOLLOWERS.md').read_text(encoding='utf-8')
        self.assertEqual(et.page_section(page), et.section_text(self.doc))


def data_folder():
    for d in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if d and Path(d).is_dir() and et.child_ci(Path(d), 'Morrowind.esm', required=False):
            return Path(d)
    return None


@unittest.skipUnless(data_folder(), "the table is read from the player's own masters: none found (AMIWIND_DATA_FILES)")
class MastersTableTests(unittest.TestCase):
    def test_the_kept_table_is_the_masters(self):
        m, rows = et.build(data_folder())
        self.assertEqual(et.text_of(et.table(m, rows)), et.OUT.read_text(encoding='utf-8'),
                         'config/escort-table.json differs from the masters: python3 tools/escort_table.py --write')


if __name__ == '__main__':
    unittest.main()
