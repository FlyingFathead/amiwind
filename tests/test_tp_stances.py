# SPDX-License-Identifier: GPL-3.0-only
"""The player's body in third person, every stance (PLAYER-READY-MOVEMENT-39, v0.0.71).

The maintainer saw it on the v0.0.70-dev7 image: with a two-handed axe drawn the third-person body glided instead of
walking, and crouched with it drawn it did not crouch. The cause: after the first blow the player takes, the fight
answers a hit (AW_CombatPlayerReaction) for as long as the player's fight sheet lives; the body picked the hit every
frame, found its group over and picked the stance again, and the stance's one clock went back to its start at every
change of the picked group: every gait of a drawn weapon showed its first frame. Without a weapon the body's own layout
walked, so only a drawn weapon glided.

The fix is one mapping for every state of the assembled body (OpenMW 0.51 character.cpp, read, not copied): every
weapon group and stance, drawn or not, walking, running, sneaking, turning, standing, jumping and swimming, through
AW_PickPlayerBody and AW_AnimPick; a played hit is not picked again; each looping group keeps its own clock
(AW_PickLoopStep: the lead-in once, then the loop keys); the jump takes off and lands (AW_PickJumpFrame); a draw, swing
or put-away over a gait plays on the upper body only (AW_PickPlayerLegs, the torso layer); the spell stance and the
crossbow move on the plain or one-handed group with their standing group above (aw_pick_t upper). The rules and the
whole matrix: tests/aga_animpick_test.c (run by tests/test_anim_coverage.py). These checks read the view's wiring;
each fails on the v0.0.70 code."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'


def code(name):
    text = (SRC / name).read_text(encoding='latin-1')
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def body(text, head):
    """The braces' body of the C function whose definition starts with HEAD."""
    start = text.index(head)
    at = text.index('{', start)
    depth = 0
    for i in range(at, len(text)):
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if not depth:
            return text[at:i + 1]
    raise ValueError('unbalanced ' + head)


