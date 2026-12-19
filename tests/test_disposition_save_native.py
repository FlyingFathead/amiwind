# SPDX-License-Identifier: GPL-3.0-only
"""A character's own disposition kept through a save, a load and a restart from that save (TRANSACTIONS-AS-ORIGINAL-75,
fix a; the maintainer's decision of 18 December 2026: what the game says a character remembers passes a saved game).

The fixture (tests/aga_disposition_save_test.c) runs the engine's own code: the live actor records (aw_actorstate.c over
a table the builder's own writer made, tests/test_actorstate.py build), the world change list and its codec
(aw_ledger.c), and the script host's disposition calls and the save's actor records step cut out of aw_mwhost.c as they
are. A persuasion's kept change (aw_dialwin.c goodbye) and a script's SetDisposition reach the same call
(AW_MwscriptSetSpeakerDisposition); a conversation opens with AW_MwscriptSpeakerDisposition. Each character is kept by
its own reference; the record pool letting its records go (a map change) loses nothing; every value the game can reach
comes back and the save is never refused for one (SAVE-REFUSED-VALUE-RANGE-NIBANI-75).

Rule source: OpenMW 0.53 apps/openmw/mwmechanics/npcstats.cpp (the base disposition is the NPC's own saved state),
apps/openmw/mwdialogue/dialoguemanagerimp.cpp goodbyeSelected, apps/openmw/mwscript/statsextensions.cpp
OpSetDisposition / OpModDisposition. This test passed on the engine it was written against (v0.0.75-dev3 line): it is a
guard that the path stays whole, not the proof of a fix."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'

HEADS = ('static int disposition_key_ok(uint32_t ref){',
         'static void disposition_keep(aw_actor_t *a){',
         'static aw_actor_t *disposition_restore(aw_actor_t *a){',
         'static int disposition_kept(unsigned long reference,int base){',
         'static aw_actor_t *speaker_actor(const char *record,unsigned long reference){',
         'int AW_MwscriptSpeakerDisposition(const char *record,unsigned long reference,int fallback){',
         'void AW_MwscriptSetSpeakerDisposition(const char *record,unsigned long reference,int disposition){',
         'static void *records_alloc(unsigned long bytes){',
         'static int actor_records_export(aw_ledger_t *l){')


def cut(text, head):
    """HEAD's function, from its head to its closing brace, as the engine has it."""
    start = text.index(head)
    depth, at = 0, start + len(head) - 1
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def disposition_slice():
    text = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
    return '\n'.join(cut(text, head) for head in HEADS) + '\n'


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class DispositionSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_actorstate
        from test_aga_native_source import NativeSourceTests
        _, raw, _ = test_actorstate.build()
        with tempfile.TemporaryDirectory(prefix='aw-disposition-save-') as tmp:
            tmp = Path(tmp)
            (tmp / 'a.awm').write_bytes(raw)
            (tmp / 'disposition_slice.c').write_text(disposition_slice(), encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_a_conversation_and_a_script_change_are_kept')
            NativeSourceTests.compile_run(
                case, 'aga_disposition_save_test.c',
                [SRC / 'aw_actorstate.c', SRC / 'aw_ledger.c', SRC / 'aw_ledger_drops.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(tmp)],
                arguments=[str(out), str(tmp / 'a.awm')])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l[len(head) + 1:] for l in self.out if l.startswith(head + ' ')), '(no line %s)' % head)

    def test_a_conversation_and_a_script_change_are_kept(self):
        self.assertIn('done', self.out)
        self.assertEqual(self.line('start'), 'fixed 40 auto 60 other 40')
        # the persuasion's current value while the talk lasts, the kept one after the goodbye; each by its reference
        self.assertEqual(self.line('talk'), 'fixed 55 auto 60 other 40')
        self.assertEqual(self.line('goodbye'), 'fixed 45 auto 75 other 40')
        self.assertEqual(self.line('list'), 'fixed 45 auto 75 other -999')

    def test_the_record_pool_letting_go_loses_nothing(self):
        self.assertEqual(self.line('pool'), 'fixed 45 auto 75 other 40')

    def test_a_restart_from_the_save_brings_them_back(self):
        self.assertEqual(self.line('save1'), '1')
        self.assertEqual(self.line('load1'), '1')
        self.assertEqual(self.line('loaded1'), 'fixed 45 auto 75 other 40')
        # the restart itself starts from the game data until the save is read (no state left from the session)
        self.assertEqual(self.line('fresh'), 'fixed 40 auto 60 other 40')

    def test_a_second_save_of_the_loaded_game(self):
        self.assertEqual((self.line('save2'), self.line('load2')), ('1', '1'))
        self.assertEqual(self.line('loaded2'), 'fixed 35 auto 75 other 40')

    def test_back_at_its_own_value_leaves_no_row(self):
        self.assertEqual((self.line('save3'), self.line('load3')), ('1', '1 rows 1'))
        self.assertEqual(self.line('loaded3'), 'fixed 35 auto 60 other 40')

    def test_every_value_the_game_reaches_is_saved(self):
        # SAVE-REFUSED-VALUE-RANGE-NIBANI-75: no value the game can reach makes the save refuse
        self.assertEqual((self.line('save4'), self.line('load4')), ('1', '1'))
        self.assertEqual(self.line('loaded4'), 'fixed -75 auto 250 other 32767')
        self.assertEqual((self.line('save5'), self.line('load5')), ('1', '1'))
        self.assertEqual(self.line('loaded5'), 'fixed -75 auto 250 other -32768')
        self.assertEqual(self.line('changed'), '1')


if __name__ == '__main__':
    unittest.main()
