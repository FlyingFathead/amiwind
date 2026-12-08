# SPDX-License-Identifier: GPL-3.0-only
"""The rooms' effect activators (EFFECT-ACTIVATORS-DRAWN-72 step 3; tools/chim/room_effects.py, docs/chim/INTERIOR_STORE.md
"The rooms' effects").

The interior converter leaves every effect activator of a room out (the waterfall sheets, the mist, the steam, the
bubbles, the lava vents). The CHIM rooms stage brings them back: a sheet (a model with a drawn shape) rides with the
rooms' fine dressing, within each room's headroom; every particle emitter becomes an effect row of its room map (an
aw_efx entity the engine reads with the map). Checked here on fixtures: the settings, the selection (the room stage's
own list, the lava pools left to the rooms' liquid, the sheets by their model), the kind (the effect kinds' own rule),
the rows (a plume one row a placement, puffs and bubbles one an emitter, turned and scaled, in the room's frame), the
cap a room, the room map's entities and the census reading them back, and a room with a waterfall sheet keeping it
(fails on the code before: the dressing's reader had no sheets)."""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'tools', ROOT / 'src', ROOT / 'tests'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from chim import format as F  # noqa: E402
from chim import interior as I  # noqa: E402
from chim import room_dressing as D  # noqa: E402
from chim import room_effects as R  # noqa: E402
from chim.frame_map import add_clip_models, empty_world, entities, entity_text  # noqa: E402
import effect_kinds as E  # noqa: E402
from test_chim_room_harvest import placement  # noqa: E402
from test_room_late_passes import BOUNDS, REF, SHELL, SLAB  # noqa: E402


def ref(number, ident, model, x=0.0, y=0.0, z=0.0, rz=0.0, scale=1.0, **more):
    return dict({'number': number, 'id': ident, 'type': 'ACTI', 'model': model, 'position': [x, y, z],
                 'rotation_radians': [0.0, 0.0, rz], 'scale': scale}, **more)


MIST = 'x\\ex_waterfall_mist_s_01.nif'
SHEET = 'x\\ex_vivec_waterfall_01.nif'
BUBBLES = 'f\\active_bubbles00.nif'
RIVER = 'r\\steam_lavariver.nif'
VENT = 'x\\terrain_lava_ventlg.nif'


