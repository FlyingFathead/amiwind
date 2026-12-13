# SPDX-License-Identifier: GPL-3.0-only
"""NPC-FACE-GALLERY-RANKED-73, part 2: the face gallery (tools/face_gallery.py) and the Toolkit's Faces page
(amiwind-toolkit/faces.html, tools/toolkit_serve.py --faces SET).

- scripts: the session script lines of two characters, with the debug words and with the engine's own commands, by the
  rules of a session script's batches (tools/engine_smoke.py BATCH-STEPS: names, step and file sizes); the catalogue
  read and the characters chosen by record id, number and name; their sex, head and hair from a master's NPC records;
- collect: a session folder's stills paired with their record lines (a view framed twice, a model not shown, a still
  without its line, a still not taken) into the faces index, its stills inside the set or copied into it;
- unproject: a record line read back, a point to its pixel and the pixel's ray back through it, a still's pixel to the
  game's screen, and the triangle of a frame model (stored as the image stores it: a shared shape, a name of the alias
  table) the ray meets; against the real renderer's drawn pixels (tests/test_gallery_view_native.py) where a C
  compiler is there;
- the Faces page's POST round trip in the server's own test pattern: a ranking and its marks saved with their still's
  camera record copied beside them and the server's who and when, read back, a mark's first save kept; every request
  that is not this server's own page's JSON refused, and nothing else written;
- the schema (config/schemas/amiwind-faces-1.json), the page, the header's list of pages and the docs agree with the tool.
No game data."""
import hashlib
import http.client
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import face_gallery as F  # noqa: E402
import payload_share  # noqa: E402
import toolkit_serve  # noqa: E402

KIT = ROOT / 'amiwind-toolkit'
ROWS = [
    (1330, 'NPC_', 'fargoth', 'Fargoth', 'Wood Elf', 'Commoner', 'Seyda Neen, Arrille\'s Tradehouse', 'progs/a_1.mdl'),
    (1824, 'NPC_', "j'zhirr", "J'Zhirr", 'Khajiit', 'Thief', 'Seyda Neen', 'progs/a_2.mdl'),
    (1058, 'NPC_', 'dralcea arethi', 'Dralsea Arethi', 'Dark Elf', 'Commoner', 'Balmora', 'progs/a_3.mdl'),
    (7, 'CREA', 'mudcrab', 'Mudcrab', '', '', 'Bitter Coast Region', 'progs/a_4.mdl'),
]


def catalogue(path, rows=ROWS):
    lines = ['AWG2 %d' % len(rows)] + ['\t'.join(str(v) for v in r) + '\t"classname" "aw_npc"' for r in rows]
    path.write_bytes(('\n'.join(lines) + '\n').encode('cp1252'))
    return path


def record_line(view='face', ident='fargoth', number=1330, cam=(200.0, 55.0, 5.0), angles=(0.0, 180.0, 0.0),
                center=(160.0, 100.0), scale=(300.0, 300.0), vid=(320, 200), model='progs/t.mdl', frame=0,
                origin=(100.0, 50.0, 0.0), part='head', box=(110, 50, 0, 110, 70, 20)):
    """A record line in the engine's own form (aw_gallery.c view_record)."""
    return ('Gallery view %s: %s #%d model=%s lod=0 frame=%d pose=idle part=%s bone=4 points=3 from=frame '
            'aim=110.000,60.000,10.000 cam=%.3f,%.3f,%.3f angles=%.3f,%.3f,%.3f dist=90.000 fov=20.000,12.600 '
            'hfov=0.352654 vfov=0.220409 vrect=0,0,%d,%d vid=%d,%d center=%.3f,%.3f scale=%.4f,%.4f aspect=1.000000 '
            'uv=1.000 origin=%.3f,%.3f,%.3f actor_angles=0.000,0.000,0.000 axis_scale=1.00000,1.00000,1.00000 '
            'mdl_scale=1.000000,1.000000,1.000000 mdl_origin=0.0000,0.0000,0.0000 '
            'box=%.3f,%.3f,%.3f,%.3f,%.3f,%.3f light=96,0'
            % ((view, ident, number, model, frame, part) + tuple(cam) + tuple(angles) + tuple(vid) + tuple(vid)
               + tuple(center) + tuple(scale) + tuple(origin) + tuple(box)))


def png(path, w=1024, h=768):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', w, h) + b'\x08\x02\0\0\0'
                     + b'\0' * 16)


def frame_model(verts, tris, w=8, h=8):
    """A Quake model (IDPO 6) of one inline skin, one frame of byte vertices VERTS (grid scale 1, origin 0)."""
    nv, nt = len(verts), len(tris)
    data = bytearray(struct.pack('<4si3f3ff3f8if', b'IDPO', 6, 1, 1, 1, 0, 0, 0, 40.0, 0, 0, 0, 1, w, h, nv, nt, 1, 0, 0,
                                 1.0))
    data += struct.pack('<i', 0) + bytes(w * h)
    for _ in verts:
        data += struct.pack('<3i', 0, 0, 0)
    for a, b, c in tris:
        data += struct.pack('<4i', 1, a, b, c)
    lo = [min(v[k] for v in verts) for k in range(3)]
    hi = [max(v[k] for v in verts) for k in range(3)]
    data += struct.pack('<i4B4B16s', 0, *lo, 0, *hi, 0, b'idle00')
    for v in verts:
        data += bytes(list(v) + [0])
    return bytes(data)


