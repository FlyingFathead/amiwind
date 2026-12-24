# SPDX-License-Identifier: GPL-3.0-only
"""Script labels in a unit key (tools/build_cache.py SCRIPT_LABELS; BUILD-UNIT-KEYS-BY-INPUT-BYTES-76).

tools/gallery_cache.py's import-time code names the model converter (CONVERTER_ENTRY, tools/prepare_gallery.py) as
the entry of its previous key form, a label it reads as code and never runs. The reach followed it as a run of that
script, so the converter's main() and 14 more of its units were in the NPC appearance, resident and creature model
unit keys, which import gallery_cache only for small helpers. A unit key of one function's reach now leaves such a
label unfollowed while its module runs no files and the reach came to it from another module: an edit of the
converter's command line keeps those keys, an edit of code the bake runs still moves them, a module that can start a
process still has the script it names followed, the module's own entries (the gallery cache's converter code key) and
stage keys follow the label as before, and the units stored under the earlier form are found."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

GALLERY = '''import hashlib

from prepare_gallery import model_quality

CONVERTER_ENTRY = 'tools/prepare_gallery.py'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def quality(name):
    return model_quality(name)
'''
CONVERTER = '''import sys


def model_quality(name):
    return {'name': name}


def catalogue(names):
    return [model_quality(name) for name in names]


def main(argv=None):
    return catalogue(argv or sys.argv[1:])


if __name__ == '__main__':
    main()
'''
BAKE = '''import gallery_cache


def bake(raw):
    return gallery_cache.digest(raw)


def bake_quality(name):
    return gallery_cache.quality(name)
'''


class Repo:
    """A repository of the rule's shape: a unit worker (bake) that imports gallery_cache for one helper, whose
    import-time code names the converter script as a label."""

    def __init__(self, gallery=GALLERY):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'tools').mkdir()
        self.write('tools/gallery_cache.py', gallery)
        self.write('tools/prepare_gallery.py', CONVERTER)
        self.write('tools/bake.py', BAKE)

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def edit(self, rel, old, new):
        text = (self.root / rel).read_text(encoding='utf-8')
        assert old in text, old
        self.write(rel, text.replace(old, new, 1))

    def index(self, **options):
        return build_cache.SourceIndex(self.root, top_format=pass_cache.PASS_KEY_FORM, **options)

    def key(self, function='bake', **options):
        value, _, uncertain = self.index(**options).entry_digest(self.root / 'tools/bake.py', function)
        assert not uncertain
        return value

    def converter_units(self, function='bake', **options):
        return self.index(**options).entry_units(self.root / 'tools/bake.py', function)[3].get(
            'tools/prepare_gallery.py', set())

    def close(self):
        self.tmp.cleanup()


class ScriptLabelTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.close()

    def test_the_label_is_not_followed_in_a_unit_key(self):
        self.assertNotIn('main', self.repo.converter_units())
        self.assertNotIn('catalogue', self.repo.converter_units())
        # the converter's import-time code is still reached (gallery_cache imports from it), and what the bake calls
        self.assertEqual(self.repo.converter_units(), {'<top>'})
        self.assertIn('model_quality', self.repo.converter_units('bake_quality'))
        self.assertIn('main', self.repo.converter_units(entry_labels=False))

    def test_the_modules_own_entries_follow_the_label(self):
        # the gallery cache's converter code key is an entry of gallery_cache itself: it keeps the converter
        units = self.repo.index().entry_units(self.repo.root / 'tools/gallery_cache.py', 'digest')[3]
        self.assertIn('main', units.get('tools/prepare_gallery.py', set()))

    def test_a_converter_command_line_edit_keeps_the_key(self):
        before = self.repo.key()
        self.repo.edit('tools/prepare_gallery.py', 'return catalogue(argv or sys.argv[1:])',
                       'return catalogue(list(argv or sys.argv[1:]))')
        self.assertEqual(self.repo.key(), before)

    def test_an_edit_the_bake_runs_moves_the_key(self):
        before, quality = self.repo.key(), self.repo.key('bake_quality')
        self.repo.edit('tools/gallery_cache.py', 'return hashlib.sha256(raw).hexdigest()',
                       'return hashlib.sha256(bytes(raw)).hexdigest()')
        self.assertNotEqual(self.repo.key(), before)
        self.repo.edit('tools/prepare_gallery.py', "return {'name': name}", "return {'name': str(name)}")
        self.assertNotEqual(self.repo.key('bake_quality'), quality)

    def test_a_module_that_can_start_a_process_follows_the_script(self):
        repo = Repo(GALLERY.replace('import hashlib\n', 'import hashlib\nimport subprocess\n', 1))
        try:
            self.assertIn('main', repo.converter_units())
        finally:
            repo.close()

    def test_stage_keys_follow_the_label(self):
        stage = build_cache.SourceIndex(self.repo.root, top_format=build_cache.STAGE_TOP_FORMAT)
        selected, uncertain = stage.selection(self.repo.root / 'tools/bake.py')
        self.assertFalse(uncertain)
        before = selected['tools/prepare_gallery.py']
        self.repo.edit('tools/prepare_gallery.py', 'return catalogue(argv or sys.argv[1:])',
                       'return catalogue(list(argv or sys.argv[1:]))')
        stage = build_cache.SourceIndex(self.repo.root, top_format=build_cache.STAGE_TOP_FORMAT)
        self.assertNotEqual(stage.selection(self.repo.root / 'tools/bake.py')[0]['tools/prepare_gallery.py'], before)

    def test_the_earlier_form_is_an_older_key_form(self):
        self.assertNotEqual(self.repo.key(entry_labels=False), self.repo.key())
        self.assertIn('entry_labels', build_cache.LATER_UNIT_KEY_RULES)
        # every older form follows the label, as its keys did then (pass_cache._source_digest's index)
        for form in build_cache.OLDER_UNIT_KEY_FORMS:
            options = dict(form)
            top = options.pop('form', pass_cache.PASS_KEY_FORM)
            with self.subTest(form=form):
                self.assertIs(build_cache.SourceIndex(ROOT, top_format=top, **options).entry_labels, False)
        self.assertTrue(build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM).entry_labels)
        # the v0.0.76-dev3 line's form is the key before the rule, the nested key code left out as now
        self.assertIn({'nested_keys': 'recorded v0.0.76-dev3'}, build_cache.OLDER_UNIT_KEY_FORMS)
        self.assertEqual(build_cache.NESTED_KEY_RECORDED['recorded v0.0.76-dev3'], {})
        self.assertEqual(self.repo.key(nested_keys='recorded v0.0.76-dev3'), self.repo.key(entry_labels=False))


class RepositoryScriptLabelTests(unittest.TestCase):
    def test_the_gallery_label_is_listed_and_runs_no_files(self):
        self.assertIn(('tools/gallery_cache.py', '<top>'), build_cache.SCRIPT_LABELS)
        self.assertTrue(build_cache.runs_no_files((ROOT / 'tools/gallery_cache.py').read_text(encoding='utf-8')))

    def test_the_npc_appearance_key_holds_no_converter_command_line(self):
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        now = set(index.entry_units(ROOT / 'tools/npc_library.py', 'bake_standing')[3].get('tools/prepare_gallery.py', ()))
        self.assertFalse({'main', '<main>', 'convert_model', 'finish_catalogue'} & now, sorted(now))
        earlier = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM, entry_labels=False)
        then = set(earlier.entry_units(ROOT / 'tools/npc_library.py', 'bake_standing')[3].get(
            'tools/prepare_gallery.py', ()))
        self.assertIn('main', then)
        self.assertLess(now, then)

    def test_the_gallery_converter_code_key_keeps_the_converter(self):
        """The code key of every converted model (gallery_cache.CODE_ENTRIES through tools/code_key.py) is an entry
        of the label's own module: unchanged by the rule, so no model is converted again."""
        import code_key
        import gallery_cache
        _, _, uncertain, units = code_key.reach(gallery_cache.CODE_ENTRIES, ROOT)
        self.assertFalse(uncertain)
        self.assertIn('main', units.get('tools/prepare_gallery.py', ()))

    def test_the_residents_are_found_under_their_earlier_key(self):
        """The resident bake runs nested key code (NESTED_KEY_CODE): its earlier key, the label followed, is given by
        the v0.0.76-dev3 line's form, so its stored residents are found and stored again."""
        import reuse_all
        rows = [row for row in reuse_all.unit_cache_openers(ROOT) if row['name'] == 'resident-bake']
        self.assertEqual(len(rows), 1)
        scripts = [(str(ROOT / s[0]), s[1]) if isinstance(s, list) else str(ROOT / s) for s in rows[0]['scripts']]
        earlier = pass_cache.source_digest(*scripts, entry_engine=False)
        self.assertNotEqual(earlier, pass_cache.source_digest(*scripts))
        self.assertEqual(pass_cache.source_digest(*scripts, nested_keys='recorded v0.0.76-dev3'), earlier)
        self.assertIn(earlier, pass_cache.previous_digests(*scripts))


if __name__ == '__main__':
    unittest.main()
