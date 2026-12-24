#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The script browser's catalogue (DBG-SCRIPT-MENU-PLAYTHROUGH-76): tools/macro_library.py catalogue writes
awdbg/menu.idx, every library entry that runs alone by its title and the whole main quest in one session, and the
image step (tools/build_aga.py stage_script_catalogue) ships it with every library file those entries run, so a copy
of the game runs them by name with no host."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / 'tools'), str(ROOT / 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import macro_library as ml   # noqa: E402
import main_chain            # noqa: E402

LIB = ml.Library(ROOT)


def rows(text, kind):
    return [line.split('|')[1:] for line in text.split('\n') if line.startswith(kind + '|')]


class CatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.files = ml.catalogue(LIB)

    def test_the_file_reads_as_the_game_reads_it(self):
        lines = self.text.split('\n')
        self.assertEqual(lines[0], ml.CATALOGUE_MAGIC)
        self.assertEqual(lines[-1], '')
        self.assertLessEqual(len(self.text.encode('ascii')), ml.CATALOGUE_LIMIT)
        for line in lines[1:-1]:
            self.assertLessEqual(len(line), ml.CATALOGUE_ROW, line)
            self.assertIn(line[:2], ('e|', 'c|', 'm|', '# '), line)
        for r in rows(self.text, 'e'):
            self.assertEqual(len(r), 7, r)
            name, title, cat, rung, start, leaves, kind = r
            self.assertTrue(3 <= len(title) <= ml.TITLE_MAX, title)
            self.assertIn(cat, '1234')
            self.assertTrue(rung == '-' or rung.isdigit(), r)
            self.assertRegex(start, r'^(m:\S+|s:\S+|f:\S+|t|p)$')
            self.assertIn(kind, ml.KIND_LETTERS.values())
            self.assertTrue(leaves)

    def test_every_entry_that_runs_alone_is_listed_once_and_nothing_else(self):
        listed = [r[0] for r in rows(self.text, 'e')]
        self.assertEqual(len(listed), len(set(listed)))
        want = sorted(e['name'] for e in LIB.entries.values() if ml.menu_listed(e) and e['header'] and not e['errors'])
        self.assertEqual(sorted(listed), want)
        self.assertGreater(len(listed), 150)
        for name in listed:
            e = LIB.entries[name]
            self.assertFalse(name.split('/')[-1].startswith('seg_'), name)
            self.assertFalse(e['header'].get('args'), name)
            self.assertEqual(e['format'], 'awdbg')
        self.assertNotIn('mechanics/saves/console_quicksave', listed)     # menu: no
        titles = [r[1].lower() for r in rows(self.text, 'e')]
        self.assertEqual(len(titles), len(set(titles)))

    def test_the_main_quest_comes_first_by_rung(self):
        e = rows(self.text, 'e')
        self.assertEqual(e[0][:2], ['quests/main/opening_restart_to_seyda', 'New game to Seyda Neen'])
        self.assertEqual(e[0][3], '0')
        cats = [int(r[2]) for r in e]
        self.assertEqual(cats, sorted(cats))
        main = [int(r[3]) for r in e if r[2] == '1' and r[3] != '-']
        self.assertEqual(main, sorted(main))

    def test_the_whole_main_quest_in_one_session(self):
        data = main_chain.load(ROOT)
        m = rows(self.text, 'm')
        self.assertEqual(m, [[ml.WHOLE_MAIN_QUEST, '0', str(data['rungs'][-1]['rung'])]])
        c = rows(self.text, 'c')
        self.assertEqual([int(r[0]) for r in c if r[2] != 'b'], [r['rung'] for r in data['rungs']])
        names = {r[0] for r in rows(self.text, 'e')}
        for rung, name, role in c:
            self.assertIn(name, names)
            self.assertIn(role, 'rvb')
        by = {int(r[0]): (r[1], r[2]) for r in c if r[2] != 'b'}
        self.assertEqual(by[0], ('quests/main/opening_restart_to_seyda', 'r'))
        # rung 5's entry takes a teleport; its walked variant starts from the same save and is played instead
        self.assertEqual(LIB.entries['quests/main/from_sharn_errand_to_llevule_skull']['header']['kind'],
                         'teleport-assisted')
        self.assertEqual(by[5], ('quests/main/tomb_walk_to_llevule_skull', 'v'))
        for rung, (name, role) in by.items():
            if role == 'v':
                self.assertIn(LIB.entries[name]['header']['kind'], ml.PLAYED_KINDS)

    def test_a_bridge_plays_after_its_rung(self):
        data = copy.deepcopy(main_chain.load(ROOT))
        data['rungs'][1]['bridge'] = {'entry': 'quests/main/chain_to_puzzle_box', 'why': 'test'}
        steps = ml.chain_steps(LIB, data)
        at = [i for i, s in enumerate(steps) if s[2] == 'b']
        self.assertEqual(len(at), 1)
        self.assertEqual(steps[at[0] - 1][:2], (1, 'quests/main/opening_seyda_to_caius'))
        self.assertEqual(steps[at[0]], (1, 'quests/main/chain_to_puzzle_box', 'b'))
        self.assertEqual(steps[at[0] + 1][0], 2)

    def test_the_honest_lane_from_a_new_game_to_the_end(self):
        # rung 1's own entry ends at Caius's orders (its save caius_orders); its bridge plays on from there to the
        # puzzle box rung 2 starts from, where the opening chain that keeps the save takes a debug shortcut
        c = rows(self.text, 'c')
        self.assertIn(['1', 'quests/main/opening_seyda_to_caius', 'r'], c)
        self.assertEqual(c[c.index(['1', 'quests/main/opening_seyda_to_caius', 'r']) + 1],
                         ['1', 'quests/main/from_caius_orders_to_puzzle_box', 'b'])
        keeper = LIB.entries['quests/main/chain_to_puzzle_box']['header']['kind']
        self.assertNotIn(keeper, ml.PLAYED_KINDS)
        bridge = LIB.entries['quests/main/from_caius_orders_to_puzzle_box']['header']
        self.assertEqual((bridge['start']['kind'], bridge['start']['save'], bridge['start']['from']),
                         ('save', 'caius_orders', 'quests/main/opening_seyda_to_caius'))
        self.assertIn('caius_orders', LIB.entries['quests/main/opening_seyda_to_caius']['header']['saves'])
        self.assertIn('puzzle_box', bridge['saves'])
        # every script the whole main quest plays is played, none takes a shortcut: one session, honest
        for rung, name, role in c:
            self.assertIn(LIB.entries[name]['header']['kind'], ml.PLAYED_KINDS, (rung, name, role))

    def test_the_chain_ends_before_a_rung_not_written(self):
        data = copy.deepcopy(main_chain.load(ROOT))
        data['rungs'][3]['entry'] = 'quests/main/not_written_yet'
        self.assertEqual([s[0] for s in ml.chain_steps(LIB, data)], [0, 1, 1, 2])   # rung 1, then its bridge

    def test_every_file_an_entry_runs_ships_as_it_is(self):
        shipped = dict(self.files)
        for r in rows(self.text, 'e'):
            for m in LIB.closure(LIB.entries[r[0]]):
                self.assertIn(m['name'] + '.awdbg', shipped, r[0])
        with tempfile.TemporaryDirectory() as tmp:
            rec = ml.write_catalogue(LIB, Path(tmp) / 'awdbg')
            out = Path(tmp) / 'awdbg'
            self.assertEqual((out / ml.image_name(ml.CATALOGUE)).read_text(encoding='ascii'), self.text)
            for rel, src in self.files:
                self.assertEqual((out / ml.image_name(rel)).read_bytes(), Path(src).read_bytes(), rel)
            self.assertEqual(rec['files'], len(self.files))
            self.assertEqual(rec['rows'], len(rows(self.text, 'e')))
            self.assertLess(rec['bytes'], 8 * 1024 * 1024)

    def test_the_image_step_stages_it(self):
        import build_aga
        with tempfile.TemporaryDirectory() as tmp:
            rec = build_aga.stage_script_catalogue(Path(tmp))
            self.assertTrue((Path(tmp) / 'awdbg' / 'menu.txt').is_file())
            self.assertTrue((Path(tmp) / 'awdbg' / 'quests/main/opening_restart_to_seyda.txt').is_file())
            self.assertEqual(rec['folder'], 'id1/awdbg')
            self.assertGreater(rec['hashed'], 100)
            json.dumps(rec)

    def test_the_image_holds_every_name_and_format(self):
        """IMAGE-SCRIPT-NAMES-OVER-30-76: the v0.0.76-dev3 image step's payload preflight stopped after the whole world
        on these files (797 of a format the palette overlay does not know, names over the filesystem's 30 bytes);
        the same checks run here, in the gate, on the catalogue as staged."""
        import amiga_fs
        import sky_palette_overlay
        with tempfile.TemporaryDirectory() as tmp:
            ml.write_catalogue(LIB, Path(tmp) / 'awdbg')
            amiga_fs.check_payload_names(Path(tmp))
            rels = [p.relative_to(Path(tmp)).as_posix() for p in Path(tmp).rglob('*') if p.is_file()]
            self.assertEqual(sky_palette_overlay.unknown_formats(rels), [])
            self.assertEqual(len(rels), len(self.files) + 1)
            for rel, _ in self.files:
                self.assertTrue((Path(tmp) / 'awdbg' / ml.image_name(rel)).is_file(), rel)

    def test_the_old_staging_fails_those_checks(self):
        """The broken case stays broken: the library's own names and extensions, staged as they are, fail both."""
        import amiga_fs
        import sky_palette_overlay
        long = [rel for rel, _ in self.files if len(rel.rpartition('/')[2]) > ml.IMAGE_NAME_MAX]
        self.assertTrue(long)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'awdbg' / long[0]).parent.mkdir(parents=True)
            (Path(tmp) / 'awdbg' / long[0]).write_bytes(b'echo x\n')
            with self.assertRaisesRegex(ValueError, 'maximum 30 bytes'):
                amiga_fs.check_payload_names(Path(tmp))
        self.assertEqual(sky_palette_overlay.unknown_formats(['awdbg/gym/x.awdbg', 'awdbg/menu.idx']),
                         ['awdbg/gym/x.awdbg', 'awdbg/menu.idx'])

    def test_a_name_without_a_title_reads_as_words(self):
        self.assertEqual(ml.readable_name('quests/main/seg_box_ok'), 'Seg box ok')
        self.assertEqual(ml.readable_name('my-route'), 'My route')


