# SPDX-License-Identifier: GPL-3.0-only
"""Waypoint files and the trail of a run (DBG-READMAP-ROUTE-77, DBG-WRITEMAP-ROUTE-77; docs/FS-UAE-DEVELOPMENT.md
"Waypoint files" and "The trail of a run"; tests/macros/waypoints/README.md).

- The engine's reader (engine/aga/src/aw_route_rules.c, compiled natively with tests/aga_awpoint_check.c, read a line
  at a time as dbg goto waypoint reads it) and its host twin (tools/awpoint.py) give the same answer, word for word,
  on every file of a corpus that breaks each rule once and on every file of the library.
- The library's files: named FROM_to_TO.awpoint (at most 30 characters), their head comments, read as the game reads them; the README's
  index generated from them and the tries, a hand edit refused.
- A route's status from the runs, never typed: a try that walked a file's bytes to its end marks it verified, one
  that failed marks the point, an edited file is drawn again, and the presets lookup lists only verified routes
  unless asked for all.
- The trail: tools/run_trail.py reads dbg writemap's rows, and a run without them from the lines every run has.
- The engine's half: the start line names the title, the file's bytes and FNV-1a; notes print at their points; the
  done line and dbg goto status name the route; dbg writemap's rows, files and switches; a macro session carries the
  waypoint files its macros name and switches the trail on around its script.
- The list, a page at a time (WAYPOINT-LIST-CONSOLE-OVERFLOW-77): every route of the library reached through the
  pages, each page within the console's buffer, a filter's own routes paged, a filter that keeps none said so."""
import hashlib
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
import awpoint  # noqa: E402
import macro_library as ml  # noqa: E402
import run_trail  # noqa: E402
import waypoint_index as wi  # noqa: E402
import waypoint_presets as wp  # noqa: E402

UBSAN = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
OWN_WARNINGS = ['-Wall', '-Wextra', '-Wformat-security', '-Wno-missing-field-initializers', '-Wunused',
                '-Wno-unused-parameter', '-Wsign-compare', '-Wshadow', '-Wmissing-prototypes', '-Werror']
HEAD = 'AWPOINT 1\n'
GOOD = HEAD + 'TITLE A to B using the road\n# from: A\n# to: B\n# drawn by: a test\nEXTERIOR\n1 2 3\nNOTE the first\n-4 5 -6\n'


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def function(text, head):
    at = text.index(head)
    end = text.index('\n}\n', at)
    return text[at:end + 2]


# the corpus: every rule broken once, and the cases at its line
CORPUS = {
    'good': GOOD,
    'no-title': HEAD + 'EXTERIOR\n1 2 3\n',
    'crlf': (HEAD + 'EXTERIOR\n1 2 3\n').replace('\n', '\r\n'),
    'no-last-newline': HEAD + 'EXTERIOR\n1 2 3',
    'interior': HEAD + 'INTERIOR "Balmora, Caius Cosades\' House"\n10 -20 30\n',
    'tabs-and-signs': HEAD + '\tEXTERIOR\n+1\t-2   +0000003\n',
    'blank-lines': HEAD + '\n\nEXTERIOR\n\n1 2 3\n\n',
    'title-80': HEAD + 'TITLE ' + 'x' * 80 + '\nEXTERIOR\n1 2 3\n',
    'title-81': HEAD + 'TITLE ' + 'x' * 81 + '\nEXTERIOR\n1 2 3\n',
    'title-second': HEAD + 'TITLE one\nTITLE two\nEXTERIOR\n1 2 3\n',
    'title-after-point': HEAD + 'EXTERIOR\n1 2 3\nTITLE late\n',
    'title-after-place': HEAD + 'EXTERIOR\nTITLE after the place\n1 2 3\n',
    'title-empty': HEAD + 'TITLE\nEXTERIOR\n1 2 3\n',
    'title-blank': HEAD + 'TITLE    \nEXTERIOR\n1 2 3\n',
    'title-before-header': 'TITLE first\n' + HEAD + 'EXTERIOR\n1 2 3\n',
    'titles-word': HEAD + 'TITLES many\nEXTERIOR\n1 2 3\n',
    'title-latin1': HEAD + 'TITLE caf\xe9\nEXTERIOR\n1 2 3\n',
    'note-120': HEAD + 'EXTERIOR\n1 2 3\nNOTE ' + 'n' * 120 + '\n',
    'note-121': HEAD + 'EXTERIOR\n1 2 3\nNOTE ' + 'n' * 121 + '\n',
    'note-before-point': HEAD + 'EXTERIOR\nNOTE too soon\n1 2 3\n',
    'note-empty': HEAD + 'EXTERIOR\n1 2 3\nNOTE\n',
    'note-four': HEAD + 'EXTERIOR\n1 2 3\nNOTE a\nNOTE b\nNOTE c\nNOTE d\n4 5 6\nNOTE e\n',
    'note-five': HEAD + 'EXTERIOR\n1 2 3\nNOTE a\nNOTE b\nNOTE c\nNOTE d\nNOTE e\n',
    'notes-word': HEAD + 'EXTERIOR\n1 2 3\nNOTES x\n',
    'note-lower': HEAD + 'EXTERIOR\n1 2 3\nnote x\n',
    'not-a-header': 'AWPOINT 2\nEXTERIOR\n1 2 3\n',
    'empty': '',
    'no-place': HEAD + '# nothing\n',
    'no-point': HEAD + 'EXTERIOR\n',
    'point-first': HEAD + '1 2 3\n',
    'interior-unquoted': HEAD + 'INTERIOR balmora\n1 2 3\n',
    'interior-empty': HEAD + 'INTERIOR ""\n1 2 3\n',
    'interior-40': HEAD + 'INTERIOR "' + 'm' * 40 + '"\n1 2 3\n',
    'interior-39': HEAD + 'INTERIOR "' + 'm' * 39 + '"\n1 2 3\n',
    'two-numbers': HEAD + 'EXTERIOR\n1 2\n',
    'four-numbers': HEAD + 'EXTERIOR\n1 2 3 4\n',
    'eight-digits': HEAD + 'EXTERIOR\n12345678 2 3\n',
    'seven-digits': HEAD + 'EXTERIOR\n-9999999 9999999 0\n',
    'decimal': HEAD + 'EXTERIOR\n1.5 2 3\n',
    'line-128': HEAD + 'EXTERIOR\n1 2 3\n# ' + 'c' * 126 + '\n',
    'line-129': HEAD + 'EXTERIOR\n1 2 3\n# ' + 'c' * 127 + '\n',
    'line-300': HEAD + 'EXTERIOR\n1 2 3\n# ' + 'c' * 298 + '\n',
    'control': HEAD + 'EXTERIOR\n1 2 3\x07\n',
    # FOLLOWGROUND (AWPOINT-FOLLOWGROUND-77): on, or no line (on all the same); off and the rest refused
    'ground-on': HEAD + 'EXTERIOR\nFOLLOWGROUND on\n1 2 3\n',
    'ground-on-after-title': HEAD + 'EXTERIOR\nTITLE t\n\tFOLLOWGROUND   on  \n1 2 3\n',
    'ground-off': HEAD + 'EXTERIOR\nFOLLOWGROUND off\n1 2 3\n',
    'ground-second': HEAD + 'EXTERIOR\nFOLLOWGROUND on\nFOLLOWGROUND on\n1 2 3\n',
    'ground-after-point': HEAD + 'EXTERIOR\n1 2 3\nFOLLOWGROUND on\n',
    'ground-before-place': HEAD + 'FOLLOWGROUND on\nEXTERIOR\n1 2 3\n',
    'ground-true': HEAD + 'EXTERIOR\nFOLLOWGROUND true\n1 2 3\n',
    'ground-upper': HEAD + 'EXTERIOR\nFOLLOWGROUND ON\n1 2 3\n',
    'ground-empty': HEAD + 'EXTERIOR\nFOLLOWGROUND\n1 2 3\n',
    'ground-word': HEAD + 'EXTERIOR\nFOLLOWGROUNDS on\n1 2 3\n',
    # FIND, after the last point (DBG-READMAP-ROUTE-77)
    'find-npc-quoted': HEAD + 'EXTERIOR\n1 2 3\nFIND npc "caius cosades"\n# the end\n',
    'find-npc-id': HEAD + 'EXTERIOR\n1 2 3\nNOTE at the door\nFIND npc fargoth\n',
    'find-door-ref': HEAD + 'EXTERIOR\n1 2 3\nFIND door ref 32637\n',
    'find-door-id': HEAD + 'EXTERIOR\n1 2 3\nFIND\tdoor\tex_common_door_01\n',
    'find-ref-max': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ref 4294967295\n',
    'find-ref-over': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ref 4294967296\n',
    'find-ref-11': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ref 00000000001\n',
    'find-ref-zero': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ref 0\n',
    'find-ref-word': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ref x\n',
    'find-ref-empty': HEAD + 'EXTERIOR\n1 2 3\nFIND door ref\n',
    'find-id-63': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ' + 'i' * 63 + '\n',
    'find-id-64': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ' + 'i' * 64 + '\n',
    'find-quoted-64': HEAD + 'EXTERIOR\n1 2 3\nFIND npc "' + 'i' * 64 + '"\n',
    'find-two-words': HEAD + 'EXTERIOR\n1 2 3\nFIND npc caius cosades\n',
    'find-quote-open': HEAD + 'EXTERIOR\n1 2 3\nFIND npc "caius\n',
    'find-quote-after': HEAD + 'EXTERIOR\n1 2 3\nFIND npc "caius" x\n',
    'find-quote-empty': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ""\n',
    'find-quote-inside': HEAD + 'EXTERIOR\n1 2 3\nFIND npc ca"ius\n',
    'find-kind': HEAD + 'EXTERIOR\n1 2 3\nFIND chest x\n',
    'find-kind-upper': HEAD + 'EXTERIOR\n1 2 3\nFIND NPC x\n',
    'find-no-target': HEAD + 'EXTERIOR\n1 2 3\nFIND npc\n',
    'find-empty': HEAD + 'EXTERIOR\n1 2 3\nFIND\n',
    'find-before-point': HEAD + 'EXTERIOR\nFIND npc x\n1 2 3\n',
    'find-second': HEAD + 'EXTERIOR\n1 2 3\nFIND npc x\nFIND npc y\n',
    'find-then-point': HEAD + 'EXTERIOR\n1 2 3\nFIND npc x\n4 5 6\n',
    'find-then-note': HEAD + 'EXTERIOR\n1 2 3\nFIND npc x\nNOTE late\n',
    'find-then-ground': HEAD + 'EXTERIOR\n1 2 3\nFIND npc x\nFOLLOWGROUND on\n',
    'find-latin1': HEAD + 'EXTERIOR\n1 2 3\nFIND npc caf\xe9\n',
    # USE, a switch used on the way to the point after it (ROUTE-SWITCH-PRESS-77): the Ghostgate's two
    'use-ghostgate': HEAD + 'EXTERIOR\n20769 38483 1183\nUSE ref 296005\nUSE ref 437731\n20792 42003 1684\n'
                            'FIND door ref 210892\n',
    'use-first': HEAD + 'EXTERIOR\nUSE activator ex_gg_gateswitch_01\n1 2 3\n',
    'use-activator-ref': HEAD + 'EXTERIOR\n1 2 3\n\tUSE\tactivator\tref\t296005  \n4 5 6\n',
    'use-quoted': HEAD + 'EXTERIOR\n1 2 3\nUSE activator "a switch"\n4 5 6\n',
    'use-note-before': HEAD + 'EXTERIOR\n1 2 3\nNOTE the gate\nUSE ref 5\n4 5 6\nNOTE through\n',
    'use-comments': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 5\n# the north gate next\nUSE ref 6\n\n4 5 6\n',
    'use-four': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 1\nUSE ref 2\nUSE ref 3\nUSE ref 4\n4 5 6\n',
    'use-four-twice': HEAD + 'EXTERIOR\nUSE ref 1\nUSE ref 2\nUSE ref 3\nUSE ref 4\n1 2 3\nUSE ref 5\nUSE ref 6\n'
                             'USE ref 7\nUSE ref 8\n4 5 6\n',
    'use-five': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 1\nUSE ref 2\nUSE ref 3\nUSE ref 4\nUSE ref 5\n4 5 6\n',
    'use-after-last': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 5\n# nothing after it\n',
    'use-then-find': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 5\nUSE ref 6\nFIND npc x\n',
    'use-after-find': HEAD + 'EXTERIOR\n1 2 3\nFIND npc x\nUSE ref 5\n',
    'use-then-note': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 5\nNOTE late\n4 5 6\n',
    'use-before-place': HEAD + 'USE ref 5\nEXTERIOR\n1 2 3\n',
    'use-kind': HEAD + 'EXTERIOR\n1 2 3\nUSE door ref 5\n4 5 6\n',
    'use-empty': HEAD + 'EXTERIOR\n1 2 3\nUSE\n4 5 6\n',
    'use-upper': HEAD + 'EXTERIOR\n1 2 3\nUSE REF 5\n4 5 6\n',
    'use-lower': HEAD + 'EXTERIOR\n1 2 3\nuse ref 5\n4 5 6\n',
    'uses-word': HEAD + 'EXTERIOR\n1 2 3\nUSES ref 5\n4 5 6\n',
    'use-activator-empty': HEAD + 'EXTERIOR\n1 2 3\nUSE activator  \n4 5 6\n',
    'use-activator-ref-empty': HEAD + 'EXTERIOR\n1 2 3\nUSE activator ref\n4 5 6\n',
    'use-ref-max': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 4294967295\n4 5 6\n',
    'use-ref-over': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 4294967296\n4 5 6\n',
    'use-ref-11': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 00000000001\n4 5 6\n',
    'use-ref-zero': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 0\n4 5 6\n',
    'use-ref-word': HEAD + 'EXTERIOR\n1 2 3\nUSE ref x\n4 5 6\n',
    'use-ref-empty': HEAD + 'EXTERIOR\n1 2 3\nUSE ref\n4 5 6\n',
    'use-ref-two': HEAD + 'EXTERIOR\n1 2 3\nUSE ref 5 6\n4 5 6\n',
    'use-id-63': HEAD + 'EXTERIOR\n1 2 3\nUSE activator ' + 'i' * 63 + '\n4 5 6\n',
    'use-id-64': HEAD + 'EXTERIOR\n1 2 3\nUSE activator ' + 'i' * 64 + '\n4 5 6\n',
    'use-quoted-64': HEAD + 'EXTERIOR\n1 2 3\nUSE activator "' + 'i' * 64 + '"\n4 5 6\n',
    'use-two-words': HEAD + 'EXTERIOR\n1 2 3\nUSE activator a switch\n4 5 6\n',
    'use-quote-open': HEAD + 'EXTERIOR\n1 2 3\nUSE activator "a switch\n4 5 6\n',
    'use-quote-after': HEAD + 'EXTERIOR\n1 2 3\nUSE activator "a" b\n4 5 6\n',
    'use-quote-empty': HEAD + 'EXTERIOR\n1 2 3\nUSE activator ""\n4 5 6\n',
    'use-quote-inside': HEAD + 'EXTERIOR\n1 2 3\nUSE activator a"b\n4 5 6\n',
    'use-quoted-ref': HEAD + 'EXTERIOR\n1 2 3\nUSE activator "ref"\n4 5 6\n',
    'use-latin1': HEAD + 'EXTERIOR\n1 2 3\nUSE activator caf\xe9\n4 5 6\n',
    # comments: a # line anywhere after the schema line, kept nowhere (a note a reader of the file sees; the route
    # recorder and the map page may write them beside the point they describe)
    'comments-everywhere': HEAD + '# before the title\nTITLE t\n  # before the place\nEXTERIOR\n# before the switch\n'
                                  'FOLLOWGROUND on\n# door to Balmora, Caius\'s street\n1 2 3\n# after the point\n'
                                  'NOTE n\n\t# after the note\n4 5 6\n# before the FIND\nFIND npc x\n# after the FIND\n',
    'comment-before-header': '# first\n' + HEAD + 'EXTERIOR\n1 2 3\n',
    'comment-words-inside': HEAD + 'EXTERIOR\n#1 2 3 ### "x" FIND npc y NOTE z TITLE w\n1 2 3\n',
    'comment-latin1': HEAD + 'EXTERIOR\n# caf\xe9 \xbb by the bridge\n1 2 3\n',
    'comment-only-hash': HEAD + 'EXTERIOR\n#\n1 2 3\n#',
}


