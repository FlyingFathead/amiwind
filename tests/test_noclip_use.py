# SPDX-License-Identifier: GPL-3.0-only
"""DBG-NOCLIP-USE-PROMPT-HIDDEN-75: dbg noclip turns noclip the other way and dbg noclip on / off set it; dbg noclip use
prints the use line's setting in noclip and dbg noclip use on / off sets it (default off, the debug flight's own look).

The rules are tested natively (tests/aga_move_rules_test.c: AW_NoclipWanted, AW_UseLineShown; tests/aga_console_test.c:
the five forms' routes). This test holds the wiring: the noclip command reads its word, the scene's use line asks the
rule with the setting, the setting is registered off and not saved, the catalogue and the console page list both, and
the debug container aim macros turn the line on before their first aim, so their stills show it."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
AIM = re.compile(r'aw_placed container \d+ aim')


def function(text, head):
    start = text.index(head)
    end = text.index('\n}\n', start)
    return text[start:end]


class NoclipUseTests(unittest.TestCase):
    def test_noclip_command_reads_on_and_off(self):
        body = function((SRC / 'host_cmd.c').read_text(encoding='utf-8'), 'void Host_Noclip_f (void)')
        self.assertIn('AW_NoclipWanted (Cmd_Argc () > 1 ? Cmd_Argv (1) : NULL, sv_player->v.movetype == MOVETYPE_NOCLIP)', body)
        self.assertIn('if (want < 0)', body)
        self.assertIn('Usage: dbg noclip [on/off]', body)

    def test_use_line_in_noclip_follows_the_setting(self):
        text = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t noclip_use={"aw_noclip_use","0"};', text)    # off by default, not saved
        self.assertIn('Cvar_RegisterVariable(&noclip_use);', text)
        body = function(text, 'void AW_SceneDraw(void) {')
        early = body[body.index('if(key_dest!=key_game'):body.index('kind=focus_kind();')]
        compact = re.sub(r'\s+', '', early)
        self.assertIn('!AW_UseLineShown(svs.clients[0].edict->v.movetype==MOVETYPE_WALK,'
                      'svs.clients[0].edict->v.movetype==MOVETYPE_NOCLIP,noclip_use.value!=0)', compact)
        self.assertNotIn('movetype!=MOVETYPE_WALK', compact)

    def test_catalogue_and_page_list_both(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        noclip = [r for r in rows if r.startswith('WORLD / TRAVEL|noclip|')]
        use = [r for r in rows if r.startswith('WORLD / TRAVEL|noclip use|')]
        self.assertEqual(len(noclip), 1)
        self.assertEqual(len(use), 1)
        self.assertTrue(noclip[0].startswith('WORLD / TRAVEL|noclip|noclip|[on/off, true/false or 1/0; no argument toggles]'))
        self.assertTrue(use[0].startswith('WORLD / TRAVEL|noclip use|aw_noclip_use|[on / off; no argument prints it]'))
        self.assertIn('(default off; not saved)', use[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg noclip use` | - | [on / off; no argument prints it]', page)
        self.assertIn('| `dbg noclip` | - | [on/off, true/false or 1/0; no argument toggles]', page)

    def test_container_aim_macros_draw_the_use_line(self):
        files = [p for p in sorted((ROOT / 'tests' / 'sessions').glob('*.txt')) +
                 sorted((ROOT / 'tests' / 'macros').rglob('*.awdbg'))
                 if any(AIM.search(l) for l in p.read_text(encoding='utf-8').splitlines() if not l.lstrip().startswith('#'))]
        self.assertGreaterEqual(len(files), 6)
        for p in files:
            lines = [l for l in p.read_text(encoding='utf-8').splitlines() if not l.lstrip().startswith('#')]
            first_aim = next(i for i, l in enumerate(lines) if AIM.search(l))
            # by its setting: on an image before the switch the noclip command ignores its word and turns noclip
            # the other way, while an unknown setting is only named
            on = [i for i, l in enumerate(lines) if re.fullmatch(r'(cmd )?aw_noclip_use 1', l.strip())]
            with self.subTest(macro=str(p.relative_to(ROOT))):
                self.assertTrue(on and on[0] < first_aim)


if __name__ == '__main__':
    unittest.main()
