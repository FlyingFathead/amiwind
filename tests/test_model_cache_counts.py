# SPDX-License-Identifier: GPL-2.0-or-later
"""MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the counts an in-game comparison of the model cache reads.

Two counters run all the time and are never reset: the alias models read from their files into the cache (model.c
aw_alias_reads, in Mod_LoadModel, the one caller of the streamed and the whole-file loader; model_alias_stream.inc is
left byte for byte as it was, since the world stages key it) and the blocks the cache threw out for room (zone.c
aw_cache_evicted, the same blocks as aw_cache_evictions, which starts again at every map load for heap-audit.log).
dbg rcount shows their change over each second in its "mc" field: at a view held still both stay at 0 when the cache
holds what is drawn. The fixture (tests/aga_model_cache_count_test.c) runs the real loader and the real hunk/LRU
cache on a synthetic model."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = Path(native.SOURCE) / 'src'


def read(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, head):
    part = text[text.index(head):]
    return part[:part.index('\n}\n')]


class ModelCacheCounts(unittest.TestCase):
    def test_reads_and_evictions_are_counted_on_the_real_loaders_and_cache(self):
        native.NativeSourceTests.compile_run(
            self, 'aga_model_cache_count_test.c', [SRC / n for n in native.SKEL_MODEL] + [SRC / 'mathlib.c'],
            cflags=['-Werror=implicit-function-declaration', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-Wl,--wrap=fclose', '-Wl,--wrap=malloc'])

    def test_every_eviction_site_counts_and_a_map_load_resets_only_the_audit_count(self):
        zone = read('zone.c')
        self.assertIn('\nunsigned long aw_cache_evicted;\n', zone)
        self.assertEqual(zone.count('aw_cache_evictions++'), 3)
        self.assertEqual(zone.count('aw_cache_evictions++;aw_cache_evicted++;'), 3)
        begin = body(zone, 'void AW_HeapAuditBegin(void) {')
        self.assertIn('aw_cache_evictions=aw_cache_moves=0;', begin)
        self.assertNotIn('aw_cache_evicted', begin)

    def test_every_model_read_goes_through_the_counting_caller(self):
        model = read('model.c')
        self.assertIn('\nunsigned long aw_alias_reads;\n', model)
        load = body(model, 'model_t *Mod_LoadModel (model_t *mod, qboolean crash)\n{')
        self.assertIn('int resident = mod->cache.data != NULL;', load)
        self.assertIn('if (loaded && !resident && loaded->type == mod_alias && loaded->cache.data)\n'
                      '        aw_alias_reads++;', load)
        read_model = body(model, 'static model_t *Mod_ReadModel (model_t *mod, qboolean crash)\n{')
        for loader in ('streamed=Mod_TryStreamAlias(mod);\n    if(streamed>0)return mod;',
                       'Mod_LoadAliasModel (mod, buf, alias_bytes);'):
            self.assertEqual(model.count(loader), 1)
            self.assertIn(loader, read_model)
        self.assertEqual(model.count('aw_alias_reads++'), 1)
        self.assertNotIn('aw_alias_reads', read('model_alias_stream.inc'))

    def test_rcount_line_shows_both_counts_for_its_second(self):
        rc = read('aw_rcount.c')
        self.assertIn('extern unsigned long aw_alias_reads, aw_cache_evicted;', rc)
        clear = body(rc, 'static void clear(void)\n{')
        self.assertIn('reads_seen = aw_alias_reads;', clear)
        self.assertIn('evicted_seen = aw_cache_evicted;', clear)
        line = body(rc, 'static void format_line(double seconds)\n{')
        self.assertIn(' fn %ld/%ld/%ld/%ld | mc %ld/%ld",', line)
        self.assertIn('us(time_sum[RT_FENCE]),\n        (long)(aw_alias_reads - reads_seen), '
                      '(long)(aw_cache_evicted - evicted_seen));', line)
        # the CHIM fields follow and have an "ev" of their own: the new field's name is not one of theirs
        chim = (SRC / 'chim' / 'chim_world.c').read_text(encoding='utf-8')
        self.assertNotIn(' mc ', chim[chim.index('" | chim '):][:400])

    def test_catalogue_and_benchmark_page_name_the_field(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        rcount = [r for r in rows if r.startswith('DIAGNOSTICS|rcount|aw_rcount|')]
        self.assertEqual(len(rcount), 1)
        self.assertIn('mc = models read from disk / cache evictions in that second', rcount[0])
        page = (ROOT / 'docs' / 'HARDWARE-BENCHMARK.md').read_text(encoding='utf-8')
        self.assertIn('`mc` gives two totals for that second', page)


if __name__ == '__main__':
    unittest.main()
