# SPDX-License-Identifier: GPL-3.0-only
"""SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: a message box's buttons laid out by one plan (engine/aga/src/aw_msgbox_rules.c
AW_MsgBoxPlan, the original's box as OpenMW 0.51 keeps it: apps/openmw/mwgui/messagebox.cpp, InteractiveMessageBox) and
measured natively (tests/aga_msgbox_fit_test.c) on the game's 320 x 200 screen: no label wider than the inside of its
button, no button off the screen or out of its box, no two buttons on one another, the pointer's hit test on the same
rectangles, never fewer text lines than the fixed layout, no text line left out (UI-TEXT-FIT-ALL-BOXES-73: the box widens,
a label wraps, and only then the console font, a fit reported apart). The fixed layout the game had until then (300 wide, rows of
three, each button at most its third of the row) fails the same measure. With the tester's own Morrowind
(AMIWIND_TEST_MORROWIND = the Data Files folder) every MessageBox with buttons of Morrowind.esm, Tribunal.esm and
Bloodmoon.esm (the scripts and the dialogue results, read by the project's MWScript parser) is measured; with
AW_REAL_FONT (a build's gfx/magicclear14.awf) in the font the game ships. Nothing of the game data is stored."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
# src ahead of tools, as the gate's PYTHONPATH has them: the ESM reader is the package src/mwad (tools/mwad.py is its
# command line and would shadow it)
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
DATA = os.environ.get('AMIWIND_TEST_MORROWIND')
SOURCES = [SRC / 'aw_ui.c', SRC / 'aw_msgbox_rules.c']


def master_boxes(data):
    """Every MessageBox with buttons in the three masters: (master, text, [labels]); and the scripts the parser refused."""
    from mwad.esm import first, records, string, subrecords
    from mwscript import parser as P

    def text(fields, tag):
        # a script's text as the game stores it; a byte cp1252 leaves undefined is kept as a replacement, never a stop
        return string(first(fields, tag), tag, errors='replace')

    class Catch(P.Parser):
        def __init__(self, source, globals_, found):
            super().__init__(source, globals_)
            self.found = found

        def messagebox(self, line):
            node = super().messagebox(line)
            extra = node[2][4]
            if extra['buttons']:
                self.found.append((extra['format'], list(extra['buttons'])))
            return node

    boxes, refused = [], 0
    for master in ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm'):
        path = Path(data) / master
        if not path.is_file():
            continue
        globals_, sources = {}, []
        for tag, _flags, raw in records(path.read_bytes()):
            if tag not in ('GLOB', 'SCPT', 'INFO'):
                continue
            fields = list(subrecords(raw))
            if tag == 'GLOB' and text(fields, 'NAME'):
                globals_[text(fields, 'NAME').casefold()] = 'f'
            elif tag == 'SCPT' and text(fields, 'SCTX'):
                sources.append(('script', text(fields, 'SCTX')))
            elif tag == 'INFO' and text(fields, 'BNAM'):
                sources.append(('result', text(fields, 'BNAM')))
        for kind, source in sources:
            if 'messagebox' not in source.casefold():
                continue
            found = []
            try:
                parser = Catch(source, globals_, found)
                parser.script() if kind == 'script' else parser.block(())
            except Exception:  # noqa: BLE001  a script the parser refuses is counted, never passed silently
                refused += 1
            boxes.extend((master, t, b) for t, b in found)
    return boxes, refused


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class FitTests(unittest.TestCase):
    def test_the_built_in_boxes_fit_and_failed_before(self):
        # the shrine's seven blessings, the soul gem's choice, the Companion Share's question, a 49-character label,
        # nine buttons, Yes and No, a riddle's seven lines with a long answer, a text and a label that fit only in the
        # console font: the plan has no fault, the fixed layout drew at least four labels over their buttons
        native.NativeSourceTests().compile_run('aga_msgbox_fit_test.c', SOURCES, cflags=UBSAN)

    @unittest.skipUnless(DATA, "requires the tester's own Morrowind data")
    def test_every_box_of_the_three_masters_fits(self):
        boxes, refused = master_boxes(DATA)
        self.assertGreater(len(boxes), 100)
        self.assertEqual(refused, 0)
        labels = {b for _m, _t, bs in boxes for b in bs}
        self.assertIn('Soul of Sotha Sil', labels)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'boxes.tsv'
            with out.open('w', encoding='cp1252', errors='replace', newline='\n') as f:
                for _m, t, bs in boxes:
                    f.write('\t'.join(x.replace('\t', ' ').replace('\r', ' ').replace('\n', ' ') for x in [t, *bs]) + '\n')
            native.NativeSourceTests().compile_run('aga_msgbox_fit_test.c', SOURCES, cflags=UBSAN,
                                                   arguments=(str(out),))


class WiringTests(unittest.TestCase):
    def test_every_box_with_buttons_uses_the_plan(self):
        for name, plan, hit in (
                ('aw_msgbox.c', 'AW_MsgBoxPlan(p,box.count,labels,AW_UIWidth,lh,widest,n,vid.width,vid.height);',
                 'return AW_MsgBoxPlanButtonAt(&plan,px,py);'),
                ('aw_cstrip.c', 'AW_MsgBoxPlan(p,strip->ask->count,labels,AW_UIWidth,lh,widest,n,vid.width,vid.height);',
                 'AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y)'),
                ('aw_worldui.c', 'AW_MsgBoxPlan(p,count,labels,mm_measure,10,300-12-16,lines,320,200);',
                 'return AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y);')):
            source = (SRC / name).read_text(encoding='utf-8')
            self.assertIn(plan, source, name)
            self.assertIn(hit, source, name)
        # the capped buttons are gone from the engine (kept only as the fixture's copy of the fixed layout)
        for path in SRC.glob('*.[ch]'):
            self.assertNotIn('AW_MsgBoxButtonRectSized', path.read_text(encoding='utf-8', errors='replace'), path.name)
            self.assertNotIn('AW_MsgBoxButtonAtSized', path.read_text(encoding='utf-8', errors='replace'), path.name)

    def test_one_button_width_rule_with_the_shared_layout(self):
        # the plan sizes its buttons by the shared layout's rule, the one AW_LayoutBox uses (aw_layout.c)
        rules = (SRC / 'aw_msgbox_rules.c').read_text(encoding='utf-8')
        layout = (SRC / 'aw_layout.c').read_text(encoding='utf-8')
        self.assertIn('bw[i]=AW_LayoutButtonWidth(w);', rules)
        self.assertIn('width[i]=AW_LayoutButtonWidth(label_w?label_w[i]:0);', layout)
        self.assertIn('int AW_LayoutButtonWidth(int label){int w=label+2*M.button_pad;return w<M.button_min?M.button_min:w;}',
                      layout)

    def test_labels_are_kept_whole(self):
        # the masters' longest label is 49 characters; the box kept 47 of them before
        header = (SRC / 'aw_msgbox.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_MSGBOX_LABEL 64', header)

    def test_the_two_line_label_is_drawn(self):
        box = (SRC / 'aw_msgbox.c').read_text(encoding='utf-8')
        draw = box[box.index('static void button_draw('):]
        self.assertIn('AW_MsgBoxPlanLabelLine(p,i,label,0,line,sizeof(line))', draw)
        self.assertIn('AW_MsgBoxPlanLabelLine(p,i,label,1,line,sizeof(line))', draw)

    def test_the_console_font_is_the_last_resort_of_both_boxes(self):
        # UI-TEXT-FIT-ALL-BOXES-73 (3): a text whose lines do not all fit in the UI font is planned and drawn in the
        # console font, and a label that fits no button in one or two lines is drawn in it, in the script boxes and in
        # the Companion Share's question alike (the fixture measures the plan; this checks the drawing reads it)
        box = (SRC / 'aw_msgbox.c').read_text(encoding='utf-8')
        strip = (SRC / 'aw_cstrip.c').read_text(encoding='utf-8')
        self.assertIn('if(p->lines<n){int small_widest,small_lines_n=AW_MsgBoxSmallText(box.text,w-12-16,&small_widest);', box)
        self.assertIn('AW_MsgBoxPlanSmallText(p,box.count,labels,AW_UIWidth,lh,small_widest,small_lines_n,vid.width,vid.height);',
                      box)
        self.assertIn('if(p->small[i]){AW_MsgBoxSmallLabelDraw(r,label,colour);return;}', box)
        self.assertIn('if(plan.text_small)AW_MsgBoxSmallTextDraw(f,box.text,', box)
        self.assertIn('if(p->lines<n){int small_widest,small_lines_n=AW_MsgBoxSmallText(strip->ask->text,w-12-16,&small_widest);',
                      strip)
        self.assertIn('if(plan.small[i]){AW_MsgBoxSmallLabelDraw(r,strip->ask->button[i],colour);continue;}', strip)
        self.assertIn('if(plan.text_small)AW_MsgBoxSmallTextDraw(f,strip->ask->text,', strip)
        # the counting and the drawing wrap the text at the same width
        self.assertIn('rest=AW_MsgBoxSmallLine(rest,width,line,sizeof(line));', box)


if __name__ == '__main__':
    unittest.main()
