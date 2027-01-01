"""CHIM engine pieces compiled on the host with synthetic data (no game data).

- aga_chim_zone_test.c: the non-moving model zone (allocation, LRU, locks,
  banks, a random stress run with integrity checks).
- aga_chim_brush_test.c: model.c's section decoders into a CHIM arena, from
  a file image and streamed one section per step, against the Hunk decode;
  the decoded-size bound; one-submodel images only.
- aga_chim_world_test.c: a synthetic CHIM world (chim/world.cwi, texture,
  model and frame packs in the format 0.1 layout) through the engine's
  start-up probe, map hooks, ring scheduler, shared models, placements,
  efrags and collision; and the legacy path with no CHIM data.
"""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
WARN = ['-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-but-set-variable',
        '-Wno-pointer-sign', '-Wno-format-truncation', '-Wno-stringop-truncation',
        '-Wno-pointer-to-int-cast', '-Wno-int-to-pointer-cast']


# Engine files that build map paths through aw_mappath.c (AW_MapPath).
MAP_PATH_USERS = ('aw_region.c', 'aw_section.c', 'aw_scene.c', 'aw_gallery.c', 'aw_arena.c', 'aw_wait.c',
                  'sv_main.c', 'chim_world.c')


RUN_LIMIT_FLOOR = 300


def run_limit(environ=None):
    """Seconds one compiled check may run: 300 s, times AMIWIND_TEST_TIMEOUT_FACTOR (>= 1) on a slow machine."""
    text = (os.environ if environ is None else environ).get('AMIWIND_TEST_TIMEOUT_FACTOR', '')
    try:
        factor = float(text)
    except ValueError:
        factor = 1.0
    return RUN_LIMIT_FLOOR * max(1.0, factor)


_programs = {}          # what was compiled -> the program; for the life of this process
_programs_folder = []   # its folder, made with the first program and removed when the process ends


def compiled(test, fixture, sources, extra):
    """The compiled check. Built once per process: nearly every case runs the same program on other data, and compiling
    it with the sanitizers takes far longer than the run."""
    files = [ROOT / 'tests' / fixture, *sources]
    key = (COMPILER, tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files), tuple(map(str, extra)))
    if key not in _programs:
        if not _programs_folder:
            _programs_folder.append(tempfile.TemporaryDirectory(prefix='amiwind-chim-'))
        tmp = Path(tempfile.mkdtemp(dir=_programs_folder[0].name))
        from project_version import generate_native
        generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'check'
        cmd = [COMPILER, '-std=gnu89', '-O1', '-g', *WARN, '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
               '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + str(tmp), '-I' + str(SRC),
               *map(str, files), *extra, '-lm', '-o', str(exe)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        test.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        _programs[key] = exe
    return _programs[key]


def compile_and_run(test, fixture, sources, arguments_sets=((),), extra=(), cwd=None):
    sources = [Path(p) for p in sources]
    if any(p.name in MAP_PATH_USERS for p in sources) and not any(p.name == 'aw_mappath.c' for p in sources):
        sources.append(SRC / 'aw_mappath.c')
    exe = compiled(test, fixture, sources, extra)
    with tempfile.TemporaryDirectory(prefix='amiwind-chim-') as tmp:
        outputs = []
        for argv in arguments_sets:
            result = subprocess.run([str(exe), *map(str, argv)], cwd=cwd or tmp, capture_output=True, text=True,
                                    env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'), timeout=run_limit())
            test.assertEqual(result.returncode, 0, ' '.join(map(str, argv)) + ': ' + result.stdout + result.stderr)
            outputs.append(result.stdout)
        return outputs


class ChimHookContractTests(unittest.TestCase):
    """The hooks CHIM needs in the legacy files stay small and in place; each
    is a NULL pointer test unless chim/world.cwi exists."""

    def test_physics_freezes_only_non_clients_before_any_work(self):
        text = (SRC / 'sv_phys.c').read_text()
        loop = text[text.index('void SV_Physics (void)'):]
        loop = loop[:loop.index('sv.time += host_frametime;')]
        free = loop.index('if (ent->free)')
        frozen = loop.index('if (aw_chim_frozen && i > svs.maxclients && aw_chim_frozen (ent))')
        self.assertLess(free, frozen)
        self.assertLess(frozen, loop.index('force_retouch'))
        self.assertLess(frozen, loop.index('SV_Physics_Client'))

    def test_towns_with_a_frame_map_cross_no_regions(self):
        text = (SRC / 'aw_region.c').read_text()
        for fn, hook in (('const char *AW_RegionWorldModel', 'chim_map(name))!=NULL){'),
                         ('int AW_RegionCrossing', 'if(chim_running())return 0;'),
                         ('const char *AW_RegionAhead', 'chim_running())return NULL;'),
                         ('int AW_RegionContains', 'chim_running())return 1;')):
            body = text[text.index(fn):]
            body = body[:body.index('\n}')]
            self.assertIn(hook, body, fn)

    def test_spawn_loads_the_ring_before_placing_the_player(self):
        text = (SRC / 'aw_scene.c').read_text()
        spawn = text[text.index('void AW_SceneSpawn(edict_t *p) {'):]
        first = spawn.index('if(aw_chim_spawn)aw_chim_spawn(')
        # Arrivals are placed through arrival_place (AW_MapPlace and the interior clearance).
        self.assertLess(first, spawn.index('arrival_place('))
        self.assertLess(first, spawn.index('AW_InteriorPlace('))
        self.assertIn('next.arrival:p->v.origin', spawn[first:first + 120])

    def test_hook_pointers_are_defined_once(self):
        defined = {}
        for path in SRC.glob('*.c'):
            for name in ('aw_chim_map_begin', 'aw_chim_map_end', 'aw_chim_link', 'aw_chim_clip',
                         'aw_chim_player', 'aw_chim_frozen', 'aw_chim_spawn'):
                text = path.read_text(errors='replace')
                if ('(*%s)(' % name) in text and 'extern' not in text.split('(*%s)(' % name)[0].splitlines()[-1]:
                    defined.setdefault(name, []).append(path.name)
        self.assertEqual({k: len(v) for k, v in defined.items()},
                         {k: 1 for k in ('aw_chim_map_begin', 'aw_chim_map_end', 'aw_chim_link', 'aw_chim_clip',
                                         'aw_chim_player', 'aw_chim_frozen', 'aw_chim_spawn')})


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'install a host C compiler')
class RunLimitTests(unittest.TestCase):
    """The limit of one compiled check is 300 s and only ever grows with the machine's slowness factor."""

    def test_floor_and_factor(self):
        self.assertEqual(run_limit({}), 300)
        self.assertEqual(run_limit({'AMIWIND_TEST_TIMEOUT_FACTOR': '4.5'}), 1350)
        self.assertEqual(run_limit({'AMIWIND_TEST_TIMEOUT_FACTOR': '0.1'}), 300)
        self.assertEqual(run_limit({'AMIWIND_TEST_TIMEOUT_FACTOR': 'fast'}), 300)


class ChimZoneTests(unittest.TestCase):
    def test_zone_fit_lru_locks_banks_and_stress(self):
        out = compile_and_run(self, 'aga_chim_zone_test.c', [SRC / 'chim/chim_zone.c'])
        self.assertIn('chim zone ok', out[0])
        # Automatic extra memory: 16 MiB gives nothing; 64, 128, 512 MiB, 1 and 3 GiB over one to
        # three regions give the expected banks, each under 2 GiB (chim_zone.c ChimZone_Auto*).
        self.assertIn('auto sizing ok', out[0])
        self.assertIn('many banks ok', out[0])


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'install a host C compiler')
class ChimPrefetchTests(unittest.TestCase):
    """Read-ahead into spare Fast RAM (chim_prefetch.c, CHIM-CROSSING-SYNC-LOAD-43) with the real zone."""

    def test_baseline_plan_reads_hysteresis_eviction_and_budget(self):
        out = compile_and_run(self, 'aga_chim_prefetch_test.c',
                              [SRC / 'chim/chim_zone.c', SRC / 'chim/chim_prefetch.c'])[0]
        # 16 MiB machine (no bank survives a map change): off, nothing read or held.
        self.assertIn('baseline ok', out)
        # The 2x2 block at the player's corner, the neighbour walked towards first, then the cell, then the ring.
        self.assertRegex(out, r'plan 0,1 (1,0 1,1|1,1 1,0) 0,0 ')
        for line in ('reads ok', 'hysteresis ok', 'evict first ok', 'budget ok', 'standing ok', 'chim prefetch ok'):
            self.assertIn(line, out)
        self.assertIn('corner: 0 plan changes', out)

    def test_off_path_and_wiring(self):
        world = (SRC / 'chim/chim_world.c').read_text()
        read = world[world.index('int Chim_PackRead (chim_pack_t *pack'):]
        read = read[:read.index('\n}\n')]
        # RAM first only for file-table files; the disk read and its counters otherwise, as before.
        self.assertIn('pack->row >= 0 && ChimPrefetch_Read (pack->row, offset, out, bytes)', read)
        self.assertIn('chim_world.reads++;', read)
        prefetch = (SRC / 'chim/chim_prefetch.c').read_text()
        self.assertIn('return prefetch_on && ChimZone_PersistentBytes () > 0;', prefetch)
        self.assertIn('static int	prefetch_on = 1;', prefetch)
        # Settings and reports as "chim" subcommands: no new registered commands or cvars.
        self.assertNotIn('Cvar_RegisterVariable', prefetch)
        self.assertIn('ChimPrefetch_Command (argc, argv);', world)
        zone = (SRC / 'chim/chim_zone.c').read_text()
        # Without read-ahead blocks the eviction walk is the first method's.
        self.assertIn('if (prefetch_blocks || only)', zone)
        self.assertIn('chim/chim_prefetch.c', (ROOT / 'engine/aga/Makefile').read_text())