def esm_npc(ident, flags, head, hair):
    def sub(tag, payload):
        return tag + struct.pack('<I', len(payload)) + payload
    payload = (sub(b'NAME', ident.encode('cp1252') + b'\0') + sub(b'BNAM', head.encode() + b'\0')
               + sub(b'KNAM', hair.encode() + b'\0') + sub(b'FLAG', struct.pack('<I', flags)))
    return b'NPC_' + struct.pack('<III', len(payload), 0, 0) + payload


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.actors = catalogue(self.tmp / 'actors.txt')

    def test_the_catalogue_and_the_choice(self):
        rows = F.read_actors(self.actors)
        self.assertEqual([r['id'] for r in rows], ['fargoth', "j'zhirr", 'dralcea arethi', 'mudcrab'])
        self.assertEqual(rows[1]['name'], "J'Zhirr")
        picked, missing = F.choose(rows, ['Dralsea Arethi', '1330', "J'ZHIRR", 'nobody', 'fargoth'])
        self.assertEqual([r['id'] for r in picked], ['dralcea arethi', 'fargoth', "j'zhirr"])
        self.assertEqual(missing, ['nobody'])
        self.assertEqual([r['id'] for r in F.choose(rows)[0]], ['fargoth', "j'zhirr", 'dralcea arethi'])
        self.assertEqual([r['id'] for r in F.choose(rows, kind='creature')[0]], ['mudcrab'])
        self.assertEqual([r['id'] for r in F.choose(rows, races=['khajiit', 'Dark Elf'], limit=1)[0]], ["j'zhirr"])
        (self.tmp / 'bad.txt').write_text('AWG2 5\n1\tNPC_\tx\tX\tR\tC\tcell\tm.mdl\n', encoding='cp1252')
        with self.assertRaises(F.Refused):
            F.read_actors(self.tmp / 'bad.txt')

    def test_sex_head_and_hair_from_the_masters(self):
        master = self.tmp / 'Test.esm'
        deleted = esm_npc('mudcrab', 0, 'x', 'y')
        deleted = deleted[:12] + struct.pack('<I', 0x20) + deleted[16:]
        master.write_bytes(esm_npc('Fargoth', 0, 'b_n_wood elf_m_head_02', 'b_n_wood elf_m_hair_03')
                           + esm_npc("j'zhirr", 1, 'B_N_Khajiit_F_Head_01', 'b_n_khajiit_f_hair01') + deleted)
        got = F.read_masters([master])
        self.assertEqual(got['fargoth'], {'sex': 'male', 'head': 'b_n_wood elf_m_head_02', 'hair': 'b_n_wood elf_m_hair_03'})
        self.assertEqual(got["j'zhirr"]['sex'], 'female')
        self.assertEqual(got["j'zhirr"]['head'], 'b_n_khajiit_f_head_01')
        self.assertNotIn('mudcrab', got)
        rows = F.read_actors(self.actors)
        self.assertEqual([r['id'] for r in F.choose(rows, sex='female', masters=got)[0]], ["j'zhirr"])

    def test_the_script_lines_of_two_characters_in_both_forms(self):
        rows = F.choose(F.read_actors(self.actors), ['fargoth', "j'zhirr"])[0]
        masters = {'fargoth': {'sex': 'male', 'head': 'h1', 'hair': 'k1'}}
        with redirect_stdout(io.StringIO()):
            plan = F.make_scripts(rows, self.tmp / 'dbg', masters=masters)
            F.make_scripts(rows, self.tmp / 'aw', aw=True)
        text = (self.tmp / 'dbg' / 'faces-01.txt').read_text(encoding='utf-8').splitlines()
        body = text.index('# 1330 fargoth: Fargoth (Wood Elf, male)')
        self.assertEqual(text[body:body + 25], [
            '# 1330 fargoth: Fargoth (Wood Elf, male)',
            'batch f0001body timeout 150', 'dbg npcgallery view body 40', 'dbg npcgallery 1330',
            'waitfor line "Gallery view body: fargoth #1330" timeout 90', 'end', 'wait 1', 'shot fargoth_body',
            'batch f0001face timeout 90', 'dbg npcgallery view face 20',
            'waitfor line "Gallery view face: fargoth #1330" timeout 45', 'end', 'wait 1', 'shot fargoth_face',
            'batch f0001left timeout 90', 'dbg npcgallery view left 20',
            'waitfor line "Gallery view left: fargoth #1330" timeout 45', 'end', 'wait 1', 'shot fargoth_left',
            'batch f0001right timeout 90', 'dbg npcgallery view right 20',
            'waitfor line "Gallery view right: fargoth #1330" timeout 45', 'end', 'wait 1'])
        self.assertIn('waitfor line "Gallery view face: j\'zhirr #1824" timeout 45', text)
        self.assertIn('shot j_zhirr_face', text)
        self.assertEqual(text[4:8], ['until loaded 180', 'batch fstart01 timeout 60', 'dbg consolestream off', 'end'])
        self.assertEqual(text[-3:], ['batch fend01 timeout 60', 'dbg npcgallery view off', 'end'])
        aw = (self.tmp / 'aw' / 'faces-01.txt').read_text(encoding='utf-8')
        self.assertIn('\naw_consolestream 1\n', aw)
        self.assertIn('\naw_charplane view body 40\naw_charplane 1330\n', aw)
        self.assertNotIn('dbg ', aw)
        # the plan: each character's stills, sex, head and hair
        self.assertEqual(plan['format'], F.PLAN_FORMAT)
        c = plan['characters'][0]
        self.assertEqual((c['id'], c['sex'], c['head'], c['hair'], c['script']), ('fargoth', 'male', 'h1', 'k1', 'faces-01.txt'))
        self.assertEqual(c['stills'], {v: 'fargoth_' + v for v in F.VIEWS})
        self.assertIsNone(plan['characters'][1]['sex'])
        self.check_session_rules(text)

    def check_session_rules(self, lines):
        """the session script's batch rules (tools/engine_smoke.py BATCH-STEPS, aw_exec_rules.c): a batch name of 1 to
        31 of A-Z a-z 0-9 _ - ., unique; each step a line of at most 255 characters; the command file at most 4096
        bytes; every other line a step of the script (until, wait, shot) or a comment"""
        names, at = set(), 0
        while at < len(lines):
            line = lines[at]
            if line.startswith('batch '):
                bid = line.split()[1]
                self.assertRegex(bid, F.BATCH_NAME.pattern)
                self.assertNotIn(bid, names)
                names.add(bid)
                end = lines.index('end', at)
                steps = lines[at + 1:end]
                self.assertTrue(steps)
                for step in steps:
                    self.assertLessEqual(len(step), 255)
                    self.assertFalse(step.startswith('#'))
                    if step.startswith('waitfor line '):
                        self.assertRegex(step, r'^waitfor line "Gallery view (body|face|left|right): [^"|]+ #\d+" timeout \d+$')
                size = len(('awbatch begin %s steps %d\n' % (bid, len(steps)) + ''.join(s + '\n' for s in steps)
                            + 'awbatch end %s\n' % bid).encode('utf-8'))
                self.assertLessEqual(size, 4096)
                at = end + 1
                continue
            self.assertTrue(line.startswith(('#', 'until loaded ', 'wait ', 'shot ')), line)
            if line.startswith('wait '):
                self.assertTrue(line[5:].isdigit(), line)      # whole seconds (engine_smoke.py play)
            at += 1

    def test_chunks_and_a_record_id_the_script_cannot_wait_for(self):
        rows = [dict(r, id='x%d' % r['number']) for r in F.read_actors(self.actors)[:3]]
        rows.append({'number': 9, 'kind': 'NPC_', 'id': 'say "hi"', 'name': 'Q', 'race': 'R', 'class': '', 'cell': '',
                     'model': 'm'})
        with redirect_stdout(io.StringIO()):
            plan = F.make_scripts(rows, self.tmp / 's', chunk=2, settle=2)
        self.assertEqual([s['script'] for s in plan['scripts']], ['faces-01.txt', 'faces-02.txt'])
        self.assertEqual(plan['skipped'], [{'id': 'say "hi"', 'why': 'its record id has a quote, | or a line break'}])
        two = (self.tmp / 's' / 'faces-02.txt').read_text(encoding='utf-8').splitlines()
        self.assertIn('batch fstart02 timeout 60', two)
        self.assertIn('wait 2', two)
        self.check_session_rules(two)

    def test_the_command_line(self):
        image = self.tmp / 'image'
        (image / 'boot' / 'id1' / 'gallery').mkdir(parents=True)
        shutil.copy(self.actors, image / 'boot' / 'id1' / 'gallery' / 'actors.txt')
        with redirect_stdout(io.StringIO()) as out:
            rc = F.main(['scripts', '--image', str(image), '--out', str(self.tmp / 'o'), '--ids', 'fargoth,1058'])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn('2 characters, 8 stills', out.getvalue())
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(F.main(['scripts', '--actors', str(self.actors), '--out', str(self.tmp / 'o2'), '--sex', 'male']), 2)
        self.assertIn('REFUSED: --sex needs --master', out.getvalue())
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(F.main(['scripts', '--actors', str(self.actors), '--out', str(self.tmp / 'o3'),
                                     '--ids', 'fargoth,nobody']), 1)
        self.assertIn("no row for 'nobody'", out.getvalue())


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        rows = F.choose(F.read_actors(catalogue(self.tmp / 'actors.txt')), ['fargoth', "j'zhirr"])[0]
        with redirect_stdout(io.StringIO()):
            F.make_scripts(rows, self.tmp / 'set' / 'scripts')
        self.plan = self.tmp / 'set' / 'scripts' / F.PLAN_NAME
        self.session = self.tmp / 'set' / 'chunk01'
        (self.session / 'logs').mkdir(parents=True)
        shutil.copy(self.tmp / 'set' / 'scripts' / 'faces-01.txt', self.session / 'script.txt')
        for name in ('fargoth_body', 'fargoth_face', 'fargoth_left', 'j_zhirr_body', 'j_zhirr_face'):
            png(self.session / 'shots' / (name + '.png'))
        log = ['dbgscript: ok',
               record_line('body', ident='fargoth', box=(1, 2, 3, 4, 5, 6)),
               'Gallery view face: framing fargoth (fov 20.0); its record line follows.',
               record_line('face', ident='fargoth', cam=(1.0, 2.0, 3.0)),
               record_line('face', ident='fargoth', cam=(9.0, 9.0, 9.0)),      # framed again before its still: this one
               record_line('left', ident='fargoth'),
               record_line('right', ident='fargoth'),                          # its still was not taken
               "Gallery view body: j'zhirr #1824 not shown: no model on show.",
               # j'zhirr face: a still without its record line
               ]
        (self.session / 'logs' / 'console.log').write_text('\n'.join(log) + '\n', encoding='utf-8')

    def test_the_stills_paired_with_their_records(self):
        with redirect_stdout(io.StringIO()) as out:
            doc = F.collect(self.plan, self.tmp / 'set', [self.session])
        self.assertIn('2 characters, 8 stills: 3 shown, 1 not shown, 1 without a record line, 3 missing', out.getvalue())
        self.assertEqual(json.loads((self.tmp / 'set' / F.INDEX_NAME).read_text(encoding='utf-8')), doc)
        self.assertEqual(doc['format'], F.FORMAT)
        self.assertEqual(doc['sessions'], ['chunk01'])
        far, jz = doc['characters']
        self.assertEqual((far['id'], far['number'], far['race']), ('fargoth', 1330, 'Wood Elf'))
        body = far['stills']['body']
        self.assertEqual((body['status'], body['file'], body['size'], body['session']),
                         ('shown', 'chunk01/shots/fargoth_body.png', [1024, 768], 'chunk01'))
        self.assertEqual(body['screen'], list(F.GAME_RECT))
        self.assertEqual(body['record']['box'], [1, 2, 3, 4, 5, 6])
        self.assertEqual(far['stills']['face']['record']['cam'], [9.0, 9.0, 9.0])
        self.assertEqual(far['stills']['left']['record']['view'], 'left')
        self.assertEqual(far['stills']['right']['status'], 'missing')
        self.assertIsNone(far['stills']['right']['file'])
        self.assertEqual((jz['stills']['body']['status'], jz['stills']['body']['reason']), ('not shown', 'no model on show'))
        self.assertEqual(jz['stills']['face']['status'], 'no record')
        self.assertIsNone(jz['stills']['face']['record'])
        self.assertEqual(jz['stills']['left']['status'], 'missing')

    def test_sessions_outside_the_set_are_copied_or_refused(self):
        outside = self.tmp / 'elsewhere'
        shutil.move(str(self.session), str(outside))
        with self.assertRaises(F.Refused):
            F.collect(self.plan, self.tmp / 'set', [outside])
        with redirect_stdout(io.StringIO()):
            doc = F.collect(self.plan, self.tmp / 'set', [outside], copy=True, screen=(0, 0, 1024, 768))
        body = doc['characters'][0]['stills']['body']
        self.assertEqual(body['file'], 'stills/fargoth_body.png')
        self.assertTrue((self.tmp / 'set' / 'stills' / 'fargoth_body.png').is_file())
        self.assertEqual((body['screen'], body['screen_from']), ([0, 0, 1024, 768], 'given'))


