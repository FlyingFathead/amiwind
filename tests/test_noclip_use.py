# SPDX-License-Identifier: GPL-3.0-only
"""DBG-NOCLIP-USE-PROMPT-HIDDEN-75: dbg noclip turns noclip the other way and dbg noclip on / off set it; dbg noclip use
prints the use line's setting in noclip and dbg noclip use on / off sets it (default off, the debug flight's own look).

The rules are tested natively (tests/aga_move_rules_test.c: AW_NoclipWanted, AW_UseLineShown; tests/aga_console_test.c:
the five forms' routes). This test holds the wiring: the noclip command reads its word, the scene's use line asks the
rule with the setting, the setting is registered off and not saved, the catalogue and the console page list both, and
the debug container aim macros turn the line on before their first aim, so their stills show it.

ENDGAME-HEART-SESSION-66: every noclip line of the sessions, macros and look book pages says the state it wants; a bare
toggle is refused by tools/journey_smoke.py (a journey), tools/macro_library.py check (an entry and the file it runs)
and tools/engine_smoke.py (a --script or --macro session), and every aw_view placement of a session meets noclip on
(in the v0.0.75-dev11 run of tests/sessions/endgame_whole.txt a dbg unstuck that found no standing spot left noclip on,
the next bare toggle turned it off, and the aw_view placements after it were refused)."""
import contextlib
import io
import re
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import engine_smoke  # noqa: E402
import journey_smoke  # noqa: E402
import macro_library  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
AIM = re.compile(r'aw_placed container \d+ aim')
# the noclip state through a session: set by noclip on / off; a map change, a new character or a loaded game starts
# walking; a dbg unstuck or recover, or a teleport, leaves it unknown when it was on (unstuck turns it off only when it
# finds a standing spot: engine/aga/src/aw_scene.c AW_Unstuck)
NOCLIP_SET = re.compile(r'(?:cmd\s+)?(?:dbg\s+)?noclip\s+(on|off|true|false|1|0)', re.I)
WALKING = re.compile(r'(?:cmd\s+)?(?:map\s|changelevel\s|dbg\s+aw\s+nerevarine\b|load\s|aw_quickload\s|dbg\s+loadgame\s)',
                     re.I)
UNSURE = re.compile(r'(?:cmd\s+|probe\s+\S+\s+)?(?:dbg\s+unstuck|aw_unstuck|dbg\s+recover|aw_recover|dbg\s+tp\s|aw_tp\s|'
                    r'coc\s)', re.I)
VIEW = re.compile(r'(?:cmd\s+|probe\s+\S+\s+)?aw_view\s+-?\d', re.I)


def scripted_files():
    """Every session, macro and look book page the harness runs."""
    macros = ROOT / 'tests' / 'macros'
    return (sorted((ROOT / 'tests' / 'sessions').glob('*.txt')) + sorted(macros.rglob('*.awdbg')) +
            sorted(macros.rglob('*.session')) + sorted((ROOT / 'tests' / 'lookbook').glob('*.txt')))


def views_without_noclip(text):
    """(line number, state, line) of each aw_view placement met in a noclip state other than on."""
    state, out = 'walk', []
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        m = NOCLIP_SET.fullmatch(line)
        if line.startswith('part ') or WALKING.match(line):
            state = 'walk'
        elif m:
            state = 'on' if m.group(1).lower() in ('on', 'true', '1') else 'off'
        elif journey_smoke.NOCLIP_TOGGLE.fullmatch(line) or (UNSURE.match(line) and state == 'on'):
            state = 'unknown'
        elif VIEW.match(line) and state != 'on':
            out.append((no, state, line))
    return out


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


