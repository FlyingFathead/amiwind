# SPDX-License-Identifier: GPL-3.0-only
"""TITLE-MENU-STYLE-SETTING-77: the title menu's style is a preset of seven saved flags.

The engine's flags (engine/aga/src/aw_menu.c title_flags and their cvar_t definitions), its presets (title_presets),
the table of docs/KEYMAPS.md "The title menu's style" and the native menu test's table (tests/aga_menu_test.c
documented, which checks that dbg ui titlemenu N sets exactly those values) are held to each other here: the same
flags in the same order, the same values per style, the defaults those of style 3, every flag saved. The console row
and the command it runs are checked as well. The drawing itself is the native test's (test_aga_native_source.py,
test_menu_disabled_options_cancel_and_confirm: check_title_styles).
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MENU = ROOT / 'engine/aga/src/aw_menu.c'
DOC = ROOT / 'docs/KEYMAPS.md'
NATIVE = ROOT / 'tests/aga_menu_test.c'
CATALOGUE = ROOT / 'config/debug-commands.txt'


def engine():
    text = MENU.read_text(encoding='latin-1')
    order = re.search(r'title_flags\[TITLE_FLAGS\]=\{([^}]*)\}', text).group(1)
    names = [n.strip().lstrip('&') for n in order.split(',')]
    cvars = {m.group(1): (m.group(2), m.group(3), m.group(4)) for m in
             re.finditer(r'^cvar_t (\w+)=\{"(\w+)","(-?\d+)",(true|false),', text, re.M)}
    body = re.search(r'title_presets\[3\]\[TITLE_FLAGS\]=\{(.*?)\};', text, re.S).group(1)
    presets = [[int(v) for v in row.split(',')] for row in re.findall(r'\{([-\d,]+)\}', body)]
    return text, names, cvars, presets


def documented():
    text = DOC.read_text(encoding='utf-8')
    section = text.split("### The title menu's style", 1)[1].split('\n## ', 1)[0]
    rows = re.findall(r'^\| `(aw_title_\w+)` \| [^|]+ \| (-?\d+) \| (-?\d+) \| (-?\d+) \|$', section, re.M)
    return [(name, [int(a), int(b), int(c)]) for name, a, b, c in rows]


class TitleMenuStyleTests(unittest.TestCase):
    def test_the_document_lists_every_flag_of_each_style(self):
        _, names, cvars, presets = engine()
        doc = documented()
        self.assertEqual(len(names), 7)
        self.assertEqual([cvars[n][0] for n in names], [name for name, _ in doc])   # the same flags, in order
        for i, (_, values) in enumerate(doc):
            self.assertEqual(values, [presets[s][i] for s in range(3)], doc[i][0])

    def test_the_defaults_are_style_3_and_every_flag_is_saved(self):
        _, names, cvars, presets = engine()
        for i, var in enumerate(names):
            name, default, saved = cvars[var]
            self.assertEqual(name, var)
            self.assertEqual(int(default), presets[2][i], name)
            self.assertEqual(saved, 'true', name)

    def test_the_native_test_checks_the_same_presets(self):
        _, _, _, presets = engine()
        text = NATIVE.read_text(encoding='latin-1')
        body = re.search(r'static const int documented\[3\]\[7\]=\{(.*?)\};', text).group(1)
        self.assertEqual([[int(v) for v in row.split(',')] for row in re.findall(r'\{([-\d,]+)\}', body)], presets)
        self.assertIn('check_title_styles();', text)

    def test_the_console_row_and_the_registrations(self):
        text, names, _, _ = engine()
        rows = [l for l in CATALOGUE.read_text(encoding='utf-8').splitlines() if l.startswith('UI / CONSOLE|ui titlemenu|')]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].split('|')[2], 'aw_title_menu')
        self.assertIn('Cmd_AddCommand("aw_title_menu",title_menu_command);', text)
        for var in names:
            self.assertIn('Cvar_RegisterVariable(&%s);' % var, text)
        # the Prefs row, the last of the page
        self.assertIn('ROW_DIFFICULTY,ROW_STREAM,ROW_TITLE,ROW_ADDITIONAL};', text)


if __name__ == '__main__':
    unittest.main()
