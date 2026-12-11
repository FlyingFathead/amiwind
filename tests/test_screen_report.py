# SPDX-License-Identifier: GPL-3.0-only
"""DBG-SCREEN-REPORT-73: the screen report (dbg screen, schema aw-screen 1; docs/DEBUG_SCREEN_REPORT.md). The reference
reader (tools/screen_report.py) reads the page's three worked examples and the lines the engine's own rules write
(tests/aga_screen_test.c over engine/aga/src/aw_screen_rules.c), and refuses lines that are not of the schema. The
engine's side is wired as the page says: nothing runs in a frame while no report is wanted, the windows give their
targets from their own click tests, and the reply prints with the debug text off. Seconds."""
import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
PAGE = ROOT / 'docs' / 'DEBUG_SCREEN_REPORT.md'
sys.path.insert(0, str(ROOT / 'tools'))
import screen_report as sr  # noqa: E402


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def body(text, start):
    at = text.index(start)
    depth, i = 0, text.index('{', at)
    while True:
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if depth == 0:
            return text[at:i + 1]
        i += 1


def examples():
    """The fenced blocks under the page's worked example headings, in order."""
    page = PAGE.read_text(encoding='utf-8')
    out = []
    for part in re.split(r'\n## ', page)[1:]:
        if part.startswith('Worked example'):
            out.append(re.search(r'```\n(.*?)```', part, re.S).group(1))
    return out


