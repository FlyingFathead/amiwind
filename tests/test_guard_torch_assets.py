import os
import struct
import tempfile
import unittest
from pathlib import Path
import numpy as np
from prepare_guard_torches import guard_eligibility, registry, TorchLayer, _guard_models
from npc_geometry import bake


def field(value): return value.encode('cp1252')+b'\0'
def inventory(identifier, count=1): return struct.pack('<i32s', count, field(identifier))
def light(mesh='l/light_torch10.nif', flags=2):
    return [('MODL', field(mesh)), ('LHDT', bytes(20)+struct.pack('<I', flags))]


class GuardTorchAssetsTests(unittest.TestCase):
    def test_source_class_not_display_name_and_inventory(self):
        lights={'torch_infinite_time':light()}
        named_guard=[('CNAM',field('Commoner')),('FNAM',field('Guard')),('NPCO',inventory('torch_infinite_time'))]
        self.assertEqual(guard_eligibility(named_guard,lights,'l/light_torch10.nif'),(False,False,[]))
        for name in ('Guard','Ordinator Guard','gUaRd'):
            guard=[('CNAM',field(name)),('FNAM',field('Named NPC'))]
            self.assertEqual(guard_eligibility(guard,lights,'l/light_torch10.nif'),(True,False,[]))
            result=guard_eligibility(guard+[('NPCO',inventory('TORCH_INFINITE_TIME',-1))],lights,'l/light_torch10.nif')
            self.assertTrue(result[0]);self.assertTrue(result[1]);self.assertEqual(result[2][0]['count'],-1)
            self.assertFalse(guard_eligibility(guard+[('NPCO',inventory('torch_infinite_time',0))],lights,'l/light_torch10.nif')[1])

    def test_inventory_carry_flag_and_other_mesh_refused(self):
        actor=[('CNAM',field('Guard')),('NPCO',inventory('light'))]
        self.assertFalse(guard_eligibility(actor,{'light':light(flags=0)},'l/light_torch10.nif')[1])
        with self.assertRaisesRegex(ValueError,'different unsupported'):
            guard_eligibility(actor,{'light':light('l/other.nif')},'l/light_torch10.nif')
        with self.assertRaisesRegex(ValueError,'Malformed guard inventory'):
            guard_eligibility([('CNAM',field('Guard')),('NPCO',b'bad')],{},'l/light_torch10.nif')

    def row(self, count=8):
        return dict(source_id='guard source',base_model='progs/base.mdl',body_model='progs/gt_b_one.mdl',
                    torch_model='progs/gt_t_one.mdl',auto_inventory_eligible=True,frames=count,
                    emitters=[[1.25,-2.5,33.75]]*count)

    def test_binary_registry_8_and_21_frame_contract(self):
        for count in (8,21):
            raw=registry([self.row(count)])
            self.assertEqual(struct.unpack_from('>4sHH',raw),(b'AWG1',1,0))
            self.assertEqual(raw[8:72],b'guard source'.ljust(64,b'\0'))
            self.assertEqual(struct.unpack_from('>HH',raw,264),(count,1))
            self.assertEqual(struct.unpack_from('>iii',raw,268),(81920,-163840,2211840))
            self.assertEqual(len(raw),268+count*12)

    def test_registry_limits_fail_closed(self):
        for update in ({'frames':9},{'base_model':'../bad.mdl'},{'source_id':'x'*64},
                       {'emitters':[[float('nan'),0,0]]*8},{'emitters':[[129,0,0]]*8}):
            with self.assertRaises(ValueError):registry([{**self.row(),**update}])
        with self.assertRaises(ValueError):registry([self.row()]*2)
        with self.assertRaises(ValueError):registry([self.row()]*33)

    def distinct(self, count):
        return [{**self.row(),'source_id':'guard %d'%index,'base_model':'progs/a_%04d.mdl'%index} for index in range(count)]

    def test_registry_holds_the_engine_table_size(self):
        # GUARD-TORCH-TYPES-LIMIT-48: dev2 try12 staged 51 (guard source, model) records over the old 32; the builder
        # limit is the engine's table size, read from its header so the two never drift apart
        import prepare_guard_torches as guard
        header=(Path(__file__).resolve().parents[1]/'engine/aga/src/aw_torch.h').read_text(encoding='utf-8')
        import re
        engine=int(re.search(r'#define AW_GUARD_TORCH_TYPES (\d+)',header).group(1))
        self.assertEqual(guard.MAX_RECORDS,engine)
        self.assertGreaterEqual(guard.MAX_RECORDS,2*51)
        raw=registry(self.distinct(51))
        self.assertEqual(struct.unpack_from('>4sHH',raw),(b'AWG1',51,0))
        self.assertEqual(len(registry(self.distinct(guard.MAX_RECORDS))),8+guard.MAX_RECORDS*(260+8*12))
        with self.assertRaisesRegex(ValueError,'%d of %d'%(guard.MAX_RECORDS+1,guard.MAX_RECORDS)):
            registry(self.distinct(guard.MAX_RECORDS+1))

    def test_staged_scan_takes_51_records_and_refuses_over_the_limit(self):
        import prepare_guard_torches as guard
        def stage(id1, count):
            entities=''.join('{"classname" "aw_npc" "aw_source_id" "guard %d" "model" "progs/a_%04d.mdl"}\n'%(i,i)
                             for i in range(count)).encode()+b'\0'
            (id1/'maps/many.bsp').write_bytes(struct.pack('<i2i',29,124,len(entities))+bytes(112)+entities)
            return {'NPC_':{'guard %d'%i:[('CNAM',field('Guard'))] for i in range(count)}}
        with tempfile.TemporaryDirectory() as tmp:
            id1=Path(tmp);(id1/'maps').mkdir()
            self.assertEqual(len(_guard_models(id1,stage(id1,51),{},'l/light_torch10.nif')),51)
            with self.assertRaisesRegex(ValueError,'Too many distinct staged guard models: %d'%(guard.MAX_RECORDS+1)):
                _guard_models(id1,stage(id1,guard.MAX_RECORDS+1),{},'l/light_torch10.nif')

    def test_payload_preflight_counts_guard_records_early(self):
        # GUARD-TORCH-TYPES-LIMIT-48: the overflow surfaced 22 minutes into the image step; the payload preflight now
        # counts the staged maps and batch rooms in its first seconds, with the same limit
        from unittest import mock
        import prepare_guard_torches as guard
        import payload_preflight
        with tempfile.TemporaryDirectory() as tmp:
            id1=Path(tmp)/'id1';(id1/'maps').mkdir(parents=True);rooms=Path(tmp)/'rooms';(rooms/'id1/maps').mkdir(parents=True)
            def put(folder,name,first,count):
                entities=''.join('{"classname" "aw_npc" "aw_source_id" "guard %d" "model" "progs/a_%04d.mdl"}\n'%(i,i)
                                 for i in range(first,first+count)).encode()+b'\0'
                (folder/name).write_bytes(struct.pack('<i2i',29,124,len(entities))+bytes(112)+entities)
            put(id1/'maps','inside.bsp',0,40);put(id1/'maps','gone.bsp',40,200);put(rooms/'id1/maps','room.chim',30,20)
            seen=[]
            def records(paths,data_files,unstamped=None):
                kinds={'NPC_':{'guard %d'%i:[('CNAM',field('Guard'))] for i in range(300)}}
                seen.append(sorted(p.name for p in paths))
                return set(guard._scan_guards(paths,kinds,{},'l/light_torch10.nif',unstamped=unstamped))
            with mock.patch.object(guard,'staged_guard_records',records):
                self.assertEqual(payload_preflight.check_guard_records(id1,{'maps/gone.bsp'},'/data',rooms),
                                 {'records_kept_maps':50,'records_with_removed_maps':240})
                self.assertEqual(seen[-1],['inside.bsp','room.chim'])
                with self.assertRaisesRegex(ValueError,'before the CHIM frame maps, the engine holds %d'%guard.MAX_RECORDS):
                    payload_preflight.check_guard_records(id1,set(),'/data',rooms)
            self.assertIsNone(payload_preflight.check_guard_records(id1,set(),None))

    def test_preflight_counts_unstamped_npcs_and_the_image_still_refuses_them(self):
        # PREFLIGHT-GUARD-UNSTAMPED-NPCS-48: v0.0.48-rc1 stopped in the payload preflight on census.bsp, whose three
        # NPCs get their source identity later in the image step; the early count skips them, the image refuses them
        import prepare_guard_torches as guard
        with tempfile.TemporaryDirectory() as tmp:
            maps=Path(tmp)
            entities=('{"classname" "aw_npc" "aw_source_id" "guard 1" "model" "progs/a.mdl"}\n'
                      '{"classname" "aw_npc" "netname" "Socucius Ergalla" "aw_ref" "119636" "model" "progs/np_census.mdl"}\n'
                      ).encode()+b'\0'
            (maps/'census.bsp').write_bytes(struct.pack('<i2i',29,124,len(entities))+bytes(112)+entities)
            kinds={'NPC_':{'guard 1':[('CNAM',field('Guard'))]}}
            unstamped=[]
            self.assertEqual(set(guard._scan_guards([maps/'census.bsp'],kinds,{},'l/light_torch10.nif',unstamped=unstamped)),
                             {('guard 1','progs/a.mdl')})
            self.assertEqual(unstamped,[('census.bsp','119636')])
            with self.assertRaisesRegex(ValueError,'lacks original source identity: census.bsp'):
                guard._scan_guards([maps/'census.bsp'],kinds,{},'l/light_torch10.nif')
            # an identity that names no record is still refused early
            bad=('{"classname" "aw_npc" "aw_source_id" "nobody" "model" "progs/a.mdl"}\n').encode()+b'\0'
            (maps/'bad.bsp').write_bytes(struct.pack('<i2i',29,124,len(bad))+bytes(112)+bad)
            with self.assertRaisesRegex(ValueError,'lacks original source identity: bad.bsp'):
                guard._scan_guards([maps/'bad.bsp'],kinds,{},'l/light_torch10.nif',unstamped=[])

    def test_layer_changes_only_left_clavicle_descendants_and_keeps_gait(self):
        class Base:
            N=None
            events={'torch: start':100.,'torch: stop':108.}
            parents={'root':None,'bip01 l clavicle':'root','hand':'bip01 l clavicle','right':'root'}
            nodes=parents
            def local(self,name,time):
                value=np.eye(4);value[3,0]=time;return value
        class Normal:
            def pose(self,time):
                def world(name):
                    value=np.eye(4);value[3,1]=time;return value
                return world
        times=np.arange(21)*.25;normal=Normal();layer=TorchLayer(Base(),normal,times)
        for index in (0,7,8,12,13,20):
            pose=layer.pose(index)
            np.testing.assert_array_equal(pose('right'),normal.pose(times[index])('right'))
            np.testing.assert_array_equal(pose('root'),normal.pose(times[index])('root'))
            phase=index if index<8 else index-13 if index>=13 else 0
            self.assertEqual(pose('hand')[3,0],2*(100+phase))
            self.assertEqual(pose('hand')[3,1],times[index])

    def test_female_override_file_root_is_not_used_for_unchanged_bones(self):
        class Base:
            N=None
            events={'torch: start':100.,'torch: stop':108.}
            parents={'male file root':None,'spine':'male file root',
                     'bip01 l clavicle':'spine','hand':'bip01 l clavicle','head':'spine'}
            nodes=parents
            def local(self,name,time): return np.eye(4)
        class FemalePose:
            def pose(self,time):
                def world(name):
                    if name=='male file root': raise KeyError(name)
                    value=np.eye(4);value[3,1]=time;return value
                return world
        layer=TorchLayer(Base(),FemalePose(),np.arange(21))
        self.assertEqual(layer.pose(20)('head')[3,1],20)
        self.assertEqual(layer.pose(20)('hand')[3,1],20)

    def test_registry_reads_exact_staged_source_identity_without_map_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1=Path(tmp);(id1/'maps').mkdir()
            entities='''{"classname" "aw_npc" "aw_source_id" "actual" "model" "progs/one.mdl"}
{"classname" "aw_npc" "aw_source_id" "notguard" "netname" "Guard" "model" "progs/two.mdl"}\0'''.encode()
            raw=struct.pack('<i2i',29,124,len(entities))+bytes(112)+entities
            p=id1/'maps/test.bsp';p.write_bytes(raw)
            kinds={'NPC_':{'actual':[('CNAM',field('Guard'))],'notguard':[('CNAM',field('Commoner'))]}}
            result=_guard_models(id1,kinds,{},'l/light_torch10.nif')
            self.assertEqual(len(result),1);self.assertEqual(result[0]['source_id'],'actual')
            self.assertFalse(result[0]['auto_inventory_eligible']);self.assertEqual(p.read_bytes(),raw)

    def test_guards_in_chim_frame_maps_are_found(self):
        # GUARD-TORCH-CHIM-FRAMES-44: exterior guards live in CHIM frame maps (balmora-chim.chim); a *.bsp-only
        # scan gave them no torch at night
        with tempfile.TemporaryDirectory() as tmp:
            id1=Path(tmp);(id1/'maps').mkdir()
            for name,source,model in (('balmora-chim.chim','outside','progs/out.mdl'),('inside.bsp','inside','progs/in.mdl')):
                entities=('{"classname" "aw_npc" "aw_source_id" "%s" "model" "%s"}\0'%(source,model)).encode()
                (id1/'maps'/name).write_bytes(struct.pack('<i2i',29,124,len(entities))+bytes(112)+entities)
            kinds={'NPC_':{'outside':[('CNAM',field('Guard'))],'inside':[('CNAM',field('Guard'))]}}
            found=sorted(r['source_id'] for r in _guard_models(id1,kinds,{},'l/light_torch10.nif'))
            self.assertEqual(found,['inside','outside'])

    def test_image_step_runs_guard_torches_after_the_chim_frame_maps(self):
        # GUARD-TORCH-CHIM-FRAMES-44: the scan must see the frame maps, so it runs after they are written and
        # before the world heap gate and the content fingerprint that read its companions
        source=(Path(__file__).resolve().parents[1]/'tools/build_aga.py').read_text(encoding='utf-8')
        torches=source.index('guard_torches = prepare_guard_torches(')
        self.assertLess(source.index('chim_frames = chim_frame_maps('),torches)
        self.assertLess(torches,source.index('world_heap=audit_world_map_heap_with_receipt('))
        self.assertLess(torches,source.index('omitted_maps = image_content_fingerprint('))

    def test_creature_residents_are_skipped_unknown_identities_still_refused(self):
        # dev1 2026-10-17: Vivec (a creature record) is placed as an aw_npc resident in his palace
        with tempfile.TemporaryDirectory() as tmp:
            id1=Path(tmp);(id1/'maps').mkdir()
            entities='''{"classname" "aw_npc" "aw_source_id" "vivec_god" "netname" "Vivec" "model" "progs/v.mdl"}\0'''.encode()
            raw=struct.pack('<i2i',29,124,len(entities))+bytes(112)+entities
            (id1/'maps/vpi015.bsp').write_bytes(raw)
            kinds={'NPC_':{}}
            self.assertEqual(_guard_models(id1,kinds,{},'l/light_torch10.nif',{'vivec_god'}),[])
            with self.assertRaisesRegex(ValueError,'lacks original source identity'):
                _guard_models(id1,kinds,{},'l/light_torch10.nif')

    def test_extra_pose_sampling_preserves_original_face_quota(self):
        points=np.array([[x,y,.02*x*x] for y in range(9) for x in range(9)],dtype=float)
        faces=[]
        for y in range(8):
            for x in range(8):
                a=y*9+x;faces.extend(((a,a+1,a+9),(a+1,a+10,a+9)))
        frames=np.repeat(points[None],16,axis=0)
        shape={'name':'head','part':0,'positions':frames,'faces':np.array(faces),
               'uv':points[:,:2]/8,'colours':np.ones((len(points),4)),'material':0}
        mats=[{'texture_index':None,'diffuse':[1,1,1],'alpha':1}];palette=bytes(range(256))*3
        original=bake([{**shape,'positions':frames[:8]}],mats,{},palette,budget=64)
        added=bake([shape],mats,{},palette,budget=64,reference_frames=8)
        np.testing.assert_array_equal(original[0],added[0][:8])
        np.testing.assert_array_equal(original[1],added[1]);np.testing.assert_array_equal(original[2],added[2])
        self.assertEqual(original[3].tobytes(),added[3].tobytes())
        with self.assertRaisesRegex(ValueError,'Invalid reference frame'):
            bake([shape],mats,{},palette,reference_frames=17)