def build_check(tmp):
    """tests/aga_awpoint_check.c with the engine's aw_route_rules.c, natively, with the sanitizers and the warnings
    the engine's own units are held to: (the program, the compile's result)"""
    exe = tmp / 'check'
    cmd = ['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC), str(ROOT / 'tests' / 'aga_awpoint_check.c'),
           str(SRC / 'aw_route_rules.c'), '-lm', '-o', str(exe)]
    return exe, subprocess.run(cmd, capture_output=True, text=True)


class Twins(unittest.TestCase):
    """The engine's reader and tools/awpoint.py: the same answer on the same bytes."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='awpoint-'))
        cls.exe, cls.built = build_check(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def engine(self, paths):
        self.assertEqual(self.built.returncode, 0, self.built.stdout + self.built.stderr)
        ran = subprocess.run([str(self.exe)] + [str(p) for p in paths], capture_output=True, text=True, timeout=120)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        return dict(line.split(': ', 1) for line in ran.stdout.splitlines())

    @staticmethod
    def host(path):
        raw = Path(path).read_bytes()
        try:
            w = awpoint.read(raw)
        except awpoint.AwpointError as err:
            return 'REFUSED %s' % err
        return ('OK points %d notes %d interior %d map "%s" title "%s" ground %d find "%s" bytes %d fnv1a %08x '
                'uses %d "%s"') % (
            len(w.points), sum(len(v) for v in w.notes.values()), int(w.interior), w.map, w.title, w.ground,
            w.find_words(), len(raw), awpoint.fnv1a(raw), len(w.uses), w.uses_words())

    def test_the_corpus_reads_the_same(self):
        paths = []
        for name, text in CORPUS.items():
            p = self.tmp / (name + '.awpoint')
            p.write_bytes(text.encode('latin-1'))
            paths.append(p)
        got = self.engine(paths)
        for p in paths:
            self.assertEqual(got[str(p)], self.host(p), p.name)
        # and the answers themselves, the limits at their line
        want = {'good': 'OK points 2 notes 1', 'no-title': 'OK points 1 notes 0', 'crlf': 'OK points 1',
                'no-last-newline': 'OK points 1', 'interior': 'OK points 1 notes 0 interior 1',
                'title-80': 'OK', 'title-81': 'REFUSED line 2: a TITLE longer than 80 characters',
                'title-second': 'REFUSED line 3: a second TITLE', 'title-after-point': 'REFUSED line 4: a TITLE after',
                'title-after-place': 'OK', 'title-empty': 'REFUSED line 2: a TITLE without its text',
                'title-blank': 'REFUSED line 2: a TITLE without its text',
                'title-before-header': 'REFUSED line 1: not a waypoint file',
                'titles-word': 'REFUSED line 2: the place first', 'title-latin1': 'REFUSED line 2: a TITLE of printable',
                'note-120': 'OK points 1 notes 1', 'note-121': 'REFUSED line 4: a NOTE longer than 120 characters',
                'note-before-point': 'REFUSED line 3: a NOTE before the first point',
                'note-empty': 'REFUSED line 4: a NOTE without its text', 'note-four': 'OK points 2 notes 5',
                'note-five': 'REFUSED line 8: more than 4 NOTE lines', 'notes-word': 'REFUSED line 4: a point is X Y Z',
                'note-lower': 'REFUSED line 4: a point is X Y Z', 'empty': 'REFUSED empty',
                'no-place': 'REFUSED no place line', 'no-point': 'REFUSED no point',
                'point-first': 'REFUSED line 2: the place first', 'interior-40': 'REFUSED line 2: INTERIOR',
                'interior-39': 'OK', 'interior-empty': 'REFUSED line 2: INTERIOR', 'two-numbers': 'REFUSED line 3',
                'four-numbers': 'REFUSED line 3', 'eight-digits': 'REFUSED line 3', 'seven-digits': 'OK',
                'decimal': 'REFUSED line 3', 'line-128': 'OK', 'line-129': 'REFUSED line 4: longer than a waypoint',
                'line-300': 'REFUSED line 4: longer than a waypoint', 'control': 'REFUSED line 3: a control character',
                'not-a-header': 'REFUSED line 1: not a waypoint file', 'tabs-and-signs': 'OK points 1',
                'blank-lines': 'OK points 1', 'interior-unquoted': 'REFUSED line 2: the place first',
                'ground-on': 'OK points 1 notes 0 interior 0 map "" title "" ground 3 find ""',
                'ground-on-after-title': 'OK points 1 notes 0 interior 0 map "" title "t" ground 4 find ""',
                'ground-off': 'REFUSED line 3: FOLLOWGROUND off: not yet: fly legs come later',
                'ground-second': 'REFUSED line 4: a second FOLLOWGROUND',
                'ground-after-point': 'REFUSED line 4: a FOLLOWGROUND after a point',
                'ground-before-place': 'REFUSED line 2: the place first',
                'ground-true': 'REFUSED line 3: FOLLOWGROUND on: the one value it takes',
                'ground-upper': 'REFUSED line 3: FOLLOWGROUND on: the one value it takes',
                'ground-empty': 'REFUSED line 3: FOLLOWGROUND on: the one value it takes',
                'ground-word': 'REFUSED line 3: a point is X Y Z',
                'find-npc-quoted': 'OK points 1 notes 0 interior 0 map "" title "" ground 0 find "npc caius cosades"',
                'find-npc-id': 'OK points 1 notes 1 interior 0 map "" title "" ground 0 find "npc fargoth"',
                'find-door-ref': 'OK points 1 notes 0 interior 0 map "" title "" ground 0 find "door ref 32637"',
                'find-door-id': 'OK points 1 notes 0 interior 0 map "" title "" ground 0 find "door ex_common_door_01"',
                'find-ref-max': 'OK points 1 notes 0 interior 0 map "" title "" ground 0 find "npc ref 4294967295"',
                'find-ref-over': 'REFUSED line 4: FIND npc ref N, a reference of 1 to 10 digits, above 0',
                'find-ref-11': 'REFUSED line 4: FIND npc ref N', 'find-ref-zero': 'REFUSED line 4: FIND npc ref N',
                'find-ref-word': 'REFUSED line 4: FIND npc ref N', 'find-ref-empty': 'REFUSED line 4: FIND door ref N',
                'find-id-63': 'OK points 1', 'find-id-64': 'REFUSED line 4: FIND npc ID: a record id of 1 to 63',
                'find-quoted-64': 'REFUSED line 4: FIND npc "ID": a record id of 1 to 63 characters in quotes',
                'find-two-words': 'REFUSED line 4: FIND npc ID: nothing after its target',
                'find-quote-open': 'REFUSED line 4: FIND npc "ID"', 'find-quote-after': 'REFUSED line 4: FIND npc "ID"',
                'find-quote-empty': 'REFUSED line 4: FIND npc "ID"',
                'find-quote-inside': 'REFUSED line 4: FIND npc ID: a record id of 1 to 63 printable',
                'find-kind': 'REFUSED line 4: FIND npc TARGET or FIND door TARGET: the kind first',
                'find-kind-upper': 'REFUSED line 4: FIND npc TARGET or FIND door TARGET',
                'find-no-target': 'REFUSED line 4: FIND npc without its target',
                'find-empty': 'REFUSED line 4: FIND npc TARGET or FIND door TARGET',
                'find-before-point': 'REFUSED line 3: a FIND before the first point',
                'find-second': 'REFUSED line 5: a second FIND', 'find-then-point': 'REFUSED line 5: a line after the FIND',
                'find-then-note': 'REFUSED line 5: a line after the FIND',
                'find-then-ground': 'REFUSED line 5: a line after the FIND',
                'find-latin1': 'REFUSED line 4: FIND npc ID: a record id of 1 to 63 printable',
                'comments-everywhere': 'OK points 2 notes 1 interior 0 map "" title "t" ground 7 find "npc x"',
                'comment-before-header': 'REFUSED line 1: not a waypoint file',
                'comment-words-inside': 'OK points 1 notes 0 interior 0 map "" title "" ground 0 find ""',
                'comment-latin1': 'OK points 1', 'comment-only-hash': 'OK points 1'}
        # ROUTE-SWITCH-PRESS-77: USE lines, each said by the point it is used before (the uses field ends the line)
        uses = {'use-ghostgate': (2, 0, 'uses 2 "2:ref 296005;2:ref 437731"'),
                'use-first': (1, 0, 'uses 1 "1:activator ex_gg_gateswitch_01"'),
                'use-activator-ref': (2, 0, 'uses 1 "2:ref 296005"'),
                'use-quoted': (2, 0, 'uses 1 "2:activator a switch"'),
                'use-note-before': (2, 2, 'uses 1 "2:ref 5"'), 'use-comments': (2, 0, 'uses 2 "2:ref 5;2:ref 6"'),
                'use-four': (2, 0, 'uses 4 "2:ref 1;2:ref 2;2:ref 3;2:ref 4"'),
                'use-four-twice': (2, 0, 'uses 8 "1:ref 1;1:ref 2;1:ref 3;1:ref 4;2:ref 5;2:ref 6;2:ref 7;2:ref 8"'),
                'use-ref-max': (2, 0, 'uses 1 "2:ref 4294967295"'),
                'use-id-63': (2, 0, 'uses 1 "2:activator ' + 'i' * 63 + '"'),
                'use-quoted-ref': (2, 0, 'uses 1 "2:activator ref"')}
        for name, (points, notes, said) in uses.items():
            line = got[str(self.tmp / (name + '.awpoint'))]
            want[name] = 'OK points %d notes %d' % (points, notes)
            self.assertTrue(line.endswith(said), (name, line))
        want.update({
            'use-five': 'REFUSED line 8: more than 4 USE lines before one point',
            'use-after-last': 'REFUSED line 4: a USE after the last point (it is used on the way to the point after it)',
            'use-then-find': 'REFUSED line 5: a USE after the last point',
            'use-after-find': 'REFUSED line 5: a line after the FIND',
            'use-then-note': 'REFUSED line 5: a NOTE after a USE (a note belongs to the point before it',
            'use-before-place': 'REFUSED line 2: the place first',
            'use-kind': 'REFUSED line 4: USE ref N or USE activator TARGET: what is used first',
            'use-empty': 'REFUSED line 4: USE ref N or USE activator TARGET',
            'use-upper': 'REFUSED line 4: USE ref N or USE activator TARGET',
            'use-lower': 'REFUSED line 4: a point is X Y Z', 'uses-word': 'REFUSED line 4: a point is X Y Z',
            'use-activator-empty': 'REFUSED line 4: USE activator without its target',
            'use-activator-ref-empty': 'REFUSED line 4: USE ref N, a reference of 1 to 10 digits, above 0',
            'use-ref-over': 'REFUSED line 4: USE ref N, a reference', 'use-ref-11': 'REFUSED line 4: USE ref N',
            'use-ref-zero': 'REFUSED line 4: USE ref N', 'use-ref-word': 'REFUSED line 4: USE ref N',
            'use-ref-empty': 'REFUSED line 4: USE ref N', 'use-ref-two': 'REFUSED line 4: USE ref N',
            'use-id-64': 'REFUSED line 4: USE activator ID: a record id of 1 to 63 printable',
            'use-quoted-64': 'REFUSED line 4: USE activator "ID": a record id of 1 to 63 characters in quotes',
            'use-two-words': 'REFUSED line 4: USE activator ID: nothing after its target',
            'use-quote-open': 'REFUSED line 4: USE activator "ID"', 'use-quote-after': 'REFUSED line 4: USE activator "ID"',
            'use-quote-empty': 'REFUSED line 4: USE activator "ID"',
            'use-quote-inside': 'REFUSED line 4: USE activator ID: a record id of 1 to 63 printable',
            'use-latin1': 'REFUSED line 4: USE activator ID: a record id of 1 to 63 printable'})
        self.assertTrue(got[str(self.tmp / 'good.awpoint')].endswith(' uses 0 ""'), got[str(self.tmp / 'good.awpoint')])
        for name, start in want.items():
            self.assertTrue(got[str(self.tmp / (name + '.awpoint'))].startswith(start), (name, got[str(self.tmp / (name + '.awpoint'))]))
        self.assertEqual(set(want), set(CORPUS))

    def test_uses_are_kept_by_their_point(self):
        """ROUTE-SWITCH-PRESS-77: the host reader's uses, in the file's order, each with the point it is used before
        and its line; a file without USE lines reads as it did."""
        w = awpoint.read(CORPUS['use-ghostgate'])
        self.assertEqual(w.uses, [(2, 296005, '', 4), (2, 437731, '', 5)])
        self.assertEqual(w.points, [(20769, 38483, 1183), (20792, 42003, 1684)])
        self.assertEqual(awpoint.read(CORPUS['use-first']).uses, [(1, 0, 'ex_gg_gateswitch_01', 3)])
        self.assertEqual(awpoint.read(GOOD).uses, [])

    def test_notes_change_no_walk(self):
        plain = awpoint.read(HEAD + 'EXTERIOR\n1 2 3\n4 5 6\n7 8 9\n')
        noted = awpoint.read(HEAD + 'EXTERIOR\n1 2 3\nNOTE swim here\n4 5 6\nNOTE a\nNOTE b\n7 8 9\nNOTE last\n')
        self.assertEqual(plain.points, noted.points)
        self.assertEqual(noted.notes, {1: ['swim here'], 2: ['a', 'b'], 3: ['last']})
        titled = awpoint.read(HEAD + 'TITLE A to B\nEXTERIOR\n1 2 3\n4 5 6\n7 8 9\n')
        self.assertEqual((titled.points, titled.title, plain.title), (plain.points, 'A to B', ''))

    def test_the_library_files_read_the_same(self):
        files = sorted((ROOT / wp.FOLDER).glob('*.awpoint'))
        self.assertGreaterEqual(len(files), 3)
        got = self.engine(files)
        for p in files:
            self.assertEqual(got[str(p)], self.host(p), p.name)
            self.assertTrue(got[str(p)].startswith('OK '), got[str(p)])

    def test_the_page_shows_the_files_and_every_refusal(self):
        """docs/WAYPOINT_PATHS.md: every example is a file of tests/macros/waypoints/examples/, byte for byte, read by
        both readers as the page says (a refused one with the very line it names), every file there is on the page,
        and every rule the engine's reader refuses by is listed under Refusals."""
        page = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        blocks = re.findall(r'<!-- example: (\S+) -->\n(?:<!-- refused: (.+?) -->\n)?```text\n(.*?)```\n', page, re.S)
        folder = ROOT / wp.FOLDER / 'examples'
        self.assertEqual(sorted(b[0] for b in blocks),
                         sorted('%s/examples/%s' % (wp.FOLDER, p.name) for p in folder.glob('*.awpoint')))
        self.assertGreaterEqual(len(blocks), 4)
        got = self.engine([ROOT / b[0] for b in blocks])
        for rel, refused, text in blocks:
            p = ROOT / rel
            self.assertEqual(p.read_text(encoding='ascii'), text, rel)
            self.assertEqual(got[str(p)], self.host(p), rel)
            if refused:
                self.assertEqual(got[str(p)], 'REFUSED ' + refused, rel)
            else:
                self.assertTrue(got[str(p)].startswith('OK '), (rel, got[str(p)]))
        src = code('aw_route_rules.c')
        seg = src[src.index('#define WREFUSE'):src.index('int AW_WaypointIndexId')] + \
            src[src.index('int AW_WaypointReadEnd'):]
        rules = set()
        for m in re.finditer(r'(?:WREFUSE\(|snprintf\(why,size,)((?:"(?:[^"\\]|\\.)*"|\s|AW_WAYPOINT_SCHEMA)+)', seg):
            parts = re.findall(r'"((?:[^"\\]|\\.)*)"|AW_WAYPOINT_SCHEMA', m.group(1))
            pieces = re.findall(r'"(?:[^"\\]|\\.)*"|AW_WAYPOINT_SCHEMA', m.group(1))
            s = ''.join('AWPOINT 1' if x == 'AW_WAYPOINT_SCHEMA' else x[1:-1] for x in pieces)
            s = s.replace('\\"', '"').replace('line %d: ', '')
            if s != '%s':
                rules.add(s.replace('%s', 'KIND'))
            del parts
        self.assertGreaterEqual(len(rules), 30, rules)
        for r in sorted(rules):
            self.assertIn('- `%s`' % r, page)
        for link in ('[Waypoint paths](WAYPOINT_PATHS.md)',):
            self.assertIn(link, (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('(WAYPOINT_PATHS.md)', (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8'))

    def test_the_index_splits_as_its_format_says(self):
        """The route index (aw_route_rules.h THE ROUTE INDEX): the engine's split of every line against the format:
        TAB-separated id, file, title, from, to, replaces, description; a comment, a blank line and the head passed
        over; a line with more fields than the format named so; one longer than the engine's line kept by its first
        fields and marked cut (never matched by its title)."""
        self.assertEqual(self.built.returncode, 0, self.built.stdout + self.built.stderr)
        size = int(re.search(r'#define AW_WAYPOINT_INDEX_LINE (\d+)', code('aw_route_rules.h')).group(1))
        head = re.search(r'#define AW_WAYPOINT_INDEX_HEAD "([^"]+)"', code('aw_route_rules.h')).group(1)
        self.assertEqual(head, '# awpoint index v1')
        lines = [head, '# a comment', '', 'r001\tseyda_neen_to_pelagiad.awpoint\tSeyda Neen to Pelagiad\tSeyda Neen\t'
                 'Pelagiad\t\tthe roads', 'r002\ta.awpoint\tA to B\tA\tB\tr001\t', 'r003\tb.awpoint',
                 'r004\tc.awpoint\tC\t\t\t\td\textra', 'r005\td.awpoint\tCRLF\tx\ty\t\tz\r',
                 'r006\te.awpoint\t' + 'T' * 500 + '\tf\tg\t\th', 'r007\tf.awpoint\tafter the long one']
        p = self.tmp / 'index.txt'
        p.write_bytes(('\n'.join(lines) + '\n').encode('ascii'))
        ran = subprocess.run([str(self.exe), '--index', str(p)], capture_output=True, text=True, timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        names = ('id', 'file', 'title', 'from', 'to', 'replaces', 'description')
        want = []
        for n, line in enumerate(lines, 1):
            cut = len(line) + 1 > size + 3   # fgets keeps size+3 bytes, the line end among them
            text = line[:size + 3] if cut else line
            text = text[:-1] if text.endswith('\r') else text
            if not text or text.startswith('#'):
                want.append('%d: skip' % n)
                continue
            parts = text.split('\t')
            fields = (parts + [''] * 7)[:7]
            want.append('%d: fields %d %s%s' % (n, min(len(parts), 8), ' '.join('%s=%s' % kv for kv in zip(names, fields)),
                                                ' cut' if cut else ''))
        self.assertEqual(ran.stdout.splitlines(), want)
        self.assertIn(' cut', ran.stdout.splitlines()[8])
        self.assertTrue(ran.stdout.splitlines()[9].startswith('10: fields 3 id=r007'))
        words = ['r001', 'r0123', 'R012', 'r12', 'r999999', 'r1234567', 'r', 'x001', 'r01a', '']
        ids = subprocess.run([str(self.exe), '--id'] + words, capture_output=True, text=True, timeout=60)
        self.assertEqual(ids.stdout.splitlines(), ['r001: id 1', 'r0123: id 123', 'R012: no', 'r12: no',
                                                   'r999999: id 999999', 'r1234567: no', 'r: no', 'x001: no',
                                                   'r01a: no', ': no'])
        # the engine takes an id exactly as the index's writer and reader do (tools/waypoint_index.py ID)
        self.assertEqual([w for w in words if wi.number(w) is not None],
                         [l.split(':')[0] for l in ids.stdout.splitlines() if ': id ' in l])
        self.assertEqual(size, wi.LINE_MAX)
        self.assertEqual(head, wi.HEADER)
        # the library's own index: the engine's fields are the module's
        lib = ROOT / wp.FOLDER / 'index.txt'
        ran = subprocess.run([str(self.exe), '--index', str(lib)], capture_output=True, text=True, timeout=60)
        rows = wi.read(lib.parent)
        self.assertGreaterEqual(len(rows), 3)
        got = [l for l in ran.stdout.splitlines() if not l.endswith(': skip')]
        self.assertEqual(got, ['%d: fields 7 %s' % (r['line'], ' '.join('%s=%s' % (k, r[k]) for k in wi.FIELDS))
                               for r in rows])
        self.assertEqual(wi.check(lib.parent), [])

    def test_the_hash_is_fnv1a(self):
        self.assertEqual([awpoint.fnv1a(b) for b in (b'', b'a', b'foobar')], [0x811c9dc5, 0xe40c292c, 0xbf9cf968])


def console_rows(text, width):
    """The rows TEXT takes in the console's buffer at WIDTH columns, as engine/aga/src/console.c Con_Print wraps it:
    a word that does not fit in the rest of the row starts the next one (one a whole row long is cut instead), a row
    filled to its last column ends there (a line end after it opens an empty row); counted as its Con_Linefeed calls."""
    rows = x = 0
    back = False
    for i, c in enumerate(text):
        word = 0
        while word < width and i + word < len(text) and text[i + word] > ' ':
            word += 1
        if word != width and x + word > width:
            x = 0
        if back:
            rows -= 1
            back = False
        if not x:
            rows += 1
        if c == '\n':
            x = 0
        elif c == '\r':
            x, back = 0, True
        else:
            x = (x + 1) % width
    return rows


def places_hold(row, word):
    """The list's filter as aw_route_rules.c wp_list_match reads it: WORD (case not counted) in the route's title, from,
    to, file's name or the places it passes (its description after its first "through ")"""
    w = word.lower()
    passes = row['description'].split('through ', 1)
    return any(w in t.lower() for t in (row['title'], row['from'], row['to'], row['file'],
                                         passes[1] if len(passes) > 1 else ''))


ROUTE_LINE = re.compile(r'^goto: waypoint list: (r[0-9]{3,6}) \S+ "')


class WaypointList(unittest.TestCase):
    """dbg goto waypoint list [WORD ...] [N], a page at a time (WAYPOINT-LIST-CONSOLE-OVERFLOW-77; aw_route_rules.h THE
    LIST): the engine's own rules (aw_route_rules.c) run natively by tests/aga_awpoint_check.c --list, which reads the
    index as aw_interact.c wp_list does. Every route of the full library is reached through the pages, each page fits
    in what the console keeps (CON_TEXTSIZE characters, never made bigger), a filter keeps and pages its own routes, and
    one that keeps none says so. Before, every line of the index was said at once and only the last hundred or so of
    the library's routes stayed in the console."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='awlist-'))
        cls.exe, cls.built = build_check(cls.tmp)
        cls.lib = ROOT / wp.FOLDER / 'index.txt'
        cls.rows = wi.read(cls.lib.parent)
        cls.defined = re.search(r'#define AW_WAYPOINT_LIST_PAGE (\d+)', code('aw_route_rules.h'))
        cls.page = int(cls.defined.group(1)) if cls.defined else 20   # held by test_the_console_is_read_from_its_source
        console = code('console.c')
        cls.textsize = int(re.search(r'#define\s+CON_TEXTSIZE\s+(\d+)', console).group(1))
        cls.console = console

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def readable(self, width):
        """the rows of the console's buffer the view can be scrolled back over at WIDTH columns: con_totallines
        (CON_TEXTSIZE / width) less 3, as Con_ScrollMax and Con_DrawConsole draw them"""
        return self.textsize // width - 3

    def listed(self, index, *words):
        self.assertEqual(self.built.returncode, 0, self.built.stdout + self.built.stderr)
        ran = subprocess.run([str(self.exe), '--list', str(index)] + list(words), capture_output=True, text=True,
                             timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        return ran.stdout.splitlines()

    def fits(self, out, words, what):
        """the page OUT as the console gets it after its typed line: within the buffer at 38 and 78 columns"""
        said = ']dbg goto waypoint list %s\n' % ' '.join(words) + ''.join(line + '\n' for line in out)
        self.assertLess(len(said), self.textsize, what)
        for width in (38, 78):
            self.assertLessEqual(console_rows(said, width), self.readable(width), '%s at %d columns' % (what, width))

    @staticmethod
    def ids(out):
        return [m.group(1) for m in map(ROUTE_LINE.match, out) if m]

    def test_the_console_is_read_from_its_source(self):
        """the buffer's size, its rows and how far the view scrolls back, as the tests above count them; the page's
        size is the engine's own"""
        self.assertIsNotNone(self.defined, 'aw_route_rules.h defines no AW_WAYPOINT_LIST_PAGE')
        self.assertEqual(self.page, 20)
        self.assertEqual(self.textsize, 16384)
        self.assertIn('width=vid.width/AW_ConsoleCharWidth()-2;', self.console)   # 38 columns at 320, 78 at 640
        self.assertIn('con_linewidth=width;con_totallines=CON_TEXTSIZE/width;', self.console)
        self.assertIn('int n=con_totallines-con_vislines/AW_ConsoleCharHeight()-1;', self.console)
        self.assertIn('rows = lines/AW_ConsoleCharHeight()-2;', self.console)
        self.assertEqual((self.readable(38), self.readable(78)), (428, 207))
        # the wrap as Con_Print makes it: a word moved whole, a full row ending at its last column
        self.assertEqual(console_rows('a' * 38 + '\n', 38), 2)
        self.assertEqual(console_rows('aaaa bbbb\n', 8), 2)
        self.assertEqual(console_rows('abc\ndef\n', 38), 2)

    def test_every_route_is_reached_through_the_pages(self):
        rows = self.rows
        self.assertGreaterEqual(len(rows), 239)   # the full library (MAP-ROUTES-IN-PUBLIC-REPO-77)
        self.assertEqual(wi.check(self.lib.parent), [])
        pages = -(-len(rows) // self.page)
        bare = self.listed(self.lib)
        self.assertEqual(bare, self.listed(self.lib, '1'))
        self.assertEqual(bare[0], 'goto: waypoint list: %s (the game folder):' % self.lib)
        self.assertEqual(bare[-2], 'goto: waypoint list: %d routes' % len(rows))
        self.assertEqual(bare[-1], 'goto: waypoint list: routes 1 to %d of %d, page 1 of %d (%d a page); the next: dbg '
                         'goto waypoint list 2; only the routes that hold a word: dbg goto waypoint list WORD [N]'
                         % (self.page, len(rows), pages, self.page))
        seen = []
        for n in range(1, pages + 1):
            out = self.listed(self.lib, str(n))
            got = self.ids(out)
            self.assertEqual(len(out), len(got) + 3, n)   # the index's line, its count and the page's line
            self.assertEqual(len(got), min(self.page, len(rows) - (n - 1) * self.page), n)
            self.fits(out, [str(n)], 'page %d' % n)
            self.assertIn('page %d of %d' % (n, pages), out[-1])
            self.assertTrue(out[-1].endswith('; the next: dbg goto waypoint list %d; only the routes that hold a word: '
                                             'dbg goto waypoint list WORD [N]' % (n + 1) if n < pages else
                                             '; the last page; only the routes that hold a word: dbg goto waypoint '
                                             'list WORD [N]'), out[-1])
            seen += got
        self.assertEqual(seen, [r['id'] for r in rows])   # every route once, in the index's order
        # the route lines are the old list's, word for word
        for r, line in zip(rows[:self.page], bare[1:]):
            self.assertEqual(line, 'goto: waypoint list: %s %s "%s"%s%s%s' % (
                r['id'], r['file'], r['title'], ', from %s' % r['from'] if r['from'] else '',
                ' to %s' % r['to'] if r['to'] else '', ', replaces %s' % r['replaces'] if r['replaces'] else ''))
        # what the pages are for: the whole index said at once does not fit (1053 rows at 38 columns in v0.0.77)
        whole = ''.join(l + '\n' for n in range(1, pages + 1) for l in self.listed(self.lib, str(n)) if ROUTE_LINE.match(l))
        self.assertGreater(console_rows(whole, 38), self.readable(38))
        past = self.listed(self.lib, str(pages + 1))
        self.assertEqual(self.ids(past), [])
        self.assertEqual(past[-1], 'goto: waypoint list: page %d is past the last: %d routes, %d pages of %d; the last: '
                         'dbg goto waypoint list %d' % (pages + 1, len(rows), pages, self.page, pages))

    def test_a_filter_keeps_and_pages_its_own_routes(self):
        rows = self.rows
        for typed in (['balmora'], ['Ashlands'], ['seyda', 'neen'], ['seyda neen'], ['ALD-RUHN'],
                      ['west gash region'], ['to_caius'], ['alternative 2']):
            word = ' '.join(typed)
            want = [r['id'] for r in rows if places_hold(r, word)]
            self.assertTrue(want, word)
            pages = -(-len(want) // self.page)
            got, args = [], list(typed)
            for n in range(1, pages + 1):
                out = self.listed(self.lib, *args)
                ids = self.ids(out)
                self.assertLessEqual(len(ids), self.page, word)
                self.fits(out, args, '%s page %d' % (word, n))
                got += ids
                last = out[-1]
                self.assertIn(' holding "%s" (of %d in the index), page %d of %d (%d a page)'
                              % (word, len(rows), n, pages, self.page), last)
                self.assertNotIn('only the routes that hold a word', last)
                if n == pages:
                    self.assertTrue(last.endswith('; the last page'), last)
                    break
                # the next page by the command the line names, typed as it is written
                nxt = re.search(r'; the next: dbg goto waypoint list (.+)$', last).group(1)
                args = shlex.split(nxt)
                self.assertEqual(args, [word, str(n + 1)])
            self.assertEqual(got, want, word)
        # the words typed apart or as one quoted word are the same filter; a number last is the page, not a word
        self.assertEqual(self.listed(self.lib, 'seyda', 'neen'), self.listed(self.lib, 'seyda neen'))
        two = [r['id'] for r in rows if places_hold(r, 'alternative')][self.page:2 * self.page]
        self.assertEqual(self.ids(self.listed(self.lib, 'alternative', '2')), two)
        # the places passed are the description's "through" part only: a word only elsewhere in it keeps nothing
        self.assertTrue(any('game units' in r['description'] for r in rows))
        self.assertFalse(any(places_hold(r, 'game units') for r in rows))
        self.assertEqual(self.ids(self.listed(self.lib, 'game units')), [])
        # and a word of many descriptions that one route's title holds keeps that route alone
        self.assertGreater(sum('signpost' in r['description'] for r in rows), 1)
        self.assertEqual(self.ids(self.listed(self.lib, 'signpost')),
                         [r['id'] for r in rows if r['file'] == 'signpost_to_caius.awpoint'])
        # a region's name keeps the routes that cross it, also those whose title, ends and file do not name it (the
        # pages of 'west gash region' above reached every one of them)
        crossing = [r['id'] for r in rows if places_hold(r, 'west gash region') and
                    not any('west gash region' in r[k].lower() for k in ('title', 'from', 'to', 'file'))]
        self.assertTrue(crossing)

    def test_a_filter_that_matches_nothing_says_so(self):
        for words in (['zzqxv'], ['zzqxv', '3'], ['no such place']):
            out = self.listed(self.lib, *words)
            self.assertEqual(self.ids(out), [], words)
            self.assertEqual(len(out), 3, out)
            self.assertEqual(out[-1], 'goto: waypoint list: no route holds "%s" in its title, its ends, its file\'s '
                             'name or the places it passes (of %d in the index); dbg goto waypoint list: every route, '
                             '%d a page' % (words[0], len(self.rows), self.page))

    def test_the_words_it_refuses(self):
        for words, why in ((['0'], 'page 0: the first page is 1'), (['balmora', '00'], 'page 00: the first page is 1'),
                           (['123456'], 'page 123456: a page is a number of 1 to 5 digits'),
                           (['x' * 81], 'the words to look for are longer than 80 characters'),
                           (['x' * 40, 'y' * 40], 'the words to look for are longer than 80 characters')):
            self.assertEqual(self.listed(self.lib, *words), ['goto: waypoint list: refused: %s' % why], words)
        self.assertEqual(len(self.ids(self.listed(self.lib, 'x' * 39, 'y' * 40))), 0)   # 80 with its space: taken
        self.assertEqual(len(self.ids(self.listed(self.lib, '99999'))), 0)
        one = self.tmp / 'one'
        one.mkdir(exist_ok=True)
        (one / 'index.txt').write_bytes(b'# awpoint index v1\nr001\ta_to_b.awpoint\tA to B\tA\tB\t\t\n')
        self.assertEqual(self.listed(one / 'index.txt')[1:], [
            'goto: waypoint list: r001 a_to_b.awpoint "A to B", from A to B', 'goto: waypoint list: 1 route',
            'goto: waypoint list: route 1 of 1, page 1 of 1 (%d a page); the last page; only the routes that hold a '
            'word: dbg goto waypoint list WORD [N]' % self.page])
        (one / 'index.txt').write_bytes(b'# awpoint index v1\n# nothing yet\n')
        self.assertEqual(self.listed(one / 'index.txt')[1:], ['goto: waypoint list: 0 routes',
                                                              'goto: waypoint list: the index holds no route'])

    def test_a_page_of_any_index_fits(self):
        """the route line is bounded by what the index allows each field (id 7, file 30, title 80 and "...", from and
        to 64, replaces 7: 302 characters with its "goto: waypoint list: "), so a page of the longest lines, of the
        words that waste the most of each row at 38 columns (one length, or two whose sum just misses a row), fits"""
        folder = self.tmp / 'long'
        folder.mkdir(exist_ok=True)
        worst = []
        for a in range(1, 39):
            for b in sorted({a, 37 - a, 38 - a} - {0}):
                def text(n, words=('w' * a, 'v' * b)):
                    out = ''
                    while len(out) < n:
                        out += words[len(out.split()) % 2] + ' '
                    return out[:n].rstrip()
                lines = [wi.HEADER] + ['r%06d\t%s.awpoint\t%s\t%s\t%s\tr%06d\tx' % (
                    k, text(60).replace(' ', '_'), text(200), text(70), text(70), k) for k in range(1, 26)]
                (folder / 'index.txt').write_bytes(('\n'.join(lines) + '\n').encode('ascii'))
                out = self.listed(folder / 'index.txt')
                self.assertEqual(len(self.ids(out)), self.page)
                routes = out[1:-2]
                self.assertLessEqual(max(len(l) for l in routes), 302)
                self.assertLessEqual(max(console_rows(l + '\n', 38) for l in routes), 17, (a, b))
                self.fits(out, [], 'words of %d and %d' % (a, b))
                worst.append(console_rows(''.join(l + '\n' for l in out), 38))
        self.assertLessEqual(max(worst), self.readable(38))
        # the title cut at 80 says so; a field of the right length is said whole
        (folder / 'index.txt').write_bytes(('%s\nr001\ta.awpoint\t%s\t%s\t\t\t\nr002\tb.awpoint\t%s\t\t\t\t\n' % (
            wi.HEADER, 'T' * 81, 'F' * 64, 'U' * 80)).encode('ascii'))
        self.assertEqual(self.listed(folder / 'index.txt')[1:3], [
            'goto: waypoint list: r001 a.awpoint "%s...", from %s' % ('T' * 80, 'F' * 64),
            'goto: waypoint list: r002 b.awpoint "%s"' % ('U' * 80)])

    def test_the_engine_lists_by_the_same_rules(self):
        """wp_list (aw_interact.c) and the check's --list read the index and say its lines by the same calls; the
        command, its help in the game and the catalogue's row name the words and the page"""
        src = code('aw_interact.c')
        lst = function(src, 'static void wp_list(int n,char **words){')
        call = 'if(AW_WaypointListRoute(field,cut,filter,page,&matched,said,sizeof(said)))'
        self.assertIn('if(!AW_WaypointListArgs(n,words,filter,&page,why,sizeof(why))){say("goto: waypoint list: '
                      'refused: %s",why);return;}', lst)
        self.assertIn(call + 'say("goto: waypoint list: %s",said);', lst)
        self.assertIn('AW_WaypointListEnd(all,matched,page,filter,said,sizeof(said));', lst)
        self.assertIn('while(wp_index_next(f,line,sizeof(line),field,&cut)>=0){', lst)
        self.assertNotIn('%.160s', lst)   # the route's line is the rules' own, not written here again
        check = function((ROOT / 'tests' / 'aga_awpoint_check.c').read_text(encoding='latin-1'),
                         'static void list_lines(const char *path,int n,char **words)')
        self.assertIn(call + 'printf("goto: waypoint list: %s\\n",said);', check)
        self.assertIn('AW_WaypointListEnd(routes,matched,page,filter,said,sizeof(said));', check)
        cmd = function(src, 'static void waypoint_command(void){')
        self.assertIn('if(n>=2 && !Q_strcasecmp(words[1],(char *)"list")){wp_list(n-2,words+2);return;}', cmd)
        self.assertIn('dbg goto waypoint list [WORD ...] [N]: the route index, %d routes a page',
                      function(src, 'static void usage(int use){'))
        row = [l for l in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
               if l.startswith('PLAYTESTING|goto waypoint|')]
        self.assertEqual(len(row), 1)
        self.assertIn('list [WORD ...] [N]', row[0])
        self.assertIn('%d a page' % self.page, row[0])
        for page in ('WAYPOINT_PATHS.md', 'TOOLKIT_MAP.md', 'AMIWIND_CONSOLE_COMMANDS.md'):
            self.assertIn('dbg goto waypoint list [WORD ...] [N]', (ROOT / 'docs' / page).read_text(encoding='utf-8'))


ALTERNATIVE_N = re.compile(r' \(alternative ([0-9]+)\)$')


CUT_MIN = 4   # a word cut to fit a name keeps at least its first 4 letters (tools/public_routes.py CUT_MIN)


def name_says_its_places(name_from, name_to, title, name):
    """True when a library file NAME's FROM_to_TO (its FROM and TO as place words, waypoint_presets.library) says its
    title's places: each side's words are words of that place of the title, at least one each, and NAME is a file
    name of the game disk (wi.FILE: its stem at most wi.STEM_MAX characters). Two cases added in v0.0.77 for the
    public routes (tools/public_routes.py name_keeps_rule):
    - a title that ends " (alternative N)" ends its name with _N, that same N, always, and only such a title has its
      last word N of TO passed over: a second route between the same two places has no other words to be named by,
      and without its _N it would bear its plain title's name;
    - when the title's places have no name of whole words within the stem's 22 characters (wi.STEM_MAX: classic FFS
      holds a file name of at most 30 characters, less the 8 of ".awpoint"; the shortest word of each end, "_to_" and
      the _N), and only then, each word of the name may be the start, at least CUT_MIN letters, of a word of its place
      ("falensara_to_falensara" for Falensarano to Falensarano, whose whole-word name has 26). Decided from the title
      alone."""
    tf, tt = wp.title_places(title)
    if not (tf and tt) or not wi.FILE.match(name):
        return False
    to, suffix = name_to.split(), ''
    alt = ALTERNATIVE_N.search(title)
    if alt:
        if len(to) < 2 or to[-1] != alt.group(1):
            return False   # an alternative's name ends with its own _N
        to, suffix = to[:-1], '_' + alt.group(1)
    frm, fw, tw = name_from.split(), tf.split(), tt.split()
    if not (frm and to):
        return False
    if set(frm) <= set(fw) and set(to) <= set(tw):
        return True
    if min(map(len, fw)) + len('_to_') + min(map(len, tw)) + len(suffix) <= wi.STEM_MAX:
        return False   # a name of whole words fits: no word is cut
    return all(len(p) >= CUT_MIN and any(w.startswith(p) for w in ws) for ps, ws in ((frm, fw), (to, tw)) for p in ps)


class Library(unittest.TestCase):
    def test_the_library_checks(self):
        self.assertEqual(wp.problems(ROOT), [])
        names = [f['name'] for f in wp.library(ROOT)]
        for n in ('seyda_neen_to_pelagiad.awpoint', 'pelagiad_to_moonmoth.awpoint',
                  'moonmoth_to_balmora.awpoint',
                  # the routes the maintainer drew on the Toolkit's map page
                  'seyda_to_pelagiad.awpoint', 'seyda_neen_to_moonmoth.awpoint', 'seyda_neen_to_caius.awpoint',
                  'strider_port_to_caius.awpoint', 'balmora_hills_to_caius.awpoint'):
            self.assertIn(n, names)
        for f in wp.library(ROOT):
            self.assertTrue(f['title'], f['name'])
            # a FROM_to_TO name is its title's places, each cut to fit the game disk's 30 characters at most; a route
            # titled "... (alternative N)" ends its name with _N, that same N (name_says_its_places)
            self.assertTrue(name_says_its_places(f['from'], f['to'], f['title'], f['name']), (f['name'], f['title']))
            self.assertNotIn('\r', f['path'].read_text(encoding='ascii'))
        # the opening rung's road points, as its macro names them, and no game data: coordinates and words only. Since
        # v0.0.77 (WALK-WEDGED-BALMORA-CAIUS-77) its leg 9 walks a file of the library, whose points count as its own,
        # and so do those of a file it replaces (balmora_east_to_caius, r010, walked up to v0.0.77, which
        # moonmoth_to_caius holds; since v0.0.78 leg 9 walks its revision, signpost_to_caius);
        # a route a later line of the index replaces stays as it was drawn (moonmoth_to_balmora, r003, whose leg 9 went
        # over the hillside above Balmora: its revision is moonmoth_to_caius, r011)
        rung = (ROOT / 'tests/macros/quests/main/opening_seyda_to_caius.awdbg').read_text(encoding='utf-8')
        named = {tuple(int(v) for v in m.groups()) for m in re.finditer(
            r'call quests/main/seg_road_point (-?\d+) (-?\d+) (-?\d+)', rung)}
        walked = re.findall(r'^call quests/main/seg_waypoint ([a-z0-9_]+) "run path"$', rung, re.M)
        self.assertEqual(walked, ['signpost_to_caius'])
        rows = wi.read(ROOT / wp.FOLDER)
        replaced = {r['replaces'] for r in rows if r['replaces']}
        ids = {r['file']: r['id'] for r in rows}
        files = {r['id']: r['file'] for r in rows}
        before = [files[r['replaces']] for r in rows if r['file'] == 'signpost_to_caius.awpoint']
        self.assertEqual(before, ['balmora_east_to_caius.awpoint'])
        for n in [w + awpoint.EXT for w in walked] + before:
            named |= set(awpoint.read_file(ROOT / wp.FOLDER / n).points)
        self.assertEqual((ids['moonmoth_to_balmora.awpoint'], ids['moonmoth_to_caius.awpoint']), ('r003', 'r011'))
        self.assertIn('r003', replaced)
        mine = []
        for f in wp.library(ROOT):
            if 'from the macro\'s road points' in f['title'] and ids[f['name']] not in replaced:
                pts = awpoint.read_file(f['path']).points
                self.assertTrue(set(pts) <= named, f['name'])
                mine.append(f['name'])
        self.assertEqual(mine, ['moonmoth_to_caius.awpoint', 'pelagiad_to_moonmoth.awpoint',
                                'seyda_neen_to_pelagiad.awpoint'])
        # no route of the library that no line replaces goes over the hillside above Balmora (global -15920 -17296 1129)
        for f in wp.library(ROOT):
            if ids[f['name']] not in replaced:
                self.assertNotIn((-15920, -17296, 1129), awpoint.read_file(f['path']).points, f['name'])

    def test_the_name_rule_takes_an_alternative_number_and_a_needed_cut_only(self):
        # the two cases the rule gained (v0.0.77, the public routes of tools/public_routes.py): a second route between
        # the same two places ends its name with its title's alternative number; and only when no name of whole words
        # fits the 22 characters are the words cut, each to a start of at least 4 letters (name_says_its_places)
        def parsed(name):
            m = wp.PLACES.match(name)
            return wp.place_words(m.group('from')), wp.place_words(m.group('to'))
        for name, title in (('balmora_to_balmora_2.awpoint', 'Balmora to Balmora (alternative 2)'),
                            ('ghostgate_to_dagoth_3.awpoint', 'Ghostgate to Dagoth Ur (alternative 3)'),
                            ('seyda_to_pelagiad.awpoint', 'Seyda Neen to Pelagiad'),
                            # no whole-word name fits (26 and, with its _2, 23 characters): the words are cut
                            ('falensara_to_falensara.awpoint', 'Falensarano to Falensarano'),
                            ('zergonipa_to_bthuand_2.awpoint', 'Zergonipal to Bthuand (alternative 2)')):
            self.assertTrue(name_says_its_places(*parsed(name), title, name), name)
        for name, title in (('balmora_to_balmora_3.awpoint', 'Balmora to Balmora (alternative 2)'),   # not its N
                            ('balmora_to_balmora.awpoint', 'Balmora to Balmora (alternative 2)'),   # without its _2
                            ('ghostgate_to_dagoth_ur.awpoint', 'Ghostgate to Dagoth Ur (alternative 3)'),   # its plain's
                            # its places' whole words with its _3, 24 characters before .awpoint: over the 22
                            ('ghostgate_to_dagoth_ur_3.awpoint', 'Ghostgate to Dagoth Ur (alternative 3)'),
                            ('seyda_neen_to_balmora_ghostgate.awpoint', 'Seyda Neen to Balmora Ghostgate'),   # 31
                            ('balmora_to_balmora_2.awpoint', 'Balmora to Balmora'),        # no alternative at all
                            ('ahanibi_malmus_egg_min.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),  # no _to_
                            ('ahanibi_egg_min_to_kogoruhn.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),  # cut word
                            ('ahan_to_kogoruhn.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),  # cut, whole fits
                            ('zergonipa_to_bthuand.awpoint', 'Zergonipal to Bthuand'),    # cut, whole fits (21)
                            ('fal_to_falensara.awpoint', 'Falensarano to Falensarano'),   # a piece under 4 letters
                            ('ensara_to_falensara.awpoint', 'Falensarano to Falensarano'),  # not a word's start
                            ('balmora_to_2.awpoint', 'Balmora to Balmora (alternative 2)')):   # the number alone
            m = wp.PLACES.match(name)
            self.assertFalse(m and name_says_its_places(*parsed(name), title, name), name)
        # the library's files that are not public routes keep the rule as it was before the case was added
        for f in wp.library(ROOT):
            if b'\n# public route: ' in f['path'].read_bytes():
                continue
            tf, tt = wp.title_places(f['title'])
            for mine, its in ((f['from'], tf), (f['to'], tt)):
                self.assertTrue(mine and set(mine.split()) <= set(its.split()), (f['name'], mine, its))

    def test_a_bad_file_is_refused_by_the_check(self):
        root = Path(tempfile.mkdtemp(prefix='wpcheck-'))
        self.addCleanup(shutil.rmtree, root, True)
        folder = root / wp.FOLDER
        folder.mkdir(parents=True)
        (folder / 'a_to_b.awpoint').write_text(GOOD, encoding='ascii', newline='\n')
        self.assertEqual(wp.problems(root), ['%s/a_to_b.awpoint has no line in index.txt (tools/waypoint_presets.py '
                                             'add NAME writes a file\'s line)' % wp.FOLDER])
        row = wp.add(root, 'a_to_b')
        self.assertEqual((row['id'], row['file'], row['title'], row['from'], row['to'], row['replaces']),
                         ('r001', 'a_to_b.awpoint', 'A to B using the road', 'A', 'B', ''))
        self.assertEqual(wp.problems(root), [])
        with self.assertRaisesRegex(ValueError, 'has a line in the index already'):
            wp.add(root, 'a_to_b.awpoint')
        with self.assertRaisesRegex(ValueError, 'not a file of'):
            wp.add(root, 'no_such')
        for name, text, said in (
                ('Upper_to_B.awpoint', GOOD, 'is named by lower-case words'),
                ('a-to-f.awpoint', GOOD, 'is named by lower-case words'),
                ('abcdefghijk_to_lmnopqrstu.awpoint', GOOD, 'at most 30 characters'),
                ('a_to_c.awpoint', GOOD.replace('TITLE A to B', 'TITLE ' + 'x' * 81), 'longer than 80'),
                ('a_to_d.awpoint', GOOD.replace('# drawn by: a test\n', ''), 'drawn by: missing'),
                ('a_to_e.awpoint', GOOD.replace('\n', '\r\n'), 'LF only'),
                ('notes.txt', GOOD, 'not a waypoint file')):
            (folder / name).write_bytes(text.encode('ascii'))
            got = '\n'.join(wp.problems(root))
            self.assertIn(said, got, name)
            (folder / name).rename(root / name)

    def test_the_macro_library_reads_the_folder_apart(self):
        lib = ml.Library(ROOT)
        self.assertFalse([n for n in lib.entries if n.startswith('waypoints/')])
        src = (ROOT / 'tools' / 'macro_library.py').read_text(encoding='utf-8')
        self.assertIn('errors += _waypoints().problems(self.root)', src)
        self.assertIn('out[wp.README] = wp.render_readme(', src)

    def test_seg_waypoint_walks_on_from_the_failed_point(self):
        lib = ml.Library(ROOT)
        e = lib.get('quests/main/seg_waypoint')
        self.assertEqual(e['errors'], [])
        self.assertEqual((e['header']['args'], e['header']['kind']), (['FILE', 'HOW'], 'waypoint-assisted'))
        body = [s['text'] for s in e['steps']]
        self.assertEqual(body[0], 'dbg goto waypoint $1 $2')
        # HOW is the walk's words, whole or a stretch; the resume has no "from" and no "to": the game keeps both
        self.assertIn('dbg goto waypoint $1 run path resume', body)
        self.assertIn('dbg fightallhostiles once', body)
        self.assertLess(body.index('dbg fightallhostiles once'), body.index('dbg goto waypoint $1 run path resume'))
        self.assertFalse([s for s in body if re.search(r'\b(tp|teleport|coc)\b', s)])

    def test_seg_waypoint_resumes_only_a_walk_that_began(self):
        # a resume with nothing kept walks the whole file from its first point, its USE lines too (docs/WAYPOINT_PATHS.md
        # "resume"): so the words of a walk that can be resumed are asked for after every failed one, right after its
        # done line, before any resume; a refusal's line ("nothing walked") has none of them
        body = [s['text'] for s in ml.Library(ROOT).get('quests/main/seg_waypoint')['steps']]
        self.assertEqual(body, [
            'dbg goto waypoint $1 $2', 'waitfor line "goto: done" timeout 1800', 'if line "goto: done: failed"',
            'assert line "resume walks"', 'until line "goto: done: reached" tries 8',
            # (since v0.0.79) someone who stopped the player to talk is said goodbye to first
            'if screen dialogue', 'dbg autodialogue guided goodbye', 'waitfor line "Autodialogue: done" timeout 120', 'end',
            'if hostile',
            'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300', 'end',
            'dbg goto waypoint $1 run path resume', 'waitfor line "goto: done" timeout 1800',
            'if line "goto: done: failed"', 'assert line "resume walks"', 'end', 'end', 'end'])
        src = (ROOT / 'engine/aga/src/aw_interact.c').read_text(encoding='latin-1')
        said = [x for x in re.findall(r'"((?:[^"\\]|\\.)*)"', re.sub(r'"\s*\n\s*"', '', src)) if 'goto: done: failed' in x]
        refused = [x for x in said if x.endswith('nothing walked\\n') or 'nothing walked' in x]
        self.assertTrue(refused)
        self.assertFalse([x for x in refused if 'resume walks' in x])


def try_row(entry, version, date, run, walks, time='00:00'):
    return {'entry': entry, 'version': version, 'date': date, 'time': time, 'run': run, 'build': 'build ' + version,
            'commit': 'c' * 10, 'result': 'PASS', 'waypoints': walks}


def walk(f, outcome, point=None, sha=None):
    return {'file': f['rel'], 'sha256': f['sha256'] if sha is None else sha, 'fnv1a': f['fnv1a'],
            'bytes': f['bytes'], 'points': f['points'], 'outcome': outcome, 'point': point, 'walks': 1}


class Shipped(unittest.TestCase):
    """Every waypoint file of the library ships in the image (awdbg/waypoints/, with the route index), checked by the
    image step: a file that does not read or a name over the game disk's 30 characters stops the build."""

    def test_the_catalogue_carries_every_file(self):
        lib = ml.CatalogueLibrary(ROOT)
        _, files = ml.catalogue(lib)
        shipped = {rel for rel, _ in files if rel.startswith('waypoints/')}
        want = {'waypoints/' + p.name for p in (ROOT / wp.FOLDER).glob('*.awpoint')}
        if (ROOT / wp.FOLDER / 'index.txt').is_file():
            want.add('waypoints/index.txt')
        self.assertGreaterEqual(len(want), 3)
        self.assertEqual(shipped, want)
        self.assertFalse([e for e in ml.catalogue_problems(lib) if 'waypoints/' in e])
        for rel, _ in files:   # the stored names fit the game disk
            self.assertLessEqual(len(ml.image_name(rel).rpartition('/')[2]), 30, rel)

    def test_a_bad_file_stops_the_image_step(self):
        tmp = Path(tempfile.mkdtemp(prefix='wpship-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / 'waypoints').mkdir()
        (tmp / 'waypoints' / 'a_to_b.awpoint').write_text(GOOD, encoding='ascii', newline='\n')
        lib = ml.CatalogueLibrary(ROOT, library=tmp)
        self.assertTrue(any('a_to_b.awpoint has no line in index.txt' in e for e in ml.catalogue_problems(lib)))
        wi.add(tmp / 'waypoints', 'a_to_b.awpoint', 'A to B', 'A', 'B')
        self.assertEqual(ml.catalogue_problems(lib), [])
        self.assertEqual([r for r, _ in ml.catalogue(lib)[1]], ['waypoints/a_to_b.awpoint', 'waypoints/index.txt'])
        (tmp / 'waypoints' / 'b_to_c.awpoint').write_text(GOOD.replace('EXTERIOR', 'EXTERIOR\nFOLLOWGROUND off'),
                                                         encoding='ascii', newline='\n')
        (tmp / 'waypoints' / 'a_very_long_route_name_x.awpoint').write_text(GOOD, encoding='ascii', newline='\n')
        errs = ml.catalogue_problems(ml.CatalogueLibrary(ROOT, library=tmp))
        self.assertTrue(any('b_to_c.awpoint: line 7: FOLLOWGROUND off' in e for e in errs), errs)
        self.assertTrue(any('a_very_long_route_name_x.awpoint: a waypoint file is named by' in e for e in errs), errs)
        import build_aga
        real = ml.CatalogueLibrary
        ml.CatalogueLibrary = lambda root: real(root, library=tmp)
        self.addCleanup(setattr, ml, 'CatalogueLibrary', real)
        with self.assertRaises(ValueError) as cm:
            build_aga.stage_script_catalogue(tmp / 'id1')
        self.assertIn('do not check', str(cm.exception))
        self.assertFalse((tmp / 'id1').exists())

    def test_a_try_session_walks_one_file(self):
        text, start = wp.try_session(ROOT, 'seyda_neen_to_pelagiad', 'map seyda')
        raw = (ROOT / wp.FOLDER / 'seyda_neen_to_pelagiad.awpoint').read_text(encoding='ascii')
        lines = text.split('\n')
        self.assertEqual(start, 'seyda')
        at = lines.index('awpoint waypoints/seyda_neen_to_pelagiad %d' % raw.count('\n'))
        self.assertEqual('\n'.join(lines[at + 1:at + 1 + raw.count('\n')]) + '\n', raw)
        # the done line waited for by the harness's own console wait from a mark (a session's top-level "waitfor" is
        # the state wait, which read "goto:" as its seconds: ROUTE-WALK-SESSION-WAITFOR-77, tests/test_route_walks.py
        # SessionGrammar runs each step through the probe's own split)
        self.assertEqual(lines[at + 1 + raw.count('\n'):], ['until loaded 180',
                                                           'cmd dbg writemap on seyda_neen_to_pelagiad',
                                                           'mark',
                                                           'cmd dbg goto waypoint seyda_neen_to_pelagiad run path',
                                                           'saw 1800 goto: done',
                                                           'cmd dbg writemap off', ''])
        # a start no save stands at: a setup teleport to the route's start after the start, said in the head, before
        # the trail and the walk (which never teleports)
        placed = wp.try_session(ROOT, 'seyda_neen_to_caius', 'map seyda', place=('-11931', '-73397', '37'))[0]
        placed = placed.split('\n')
        at = placed.index('until loaded 180')
        self.assertEqual(placed[at + 1:at + 4], ['cmd dbg tp -11931 -73397 37', 'until loaded 120',
                                                 'cmd dbg writemap on seyda_neen_to_caius'])
        self.assertIn('then dbg tp -11931 -73397 37 to the route\'s start: a setup step, not part of the walk',
                      '\n'.join(placed[:placed.index('awpoint waypoints/seyda_neen_to_caius %d' % (
                          (ROOT / wp.FOLDER / 'seyda_neen_to_caius.awpoint').read_text(encoding='ascii').count('\n')))]))
        for bad in (('1', '2'), ('a', 'b', 'c'), ('12345678', '0', '0')):
            with self.assertRaises(ValueError):
                wp.try_session(ROOT, 'seyda_neen_to_caius', 'map seyda', place=bad)
        walk = wp.try_session(ROOT, ROOT / wp.FOLDER / 'examples' / 'full.awpoint', None, how='walk', path=False)[0]
        self.assertIn('cmd dbg goto waypoint full walk\n', walk)
        for bad in (('title',), ('save x from y',), ('nowhere',)):
            with self.assertRaises((ValueError, ml.MacroError)):
                wp.try_session(ROOT, 'seyda_neen_to_pelagiad', bad[0])
        with self.assertRaises(ValueError):
            wp.try_session(ROOT, ROOT / wp.FOLDER / 'examples' / 'refused_followground_off.awpoint')
        with self.assertRaises(ValueError):
            wp.try_session(ROOT, 'no_such_route')
        # the session's lines are the harness's own verbs
        smoke = (ROOT / 'tools' / 'engine_smoke.py').read_text(encoding='utf-8')
        verbs = re.search(r"^LIVE_VERBS='\^\(([a-z|]+)\)", smoke, re.M).group(1).split('|')
        for verb in ('awpoint', 'until', 'waitfor', 'cmd'):
            self.assertIn(verb, verbs)
        self.assertIn('awpoint\\ *) set -- ${line#awpoint }; awdbg_file', smoke)


class Status(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='wpstatus-'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.folder = self.root / wp.FOLDER
        self.folder.mkdir(parents=True)
        (self.folder / 'a_to_b.awpoint').write_text(GOOD, encoding='ascii', newline='\n')
        (self.folder / 'b_to_c.awpoint').write_text(GOOD.replace('A to B', 'B to C').replace('# from: A', '# from: B')
                                                    .replace('# to: B', '# to: C'), encoding='ascii', newline='\n')

    def files(self):
        return {f['name']: f for f in wp.library(self.root)}

    def test_a_run_that_reached_the_end_verifies_its_file(self):
        f = self.files()
        rows = [try_row('quests/x', 'v0.0.77-dev1', '2026-12-26', 'run-1', [walk(f['a_to_b.awpoint'], 'reached')])]
        st = wp.status_of(f.values(), rows)
        self.assertEqual(st['a_to_b.awpoint']['state'], 'verified')
        self.assertEqual((st['a_to_b.awpoint']['version'], st['a_to_b.awpoint']['run']), ('v0.0.77-dev1', 'run-1'))
        self.assertEqual(st['b_to_c.awpoint'], {'state': 'drawn'})
        found = wp.find(self.root, rows, 'A', 'b')
        self.assertEqual([x['name'] for x, _ in found], ['a_to_b.awpoint'])
        self.assertEqual(wp.find(self.root, rows, 'b', 'c'), [])
        self.assertEqual([x['name'] for x, _ in wp.find(self.root, rows, 'B', 'C', any_state=True)], ['b_to_c.awpoint'])

    def test_an_edited_file_is_drawn_again(self):
        f = self.files()
        rows = [try_row('quests/x', 'v0.0.77-dev1', '2026-12-26', 'run-1', [walk(f['a_to_b.awpoint'], 'reached')])]
        (self.folder / 'a_to_b.awpoint').write_text(GOOD.replace('-4 5 -6', '-4 5 -7'), encoding='ascii', newline='\n')
        self.assertEqual(wp.status_of(self.files().values(), rows)['a_to_b.awpoint'], {'state': 'drawn'})
        self.assertEqual(wp.find(self.root, rows, 'a', 'b'), [])

    def test_a_failed_run_records_its_point_and_the_newest_try_decides(self):
        f = self.files()
        a = f['a_to_b.awpoint']
        rows = [try_row('quests/x', 'v0.0.77-dev1', '2026-12-26', 'run-1', [walk(a, 'reached')]),
                try_row('quests/x', 'v0.0.77-dev2', '2026-12-27', 'run-2', [walk(a, 'failed', 2)])]
        st = wp.status_of(f.values(), rows)['a_to_b.awpoint']
        self.assertEqual((st['state'], st['point'], st['run']), ('failed', 2, 'run-2'))
        self.assertIn('failed at point 2', wp.status_words(st))
        # a partial walk and a walk with no copy of its bytes decide nothing
        rows.append(try_row('quests/x', 'v0.0.77-dev3', '2026-12-28', 'run-3', [walk(a, 'partial'),
                                                                                 walk(a, 'reached', sha='')]))
        self.assertEqual(wp.status_of(f.values(), rows)['a_to_b.awpoint']['run'], 'run-2')

    def test_the_table_regenerates_the_same_and_a_hand_edit_is_refused(self):
        f = self.files()
        rows = [try_row('quests/x', 'v0.0.77-dev1', '2026-12-26', 'run-1', [walk(f['a_to_b.awpoint'], 'reached')])]
        line = ml._generated_line(ROOT, wp.FOLDER, None)
        text = wp.render_readme(self.root, rows, line)
        self.assertEqual(text, wp.render_readme(self.root, rows, line))
        self.assertIn('| A | B | A to B using the road ([a_to_b.awpoint](a_to_b.awpoint)) | 2 | verified | '
                      'v0.0.77-dev1, 2026-12-26, run `run-1` (`quests/x`) |', text)
        self.assertIn('| B | C | B to C using the road ([b_to_c.awpoint](b_to_c.awpoint)) | 2 | drawn |  |', text)
        p = self.root / wp.README
        p.write_text(text, encoding='utf-8', newline='\n')
        self.assertEqual(wp.readme_problems(self.root, rows), [])
        p.write_text(text.replace('| drawn |', '| verified |'), encoding='utf-8', newline='\n')
        self.assertIn('edited by hand', wp.readme_problems(self.root, rows)[0])
        p.write_text(text, encoding='utf-8', newline='\n')
        rows.append(try_row('quests/x', 'v0.0.77-dev2', '2026-12-27', 'run-2', [walk(f['b_to_c.awpoint'], 'failed', 1)]))
        self.assertIn('stale', wp.readme_problems(self.root, rows)[0])

    def test_the_real_readme_is_current(self):
        self.assertEqual(wp.readme_problems(ROOT, wp.ledger_rows(ROOT)), [])

    def test_a_walk_row_fits_the_tries_schema(self):
        schema = json.loads((ROOT / ml.TRIES_SCHEMA).read_text(encoding='utf-8'))
        defs = schema['$defs']
        f = self.files()['a_to_b.awpoint']
        self.assertEqual(ml.validate(walk(f, 'failed', 2), defs['walk'], defs, 'walk'), [])
        self.assertEqual(ml.validate(walk(f, 'reached', sha=''), defs['walk'], defs, 'walk'), [])
        self.assertTrue(ml.validate(dict(walk(f, 'reached'), outcome='done'), defs['walk'], defs, 'walk'))
        self.assertTrue(ml.validate(dict(walk(f, 'reached'), file='a_to_b.awpoint'), defs['walk'], defs, 'walk'))
        row = defs['row']
        self.assertEqual(row['properties']['waypoints']['items'], {'$ref': '#/$defs/walk'})
        self.assertNotIn('waypoints', row['required'])   # the tries before it lack it


START = ('goto: route "A to B using the road": %d points from waypoints/a_to_b.awpoint: points %d to %d of its 2%s '
         '(the open world), by run, path, each walked from where the last one ended, 16 read at a time; followground on '
         '(the default); file %d bytes, fnv1a %s')
REACHED = ('goto: done: reached: point -4 5 -6 (walked 40 units in 1 s); at map seyda, Exterior, cell -2,-9 (Bitter '
           'Coast Region / Seyda Neen), local 1 2 3, global -4 5 -6, facing N 000 P:0; waypoint-assisted; route local, '
           'waypoint route "A to B using the road" (a_to_b.awpoint), points %d to %d')
FAILED = ('goto: done: failed: blocked: point 1 2 3; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda '
          'Neen), local 1 2 3, global 1 2 3, facing N 000 P:0; waypoint-assisted; route local, waypoint route "A to B '
          'using the road" (a_to_b.awpoint), points %d to %d, from %d or resume walks on from there')


class Walks(unittest.TestCase):
    def setUp(self):
        self.raw = GOOD.encode('ascii')
        self.size, self.fnv = len(self.raw), '%08x' % awpoint.fnv1a(self.raw)

    def start(self, first, last, rest=''):
        return START % (abs(last - first) + 1, first, last, rest, self.size, self.fnv)

    def test_reached_failed_resumed_and_partial(self):
        lines = [self.start(1, 2), REACHED % (1, 2)]
        self.assertEqual(wp.walks(lines)[('a_to_b', self.size, self.fnv)]['outcome'], 'reached')
        lines = [self.start(1, 2), FAILED % (1, 2, 2)]
        w = wp.walks(lines)[('a_to_b', self.size, self.fnv)]
        self.assertEqual((w['outcome'], w['point']), ('failed', 2))
        lines += ['dbg fightallhostiles once', 'Event: Death (x)', self.start(2, 2, ', resumed where its last walk ended'),
                  REACHED % (2, 2)]
        w = wp.walks(lines)[('a_to_b', self.size, self.fnv)]
        self.assertEqual((w['outcome'], w['point'], w['walks']), ('reached', None, 2))
        for lines in ([self.start(2, 2), REACHED % (2, 2)], [self.start(1, 1), REACHED % (1, 1)],
                      [self.start(2, 1, ', reverse'), REACHED % (2, 1)]):
            self.assertEqual(wp.walks(lines)[('a_to_b', self.size, self.fnv)]['outcome'], 'partial', lines[0])
        # a refused file walks nothing and names no walk
        self.assertEqual(wp.walks(['goto: done: failed: refused: waypoint a_to_b.awpoint: line 3: a control '
                                   'character; nothing walked']), {})

    def test_the_find_counts_with_the_walk(self):
        """A FIND found makes the walk reached (its run row says found); one that failed or was refused makes it
        failed at the last point, and the walk of the FIND alone (resume) reaches it."""
        key = ('a_to_b', self.size, self.fnv)
        find = ', find npc fargoth'
        found = 'goto: find: found: npc fargoth, person fargoth (reference 7): in use reach; at map seyda'
        lines = [self.start(1, 2, ''), found, REACHED % (1, 2) + find]
        w = wp.walks(lines)[key]
        self.assertEqual((w['outcome'], w['point'], w.get('find')), ('reached', None, 'found'))
        again = FAILED.replace(', from %d or resume walks on from there', find + ', its points all reached: resume '
                                                                         'walks the FIND again')
        for bad in ('goto: find: FAILED: npc fargoth: not found: no person fargoth in the scene; at map seyda',
                    'goto: find: REFUSED: npc ref 7: reference 7 (door_x) is a door, not a person; nothing walked; '
                    'at map seyda'):
            lines = [self.start(1, 2), bad, again % (1, 2)]
            w = wp.walks(lines)[key]
            self.assertEqual((w['outcome'], w['point'], w.get('find')), ('failed', 2, 'failed'), bad)
            row = wp.run_walks(lines, None, None)[0]
            self.assertEqual((row['outcome'], row['point'], row['find']), ('failed', 2, 'failed'))
            self.assertEqual(wp.status_words({'state': 'failed', 'point': 2, 'find': 'failed', 'version': 'v1',
                                              'date': 'd', 'run': 'r', 'entry': 'e'}),
                             'failed at its FIND after point 2: v1, d, run r (e)')
            lines += [self.start(2, 2, ', its points all reached by its last walk: its FIND again'), found,
                      REACHED % (2, 2) + find]
            w = wp.walks(lines)[key]
            self.assertEqual((w['outcome'], w['point'], w.get('find'), w['walks']), ('reached', None, 'found', 2))
        # a walk without a FIND names none
        self.assertNotIn('find', wp.run_walks([self.start(1, 2), REACHED % (1, 2)], None, None)[0])
        # the engine's own words, as the reader matches them
        src = code('aw_interact.c')
        self.assertIn('"%s: find: found: %s, %s %s (reference %lu): %s; at %s"', src)
        self.assertIn('"%s: find: FAILED: %s: %s %s; at %s"', src)
        self.assertIn('"goto: find: REFUSED: %s: reference %lu (%s) is a %s, not a %s; nothing walked; at %s"', src)
        joined = re.sub(r'"\s*\n\s*"', '', src)   # a C string split over lines, as one
        self.assertEqual(joined.count('its points all reached: resume walks the FIND again'), 2)

    def test_the_walked_bytes_are_named_by_their_sha256(self):
        run = Path(tempfile.mkdtemp(prefix='wprun-'))
        self.addCleanup(shutil.rmtree, run, True)
        lines = [self.start(1, 2), REACHED % (1, 2)]
        self.assertEqual(wp.run_walks(lines, run, None)[0]['sha256'], '')
        (run / 'awctl/awdbg/waypoints').mkdir(parents=True)
        (run / 'awctl/awdbg/waypoints/a_to_b.awpoint').write_bytes(self.raw)
        got = wp.run_walks(lines, run, None)
        self.assertEqual(got, [{'file': 'waypoints/a_to_b.awpoint', 'sha256': hashlib.sha256(self.raw).hexdigest(),
                                'fnv1a': self.fnv, 'bytes': self.size, 'points': 2, 'outcome': 'reached',
                                'point': None, 'walks': 1}])
        # another file of the same name is not the one walked
        (run / 'awctl/awdbg/waypoints/a_to_b.awpoint').write_bytes(self.raw + b'7 8 9\n')
        self.assertEqual(wp.run_walks(lines, run, None)[0]['sha256'], '')

    def test_the_engine_prints_what_the_reader_reads(self):
        src = code('aw_interact.c')
        cmd = function(src, 'static void waypoint_command(void){')
        self.assertIn('goto: route \\"%s\\": %d points from waypoints/%s" AW_WAYPOINT_EXT ": points %d to %d of '
                      'its %d%s%s (%s), by %s%s, "', cmd)
        self.assertIn('"each walked from where the last one ended, %d read at a time; followground on (%s)%s%s; file %ld '
                      'bytes, "', cmd)
        self.assertIn('"fnv1a %08lx"', cmd)
        self.assertRegex(wp.START.pattern, r'fnv1a')
        fin = function(src, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('", waypoint %s, points %d to %d%s%s%s"', fin)
        self.assertIn('wp.find?", find ":""', fin)
        self.assertIn('", from %d or resume walks on from there"', fin)
        self.assertIn('"resume walks the FIND again"', fin)
        self.assertIn('wp_route()', fin)
        self.assertIn('say("goto: note at point %d of %d: %s",number,wp.total,note);', src)
        self.assertIn('dbg goto waypoint, %s: to point %d of %d', src)
        # the start line as the engine writes it is read by the presets' reader
        line = ('goto: route "A to B": 2 points from waypoints/a_to_b.awpoint: points 1 to 2 of its 2 (the open '
                'world), by run, path, each walked from where the last one ended, 16 read at a time; followground on '
                '(the default); then find npc ref 5; file 60 bytes, fnv1a 0123abcd')
        m = wp.START.match(line)
        self.assertTrue(m)
        self.assertEqual((m.group('stem'), m.group('bytes'), m.group('fnv')), ('a_to_b', '60', '0123abcd'))

    def test_followground_find_swim_and_the_index_in_the_engine(self):
        """The engine's half of FOLLOWGROUND, the FIND, the water's surface and the index, by its source: a waypoint
        point judged at the player's own height (its floor his, never another floor's re-plan), only for a waypoint
        walk; a point under the water walked to at the surface (outdoors 0, a room its own level); the FIND a goto by
        its reference or id with usable, never a teleport, its kind checked, its own found/REFUSED/FAILED line and the
        walk's one done line; resume after a failed FIND walks the FIND alone; followground off refused; the index read
        by id, file name or title (the newest not replaced) and listed."""
        src = code('aw_interact.c')
        cmdf = function(src, 'static void command(int use){')
        self.assertIn('if(ix.spot && next && wp.on && !wp.finding){ix.ground=1;ix.swim=wp.swim;}', cmdf)
        self.assertIn('row.kind!=(wp.find==AW_WAYPOINT_FIND_DOOR?AW_TPI_DOOR:AW_TPI_PERSON)', cmdf)
        self.assertIn('goto: find: REFUSED: %s: reference %lu (%s) is a %s, not a %s; nothing walked; at %s', cmdf)
        spot = function(src, 'static void spot_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('point_credit(p,ground_at(p,ix.aim,level),1,NULL,IX_SPOT_KEY,ground_expect(p,ix.aim)', spot)
        self.assertIn('floor_off=!ix.ground && (', spot)
        far = function(src, 'static int far_at_point(edict_t *p,const float *at,float distance){')
        self.assertIn('point_credit(p,ground_at(p,at,level),1,NULL,IX_SPOT_KEY,ground_expect(p,at)', far)
        self.assertIn('floor_off=!ix.ground && (', far)
        ground = function(src, 'static const float *ground_at(edict_t *p,const float *at,float *out){')
        self.assertIn('out[0]=at[0];out[1]=at[1];out[2]=p->v.origin[2];', ground)
        credit = function(src, 'static int point_credit(edict_t *p,const float *at,int middle,const float *next,int key,')
        self.assertIn('if(ix.ground && key==IX_SPOT_KEY){c->surface=AW_PF_SURF_SAME;', credit)
        nxt = function(src, 'static void route_next(void){')
        self.assertIn('if(wp.on && waypoint_surface(&surface) && at[2]<surface){z=surface;wp.swim=1;}', nxt)
        surf = function(src, 'static int waypoint_surface(float *z){')
        self.assertIn('if(!wp.interior){*z=0;return 1;}', surf)
        self.assertIn('return AW_MwscriptRoomWaterZ(z);', surf)
        self.assertIn('*z=room_water_level*0.25f+room_shift[2];', function(code('aw_mwhost.c'),
                                                                     'int AW_MwscriptRoomWaterZ(float *z){'))
        go = function(src, 'static void wp_find_go(void){')
        self.assertIn('"aw_goto ref %lu %s%s usable"', go)
        self.assertIn('"aw_goto \\"%s\\" %s%s usable"', go)
        self.assertNotIn(' tp', go)
        fin = function(src, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('"%s: find: found: %s, %s %s (reference %lu): %s; at %s"', fin)
        self.assertIn('"%s: find: FAILED: %s: %s %s; at %s"', fin)
        self.assertIn('else if(find_next)wp_find_go();', fin)
        cmd = function(src, 'static void waypoint_command(void){')
        self.assertIn('if(a.ground==2){wp_refused("%s: followground off: not yet: fly legs come later",a.file);return;}', cmd)
        self.assertIn('wp.ground_from=a.ground?2:w.ground?1:0;', cmd)
        self.assertIn('if(wp_failed.find && w.find && first==last)resumed=2;', cmd)
        self.assertIn('if(resumed==2){rt.point=rt.r.points=1;wp_find_go();return;}', cmd)
        self.assertIn('if(n>=2 && !Q_strcasecmp(words[1],(char *)"list")){wp_list(n-2,words+2);return;}', cmd)
        self.assertIn('wp_resolve(a.file,stem,sizeof(stem),here,sizeof(here),why,sizeof(why))', cmd)
        res = function(src, 'static int wp_resolve(const char *word,char *stem,int ssize,char *said,int saidsize,')
        self.assertIn('for(best=0,k=0;k<cands;k++)if(!gone[k] && cand[k]>best)best=cand[k];', res)
        self.assertIn('!cut && !Q_strcasecmp(field[AW_WPI_TITLE],(char *)word)', res)
        status = function(src, 'static void status(void){')
        self.assertIn('"%s: followground on (%s): each point judged where he stands%s"', status)
        self.assertIn('"%s: find: %s after its last point%s"', status)

    def test_use_lines_in_the_engine(self):
        """ROUTE-SWITCH-PRESS-77, the engine's half of USE, by its source: before each point its USE lines, one at a
        time, from the file's own bytes (the offsets the first read kept); each a dbg interact of the switch by its
        reference or id with the walk's way, never a console Activate or a teleport; an activator only; its use
        ending in the lever's move, then a wait until no scripted mover moves (1 s, 10 s at most) before the next USE
        or the point; anything else one done line naming the point, from N and resume; reverse refused."""
        src = code('aw_interact.c')
        nxt = function(src, 'static void route_next(void){')
        self.assertLess(nxt.index('if(wp.on && wp_use_go())return;'), nxt.index('at=rt.r.at[rt.point++]'))
        go = function(src, 'static int wp_use_go(void){')
        self.assertIn('"aw_interact ref %lu %s%s",wp.use_ref,rt.r.how==AW_IX_RUN?"run":"walk"', go)
        self.assertIn('"aw_interact \\"%s\\" %s%s",wp.use_id,rt.r.how==AW_IX_RUN?"run":"walk"', go)
        self.assertIn('wp_use_starting=1;command(1);wp_use_starting=0;', go)
        self.assertIn('AW_WaypointReadBegin(&w);w.stage=2;w.points=1;', go)
        self.assertIn('if(said!=3){', go)
        self.assertIn('"from %d or resume walks on from there%s"', go)
        for word in (' tp', 'Activate', 'AW_Mwscript', 'teleport('):
            self.assertNotIn(word, go)
        cmdf = function(src, 'static void command(int use){')
        self.assertIn('if(next && wp.on && wp.use_run==1 && row.kind!=AW_TPI_ACTIVATOR){', cmdf)
        self.assertIn('is a %s, not an activator; nothing used; at %s', cmdf)
        fin = function(src, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('if(use_run==1 && !strcmp(outcome,"lever moved")){', fin)
        self.assertIn('wp.use_run=2;wp.use_motion=AW_MoverMotion();wp.use_quiet=wp.use_waited=0;', fin)
        self.assertIn('stage(IX_MOVERS);', fin)
        # a USE's run ends as every run does (one cleanup), its proof and teleport said and counted once
        self.assertLess(fin.index('if(use_run)goto ended;'), fin.index('ended:\n    ix.stage=IX_OFF;aw_interact_frame=NULL;'))
        self.assertLess(fin.index('ended:'), fin.index('ix.use=0;ix.teleported=0;'))
        self.assertEqual(fin.count('if(aw_use_gate==use_gate)aw_use_gate=NULL;'), 1)
        self.assertIn('"goto: done: failed: %s: use %s before point %d of %d: %s %s; at %s; %s; route %s"', fin)
        self.assertIn('wp_failed.point=wp_number(rt.point+1);', fin)
        self.assertIn('wp_number(use_run?rt.point+1:rt.point?rt.point:1)', fin)
        movers = function(src, 'static void movers_frame(edict_t *p){')
        self.assertIn('unsigned long m=AW_MoverMotion();', movers)
        self.assertIn('still=wp.use_quiet>=IX_MOVERS_STILL;', movers)
        self.assertIn('if(!still && wp.use_waited<IX_MOVERS_WAIT)return;', movers)
        self.assertTrue(movers.rstrip().endswith('route_next();\n}'), movers[-80:])
        self.assertIn('#define IX_MOVERS_STILL 1.0\n#define IX_MOVERS_WAIT 10.0\n', src)
        self.assertIn('case IX_MOVERS:movers_frame(p);break;', src)
        read = function(src, 'static int wp_read(')
        self.assertIn('else if(said==3 && lo && w->points+1>=lo && w->points+1<=hi){', read)
        self.assertIn('if(!wp.use_n[k])wp.use_at[k]=start;', read)
        cmd = function(src, 'static void waypoint_command(void){')
        self.assertIn('if(step<0 && w.uses_all){', cmd)
        self.assertIn('a route with USE lines is walked the way it was drawn', cmd)
        self.assertIn('"goto: use: %d USE line%s in the file: each switch walked to and used with the use key before the "',
                      cmd)
        self.assertIn('wp.use_run==2?"used, waiting for what it set going to stand still":"walking to it and using it"',
                      function(src, 'static void status(void){'))
        hinged = code('aw_hinged_door.c')
        self.assertIn('unsigned long AW_MoverMotion(void){return mover_motion;}', hinged)
        self.assertEqual(hinged.count('mover_motion++'), 3)       # a shift, a turn, a mover put back at its start
        self.assertIn('unsigned long AW_MoverMotion(void);', (SRC / 'aw_hinged_door.h').read_text(encoding='latin-1'))


class Trail(unittest.TestCase):
    def run_folder(self, lines, report=None):
        run = Path(tempfile.mkdtemp(prefix='trailrun-'))
        self.addCleanup(shutil.rmtree, run, True)
        (run / 'awctl').mkdir()
        (run / 'awctl/console.log').write_text('\n'.join(lines) + '\n', encoding='latin-1')
        (run / 'script.txt').write_text('until loaded 180\nscript quests/x timeout 60\n', encoding='utf-8')
        if report:
            (run / 'SESSION-REPORT.json').write_text(json.dumps(report), encoding='utf-8')
        return run

    def test_the_wmap_rows(self):
        lines = ['wmap: # kind,t,game_time,map,type,cell,gx,gy,gz,lx,ly,lz,facing,tilt,detail',
                 'wmap: on,0.00,16.8.427 09:00,seyda,Exterior,"-2,-9",-10198,-71534,221,266,36,55,45,0,asked',
                 'wmap: point,2.00,16.8.427 09:00,seyda,Exterior,"-2,-9",-10477,-71044,246,196,158,61,302,0,',
                 'wmap: leg,2.50,16.8.427 09:00,seyda,Exterior,"-2,-9",-10477,-71044,246,196,158,61,302,0,"goto: start: '
                 'point, by run"',
                 'batch dbgs1-1 step 3/10 completed in 1.0 s: dbg goto point 1 2 3 run at quests/x.awdbg:12',
                 'wmap: place-change,9.00,16.8.427 09:01,balmora,Exterior,"-2,-2",-16193,-16244,624,1063,-997,139,105,'
                 '0,"from map vf0930 (Exterior) global -8231 -19315 712 to map balmora (Exterior) global -16193 -16244 '
                 '624; by a map load (its cause not said)"',
                 'wmap: off,10.00,16.8.427 09:01,balmora,Exterior,"-2,-2",-16193,-16244,624,1063,-997,139,105,0,asked']
        t = run_trail.trail(self.run_folder(lines, {'image': 'img', 'stamp_start': 's', 'result': 'x PASS y'}))
        self.assertEqual((t['schema'], t['source'], t['macro'], t['image'], t['started']),
                         ('aw-run-trail-1', 'wmap', 'quests/x', 'img', 's'))
        self.assertEqual(t['points'], [{'t': 2.0, 'map': 'seyda', 'type': 'Exterior', 'cell': '-2,-9',
                                        'global': [-10477, -71044, 246], 'local': [196, 158, 61], 'facing': 302,
                                        'tilt': 0}])
        kinds = [(e['kind'], e['file'], e['line']) for e in t['events']]
        self.assertEqual(kinds, [('on', 'quests/x.awdbg', 12), ('leg', 'quests/x.awdbg', 12),
                                 ('place-change', None, None), ('off', None, None)])
        pc = t['events'][2]
        self.assertEqual((pc['from'], pc['to'], pc['global'], pc['map']), ('vf0930', 'balmora', [-16193, -16244, 624],
                                                                           'balmora'))
        self.assertEqual(t['result']['outcome'], 'PASS')

    def test_an_older_run_from_its_lines(self):
        lines = ['goto: start: activator sign (2 of 8), by run over the path grid',
                 'goto: done: reached: sign faced; at map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), '
                 'local -31 1102 62, global -11390 -67271 251, facing N 004 P:16; full gameplay; route local',
                 'batch dbgs1-1 step 5/9 completed in 3.0 s: dbg goto ref 1 run path at quests/x.awdbg:20',
                 'Event: Attack (a mudcrab attacks the player)',
                 'goto: done: failed: blocked: point 1 2 3; at map balmora, Exterior, cell -2,-2 (West Gash Region / '
                 'Balmora), local 1063 -997 139, global -16193 -16244 558, facing E 105 P:0; waypoint-assisted',
                 'batch dbgs1-1 step 6/9 failed in 0.000 s: try 4/4: end (until line "goto: done: reached" tries 4: not '
                 'true after 4 tries) at quests/x.awdbg:31',
                 'dbgscript quests/x.awdbg done: failed (6 of 9 steps ended, 1 not completed) in 40.0 s']
        t = run_trail.trail(self.run_folder(lines))
        self.assertEqual(t['source'], 'console')
        self.assertEqual([(p['map'], p['global'], p['facing'], p['tilt'], p['t']) for p in t['points']],
                         [('seyda', [-11390, -67271, 251], 4, 16, None), ('balmora', [-16193, -16244, 558], 105, 0, None)])
        self.assertEqual([(e['kind'], e['line']) for e in t['events']],
                         [('leg', 20), ('leg', 20), ('fight', 31), ('place-change', 31), ('goto-fail', 31)])
        self.assertEqual((t['stop']['file'], t['stop']['macro_line'], t['stop']['state'], t['stop']['place']['map']),
                         ('quests/x.awdbg', 31, 'failed', 'balmora'))
        self.assertEqual(t['result']['outcome'], 'failed')

    def test_the_trail_keeps_its_own_format(self):
        doc = (ROOT / 'tools' / 'run_trail.py').read_text(encoding='utf-8')
        self.assertIn("SCHEMA = 'aw-run-trail-1'", doc)
        self.assertEqual(run_trail.COLUMNS, tuple(re.search(r'#define TRAIL_HEADER "([^"]+)"', code('aw_route.c'))
                                                  .group(1).split(',')))


class TrailEngine(unittest.TestCase):
    def test_the_switch_the_rows_and_the_cost(self):
        src = code('aw_route.c')
        self.assertEqual(src.count('Cmd_AddCommand("aw_writemap",writemap_command);'), 1)
        for pin in ('#define TRAIL_STEP 64.0f', '#define TRAIL_EVERY 2.0', '#define TRAIL_BUFFER 4096',
                    'AW_RemoteLog("wmap: # " TRAIL_HEADER "\\n");', 'AW_TryMalloc(TRAIL_BUFFER)'):
            self.assertIn(pin, src)
        fs = function(src, 'static void frame_set(void){')
        self.assertIn('if(aw_trail_on || rt.mode!=RT_OFF)aw_route_frame=route_frame;', fs)
        self.assertIn('AW_TrailQuit ();', code('host.c'))
        self.assertIn('if(aw_trail_on)AW_TrailGoto(text);', code('aw_interact.c'))
        ev = code('aw_events.c')
        self.assertIn('unsigned m=aw_events_mask|aw_events_trail;', ev)
        # the name is checked as the other files the console writes are (1 to 26 of A-Z a-z 0-9 - _)
        self.assertIn('if(!AW_ShotNameOk(name)){', src)

    def test_a_macro_session_carries_its_waypoints_and_keeps_the_trail(self):
        lib_dir = Path(tempfile.mkdtemp(prefix='wpsession-'))
        self.addCleanup(shutil.rmtree, lib_dir, True)
        (lib_dir / 'waypoints').mkdir()
        (lib_dir / 'waypoints/a_to_b.awpoint').write_text(GOOD, encoding='ascii', newline='\n')
        (lib_dir / 'waypoints/c_to_d.awpoint').write_text(GOOD, encoding='ascii', newline='\n')
        head = ['#% macro 1', '#% what: A test entry that walks a waypoint file, nothing more', '#% feature: tooling',
                '#% register: none', '#% kind: waypoint-assisted', '#% level: A', '#% shortcuts: waypoint',
                '#% start: in-play', '#% place: anywhere', '#% expect: in-play', '#% budget: 60',
                '#% last-pass: unrecorded', '#% end', '# c_to_d is named in a comment only']
        (lib_dir / 'smoke').mkdir()
        (lib_dir / 'smoke/walker.awdbg').write_text('\n'.join(head + ['waitfor loaded timeout 10',
                                                                'dbg goto waypoint a_to_b.awpoint run path',
                                                                'waitfor line "goto: done" timeout 60']) + '\n',
                                              encoding='utf-8', newline='\n')
        lib = ml.Library(ROOT, library=lib_dir)
        self.assertEqual([x for x in lib.check() if 'walker' in x], [])
        text, _ = lib.session_text('smoke/walker')
        lines = text.split('\n')
        at = lines.index('awpoint waypoints/a_to_b %d' % GOOD.count('\n'))
        self.assertEqual('\n'.join(lines[at + 1:at + 1 + GOOD.count('\n')]) + '\n', GOOD)
        self.assertNotIn('awpoint waypoints/c_to_d', text)
        order = [lines.index(x) for x in ('cmd dbg writemap on walker', 'script smoke/walker timeout 60',
                                          'cmd dbg writemap off')]
        self.assertEqual(order, sorted(order))
        _, files = ml.catalogue(ml.CatalogueLibrary(ROOT, library=lib_dir, titles=False))
        self.assertIn(('waypoints/a_to_b.awpoint', str(lib_dir / 'waypoints/a_to_b.awpoint')), files)
        self.assertEqual(ml.image_name('waypoints/a_to_b.awpoint'), 'waypoints/a_to_b.txt')
        self.assertEqual(ml.trail_name('quests/main/opening_seyda_to_caius_and_more_words'),
                         'opening_seyda_to_caius_and')

    def test_the_harness_writes_the_file_where_the_game_looks(self):
        smoke = (ROOT / 'tools' / 'engine_smoke.py').read_text(encoding='utf-8')
        self.assertIn('awpoint\\ *) set -- ${line#awpoint }; awdbg_file "$1" "$2" awpoint;;', smoke)
        self.assertIn('|awdbg|awrec|awpoint|script)( |$)', smoke)
        self.assertIn('/^(awdbg|awrec|awpoint) /{skip=$3+0}', smoke)
        find = function(code('aw_interact.c'), 'static int wp_find(const char *stem,char *path,int size){')
        self.assertIn('"waypoints/%s" AW_WAYPOINT_EXT', find)
        self.assertIn('Q_snprintf(sub,sizeof(sub),"awdbg/%s",rel[i]);', find)


if __name__ == '__main__':
    unittest.main()
