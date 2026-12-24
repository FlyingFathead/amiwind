# SPDX-License-Identifier: GPL-3.0-only
"""dbg soundlog (DBG-SOUND-PLAY-LOG-74): one console line for every sound the game starts while it is on, so that a
test waits for a sound by its line and a log says which sounds played, from where and how loud.

Natively (tests/aga_soundlog_test.c, aw_soundlog_rules.c alone): the words, the filter, who started a sound and its
line. Here, the engine's half: the sound system's two starts call the hook before anything is mixed and only while it
is set; the hook is NULL at the start (off by default, one pointer test a sound); the line is printed with the debug
text off; the unit is built and shipped; the help row, the generated page, the docs, the cost row and the macro."""
import os
import re
import shutil
import json
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_words_filter_source_and_line(self):
        native.NativeSourceTests().compile_run('aga_soundlog_test.c', [SRC / 'aw_soundlog_rules.c'], cflags=UBSAN)


class Engine(unittest.TestCase):
    def test_both_starts_call_the_hook_only_while_it_is_set(self):
        dma = code('snd_dma.c')
        self.assertIn('void (*S_LogHook)(int entnum,int entchannel,const char *name,const float *origin,float fvol,'
                      'float attenuation,\n                  int fixed);', dma)
        start = function(dma, 'void S_StartSound(int entnum, int entchannel, sfx_t *sfx, vec3_t origin, float fvol, '
                              'float attenuation)\n{')
        hook = 'if (S_LogHook)\n\t\tS_LogHook (entnum, entchannel, sfx->name, origin, fvol, attenuation, 0);'
        self.assertIn(hook, start)
        # every start the game makes, before the mixer judges it (nosound, no channel, not audible, not loaded)
        self.assertLess(start.index('if (!sfx)\n\t\treturn;'), start.index(hook))
        self.assertLess(start.index(hook), start.index('if (nosound.value)'))
        self.assertLess(start.index(hook), start.index('SND_Spatialize(target_chan);'))
        fixed = function(dma, 'void S_StaticSound (sfx_t *sfx, vec3_t origin, float vol, float attenuation)\n{')
        loop = 'S_LogHook (0, 0, sfx->name, origin, vol / 255.0f, attenuation / 64.0f, 1);'
        self.assertIn(loop, fixed)
        self.assertLess(fixed.index('if (!sfx)\n\t\treturn;'), fixed.index(loop))
        self.assertLess(fixed.index(loop), fixed.index('S_LoadSound (sfx);'))
        # the mixer's own reading of the fixed loop's numbers, which the log divides the same way
        self.assertIn('ss->dist_mult = (attenuation/64) / sound_nominal_clip_dist;', fixed)

    def test_off_by_default_and_said_with_the_debug_text_off(self):
        unit = code('aw_soundlog.c')
        init = function(unit, 'void AW_SoundLogInit(void)\n{')
        self.assertIn('Cmd_AddCommand("aw_soundlog",command);', init)
        self.assertIn('S_LogHook=NULL;', init)
        command = function(unit, 'static void command(void){')
        self.assertIn('S_LogHook=logged;', command)
        self.assertIn('else if(verb==AW_SL_OFF)S_LogHook=NULL;', command)
        logged = function(unit, 'static void logged(')
        self.assertIn('if(sl.busy)return;', logged)
        self.assertIn('AW_SoundLogLine(&s,line,sizeof(line));', logged)
        self.assertIn('static void say(const char *text){con_asked_reply++;', unit)
        # read only: it plays, stops and changes nothing
        for call in ('S_StartSound', 'S_StopSound', 'S_LocalSound', 'master_vol'):
            self.assertNotIn(call, unit)
        self.assertIn('{void AW_SoundLogInit(void);AW_SoundLogInit();}', code('aw_debug.c'))
        # the clip distance the reach is worked out from is the mixer's own
        self.assertIn('sound_nominal_clip_dist=1000', code('snd_dma.c').replace(' ', ''))

    def test_built_and_shipped(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_aimpoint_rules.c aw_aimpoint.c aw_soundlog_rules.c aw_soundlog.c', makefile)
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('engine/aga/src/aw_soundlog.c', 'engine/aga/src/aw_soundlog.h', 'engine/aga/src/aw_soundlog_rules.c',
                     'tests/aga_soundlog_test.c', 'tests/test_sound_log.py',
                     'tests/macros/mechanics/tooling/soundlog_sound_event.awdbg'):
            self.assertIn(name, listed)

    def test_help_page_docs_cost_and_macro(self):
        cat = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        rows = [l for l in cat.splitlines() if l.startswith('AUDIO|soundlog|aw_soundlog|')]
        self.assertEqual(len(rows), 1)
        self.assertIn('(off by default, not saved)', rows[0])
        self.assertIn('`dbg soundlog`', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        audio = (ROOT / 'docs' / 'AUDIO.md').read_text(encoding='utf-8')
        self.assertIn('## The sound log (v0.0.76)', audio)
        self.assertIn('`dbg soundlog on [TEXT]`', audio)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg soundlog on [TEXT]`, `dbg soundlog off` |', cost)
        macro = (ROOT / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'soundlog_sound_event.awdbg').read_text(
            encoding='utf-8')
        self.assertIn('dbg soundlog on', macro)
        self.assertIn('waitfor line ", volume "', macro)
        self.assertIn('dbg soundlog off', macro)


if __name__ == '__main__':
    unittest.main()
