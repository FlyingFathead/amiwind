# SPDX-License-Identifier: GPL-3.0-only
"""The recorder's benchmark segments (GAME-RECORDER-61 slice 2; docs/GAME_RECORDER.md "Recordings as benchmarks").

Natively (tests/aga_segment_test.c over engine/aga/src/aw_segment_rules.c alone): the mark key's marks (F3 by default,
the setting aw_recorder_mark_key) begin and end a segment, the stop ends an open one, the limits, the recording file's
block written and read back and the damaged ones refused, a playback's measures per segment and its RECORDER SEGMENT
lines. Here too: the engine's half (aw_recorder.c) takes the mark key only while a recording runs (which key in which
state: tests/aga_macro_test.c keys), never records it, writes the block after the checkpoints only when a segment
was marked (a recording without one is the file it was), reads it back at a playback and prints one line a segment at
its end; the build, release, catalogue, page and cost lists name it."""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
OWN_WARNINGS = ['-Wall', '-Wextra', '-Wformat-security', '-Wno-missing-field-initializers', '-Wunused',
                '-Wno-unused-parameter', '-Wsign-compare', '-Wshadow', '-Wmissing-prototypes', '-Werror']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head):
    at = text.index(head)
    end = text.index('\n}\n', at)
    return text[at:end + 2]


class Rules(unittest.TestCase):
    def test_the_rules_natively(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'check'
            cmd = ['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC),
                   str(ROOT / 'tests' / 'aga_segment_test.c'), str(SRC / 'aw_segment_rules.c'), '-lm', '-o', str(exe)]
            built = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn('aga_segment_test: ok', ran.stdout)

    def test_no_engine_and_no_float_printing_in_the_rules(self):
        rules = uncommented(code('aw_segment_rules.c'))
        self.assertEqual(re.findall(r'#include\s+"([^"]+)"', rules), ['aw_segment_rules.h'])
        # numbers are written by hand, one decimal (the engine's printf family prints no floats)
        self.assertNotRegex(rules, r'%[0-9.]*[fge]')
        self.assertNotRegex(rules, r'\b(malloc|calloc|free|strtod|atof)\s*\(')


class Engine(unittest.TestCase):
    def setUp(self):
        self.rec = uncommented(code('aw_recorder.c'))

    def test_mark_key_only_while_recording_and_never_recorded(self):
        key = function(self.rec, 'int AW_RecorderKey(int key,int down)')
        # the mark is the rules' MARK, which they give only while a recording runs (AW_MACRO_KEYS_RECORDING: REC_START
        # and RECORDING); its repeats and release taken, never kept
        b = 'if(act==AW_MACRO_KEY_MARK){mark();return 1;}'
        self.assertIn(b, key)
        self.assertIn('mode==REC_START || mode==RECORDING?AW_MACRO_KEYS_RECORDING:AW_MACRO_KEYS_ARMED;', key)
        self.assertIn('if(act==AW_MACRO_KEY_TAKE)return 1;', key)
        self.assertIn('{"aw_recorder_mark_key","F3",true}', self.rec)
        # after the off test (normal play: nothing), before the frame's keys are kept
        self.assertLess(key.index('if(!armed && mode==IDLE){keys_taken=0;return 0;}'), key.index(b))
        self.assertLess(key.index(b), key.index('cur.key[cur.keys][0]=(unsigned char)key;'))
        mark = function(self.rec, 'static void mark(void)')
        self.assertIn('if(mode!=RECORDING || !cur_open)', mark)
        self.assertIn('r=AW_SegMark(&seg,(uint32_t)frames);', mark)
        self.assertIn('if(macro.on)', mark)   # a macro's recording keeps none yet: said, nothing marked
        self.assertLess(mark.index('if(macro.on)'), mark.index('AW_SegMark'))
        command = function(self.rec, 'static void command(void)')
        self.assertIn('if(!Q_strcasecmp(a,"mark")){mark();return;}', command)

    def test_the_block_after_the_checkpoints_only_when_marked(self):
        write = function(self.rec, 'static int write_file(')
        self.assertIn('mark_bytes=AW_SegBlockPut(marks,sizeof(marks),&seg);', write)
        self.assertIn('(!mark_bytes || fwrite(marks,1,(size_t)mark_bytes,f)==(size_t)mark_bytes)', write)
        self.assertLess(write.index('fwrite(checks,'), write.index('fwrite(marks,'))
        stop = function(self.rec, 'static int record_end(const char *why,const char *next)')
        # the stop ends an open one before the file is written
        self.assertLess(stop.index('AW_SegClose(&seg,(uint32_t)frames);'), stop.index('write_file(shown,sizeof(shown))'))
        release = function(self.rec, 'static void release(void)')
        self.assertIn('AW_SegClear(&seg);', release)

    def test_a_playback_reads_and_measures_them(self):
        play = function(self.rec, 'static void play_start(const char *what)')
        self.assertIn('body=(unsigned long)HEAD_BYTES+save_in+stream_in+checks_in*CHECK_BYTES;', play)
        self.assertIn('!AW_SegBlockGet(file+body,size-body,frame_count,&seg)', play)
        # play last: the recording saved last since the boot (a script's own, by no number)
        self.assertIn('if(!Q_strcasecmp((char *)what,"last")){', play)
        self.assertIn('snprintf(name,sizeof(name),"%03d.awr",last_saved);', play)
        self.assertIn('if(ok)last_saved=n;', function(self.rec, 'static int write_file('))
        frame = function(self.rec, 'void AW_RecorderFrame(void)')
        measure = 'AW_SegFrame(&seg,(uint32_t)(frames-1),seg_rec,(float)(now-seg_last),diverged>=0);'
        self.assertIn(measure, frame)
        self.assertIn('if(seg.count){', frame)   # nothing measured without a segment
        # the frame played last, measured before this frame's checkpoint and the end
        self.assertLess(frame.index(measure), frame.index('compare(check_next++);'))
        self.assertLess(frame.index(measure), frame.index('if(frames>=frame_count){play_end();return;}'))
        self.assertLess(frame.index('frames++;\n    seg_rec=(float)host_frametime;'), len(frame))
        end = function(self.rec, 'static void play_end(void)')
        self.assertIn('AW_SegLine(&seg,k,line,sizeof(line));', end)
        self.assertLess(end.index('AW_SegLine'), end.index('release();'))

    def test_build_release_catalogue_page_and_cost(self):
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_segment_rules.c', make)
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        listed = json.dumps(files)
        for path in ('engine/aga/src/aw_segment_rules.c', 'engine/aga/src/aw_segment_rules.h', 'tests/aga_segment_test.c',
                     'tests/test_recorder_segments.py'):
            self.assertIn(path, listed)
        row = [line for line in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
               if line.startswith('PLAYTESTING|recorder|')]
        self.assertEqual(len(row), 1)
        self.assertIn('mark', row[0])
        self.assertIn('F3', row[0])
        self.assertNotIn('Ctrl+B', row[0])
        page = (ROOT / 'docs' / 'GAME_RECORDER.md').read_text(encoding='utf-8')
        self.assertIn('RECORDER SEGMENT', page)
        self.assertIn('aw_recorder_mark_key', page)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('Recorder benchmark segments', cost)


if __name__ == '__main__':
    unittest.main()
