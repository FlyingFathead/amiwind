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

    def test_the_container_strip_s_targets_are_its_clicks(self):
        # the real strip (aw_cstrip.c AW_CStripScreen) through the report's rules: its frame, its buttons, side names,
        # arrows and cells; a click at each target's centre does what the target names (the fixture's screen part); the
        # side names' targets follow the names as drawn, a long name's too (its names part, LOOT-WINDOW-LAYOUT-60)
        sources = [SRC / n for n in ('aw_inventory.c', 'aw_cstrip.c', 'aw_cstrip_rules.c', 'aw_state.c', 'aw_ledger.c',
                                     'aw_ledger_drops.c', 'mathlib.c', 'aw_msgbox_rules.c', 'aw_layout.c',
                                     'aw_screen_rules.c')]
        native.NativeSourceTests().compile_run('aga_container_strip_open_test.c', sources, defines=('AGA_SCREEN_PART',),
                                               cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'],
                                               argument_sets=[('screen',), ('names',)])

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

    def test_the_other_windows_give_their_own_targets(self):
        # the list box, the level-up box, the book reader and the container strip give their part of the report
        # (before: their names only, no target, and the list box's and the strip's lines missing)
        screen = code('aw_screen.c')
        part = body(screen, 'static void windows(capture_t *c){')
        for call in ('AW_LevelupScreen(&k,px,py);', 'AW_ListBoxScreen(&k,px,py);', 'AW_ReaderScreen(&k);',
                     'AW_CStripScreen(&k);'):
            self.assertIn(call, part)
        for old in ('"listbox"', '"book"', '"container"', '"levelup"'):
            self.assertNotIn('AW_ScreenWindow(s,' + old, part)
        mark = body(screen, 'static unsigned long screen_mark(void){')
        for call in ('AW_LevelupScreenMark()', 'AW_ReaderScreenMark()', 'AW_ListBoxScreenMark()', 'AW_CStripScreenMark()'):
            self.assertIn(call, mark)
        # the list box: the rows, the category row, the scroll bar from key()'s own tests
        box = code('aw_listbox.c')
        part = body(box, 'void AW_ListBoxScreen(const aw_screen_sink_t *k,int px,int py){')
        keys = body(box, 'static int key(int k,int mouse_x,int mouse_y){')
        self.assertIn('r[0]=BOX_X+PAD;r[1]=list_y()-1+i*row_h();r[2]=right-r[0];r[3]=row_h();', part)
        self.assertIn('r=AW_ListBoxClick(&box,(mouse_y-(list_y()-1))/row_h());', keys)
        self.assertIn('r[0]=BOX_X+PAD+i*w;r[1]=buttons_y()-2;r[2]=w;r[3]=char_h()+4;', part)
        self.assertIn('mouse_y>=buttons_y()-2', keys)
        self.assertIn('mouse_y<buttons_y()+char_h()+2', keys)
        self.assertIn('r[0]=scroll_x();r[1]=list_y()-1;r[2]=SCROLL_W;r[3]=box.visible*row_h();', part)
        self.assertIn('AW_UIScrollHit(mouse_x,mouse_y,scroll_x(),list_y()-1,box.visible*row_h(),', keys)
        self.assertIn('a[0]=BOX_X+PAD;a[1]=r[1];a[2]=step_left_end()-a[0];a[3]=row_h();', part)
        self.assertIn('mouse_x<step_left_end() || mouse_x>=step_right_start(rows_right())', keys)
        # its lines, drawn letter by letter, recorded whole behind the recorder's pointer (NULL in play)
        self.assertIn('if(!AW_LayoutRecording || n<1)return;',
                      body(box, 'static void record(int x,int y,const char *s,int n){'))
        for routine in ('static void text(int x,int y,const char *s,int right){',
                        'static void row_text(int x,int y,const char *s,int right){',
                        'static void dim_text(int x,int y,const char *s,int right){'):
            self.assertIn('record(x,y,s,n);', body(box, routine))
        # the level-up box: the attributes' rows and OK from box_key()'s tests
        levelup = code('aw_levelup.c')
        part = body(levelup, 'void AW_LevelupScreen(const aw_screen_sink_t *k,int px,int py)')
        keys = body(levelup, 'static int box_key(int key,int mouse_x,int mouse_y)')
        self.assertIn('r[0]=x-12;r[1]=y-2;r[2]=118;r[3]=ROW_H;', part)
        self.assertIn('mouse_x>=x-12 && mouse_x<x+106 && mouse_y>=y-2 && mouse_y<y+ROW_H-2', keys)
        self.assertIn('r[0]=OK_X-4;r[1]=OK_Y-2;r[2]=28;r[3]=10;', part)
        self.assertIn('mouse_x>=OK_X-4 && mouse_x<OK_X+24 && mouse_y>=OK_Y-2 && mouse_y<OK_Y+8', keys)
        self.assertIn('AW_LevelupBoxReady(&s->box)', part)     # OK refused (on false) until every point is placed
        # the reader: its buttons where reader_button_at tests them, its cards where card_under does; its keys' line
        reader = code('aw_reader.c')
        part = body(reader, 'void AW_ReaderScreen(const aw_screen_sink_t *k)')
        self.assertIn('r[0]=reader_buttons[i].x;r[1]=reader_buttons[i].y;r[2]=reader_buttons[i].w;'
                      'r[3]=reader_buttons[i].h;', part)
        self.assertIn('reader_button_shown(k) && mouse_x>=reader_buttons[k].x && '
                      'mouse_x<reader_buttons[k].x+reader_buttons[k].w', reader)
        # BOOK-PICTURE-MARKER-SHOWN-67: a picture's box is its own: a card's CARD_H high, one drawn in the text its size
        self.assertIn('r[0]=cards[i].x;r[1]=cards[i].y;r[2]=cards[i].w;r[3]=cards[i].h;', part)
        self.assertIn('else{c.x=x;c.w=w;c.h=CARD_H;}', reader)
        self.assertIn('mouse_y<cards[k].y+cards[k].h)return k;', reader)
        self.assertIn('mouse_x>=cards[k].x && mouse_x<cards[k].x+cards[k].w && mouse_y>=cards[k].y', reader)
        self.assertIn('if(AW_LayoutRecording && k){keys[k]=0;AW_LayoutRecord(AW_LAYOUT_TEXT,8,190,',
                      body(reader, 'void AW_ReaderDraw(void)'))
        # the strip's lines, drawn letter by letter, recorded whole behind the same pointer
        strip = code('aw_cstrip.c')
        self.assertIn('if(AW_LayoutRecording && n){',
                      body(strip, 'static void ctext(int x,int y,const char *s,int right,int red){'))
        # the strip's cells where click() finds them (AW_CStripCell over the same cells; the native part clicks them)
        self.assertIn('under=AW_CStripCell(l,mouse_x,mouse_y,o.left,o.cells_y,STRIP_CELL,STRIP_CELL);',
                      body(strip, 'void AW_CStripScreen(const aw_screen_sink_t *k){'))
        # the page names them and the cost page holds their row (what off costs, the code's size)
        self.assertIn("## The other windows' targets", PAGE.read_text(encoding='utf-8'))
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn("| The screen report's other windows: the list box, the level-up box, the reader and the "
                      "container strip ", cost)

    def test_the_death_box_is_its_own_window(self):
        # DBG-SCREEN-NO-DEATH-BOX-74: while the death box asked whether to load the most recent save, nothing named it:
        # the report showed the view alone and the state file's screen line read "game" (in play, for the executor)
        view = code('aw_view.c')
        shown = 'int AW_DeathBoxShown(void) {return death.stage==AW_DEATH_ASK && key_dest==key_game;}'
        self.assertIn(shown, view)
        draw = body(view, 'void AW_ViewDraw(void) {')
        self.assertIn('if(!AW_DeathBoxShown())return;', draw)          # the report's test is the drawing's
        self.assertIn('death_box_frame(f);x=f[0];y=f[1];w=f[2];h=f[3];', draw)
        self.assertIn('AW_DeathBoxButtonRect(death.count,i,vid.width,vid.height,r);', draw)
        part = body(view, 'void AW_DeathBoxScreen(const aw_screen_sink_t *k) {')
        self.assertIn('death_box_frame(f);', part)                       # its frame as drawn
        self.assertIn('if(k->window(k->report,"death",NULL,1,f)<0)return;', part)
        self.assertIn('AW_DeathBoxButtonRect(death.count,i,vid.width,vid.height,r);', part)   # the drawn buttons
        self.assertIn('under=death_button_at(px,py);', part)             # hover by the click's own test
        self.assertIn('name=c==AW_DEATH_LOAD?"load":c==AW_DEATH_MENU?"menu":"retry";', part)
        self.assertIn('key=i==0?"Y":c==AW_DEATH_MENU?"N":NULL;', part)     # AW_DeathKey: y the first, n the menu
        self.assertIn('k->target(k->report,"death","button","button",name,r,choice_label(c),NULL,!acted,i==under,'
                      'i==death.selection,key);', part)
        keys = body(view, 'int AW_ViewKey(int key) {')
        self.assertIn("else if(key=='y' || key=='Y')k=4;", keys)
        self.assertIn("else if(key=='n' || key=='N')k=5;", keys)
        rules = code('aw_view_rules.c')
        self.assertIn('else if(key==4)return d->choice[0];', rules)
        self.assertIn('else if(key==5){for(i=0;i<d->count;i++)if(d->choice[i]==AW_DEATH_MENU)return AW_DEATH_MENU;}',
                      rules)
        # the pointer the box's mouse moves (in_amiga.c aw_death_mouse) is the one the report and dbg pointer read
        self.assertIn('*x=death_mouse_x<0?(int)vid.width/2:death_mouse_x;*y=death_mouse_x<0?(int)vid.height/2:'
                      'death_mouse_y;', body(view, 'void AW_DeathBoxPointer(int *x,int *y) {'))
        self.assertIn('if(death_mouse_x<0){death_mouse_x=vid.width/2;death_mouse_y=vid.height/2;}',
                      body(view, 'int AW_ViewDeathMouse(int dx,int dy) {'))
        # the report: under a message box, over the rest; push sees it open, close and take its choice
        screen = code('aw_screen.c')
        part = body(screen, 'static void windows(capture_t *c){')
        self.assertLess(part.index('AW_MsgBoxScreen(&k);'), part.index('AW_DeathBoxScreen(&k);'))
        self.assertLess(part.index('AW_DeathBoxScreen(&k);'), part.index('if(AW_WorldUIActive()){'))
        self.assertIn('MIX(AW_DeathBoxScreenMark());', body(screen, 'static unsigned long screen_mark(void){'))
        # the state file's screen line, which waitfor screen and the executor's in play read
        remote = code('aw_remote.c')
        name = body(remote, 'static const char *screen_name(void)')
        self.assertLess(name.index('if(AW_MsgBoxActive())return "messagebox";'),
                        name.index('if(aw_death_box_up && aw_death_box_up())return "death";'))
        self.assertLess(name.index('return "death";'), name.index('return key_dest==key_game?"game":'))
        self.assertIn('int (*aw_death_box_up)(void);', remote)
        self.assertIn('aw_death_box_up=AW_DeathBoxShown;', view)
        self.assertIn('(!strcmp(screen,"game") || !strcmp(screen,"messagebox"))', code('aw_exec.c'))   # death: not
        # dbg pointer: the death box's own pointer after a message box's (in_amiga.c's order)
        dial = code('aw_dialwin.c')
        self.assertIn('Con_Printf("Pointer at %d %d (window death, key_dest %d)\\n",x,y,(int)key_dest);return;',
                      body(dial, 'static void pointer_report(void){'))
        to = body(dial, 'static void pointer_command(void){')
        self.assertLess(to.index('if(AW_MsgBoxActive())AW_MsgBoxPointer(&x,&y);'),
                        to.index('else if(AW_DeathBoxShown())AW_DeathBoxPointer(&x,&y);'))
        mouse = code('in_amiga.c')
        self.assertIn('if((aw_msgbox_mouse && aw_msgbox_mouse(dx,dy)) || (aw_death_mouse && aw_death_mouse(dx,dy)))',
                      mouse)
        # the page names it, with its targets and keys
        page = PAGE.read_text(encoding='utf-8')
        self.assertIn('`death` (the death box over play, under a message box)', page)
        self.assertIn('| `death` (the death box: ', page)
        self.assertIn('`button:load`, `button:menu`, `button:retry`', page)
        # and the cost page holds its row (what off costs, the code's size)
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn("| The screen report's death box ([The other windows' targets]"
                      "(../DEBUG_SCREEN_REPORT.md#the-other-windows-targets)) |", cost)


if __name__ == '__main__':
    unittest.main()