class Stances(unittest.TestCase):
    def setUp(self):
        self.view = code('aw_view.c')
        self.stance = body(self.view, 'static int body_stance_frame(')

    def test_a_played_hit_is_not_picked_again(self):
        # the hit whose group has ended is remembered and not picked again (before: picked and dropped every frame)
        check = 'if(stance.hit_seen && hit_at-stance.hit_over<.01f && stance.hit_over-hit_at<.01f)react=0;'
        self.assertIn(check, self.stance)
        self.assertLess(self.stance.index(check), self.stance.index('again:'))
        self.assertIn('if(s.event==AW_PE_HIT && f>(float)sp->to){stance.hit_over=hit_at;stance.hit_seen=1;in.react=0;'
                      'goto again;}', self.stance)

    def test_each_looping_group_keeps_its_own_clock(self):
        # BEFORE: if(from!=stance.from || strcmp(o.group,stance.group))stance.t=0; at every pick of another group
        self.assertNotIn('stance.t=0', self.view)
        self.assertNotIn('AW_AnimKitSpanFrame', self.stance)
        pick = body(self.view, 'static int stance_pick(stance_pick_t *p,const aw_pick_state_t *s){')
        self.assertNotIn('.t=0', pick)
        round_ = body(self.view, 'static int stance_round(')
        self.assertIn('AW_PickLoopStep(&stance.clock,sp->group,sp->from,sp->lfrom,sp->lto,sp->to,parts_table->rate,dt*rate)',
                      round_)
        self.assertIn('default:return stance_round(sp,&s,dt,speed,torso);', self.stance)
        # the loop keys of the picked group are read (the lead-in once, then the loop)
        self.assertIn('p->lto=o.loop_stop[0]?stance_key(parts_table,gi,o.loop_stop):-1;', pick)

    def test_every_state_goes_through_the_one_mapping(self):
        # the ready fists (HAND 2) are the hand-to-hand stance; swimming is a move too; the direction from the player's
        # own velocity (the screen side's copy is in steps of 16 units)
        self.assertIn('(hand==2 && goal==1)', self.stance)
        self.assertIn('group==AW_ANIM_SWIM', self.stance)
        self.assertIn('float fwd=p->v.velocity[0]*fx+p->v.velocity[1]*fy', self.stance)
        self.assertNotIn('cl.velocity', self.stance)
        rules = (SRC / 'aw_animpick_rules.inc').read_text(encoding='latin-1')
        player = body(rules, 'int AW_PickPlayerBody(const aw_pick_player_t *in,aw_pick_state_t *out) {')
        # BEFORE: "if(!in->sneak && !(turning && in->move==AW_PM_NONE))return 0;" (the layout, forward only)
        self.assertNotIn('return 0;', player)

    def test_walk_or_run_by_the_run_key(self):
        # OpenMW character.cpp isRunning; BEFORE: run=group==AW_ANIM_RUN || group==AW_ANIM_READYRUN (by the speed)
        self.assertIn('run=!swim && ((in_speed.state&1)!=0 || aw_move_force_run);', self.stance)
        self.assertNotIn('run=group==AW_ANIM_RUN', self.stance)
        rate = body(self.view, 'static float stance_rate(const aw_pick_state_t *s,float speed){')
        self.assertIn('if(r>10)r=10;', rate)

    def test_a_swing_over_a_gait_is_the_upper_bodys(self):
        self.assertIn('if(AW_PickPlayerLegs(&in,&s,&legs) && stance_pick(&stance.legs,&legs)){', self.stance)
        self.assertIn('*torso=frame;', self.stance)
        # the renderer asks the body's upper half through the torso layer, the held items are posed the same way
        self.assertIn('aw_animkit_player_torso=player_torso_layer;', self.view)
        kit = code('aw_animkit.c')
        render = body(kit, 'static int torso_render(const entity_t *ce,float *layer_frame,int *root) {')
        self.assertLess(render.index('aw_animkit_player_torso(ce,layer_frame,root)'), render.index('cl_entities'))
        layer = body(self.view, 'static int player_torso_layer(const entity_t *e,float *layer_frame,int *root) {')
        self.assertIn('*layer_frame=(float)stance.torso;*root=roots[2];', layer)
        draws = body(self.view, 'static void parts_draws(edict_t *p) {')
        self.assertIn('posed_torso!=stance.torso', draws)
        pose = body(self.view, 'static void parts_pose(float world[][3][4],int layered,float layer,int root) {')
        self.assertIn('layers[2]=(float)stance.torso;roots[2]=sroots[2];', pose)
        self.assertIn('parts_pose(world,layered,layer,root);', body(self.view, 'static void held_measure(void) {'))
        # a block or death takes the whole body again
        view_body = body(self.view, 'entity_t *AW_ViewBody(entity_t *ent) {')
        self.assertIn('{body.frame=block;stance.torso=-1;}', view_body)

    def test_the_jump_takes_off_and_lands(self):
        # BEFORE: case AW_PE_JUMP:return stance.lfrom ... (its loop start held: no takeoff, no landing)
        self.assertIn('case AW_PE_JUMP:return stance_jump(sp,dt,torso);', self.stance)
        jump = body(self.view, 'static int stance_jump(const stance_pick_t *sp,float dt,int *torso){')
        self.assertIn('AW_PickJumpFrame(sp->from,sp->lfrom,sp->lto,sp->to,!body_air.airborne && body_air.landing,progress)',
                      jump)
        # a gait takes over from a landing
        self.assertIn('in.air=body_air.airborne || (body_air.landing && move==AW_PM_NONE);', self.stance)

    def test_a_womans_own_groups_and_a_beasts_cast_keys(self):
        group = body(self.view, 'static int stance_group(const aw_skel_table_t *t,const char *name){')
        self.assertIn("own[0]='f';own[1]=':';", group)
        self.assertIn('aw_character.female', group)
        key = body(self.view, 'static int stance_key(const aw_skel_table_t *t,int g,const char *key){')
        self.assertIn('n=snprintf(name,sizeof(name),"%s_%d",gg.name,i);', key)

    def test_documented_and_shipped(self):
        page = (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8')
        self.assertIn('PLAYER-READY-MOVEMENT-39', page)
        for item in ('walkback', 'loop start', 'idlecrossbow', 'upper body'):
            self.assertIn(item, page)
        files = json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8'))
        self.assertIn('tests/test_tp_stances.py', files)


if __name__ == '__main__':
    unittest.main()