def plain_entry():
    """A listed entry of the tree's library that calls nothing (the broken cases are made from it)."""
    for key in sorted(LIB.entries):
        e = LIB.entries[key]
        if ml.menu_listed(e) and e['header'] and not e['errors'] and e['header'].get('title') \
                and e['header'].get('kind') != 'recorded' and not any(s['kind'] in ('call', 'on') for s in e['steps']):
            return e
    raise AssertionError('no listed entry without calls')


class CatalogueLibraryTests(unittest.TestCase):
    """BUILD-AGA-KEY-UNCERTAIN-SCRIPT-CATALOGUE-76: the image step reads the library as the catalogue does
    (macro_library.CatalogueLibrary) and refuses what it cannot ship (catalogue_problems); the rules that read the
    register and the feature rows stay Library.check's, run by the gate, so a tracker or docs edit never stops it."""

    def library(self, tmp, text):
        """A library folder under TMP holding the plain entry with TEXT as its file."""
        e = plain_entry()
        path = Path(tmp) / 'lib' / (e['name'] + '.awdbg')
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding='utf-8')
        return Path(tmp) / 'lib', e

    def test_it_reads_the_library_as_the_library_does(self):
        cat = ml.CatalogueLibrary(ROOT)
        self.assertEqual(cat.errors, LIB.errors)
        self.assertEqual(cat.recordings, LIB.recordings)
        self.assertEqual(cat.entries, LIB.entries)
        self.assertEqual(cat.titles, LIB.titles)
        self.assertEqual(ml.catalogue(cat), ml.catalogue(LIB))
        self.assertEqual(ml.catalogue_problems(cat), [])
        self.assertEqual(ml.catalogue_problems(LIB), [])

    def test_a_broken_entry_is_refused_as_the_check_refuses_it(self):
        e = plain_entry()
        text = Path(e['abs']).read_text(encoding='utf-8')
        lines = text.split('\n')
        title = next(i for i, line in enumerate(lines) if line.startswith('#% title:'))
        kind = next(i for i, line in enumerate(lines) if line.startswith('#% kind:'))
        cases = {
            'no title': '\n'.join(lines[:title] + lines[title + 1:]),
            'a kind that is none': '\n'.join(lines[:kind] + ['#% kind: no-such-kind'] + lines[kind + 1:]),
            'a call of no macro': text.rstrip('\n') + '\ncall mechanics/tooling/no_such_macro_here\n',
        }
        for why, broken in cases.items():
            with tempfile.TemporaryDirectory() as tmp:
                folder, _ = self.library(tmp, broken)
                refused = ml.catalogue_problems(ml.CatalogueLibrary(ROOT, library=folder, titles=True))
                self.assertTrue(refused, why)
                checked = ml.Library(ROOT, library=folder, titles=True).check()
                for line in refused:
                    self.assertIn(line, checked, why)
        with tempfile.TemporaryDirectory() as tmp:     # the entry as it is ships
            folder, _ = self.library(tmp, text)
            self.assertEqual(ml.catalogue_problems(ml.CatalogueLibrary(ROOT, library=folder, titles=True)), [])

    def tree(self, tmp, text):
        """A tree under TMP with the library's schema and the plain entry as TEXT, and no docs at all."""
        e = plain_entry()
        root = Path(tmp) / 'tree'
        (root / ml.SCHEMA).parent.mkdir(parents=True)
        (root / ml.SCHEMA).write_bytes((ROOT / ml.SCHEMA).read_bytes())
        path = root / ml.LIBRARY / (e['name'] + '.awdbg')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return root, e

    def test_the_image_step_ships_without_the_register_and_refuses_a_broken_entry(self):
        import build_aga
        e = plain_entry()
        text = Path(e['abs']).read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = self.tree(tmp, text)
            self.assertFalse((root / 'docs').exists())
            with patch.object(build_aga, 'ROOT', root):
                rec = build_aga.stage_script_catalogue(Path(tmp) / 'id1')
            self.assertEqual(rec['rows'], 1)
            self.assertTrue((Path(tmp) / 'id1' / 'awdbg' / ml.image_name(e['name'] + '.awdbg')).is_file())
        untitled = '\n'.join(line for line in text.split('\n') if not line.startswith('#% title:'))
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = self.tree(tmp, untitled)
            with patch.object(build_aga, 'ROOT', root):
                with self.assertRaisesRegex(ValueError, 'entries do not check .*a title row'):
                    build_aga.stage_script_catalogue(Path(tmp) / 'id1')


