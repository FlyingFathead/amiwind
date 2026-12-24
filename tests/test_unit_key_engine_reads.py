# SPDX-License-Identifier: GPL-3.0-only
"""A unit key reads the engine files as a stage key does where a header reader names the folder (read only, no build).

BUILD-UNIT-KEYS-BY-INPUT-BYTES-76, BUILD-ENGINE-SOURCE-KEY-BROAD-36: the world flora region unit key (the reach of
tools/prepare_world_flora.py convert_region) reaches tools/engine_limits.py and tools/map_engine_limits.py, because
the flora module computes its reserves from both at import. engine_limits names the engine source folder (SOURCE),
and the unit key counted that folder whole: 634 engine C files, so a one-line edit of any of them re-keyed every
flora region. build_cache.ENTRY_ENGINE_READ counts them as the stage key of the same module does: the files the
readers name and their #include closure, each by its use (tools/engine_facts.py). The key form before it is an older
key form (OLDER_UNIT_KEY_FORMS), so the units stored under it are found and stored again under the new key.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ('tools', 'src'):
    sys.path.insert(0, str(ROOT / folder))
import build_cache  # noqa: E402
import engine_facts  # noqa: E402
import engine_limits  # noqa: E402
import pass_cache  # noqa: E402

FLORA = ROOT / 'tools' / 'prepare_world_flora.py'
ENTRY = 'convert_region'
# an engine file no flora reserve reads: the renderer's main loop
UNREAD = 'engine/aga/src/r_main.c'
# the static entity limit the flora reserves are computed from (engine_limits.DEFINES max_static_entities)
LIMIT_FILE = 'engine/aga/src/client.h'
LIMIT = 'MAX_STATIC_ENTITIES'
# unit keys that name engine files other than through a header reader keep them whole, and so their keys
KEEPS = (('tools/creature_library.py', '_unit'),)
# the engine files the flora key may count whole: the ones its stage key counts whole (named as text by the readers;
# tests/test_stage_key_engine_defines.py WHOLE_ALLOWED reviews the stage list)
WHOLE_ALLOWED = frozenset(('engine/aga/qc/world.qc', 'engine/aga/src/aw_town_table.h', 'engine/aga/src/progdefs.q1',
                           'engine/aga/src/progdefs.q2'))


def index(**options):
    return build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM, **options)


def flora_key(edit=None, text=None, **options):
    """The flora region unit key's code digest; EDIT: an engine file the index sees as changed (its hash);
    TEXT: (path, text) the engine reading sees for that file."""
    found = index(**options)
    if edit is not None:
        found.files[edit] = '0' * 64
    real = engine_facts.read_text
    if text is not None:
        def read(index, path):
            return text[1] if path == text[0] else real(index, path)
        engine_facts.read_text = read
    try:
        value, _, uncertain = found.entry_digest(FLORA, ENTRY, pass_cache.PASS_KEY_NEUTRAL)
    finally:
        engine_facts.read_text = real
    assert not uncertain
    return value


class UnitKeyEngineReadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = flora_key()

    def test_the_flora_reach_holds_only_what_the_readers_name(self):
        found = index()
        _, data, uncertain, _ = found.entry_units(FLORA, ENTRY)
        self.assertFalse(uncertain)
        self.assertTrue(LIMIT_FILE in data)
        self.assertFalse(UNREAD in data, UNREAD)
        self.assertTrue(found.entry_engine_reach(FLORA, ENTRY))
        # the key: each engine file by its use, as the flora stage key counts it
        selected, uncertain = found.entry_selection(FLORA, ENTRY, pass_cache.PASS_KEY_NEUTRAL)
        self.assertFalse(uncertain)
        engine = {path: value for path, value in selected.items() if path.startswith('engine/')}
        whole = sorted(path for path, value in engine.items() if not str(value).startswith(
            tuple(engine_facts.PREFIXES.values())))
        self.assertTrue(str(engine[LIMIT_FILE]).startswith(engine_facts.PREFIX), engine[LIMIT_FILE])
        self.assertLessEqual(set(whole), WHOLE_ALLOWED, whole)
        stage = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT).selection(FLORA)[0]
        self.assertLessEqual(set(engine), {path for path in stage if path.startswith('engine/')})
        # the earlier form: the whole folder
        _, data, _, _ = index(entry_engine=False).entry_units(FLORA, ENTRY)
        self.assertIn(UNREAD, data)
        self.assertGreater(len([path for path in data if path.startswith('engine/aga/src/')]), 600)

    def test_an_edit_of_an_engine_file_no_reader_reads_keeps_the_key(self):
        self.assertEqual(flora_key(edit=UNREAD), self.key)

    def test_a_changed_limit_moves_the_key(self):
        text = (ROOT / LIMIT_FILE).read_text(encoding='utf-8')
        value = engine_limits.define('client.h', LIMIT)
        match = re.search(r'^[ \t]*#[ \t]*define[ \t]+%s[ \t]+(%d)\b' % (LIMIT, value), text, re.M)
        self.assertIsNotNone(match)
        edited = text[:match.start(1)] + str(value + 1) + text[match.end(1):]
        self.assertNotEqual(edited, text)
        self.assertNotEqual(flora_key(edit=LIMIT_FILE, text=(LIMIT_FILE, edited)), self.key)

    def test_the_earlier_form_is_looked_up(self):
        earlier = flora_key(entry_engine=False)
        self.assertNotEqual(earlier, self.key)
        # the earlier form moved for any engine edit
        self.assertNotEqual(flora_key(edit=UNREAD, entry_engine=False), earlier)
        self.assertIn('entry_engine', build_cache.LATER_UNIT_KEY_RULES)
        # every older form reads the engine folder whole, as its keys did then (pass_cache._source_digest's index),
        # so each keeps its digests
        for form in build_cache.OLDER_UNIT_KEY_FORMS:
            options = dict(form)
            top = options.pop('form', pass_cache.PASS_KEY_FORM)
            with self.subTest(form=form):
                self.assertIs(build_cache.SourceIndex(ROOT, top_format=top, **options).entry_engine, False)
        self.assertTrue(index().entry_engine)
        # the flora key's earlier value (the key before the rule) is one of them: its units are found and stored again
        sources = (str(FLORA), ENTRY)
        self.assertFalse(index().nested_key_stop(FLORA, ENTRY))
        self.assertIn(pass_cache.source_digest(sources, entry_engine=False), pass_cache.previous_digests(sources))
        self.assertIn(pass_cache.source_digest(sources, entry_engine=False),
                      [pass_cache.source_digest(sources, **form) for form in build_cache.OLDER_UNIT_KEY_FORMS])

    def test_other_engine_reaches_keep_their_keys(self):
        # the engine rule alone: the rules made after it as they are now (LATER_UNIT_KEY_RULES)
        later = {rule: getattr(index(), rule) for rule in build_cache.LATER_UNIT_KEY_RULES if rule != 'entry_engine'}
        for path, function in KEEPS:
            with self.subTest(entry=path + ':' + function):
                script = ROOT / path
                self.assertFalse(index().entry_engine_reach(script, function))
                self.assertEqual(index().entry_digest(script, function, pass_cache.PASS_KEY_NEUTRAL),
                                 index(entry_engine=False, **later).entry_digest(script, function,
                                                                                pass_cache.PASS_KEY_NEUTRAL))

    def test_stage_keys_read_the_engine_as_before(self):
        stage = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        earlier = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT, entry_engine=False)
        self.assertEqual(stage.selection(FLORA), earlier.selection(FLORA))


if __name__ == '__main__':
    unittest.main()