class SettingsTests(unittest.TestCase):
    def test_the_shipped_settings_are_the_defaults(self):
        self.assertEqual(json.loads(R.SETTINGS.read_text(encoding='utf-8'))['sheets'], 'dressing')
        self.assertEqual(R.settings(), {'sheets': 'dressing', 'rows': 'on'})
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(R.settings(Path(tmp) / 'none.json'), {'sheets': 'dressing', 'rows': 'on'})
            (Path(tmp) / 'old.json').write_text(json.dumps({'sheets': 'deferred', 'rows': 'off'}), encoding='utf-8')
            self.assertEqual(R.settings(Path(tmp) / 'old.json'), {'sheets': 'deferred', 'rows': 'off'})
            (Path(tmp) / 'bad.json').write_text(json.dumps({'sheets': 'all'}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'sheets must be dressing or deferred'):
                R.settings(Path(tmp) / 'bad.json')

    def test_only_the_rooms_stage_reads_them(self):
        # the settings key the CHIM rooms stage alone: no room batch re-keys when they change
        interior = (ROOT / 'tools' / 'chim' / 'interior.py').read_text(encoding='utf-8')
        self.assertIn('effect_settings = room_effects.settings()', interior)
        for name in ('chim_room_batches.py', 'build_aga.py'):
            self.assertNotIn('room-effects.json', (ROOT / 'tools' / name).read_text(encoding='utf-8'))


class SelectionTests(unittest.TestCase):
    def test_the_room_stages_own_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / 'ri_falls'
            work.mkdir()
            (work / 'conversion.json').write_text(json.dumps({'cell': 'Falls', 'omitted': [
                {'reference': 30, 'id': 'ex_waterfall_mist_s_01', 'reason': R.EFFECT_RULE},
                {'reference': 20, 'id': 'ex_vivec_waterfall_01', 'reason': R.EFFECT_RULE},
                {'reference': 10, 'id': 'furn_bone_01', 'reason': D.RULE},
                {'reference': 7, 'id': 'NorthMarker', 'reason': 'editor marker'}]}), encoding='utf-8')
            self.assertEqual(R.effect_numbers(work), [20, 30])
            self.assertEqual(R.effect_numbers(Path(tmp) / 'none'), [])
        # the rule's words are the converter's own
        from mwad.interior import omission_reason
        self.assertEqual(omission_reason(ref(1, 'ex_waterfall_mist_01', MIST)), R.EFFECT_RULE)

    def test_sheets_and_the_lava_pools(self):
        for model in (SHEET, 'x\\ex_vivec_waterfall_05.nif', VENT, 'x\\terrain_lava_vent.nif', 'i\\in_om_waterfall.nif',
                      'i\\in_om_waterfall_small.nif', 'f\\furn_dwrv_steam_00.nif'):
            self.assertTrue(R.is_sheet(ref(1, 'x', model)), model)
        # an untextured 12-triangle box beside the emitter is no sheet, the Solstheim pipe parts' box of its own name too
        for model in (MIST, BUBBLES, RIVER, 'r\\steam_bluegreen.nif', 'i\\act_sotha_steam00.nif',
                      'f\\act_bm_pipe_parts00.nif'):
            self.assertFalse(R.is_sheet(ref(1, 'x', model)), model)
            self.assertTrue(R.is_effect(ref(1, 'x', model)), model)
        # a lava pool is the rooms' liquid, never an effect
        self.assertFalse(R.is_effect(ref(1, 'in_lava_256', 'i\\in_lava_256.nif')))
        self.assertFalse(R.is_sheet(ref(1, 'in_lava_1024', 'i\\in_lava_1024.nif')))
        self.assertTrue(R.is_effect(ref(1, 'terrain_lava_ventlg', VENT)))

    def test_the_kind_is_the_effect_kinds_rule(self):
        cases = [('ex_waterfall_mist_01', []), ('active_bubbles00', []), ('act_bm_steam_01', ['tx_steam.dds']),
                 ('terrain_lava_ventlg', ['tx_smokealpha00a.dds']), ('in_om_waterfall', ['tx_bubble.dds']),
                 ('steam_lavariver', []), ('thing', ['tx_firealpha10.dds', 'tx_mist.dds']), ('thing', ['tx_fire.dds']),
                 ('thing', []), ('ex_mh_pav_water_spray', ['tx_mist.dds']), ('chimney_smoke02', [])]
        for ident, textures in cases:
            self.assertEqual(R.kind_of(ident, textures), E.kind_of(ident, [{'texture': t} for t in textures]),
                             (ident, textures))
        self.assertEqual([R.kind_of(i, t) for i, t in cases],
                         ['mist', 'bubbles', 'steam', 'smoke', 'bubbles', 'steam', 'mist', None, None, 'spray', 'smoke'])
        self.assertEqual(R.KINDS, E.KINDS)


SPARKLES = 'i\\active_dag_port10.NIF'


class SparkleTests(unittest.TestCase):
    """FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72: 'dagoth ur death sparkles' (Dagoth Ur, Facility Cavern, reference 262018,
    model i\\active_dag_port10.NIF: two particle systems and an untextured 12-triangle box). Its id names no effect, so
    the room converter keeps it as scenery (the box) and, before this, no room row drew its particles: the rooms read
    effects only from the converter's omitted rows."""

    def test_the_converter_keeps_it_so_the_rooms_read_it_from_the_scenery(self):
        from mwad.interior import omission_reason
        self.assertIsNone(omission_reason(ref(262018, 'dagoth ur death sparkles', SPARKLES)))
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / 'ri_facility_cavern'
            (work / 'source').mkdir(parents=True)
            (work / 'conversion.json').write_text(json.dumps({'cell': 'Dagoth Ur, Facility Cavern', 'omitted': [
                {'reference': 40, 'id': 'ex_waterfall_mist_s_01', 'reason': R.EFFECT_RULE}]}), encoding='utf-8')
            (work / 'source' / 'scenery-index.json').write_text(json.dumps({'references': [
                ref(262018, 'dagoth ur death sparkles', SPARKLES, 4492.41, 3879.29, 14340.05, model_index=3),
                ref(262019, 'in_dagoth_bridge', 'i\\in_dagoth_bridge.nif', model_index=4)]}), encoding='utf-8')
            # fails before: the omitted rows alone ([40])
            self.assertEqual(R.effect_numbers(work), [40, 262018])
            self.assertEqual(R.model_numbers(work), [262018])
            # a room whose export names none of the models is not parsed (and gives none)
            (work / 'source' / 'scenery-index.json').write_text(json.dumps({'references': [
                ref(5, 'in_dagoth_bridge', 'i\\in_dagoth_bridge.nif')]}), encoding='utf-8')
            self.assertEqual(R.effect_numbers(work), [40])

    def test_its_kind_is_chosen_by_its_model(self):
        # fails before: kind_of had no model, and the id and the textures (tx_alpha_heart00, tx_flare) name no kind
        self.assertIsNone(R.kind_of('dagoth ur death sparkles', ['tx_alpha_heart00', 'tx_flare']))
        self.assertEqual(R.kind_of('dagoth ur death sparkles', ['tx_alpha_heart00', 'tx_flare'], SPARKLES), 'sparkle')
        self.assertEqual(E.kind_of('dagoth ur death sparkles', [{'texture': 'tx_alpha_heart00'}], SPARKLES), 'sparkle')
        self.assertEqual(R.MODEL_KINDS, E.MODEL_KINDS)
        self.assertEqual(R.KINDS['sparkle'], 6)
        self.assertIn(('sparkle', 'i/active_dag_port10.nif', 'plume'), E.DESIGNS)

    def test_its_row_is_one_plume_at_its_placement(self):
        sparkles = ref(262018, 'dagoth ur death sparkles', SPARKLES, 4492.41, 3879.29, 14340.05)
        points = {SPARKLES: [('spray', (0.0, 0.0, -64.0)), ('spray', (0.0, 0.0, -128.0))]}
        textures = {SPARKLES: ['tx_alpha_heart00', 'tx_flare']}
        effects = {'ri_facility_cavern': {'offset': [0.0, 0.0, 0.0], 'refs': [sparkles]}}
        with mock.patch.object(R, 'model_points', return_value=(points, textures)):
            rows, report = R.room_rows(Path('data'), effects)
        self.assertEqual(len(rows['ri_facility_cavern']), 1)
        row = rows['ri_facility_cavern'][0]
        self.assertEqual((row['kind'], row['reference']), ('sparkle', 262018))
        self.assertEqual(row['origin'], [round(4492.41 * 0.25, 3), round(3879.29 * 0.25, 3), round(14340.05 * 0.25, 3)])
        self.assertEqual(report['not_drawn'], [])
        self.assertEqual(R.entity_rows([row])[0]['_aw_efx'].split()[0], '6')


MIST256 = 'f\\furn_mist256.nif'
CENSER = 'l\\Light_Dae_Censer.NIF'
POOL = 'f\\furn_moldcave_pool00.nif'
PIPE = 'i\\in_dwrv_corr2_05.nif'


def kept(number, ident, model, kind, x=0.0, y=0.0, z=0.0, **more):
    return dict(ref(number, ident, model, x, y, z, **more), type=kind)


class VariantTests(unittest.TestCase):
    """PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72: the particles of the models the rooms keep as models (the tombs' and caves'
    mist statics, the censer lights, the cave pools' and the Dwemer pipes' steam), which no row drew: the rooms read
    effect rows only from the converter's omitted activators and the sparkles' model. Each is a VARIANT of its kind,
    its rows carry the variant as a fifth number; a row of the kind's own design is the same text as before."""

    def test_the_variants_are_the_effect_kinds(self):
        self.assertEqual(R.MODEL_VARIANTS, E.MODEL_VARIANTS)
        self.assertEqual(R.MODEL_KINDS, E.MODEL_KINDS)
        self.assertEqual((R.variant_of(MIST256), R.variant_of(CENSER), R.variant_of(POOL), R.variant_of(PIPE)),
                         (1, 1, 1, 3))
        self.assertEqual((R.variant_of(MIST), R.variant_of(SPARKLES), R.variant_of(None)), (0, 0, 0))
        self.assertEqual([R.kind_of('a lamp', (), m) for m in (MIST256, CENSER, POOL, PIPE)],
                         ['mist', 'spray', 'steam', 'steam'])

    def test_the_kept_models_are_read_from_the_scenery(self):
        # fails before: the scenery export was read for the sparkles' model alone
        from mwad.interior import omission_reason
        for r in (kept(11, 'furn_mist256', MIST256, 'STAT'), kept(12, 'light_dae_censer', CENSER, 'LIGH')):
            self.assertIsNone(omission_reason(r))                          # kept as models: scenery, not omitted rows
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / 'ri_tomb'
            (work / 'source').mkdir(parents=True)
            (work / 'conversion.json').write_text(json.dumps({'cell': 'A Tomb', 'omitted': []}), encoding='utf-8')
            (work / 'source' / 'scenery-index.json').write_text(json.dumps({'references': [
                kept(11, 'furn_mist256', MIST256, 'STAT'), kept(12, 'light_dae_censer', CENSER, 'LIGH'),
                kept(13, 'furn_moldcave_pool00', POOL, 'STAT'), kept(14, 'in_dwrv_corr2_05', PIPE, 'STAT'),
                kept(15, 'in_tomb_wall', 'i\\in_tomb_wall.nif', 'STAT')]}), encoding='utf-8')
            self.assertEqual(R.model_numbers(work), [11, 12, 13, 14])
            self.assertEqual(R.effect_numbers(work), [11, 12, 13, 14])

    def test_their_rows_carry_their_variant(self):
        points = {MIST256: [('mist', (0.0, 0.0, 40.0))], CENSER: [('spray', (k * 5.0, 0.0, 20.0)) for k in range(4)],
                  POOL: [('steam', (0.0, 0.0, 0.0)), ('steam', (60.0, 0.0, 0.0))], MIST: [('mist', (0.0, 0.0, 50.0))]}
        textures = {MIST256: ['tx_alpha_mist00'], CENSER: ['tx_greenglow'] * 4, POOL: ['tx_steam'] * 2,
                    MIST: ['tx_mist.dds']}
        effects = {'ri_tomb': {'offset': [0.0, 0.0, 0.0], 'refs': [
            kept(11, 'furn_mist256', MIST256, 'STAT', 400.0), kept(12, 'light_dae_censer', CENSER, 'LIGH', 800.0),
            kept(13, 'furn_moldcave_pool00', POOL, 'STAT'), ref(14, 'ex_waterfall_mist_s_01', MIST, 1200.0)]}}
        with mock.patch.object(R, 'model_points', return_value=(points, textures)):
            rows, report = R.room_rows(Path('data'), effects)
        got = rows['ri_tomb']
        # a plume (the mist, the censer's spray) one row at its placement, the steam one an emitter
        self.assertEqual([(r['kind'], r.get('variant'), r['reference']) for r in got],
                         [('mist', 1, 11), ('spray', 1, 12), ('steam', 1, 13), ('steam', 1, 13), ('mist', None, 14)])
        self.assertEqual(got[1]['origin'], [200.0, 0.0, 0.0])
        self.assertEqual(report['not_drawn'], [])
        self.assertEqual(report['placements_by_kind'], {'mist': 2, 'spray': 1, 'steam': 1})
        words = [e['_aw_efx'].split() for e in R.entity_rows(got)]
        self.assertEqual([(w[0], w[1], w[3], w[4:]) for w in words],
                         [('1', '1.0000', '1.0000', ['1']), ('2', '1.0000', '1.0000', ['1']),
                          ('3', '1.0000', '1.0000', ['1']), ('3', '1.0000', '1.0000', ['1']),
                          ('1', '1.0000', '1.0000', [])])

    def test_a_row_of_the_kinds_own_design_is_as_before(self):
        # the condition of the change: every row without a variant keeps its text, byte for byte
        row = {'kind': 'steam', 'origin': [25.0, -12.5, 3.25], 'turn': [0.7071, -0.7071], 'scale': 1.25,
               'reference': 2 << 22 | 9}
        before = [{'classname': 'aw_efx', 'origin': '25.00 -12.50 3.25', 'aw_ref': '%d' % (2 << 22 | 9),
                   '_aw_efx': '3 0.7071 -0.7071 1.2500'}]
        self.assertEqual(R.entity_rows([row]), before)
        self.assertEqual(R.entity_rows([dict(row, variant=0)]), before)
        self.assertEqual(R.entity_rows([dict(row, variant=4)])[0]['_aw_efx'], '3 0.7071 -0.7071 1.2500 4')
        mist = ref(30, 'ex_waterfall_mist_s_01', MIST, 1000.0, 2000.0, 300.0)
        self.assertNotIn('variant', R.rows_of(mist, [0.0, 0.0, 0.0], [('mist', (0.0, 0.0, 0.0))], 'mist')[0])
        self.assertNotIn('variant', R.rows_of(mist, [0.0, 0.0, 0.0], [('mist', (0.0, 0.0, 0.0))], 'mist', 0)[0])

    def test_the_census_reads_the_design_as_the_engine(self):
        # the census credits a row to the design the engine draws it with (aw_efx_world.c efx_variant: a fifth number
        # 1 to 255 is the variant, else the kind's own); a row of four numbers is its kind, as before
        from room_item_census import EFFECT_VARIANT_BITS, effect_row_design, effect_row_kind
        cases = ('1 1 0 1 2', '1 1 0 1', '1 1 0 1 0', '1 1 0 1 300', '1 1 0 1 x', '3 1 0', '3 1 0 1 1.5', '3 1 0 1 255',
                 'x 1 0 1 2')
        self.assertEqual([effect_row_design({'_aw_efx': v}) for v in cases],
                         [1 | 2 << 8, 1, 1, 1, 1, 0, 3 | 1 << 8, 3 | 255 << 8, 0])
        self.assertEqual([effect_row_kind({'_aw_efx': v}) for v in cases], [1, 1, 1, 1, 1, 0, 3, 3, 0])
        self.assertEqual(EFFECT_VARIANT_BITS, 8)
        world = (ROOT / 'engine' / 'aga' / 'src' / 'aw_efx_world.c').read_text(encoding='utf-8')
        self.assertIn('static int efx_variant(int n,float v) {return n>=5 && v>=1 && v<256?(int)v:0;}', world)


SOTHA = 'l\\Light_Sotha_Sparks.NIF'
SOTHA_HI = 'l\\light_sotha_sparks_hi.nif'
LAVA = 'x\\Ex_LavaSpark03.nif'


class MovingTests(unittest.TestCase):
    """OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): the Sotha Sil lights' sparks (the lights the rooms keep as models;
    their emitters the census counts as spray), which no row drew. Each is a spray VARIANT whose design moves as the
    original's particles (tools/effect_kinds.py VARIANTS, a rising look), born at the emitter: one row at each emitter
    (MOVING), not one at the placement as the spray's plumes. Fails before: no variant, no row for these lights."""

    def test_the_moving_models_are_the_effect_kinds_rising_variants(self):
        rising = {model for model, (kind, variant) in E.MODEL_VARIANTS.items()
                  if (kind, variant, model, 'rising') in E.VARIANTS}
        self.assertEqual(R.MOVING, frozenset(rising))
        self.assertEqual(R.MOVING, frozenset({'l/light_sotha_sparks.nif', 'l/light_sotha_sparks_hi.nif',
                                              'x/ex_lavaspark03.nif'}))
        self.assertEqual((R.variant_of(SOTHA), R.variant_of(SOTHA_HI)), (3, 4))
        self.assertEqual(R.kind_of('light_sotha_sparks', ['vfx_firelight'], SOTHA), 'spray')
        self.assertEqual(R.MODEL_VARIANTS, E.MODEL_VARIANTS)
        # the lava sparks (a static in one room, Tel Uvirith, Tower Dungeon): sparkle variant 1, chosen by its model
        self.assertEqual((R.kind_of('ex_lavaspark03', ['tx_lavaspark'], LAVA), R.variant_of(LAVA)), ('sparkle', 1))

    def test_a_moving_model_reads_its_spark_emitters(self):
        # the lava sparks' emitter draws tx_lavaspark, a 'spark' emitter, which the rooms' rows leave out (EMITTER_KINDS:
        # the flame rows' kinds are not theirs); a model that MOVES reads its sparks too (MOVING_EMITTER_KINDS), every
        # other model as before. Fails before: no row for the lava sparks ('no particle emitter in its model').
        import particle_emitters
        asked = {}

        def emitter_points(raw, N, kinds, path):
            asked[path] = kinds
            return [(k, (1.0, 2.0, 3.0), {'texture': 'tx_lavaspark'}) for k in ('spark',) if k in kinds]
        with mock.patch.object(particle_emitters, '_sources', return_value=(None, {'meshes/x/ex_lavaspark03.nif': 'a',
                                                                                     'meshes/x/ex_lavaspark01.nif': 'b'})), \
                mock.patch.object(particle_emitters, '_read', return_value=particle_emitters._PARTICLE_MARK), \
                mock.patch.object(particle_emitters, 'emitter_points', side_effect=emitter_points), \
                mock.patch('prepare_scenery.nif_reader', return_value=None):
            points, textures = R.model_points(Path('data'), [LAVA, 'x\\Ex_LavaSpark01.nif'])
        self.assertEqual(points[LAVA], [('spark', (1.0, 2.0, 3.0))])
        self.assertEqual(points['x\\Ex_LavaSpark01.nif'], [])                 # outdoors only: not MOVING in rooms
        self.assertEqual(asked['meshes/x/ex_lavaspark03.nif'], R.EMITTER_KINDS + ('spark',))
        self.assertEqual(asked['meshes/x/ex_lavaspark01.nif'], R.EMITTER_KINDS)
        self.assertNotIn('spark', R.EMITTER_KINDS)
        lava = kept(278875, 'ex_lavaspark03', LAVA, 'STAT', 4488.4, 789.5, -1448.5)
        effects = {'tel uvirith, tower dungeon': {'offset': [4000.0, 700.0, -1500.0], 'refs': [lava]}}
        with mock.patch.object(R, 'model_points', return_value=(points, textures)):
            rows, report = R.room_rows(Path('data'), effects)
        got = rows['tel uvirith, tower dungeon']
        self.assertEqual([(r['kind'], r.get('variant'), r['reference']) for r in got], [('sparkle', 1, 278875)])
        self.assertEqual(report['not_drawn'], [])

    def test_their_rows_stand_at_the_emitters(self):
        # a Sotha Sil light and a censer in one room: the sparks' row at its emitter (7.3 below the light, turned a
        # quarter), the censer's one plume at its placement as before
        sotha = kept(1060140, 'light_sotha_sparks', SOTHA, 'LIGH', 640.0, 2176.0, 1664.0, rz=math.pi / 2)
        censer = kept(12, 'light_dae_censer', CENSER, 'LIGH', 800.0)
        points = {SOTHA: [('spray', (0.1, -0.1, -7.3))], CENSER: [('spray', (k * 5.0, 0.0, 20.0)) for k in range(4)]}
        textures = {SOTHA: ['vfx_firelight'], CENSER: ['tx_greenglow'] * 4}
        effects = {'sotha sil, chamber of sohleh': {'offset': [600.0, 2000.0, 1600.0], 'refs': [sotha, censer]}}
        with mock.patch.object(R, 'model_points', return_value=(points, textures)):
            rows, report = R.room_rows(Path('data'), effects)
        got = rows['sotha sil, chamber of sohleh']
        self.assertEqual([(r['kind'], r.get('variant'), r['reference']) for r in got],
                         [('spray', 1, 12), ('spray', 3, 1060140)])
        # (0.1, -0.1, -7.3) turned a quarter clockwise is (-0.1, -0.1, -7.3), then moved and less the recentring
        want = [(640.0 - 0.1 - 600.0) * 0.25, (2176.0 - 0.1 - 2000.0) * 0.25, (1664.0 - 7.3 - 1600.0) * 0.25]
        for a, b in zip(got[1]['origin'], want):
            self.assertAlmostEqual(a, b, places=2)
        self.assertEqual(got[0]['origin'], [50.0, -500.0, -400.0])
        self.assertEqual(report['not_drawn'], [])
        self.assertEqual(R.entity_rows([got[1]])[0]['_aw_efx'].split()[0::4], ['2', '3'])
        # the same placement without the emitters rule: one row at the placement (the spray's plume rule)
        plume = R.rows_of(sotha, [600.0, 2000.0, 1600.0], points[SOTHA], 'spray', 3)
        self.assertEqual(plume[0]['origin'], [10.0, 44.0, 16.0])

    def test_the_lava_river_steam_gets_a_row_at_each_spark(self):
        # LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: the lava river steam (an activator, its kind steam by its id) keeps its
        # steam rows at its three steam emitters and gets one row more at each of its three spark systems' emitters,
        # sparkle variants 3, 4 and 5 (EMITTER_VARIANTS, the effect kinds' map). Fails before: its spark emitters drew
        # nothing (EMITTER_KINDS leaves them out) and there was no such map.
        import numpy as np
        import ghostfence_effects
        import particle_emitters
        self.assertEqual(R.EMITTER_VARIANTS, E.EMITTER_VARIANTS)
        self.assertEqual(R.EMITTER_VARIANTS,
                         {'steam_lavariver.nif': {0: ('sparkle', 3), 1: ('sparkle', 4), 2: ('sparkle', 5)}})
        # its first four systems as read (three tx_lavaspark sprays, a steam one): each listed system's emitter place
        places = [(47.077, 1.125, -84.692), (-140.749, -3.699, -86.475), (72.138, 116.504, -84.692), (60.751, 1.892, 0.0)]

        def systems(raw, N):
            out = []
            for p in places:
                m = np.eye(4)
                m[3, :3] = p
                out.append({'texture': 'tx_lavaspark', 'emitter': m})
            return out
        with mock.patch.object(particle_emitters, '_sources', return_value=(None, {'meshes/steam_lavariver.nif': 'a'})), \
                mock.patch.object(particle_emitters, '_read', return_value=b'nif'), \
                mock.patch.object(ghostfence_effects, 'particle_systems', side_effect=systems), \
                mock.patch('prepare_scenery.nif_reader', return_value=None):
            found = R.system_points(Path('data'), ['Steam_LavaRiver.NIF', 'x\\other.nif'])
        self.assertEqual(found, {'Steam_LavaRiver.NIF': [('sparkle', 3, places[0]), ('sparkle', 4, places[1]),
                                                         ('sparkle', 5, places[2])]})
        steam = kept(282505, 'steam_lavariver', 'Steam_LavaRiver.NIF', 'ACTI', 4367.8, 526.4, -1537.6)
        points = {'Steam_LavaRiver.NIF': [('smoke', p) for p in ((60.751, 1.892, 0.0), (-70.723, 1.892, 0.0),
                                                                 (-32.589, 12.206, 0.0))]}
        textures = {'Steam_LavaRiver.NIF': ['tx_particlesmoke.tga'] * 3}
        effects = {'tel uvirith, tower dungeon': {'offset': [4000.0, 700.0, -1500.0], 'refs': [steam]}}
        with mock.patch.object(R, 'model_points', return_value=(points, textures)), \
                mock.patch.object(R, 'system_points', return_value=found) as asked:
            rows, report = R.room_rows(Path('data'), effects)
        self.assertEqual(asked.call_args.args[1], ['Steam_LavaRiver.NIF'])
        got = rows['tel uvirith, tower dungeon']
        self.assertEqual([(r['kind'], r.get('variant'), r['reference']) for r in got],
                         [('steam', None, 282505)] * 3 + [('sparkle', 3, 282505), ('sparkle', 4, 282505),
                                                          ('sparkle', 5, 282505)])
        # each spark's row at its emitter, less the recentring, a quarter of an original unit
        for row, p in zip(got[3:], places):
            want = [(4367.8 + p[0] - 4000.0) * 0.25, (526.4 + p[1] - 700.0) * 0.25, (-1537.6 + p[2] + 1500.0) * 0.25]
            for a, b in zip(row['origin'], want):
                self.assertAlmostEqual(a, b, places=2)
        self.assertEqual((report['rows_by_kind'], report['placements_by_kind']),
                         ({'sparkle': 3, 'steam': 3}, {'sparkle': 1, 'steam': 1}))
        self.assertEqual(report['not_drawn'], [])
        self.assertEqual([e['_aw_efx'].split()[0::4] for e in R.entity_rows(got[3:])],
                         [['6', '3'], ['6', '4'], ['6', '5']])
        # a room without such a model reads no systems (the other rooms' rows as before)
        with mock.patch.object(R, 'model_points', return_value=(points, textures)), \
                mock.patch.object(R, 'system_points') as unasked:
            R.room_rows(Path('data'), {'a room': {'offset': [0.0, 0.0, 0.0],
                                                  'refs': [kept(9, 'steam_vent', 'x\\other.nif', 'ACTI')]}})
        unasked.assert_not_called()


class RowTests(unittest.TestCase):
    def test_a_plume_is_one_row_at_its_placement(self):
        # the mist: one row at the placement's origin, in the room's frame (less its recentring, a quarter), turned
        mist = ref(30, 'ex_waterfall_mist_s_01', MIST, 1000.0, 2000.0, 300.0, rz=math.pi / 2, scale=1.5)
        rows = R.rows_of(mist, [900.0, 1800.0, 100.0], [('mist', (0.0, 10.0, 50.0))], 'mist')
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['kind'], rows[0]['origin'], rows[0]['scale'], rows[0]['reference']),
                         ('mist', [25.0, 50.0, 50.0], 1.5, 30))
        self.assertAlmostEqual(rows[0]['turn'][0], 0.0)
        self.assertAlmostEqual(rows[0]['turn'][1], -1.0)      # TES3 turns clockwise: +X to -Y at a quarter turn
        self.assertEqual(R.rows_of(mist, [0.0, 0.0, 0.0], [], 'mist'), [])
        self.assertEqual(R.rows_of(mist, [0.0, 0.0, 0.0], [('mist', (0.0, 0.0, 0.0))], None), [])

    def test_puffs_are_a_row_an_emitter(self):
        # a model of six steam emitters gives six rows, each at its emitter turned and scaled by the placement
        river = ref(40, 'steam_lavariver', RIVER, 1000.0, 2000.0, 0.0, rz=math.pi / 2, scale=2.0)
        points = [('steam', (float(k * 100), 0.0, 5.0)) for k in range(6)]
        rows = R.rows_of(river, [900.0, 1800.0, 0.0], points, 'steam')
        self.assertEqual(len(rows), 6)
        for k, row in enumerate(rows):
            # (100 k, 0, 5) turned a quarter clockwise is (0, -100 k, 5), twice that, then moved
            want = [(1000.0 - 900.0) * 0.25, (2000.0 - 200.0 * k - 1800.0) * 0.25, 10.0 * 0.25]
            for a, b in zip(row['origin'], want):
                self.assertAlmostEqual(a, b, places=2)
            self.assertEqual((row['kind'], row['reference'], row['scale']), ('steam', 40, 2.0))

    def test_the_rows_of_the_rooms(self):
        points = {MIST: [('mist', (0.0, 0.0, 50.0))], BUBBLES: [('bubble', (0.0, 0.0, 0.0))],
                  RIVER: [('steam', (float(k * 100), 0.0, 0.0)) for k in range(6)], VENT: [('smoke', (0.0, 0.0, 120.0))],
                  SHEET: []}
        textures = {MIST: ['tx_mist.dds'], BUBBLES: ['tx_bubble.dds'], RIVER: ['tx_steam.dds'] * 6,
                    VENT: ['tx_smokealpha00a.dds'], SHEET: []}
        effects = {
            'ri_a': {'offset': [900.0, 1800.0, 0.0], 'refs': [
                ref(1, 'ex_waterfall_mist_s_01', MIST, 1000.0, 2000.0), ref(2, 'active_bubbles00', BUBBLES),
                ref(3, 'steam_lavariver', RIVER, 1000.0, 2000.0), ref(4, 'terrain_lava_ventlg', VENT),
                ref(5, 'ex_vivec_waterfall_01', SHEET)]},
            # more rows than a room holds: the nearest its rows' middle kept, the rest named
            'ri_b': {'offset': [0.0, 0.0, 0.0], 'refs': [ref(100 + k, 'active_bubbles00', BUBBLES, k * 10.0)
                                                          for k in range(R.ROOM_ROWS_MAX + 2)]}}
        with mock.patch.object(R, 'model_points', return_value=(points, textures)) as read:
            rows, report = R.room_rows(Path('data'), effects)
        read.assert_called_once()
        self.assertEqual(sorted(read.call_args[0][1]), sorted({MIST, BUBBLES, RIVER, VENT, SHEET}))
        self.assertEqual([r['kind'] for r in rows['ri_a']], ['mist', 'bubbles'] + ['steam'] * 6 + ['smoke'])
        self.assertEqual(rows['ri_a'][0]['origin'], [25.0, 50.0, 0.0])
        self.assertEqual([r['origin'][0] for r in rows['ri_a'][2:8]], [25.0 + 25.0 * k for k in range(6)])
        self.assertEqual(rows['ri_a'][8]['origin'], [-225.0, -450.0, 30.0])
        self.assertEqual(len(rows['ri_b']), R.ROOM_ROWS_MAX)
        self.assertEqual({r['reference'] for r in rows['ri_b']},
                         {100 + k for k in range(1, R.ROOM_ROWS_MAX + 1)})          # the two ends left out
        self.assertEqual(report['rows'], 9 + R.ROOM_ROWS_MAX)
        self.assertEqual(report['rooms'], 2)
        self.assertEqual(report['rows_by_kind'], {'bubbles': 1 + R.ROOM_ROWS_MAX, 'mist': 1, 'smoke': 1, 'steam': 6})
        self.assertEqual(report['placements_by_kind'], {'bubbles': 3 + R.ROOM_ROWS_MAX, 'mist': 1, 'smoke': 1,
                                                        'steam': 1})
        self.assertEqual(report['not_drawn'], [{'room': 'ri_a', 'reference': 5, 'id': 'ex_vivec_waterfall_01',
                                                'model': SHEET, 'why': 'no effect kind'}])
        self.assertEqual(report['rooms_over_cap'], {'ri_b': 2})
        self.assertEqual(R.room_rows(Path('data'), {}), ({}, {'rows': 0, 'rooms': 0, 'rows_by_kind': {},
                                                             'placements_by_kind': {}, 'not_drawn': [],
                                                             'rooms_over_cap': {}}))

    def test_the_cap_is_the_engines(self):
        world = (ROOT / 'engine' / 'aga' / 'src' / 'aw_efx_world.c').read_text(encoding='utf-8')
        self.assertIn('#define EFX_ROWS %d ' % R.ROOM_ROWS_MAX, world)
        header = (ROOT / 'engine' / 'aga' / 'src' / 'aw_efx.h').read_text(encoding='utf-8')
        for kind, value in R.KINDS.items():
            self.assertRegex(header, r'#define AW_EFX_%s %d\b' % (kind.upper(), value))

    def test_the_entities_of_the_rows(self):
        rows = [{'kind': 'steam', 'origin': [25.0, -12.5, 3.25], 'turn': [0.7071, -0.7071], 'scale': 1.25,
                 'reference': 2 << 22 | 9}]
        self.assertEqual(R.entity_rows(rows), [{'classname': 'aw_efx', 'origin': '25.00 -12.50 3.25',
                                                'aw_ref': '%d' % (2 << 22 | 9), '_aw_efx': '3 0.7071 -0.7071 1.2500'}])