class UnprojectTests(unittest.TestCase):
    def test_a_record_line_read_back_and_its_projection(self):
        rec = F.parse_record('frame 12 ' + record_line() + '  ')
        self.assertEqual((rec['view'], rec['id'], rec['number'], rec['model'], rec['part']), ('face', 'fargoth', 1330, 'progs/t.mdl', 'head'))
        self.assertEqual((rec['vid'], rec['vrect'], rec['light']), ([320, 200], [0, 0, 320, 200], [96, 0]))
        self.assertEqual((rec['frame'], rec['bone'], rec['uv']), (0, 4, 1.0))
        rec2 = F.parse_record(record_line(ident="j'zhirr the second", number=5))
        self.assertEqual((rec2['id'], rec2['number']), ("j'zhirr the second", 5))
        self.assertIsNone(F.parse_record("Gallery view body: j'zhirr #1824 not shown: no model on show."))
        self.assertEqual(F.parse_not_shown("Gallery view body: j'zhirr #1824 not shown: no model on show."),
                         ('body', "j'zhirr", 1824, 'no model on show'))
        with self.assertRaises(ValueError):
            F.parse_record(record_line().replace('scale=300.0000,300.0000', 'scale=300.0000'))
        # a point straight ahead lands on the centre; one off the axis by the formula; the pixel's ray passes through it
        for got, want in zip(F.project(rec, (110.0, 55.0, 5.0)), (160.0, 100.0)):
            self.assertAlmostEqual(got, want, places=9)
        u, v = F.project(rec, (110.0, 65.0, 15.0))
        self.assertAlmostEqual(u, 160 + 300 * 10 / 90)
        self.assertAlmostEqual(v, 100 - 300 * 10 / 90)
        origin, d = F.pixel_ray(rec, u, v)
        t = 90 / -d[0]
        for got, want in zip((origin[k] + t * d[k] for k in range(3)), (110.0, 65.0, 15.0)):
            self.assertAlmostEqual(got, want, places=6)
        self.assertIsNone(F.project(rec, (300.0, 55.0, 5.0)))       # behind the camera
        # a still's pixel and the game's screen: the 1024x768 grab's picture, both ways
        rect, how = F.screen_rect([1024, 768])
        self.assertEqual(rect, F.GAME_RECT)
        x, y = F.screen_to_still(rec, rect, 160, 100)
        self.assertEqual((x, y), (155 + 160 * 712 / 320, 98 + 100 * 446 / 200))
        self.assertEqual(F.still_to_screen(rec, rect, x, y), (160.0, 100.0))
        self.assertEqual(F.screen_rect([640, 400])[0], (0, 0, 640, 400))

    def write_id1(self, tmp, store='plain'):
        """id1 with progs/t.mdl: a triangle at x = 10 of the model, 20 units across (y) and up (z)"""
        raw = frame_model([(10, 0, 0), (10, 20, 0), (10, 0, 20)], [(0, 1, 2)])
        id1 = tmp / 'id1'
        (id1 / 'progs').mkdir(parents=True)
        if store == 'plain':
            (id1 / 'progs' / 't.mdl').write_bytes(raw)
        else:
            at, st, tri = payload_share.shape_of(raw)
            digest = hashlib.sha256(raw[at:at + st + tri]).hexdigest()
            stored = payload_share.shared_shape_model(raw, digest)
            (id1 / 'progs' / 'shapes').mkdir()
            (id1 / payload_share.shape_name(digest)).write_bytes(raw[at:at + st + tri])
            (id1 / 'progs' / 'stored.mdl').write_bytes(stored)
            (id1 / payload_share.ALIAS_FILE).write_bytes(payload_share.alias_table([('progs/stored.mdl', ['progs/t.mdl'],
                                                                                    len(stored))]))
            self.assertTrue(payload_share.is_shape_shared(stored))
        return id1

    def test_the_ray_meets_the_drawn_triangle(self):
        for store in ('plain', 'shared shape behind an alias'):
            with tempfile.TemporaryDirectory() as tmp:
                id1 = self.write_id1(Path(tmp), store)
                rec = F.parse_record(record_line(part='whole', box=(110, 50, 0, 110, 70, 20)))
                x, y = F.screen_to_still(rec, F.GAME_RECT, 160, 100)
                out = F.unproject_points(rec, F.GAME_RECT, [(x, y), (5.0, 5.0)], id1)
                self.assertTrue(out['triangles'].startswith('listed: frame 0 of the model'), (store, out['triangles']))
                self.assertIn('within 0.000 units', out['box_check'])
                hit = out['points'][0]['hits']
                self.assertEqual([(h['triangle'], h['distance'], h['point']) for h in hit], [(0, 90.0, [110.0, 55.0, 5.0])], store)
                self.assertEqual(out['points'][1]['hits'], [])
                # a model the id1 folder does not hold: said, never a guess
                gone = F.unproject_points(dict(rec, model='progs/none.mdl'), F.GAME_RECT, [(x, y)], id1)
                self.assertIn('not listed: no file progs/none.mdl', gone['triangles'])
                self.assertNotIn('hits', gone['points'][0])

    def test_the_command_reads_the_rankings_marks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            id1 = self.write_id1(tmp)
            rec = F.parse_record(record_line())
            x, y = F.screen_to_still(rec, F.GAME_RECT, 160, 100)
            index = {'characters': [{'id': 'fargoth', 'stills': {'face': {'file': 'a.png', 'size': [1024, 768],
                                     'screen': list(F.GAME_RECT), 'screen_from': 'grab', 'record': rec}}}]}
            (tmp / 'faces.json').write_text(json.dumps(index), encoding='utf-8')
            ranks = F.empty_rankings()
            ranks['characters']['fargoth'] = {'marks': [{'id': 'm1', 'view': 'face', 'kind': 'hole', 'tool': 'pen',
                                                         'points': [[x, y]]}]}
            (tmp / 'rankings.json').write_text(json.dumps(ranks), encoding='utf-8')
            with redirect_stdout(io.StringIO()) as out:
                rc = F.main(['unproject', '--index', str(tmp / 'faces.json'), '--rankings', str(tmp / 'rankings.json'),
                             '--id1', str(id1), '--json'])
            self.assertEqual(rc, 0)
            result = json.loads(out.getvalue())
            self.assertEqual(result[0]['title'], 'fargoth mark m1 (hole, pen)')
            self.assertEqual(result[0]['points'][0]['hits'][0]['triangle'], 0)
            with redirect_stdout(io.StringIO()) as out:
                rc = F.main(['unproject', '--record', record_line(), '--still-size', '1024,768', '--at', '%g,%g' % (x, y)])
            self.assertEqual(rc, 0)
            self.assertIn('= screen 160,100: ray from', out.getvalue())
            self.assertIn('not listed: no --id1 folder', out.getvalue())


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class RendererPixelTests(unittest.TestCase):
    """The record's numbers as the tool reads them, against the pixels the real renderer drew (the fixture of
    tests/test_gallery_view_native.py): each vertex projects to the pixel drawn, and the ray of the drawn pixel's middle
    passes by the vertex within that pixel's size at its depth."""

    @classmethod
    def setUpClass(cls):
        import test_gallery_view_native as N
        cls.N = N
        cls.scratch = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.scratch.name)
        cls.exe = N.compile_fixture(cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_tool_unprojects_the_drawn_pixels(self):
        N = self.N
        m = N.build_model(self.dir, N.PARENTS)
        plan = [(view, 3, yaw, 1, 1, 1, 40 if view == N.BODY else 20, 0, 1)
                for view in (N.BODY, N.FACE, N.LEFT, N.RIGHT) for yaw in (270, 30)]
        records = N.GalleryViewNativeTests.draw(self, m, plan)
        names = {N.BODY: 'body', N.FACE: 'face', N.LEFT: 'left', N.RIGHT: 'right'}
        checked, worst = 0, 0.0
        for r in records:
            xc, yc, xs, ys = r['projection']
            # the record line as the engine prints it (its rounding included), read back by the tool
            line = record_line(names[r['view']], cam=tuple(r['cam']), angles=tuple(r['angles']), center=(xc, yc),
                               scale=(xs, ys), vid=(N.WIDTH, N.HEIGHT))
            rec = F.parse_record(line)
            for i in range(len(r['world'])):
                w, uv, drawn = r['world'][i], r['uv'][i], r['drawn'][i]
                if not (0 <= uv[0] < N.WIDTH and 0 <= uv[1] < N.HEIGHT):
                    continue                        # off the still (a point far out of the frame, near the camera)
                # within a tenth of a pixel: the record prints the camera to 0.001 units and its angles to 0.001 degrees
                got = F.project(rec, tuple(float(c) for c in w))
                err = max(abs(got[0] - uv[0]), abs(got[1] - uv[1]))
                self.assertLess(err, 0.1, (r['view'], i, got, uv))
                worst = max(worst, err)
                if not (r['is_head'][i] and r['rigid']) or not (0 <= drawn[0] < N.WIDTH and 0 <= drawn[1] < N.HEIGHT):
                    continue
                # the rigid head's vertices are drawn to the pixel: the ray of that pixel's middle
                origin, d = F.pixel_ray(rec, drawn[0] + 0.5, drawn[1] + 0.5)
                rel = [w[k] - origin[k] for k in range(3)]
                along = sum(rel[k] * d[k] for k in range(3))
                off = sum((rel[k] - along * d[k]) ** 2 for k in range(3)) ** 0.5
                slant = 1 + abs(uv[0] - xc) / xs + abs(uv[1] - yc) / ys
                self.assertLess(off, 1.75 * slant * along / xs + 1e-3, (r['view'], i))
                checked += 1
        self.assertGreater(checked, 20)
        print('NPC-FACE-GALLERY-RANKED-73 face_gallery against the renderer: %d records, the on-screen vertices within '
              '%.4f px of the projection; %d drawn head pixels\' rays through their vertices' % (len(records), worst, checked))


class FacesServerTests(unittest.TestCase):
    SAVED = ('faces_dir', 'faces_reference', 'faces_who')

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        rows = F.choose(F.read_actors(catalogue(cls.tmp / 'actors.txt')), ['fargoth', "j'zhirr"])[0]
        cls.set = cls.tmp / 'my set'
        with redirect_stdout(io.StringIO()):
            F.make_scripts(rows, cls.set / 'scripts')
        session = cls.set / 'chunk01'
        for name in ('fargoth_body', 'fargoth_face', 'j_zhirr_face'):
            png(session / 'shots' / (name + '.png'))
        (session / 'logs').mkdir()
        (session / 'logs' / 'console.log').write_text('\n'.join((
            record_line('body'), record_line('face'), record_line('face', ident="j'zhirr", number=1824))) + '\n',
            encoding='utf-8')
        with redirect_stdout(io.StringIO()):
            F.collect(cls.set / 'scripts' / F.PLAN_NAME, cls.set, [session])
        cls.refs = cls.tmp / 'refs'
        png(cls.refs / 'fargoth.png', 64, 48)
        (cls.tmp / 'secret.png').write_bytes(b'secret')
        H = toolkit_serve.Handler
        cls.saved = {n: getattr(H, n) for n in cls.SAVED}
        H.faces_dir, H.faces_reference, H.faces_who = cls.set.resolve(), cls.refs.resolve(), 'tester'
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        for name, value in cls.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(cls.tmp, True)

    def request(self, method, path, body=None, headers=None, raw=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        hdrs = {'Host': '127.0.0.1:%d' % self.port}
        data = raw if raw is not None else json.dumps(body).encode('utf-8') if body is not None else None
        if data is not None:
            hdrs.update({'Content-Type': 'application/json', 'Origin': 'http://127.0.0.1:%d' % self.port,
                         'Sec-Fetch-Site': 'same-origin', 'Content-Length': str(len(data))})
        hdrs.update(headers or {})
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, v in hdrs.items():
            if v is not None:
                conn.putheader(k, v)
        conn.endheaders(data)
        r = conn.getresponse()
        text = r.read()
        conn.close()
        try:
            return r.status, json.loads(text)
        except ValueError:
            return r.status, text

    def files(self):
        return sorted(p.relative_to(self.set).as_posix() for p in self.set.rglob('*') if p.is_file())

    def test_1_the_page_reads_the_set(self):
        code, cfg = self.request('GET', '/faces/config.json')
        self.assertEqual(code, 200)
        self.assertEqual((cfg['set'], cfg['index'], cfg['reference'], cfg['who']), (True, True, True, 'tester'))
        self.assertEqual(cfg['kinds'], [list(k) for k in F.KINDS])
        self.assertEqual(cfg['views'], list(F.VIEWS))
        code, index = self.request('GET', '/faces/index.json')
        self.assertEqual((code, index['format'], len(index['characters'])), (200, F.FORMAT, 2))
        self.assertEqual(self.request('GET', '/faces/rankings.json'), (200, F.empty_rankings()))
        code, still = self.request('GET', '/faces/media/chunk01/shots/fargoth_face.png')
        self.assertEqual((code, still[:4]), (200, b'\x89PNG'))
        self.assertEqual(self.request('GET', '/faces/references.json')[1]['files']['fargoth'], 'fargoth.png')
        self.assertEqual(self.request('GET', '/faces/ref/fargoth.png')[0], 200)
        for path in ('/faces/media/../secret.png', '/faces/media/%2e%2e/secret.png', '/faces/media/..%2fsecret.png',
                     '/faces/media/scripts/faces-plan.json', '/faces/ref/..%2f..%2fsecret.png', '/faces/nothing'):
            self.assertIn(self.request('GET', path)[0], (204, 400, 404), path)

    def test_2_a_ranking_round_trip(self):
        index = self.request('GET', '/faces/index.json')[1]
        face = index['characters'][0]['stills']['face']
        body = {'id': 'fargoth', 'rank': 'broken', 'note': 'The nose is sunk.', 'who': 'someone else', 'when': 'never',
                'marks': [{'id': 'm1', 'view': 'face', 'kind': 'sunk', 'tool': 'pen', 'points': [[500, 300], [510.25, 305.75]],
                           'note': 'flat', 'record': {'cam': [0, 0, 0]}},
                          {'id': 'm2', 'view': 'body', 'kind': 'hole', 'tool': 'line', 'points': [[200, 200], [300, 400]]}]}
        code, got = self.request('POST', '/faces/rankings.json', body)
        self.assertEqual(code, 200, got)
        self.assertEqual((got['ok'], got['who']), (True, 'tester'))
        saved = json.loads((self.set / F.RANKINGS_NAME).read_text(encoding='utf-8'))
        self.assertEqual(saved['format'], F.RANKINGS_FORMAT)
        entry = saved['characters']['fargoth']
        self.assertEqual((entry['rank'], entry['note'], entry['who'], entry['name'], entry['number']),
                         ('broken', 'The nose is sunk.', 'tester', 'Fargoth', 1330))
        self.assertRegex(entry['when'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        m1 = entry['marks'][0]
        # the marks keep their still's pixels; the still's file, size, screen and camera record are copied from the
        # index beside them (never from the request); who and when are the server's
        self.assertEqual(m1['points'], [[500.0, 300.0], [510.2, 305.8]])
        self.assertEqual((m1['still'], m1['still_size'], m1['screen']), (face['file'], [1024, 768], list(F.GAME_RECT)))
        self.assertEqual(m1['record'], face['record'])
        self.assertEqual((m1['who'], m1['when']), ('tester', entry['when']))
        self.assertEqual(entry['marks'][1]['record'], index['characters'][0]['stills']['body']['record'])
        self.assertEqual(self.request('GET', '/faces/rankings.json')[1], saved)
        log = (self.set / F.LOG_NAME).read_text(encoding='utf-8').splitlines()
        self.assertEqual(json.loads(log[-1])['entry'], entry)
        # saved again with one mark changed and one kept: the kept one keeps its first save, the changed one says when
        body['marks'][1]['note'] = 'the left knee'
        toolkit_serve.Handler.faces_who = 'second'
        try:
            code, got = self.request('POST', '/faces/rankings.json', body)
        finally:
            toolkit_serve.Handler.faces_who = 'tester'
        self.assertEqual(code, 200, got)
        again = json.loads((self.set / F.RANKINGS_NAME).read_text(encoding='utf-8'))['characters']['fargoth']
        self.assertEqual(again['who'], 'second')
        self.assertEqual((again['marks'][0]['who'], again['marks'][0]['when']), ('tester', m1['when']))
        self.assertNotIn('changed', again['marks'][0])
        self.assertEqual(again['marks'][1]['who'], 'tester')
        self.assertIn('changed', again['marks'][1])
        self.assertEqual(again['first'], entry['first'])
        self.assertEqual(self.files(), sorted(['chunk01/logs/console.log', 'chunk01/shots/fargoth_body.png',
                                               'chunk01/shots/fargoth_face.png', 'chunk01/shots/j_zhirr_face.png',
                                               'faces.json', 'rankings-log.jsonl', 'rankings.json',
                                               'scripts/faces-01.txt', 'scripts/faces-plan.json']))

    def test_3_what_is_refused(self):
        before = (self.set / F.RANKINGS_NAME).read_bytes() if (self.set / F.RANKINGS_NAME).exists() else None
        files = self.files()
        good = {'id': "j'zhirr", 'rank': 'good', 'marks': []}
        port = self.port
        for headers, want in (({'Content-Type': 'text/plain'}, 415),                      # a form or a plain fetch
                              ({'Content-Type': None}, 415),
                              ({'Origin': 'http://example.org'}, 403),                     # another site's page
                              ({'Origin': 'null'}, 403),
                              ({'Sec-Fetch-Site': 'cross-site'}, 403),
                              ({'Host': 'example.org:%d' % port, 'Origin': None}, 403),    # a renamed address
                              ({'Host': 'attacker.localhost.example', 'Origin': None}, 403)):
            code, got = self.request('POST', '/faces/rankings.json', good, headers)
            self.assertEqual(code, want, (headers, got))
        self.assertEqual(self.request('POST', '/faces/rankings.json', raw=b'{}',
                                      headers={'Content-Length': str(toolkit_serve.FACES_POST_MAX + 1)})[0], 413)
        self.assertEqual(self.request('POST', '/faces/rankings.json', raw=b'{not json')[0], 400)
        for bad in ({'id': 'nobody'}, {'id': "j'zhirr", 'rank': 'great'}, [1, 2],
                    {'id': "j'zhirr", 'marks': [{'id': 'a', 'view': 'face', 'kind': 'hole', 'tool': 'pen', 'points': [[2000, 5]]}]},
                    {'id': "j'zhirr", 'marks': [{'id': 'a', 'view': 'body', 'kind': 'hole', 'tool': 'pen', 'points': [[2, 5]]}]},
                    {'id': "j'zhirr", 'marks': [{'id': 'a', 'view': 'face', 'kind': 'smudge', 'tool': 'pen', 'points': [[2, 5]]}]},
                    {'id': "j'zhirr", 'marks': [{'id': 'a', 'view': 'face', 'kind': 'hole', 'tool': 'line', 'points': [[2, 5]]}]},
                    {'id': "j'zhirr", 'marks': [{'id': '../a', 'view': 'face', 'kind': 'hole', 'tool': 'pen', 'points': [[2, 5]]}]},
                    {'id': "j'zhirr", 'marks': [{'id': 'a', 'view': 'face', 'kind': 'hole', 'tool': 'pen', 'points': [[2, True]]}]},
                    {'id': "j'zhirr", 'note': 'x' * 2001}):
            code, got = self.request('POST', '/faces/rankings.json', bad)
            self.assertEqual(code, 400, (bad, got))
        for path in ('/faces/index.json', '/gallery/settings.json', '/faces/rankings.json/x', '/'):
            self.assertEqual(self.request('POST', path, good)[0], 405, path)
        after = (self.set / F.RANKINGS_NAME).read_bytes() if (self.set / F.RANKINGS_NAME).exists() else None
        self.assertEqual(after, before)
        self.assertEqual(self.files(), files)
        # the same request from the server's own page is taken (also by its name localhost)
        code, got = self.request('POST', '/faces/rankings.json', good,
                                 {'Host': 'localhost:%d' % port, 'Origin': 'http://localhost:%d' % port})
        self.assertEqual(code, 200, got)
        # a server without --faces has no set and takes nothing
        toolkit_serve.Handler.faces_dir = None
        try:
            self.assertEqual(self.request('POST', '/faces/rankings.json', good)[0], 404)
            self.assertFalse(self.request('GET', '/faces/config.json')[1]['set'])
        finally:
            toolkit_serve.Handler.faces_dir = self.set.resolve()


class AgreementTests(unittest.TestCase):
    def test_the_schema_and_the_tool_agree(self):
        schema = json.loads((ROOT / 'config' / 'schemas' / 'amiwind-faces-1.json').read_text(encoding='utf-8'))
        defs = schema['$defs']
        self.assertEqual(schema['properties']['format']['const'], F.FORMAT)
        self.assertEqual(defs['rankings']['properties']['format']['const'], F.RANKINGS_FORMAT)
        self.assertEqual(defs['rankings']['properties']['index']['const'], F.INDEX_NAME)
        self.assertEqual(tuple(defs['view']['enum']), F.VIEWS)
        self.assertEqual(tuple(defs['ranking']['properties']['rank']['enum']), ('',) + F.RANKS)
        self.assertEqual(tuple(defs['mark']['properties']['kind']['enum']), F.KIND_KEYS)
        self.assertEqual(tuple(defs['mark']['properties']['tool']['enum']), F.TOOLS)
        self.assertEqual(defs['ranking']['properties']['note']['maxLength'], F.LIMITS['note'])
        self.assertEqual(defs['mark']['properties']['note']['maxLength'], F.LIMITS['mark_note'])
        self.assertEqual(defs['ranking']['properties']['marks']['maxItems'], F.LIMITS['marks'])
        self.assertEqual(defs['mark']['properties']['points']['maxItems'], F.LIMITS['points'])
        self.assertEqual(defs['mark']['properties']['id']['pattern'], F.MARK_ID.pattern)
        self.assertEqual(set(defs['record']['required']), {'view', 'id', 'number'} | set(F.NEEDED))
        self.assertLessEqual(set(F.LISTS) | set(F.INTS) | set(F.FLOATS), set(defs['record']['properties']))
        # what the tool writes has the schema's keys
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            rows = F.choose(F.read_actors(catalogue(tmp / 'actors.txt')), ['fargoth'])[0]
            with redirect_stdout(io.StringIO()):
                F.make_scripts(rows, tmp / 'set' / 's')
                png(tmp / 'set' / 'c' / 'shots' / 'fargoth_face.png')
                (tmp / 'set' / 'c' / 'logs').mkdir()
                (tmp / 'set' / 'c' / 'logs' / 'console.log').write_text(record_line() + '\n', encoding='utf-8')
                doc = F.collect(tmp / 'set' / 's' / F.PLAN_NAME, tmp / 'set', [tmp / 'set' / 'c'])
        self.assertEqual(set(doc), set(schema['properties']))
        self.assertEqual(set(doc['counts']), set(schema['properties']['counts']['properties']))
        char = doc['characters'][0]
        self.assertEqual(set(char), set(defs['character']['properties']))
        for still in char['stills'].values():
            self.assertLessEqual(set(defs['still']['required']), set(still))
            self.assertLessEqual(set(still), set(defs['still']['properties']))
        ranks = F.empty_rankings()
        entry = F.apply_ranking(doc, ranks, {'id': 'fargoth', 'rank': 'off', 'marks': [
            {'id': 'a', 'view': 'face', 'kind': 'thin', 'tool': 'line', 'points': [[1, 2], [3, 4]]}]}, 'w', '2026-12-13T00:00:00Z')
        self.assertEqual(set(entry), set(defs['ranking']['required']))
        self.assertEqual(set(entry['marks'][0]), set(defs['mark']['required']))
        self.assertEqual(set(ranks), set(defs['rankings']['properties']))

    def test_the_page_the_header_and_the_docs(self):
        page = (KIT / 'faces.html').read_text(encoding='utf-8')
        self.assertIn("window.AmiWindToolkitHeader.mount('Faces');", page)
        self.assertIn('<script src="header.js"></script>', page)
        self.assertIn('<script src="auto-refresh.js"></script>', page)
        self.assertIn("fetch('/faces/rankings.json', {method: 'POST', headers: {'Content-Type': 'application/json'}", page)
        self.assertIn('@media (max-width:760px)', page)
        self.assertNotRegex(page, r'(src|href)="https?:')                  # nothing from outside this server
        for word in ('/faces/config.json', '/faces/index.json', '/faces/stamp.json', '/faces/references.json'):
            self.assertIn(word, page)
        header = (KIT / 'header.js').read_text(encoding='utf-8')
        self.assertIn("['Faces', 'faces.html', 'faces']", header)
        self.assertIn("'Faces': 'faces'", header)
        index = (KIT / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<button role="tab" id="tab-faces" aria-selected="false">Faces</button>', index)
        self.assertIn("faces: [facesFrame, 'faces.html']", index)
        toolkit = (ROOT / 'docs' / 'AMIWIND_TOOLKIT.md').read_text(encoding='utf-8')
        self.assertIn('## Faces', toolkit)
        self.assertIn('tools/toolkit_serve.py --faces', toolkit)
        gallery = (ROOT / 'docs' / 'CHARACTER_MODEL_GALLERY.md').read_text(encoding='utf-8')
        for word in ('tools/face_gallery.py scripts', 'tools/face_gallery.py collect', 'tools/face_gallery.py unproject'):
            self.assertIn(word, gallery)
        release = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        listed = set(json.dumps(release).replace('\\/', '/').split('"'))
        for name in ('tools/face_gallery.py', 'amiwind-toolkit/faces.html', 'config/schemas/amiwind-faces-1.json',
                     'tests/test_face_gallery.py'):
            self.assertIn(name, listed)


if __name__ == '__main__':
    unittest.main()
