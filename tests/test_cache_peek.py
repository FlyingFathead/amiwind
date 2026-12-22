# SPDX-License-Identifier: GPL-2.0-or-later
"""MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the passes over every actor of the map look at its model without
making it the most recently used, behind one saved switch.

Cache_Check (zone.c) answers whether a block is in memory and moves it to the head of the LRU. The send's animation
pass (aw_animkit.c AW_AnimPickPreSend) called it, and then Mod_Extradata through table_of, for every resident and
fighter on the map each server frame, seen or not; the detail-level pass (aw_npc_lod.c AW_NpcLodFrame) called it on
every resident level model each frame. The models of actors nobody sees stayed ahead of the ones the view draws, so a
model needed for the next view threw out one drawn a moment ago. zone.c Cache_Resident at aw_cache_peek 1 (saved, the
default; dbg cache peek; Options > Video > Model cache) only looks: nothing moves and nothing is loaded; at 0 it is
Cache_Check, as before. tests/aga_cache_peek_test.c runs the real cache: the order, the absent block, the two settings
call for call, and the frames of two views taking turns with twelve unseen actors (at 0 the view reads its own models
again every frame, at 1 once); tests/aga_npc_lod_test.c the detail-level pass's looks at both settings."""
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


class CachePeek(unittest.TestCase):
    def test_real_cache_both_settings_and_the_frames(self):
        native.NativeSourceTests.compile_run(
            self, 'aga_cache_peek_test.c', [],
            cflags=['-Werror=implicit-function-declaration', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all'])

    def test_switch_is_saved_on_by_default_and_registered(self):
        zone = read('zone.c')
        self.assertIn('cvar_t aw_cache_peek = {"aw_cache_peek", "1", true};', zone)
        resident = body(zone, 'void *Cache_Resident (cache_user_t *c)\n{')
        self.assertIn('if (aw_cache_peek.value <= 0)\n\t\treturn Cache_Check (c);', resident)
        self.assertIn('return c->data;', resident)
        for call in ('Cache_UnlinkLRU', 'Cache_MakeLRU', 'Cache_Alloc', 'Mod_'):
            self.assertNotIn(call, resident)
        # declared by its users, never in zone.h (a header a world stage keys)
        self.assertNotIn('Cache_Resident', (SRC / 'zone.h').read_text(encoding='utf-8'))
        # registered by the send's pass, whose init both builds of the animation switches run (AW_AnimKitInit)
        kit = read('aw_animkit.c')
        self.assertIn('Cvar_RegisterVariable(&aw_cache_peek);', body(kit, 'void AW_AnimPickInit(void) {'))
        self.assertEqual(kit.count('AW_AnimPickInit();'), 2)
        self.assertEqual(kit.count('void AW_AnimKitInit(void) {'), 2)

    def test_send_looks_without_promoting_and_never_loads(self):
        kit = read('aw_animkit.c')
        send = body(kit, 'void AW_AnimPickPreSend(void) {')
        self.assertIn('if(!(m=sv.models[mi]) || m->type!=mod_alias || !Cache_Resident(&m->cache))continue;', send)
        self.assertIn('if(!(t=aw_cache_peek.value>0?resident_table(m):table_of(e)) || forced_now(e))continue;', send)
        # an actor whose model is not in memory is skipped before anything could load it: table_of (Mod_Extradata)
        # only at 0, only after the look found the model in memory
        self.assertLess(send.index('!Cache_Resident(&m->cache))continue;'), send.index('table_of(e)'))
        for call in ('Cache_Check(', 'Mod_Extradata(', 'Mod_ForName('):
            self.assertNotIn(call, send)
        peek = body(kit, 'static const aw_skel_table_t *resident_table(const model_t *m) {')
        self.assertIn('h=(const aliashdr_t *)m->cache.data;', peek)
        for call in ('Cache_', 'Mod_', 'table_of('):
            self.assertNotIn(call, peek)
        self.assertIn('void *Cache_Resident(cache_user_t *c);', kit)

    def test_detail_level_pass_looks_without_promoting(self):
        lod = read('aw_npc_lod.c')
        frame = body(lod, 'void AW_NpcLodFrame(void)\n{')
        self.assertIn('(!owned(&rows[r], k) || !Cache_Resident(&rows[r].model[k]->cache))', frame)
        self.assertNotIn('Cache_Check(', frame)
        self.assertIn('void *Cache_Resident(cache_user_t *c);', lod)

    def test_options_row_and_console_entry(self):
        menu = read('aw_menu.c')
        rows = menu[menu.index('static const unsigned char video_rows[]={'):]
        rows = rows[:rows.index('};')]
        self.assertIn('ROW_FAR,ROW_FOG_ROWS,ROW_CACHE_PEEK,ROW_PHOTO', rows)
        self.assertIn('case ROW_CACHE_PEEK:Cvar_SetValue("aw_cache_peek",Cvar_VariableValue("aw_cache_peek")?0:1);break;',
                      menu)
        self.assertIn('case ROW_CACHE_PEEK:strcpy(line,Cvar_VariableValue("aw_cache_peek")?"Model cache: Drawn first":'
                      '"Model cache: Classic");break;', menu)
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        entry = [r for r in rows if r.startswith('VIDEO|cache peek|aw_cache_peek|')]
        self.assertEqual(len(entry), 1)
        self.assertIn('[on/off or 1/0; no argument toggles]', entry[0])
        self.assertIn('saved; default on; Options > Video > Model cache', entry[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg cache peek` | - | [on/off or 1/0; no argument toggles] model cache order', page)


if __name__ == '__main__':
    unittest.main()