class ReaderTests(unittest.TestCase):
    def test_every_worked_example_is_one_complete_report(self):
        blocks = examples()
        self.assertEqual(len(blocks), 3)
        for n, block in enumerate(blocks):
            for line in block.splitlines():
                self.assertTrue(line.startswith(sr.PREFIX), line)
            reports = sr.parse(block)
            self.assertEqual(len(reports), 1, block[:80])
            r = reports[0]
            self.assertEqual(r.screen['top'], r.windows[0]['name'])
            self.assertEqual(r.windows[-1]['name'], 'game')
            self.assertEqual([w['z'] for w in r.windows], list(range(len(r.windows))))
            for t in r.targets:   # every target is in a window of the report
                self.assertIsNotNone(sr.window(r, t['win']))
                # and shows its label there (the inventory example lists only some of its texts)
                if t['label'] and n != 1:
                    self.assertTrue(sr.shown(r, t['label'], t['win']), t['id'])

    def test_the_examples_answer_a_scripted_click(self):
        dialogue, inventory, box = (sr.parse(b)[0] for b in examples())
        ring = sr.target(dialogue, 'dialogue', 'topic:ring')
        self.assertTrue(ring['hover'] and ring['on'] and ring['rec'] == 'ring')
        p = dialogue.screen['pointer']
        x, y, w, h = ring['rect']
        self.assertTrue(x <= p['x'] < x + w and y <= p['y'] < y + h)   # hover is where the pointer is
        self.assertEqual([t['text'] for t in sr.texts_in(dialogue, 'dialogue', ring['rect'])], ['ring'])
        self.assertEqual(sr.target(dialogue, 'dialogue', 'button:goodbye')['key'], 'Esc')
        self.assertIsNone(sr.target(dialogue, 'dialogue', 'topic:nothing'))
        dagger = sr.target(inventory, 'inventory', 'item:chargen dagger')
        self.assertEqual(dagger['rect'], [128, 54, 184, 16])
        self.assertEqual(sr.centre(dagger['rect']), (220, 62))
        self.assertEqual([t['id'] for t in inventory.targets if t['kind'] == 'tab'],
                         ['tab:' + n for n in ('all', 'weapons', 'armour', 'clothing', 'potions', 'ingredients',
                                               'books', 'misc')])
        self.assertTrue(sr.target(inventory, 'inventory', 'tab:weapons')['sel'])
        self.assertEqual([t['key'] for t in box.targets], ['1', '2', '3'])
        self.assertTrue(sr.shown(box, 'would you like  to rest', 'messagebox'))
        self.assertFalse(sr.shown(box, 'rest', 'game'))
        self.assertEqual(box.screen['input'], 'messagebox')

    def test_a_line_outside_the_schema_is_refused(self):
        good = examples()[2].splitlines()   # 0 screen, 1 and 2 windows, 3 the box's first text
        cases = (
            ('a field missing', 1, good[1].replace(',"title":null', '')),
            ('a field too many', 1, good[1].replace('"title":null', '"title":null,"extra":1')),
            ('a wrong type', 1, good[1].replace('"modal":true', '"modal":1')),
            ('an unknown record', 1, good[1].replace('"r":"window"', '"r":"widget"')),
            ('not JSON', 1, sr.PREFIX + '{"r":"window",'),
            ('a bad why', 0, good[0].replace('"why":"push"', '"why":"later"')),
            ('a bad rectangle', 3, good[3].replace('[92,80,136,9]', '[92,80,136]')),
            ('a bad pointer', 0, good[0].replace('"down":false', '"down":0')),
        )
        self.assertEqual(len(sr.parse(good)), 1)
        for what, at, bad in cases:
            with self.subTest(what):
                self.assertNotEqual(bad, good[at])
                lines = list(good)
                lines[at] = bad
                with self.assertRaises(sr.SchemaError):
                    sr.parse(lines)
                self.assertEqual(sr.parse(lines, strict=False), [])   # the report without its line is incomplete

    def test_an_unfinished_or_miscounted_report_is_dropped(self):
        lines = examples()[2].splitlines()
        self.assertEqual(sr.parse(lines[:-1]), [])
        wrong = lines[:-1] + [lines[-1].replace('"targets":3', '"targets":4')]
        with self.assertRaises(sr.SchemaError):
            sr.parse(wrong)
        self.assertEqual(sr.parse(wrong, strict=False), [])
        # other console lines around a report, and a prefix after a log's own text, are read as the engine writes them
        noisy = ['Pointer at 160 107 (window messagebox, key_dest 0)'] + ['12.5 ' + l for l in lines] + [']']
        self.assertEqual(len(sr.parse(noisy)), 1)

    def test_the_reader_prints_a_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'console.log'
            log.write_text('\n'.join(examples()) + '\n', encoding='latin-1')
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                self.assertEqual(sr.main(['screen_report.py', str(log)]), 0)
                self.assertEqual(sr.main(['screen_report.py', str(log), '--last']), 0)
            self.assertEqual(printed.getvalue().count('report '), 4)
            self.assertIn('target topic:ring', printed.getvalue())


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RulesNativeTests(unittest.TestCase):
    def test_the_rules_write_what_the_reader_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'report.txt'
            native.NativeSourceTests().compile_run('aga_screen_test.c', [SRC / 'aw_screen_rules.c', SRC / 'aw_layout.c'],
                                                   cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'],
                                                   arguments=[str(out)])
            written = out.read_text(encoding='latin-1')
            reports = sr.parse(written)
            runlog = [sr.logged(line) for line in written.splitlines() if line.startswith('screen seq=')]
        self.assertEqual(len(reports), 1)
        r = reports[0]
        self.assertEqual([w['name'] for w in r.windows], ['dialogue', 'notices', 'game'])
        self.assertEqual(r.end['hidden'], 1)
        self.assertTrue(sr.target(r, 'dialogue', 'topic:ring')['hover'])
        self.assertIn('Hello, "outlander" \\ café', [t['text'] for t in r.texts])
        self.assertTrue(sr.shown(r, 'found a ring', 'notices'))
        self.assertEqual([t['kind'] for t in r.texts if t['win'] == 'game'], ['hud', 'name'])
        # the run log's lines (AW_ScreenSummary) of the screens the playthrough's interruption handlers read
        arrest, greeting, box, levelup, notice = runlog
        self.assertEqual((arrest['input'], arrest['texts'], arrest['targets']),
                         ('messagebox', ['You have been in jail for 3 days.', 'OK'], ['button:1']))
        self.assertEqual(arrest['stack'], [('messagebox', 1), ('game', 1)])
        self.assertEqual((greeting['input'], greeting['title'], greeting['targets']),
                         ('dialogue', 'Imperial Guard', ['choice:1', 'choice:2', 'choice:3']))
        self.assertEqual(greeting['texts'][1:], ['Pay the fine of 40 gold', 'Go to jail', 'Resist arrest'])
        self.assertEqual((box['why'], box['texts'][0], box['targets']),
                         ('ask', 'Rest "here" | now?', ['button:1', 'button:2', 'button:3']))
        self.assertEqual([name for name, _ in box['stack']], ['messagebox', 'dialogue', 'game'])
        self.assertEqual((levelup['top'], levelup['input'], levelup['targets']), ('levelup', 'levelup', []))
        self.assertEqual((notice['input'], notice['texts'], notice['targets']),
                         ('game', ['You found a ring', 'Fargoth'], ['item:gold, 5']))
        self.assertFalse(any(line['cut'] for line in runlog))

    def test_the_run_log_line_cut_or_wrong(self):
        whole = ('screen seq=3 why=push gen=2 f=9 top=journal input=journal stack=journal:1,game:4 title="" texts=' +
                 ' / '.join(['"a line of the page"'] * 60) + ' targets=')
        cut = whole[:sr.SUMMARY_MAX - 3] + '...'
        got = sr.logged(cut)
        self.assertTrue(got['cut'] and got['input'] == 'journal' and len(got['texts']) == 34)   # 96 + 34 * 23 < 897
        for bad in ('screen seq=3 why=later gen=2 f=9 top=a input=a stack= title="" texts= targets=',
                    'screen seq=3 why=push gen=2 f=9 top=a input=a stack= title="x | y" texts= targets=',
                    'screen seq=3 why=push gen=2 f=9 top=a input=a stack=a title="" texts= targets=',
                    whole[:200]):
            with self.assertRaises(sr.SchemaError):
                sr.logged(bad)


