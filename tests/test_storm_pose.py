# SPDX-License-Identifier: GPL-3.0-only
"""The storm pose (ACTOR-STORM-POSE-51, v0.0.70): in an ash storm, a blight storm or a blizzard every person and the
player's own body in third person shield their eyes with the original's idlestorm group, as OpenMW 0.53 plays it
(apps/openmw/mwmechanics/character.cpp updateIdleStormState: on the torso and the right arm, from its start key, looping
between its loop keys while the actor faces into the storm, played on to its stop key after; read, not copied).

The clock's rule is native-tested in tests/aga_weather_rules_test.c (run by tests/test_region_weather.py); here the
engine's wiring: one clock per person at each send (aw_animkit.c), the player's own (aw_view.c), the renderer's three
layers (r_alias.c), the held items posed on the same layers (aw_items.c skel_rows, aw_view.c parts_draws), the facing
taken from the actor's facing (its entity yaw + 90), and every skeletal person, not only those with an item table."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(name, head):
    text = code(name)
    start = text.index(head)
    depth, i = 0, text.index('{', start)
    while True:
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1


class PeopleClockTests(unittest.TestCase):
    def test_one_clock_per_person_after_the_pick(self):
        kit = code('aw_animkit.c')
        self.assertIn('aw_storm_pose_t storm;double storm_time;int storm_frame,storm_num;unsigned long storm_send;', kit)
        send = body('aw_animkit.c', 'void AW_AnimPickPreSend(void) {')
        self.assertIn('storm_now=0;', send)
        # after the pick: the frame the send carries is the one it checks
        self.assertLess(send.index('drive(p,e,t,a,g,storm,were);'), send.index('storm_step(p,e,t,were);'))
        step = body('aw_animkit.c', 'static void storm_step(picker_t *p,edict_t *e,const aw_skel_table_t *t,int were) {')
        # no storm and no pose to finish: nothing is looked up (the usual send costs a compare)
        self.assertLess(step.index('if(!storm && !p->storm.on)return;'), step.index('storm_keys(t,k)'))
        # actors without the group skip it (a turned werewolf, a creature that is not two-legged)
        self.assertIn('if(were || p->own_only || !t || !storm_keys(t,k)){p->storm.on=0;return;}', step)
        keys = body('aw_animkit.c', 'static int storm_keys(const aw_skel_table_t *t,int k[4]) {')
        self.assertIn('if((g=AW_SkelGroup(t,"idlestorm"))<0)cache[i].k[0]=-1;', keys)   # once a table, cached
        for key in ('"start"', '"loop start"', '"loop stop"', '"stop"'):
            self.assertIn('key_frame(t,g,%s)' % key, keys)
        # busy (a weapon, a cast, a hit, the water): cut at once; facing into the storm: play; else: finish the loop
        self.assertIn('want=!AW_ItemsStormFrame(t,(int)e->v.frame)?AW_STORM_POSE_CUT:', step)
        # the facing: a converted character faces its local +Y (the entity's yaw + 90)
        self.assertIn('AW_WeatherFacesStorm(e->v.angles[1]+90,dir)?AW_STORM_POSE_PLAY:AW_STORM_POSE_END;', step)
        self.assertIn('AW_WeatherStormPoseStep(&p->storm,want,dt*aw_anim_kit_speed,k[0],k[1],k[2],k[3],t->rate);', step)
        # published for this send only, looked up only while a pose is on
        self.assertIn('p->storm_num=NUM_FOR_EDICT(e);p->storm_send=pick_sends;storm_now++;', step)
        look = body('aw_animkit.c', 'static int storm_of_number(int n,float *frame) {')
        self.assertIn('if(!storm_now)return 0;', look)
        self.assertIn('p->storm_send==pick_sends && p->storm_num==n', look)
        self.assertIn('aw_items_storm_frame=storm_of_number;', body('aw_animkit.c', 'void AW_AnimPickInit(void) {'))


class RendererTests(unittest.TestCase):
    def test_the_layer_asks_the_clock_and_never_decides_the_facing(self):
        layer = body('aw_items.c', 'int AW_ItemsStormLayer(const model_t *m,const void *skel_table,int frame,float yaw,'
                                   'float *layer_frame,int roots[3]) {')
        # before v0.0.70 the renderer decided here, by the drawn yaw (the facing less 90): side-on to the wind
        self.assertNotIn('AW_WeatherFacesStorm', layer)
        self.assertNotIn('AW_WeatherStorm', layer)
        self.assertLess(layer.index('aw_items_player_storm('), layer.index('aw_items_storm_frame('))
        self.assertIn('return AW_ItemsStormRoots(m,skel_table,roots);', layer)
        # every skeletal person: the stick figure's item bones when the model has no item table entry (an unarmed
        # resident has none); before, only models of an item table
        roots = body('aw_items.c', 'int AW_ItemsStormRoots(const model_t *m,const void *skel_table,int roots[3]) {')
        self.assertIn('shield=STICK_SHIELD_BONE,weapon=STICK_WEAPON_BONE', roots)
        self.assertIn('roots[2]=tab->parent[neck];', roots)

    def test_three_layers_torso_and_right_arm_the_left_arm_its_own(self):
        key = body('r_alias.c', 'static int AW_SkelEntityKey (const entity_t *e, const model_t *model, '
                                'const aliashdr_t *hdr, int frame, float yaw,')
        self.assertIn('if (!drawing && R_AliasStormLayer && R_AliasStormLayer (model, hdr->aw_skel_table, frame, yaw, &l,'
                      ' storm))', key)
        self.assertIn('layers[0] = (float)frame, layers[1] = l, layers[2] = l;', key)
        self.assertIn('roots[0] = storm[0], roots[1] = storm[1], roots[2] = storm[2];', key)
        self.assertIn('*torso = 1 + (int)l;', key)          # the storm's frame keys the pose cache
        # the torch's left arm still wins after it (a guard holds his torch and shields his eyes)
        self.assertLess(key.index('R_AliasStormLayer ('), key.index('R_AliasTorchLayer ('))

    def test_the_frames_free_for_the_pose(self):
        frame = body('aw_items.c', 'int AW_ItemsStormFrame(const void *skel_table,int frame) {')
        self.assertIn('!Q_strcasecmp((char *)name+4,"sneak")', frame)      # idlesneak (OpenMW: the upper body only)
        self.assertIn('!Q_strncasecmp((char *)name,"jump",4)', frame)
        self.assertIn('if(AW_ItemsStanceGroup(stance))break;', frame)      # never in a weapon stance


class HeldItemsTests(unittest.TestCase):
    def test_the_peoples_items_take_the_same_layers(self):
        rows = body('aw_items.c', 'static int skel_rows(int t,int f,edict_t *actor,float rows[AW_ITEMS_ROW]) {')
        self.assertIn('layers[1]=sf;roots[1]=storm[2];layers[2]=sf;roots[2]=storm[1];', rows)
        self.assertIn('if(roots[0]<0){layers[0]=(float)f;roots[0]=storm[0];}', rows)
        self.assertIn('AW_SkelPoseLayers(tab,(float)f,AW_SKEL_LAYERS,layers,roots,world);', rows)
        key = body('aw_items.c', 'static int pose_key(edict_t *actor) {')
        self.assertIn('aw_items_storm_frame(edict_number(actor),&lf)', key)   # a new storm frame poses them again

    def test_the_players_body_in_third_person(self):
        view = code('aw_view.c')
        step = body('aw_view.c', 'static void body_storm_step(edict_t *p,float dt) {')
        self.assertIn('if(!chase_active.value || death.stage!=AW_DEATH_NONE || !p || p->v.health<=0 || p->v.waterlevel>=2 ||',
                      step)
        self.assertIn('(goal && goal->_float==1) || aw_magic_readied || !AW_ItemsStormFrame(parts_table,body.frame))'
                      'want=AW_STORM_POSE_CUT;', step)
        self.assertIn('AW_WeatherFacesStorm(body.angles[YAW]+90,dir)', step)
        self.assertLess(step.index('if(!storm && !body_storm.on)return;'), step.index('AW_SkelGroup(parts_table,"idlestorm")'))
        self.assertIn('body_storm_step(p,dt);', body('aw_view.c', 'entity_t *AW_ViewBody(entity_t *ent) {'))
        self.assertIn('aw_items_player_storm=player_storm_layer;', view)
        draws = body('aw_view.c', 'static void parts_draws(edict_t *p) {')
        self.assertIn('posed_storm!=body_storm_frame', draws)
        # PLAYER-READY-MOVEMENT-39: the posing as drawn is parts_pose's, for the held items and the light's measure
        self.assertIn('parts_pose(world,layered,layer,root);', draws)
        pose = body('aw_view.c', 'static void parts_pose(float world[][3][4],int layered,float layer,int root) {')
        self.assertIn('layers[0]=layered?layer:(float)body.frame;roots[0]=layered?root:sroots[0];', pose)
        self.assertIn('AW_SkelPoseLayers(parts_table,(float)body.frame,AW_SKEL_LAYERS,layers,roots,world);', pose)
        # with no storm the items are posed exactly as before (the confirmed held light's page)
        self.assertIn('else if(layered)AW_SkelPoseLayer(parts_table,(float)body.frame,layer,root,world);', pose)
        self.assertIn('else AW_SkelPose(parts_table,(float)body.frame,world);', pose)


class BuildTests(unittest.TestCase):
    def test_no_function_the_68040_fpu_lacks_and_listed(self):
        for name in ('aw_weather_rules.c', 'aw_animkit.c', 'aw_items.c', 'aw_view.c'):
            text = code(name)
            for fn in ('powf?', 'expf?', 'logf?', 'log10', 'sinf?', 'cosf?', 'tanf?', 'atan2f?', 'fmodf?'):
                self.assertIsNone(re.search(r'(?<![\w.])%s\s*\(' % fn, body_free(text)), (name, fn))
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        self.assertIn('"tests/test_storm_pose.py"', files)


def body_free(text):
    """TEXT without the member calls and names that only look like the C library's (Q_SinRad and the like)."""
    return re.sub(r'\bQ_\w+', '', text)


if __name__ == '__main__':
    unittest.main()