def room_bsp(tmp, number):
    """A room map (its worldspawn numbered NUMBER, as the image stamps it) whose one func_wall is the slab bound to REF."""
    lumps = empty_world(*SHELL)
    lumps, numbers = add_clip_models(lumps, [SLAB])
    lumps[0] = entity_text([{'classname': 'worldspawn', 'message': 'Fixture Room', '_aw_cell_int': str(number)},
                            {'classname': 'func_wall', 'model': '*%d' % numbers[0], 'aw_ref': str(REF),
                             'origin': '0 0 0'},
                            {'classname': 'light', 'origin': '0 0 32', 'light': '200'}])
    path = Path(tmp) / 'room.bsp'
    path.write_bytes(F.brush_image(lumps)[0])
    return path


class RoomMapTests(unittest.TestCase):
    def test_the_room_map_carries_the_rows_and_the_census_reads_them(self):
        # the image step's room map writes each row as an aw_efx entity after the room's own; the census (the room
        # maps' entities by aw_ref, room_item_census.scan_maps) reads them back by their class
        from map_files import FRAME_EXT
        from room_item_census import scan_maps
        rows = [{'kind': 'mist', 'origin': [1.0, 2.0, 3.0], 'turn': [1.0, 0.0], 'scale': 1.0, 'reference': 30},
                {'kind': 'steam', 'origin': [4.0, 5.0, 6.0], 'turn': [0.0, 1.0], 'scale': 2.0, 'reference': 1 << 22 | 40}]
        with tempfile.TemporaryDirectory() as tmp:
            bsp = room_bsp(tmp, 7)
            record = I.room_record(BOUNDS, [0], [placement(REF)])
            data, report = I.room_map(bsp, 'fixture', record, BOUNDS, effects=rows)
            plain, plain_report = I.room_map(bsp, 'fixture', record, BOUNDS)
            got = entities(data)
            self.assertEqual(report['effects'], 2)
            self.assertNotIn('effects', plain_report)
            self.assertEqual(report['entities'], plain_report['entities'] + 2)
            classes = [e.get('classname') for e in got]
            self.assertEqual(classes[:4], ['worldspawn', 'light', 'aw_efx', 'aw_efx'])
            self.assertEqual(got[2], {'classname': 'aw_efx', 'origin': '1.00 2.00 3.00', 'aw_ref': '30',
                                      '_aw_efx': '1 1.0000 0.0000 1.0000'})
            self.assertEqual(got[3]['_aw_efx'], '3 0.0000 1.0000 2.0000')
            self.assertNotIn('aw_efx', [e.get('classname') for e in entities(plain)])
            maps = Path(tmp) / 'maps'
            maps.mkdir()
            (maps / ('fixture' + FRAME_EXT)).write_bytes(data)
            rooms, _outdoors = scan_maps(maps)
        self.assertEqual(rooms[7]['entities'], {30: ['aw_efx'], 1 << 20 | 40: ['aw_efx']})
        # CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: and each row's effect kind, as the engine reads it (aw_efx_world.c
        # efx_room_rows: the first number of "_aw_efx"; a value it cannot read is kind 0, a row it drops)
        self.assertEqual(rooms[7]['efx'], {30: [1], 1 << 20 | 40: [3]})
        from room_item_census import effect_row_kind
        self.assertEqual([effect_row_kind({'_aw_efx': v}) for v in ('5 1 0 1', '6.0 0.7071 0.7071 2', '3 1 0', 'x 1 0 1',
                                                                   'nan 1 0 1', '')], [5, 6, 0, 0, 0, 0])

    def test_the_stage_hands_the_rows_to_the_image(self):
        # the CHIM rooms stage puts a room's rows on its receipt row; the image step's install passes them to room_map
        interior = (ROOT / 'tools' / 'chim' / 'interior.py').read_text(encoding='utf-8')
        self.assertIn("row['effects'] = effect_rows[room['room']]", interior)
        self.assertIn("row.get('effects')))", interior)
        self.assertIn("effects = task[7] if len(task) > 7 else None", interior)
        self.assertIn('data_files, room_works, dressing=dressing_method != \'deferred\', sheets=sheets, '
                      'effects=effects_found)', interior)