class GuardBaseReproductionTests(unittest.TestCase):
    """NPC-HEAD-DECIMATION-33 (v0.0.44-dev1 image step): a guard whose base model was baked with the previous
    head reducer is reproduced by trying it after the configured one; a budget too small for the guard's shapes
    is skipped; the final error names the guard."""

    def arrays(self):
        faces = np.array([[0, 1, 2]]); uv = np.zeros((3, 2)); original = np.zeros((2, 3, 3))
        return faces, uv, original

    def test_previous_reducer_reproduces_and_small_budgets_are_skipped(self):
        import os
        from unittest import mock
        import prepare_guard_torches as guard
        faces, uv, original = self.arrays()
        calls = []
        def fake_bake(shapes, materials, textures, palette, budget, reference_frames):
            reducer = os.environ.get('AMIWIND_NPC_HEAD_REDUCER')
            calls.append((reducer, budget))
            if budget == 192:
                raise ValueError('Too many separate shapes for budget')
            if reducer == 'default' and budget == 384:
                return np.zeros((4, 3, 3)), faces, uv, None
            return np.zeros((4, 3, 3)), faces + 1, uv, None
        with mock.patch('npc_geometry.bake', side_effect=fake_bake), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            positions, proof = guard._reproduce_base([], [], {}, b'', 2, faces, uv, original, np.ones(3),
                                                     np.zeros(3), {'id': 'imperial guard'})
            self.assertEqual(os.environ['AMIWIND_NPC_HEAD_REDUCER'], 'locked')
        self.assertEqual(positions.shape, (4, 3, 3))
        self.assertEqual(proof, {'max_quant_steps_off': 0, 'coordinates_off': 0})
        self.assertEqual(calls[:5], [('locked', b) for b in (480, 384, 320, 256, 192)])
        self.assertEqual(calls[5:], [('default', 480), ('default', 384)])

    def test_no_reproduction_names_the_guard(self):
        from unittest import mock
        import prepare_guard_torches as guard
        faces, uv, original = self.arrays()
        with mock.patch('npc_geometry.bake', side_effect=ValueError('Too many separate shapes for budget')), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            # its own error type: prepare skips that guard and names it in the receipt (GUARD-TORCH-CHIM-FRAMES-44)
            with self.assertRaisesRegex(guard.BaseNotReproduced, 'Guard imperial guard: source bake does not reproduce'):
                guard._reproduce_base([], [], {}, b'', 2, faces, uv, original, np.ones(3), np.zeros(3),
                                      {'id': 'imperial guard'})

    def test_only_intro_actor_models_may_be_skipped(self):
        from prepare_guard_torches import check_skips
        check_skips([{'source_id': 'chargen boat guard 1', 'base_model': 'progs/np_deck.mdl', 'reason': 'x'}])
        with self.assertRaisesRegex(ValueError, 'Guard hlaalu guard_outside'):
            check_skips([{'source_id': 'hlaalu guard_outside', 'base_model': 'progs/a_bf6e2596469c.mdl',
                          'reason': 'Guard hlaalu guard_outside: source bake does not reproduce'}])

    def test_known_unreproduced_guards_are_skipped_others_still_fail(self):
        # GUARD-TORCH-REBAKE-MISMATCH-48 (v0.0.48-dev2 try12): listed guards are receipted skips; known={} is the
        # earlier rule (intro models only)
        from prepare_guard_torches import check_skips, KNOWN_NOT_REPRODUCED
        row = {'source_id': 'nash gro-khazor', 'base_model': 'progs/a_c128e2b2e562.mdl', 'reason': 'Guard nash'}
        self.assertIn('nash gro-khazor', KNOWN_NOT_REPRODUCED)
        check_skips([row])
        with self.assertRaisesRegex(ValueError, 'Guard nash'):
            check_skips([row], known={})

    def test_candidate_over_the_alias_budget_is_not_fatal(self):
        # v0.0.48-dev2 try12: one guard's candidate bake raised AliasOverflow and stopped the whole step
        from unittest import mock
        import prepare_guard_torches as guard
        from npc_geometry import AliasOverflow
        faces, uv, original = self.arrays()
        def fake_bake(shapes, materials, textures, palette, budget, reference_frames):
            if budget == 480:
                raise AliasOverflow('Alias vertex budget exceeded', 1)
            return np.zeros((4, 3, 3)), faces, uv, None
        with mock.patch('npc_geometry.bake', side_effect=fake_bake), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            positions, proof = guard._reproduce_base([], [], {}, b'', 2, faces, uv, original, np.ones(3),
                                                     np.zeros(3), {'id': 'todd'})
        self.assertEqual(proof['coordinates_off'], 0)
        with mock.patch('npc_geometry.bake', side_effect=AliasOverflow('Alias vertex budget exceeded', 1)), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            with self.assertRaisesRegex(guard.BaseNotReproduced, 'over the alias vertex budget'):
                guard._reproduce_base([], [], {}, b'', 2, faces, uv, original, np.ones(3), np.zeros(3), {'id': 'todd'})

    def fake_bake(self, match=None, error=None, small=192):
        """A bake whose candidate MATCH (reducer, budget) reproduces the model, ERROR raises a body check, SMALL is
        too small for the shapes; every other candidate bakes different faces."""
        import os
        faces, uv, _ = self.arrays()
        def bake(shapes, materials, textures, palette, budget, reference_frames):
            candidate = (os.environ.get('AMIWIND_NPC_HEAD_REDUCER'), budget)
            if candidate == error:
                raise ValueError('NPC body check: thin limb part 6')
            if budget == small:
                raise ValueError('Too many separate shapes for budget')
            if candidate == match:
                return np.zeros((4, 3, 3)), faces, uv, None
            return np.zeros((4, 3, 3)), faces + 1, uv, None
        return bake

    def verdicts(self, bake, order):
        """Each candidate baked on its own (_candidate), in ORDER (candidate numbers), as the pool units finish."""
        from unittest import mock
        import prepare_guard_torches as guard
        faces, uv, original = self.arrays()
        made = {}
        with mock.patch('npc_geometry.bake', side_effect=bake), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            for number in order:
                reducer, budget = guard.candidates()[number]
                try:
                    made[number] = guard._candidate([], [], {}, b'', 2, faces, uv, original, np.ones(3), np.zeros(3),
                                                    reducer, budget)
                except Exception as error:  # noqa: BLE001 - as _try_candidate hands it back
                    made[number] = {'error': error}
                self.assertEqual(os.environ['AMIWIND_NPC_HEAD_REDUCER'], 'locked')
        return made

    def judged(self, bake, verdicts=None):
        """_reproduce_base's outcome: ('match', proof) or ('error', its type and text)."""
        from unittest import mock
        import prepare_guard_torches as guard
        faces, uv, original = self.arrays()
        with mock.patch('npc_geometry.bake', side_effect=bake), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            try:
                return 'match', guard._reproduce_base([], [], {}, b'', 2, faces, uv, original, np.ones(3), np.zeros(3),
                                                      {'id': 'imperial guard'}, verdicts)[1]
            except ValueError as error:
                return 'error', type(error).__name__, str(error)

    def test_candidates_baked_apart_judge_as_the_serial_bakes(self):
        """IMAGE-GUARD-TORCHES-SLOW-66: the candidates of a guard bake as units of their own and finish in any order;
        judged in candidate order they give what the bakes one after the other gave: the first match, an error only
        when no candidate before it matched, else the same 'does not reproduce' text."""
        import prepare_guard_torches as guard
        import os
        self.assertEqual(len(guard.candidates()), 10)
        backwards = list(range(9, -1, -1))
        for match, error in ((('default', 384), None),               # a match after nine candidates
                             (('locked', 384), ('locked', 480)),     # an error before the match: raised
                             (('locked', 480), ('default', 320)),    # an error after the match: never judged
                             (None, ('default', 256)),               # no match, then an error: raised
                             (None, None)):                          # nothing reproduces it: skipped
            bake = self.fake_bake(match, error)
            serial = self.judged(bake)
            self.assertEqual(self.judged(bake, self.verdicts(bake, backwards)), serial, (match, error))
            self.assertEqual(self.judged(bake, self.verdicts(bake, range(10))), serial, (match, error))
        self.assertEqual(self.judged(self.fake_bake(None, None))[1], 'BaseNotReproduced')
        self.assertIn('locked/480: faces or UV differ; locked/384', self.judged(self.fake_bake(None, None))[2])
        self.assertEqual(self.judged(self.fake_bake(None, ('locked', 480)))[2], 'NPC body check: thin limb part 6')
        from unittest import mock
        with mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'default'}):
            self.assertEqual(guard.candidates(), [('default', b) for b in guard.BUDGETS])
            self.assertEqual(os.environ['AMIWIND_NPC_HEAD_REDUCER'], 'default')

    def plan_order(self, guards, jobs, verdict):
        """Run a CandidatePlan to its end as the map does: every unit handed out is answered, in hand-out order.
        Returns the units in the order they were handed out and the most out at once."""
        from guard_candidates import CandidatePlan
        plan = CandidatePlan(guards, 10, jobs)
        handed, waiting, most = [], [], 0
        waiting.extend(plan.take())
        handed.extend(waiting)
        while waiting and not plan.done():
            most = max(most, len(waiting))
            unit = waiting.pop(0)
            plan.answer(unit[0], unit[1], verdict(*unit))
            more = plan.take()
            handed.extend(more)
            waiting.extend(more)
        return handed, most, plan

    def test_candidate_plan_uses_the_cores_and_keeps_the_serial_order_on_one(self):
        """IMAGE-GUARD-TORCHES-SLOW-66 (v0.0.72-dev6: six guards on six of 24 cores, each guard's ten candidate bakes
        one after the other): every candidate is a unit; with one worker the order is the serial one."""
        def verdict(guard, number):
            if guard == 1 and number == 2:
                return {'positions': None, 'steps': (0, 0)}
            return {'tried': 'x'}
        handed, most, plan = self.plan_order([0, 1, 2], 1, verdict)
        self.assertEqual(handed, [(0, n) for n in range(10)] + [(1, 0), (1, 1), (1, 2)] + [(2, n) for n in range(10)])
        self.assertEqual(most, 1)
        # six guards, 24 workers: 24 units out at once, four of each guard, each guard's in candidate order
        import guard_candidates as guard
        first = guard.CandidatePlan(range(6), 10, 24).take()
        self.assertEqual(len(first), 24)
        for g in range(6):
            self.assertEqual([n for h, n in first if h == g], [0, 1, 2, 3])
        handed, most, plan = self.plan_order(list(range(6)), 24, verdict)
        self.assertEqual(most, 24)
        self.assertEqual(len(handed), len(set(handed)))
        self.assertEqual(len([u for u in handed if u[0] != 1]), 50)
        # guard 1 matched at its third candidate: no candidate of it handed out after that (those out already were)
        self.assertLess(len([u for u in handed if u[0] == 1]), 10)
        self.assertEqual(guard.decided(plan.verdicts[1], 10), 2)
        self.assertEqual(plan.wanted(), list(range(6)))

    def test_candidate_plan_fails_fast_at_the_first_guard_decided_by_an_error(self):
        """The guards one after the other stopped at the first guard whose candidate raised: the guards after it
        get no more units, the plan ends when every guard before it is decided, and prepare finishes only up to it."""
        def verdict(guard, number):
            if guard == 1 and number == 3:
                return {'error': ValueError('NPC body check')}
            return {'tried': 'x'}
        handed, most, plan = self.plan_order([0, 1, 2], 1, verdict)
        self.assertEqual(handed, [(0, n) for n in range(10)] + [(1, n) for n in range(4)])
        self.assertEqual(plan.failing(), 1)
        self.assertEqual(plan.wanted(), [0, 1])
        import guard_candidates as guard
        handed, most, plan = self.plan_order([0, 1, 2], 8, verdict)
        self.assertTrue(plan.done())
        self.assertEqual(plan.failing(), 1)
        self.assertEqual(guard.decided(plan.verdicts[1], 10), 3)
        self.assertEqual(guard.decided(plan.verdicts[0], 10), 10)
        self.assertLess(len([u for u in handed if u[0] == 2]), 10)

    def test_candidate_verdicts_runs_the_plan_on_the_map(self):
        """prepare's candidate section on one worker (in this process): the units the plan hands out, each answered
        by _try_candidate, the guards to finish up to the failing one."""
        from unittest import mock
        import prepare_guard_torches as guard
        calls = []
        def fake(unit):
            calls.append(unit[:2])
            self.assertIsNone(unit[2][6])        # no cache handle in a unit
            return {'error': ValueError('x')} if unit[:2] == (1, 0) else {'tried': 'y'}
        tasks = [('data', 'id1', {'base_model': 'progs/np_%d.mdl' % i}, {}, 'mesh', b'', object()) for i in range(3)]
        with mock.patch.object(guard, '_try_candidate', fake), \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            verdicts, finish = guard.candidate_verdicts(tasks, [0, 1, 2], 1)
        self.assertEqual(calls, [(0, n) for n in range(10)] + [(1, 0)])
        self.assertEqual(finish, [0, 1])
        self.assertEqual(len(verdicts[0]), 10)
        self.assertEqual(verdicts[2], {})

    def test_a_guard_none_of_whose_candidates_reproduces_it_is_skipped_without_posing(self):
        """_convert_guard with the verdicts made beside it: the same skip text as the bakes one after the other, and
        no second pose (the game data is not read: this data folder does not exist)."""
        from unittest import mock
        import prepare_guard_torches as guard
        bake = self.fake_bake(None, None)
        verdicts = self.verdicts(bake, range(10))
        with tempfile.TemporaryDirectory() as folder, \
             mock.patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            (Path(folder) / 'progs').mkdir()
            (Path(folder) / 'progs' / 'np_dock.mdl').write_bytes(b'not read as a model')
            task = (folder + '/no-data', folder, {'base_model': 'progs/np_dock.mdl'}, {'id': 'imperial guard'},
                    'mesh', bytes(768), None)
            result = guard._convert_guard(task, verdicts)
        serial = self.judged(bake)
        self.assertEqual(serial[1], 'BaseNotReproduced')
        self.assertEqual(result, {'skipped': serial[2], 'reused': False})

    def test_the_guard_keys_cover_the_candidate_worker(self):
        """The guard cache and the skip verdicts are keyed on the code the result comes from; the candidate units
        run _try_candidate, so its code is in the keys, and its reach is known (not the whole file)."""
        import prepare_guard_torches as guard
        import build_cache
        self.assertEqual([name for _, name in guard.guard_code()], ['_convert_guard', '_try_candidate'])
        index = build_cache.SourceIndex()
        for _, function in guard.guard_code():
            value, files, uncertain = index.entry_digest(Path(guard.__file__), function)
            self.assertFalse(uncertain, function)
        units = index.entry_units(Path(guard.__file__), '_try_candidate')[3]
        self.assertIn('_candidate', units.get('tools/prepare_guard_torches.py', set()))
        # the skip verdicts' opener names that code literally, so the reuse check reads its key without running it
        import reuse_all
        rows = [row for row in reuse_all.unit_cache_openers(Path(guard.__file__).resolve().parents[1])
                if row['module'] == 'tools/prepare_guard_torches.py']
        self.assertEqual(len(rows), 1, rows)
        self.assertEqual([(Path(script).name, name) for script, name in rows[0]['scripts']],
                         [(Path(script).name, name) for script, name in guard.guard_code()])

    def test_the_split_leaves_the_keys_of_the_other_importers_alone(self):
        """The player-view bodies (and the inventory poses) import the guard torch module for its torch equipment, so
        its import-time code is part of their unit keys (UNIT-KEY-WHOLE-FILE-63): the split's plan and its module
        constants stay out of it (tools/guard_candidates.py, guard_code(), literal tables), and those keys reach none
        of the split's code."""
        import prepare_guard_torches as guard
        import build_cache
        import pass_cache
        root = Path(guard.__file__).resolve().parents[1]
        index = build_cache.SourceIndex(root, top_format=pass_cache.PASS_KEY_FORM)
        top = index._module_symbols('tools/prepare_guard_torches.py')['texts'][build_cache.TOP_TEXT[pass_cache.PASS_KEY_FORM]]
        for name in ('CandidatePlan', 'guard_code', 'BUDGETS', '_POSES', 'CANDIDATE_INPUTS', '_try_candidate'):
            self.assertNotIn(name, top)
        split = {'_try_candidate', '_candidate', 'candidate_verdicts', '_held_pose', 'candidates', 'guard_code',
                 '_convert_guard', '_reproduce_base', '_finish_guard', '_cached_guard'}
        for module, function in (('prepare_player_view.py', 'bake_unit'), ('player_inventory_pose.py', 'bake_body')):
            python, data, uncertain, units = index.entry_units(root / 'tools' / module, function)
            self.assertFalse(uncertain, function)
            self.assertNotIn('tools/guard_candidates.py', set(python), function)
            self.assertEqual(set(units.get('tools/prepare_guard_torches.py', ())) & split, set(), function)
        python, data, uncertain, units = index.entry_units(root / 'tools' / 'prepare_player_view.py', 'bake_unit')
        self.assertIn('_equipment', units.get('tools/prepare_guard_torches.py', ()))     # it does reach the module

    def test_one_step_rounding_counts_as_reproduced_more_does_not(self):
        """v0.0.44-dev1: the boat guard's rebuild was 8 of 85,050 coordinates one quantisation step off."""
        import prepare_guard_torches as guard
        original = np.zeros((2, 100, 3)); scale = np.ones(3); origin = np.zeros(3)
        near = original.copy(); near[1, 0, 0] = 1.0
        self.assertEqual(guard._quantised_steps_off(near, original, scale, origin), (1, 1))
        far = original.copy(); far[1, 0, 0] = 3.0
        self.assertEqual(guard._quantised_steps_off(far, original, scale, origin), (3, 1))
        many = original.copy(); many[:, :, 0] = 1.0
        steps = guard._quantised_steps_off(many, original, scale, origin)
        self.assertGreater(steps[1], guard.MAX_SHARE_OFF * original.size)
        self.assertIsNone(guard._quantised_steps_off(original[:1], original, scale, origin))


if __name__=='__main__':unittest.main()
