# SPDX-License-Identifier: GPL-3.0-only
"""The tutorial texts' keys (OPENING-TUTORIAL-KEYS-65): the table natively (every row resolves to a bound key, a rebound
key changes the text, a once row shows once), the table's rendering, the engine's wiring, and the key-hint check: no
new player-facing text in the engine names a fixed key letter (tests/key-hint-allowlist.json lists the ones left)."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
ALLOWLIST = ROOT / 'tests' / 'key-hint-allowlist.json'
# a string literal of the engine that names a fixed letter key: "Press E", "M: map", "(Q)", "P/Esc"; and
# (PROMPT-KEYS-BOUND-75) a fixed key before a word filled in ("E: %s") or after its action ("Enter: E", "Read: E")
HINT = re.compile(r'\b[Pp]ress(?:ing)?\s+(?:the\s+)?[A-Z]\b|(?<![A-Za-z0-9])[A-Z]: ?[A-Za-z]|\((?:[A-Z])\)|'
                  r'(?<![A-Za-z])[A-Z]/(?:Esc|Enter)\b|\b[A-Z] to (?:open|close|take|use|read|talk|equip|drop)\b|'
                  r'(?<![A-Za-z0-9%])[A-Z]: ?%s|[a-z]: [A-Z]\Z')
# PROMPT-KEYS-BOUND-75: the player's own screens and prompts, which name every key as it is bound or as the window
# takes it (aw_textdef.c AW_TextUsePrompt, AW_TextKeyLabel, AW_TextKeyName): never in the allowlist
PLAYER_SCREENS = ('aw_inventory.c', 'aw_scene.c', 'aw_corpse.c', 'aw_cstrip.c', 'aw_reader.c', 'aw_opening.c',
                  'aw_hinged_door.c', 'aw_security.c', 'aw_worldui.c', 'aw_statswin.c', 'aw_character.c',
                  'aw_savemenu.c', 'aw_mwhost.c', 'aw_intro.c', 'aw_msgbox.c', 'aw_ui.c', 'aw_menu.c')


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def key_hints():
    """{file: sorted list of the string literals holding a fixed letter key}"""
    found = {}
    for path in sorted(SRC.glob('*.c')):
        text = code(path.name)
        text = re.sub(r'//[^\n]*', '', text)
        for literal in re.findall(r'"((?:[^"\\\n]|\\.)*)"', text):
            if HINT.search(literal):
                found.setdefault(path.name, []).append(literal)
    return {k: sorted(set(v)) for k, v in found.items()}


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class TutorialNativeTests(unittest.TestCase):
    def test_every_row_names_the_bound_key(self):
        native.NativeSourceTests().compile_run('aga_tutorial_test.c', [SRC / 'aw_tutorial_rules.c'], cflags=UBSAN)

    def test_prompt_keys_are_named_as_bound(self):
        # PROMPT-KEYS-BOUND-75: aw_textdef.c's key names, the bound key and the use prompt (tests/aga_textdef_keys_test.c)
        native.NativeSourceTests().compile_run('aga_textdef_keys_test.c', [SRC / 'aw_textdef.c', SRC / 'aw_tutorial_rules.c'],
                                               cflags=UBSAN)


class TutorialTableTests(unittest.TestCase):
    def test_the_table_is_the_json_rendered(self):
        import tutorial_texts
        rows = tutorial_texts.load()
        self.assertEqual((SRC / 'aw_tutorial_table.inc').read_text(encoding='utf-8'), tutorial_texts.render(rows))
        self.assertGreaterEqual(len(rows), 16)
        self.assertEqual(tutorial_texts.text_hash('You now  have a MAP.'), tutorial_texts.text_hash('you now have a map.'))

    def test_no_box_shows_the_same_text_as_another(self):
        # TUTORIAL-BOX-SHOWN-TWICE-65 (v0.0.65-rc4 test on the Pi): the original's second box after the stats and the
        # inventory boxes ("right click to use your new menu") had our first box's text, so the same box came twice;
        # those rows hide their box, and the table refuses two shown rows with one text
        import tutorial_texts
        rows = tutorial_texts.load()
        kinds = {r['hash']: r['kind'] for r in rows}
        self.assertEqual(kinds['0x63f76653'], 'hide')
        self.assertEqual(kinds['0x0640f16d'], 'hide')
        shown = [r['text'] for r in rows if r['kind'] in ('replace', 'once') and not r.get('alternative_of')]
        self.assertEqual(len(shown), len(set(shown)))
        twice = [dict(r) for r in rows[:2]]
        twice[1]['hash'], twice[1]['kind'] = '0x00000001', 'replace'
        twice[1]['text'] = twice[0]['text']
        with self.assertRaises(ValueError):
            tutorial_texts.check_rows(twice)

    def test_no_box_repeats_the_key_lines_of_another(self):
        # TUTORIAL-BOX-SHOWN-TWICE-65 seen again from v0.0.66 to the v0.0.69 release (every opening journey: the magic
        # menu box, then the hint with another sentence and the same two key lines, then the ready-magic box): the
        # magic hint hides too, its point (choose the active magic) is said in the magic menu box, and the table
        # refuses any shown row whose key lines all repeat another shown row's
        import tutorial_texts
        rows = tutorial_texts.load()
        by_hash = {r['hash']: r for r in rows}
        self.assertEqual(by_hash['0x6c83fe81']['kind'], 'hide')
        magic = by_hash['0xbf4fbd1d']['text']
        self.assertIn('Choose your active magic there.', magic)
        self.assertNotIn('aw_magicfx ready', magic)       # the third box names the ready key (^ActionReadyMagic)
        shown = [r for r in rows if r['kind'] in ('replace', 'once')]
        for row in shown:
            for other in shown:
                if other is row or row.get('alternative_of') == other['hash'] or \
                        other.get('alternative_of') == row['hash']:
                    continue
                mine = tutorial_texts.key_lines(row['text'])
                self.assertFalse(mine and mine <= tutorial_texts.key_lines(other['text']), (row['hash'], other['hash']))
        # the pair as it was is refused: another sentence, the same key lines
        pair = [dict(by_hash['0xbf4fbd1d']), dict(by_hash['0x6c83fe81'])]
        pair[0]['text'] = ('You now have a magic menu: your\npowers, spells and magic items.\n\n'
                           'Open it\t({key:aw_magicmenu})\nReady magic\t({key:aw_magicfx ready})\n\n')
        pair[1]['kind'] = 'replace'
        pair[1]['text'] = ('Choose your active magic\nin the magic menu.\n\n'
                           'Open it\t({key:aw_magicmenu})\nReady magic\t({key:aw_magicfx ready})\n\n')
        with self.assertRaisesRegex(ValueError, 'repeats the key lines of row 0x6c83fe81|repeats the key lines of '
                                                'row 0xbf4fbd1d'):
            tutorial_texts.check_rows(pair)
        # a declared other branch of the same if/else may share them (the dagger's two hints)
        self.assertEqual(by_hash['0xdccbb17b']['alternative_of'], '0xc2ddd5ca')
        tutorial_texts.check_rows([by_hash['0xc2ddd5ca'], by_hash['0xdccbb17b']])

    def test_every_box_goes_through_the_table_and_the_bound_keys(self):
        box = code('aw_msgbox.c')
        self.assertIn('if(aw_msgbox_tutorial && (row=aw_msgbox_tutorial(raw,keyed,sizeof(keyed)))<0)', box)
        self.assertIn('if(aw_msgbox_tutorial && row>0)raw=keyed;', box)
        textdef = code('aw_textdef.c')
        self.assertIn('return AW_TutorialApply(text, AW_TextBoundKeyForCommand, out, capacity);', textdef)
        self.assertIn('AW_ResetRegister("tutorial texts shown once", reset_tutorial, NULL);', textdef)
        self.assertIn('AW_TextDefineInit();', code('aw_debug.c'))
        self.assertIn('aw_tutorial_rules.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        # the engine's own opening hints: the bound keys (the captain's box, the movement hint)
        self.assertIn('"Press ^ActionActivate to talk to the Captain.', code('aw_opening.c'))
        self.assertIn('"^ActionForward and ^ActionBack move forward and back. "', code('aw_intro.c'))
        # the key column: a tab in a line of the box pipeline
        ui = code('aw_ui.c')
        self.assertIn("if((tab=strchr(line,'\\t'))!=NULL){", ui)
        # the inventory's own keys, bindable and saved (use/equip E and Enter, drop D)
        worldui = code('aw_worldui.c')
        self.assertIn('cvar_t aw_key_inv_use={"aw_key_inv_use","E ENTER",true};', worldui)
        self.assertIn('cvar_t aw_key_inv_drop={"aw_key_inv_drop","D",true};', worldui)
        self.assertIn('if(win_key(aw_key_inv_use.string,key)){', worldui)
        self.assertIn('if(win_key(aw_key_inv_drop.string,key)){', worldui)


class KeyHintCheck(unittest.TestCase):
    """No new hard-coded key letter in a player-facing text: every hit must be in the allowlist; a fixed hint removed
    must leave the allowlist too. PROMPT-KEYS-BOUND-75: the allowlist holds only the debug tools' own fixed hotkeys,
    each file with its reason; every prompt and screen of the player names its key as bound (the use key's prompts:
    "E: Take", "E: Talk", "E: Enter") or as the window takes it."""

    def test_no_new_fixed_key_letters(self):
        listed = json.loads(ALLOWLIST.read_text(encoding='utf-8'))
        allowed = listed['files']
        found = key_hints()
        new = {f: [s for s in v if s not in allowed.get(f, [])] for f, v in found.items()}
        new = {f: v for f, v in new.items() if v}
        gone = {f: [s for s in v if s not in found.get(f, [])] for f, v in allowed.items()}
        gone = {f: v for f, v in gone.items() if v}
        self.assertEqual(new, {}, 'a player-facing text names a fixed key: use the bound key (aw_textdef.c '
                                  'AW_TextUsePrompt, AW_TextKeyLabel, AW_TextKeyName, the ^Action defines, '
                                  'config/tutorial-texts.json)')
        self.assertEqual(gone, {}, 'these allowlisted hints are gone: remove them from tests/key-hint-allowlist.json')
        # each file left says why its keys are fixed; none of the player's own screens is left
        self.assertEqual(sorted(listed.get('why', {})), sorted(allowed))
        self.assertTrue(all(listed['why'][f].strip() for f in allowed))
        self.assertEqual([f for f in allowed if f in PLAYER_SCREENS], [])
        self.assertEqual(listed['count'], sum(len(v) for v in allowed.values()))

    def test_t_taunts_only_inside_the_arena_and_waits_in_the_game(self):
        # MULTIPLAYER-ARENA-DUEL-76: T is the taunt key only while an Arena runs; leaving the Arena gives it back, and in
        # the normal game T stays bound to waiting (passing time)
        keymaps = (ROOT / 'config' / 'keymaps.cfg').read_text(encoding='utf-8')
        self.assertRegex(keymaps, r'(?m)^\s*bind\s+"t"\s+aw_wait\s*$')
        arena = (ROOT / 'engine' / 'aga' / 'src' / 'aw_arena.c').read_text(encoding='utf-8')
        key = arena[arena.index('int AW_ArenaKey(int key,int down) {'):]
        key = key[:key.index('\n}\n')]
        gate = key.index('if(phase==PHASE_NONE || key_dest!=key_game)return 0;')
        self.assertLess(gate, key.index("if(key=='t' || key=='T')"))
        end = arena[arena.index('void AW_ArenaEnd(void) {'):]
        self.assertIn('phase=PHASE_NONE;', end[:end.index('\n}\n')])
        gallery = (ROOT / 'engine' / 'aga' / 'src' / 'aw_gallery.c').read_text(encoding='utf-8')
        self.assertIn('if(arena)return AW_ArenaKey(key,down);', gallery)
        self.assertIn('AW_ArenaEnd();arena=0;', gallery)

    def test_the_hint_check_sees_every_form_of_a_fixed_key(self):
        # PROMPT-KEYS-BOUND-75: the forms that slipped through before ("E: %s", "Enter: E", "Read: E", "Take ring: E")
        # are caught; a key's name filled in, or a word with no key, is not
        for literal in ('E: %s', 'E: Take', 'Enter: E', 'Read: E', 'Take ring: E', 'I/Esc close', 'Sort: %s (O)',
                        'Press E to talk'):
            self.assertTrue(HINT.search(literal), literal)
        for literal in ('%s: %s', '%s/Esc close', 'Sort: %s (%s)', 'Enter / %s: yes   Esc / %s: cancel',
                        '  %s: stack  %s: all  %s: put', 'Read your papers, then take them to the captain.',
                        'Use: %s', 'Lock Level: %d'):
            self.assertFalse(HINT.search(literal), literal)


if __name__ == '__main__':
    if sys.argv[1:] == ['--allowlist']:
        hints = key_hints()
        why = json.loads(ALLOWLIST.read_text(encoding='utf-8')).get('why', {})
        print(json.dumps({'format': 'AmiWind key hint allowlist 1', 'count': sum(len(v) for v in hints.values()),
                          'files': hints, 'why': {f: why.get(f, '') for f in hints}}, indent=1))
    else:
        unittest.main()