class NoclipByItsWordTests(unittest.TestCase):
    """ENDGAME-HEART-SESSION-66: a noclip line says the state it wants."""

    def test_no_session_macro_or_page_toggles_noclip(self):
        files = scripted_files()
        self.assertGreater(len(files), 100)
        found = ['%s line %d: %s' % (p.relative_to(ROOT), no, line) for p in files
                 for no, line in journey_smoke.noclip_toggles(p.read_text(encoding='utf-8'))]
        self.assertEqual(found, [])

    def test_every_view_placement_meets_noclip_on(self):
        # aw_view moves the player only in noclip (engine/aga/src/aw_debug.c: "Enable noclip, then aw_view ...")
        self.assertIn('Enable noclip, then aw_view x y z yaw pitch', (SRC / 'aw_debug.c').read_text(encoding='utf-8'))
        views = 0
        for p in scripted_files():
            text = p.read_text(encoding='utf-8')
            views += sum(1 for l in text.splitlines() if VIEW.match(l.strip()))
            with self.subTest(file=str(p.relative_to(ROOT))):
                self.assertEqual(views_without_noclip(text), [])
        self.assertGreater(views, 40)
        # the dev11 run's own case: step 11 placed, dbg unstuck found no standing spot, the bare toggle turned noclip
        # off and the next placement was refused
        old = ('cmd noclip\ncmd aw_view 0 946 -38 90 30\nprobe stand dbg unstuck\ncmd noclip\n'
               'cmd aw_view -3 880 -45 90 5\n')
        self.assertEqual([no for no, _, _ in views_without_noclip(old)], [2, 5])
        new = old.replace('cmd noclip\n', 'cmd noclip on\n')
        self.assertEqual(views_without_noclip(new), [])
        self.assertEqual([s for _, s, _ in views_without_noclip('cmd noclip on\ncmd dbg unstuck\ncmd aw_view 1 2 3 0 0\n')],
                         ['unknown'])

    def test_the_endgame_sessions_set_each_state(self):
        sessions = ROOT / 'tests' / 'sessions'
        for name, on, off in (('endgame_whole.txt', 11, 1), ('endgame_full.txt', 9, 1), ('endgame_heart.txt', 3, 0)):
            lines = [l.strip() for l in (sessions / name).read_text(encoding='utf-8').splitlines()]
            with self.subTest(session=name):
                self.assertEqual(lines.count('cmd noclip on'), on)
                self.assertEqual(lines.count('cmd noclip off'), off)
                self.assertNotIn('cmd noclip', lines)

    def test_the_runners_refuse_a_toggle(self):
        for line in ('cmd noclip', 'cmd dbg noclip', 'cmd tcl', 'cmd tcl on', 'cmd ToggleCollision', 'noclip',
                     'dbg noclip ', 'TCL'):
            with self.subTest(line=line):
                self.assertEqual(journey_smoke.noclip_toggles('# a comment: cmd noclip\n%s\n' % line),
                                 [(2, line.strip())])
        for line in ('cmd noclip on', 'cmd noclip off', 'cmd dbg noclip on', 'noclip off', 'cmd noclip use on',
                     'cmd noclip 1', 'cmd aw_noclip_use 1', 'cmd noclipwobble', '# cmd noclip'):
            with self.subTest(line=line):
                self.assertEqual(journey_smoke.noclip_toggles(line + '\n'), [])
        self.assertIn('say the state wanted, cmd dbg noclip on or cmd dbg noclip off',
                      journey_smoke.noclip_toggle_reason('cmd dbg noclip'))
        self.assertIn('say the state wanted, cmd noclip on or cmd noclip off',
                      journey_smoke.noclip_toggle_reason('cmd tcl on'))
        # a journey
        journey = 'part A\nstep 1 a look\ncmd noclip%s\ncmd aw_view 0 0 0 0 0\nprobe m state map\nexpect m == m\n'
        journey_smoke.parse(journey % ' on')
        with self.assertRaisesRegex(journey_smoke.JourneyError, 'turns noclip the other way'):
            journey_smoke.parse(journey % '')
        # the library's check
        self.assertEqual(macro_library.noclip_toggle_problems('x.awdbg', 'noclip on\nnoclip off\n'), [])
        problems = macro_library.noclip_toggle_problems('x.awdbg', '#% name x\nnoclip\n')
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith('x.awdbg line 2: noclip turns noclip the other way'))
        check = (ROOT / 'tools' / 'macro_library.py').read_text(encoding='utf-8')
        self.assertIn("errors += noclip_toggle_problems(p, Path(e['abs']).read_text(encoding='utf-8'))", check)
        self.assertIn("errors += noclip_toggle_problems(h['file'], pointed)", check)
        # the harness: refused before anything runs
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp, 'AmiWind')
            engine.write_bytes(b'x')
            roms = Path(tmp, 'roms')
            roms.mkdir()
            Path(roms, 'kickstart-3.1-a1200.rom').write_bytes(b'k')
            for body, code in (('cmd noclip\n', 2), ('cmd tcl\n', 2)):
                script = Path(tmp, 'script.txt')
                script.write_text('wait 8\n' + body, encoding='utf-8')
                out = io.StringIO()
                with unittest.mock.patch.object(engine_smoke, 'docker') as docker, contextlib.redirect_stdout(out):
                    got = engine_smoke.main(['--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image',
                                             '--scratch', 'workspaces/s', '--roms', str(roms),
                                             '--out', str(Path(tmp, 'o')), '--script', str(script)])
                with self.subTest(body=body):
                    self.assertEqual(got, code)
                    docker.assert_not_called()
                    self.assertIn('line 2: %s turns noclip the other way' % body.strip(), out.getvalue())


if __name__ == '__main__':
    unittest.main()