class ImageNameTests(unittest.TestCase):
    """IMAGE-SCRIPT-NAMES-OVER-30-76: the image stores the library's files under names its filesystem and the image
    step's palette overlay hold (macro_library.image_name), and the game finds them under the same rule
    (engine/aga/src/aw_script.c image_name)."""

    NAMES = ['menu.idx', 'gym/kit_give.awdbg', 'quests/main/opening_restart_to_seyda.awdbg',
             'quests/main/opening_restart_to_seyda1.awdbg', 'gym/low_creature_standing_kwama.awdbg',
             'quests/main/from_corprus_cured_to_caius_recalled_divine.awdbg', 'mechanics/tooling/rec_sample.awr',
             'mechanics/tooling/a_recording_name_far_over_the_limit.awr', 'Gym/Low_Creature_Standing_Kwama.AWDBG',
             'top_level_name_well_over_thirty_bytes.awdbg', 'noext']

    def test_the_hash_is_fnv1a_32(self):
        self.assertEqual(ml.fnv1a32(b''), 0x811c9dc5)
        self.assertEqual(ml.fnv1a32(b'a'), 0xe40c292c)
        self.assertEqual(ml.fnv1a32(b'foobar'), 0xbf9cf968)

    def test_the_rule(self):
        self.assertEqual(ml.image_name('menu.idx'), 'menu.txt')
        self.assertEqual(ml.image_name('gym/kit_give.awdbg'), 'gym/kit_give.txt')
        self.assertEqual(ml.image_name('mechanics/tooling/rec_sample.awr'), 'mechanics/tooling/rec_sample.awr')
        name = 'quests/main/from_corprus_cured_to_caius_recalled_divine.awdbg'
        self.assertEqual(ml.image_name(name), 'quests/main/h%08x.txt' % ml.fnv1a32(name.encode('ascii')))
        self.assertEqual(ml.image_name('Gym/Low_Creature_Standing_Kwama.AWDBG').lower(),
                         ml.image_name('gym/low_creature_standing_kwama.awdbg').lower())
        for rel in self.NAMES:
            self.assertLessEqual(len(ml.image_name(rel).rpartition('/')[2]), ml.IMAGE_NAME_MAX, rel)

    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_game_finds_them_by_the_same_rule(self):
        text = (ROOT / 'engine/aga/src/aw_script.c').read_text(encoding='utf-8')
        start = text.index('static int image_name(')
        body = text[start:text.index('\n}\n', start) + 3]
        harness = ('#include <stdio.h>\n#include <string.h>\n#include <strings.h>\n'
                   '#define Q_strcasecmp(a,b) strcasecmp(a,b)\n' + body +
                   'int main(int argc,char **argv){int i;char out[80];\n'
                   '    for(i=1;i<argc;i++)printf("%s\\n",image_name(argv[i],out,sizeof(out))?out:argv[i]);\n'
                   '    return 0;}\n')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'names.c').write_text(harness, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-o', str(Path(tmp) / 'names'),
                                    str(Path(tmp) / 'names.c')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = subprocess.run([str(Path(tmp) / 'names'), *self.NAMES], capture_output=True, text=True, check=True)
        game = ran.stdout.split('\n')[:-1]
        for rel, found in zip(self.NAMES, game):
            stored = ml.image_name(rel)
            if stored.lower() == rel.lower():
                self.assertEqual(found.lower(), rel.lower(), rel)   # the game opens it under its own name
            else:
                self.assertEqual(found, stored, rel)
        self.assertEqual(len(game), len(self.NAMES))


if __name__ == '__main__':
    unittest.main()