class SheetTests(unittest.TestCase):
    """A room with a waterfall sheet keeps it: the sheet joins the room's fine dressing references (fails on the code
    before, whose reader took the dressing alone), the effects of the room are read in the same pass."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name) / 'ri_falls'
        (self.work / 'source').mkdir(parents=True)
        (self.work / 'conversion.json').write_text(json.dumps({'cell': 'Vivec, Falls', 'omitted': [
            {'reference': 10, 'id': 'furn_bone_01', 'reason': D.RULE},
            {'reference': 20, 'id': 'ex_vivec_waterfall_01', 'reason': R.EFFECT_RULE},
            {'reference': 21, 'id': 'ex_waterfall_mist_s_01', 'reason': R.EFFECT_RULE},
            {'reference': 22, 'id': 'in_lava_256', 'reason': R.EFFECT_RULE},
            {'reference': 23, 'id': 'ex_waterfall_mist_s_01', 'reason': R.EFFECT_RULE}]}), encoding='utf-8')
        (self.work / 'source' / 'scenery-index.json').write_text(json.dumps({'references': [
            {'number': 1, 'position': [10.0, 20.0, 30.0]}]}), encoding='utf-8')
        self.cell = {'name': 'Vivec, Falls', 'refs': [
            ref(1, 'in_wall', 'i\\in_wall.nif', 1010.0, 2020.0, 30.0),
            ref(10, 'furn_bone_01', 'f\\furn_bone_01.nif', 1100.0, 2100.0, 0.0),
            ref(20, 'ex_vivec_waterfall_01', SHEET, 1500.0, 2500.0, 100.0),
            ref(21, 'ex_waterfall_mist_s_01', MIST, 1500.0, 2500.0, 0.0),
            ref(22, 'in_lava_256', 'i\\in_lava_256.nif', 0.0, 0.0, 0.0),
            ref(23, 'ex_waterfall_mist_s_01', MIST, 0.0, 0.0, 0.0, deleted=True)]}

    def references(self, **kw):
        with mock.patch('mwad.paths.resolve_data_files', side_effect=lambda d: d), \
                mock.patch('mwad.masters.master_path', return_value=Path('Morrowind.esm')), \
                mock.patch('mwad.interior.read_interiors', return_value=[self.cell]):
            return D.room_references(Path('data'), [self.work], **kw)

    def test_a_room_with_a_waterfall_sheet_keeps_it(self):
        found = {}
        out, skipped = self.references(dressing=True, sheets=True, effects=found)
        self.assertEqual(skipped, {})
        self.assertEqual([r['number'] for r in out['ri_falls']], [10, 20])
        sheet = out['ri_falls'][1]
        self.assertEqual((sheet['position'], sheet['scene_groups']), ([500.0, 500.0, 100.0], ['ri_falls']))
        # the room's effect activators for its rows: the sheet and the mist; the lava pool and a deleted one are not
        self.assertEqual(found['ri_falls']['offset'], [1000.0, 2000.0, 0.0])
        self.assertEqual([r['number'] for r in found['ri_falls']['refs']], [20, 21])

    def test_the_methods(self):
        # deferred sheets (the method up to dev5): the dressing alone, as before; the effects only
        out, _ = self.references(dressing=True, sheets=False)
        self.assertEqual([r['number'] for r in out['ri_falls']], [10])
        out, _ = self.references(dressing=False, sheets=True)
        self.assertEqual([r['number'] for r in out['ri_falls']], [20])
        found = {}
        out, _ = self.references(dressing=False, sheets=False, effects=found)
        self.assertEqual(out, {})
        self.assertEqual([r['number'] for r in found['ri_falls']['refs']], [20, 21])
        # a room the effects leave nothing in reads nothing
        self.assertEqual(self.references(dressing=False, sheets=False), ({}, {}))

    def test_the_report_names_the_sheets(self):
        report = {'records': {'ri_falls': {'candidates': [10, 20, 30], 'carried': [10, 20]},
                              'ri_other': {'candidates': [40], 'carried': []}}}
        D.sheet_summary(report, {20, 40, 99})
        self.assertEqual(report['effect_sheets'], {'numbers': [20, 40], 'candidates': 2, 'carried': 1, 'left_out': 1})


if __name__ == '__main__':
    unittest.main()