class WiringTests(unittest.TestCase):
    def test_off_costs_nothing(self):
        host = code('host.c')
        call = 'if (aw_screen_after_frame) aw_screen_after_frame ();'
        self.assertEqual(host.count('aw_screen_after_frame ()'), 1)
        self.assertIn('aw_load_phase = "frame: after the screen";\n    {extern void (*aw_screen_after_frame)(void);' + call,
                      host)
        screen = code('aw_screen.c')
        self.assertIn('void (*aw_screen_after_frame)(void);', screen)          # NULL until a report is wanted
        self.assertEqual(len(re.findall(r'aw_screen_after_frame=after_frame;', screen)), 1)
        self.assertIn('if(!push && !cap)aw_screen_after_frame=NULL;', body(screen, 'static void after_frame(void){'))
        # the drawing's recorder: nothing past the pointer test while nobody records (the game)
        record = body(code('aw_layout.c'), 'void AW_LayoutRecord(int kind,int x,int y,int w,int h,const char *label) {')
        self.assertLess(record.index('if(!AW_LayoutRecording || w<=0 || h<=0)return;'), record.index('AW_LayoutTap'))
        # the small letters' two routines (the HUD's lines, the inventory's) record what they draw, behind the same test
        glyphs = code('aw_console_glyphs.c')
        for routine in ('void AW_SmallString(int x,int y,const char *text) {',
                        'void AW_SmallStringColor(int x,int y,int width,const char *text,int color) {'):
            drawing = body(glyphs, routine)
            self.assertLess(drawing.index('if(AW_LayoutRecording){'), drawing.index('AW_LayoutRecord(AW_LAYOUT_TEXT,'))
        # the run log's hook: NULL until the step executor sets it, called only after a printed report
        self.assertIn('void (*aw_screen_logged)(const char *summary);', screen)
        self.assertNotIn('aw_screen_logged=', screen)
        self.assertIn('if(aw_screen_logged){AW_ScreenSummary(s,c->line,sizeof(c->line));aw_screen_logged(c->line);}',
                      body(screen, 'static void report_now(double start){'))
        # the memory is the frame's: taken by the capture, given back after it
        self.assertIn('AW_TryMalloc(sizeof(capture_t))', screen)
        self.assertIn('if(cap){free(cap);cap=NULL;}', screen)

    def test_the_command_and_its_catalogue_row(self):
        self.assertIn('Cmd_AddCommand("aw_screen",screen_command);', code('aw_screen.c'))
        self.assertIn('{void AW_ScreenInit(void);AW_ScreenInit();}', code('aw_debug.c'))
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = next(r for r in rows if r.startswith('INPUT|screen|aw_screen|'))
        self.assertIn('aw-screen 1', row)
        # status gives the last report's time apart: put together, and its lines printed
        self.assertIn('put together in %ld us, its lines printed in %ld us', code('aw_screen.c'))
        make =(ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_layout.c aw_screen_rules.c aw_screen.c', make)

    def test_the_reply_prints_with_the_debug_text_off_and_never_over_the_picture(self):
        screen = code('aw_screen.c')
        printing = body(screen, 'static void print_report(capture_t *c,double start){')
        self.assertIn('con_notify_quiet=1;con_asked_reply++;', printing)
        self.assertIn('con_asked_reply--;con_notify_quiet=quiet;', printing)
        self.assertIn('extern int con_asked_reply;', screen)
        self.assertIn('int con_asked_reply;', code('console.c'))
        # the world's keys: no new declaration in a header quakedef.h includes (console.h), the report's header outside
        self.assertNotIn('con_asked_reply', (SRC / 'console.h').read_text(encoding='latin-1'))
        self.assertNotIn('aw_screen.h', (SRC / 'quakedef.h').read_text(encoding='latin-1'))

    def test_the_windows_give_the_rectangles_their_clicks_test(self):
        dial = code('aw_dialwin.c')
        part = body(dial, 'void AW_DialScreen(const aw_screen_sink_t *k){')
        # a topic row: rows_command's band and hover_find's test (from list_y()-1, row_h() high, LIST_W wide)
        self.assertIn('r[0]=list_x();r[1]=list_y()-1+i*row_h();r[2]=LIST_W;r[3]=row_h();', part)
        self.assertIn('my>=list_y()-1 && my<list_y()-1+list_rows()*row_h()', dial)
        self.assertIn('r[0]=list_x();r[1]=button_y()-1;r[2]=LIST_W;r[3]=row_h();', part)   # on_goodbye
        self.assertIn('history_lines(2,first<0?0:first);', part)                     # the lines as drawn, not redrawn
        self.assertIn('if(draw==1)nhits=0;', dial)                                   # the report keeps the click's hits
        inv = code('aw_worldui.c')
        part = body(inv, 'void AW_InventoryScreen(const aw_screen_sink_t *k){')
        widths = [int(n) for n in re.search(r'tab_width\[8\]=\{([0-9,]+)\}', part).group(1).split(',')]
        clicks = re.search(r'int width=i==0\?(\d+):i==1\?(\d+):i==2\?(\d+):i==3\?(\d+):i==4\?(\d+):i==5\?(\d+):'
                           r'i==6\?(\d+):(\d+);', inv)
        self.assertEqual(widths, [int(n) for n in clicks.groups()])
        self.assertIn('inv_screen_rect(r,128,INV_LIST_Y+i*INV_ROW_H,right-128,INV_ROW_H);', part)
        self.assertIn('mouse_x<128 || mouse_x>=inventory_list_right()', inv)       # inventory_hover, as the click
        self.assertIn('inv_screen_rect(r,INV_CLOSE_X,INV_CONTROLS_Y,INV_CLOSE_W,8);', part)
        self.assertIn('if(mouse_x>=INV_CLOSE_X && mouse_x<INV_CLOSE_X+INV_CLOSE_W &&', inv)
        box = code('aw_msgbox.c')
        part = body(box, 'void AW_MsgBoxScreen(const aw_screen_sink_t *k) {')
        self.assertIn('box_frame(&plan,NULL);', part)                             # the drawing's and button_at's plan
        self.assertIn('memcpy(r,plan.rect[i],sizeof(r));', part)
        self.assertIn('under=button_at(px,py);', part)
        # dbg pointer moves the box's own pointer while a box is open
        self.assertIn('if(AW_MsgBoxActive())AW_MsgBoxPointer(&x,&y);', dial)


if __name__ == '__main__':
    unittest.main()