def boxes(n, size=48, step=128):
    return [((i % 20 * step, i // 20 * step, 0), (i % 20 * step + size, i // 20 * step + size, size)) for i in range(n)]


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'install a host C compiler')
class ChimBrushTests(unittest.TestCase):
    """model.c's decoders into a CHIM arena (the test includes model.c)."""

    def run_mode(self, mode, images):
        from chim_fixture import box_bsp
        with tempfile.TemporaryDirectory(prefix='amiwind-chim-bsp-') as tmp:
            paths = []
            for k, kwargs in enumerate(images):
                path = Path(tmp) / ('m%d.bsp' % k)
                path.write_bytes(box_bsp(**kwargs))
                paths.append(path)
            return compile_and_run(self, 'aga_chim_brush_test.c', [], [(mode, *paths)], cwd=tmp)[0]

    def test_arena_decode_matches_hunk_image_and_stream(self):
        # One box, and 300 boxes whose large lumps span several 16 KiB slices.
        out = self.run_mode('miptex', [dict(boxes=boxes(1)), dict(boxes=boxes(300), lighting=40000,
                                                                     entities=b'{\n"classname" "func_wall"\n}\n\0')])
        self.assertEqual(out.count(' ok'), 2, out)
        for line in out.splitlines():
            fields = dict(f.split('=') for f in line.split() if '=' in f)
            # The bound holds and is not wildly above the decoded size.
            self.assertLessEqual(int(fields['used']), int(fields['bound']))
            self.assertLess(int(fields['bound']), 3 * int(fields['used']) + 4096, line)

    def test_texture_references_resolve_through_the_arena(self):
        out = self.run_mode('refs', [dict(boxes=boxes(1), texture_ids=[3]),
                                     dict(boxes=boxes(200), texture_ids=[5], lighting=20000)])
        self.assertEqual(out.count(' ok'), 2, out)

    def test_chained_point_hull_decodes_into_hull0_only(self):
        from chim_fixture import chain_bsp
        with tempfile.TemporaryDirectory(prefix='amiwind-chim-chain-') as tmp:
            path = Path(tmp) / 'chain.bsp'
            path.write_bytes(chain_bsp([((i * 100, 0, 0), (i * 100 + 48, 48, 48)) for i in range(40)]))
            out = compile_and_run(self, 'aga_chim_brush_test.c', [], [('dag', path)], cwd=tmp)[0]
        self.assertIn('chain decoded', out)

    def test_more_than_one_submodel_is_refused(self):
        out = self.run_mode('reject', [dict(boxes=boxes(2), models=2)])
        self.assertIn('rejected', out)

    def test_frame_map_loads_as_a_world_with_the_frame_bounds(self):
        """The frame map's world as tools/chim/frame_map.py writes it (docs/chim/WORLD_FORMAT.md,
        "Activation") loads in the engine with the frame's bounds."""
        from chim import format as F
        from chim.frame_map import FRAME_KEY, empty_world, entity_text, frame_bounds
        with tempfile.TemporaryDirectory(prefix='amiwind-chim-map-') as tmp:
            write_test_world(tmp)
            cell, lo, hi = frame_bounds(tmp)
            lumps = empty_world(lo, hi)
            lumps[0] = entity_text([{'classname': 'worldspawn', FRAME_KEY: '%d %d' % cell},
                                    {'classname': 'info_player_start', 'origin': '64 64 40'}])
            data = F.brush_image(lumps)[0]
            lumps = F.read_brush_image(data)
            self.assertIn(b'"_chim_frame" "0 0"', lumps[0])
            self.assertIn(b'"classname" "info_player_start"', lumps[0])
            mins = struct.unpack_from('<3f', lumps[14])
            maxs = struct.unpack_from('<3f', lumps[14], 12)
            self.assertEqual(mins[:2], (LOW, LOW))
            self.assertEqual(maxs[:2], (LOW + GRAIN * NX, LOW + GRAIN * NX))
            path = Path(tmp) / 'chimtest.bsp'
            path.write_bytes(data)
            out = compile_and_run(self, 'aga_chim_brush_test.c', [], [('miptex', path)], cwd=tmp)[0]
            self.assertIn(' ok', out)

    def test_arena_overflow_stops_instead_of_overwriting(self):
        out = self.run_mode('overflow', [dict(boxes=boxes(50))])
        self.assertIn('overflow stopped', out)

    def test_bad_brush_data_ends_the_load_not_the_game(self):
        # CHIM-BRUSH-BAD-DATA-35: a damaged image is "chunk unavailable" (image 0, stream -1), never Sys_Error.
        out = self.run_mode('bad', [dict(boxes=boxes(1)), dict(boxes=boxes(300), lighting=40000)])
        self.assertEqual(out.count('bad data refused'), 2, out)


LOW, GRAIN, NX, SECTOR = -384.0, 128, 6, 3
# pid, model, origin, yaw. Model 0 is placed twice (shared); placement 1
# reaches into the chunk east of its owner, placement 4 into the one west.
PLACEMENTS = [(0, 0, (32.0, 32.0, 0.0), 0.0), (1, 1, (124.0, 64.0, 0.0), 0.0), (2, 0, (-200.0, -200.0, 0.0), 90.0),
              (3, 1, (64.0, -64.0, 0.0), 45.0), (4, 1, (0.0, 32.0, 0.0), 0.0), (5, 2, (-330.0, -330.0, 0.0), 0.0)]
MODEL_BOXES = [[((-16, -16, 0), (16, 16, 64))], [((-8, -40, 0), (8, 40, 32))], [((-20, -20, 0), (20, 20, 40))]]
# TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47), the sight world (write_test_world sight=True): model 3 is a
# solid sprite tree's collision as the builder keeps it (no faces, a point hull of convex pieces: chim_fixture.chain_bsp)
# under the sprite recipe's name, model 4 a room's collision-only wall tile (no faces) under its mesh's name, and model 1
# (drawn) gets a flora name. Placement 6 is the tree's collision at 180 150, placement 7 the wall tile at -120 150; in the
# room (write_test_room sight=True) placement 4 is the tree's collision at 40 60, placement 5 the wall tile at -30 -20.
SIGHT_BOXES = [[((-16, -16, 0), (16, 16, 64))], [((-16, -16, 0), (16, 16, 64))]]
SIGHT_NAMES = {1: 'f/flora_bc_shelf_01@s1', 3: 'f/flora_tree_ac_01@s1#collision_only', 4: 'i/in_v_arena_01@s1@tile5,0'}
SIGHT_PLACEMENTS = [(6, 3, (180.0, 150.0, 0.0), 0.0), (7, 4, (-120.0, 150.0, 0.0), 0.0)]


def chunk_of(x, y):
    clamp = lambda v: min(NX - 1, max(0, int((v - LOW) // GRAIN)))
    return clamp(x), clamp(y)


def placed_box(origin, yaw, lo, hi):
    """The engine's drawn box of a yawed placement (aw_scenery.c, chim_chunks.c)."""
    import math
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    xs, ys = [], []
    for cx in (lo[0], hi[0]):
        for cy in (lo[1], hi[1]):
            xs.append(origin[0] + cx * c - cy * s)
            ys.append(origin[1] + cx * s + cy * c)
    return (min(xs) - 1, min(ys) - 1), (max(xs) + 1, max(ys) + 1)


def set_world_version(root, major, minor):
    """Every CHIM file's header version (bytes 8..11, big-endian major and minor)."""
    for path in sorted((Path(root) / 'chim').rglob('*')):
        if path.is_file():
            data = bytearray(path.read_bytes())
            assert data[:4] == b'CHIM'
            struct.pack_into('>HH', data, 8, major, minor)
            path.write_bytes(bytes(data))


# World format 0.8 (EXPERIMENTAL; tests/test_chim_placed_format.py): the placements' three angles (pitch, yaw, roll);
# placement 0 is tilted, placement 3 tilted and yawed, the others keep their yaw.
PLACED_ANGLES = {0: (10.0, 0.0, 20.0), 3: (-12.0, 45.0, 8.0)}
# drops of the standing box over placement 0 (x, y): start and end height
PLACED_DROPS = [(32.0, 32.0), (40.0, 26.0), (22.0, 41.0), (47.0, 47.0), (16.0, 20.0)]


def placed_expected(origin, angles, boxes, x, y):
    """Where a standing box dropped at (x, y) first touches a placed model of boxes turned by the angles: the highest
    point of the turned pieces inside the box's footprint, less the box's floor (the exact Minkowski sum), or None."""
    import numpy as np
    from itertools import product
    from scipy.optimize import linprog
    from scipy.spatial import ConvexHull
    from chim.placed import model_matrix
    from player_hull import MINS, MAXS
    m = model_matrix(angles)
    best = None
    for lo, hi in boxes:
        pts = np.array(list(product(*zip(lo, hi))), float) @ m.T + np.asarray(origin)
        eq = ConvexHull(pts).equations
        res = linprog([0, 0, -1], A_ub=eq[:, :3], b_ub=-eq[:, 3],
                      bounds=[(x + MINS[0], x + MAXS[0]), (y + MINS[1], y + MAXS[1]), (None, None)])
        if res.status == 0:
            top = -res.fun - MINS[2]
            best = top if best is None else max(best, top)
    return best


def write_test_world(root, first=0, story=(), rows=False, refs=False, placed=False, reach_refs=False, sight=False):
    """first: the world's placement ids before this frame (an earlier frame); story: placement ids flagged
    story hidden (format 0.5); placed: world format 0.8 (56-byte records with PLACED_ANGLES, piece tables);
    reach_refs (with placed): world format 0.9, the reach copies written as references (chim.reach);
    sight: the sight world's two models with no faces, their placements and the models' names (SIGHT_*)."""
    from chim_fixture import box_bsp, chain_bsp, miptex, pack_order, placement, terrain_bsp, write_world
    boxes_of = MODEL_BOXES + (SIGHT_BOXES if sight else [])
    placements = PLACEMENTS + (SIGHT_PLACEMENTS if sight else [])
    models = [box_bsp(MODEL_BOXES[0], texture_ids=[0]), box_bsp(MODEL_BOXES[1], texture_ids=[1]),
              box_bsp(MODEL_BOXES[2], texture_ids=[2], lighting=40000)] + \
        ([chain_bsp(boxes) for boxes in SIGHT_BOXES] if sight else [])
    if placed:
        import numpy as np
        from itertools import product
        from chim import format as F
        from chim import placed as P
        tables = []
        for m, boxes in enumerate(boxes_of):
            lumps = F.read_brush_image(models[m])
            lumps[4] = P.piece_table([(np.array(list(product(*zip(lo, hi))), float),) for lo, hi in boxes])
            models[m] = F.brush_image(lumps)[0]
            tables.append(lumps[4])
    textures = [miptex('surface%d' % i, seed=i) for i in range(4)]
    order = pack_order(NX, NX, SECTOR)
    index = {c: i for i, c in enumerate(order)}
    owned = {c: [] for c in order}
    reach = {c: [] for c in order}
    for pid, model, origin, yaw in placements:
        lo, hi = placed_box(origin, yaw, *boxes_of[model][0])
        box = (lo + (origin[2] + boxes_of[model][0][0][2] - 1,), hi + (origin[2] + boxes_of[model][0][1][2] + 1,))
        if placed:
            import math
            angles = PLACED_ANGLES.get(pid, (0.0, yaw, 0.0))
            plo, phi = P.placed_box(origin, angles, *boxes_of[model][0])
            lo, hi = tuple(v - 1 for v in plo[:2]), tuple(v + 1 for v in phi[:2])
            box = ([math.floor(v - 1) for v in plo], [math.ceil(v + 1) for v in phi])
        owner = chunk_of(*origin[:2])
        a, b = chunk_of(*lo), chunk_of(*hi)
        touched = {(x, y) for x in range(a[0], b[0] + 1) for y in range(a[1], b[1] + 1)} - {owner}
        if placed:
            rec = P.placement(pid + first, 1000 + pid, model, origin, angles, index[owner], 0, 0, box, 1,
                              story_hidden=pid in story)
        else:
            rec = placement(pid + first, 1000 + pid, model, origin, yaw, index[owner], box, story_hidden=pid in story)
        owned[owner].append(rec)
        for c in sorted(touched):
            reach[c].append(rec)
    chunks = {}
    for cx, cy in order:
        x0, y0 = LOW + cx * GRAIN, LOW + cy * GRAIN
        # Flat ground at 0; the south-west corner chunk is a pond (ground -40, water 0).
        terrain = terrain_bsp((x0, y0, x0 + GRAIN, y0 + GRAIN), -40.0 if (cx, cy) == (0, 0) else 0.0, 0.0)
        chunks[(cx, cy)] = (owned[(cx, cy)], reach[(cx, cy)], terrain)

    # Each chunk sees the chunks next to it (and itself), as the builder's rows always do.
    def sees(a, b):
        return max(abs(order[a][0] - order[b][0]), abs(order[a][1] - order[b][1])) <= 1
    # Placement lists: a view from the chunk at (64, 64) does not see placement 3.
    view = index[chunk_of(64.0, 64.0)]

    def sees_placement(a, pid):
        return not (a == view and pid == 3 + first)
    write_world(root, (0, 0), (LOW, LOW), GRAIN, NX, NX, chunks, models, textures, len(placements),
                dict(draw_distance=200.0, hysteresis=32.0, prefetch_margin=64.0, collision_margin=48.0), sees, SECTOR,
                {0: (0,), 1: (1,), 2: (2,), **({3: (), 4: ()} if sight else {})}, sees_placement=sees_placement,
                lead=((5, 5), first) if first else None, rows=rows, refs=refs, placed=placed, reach=reach_refs,
                names=SIGHT_NAMES if sight else None)
    if rows:
        set_world_version(root, 0, 6)
    if placed:
        lines = ['angles %d %r %r %r' % (pid, *(float(np.float32(v)) for v in PLACED_ANGLES.get(pid, (0.0, yaw, 0.0))))
                 for pid, _, _, yaw in placements]
        lines += ['drop %r %r 200.0 -20.0' % xy for xy in PLACED_DROPS]
        (Path(root) / 'placed.txt').write_text('\n'.join(lines) + '\n', encoding='ascii', newline='\n')
    return sum(len(r) for r in reach.values())


def write_test_room(root, sight=False, stream=False):
    """chim/rooms/doorroom.crm on the test world's store, written by the builder's room record writer
    (tools/chim/interior.py room_record): placement 0 is a door (reference 1001, model 1 at 124 64, yaw 0),
    placement 1 a plain box (reference 1002, model 0 at -100 -100), placement 2 an expansion's box (REF-IDENTITY-
    MERGED-MASTER-66: Tribunal's reference 1003 by the merged master's number, 2^22 + 1003, model 0 at -100 60) and
    placement 3 another plain box (reference 1004, model 0 at 40 -100; an even count keeps the room's model pointers
    aligned on a 64-bit host, chim_room.c lays them after 9 floats a placement). sight (the sight world's store):
    placement 4 a solid sprite tree's collision (reference 1005, model 3 at 40 60) and placement 5 a collision-only wall
    tile (reference 1006, model 4 at -30 -20). stream (ROOM-FIRST-LOAD-SLOW-67): two more placements, model 2 (larger
    than the loading buffer, so it streams; reference 1007 at 100 -60) and model 0 (reference 1008 at 140 -100), the
    record listing models 0, 1, 2 in that order. Placements 1 and 2 carry a light level of their own, 25 and 76
    (MIST-STATIC-WHITE-SCREEN-79). Returns the record's references."""
    import math
    from chim import placed as P
    from chim.interior import read_room_record, room_record, with_light
    records, refs = [], []
    boxes_of = MODEL_BOXES + SIGHT_BOXES
    rows = [(0, 1001, 1, (124.0, 64.0, 0.0)), (1, 1002, 0, (-100.0, -100.0, 0.0)),
            (2, (1 << 22) | 1003, 0, (-100.0, 60.0, 0.0)), (3, 1004, 0, (40.0, -100.0, 0.0))]
    if sight:
        rows += [(4, 1005, 3, (40.0, 60.0, 0.0)), (5, 1006, 4, (-30.0, -20.0, 0.0))]
    if stream:
        # and a plain box (reference 1008, model 0 at 140 -100) to keep the count even
        rows += [(len(rows), 1007, 2, (100.0, -60.0, 0.0)), (len(rows) + 1, 1008, 0, (140.0, -100.0, 0.0))]
    for pid, ref, model, origin in rows:
        angles = (0.0, 0.0, 0.0)
        lo, hi = P.placed_box(origin, angles, *boxes_of[model][0])
        box = ([math.floor(v - 1) for v in lo], [math.ceil(v + 1) for v in hi])
        records.append(with_light(P.placement(pid, ref, model, origin, angles, 0, 0, 0, box, 1),
                                  {1: 25, 2: 76}.get(pid, 0)))
        refs.append(ref)
    data = room_record(((-140.0, -140.0, -1.0), (180.0, 120.0, 70.0)),
                       [0, 1] + ([3, 4] if sight else []) + ([2] if stream else []), records)
    (Path(root) / 'chim/rooms').mkdir(parents=True, exist_ok=True)
    (Path(root) / 'chim/rooms/doorroom.crm').write_bytes(data)
    return [p['ref'] for p in read_room_record(data)['placements']]


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'install a host C compiler')
def write_big_world(root):
    """24 x 24 chunks of 128 units (Balmora's 576), 400 placements of 40 models."""
    from chim_fixture import box_bsp, miptex, pack_order, placement, terrain_bsp, write_world
    nx, grain, low = 24, 128, -1536.0
    models = [box_bsp([((-12, -12, 0), (12, 12, 24 + m))], texture_ids=[m % 3]) for m in range(40)]
    textures = [miptex('surface%d' % i, seed=i) for i in range(4)]
    order = pack_order(nx, nx, 3)
    index = {c: i for i, c in enumerate(order)}
    chunks = {c: ([], [], None) for c in order}
    owned = {c: [] for c in order}
    for pid in range(400):
        x = low + 40 + (pid % 20) * 150.0
        y = low + 40 + (pid // 20) * 150.0
        c = (int((x - low) // grain), int((y - low) // grain))
        owned[c].append(placement(pid, pid, pid % 40, (x, y, 0.0), 0.0, index[c],
                                  ((x - 13, y - 13, -1), (x + 13, y + 13, 25 + pid % 40))))
    for cx, cy in order:
        x0, y0 = low + cx * grain, low + cy * grain
        chunks[(cx, cy)] = (owned[(cx, cy)], [], terrain_bsp((x0, y0, x0 + grain, y0 + grain), 0.0))
    # The builder's ring settings (draw 540 + hysteresis 96, prefetch 256).
    write_world(root, (0, 0), (low, low), grain, nx, nx, chunks, models, textures, 400, None, None, 3,
                {m: (m % 3,) for m in range(40)})


def write_seam_world(root, refs=False, terc=False):
    """A 4 x 4 chunk frame written by the CHIM builder (tests/test_chim_format.py's fixture) on
    ground that steps up in every other chunk column and row, so near most chunk borders the
    highest ground under the standing box is the neighbour's. Writes seam.txt (x y stand) for
    points near every inner border and visits.txt (x y z) for points over the whole frame.
    Returns how many seam samples stand on the neighbour's ground. terc: False, True (the compact terrain pack)
    or 'generate' (the generate pack)."""
    import random
    import numpy as np
    from test_chim_format import fixture
    from chim.validate import ground_max
    from player_hull import MINS, MAXS

    # Vertex heights every 128 units (two tiles per chunk): at each inner border the ground
    # falls gently towards it and rises steeply after it, in x and in y.
    steps = (0.0, 5.0, 0.0, 90.0, 80.0, 170.0, 160.0, 250.0, 240.0)
    vertex = [-512.0 + 128.0 * i for i in range(len(steps))]

    def ground(x, y):
        return float(np.interp(x, vertex, steps) + 0.5 * np.interp(y, vertex, steps))

    _, source = fixture(Path(root), heights_of=ground,
                        settings={'grain': 256, 'sector_chunks': 2, **({'terrain_refs': 'on'} if refs else {}),
                                  **({'terrain_pack': terc if isinstance(terc, str) else 'compact'} if terc else {})})
    rows, neighbour = [], 0
    for border in (-256, 0, 256):
        for along in (-470.3, -301.7, -130.9, 41.3, 207.7, 388.1):
            for d in (-7.0, -3.5, -1.0, 1.0, 3.5, 7.0):
                for x, y in ((border + d, along), (along, border + d)):
                    lo, hi = (x + MINS[0], y + MINS[1]), (x + MAXS[0], y + MAXS[1])
                    top = ground_max(source, lo[0], lo[1], hi[0], hi[1])
                    # the highest ground inside the point's own chunk alone
                    cx0, cy0 = (x + 512) // 256 * 256 - 512, (y + 512) // 256 * 256 - 512
                    own = ground_max(source, max(lo[0], cx0), max(lo[1], cy0),
                                     min(hi[0], cx0 + 256), min(hi[1], cy0 + 256))
                    neighbour += top > own + 1.0
                    rows.append('%.3f %.3f %.4f' % (x, y, top - MINS[2]))
    (Path(root) / 'seam.txt').write_text('\n'.join(rows) + '\n')
    rng = random.Random(33)
    pts = []
    for _ in range(4000):
        x, y = rng.uniform(-500, 500), rng.uniform(-500, 500)
        pts.append('%.3f %.3f %.3f' % (x, y, ground(x, y) + rng.uniform(-30, 40)))
    (Path(root) / 'visits.txt').write_text('\n'.join(pts) + '\n')
    return neighbour


class ChimWorldTests(unittest.TestCase):
    """The CHIM world through aw_scenery.c's hooks, world.c and r_efrag.c."""

    SOURCES = [SRC / 'chim' / n for n in ('chim_format.c', 'chim_zone.c', 'chim_models.c', 'chim_chunks.c', 'chim_graft.c',
                                          'chim_world.c', 'chim_statics.c', 'chim_far.c', 'chim_cuts.c',
                                          'chim_prefetch.c', 'chim_placed_clip.c', 'chim_terc.c', 'chim_thgt.c',
                                          'chim_room.c')] + \
        [SRC / n for n in ('aw_fastrelease.c', 'aw_scenery.c', 'world.c', 'r_efrag.c', 'mathlib.c', 'aw_format.c', 'aw_harvest.c',
                           'aw_harvest_runtime.c', 'aw_harvest_proxy.c', 'aw_state.c', 'aw_blockfile.c', 'aw_zstd.c')]
    PACKED = 0      # the block length the world's files are packed with (PackedChimWorldTests); 0: as they are

    def run_world(self, modes, with_data=True, env=None, big=False, seam=False, first=0, story=(), rows=False,
                  far=False, extra=(), refs=False, region=None, placed=False, reach=False, terc=False, room=False,
                  sight=False, stream=False):
        with tempfile.TemporaryDirectory(prefix='amiwind-chim-world-') as tmp:
            if region:
                from chim_fixture import write_region_world
                write_region_world(tmp, region)
                with_data = False
            if far:
                # The frame map's far terrain (tools/chim/far.py), frame 0 0 (centre 0 0): 9 x 7 samples.
                import numpy as np
                from chim.far import encode
                grid = np.fromfunction(lambda j, i: i * 4 + j * 5, (7, 9)).astype(np.int16)
                (Path(tmp) / 'maps').mkdir()
                (Path(tmp) / 'maps/chimtest.far').write_bytes(encode((0, 0), -4096, -3072, 1024, grid, 4))
            if seam:
                self.assertGreater(write_seam_world(tmp, refs, terc), 20)
            elif big:
                write_big_world(tmp)
            elif with_data:
                self.assertGreater(write_test_world(tmp, first, story, rows, refs, placed, reach, sight), 0)
                if room:
                    # the record keeps each placement's reference: the door's is what the hinged door table keys
                    self.assertEqual(write_test_room(tmp, sight, stream),
                                     [1001, 1002, (1 << 22) | 1003, 1004] + ([1005, 1006] if sight else []) +
                                     ([1007, 1008] if stream else []))
                if rows:
                    self.assertTrue(list(Path(tmp).glob('chim/frames/*/*/r*/s*.ccs')))
            if self.PACKED and (Path(tmp) / 'chim/world.cwi').is_file():
                from blockfile_fixture import pack_world
                self.assertGreater(pack_world(tmp, self.PACKED)[0], 0)
            old = dict(os.environ)
            os.environ.update(env or {})
            try:
                return compile_and_run(self, 'aga_chim_world_test.c', self.SOURCES, [(m,) for m in modes], cwd=tmp,
                                       extra=extra)
            finally:
                os.environ.clear()
                os.environ.update(old)

    def test_legacy_data_sets_no_hook_and_loads_nothing(self):
        out = self.run_world(['legacy'], with_data=False)
        self.assertIn('legacy ok', out[0])

    def test_map_without_a_frame_stays_legacy(self):
        out = self.run_world(['inactive'])
        self.assertIn('inactive ok', out[0])

    def test_extra_fast_ram_becomes_cache_banks_and_the_baseline_takes_none(self):
        out = self.run_world(['autoram'])[0]
        self.assertIn('autoram ok', out)
        self.assertIn('CHIM cache off (not enough extra Fast RAM, standard memory)', out)
        self.assertIn('CHIM cache 97 MiB in 2 banks (automatic)', out)

    def test_ring_sharing_placements_collision_streaming_and_map_change(self):
        out = self.run_world(['ring'])[0]
        self.assertIn('reach copies ok', out)
        self.assertIn('ring ok', out)
        # the shared conversion's frame half (CHIM-FRAME-SOURCE-CONVERSION-59, aw_world.c)
        self.assertIn('frame conversion ok', out)
        # Three distinct models were placed six times: each read once.
        walk = [l for l in out.splitlines() if l.startswith('walk:')][0]
        self.assertIn('model loads 1,', walk)

    def test_small_zone_evicts_reloads_and_the_frame_world_catches_up(self):
        out = self.run_world(['evict'], env={'CHIM_ZONE_KIB': '150', 'CHIM_VERBOSE': '1'})[0]
        self.assertIn('evict ok', out)
        # A rebuild without room is said once per run of failures, then retried.
        self.assertLessEqual(out.count('no room for the frame world'), 3, out)

    def test_full_zone_never_leaves_the_player_without_ground(self):
        # CHIM-CHUNK-LOAD-FAIL-33: a model with no room keeps neither its chunk's ground nor its other
        # placements out (partial activation), loads do not chase each other, and the model follows
        # when there is room. The first method (chim_release 0, chim_partial 0) leaves the hole.
        out = self.run_world(['fullzone'])[0]
        self.assertIn('fullzone ok', out)
        self.assertIn('fullzone default: 0 of', out)
        first = self.run_world(['fullzone'], env={'CHIM_FIRST_METHOD': '1'})[0]
        self.assertIn('fullzone ok', first)
        line = [l for l in first.splitlines() if l.startswith('fullzone first method:')][0]
        holes, steps = map(int, line.split(': ')[1].split(' steps')[0].split(' of '))
        self.assertEqual(holes, steps)

    def test_full_zone_standing_still_keeps_the_drawn_set(self):
        # CHIM-ZONE-RELEASE-FLICKER-42: with the room split by locked blocks, releasing farther chunks cannot
        # make one run for the nearer chunk's model, so none goes (chim_release 2) and the drawn set stays the
        # same while the player stands still; the first method (chim_release 1) released and re-activated them.
        out = self.run_world(['flicker'])[0]
        self.assertIn('flicker ok', out)
        self.assertIn('flicker chim_release 2: 0 changes', out)
        first = self.run_world(['flicker'], env={'CHIM_RELEASE': '1'})[0]
        self.assertIn('flicker ok', first)
        self.assertNotIn('flicker chim_release 1: 0 changes', first)

    def test_flight_over_a_low_frame_keeps_drawing(self):
        # CHIM-RED-MOUNTAIN-SOLID-SKY-43: at 6,000 over a frame whose map closes at 2,048 the eye's leaf is empty,
        # its PVS row is the ground's, the ring and the placements stay, and every face is inside its node box
        out = self.run_world(['flight'])[0]
        self.assertIn('flight ok', out)

    def test_index_keeps_file_rows_without_their_paths(self):
        # CHIM-ZONE-RELEASE-FLICKER-42: the file table's paths are written again from each row (the zone keeps
        # some 600 KiB more on the whole island); every row still opens; built with CHIM_INDEX_KEEP_PATHS 1 it
        # keeps them all (the first method).
        sizes = {}
        for keep in (0, 1):
            for rows in (False, True):
                out = self.run_world(['paths'], rows=rows, extra=['-DCHIM_INDEX_KEEP_PATHS=%d' % keep])[0]
                self.assertIn('paths ok', out)
                line = [l for l in out.splitlines() if l.startswith('paths: keep')][0]
                files, size = int(line.split(': ')[2].split(' files')[0]), int(line.split('blocks ')[1].split(' ')[0])
                sizes[keep, rows] = (files, size)
        for rows in (False, True):
            files = sizes[0, rows][0]
            self.assertGreaterEqual(sizes[1, rows][1] - sizes[0, rows][1], files * 33 - 64)

    def test_balmora_sized_frame_primes_in_linear_work(self):
        out = self.run_world(['bigframe'], big=True)[0]
        self.assertIn('bigframe ok', out)

    def test_more_than_64_placements_go_and_stay_gone(self):
        # CHIM-GONE-LIST-64-CAP-68: the frame's gone placements are a bit per placement it owns (chim_chunks.c
        # GoneBits, the frame block's third row): 80 of the 400 go in one stay and stay out through chunks leaving and
        # coming back, one comes back alone, an id of no loaded frame is refused and counted, a new map starts empty.
        # The old list held 64 a map and refused the 65th, which stayed drawn and solid.
        out = self.run_world(['gone'], big=True)[0]
        self.assertIn('gone ok', out)
        chunks = (SRC / 'chim' / 'chim_chunks.c').read_text(encoding='latin-1')
        self.assertNotIn('CHIM_GONE_PIDS', chunks)
        self.assertIn('return chim_frame.drawn + 2 * ((chim_frame.frame.owned_total + 7) >> 3);', chunks)
        self.assertIn('size = cells * (int)sizeof(short) + 3*bits + 16;', chunks)      # a window's slot the same
        # the movers' relink keeps a placement gone for its own reason out (chim_room.c)
        room = (SRC / 'chim' / 'chim_room.c').read_text(encoding='latin-1')
        self.assertIn('relink = relink && !ChimChunks_GoneNow (pid);', room)
        self.assertIn('grown = ChimChunks_GoneNow (pid) ? -1 : 1;', room)
        # the build's fit check counts the third row (tools/chim/heap.py)
        from chim import heap
        self.assertEqual(heap.CHUNK_INDEX_BIT_ROWS, 3)

    def test_spawn_grafts_the_ring_before_any_trace(self):
        out = self.run_world(['spawn'])[0]
        self.assertIn('spawn ok', out)

    def test_chunk_borders_stand_on_the_neighbours_ground(self):
        # Format 0.4 (seamless standing hull) through the engine's frame world, on a world the
        # CHIM builder wrote. Before 0.4 the neighbour's ground under the box was not felt.
        out = self.run_world(['seam'], seam=True)[0]
        self.assertIn('seam ok', out)
        print([l for l in out.splitlines() if l.startswith('seam:')][-1])

    def test_a_jump_across_a_full_zone_lands(self):
        out = self.run_world(['jump'], env={'CHIM_ZONE_KIB': '150'})[0]
        self.assertIn('jump ok', out)
        print([l for l in out.splitlines() if l.startswith('jump pool')])

    def test_standing_still_in_a_small_zone_reads_nothing(self):
        out = self.run_world(['still'], env={'CHIM_ZONE_KIB': '150'})[0]
        self.assertIn('still ok', out)
        print([l for l in out.splitlines() if l.startswith('still room')])

    def test_frame_world_slots_reserved_at_map_start_and_ring_overrides(self):
        out = self.run_world(['slots'])[0]
        self.assertIn('slots ok', out)

    def test_cache_bank_keeps_models_across_a_map_change(self):
        out = self.run_world(['cache'])[0]
        self.assertIn('cache ok', out)

    # CHIM-REBUILD-COST-33 ("don't block the traffic"): the incremental frame world.
    def test_incremental_frame_world_equals_the_full_rebuild(self):
        # Frame by frame on a walk with a jump: the same leaves, contents, vis rows, ground,
        # placement and static efrags and edict leaves as the full rebuild (chim_graft_mode 0),
        # with only the chunks that join copied (one layout when the ring arrives).
        out = self.run_world(['graftmodes'])[0]
        self.assertIn('graftmodes ok', out)
        print([l for l in out.splitlines() if l.startswith('graftmodes ')])

    def test_incremental_frame_world_equals_the_full_rebuild_in_a_balmora_sized_frame(self):
        out = self.run_world(['graftmodes'], big=True, env={'CHIM_BIG': '1'})[0]
        self.assertIn('graftmodes ok', out)
        print([l for l in out.splitlines() if l.startswith('graftmodes ')])

    def test_chunks_join_within_the_frame_budget_and_the_ground_stays(self):
        out = self.run_world(['budget'])[0]
        self.assertIn('budget ok', out)

    def test_a_ring_outgrowing_its_block_in_a_full_zone_keeps_the_nearest_ground(self):
        # CHIM-GRAFT-REPACK-EMPTY-33: v0.0.33 final3 dropped every chunk ("repacked (marks full): 0 chunks")
        # and the player fell under Seyda Neen. The default keeps the nearest chunks that fit the block;
        # the first method (chim_graft_trim 0) still empties the world.
        out = self.run_world(['trim'], big=True, env={'CHIM_BIG': '1'})[0]
        self.assertIn('trim ok', out)
        print([l for l in out.splitlines() if l.startswith('trim ')])
        first = self.run_world(['trim'], big=True, env={'CHIM_BIG': '1', 'CHIM_FIRST_METHOD': '1'})[0]
        self.assertIn('trim ok', first)

    def test_chunks_join_within_the_frame_budget_in_a_balmora_sized_frame(self):
        # One chunk a frame while walking: chunks wait, the nearest chunk without ground stays
        # farther than the collision margin, nothing is rebuilt whole.
        out = self.run_world(['budget'], big=True, env={'CHIM_BIG': '1'})[0]
        self.assertIn('budget ok', out)
        print([l for l in out.splitlines() if l.startswith('budget:')])

    # World format 0.5 (M2 Seyda Neen): the engine reads 0.4 to 0.7 (0.7: terrain references), refuses others with a line.
    def test_far_terrain_loads_with_the_frame_map_and_goes_with_it(self):
        # CHIM-FAR-TERRAIN-33: maps/<frame map>.far, low Hunk, fog hook; without it nothing is drawn.
        out = self.run_world(['far'], far=True)
        self.assertIn('far: the frame map', out[0])

    def test_world_formats_read_and_refused(self):
        out = self.run_world(['formats'])[0]
        self.assertIn('formats ok', out)

    def test_format_06_sector_row_folders(self):
        # Format 0.6 (M3 stage B): sector files in one folder per sector row, named by the index's file
        # table; the whole ring scenario runs on such a world.
        out = self.run_world(['ring'], rows=True)[0]
        self.assertIn('ring ok', out)

    def test_the_engine_reads_the_format_the_builder_writes(self):
        # The writer is never ahead of the reader: same major, the engine's newest minor at least the
        # builder's (chim/__init__.py FORMAT_VERSION; they change in the same merge).
        import re
        from chim import FORMAT_VERSION
        header = (SRC / 'chim' / 'chim_format.h').read_text()
        major = int(re.search(r'#define CHIM_FORMAT_MAJOR\s+(\d+)', header).group(1))
        minor = int(re.search(r'#define CHIM_FORMAT_MINOR\s+(\d+)', header).group(1))
        oldest = int(re.search(r'#define CHIM_FORMAT_MINOR_OLDEST\s+(\d+)', header).group(1))
        self.assertEqual(major, FORMAT_VERSION[0])
        self.assertLessEqual(oldest, FORMAT_VERSION[1])
        self.assertGreaterEqual(minor, FORMAT_VERSION[1])

    def test_terrain_references_run_the_whole_ring(self):
        # Format 0.7 (CHIM-REGION-MARGIN-STORAGE-36): every chunk's terrain is a TERR record in chunk-local
        # units, the flat ones one record; the graft moves each copy to its chunk (CopyGraft Shift). The
        # whole ring scenario (placements, collision, the pond's water, streaming, map change) holds.
        out = self.run_world(['ring'], refs=True)[0]
        self.assertIn('ring ok', out)

    def test_terrain_references_stand_on_the_neighbours_ground(self):
        # The builder's own terrain references (chim.build terrain_refs on): the standing hull moved by
        # the graft stands exactly on the highest ground under the box at every chunk border, as the
        # copies do (test_chunk_borders_stand_on_the_neighbours_ground).
        out = self.run_world(['seam'], seam=True, refs=True)[0]
        self.assertIn('seam ok', out)
        self.assertIn(' 0 off the ground', out)

    def test_compact_terrain_records_stand_and_collide_as_their_images(self):
        """World format 0.10 (EXPERIMENTAL, chim.terc): the same builder world with terrain references, its TERR records
        written compact; the engine expands them (chim_terc.c) to the same BSP29 bytes, so the seam walk (the standing
        hull at every chunk border, ground over the whole frame) prints the same lines as the plain world."""
        plain = self.run_world(['seam'], seam=True, refs=True)[0]
        packed = self.run_world(['seam'], seam=True, refs=True, terc=True)[0]
        self.assertIn('seam ok', packed)
        self.assertIn('terc records 0', plain)
        self.assertNotIn('terc records 0', packed)
        strip = lambda out: [l for l in out.splitlines() if not l.startswith('terc records')]    # noqa: E731
        self.assertEqual(strip(packed), strip(plain))

    def test_generated_terrain_records_stand_and_collide_as_their_images(self):
        """World format 0.11 (EXPERIMENTAL, chim.thgt): the same builder world with terrain references, its regular-path
        TERR records written as heights and facts; the engine generates their render part (chim_thgt.c), the same bytes,
        so the seam walk prints the same lines as on the plain world."""
        plain = self.run_world(['seam'], seam=True, refs=True)[0]
        made = self.run_world(['seam'], seam=True, refs=True, terc='generate')[0]
        self.assertIn('seam ok', made)
        self.assertIn('generated records 0', plain)
        self.assertNotIn('generated records 0', made)

        def strip(out):
            return [line for line in out.splitlines() if not line.startswith(('terc records', 'generated records'))]
        self.assertEqual(strip(made), strip(plain))

    def test_placement_ids_of_a_later_frame_of_a_world(self):
        # Ids run on across frames: this frame's ids start at 1,000 (an earlier frame in the index);
        # the whole ring scenario (placements once, reach copies, lists, collision) holds.
        out = self.run_world(['ring'], first=1000)[0]
        self.assertIn('ring ok', out)

    def test_streamed_statics_load_with_their_chunk(self):
        # CHIM-SEYDA-HUNK-GAP-33: tagged aw_static/aw_flora are taken by their chunk, not spawned; one sprite
        # block shared and locked while a placing chunk is active; aw_static keeps scale 1.
        out = self.run_world(['statics'])[0]
        self.assertIn('statics ok', out)

    def test_the_zone_leaves_room_for_what_the_map_loads_after_it(self):
        # CHIM-ZONE-RESERVE-EARLY-33: the frame map's stated figure, the post-load check, the
        # measured figure on the next load.
        out = self.run_world(['rest'])[0]
        self.assertIn('rest ok', out)

    def test_a_closed_frame_edge_says_the_area_is_unavailable(self):
        out = self.run_world(['edge'])[0]
        self.assertIn('edge ok', out)

    def test_format_09_reach_references_give_the_08_catalogue_and_collision(self):
        """World format 0.9 (EXPERIMENTAL, chim.reach): the same placements as the 0.8 world, every reach copy written
        as a 4-byte reference to its owner record. Like for like: the engine's catalogue of every loaded chunk (each
        run-time placement: id, model, owner, flags, origin, angles, drawn box, matrix) at three player positions, and
        the drops of the standing box onto the tilted placements, are the same lines for both worlds; the drawn-once
        and efrag checks (check_once) pass in both. With terrain references too (CHK3)."""
        def lines(out, prefix):
            return [l for l in out.splitlines() if l.startswith(prefix)]
        for refs in (False, True):
            with self.subTest(terrain_refs=refs):
                out08 = self.run_world(['catalogue', 'placed'], placed=True, refs=refs)
                out09 = self.run_world(['catalogue', 'placed'], placed=True, refs=refs, reach=True)
                # every reference read from the owner chunk's record list (never copied from the zone)
                read09 = self.run_world(['catalogue'], placed=True, refs=refs, reach=True,
                                        env={'CHIM_REACH_RESIDENT': '0'})[0]
                self.assertIn('catalogue ok', out08[0])
                self.assertIn('catalogue ok', out09[0])
                self.assertIn('placed ok', out09[1])
                cat08, cat09 = lines(out08[0], 'cat '), lines(out09[0], 'cat ')
                self.assertTrue(any(' minor 8 ' in l for l in cat08) and any(' minor 9 ' in l for l in cat09))
                strip = lambda ls: [l.replace(' minor 9 ', ' minor 8 ') for l in ls]    # noqa: E731
                self.assertEqual(strip(cat09), cat08)
                # reach placements were read (records past the owned ones in some chunk)
                self.assertTrue(any(int(l.split()[4]) > int(l.split()[6]) for l in cat08 if l.startswith('cat chunk')))
                self.assertEqual(lines(out09[1], 'drop '), lines(out08[1], 'drop '))
                # the pin re-reads each hit's record (0.9: a linked reach entry's record through its owner): the
                # same reference number and cell as in 0.8, and a linked reach entry was picked
                picks08, picks09 = lines(out08[0], 'pick '), lines(out09[0], 'pick ')
                self.assertEqual(picks09, picks08)
                self.assertTrue(picks09)
                for l in picks09:
                    w = l.split()
                    if w[5] == w[1]:
                        self.assertEqual(int(w[7]), 1000 + int(w[5]), l)
                self.assertTrue(any(l.split()[3] == '1' and l.split()[5] == l.split()[1] for l in picks09))
                # both ways a reference is served: copied from the owner chunk's catalogue in the zone, read from disk
                (r08,), (r09,), (rr,) = lines(out08[0], 'reach '), lines(out09[0], 'reach '), lines(read09, 'reach ')
                self.assertEqual(r08, 'reach resident 0 read 0 runs 0')
                self.assertGreater(int(r09.split()[2]), 0, r09)
                w = rr.split()
                self.assertEqual(int(w[2]), 0, rr)
                self.assertGreater(int(w[4]), 0, rr)
                self.assertGreater(int(w[6]), 0, rr)
                self.assertEqual(strip(lines(read09, 'cat ')), cat08)
                self.assertEqual(lines(read09, 'pick '), picks08)

    def test_format_08_world_angles_matrices_tables_and_placed_collision(self):
        """World format 0.8 (EXPERIMENTAL): the engine reads 56-byte records, keeps each record's matrix, converts
        every model's piece table and collides a standing box with the tilted placements as the exact expansion of
        the turned pieces (placed_expected, an LP on the turned boxes) says."""
        out = self.run_world(['placed'], placed=True)[0]
        self.assertIn('placed ok', out)
        drops = {}
        for line in out.splitlines():
            if line.startswith('drop '):
                _, k, z, f, solid, nz = line.split()
                drops[int(k)] = (float(z), float(f), int(solid), float(nz))
        self.assertEqual(len(drops), len(PLACED_DROPS))
        origin = PLACEMENTS[0][2]
        hits = 0
        for k, (x, y) in enumerate(PLACED_DROPS):
            want = placed_expected(origin, PLACED_ANGLES[0], MODEL_BOXES[0], x, y)
            z, f, solid, nz = drops[k]
            with self.subTest(drop=k):
                self.assertEqual(solid, 0)
                if want is None:
                    self.assertEqual(f, 1.0)
                else:
                    hits += 1
                    # the contact margin: DIST_EPSILON (1/32) along the hit facet's normal, so 1/32 over its z share
                    # along a vertical drop
                    self.assertGreater(nz, 0.0)
                    self.assertGreaterEqual(z, want - 1e-3)
                    self.assertLess(z, want + 0.03125 / nz + 2e-3)
        self.assertGreaterEqual(hits, 4)

    def test_hinged_door_placement_turns_with_its_collision_and_keeps_its_pose(self):
        # AW-20260928-12: an ordinary hinged door on a CHIM frame (chim_hinged_door, ChimChunks_DoorYaw/DoorClip).
        out = self.run_world(['door'])[0]
        self.assertIn('door ok', out)
        out = self.run_world(['door'], placed=True)[0]
        self.assertIn('door ok', out)

    def test_hinged_door_in_a_chim_room_turns_with_its_collision(self):
        # AW-20260928-12: an ordinary hinged door among a CHIM room's placements (chim_room.c through the frames'
        # hook chim_hinged_door; ChimChunks_DoorYaw/DoorClip come to the room while it runs). Closed, half and
        # fully open; a room loaded again starts at the door's present pose.
        out = self.run_world(['roomdoor'], placed=True, room=True)[0]
        self.assertIn('roomdoor ok', out)

    def test_a_room_is_freed_in_full_at_its_end(self):
        # AREA-CHANGE-MEMORY-64 (the area change rule): with the automatic Fast RAM banks a room's models and textures
        # are loaded into the persistent banks; at the room's end none is left (three rooms in a row, and after a
        # frame map, whose own stay as the purgeable cache). Before, the room's stayed there.
        out = self.run_world(['roomfree'], placed=True, room=True)[0]
        self.assertIn('roomfree ok', out)
        self.assertIn('roomfree: after room visit 3: 0 model blocks (0 bytes), 0 texture blocks (0 bytes)', out)

    def test_a_taken_room_placement_leaves_drawing_and_collision(self):
        # PICKUP-PLACED-58: a placed item the player takes from a CHIM room (chim_room.c ChimRoom_Hide): its efrags
        # go, it is no longer solid, and an Enable brings it back.
        out = self.run_world(['roomtake'], placed=True, room=True)[0]
        self.assertIn('roomtake ok', out)

    def test_a_room_loads_with_the_track_hook_set(self):
        # ROOM-VAI000-PLACEMENT-MODEL-UNLISTED-72: the game sets the room track hook (aw_trackplay.c); a room without a
        # track file still loads whole and its placements stand (v0.0.72-dev6 failed every such room).
        out = self.run_world(['roomtrack'], placed=True, room=True)[0]
        self.assertIn('roomtrack ok', out)

    # ROOM-FIRST-LOAD-SLOW-67: the file work of a load counted as an FFS disk sees it (aga_chim_world_test.c's layer
    # over fopen, fclose, fseek and fread, linked by name; fortified stdio inlines would hide calls from it).
    PACK_WRAP = ('-U_FORTIFY_SOURCE', '-Wl,--wrap=fopen', '-Wl,--wrap=fclose', '-Wl,--wrap=fseek', '-Wl,--wrap=fread')

    def test_large_packs_open_without_a_seek_to_their_end(self):
        # ROOM-FIRST-LOAD-SLOW-67: every open of a CHIM pack measured its length by a seek to its end, which walks the
        # file's whole extension chain on FFS (about 1,850 blocks for a 66 MB pack of the interiors store; 23 opens in
        # Akulakhan's Chamber's load on v0.0.72-dev9, 36,527 of its 94,509 blocks walked). A file of the index's file
        # table as large as chim_open_examine_kib now takes its length from the file system, checked against the
        # index; -1 keeps the first method; the room loads and stands the same.
        out = self.run_world(['packopen'], placed=True, room=True, extra=self.PACK_WRAP, env={'FFS_EXT': '64'})[0]
        print('\n'.join(line for line in out.splitlines() if line.startswith('packopen')))
        self.assertIn('packopen ok', out)
        # the Amiga's side, which no host check runs: the open asks the file system first when a size is expected
        # and falls back to the seek to the end; the file system's answer is the file's header block
        common = (SRC / 'common.c').read_text(encoding='latin-1')
        amiga = common[common.index('if (file && !com_cachedir[0])'):]
        amiga = amiga[:amiga.index('return com_filesize;')]
        self.assertIn('if (com_filesize == 0 || (com_fopen_expect >= 0 && com_filesize > com_fopen_expect))', amiga)
        self.assertLess(amiga.index('com_filesize = (int)Sys_FileSize (netpath);'),
                        amiga.index('com_filesize = filelength (*file);'))
        files = (SRC / 'sys_file_amiga.c').read_text(encoding='latin-1')
        size = files[files.index('long Sys_FileSize (char *path)'):]
        size = size[:size.index('\n}\n')]
        for call in ('Lock (path, ACCESS_READ)', 'Examine (lock, &info)', 'info.fib_Size', 'UnLock (lock)'):
            self.assertIn(call, size)
        self.assertNotIn('fseek', size)
        world = (SRC / 'chim' / 'chim_world.c').read_text(encoding='latin-1')
        self.assertIn('static cvar_t\tchim_open_examine_kib = {"chim_open_examine_kib", "1024"};', world)
        self.assertIn('com_fopen_expect = -1;\n\tif (!opened)', world)

    def test_a_room_load_reads_each_pack_through_handles_that_keep_their_places(self):
        # ROOM-FIRST-LOAD-SLOW-67 (fix 2): a room reads its models in the record's order and each model's textures in
        # the middle of its stream, from a few 64 MiB packs; with one handle to a pack every jump back (the next model
        # before the last texture, a stream's next lump after its texture) walked the pack's extension blocks from its
        # start (Akulakhan's Chamber's load simulated on the v0.0.72-dev9 store: its reads' 1,660 seeks walked 57,982
        # blocks). While a
        # room loads, chim_room_handles (default 12) handles may be open: a read takes the handle of its pack that walks
        # least to it, or one more, never a stream's; the extra ones close when the try ends, loaded or failed; under
        # 512 KiB of free Fast RAM in one block none opens. Counted with the FFS layer; CHIM_OPEN_FILES 1 here, so an
        # extra handle is one past it.
        out = self.run_world(['roomhandles'], placed=True, room=True, stream=True,
                             extra=self.PACK_WRAP + ('-DCHIM_OPEN_FILES=1', '-DCHIM_FFS_SPAN=64'),
                             env={'FFS_EXT': '64'})[0]
        print('\n'.join(line for line in out.splitlines() if line.startswith('roomhandles')))
        self.assertIn('roomhandles ok', out)
        world = (SRC / 'chim' / 'chim_world.c').read_text(encoding='latin-1')
        self.assertIn('static cvar_t\tchim_room_handles = {"chim_room_handles", "12"};', world)
        room = (SRC / 'chim' / 'chim_room.c').read_text(encoding='latin-1')
        self.assertIn('Chim_FilesWiden ();\n\tok = RoomLoad (name);\n\tChim_FilesNarrow (', room)
        self.assertIn('\t\tok = RoomLoadWide (name);\n', room[room.index('int ChimRoom_Begin (const char *name)'):])

    def test_the_plant_aim_sees_past_a_sprite_tree_collision_and_not_past_a_wall(self):
        # TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): with the eye's sight set (aw_scenery.c aw_sight, as
        # aw_scene.c's harvest wrappers set it), the view ray passes a solid sprite tree's collision (a model with no faces
        # under a flora name, chim_room.c's sight clip) and still stops at a collision-only wall tile, at a drawn model of
        # a flora name and at everything else, as the plain clip does; with it clear, the tree's collision stops the ray
        # and a standing box as before. A frame (the yaw path and the placed path) and a room.
        for placed in (False, True):
            out = self.run_world(['sight'], placed=placed, sight=True)[0]
            self.assertIn('sight ok', out)
        out = self.run_world(['roomsight'], placed=True, room=True, sight=True)[0]
        self.assertIn('roomsight ok', out)

    def test_a_placed_rock_or_plant_is_ground_for_a_marked_tree_card(self):
        # TREE-VIEW-FLOAT-38: chim_room.c ChimRoom_FloraGround, which the renderer asks about a placed model by a marked
        # tree card's foot: 1 for a model with a flora name by the builder's rule (tools/chim/frame_map.py
        # flora_wall_model), 0 for any other, -1 for an entity that is no placement's or a name not read yet; each
        # model's name read once a map, at most two a frame (tests/aga_flora_ground_frame_test.c draws the rest).
        for placed in (False, True):
            out = self.run_world(['floraground'], placed=placed, sight=True)[0]
            self.assertIn('floraground ok', out)

    def test_a_room_placement_a_script_names_turns_and_answers_its_own_collision(self):
        # MWSCRIPT-ROTATE-NO-ENTITY-59 / MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (v0.0.70): a room placement no table
        # lists, named by a script (chim_room.c ChimRoom_Adopt through aw_chim_place_adopt): found once a load by its
        # reference, turned about its own x, its own collision alone for the standing and touch tests, not solid once
        # taken out; before, no movers' hook took it (the bar counter flaps' and the Clockwork City traps' gap)
        out = self.run_world(['roomscenery'], placed=True, room=True)[0]
        self.assertIn('roomscenery ok', out)
        source = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')
        self.assertIn('int (*aw_chim_place_adopt)(unsigned reference, const float *near, unsigned *pid) = ChimPlace_Adopt;',
                      source)
        self.assertIn('return room.on ? ChimRoom_Adopt (reference, near, pid) : ChimFrame_Adopt (reference, near, pid);',
                      source)
        hinged = (SRC / 'aw_hinged_door.c').read_text(encoding='utf-8')
        self.assertIn('extern int (*aw_chim_place_adopt)(unsigned reference,const float *near,unsigned *pid);', hinged)

    def test_a_streamed_placement_its_script_names_turns_and_is_found_by_an_index(self):
        # MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half (v0.0.70): a frame placement no table lists, named by its own
        # script where its object stands (chim_room.c ChimFrame_Adopt: its own record read again for its reference),
        # every copy taken, turned about its own x with its collision, linked again at the grown box; the next calls
        # search and read nothing and the turns go through the frames' index (no pass over every loaded placement a
        # call: the swinging signs of SignRotate turn every frame). Before, only the door table's M rows moved
        # outdoors. Both world formats of the reach copies (full records, references).
        for reach in (False, True):
            out = self.run_world(['framescenery', 'framegate'], placed=True, reach=reach)
            self.assertIn('framescenery ok', out[0])
            # WORLD-BUTTONS-62 kept: a door table M row's placement (the Ghostgate's portcullis) moves with every copy
            self.assertIn('framegate ok', out[1])
        source = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')
        turn = source[source.index('int ChimMovers_Turn (unsigned pid'):]
        turn = turn[:turn.index('\n}\n')]
        self.assertIn('for (FrameFirst (&at, pid) ; (c = FrameNext (&at, &j)) != NULL ; )', turn)
        self.assertNotIn('for (i=0 ; i<chim_frame.count ; i++)', turn)

    def test_the_loaded_maps_own_placement_of_a_reference_no_table_holds(self):
        # DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: dbg goto ref and dbg tp id ref looked only in the id table, which
        # leaves statics out, so a tree of Solstheim (reference 2098595 on sl0104) was "no placement". The map's own
        # placements answer (chim_room.c ChimPlace_Find through aw_inspect.h aw_chim_place_find): a static in a chunk
        # not loaded read from its sector, a tree's collision and a plant by their index names, a reference nothing
        # places with every chunk looked through, the last one kept; the room's from its record, an expansion's
        # reference by either form. Every record format: 48-byte, 56-byte placed, and placed with reach references.
        for placed, reach in ((False, False), (True, False), (True, True)):
            out = self.run_world(['placefind'], placed=placed, reach=reach, sight=True)[0]
            self.assertIn('placefind ok', out)
            self.assertIn('placefind: reference 1005: placement 5, model 2', out)
        out = self.run_world(['roomfind'], placed=True, room=True)[0]
        self.assertIn('roomfind ok', out)
        source = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')
        self.assertIn('int (*aw_chim_place_find)(unsigned reference, aw_chim_found_t *out) = ChimPlace_Find;', source)
        find = source[source.index('static int FrameFind (unsigned want'):]
        find = find[:find.index('\n}\n')]
        # the owned records only (never the reach copies), into the stack; nothing allocated, nothing linked
        self.assertIn('for (j=0 ; j<head.owned ; j+=take)', find)
        for word in ('ChimZone_Alloc', 'malloc', 'AW_TryMalloc', 'LoadCatalogue (', 'head.reach'):
            self.assertNotIn(word, find)

    def test_the_water_plane_relinks_only_the_placements_it_passed(self):
        # MWSCRIPT-WATER-LEVEL-STATIC-67: a script moves a room's water (aw_water.c through the room loader's hook,
        # chim_room.c ChimRoom_WaterMoved): only the placements whose side of the plane changed are linked again, the
        # efrag count stays, a taken placement stays out, nothing before the room is linked or with no room.
        out = self.run_world(['roomwater'], placed=True, room=True)[0]
        self.assertIn('roomwater ok', out)
        source = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')
        self.assertIn('void (*aw_water_relink)(float old_z, float new_z) = ChimRoom_WaterMoved;', source)
        self.assertNotIn('void (*aw_water_relink)', (SRC / 'aw_water.c').read_text(encoding='utf-8'))

    def test_a_chim_room_short_of_zone_grows_into_free_fast_ram_then_the_hunk(self):
        # ROOM-AKULAKHAN-HEAP-52: a room map holds nothing but its room; one whose models do not fit the zone and the
        # cache banks takes a bank of the free Fast RAM (largest block less 2 MiB), then the Hunk's rest
        # (chim_reserve_kib kept), both given back at the next map; a room that fits takes neither; nothing to take:
        # refused at the load as before.
        out = self.run_world(['roomgrow'], placed=True, room=True)[0]
        self.assertIn('roomgrow ok', out)

    def test_story_hidden_placements_stay_out_while_the_story_hides_them(self):
        out = self.run_world(['story'], story=(0,))[0]
        self.assertIn('story ok', out)

    # v0.0.35 crash paths (codebase review): each one a failed load or a wait, never the end of the map.
    def test_a_streamed_model_keeps_its_file_while_others_open(self):
        # two open files, so the test world's files are more than the cache holds
        out = self.run_world(['pin'], extra=('-DCHIM_OPEN_FILES=2',))[0]
        self.assertIn('pin ok', out)

    def test_damaged_model_and_texture_data_leave_the_map_running(self):
        out = self.run_world(['baddata'])[0]
        self.assertIn('baddata ok', out)

    def test_efrag_limit_makes_far_placements_wait_not_the_map_end(self):
        out = self.run_world(['efragcap'])[0]
        self.assertIn('efragcap ok', out)

    def test_a_failed_frame_world_keeps_the_far_terrain_floor(self):
        out = self.run_world(['farfail'], far=True)[0]
        self.assertIn('farfail ok', out)

    def test_prefetch_ahead_and_the_ring_follows_the_view_distance(self):
        out = self.run_world(['ahead'])[0]
        self.assertIn('ahead ok', out)

    # Type 1 crossings (docs/chim/CELL_CROSSINGS.md, CHIM-CROSSING-SLUGGISH-43): "chim crossing 1" runs the
    # region frames around the player as one window in one frame world, at the origin of the frame the map
    # started on. The default (type 0) leaves a frame map alone. Each place grafted once, each object drawn
    # once (a frame's copy of its neighbour's object is not), the ground there at every step across borders
    # and a corner, the window moving with the player (frames join and leave, their statics read from their
    # frame maps), and memory and locks the same after every round trip.
    REGION_CELLS = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1))

    def test_type1_window_of_region_frames(self):
        out = self.run_world(['window'], region=self.REGION_CELLS)[0]
        self.assertIn('window ok', out)
        self.assertIn(' 0 recentres', out)
        print([l for l in out.splitlines() if l.startswith('window:')])

    def test_type1_window_never_starts_on_a_town_frame(self):
        # CHIM-ACTORS-TOWN-RETURN-EMPTY-47: a frame whose cell has no region map (a town's) stays type 0 with
        # "chim crossing 1"; the same frame with a region map starts the window
        out = self.run_world(['windowtown'], region=self.REGION_CELLS)[0]
        self.assertIn('windowtown ok', out)

    def test_type1_window_with_a_recentre_at_every_crossing(self):
        # The test setting "chim crossing recentre 1" (design note weak point 5): at every streamed crossing
        # the session's origin moves to the entered frame; ground, placements, statics, the window and the
        # edicts' leaves stay where they were in the world, crossing after crossing.
        out = self.run_world(['window'], region=self.REGION_CELLS, env={'CHIM_WINDOW_RECENTRE': '1'})[0]
        self.assertIn('window ok', out)
        line = [l for l in out.splitlines() if l.startswith('window:')][0]
        crossings = int(line.split(' crossings')[0].split(', ')[-1])
        self.assertIn(' %d recentres' % crossings, line)
        print(line)


def zstandard():
    from blockfile_fixture import ZSTD
    return ZSTD


@unittest.skipUnless(zstandard(), 'no Zstandard library here')
class PackedChimWorldTests(ChimWorldTests):
    """STORAGE-AUDIT-SINGLE-PARTITION-77: every case above with the files of the world's file table packed in blocks
    (aw_blockfile.h, through chim_world.c's opens and reads and model.c's streamed models): the same world."""
    PACKED = 16384

    def test_damaged_model_and_texture_data_leave_the_map_running(self):
        # bytes are changed in the packed file itself: the bytes of a model inside a block are not to be reached
        out = self.run_world(['badpacked'])[0]
        self.assertIn('badpacked ok', out)


if __name__ == '__main__':
    unittest.main()
