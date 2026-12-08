# SPDX-License-Identifier: GPL-3.0-only
"""The world effects checklist (tools/world_effects.py, WORLD-EFFECTS-PARITY-TABLE-72): the page is the data's, the
data's rows are the census's kinds in their order, every kind the builder's emitter reader names has exactly one row,
the state follows from the counts and the sightings only, and take, seen and faults write what they are given and
refuse what the register or the census does not hold."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import world_effects as we  # noqa: E402
import world_parity as wp  # noqa: E402

KEYS = [key for key, _name, _kinds in wp.WORLD_EFFECTS]


def row(placed, drawn, rooms=None, drawn_rooms=None, off=0, routes=None):
    rooms = placed if rooms is None else rooms
    drawn_rooms = (drawn if drawn is not None else None) if drawn_rooms is None else drawn_rooms
    return {'placed': placed, 'rooms': rooms, 'outdoors': placed - rooms, 'drawn': drawn, 'drawn_rooms': drawn_rooms,
            'drawn_outdoors': None if drawn is None else drawn - drawn_rooms, 'off': off,
            'routes': routes if routes is not None else ({wp.EFFECT_ROW: drawn} if drawn else {}), 'not_drawn': []}


def doc_of(rows=None, seen=None, faults=None):
    rows = rows or {}
    base = {k: row(0, None if k in ('flames',) else 0) for k in KEYS}
    base.update(rows)
    return {'census': {'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'switches': {'glow': False, 'effect rows': True},
                       'rows': {k: base[k] for k in KEYS}},
            'seen': seen or {}, 'faults': faults or {}}


def sighting(verdict='drawn', date='2026-12-07', entry='EFFECT-ACTIVATORS-NOT-DRAWN-72'):
    return {'version': 'v0.0.72-dev7', 'date': date, 'verdict': verdict, 'how': 'clip', 'entry': entry,
            'what': 'rises above the pot'}


class TableTests(unittest.TestCase):
    def test_the_page_follows_the_data_and_the_census(self):
        doc = we.load()
        self.assertEqual(we.problems(doc, we.register(), we.PAGE.read_text(encoding='utf-8')), [])
        self.assertEqual(list(doc['census']['rows']), KEYS)
        # a placement counted in a row is a placement of the masters: rooms and outdoors add up, drawn within placed
        for key, r in doc['census']['rows'].items():
            self.assertEqual(r['rooms'] + r['outdoors'], r['placed'], key)
            if r['drawn'] is not None:
                self.assertLessEqual(r['drawn'], r['placed'], key)

    def test_every_kind_the_census_reads_has_one_row(self):
        import particle_emitters as pe
        named = {k for k, _ in pe.TEXTURE_KINDS + pe.KINDS} | {'other'}
        counted = [k for _key, _name, kinds in wp.WORLD_EFFECTS for k in kinds]
        self.assertEqual(sorted(counted), sorted(named))          # each kind of the reader in exactly one row
        self.assertEqual(set(wp.EMITTER_KINDS) | set(wp.FLAME_KINDS), named)
        self.assertEqual(set(wp.EFX_ROW_OF), set(wp.EFX_KINDS))   # every effect row kind has its row
        self.assertLessEqual(set(wp.EFX_ROW_OF.values()) | set(wp.UNCOUNTED), set(KEYS))
        self.assertEqual(len(KEYS), len(set(KEYS)))

    def test_the_state_follows_the_facts(self):
        doc = doc_of({'bubbles': row(10, 4), 'steam': row(6, 6), 'smoke': row(5, 5), 'mist': row(3, 3),
                      'spray': row(3, 0), 'glow': row(2, 0, off=2), 'textures': row(4, 4, routes={'CHIM piece': 4}),
                      'flames': row(7, None)},
                     seen={'smoke': [sighting('drawn', '2026-12-06'), sighting('wrong-look', '2026-12-07')],
                           'mist': [sighting('drawn')]})
        states = {k: we.state(doc, k) for k in KEYS}
        self.assertEqual(states['bubbles'], 'partial')
        self.assertEqual(states['steam'], 'drawn, not checked in play')
        self.assertEqual(states['smoke'], 'drawn, wrong look')          # the newest sighting decides
        self.assertEqual(states['mist'], 'drawn, seen in play')
        self.assertEqual(states['spray'], 'not drawn')
        self.assertEqual(states['glow'], 'off by default')
        self.assertEqual(states['textures'], 'drawn, motion not counted')
        self.assertEqual(states['flames'], 'not counted')
        self.assertEqual(states['ash'], 'none placed')
        self.assertEqual([we.moves(k, doc['census']['rows'][k]) for k in ('bubbles', 'spray', 'flames', 'textures')],
                         [True, False, None, None])
        lines = we.block(doc)
        self.assertIn('| Smoke and chimney smoke | 5 (rooms 5, outdoors 0) | 5 (rooms 5, outdoors 0) | effect row 5 | '
                      'yes | v0.0.72-dev7, 7 December 2026, clip: rises above the pot | drawn, wrong look | - |', lines)
        self.assertTrue(any(line.startswith('| Flames of fires, torches and candles | 7 (rooms 7, outdoors 0) | not '
                                            'counted: ') for line in lines))

    def test_what_is_refused(self):
        doc, ids = we.load(), we.register()
        text = we.PAGE.read_text(encoding='utf-8')
        gone = copy.deepcopy(doc)
        del gone['census']['rows']['ash']                     # a kind the census counts without its row
        self.assertTrue(any('are not the census' in p for p in we.problems(gone, ids)))
        wrong = copy.deepcopy(doc)
        wrong['census']['rows']['bubbles']['drawn'] += 1      # counts that do not add up
        self.assertTrue(any('do not add up' in p for p in we.problems(wrong, ids)))
        unknown = copy.deepcopy(doc)
        unknown['faults']['steam'] = ['NO-SUCH-ENTRY-72']
        unknown['seen']['mist'] = [sighting(entry='NO-SUCH-ENTRY-72')]
        bad = we.problems(unknown, ids)
        self.assertIn('faults steam: NO-SUCH-ENTRY-72 is not in the register', bad)
        self.assertIn('seen mist: the entry NO-SUCH-ENTRY-72 is not in the register', bad)
        stale = text.replace('Counted on the', 'Counted, by hand, on the', 1)
        self.assertEqual(we.problems(doc, ids, stale), ['WORLD_EFFECTS.md is stale: run tools/world_effects.py render'])

    def test_take_seen_and_faults(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            record, data = tmp / 'world-parity.json', tmp / 'world-effects.json'
            data.write_text(json.dumps({'history': {k: [] for k in KEYS}}), encoding='utf-8')
            census = doc_of({'bubbles': row(10, 4)})['census']['rows']
            record.write_text(json.dumps({'run': {'name': '2026_12_07_v0.0.72-dev7_full-v0.0.72-dev7_a7fbc68',
                                                  'glow_on': False, 'efx_on': True},
                                          'world_effects': census}), encoding='utf-8')
            doc = we.take(record, data)
            self.assertEqual((doc['census']['version'], doc['census']['date'], doc['census']['switches']),
                             ('v0.0.72-dev7', '2026-12-07', {'glow': False, 'effect rows': True}))
            self.assertEqual(doc['census']['rows'], census)
            bugs = tmp / 'bugs.json'
            bugs.write_text(json.dumps({'bugs': [{'id': 'EFFECT-ACTIVATORS-NOT-DRAWN-72'}]}), encoding='utf-8')
            we.seen('bubbles', 'v0.0.72-dev7', '2026-12-07', 'drawn', 'clip', 'EFFECT-ACTIVATORS-NOT-DRAWN-72',
                    'bubbles rise in a pool', data, bugs)
            with self.assertRaises(ValueError):
                we.seen('bubbles', 'v0.0.72-dev7', '2026-12-07', 'drawn', 'clip', 'NO-SUCH-ENTRY-72', 'x', data, bugs)
            we.faults('bubbles', ['EFFECT-ACTIVATORS-NOT-DRAWN-72'], data, bugs)
            # taking a newer census keeps the sightings and the entries
            doc = we.take(record, data)
            self.assertEqual(len(doc['seen']['bubbles']), 1)
            self.assertEqual(doc['faults'], {'bubbles': ['EFFECT-ACTIVATORS-NOT-DRAWN-72']})
            self.assertEqual(doc['history'], {k: [] for k in KEYS})
            we.faults('bubbles', [], data, bugs)
            self.assertEqual(we.load(data)['faults'], {})
            # a record without the kinds, or of a run with no version in its name, is refused
            record.write_text(json.dumps({'run': {'name': 'x'}, 'world_effects': census}), encoding='utf-8')
            with self.assertRaises(ValueError):
                we.take(record, data)
            record.write_text(json.dumps({'run': {'name': '2026_12_07_v0.0.72-dev7_x'}}), encoding='utf-8')
            with self.assertRaises(ValueError):
                we.take(record, data)


def method(**changes):
    m = {'method': 'puffs that rise', 'code': ['a.c', 'b.py'], 'needle': 'static void rise(void)', 'since': 'v0.0.54',
         'commit': '4c80f2c4e', 'seen': None}
    m.update(changes)
    return m


def history_seen(**changes):
    s = {'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'verdict': 'drawn', 'moving': 'yes', 'how': 'clip',
         'entry': 'PUFF-FRAMES-PAST-TEXTURE-ALPHA-72', 'what': 'the steam rises above the pot'}
    s.update(changes)
    return s


class HistoryTests(unittest.TestCase):
    """Each kind's history: what already draws or animates it, from which version and commit, and whether it was seen in
    play, so a method is reused before a new one is built."""

    def test_every_kind_has_its_history(self):
        doc = we.load()
        self.assertEqual(sorted(doc['history']), sorted(KEYS))
        self.assertEqual(we.history_problems(doc['history'], we.register()), [])
        by = {(k, m['commit'], m['code'][0]): m for k, ms in doc['history'].items() for m in ms}
        # the methods that were nearly built again: the see-through faces, the texture scroll, the effect rows
        self.assertEqual(by[('textures', '1fc33a098', 'engine/aga/src/d_fence.c')]['since'], 'v0.0.64-dev3')
        self.assertEqual(by[('textures', 'b0bd00e74', 'tools/chim/models.py')]['since'], 'v0.0.47-dev3')
        self.assertEqual(by[('textures', '4701d473b', 'tools/chim/room_effects.py')]['seen']['entry'],
                         'FENCE-LIST-FULL-ROOM-FACES-SOLID-72')
        steam = by[('steam', '4701d473b', 'tools/chim/room_effects.py')]['seen']
        self.assertEqual((steam['entry'], steam['verdict'], steam['moving']),
                         ('PUFF-FRAMES-PAST-TEXTURE-ALPHA-72', 'drawn', 'yes'))
        # every method that draws a kind on the census is in that kind's history (a route without a method is a gap)
        for key, ms in doc['history'].items():
            if doc['census']['rows'][key]['drawn']:
                self.assertTrue(ms, key)

    def test_what_the_history_refuses(self):
        ids = {'PUFF-FRAMES-PAST-TEXTURE-ALPHA-72'}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.c').write_text('static void rise(void)\n{\n}\n', encoding='utf-8')
            (root / 'b.py').write_text('', encoding='utf-8')

            def refused(history):
                return we.history_problems(history, ids, root)

            def kinds(**methods):
                h = {k: [] for k in KEYS}
                h.update(methods)
                return h

            def steam(**changes):
                """The problems of a history whose steam has one method, METHOD with CHANGES."""
                return refused(kinds(steam=[method(**changes)]))

            def sighting_of(**changes):
                return steam(seen=history_seen(**changes))
            self.assertEqual(refused(kinds(steam=[method(), method(seen=history_seen(), note='shared')])), [])
            gone = kinds()
            del gone['ash']
            self.assertEqual(refused(gone), ['history: ash has no list (an empty one when nothing draws or animates '
                                             'it)'])
            self.assertTrue(refused(None))
            # a method whose code no longer holds it, unless it names the version it ended in
            self.assertIn('does not hold', steam(needle='static void fall(void)')[0])
            self.assertEqual(steam(needle='static void fall(void)', until='v0.0.72-dev7'), [])
            self.assertEqual(steam(code=['gone.c'], until='v0.0.72'), [])
            self.assertIn('is not in the tree', steam(code=['a.c', 'gone.py'])[0])
            self.assertIn('a text of its code', steam(needle='')[0])
            self.assertIn('its code, a list of files', steam(code=[])[0])
            for bad in ({'since': 'v54'}, {'commit': 'HEAD'}, {'until': 'later'}):
                self.assertIn('since a version', steam(**bad)[0], bad)
            self.assertIn('a method, by what it does', steam(method=' ')[0])
            self.assertIn('an empty note', steam(note='')[0])
            # a sighting: a register entry, a verdict, how, whether it moved, a version, a date and what was seen
            self.assertIn('is not in the register', sighting_of(entry='NO-SUCH-ENTRY-72')[0])
            for bad in ({'verdict': 'not-drawn'}, {'moving': 'maybe'}, {'how': 'heard'}):
                self.assertIn('seen with a verdict', sighting_of(**bad)[0], bad)
            self.assertIn('a version and a date', sighting_of(date='7.12.')[0])
            self.assertIn('what was seen', sighting_of(what='')[0])
        # a kind the census does not count
        doc = we.load()
        doc['history']['rain'] = []
        self.assertIn('history: rain is no row', we.problems(doc, we.register()))

    def test_the_history_table(self):
        doc = doc_of()
        doc['history'] = {k: [] for k in KEYS}
        doc['history']['steam'] = [method(until='v0.0.72-dev7'),
                                   method(method='see-through puffs', since='v0.0.72', commit='0123456789',
                                          note='the smoke table', seen=history_seen())]
        lines = we.block(doc)
        start = lines.index('| Kind | Method | Code | Since (commit) | Seen in play |')
        table = lines[start:]
        self.assertIn('| Steam | puffs that rise | `a.c`, `b.py` | v0.0.54 (4c80f2c4e), until v0.0.72-dev7 | '
                      'not recorded |', table)
        self.assertIn('|  | see-through puffs (the smoke table) | `a.c`, `b.py` | v0.0.72 (0123456789) | drawn, moving: '
                      'yes; v0.0.72-dev7, 7 December 2026, clip: the steam rises above the pot '
                      '([PUFF-FRAMES-PAST-TEXTURE-ALPHA-72](bugs/PUFF-FRAMES-PAST-TEXTURE-ALPHA-72.md)) |', table)
        self.assertIn('| Ash of fires and torches | none | - | - | - |', table)
        self.assertEqual(len(table), 2 + len(KEYS) + 1)      # the head, the rule, a row a kind, the second steam row


if __name__ == '__main__':
    unittest.main()
