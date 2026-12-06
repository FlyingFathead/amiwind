# SPDX-License-Identifier: GPL-3.0-only
"""Scripts that turn, move, stand on and touch placed scenery without an entity of its own (MWSCRIPT-ROTATE-NO-ENTITY-59,
MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69, the bar counter flaps of DOOR-MOVERS-56; v0.0.70).

The rules are OpenMW 0.53's, read in J:/AmiWind/openmw and written independently: a script moves and turns any reference
of the loaded cell (apps/openmw/mwscript/transformationextensions.cpp OpRotate, OpMove, OpMoveWorld, OpSetPos,
OpSetAngle), an object turns x first about its own axis, then y, then z (mwworld/scene.cpp
makeInversedOrderObjectOsgQuat, World::rotateObject's default order), the actors standing on a moving object go along
(moveStandingActors), and the standing and colliding tests hurt every living actor, not the player in god mode, not in
menus (mwworld/worldimp.cpp 2369-2463). The behaviour is tested natively: tests/aga_move_rules_test.c (the object angles),
tests/aga_hinged_door_test.c modes adopt and touch (the movers made at run time, their saved rows, the touch tests, the
full rows making room) and tests/aga_chim_world_test.c modes roomscenery (a room placement found by its reference,
turned, its own collision), framescenery (the outdoor half: a streamed placement found where its script's object
stands, every copy turned through the frames' index) and framegate (a door table row's placement moved through it).
This module checks that the script host takes those routes (aw_mwhost.c has no native harness for its transform
calls)."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    """The C file without its comments."""
    text = (SRC / name).read_text(encoding='utf-8', errors='replace')
    return re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)


def case(host, label, until):
    """The text of one switch case of the script host, from LABEL to UNTIL."""
    at = host.index(label)
    return host[at:host.index(until, at)]


class ObjectTurns(unittest.TestCase):
    def setUp(self):
        self.host = code('aw_mwhost.c')

    def test_rotate_turns_a_placement_about_its_own_axes_in_openmws_order(self):
        # before: Rotate x went into Quake's pitch (actor-style), so a bar counter flap (Rotate x 110, its hinge along
        # its own x) swung about its own y, across its hinge; and only an M row of the door table turned
        rotate = case(self.host, 'case AWF_ROTATE:{', 'case AWF_GETEFFECT:')
        self.assertIn('AW_MoveScriptObjectTurn((unsigned char)axis[0],step,d)', rotate)
        self.assertIn('AW_MoverTurn(mover_reference(instance,target),d)', rotate)
        self.assertNotIn("if(a=='z')d[1]=-step;else if(a=='x')d[0]=step;", rotate)
        # Rotate on the player turns his view about z, as SetAngle's does
        self.assertIn('sv_player->v.v_angle[1]-=step;', rotate)
        self.assertIn('sv_player->v.fixangle=1;', rotate)

    def test_rotate_turns_a_drawn_placed_item(self):
        # MWSCRIPT-ROTATE-PLACED-ITEM-72 (AZURA-RING-NOT-IN-WORLD-72): the Ring of Azura's own script turns it Rotate Z 30
        # until it is used; an item the placed list draws has no entity and no room placement, and its Rotate was
        # counted as missed, so the ring stood still
        rotate = case(self.host, 'case AWF_ROTATE:{', 'case AWF_GETEFFECT:')
        self.assertIn('AW_PlacedTurn(transform_reference(instance,target),d)', rotate)
        self.assertIn('placed_turns++;rotations++;return 1;', rotate)
        # after the movers, before the miss; turned as an entity is (Quake's yaw the other way round from z)
        self.assertLess(rotate.index('AW_MoverTurn(mover_reference(instance,target),d)'),
                        rotate.index('AW_PlacedTurn('))
        self.assertLess(rotate.index('AW_PlacedTurn('), rotate.index('rotations_missed++'))
        self.assertIn("if(k=='z')d[1]=-step;else if(k=='x')d[0]=step;else if(k=='y')d[2]=step;", rotate)
        self.assertIn('Placed items turned by a script\'s Rotate: %lu', self.host)
        placed = code('aw_placed.c')
        turn = placed[placed.index('int AW_PlacedTurn(unsigned reference,const float *d){'):]
        turn = turn[:turn.index('\n}\n')]
        # every drawn copy of that reference, on the map the list was made for
        self.assertIn('if(!reference || !count || level_world!=sv.worldmodel)return 0;', turn)
        self.assertIn('if(refs[i]!=reference)continue;', turn)
        self.assertIn('a=ents[i].angles;', turn)

    def test_setangle_getangle_rotateworld_use_the_object_angles(self):
        setangle = case(self.host, 'case AWF_SETANGLE:{', 'case AWF_MOVE:case AWF_MOVEWORLD:{')
        self.assertIn('AW_MoveScriptObjectAngleSet((unsigned char)axis[0],numbers[0].f,&q)', setangle)
        self.assertIn('AW_MoverSetAngle(mover_reference(instance,target),k,q)', setangle)
        getangle = case(self.host, 'case AWF_GETANGLE:', 'case AWF_SETANGLE:{')
        self.assertIn('AW_MoverAngles(ref,now)', getangle)
        self.assertIn('AW_MoveScriptObjectAngle(now,(unsigned char)axis[0])', getangle)
        rotateworld = case(self.host, 'case AWF_ROTATEWORLD:{', 'case AWF_GETPCSNEAKING:')
        self.assertIn('AW_MoveScriptObjectTurn((unsigned char)axis[0],step,d)', rotateworld)

    def test_move_along_its_own_axes_and_carries_who_stands_on_it(self):
        # before: Move on a placement without an entity was counted as missed; nobody standing on a moving placement
        # went along
        move = case(self.host, 'case AWF_MOVE:case AWF_MOVEWORLD:{', 'case AWF_SETPOS:{')
        self.assertIn('uint32_t ref=mover_reference(instance,target);', move)
        self.assertIn('AW_MoverAngles(ref,now)', move)
        self.assertIn('AngleVectors(now,f,r,u);', move)
        self.assertIn('carry_standing(ref,diff);', move)
        self.assertLess(move.index('carry_standing(ref,diff);'), move.index('AW_MoverShift(ref,diff)'))
        carry = self.host[self.host.index('static void carry_standing('):]
        carry = carry[:carry.index('\n}\n')]
        self.assertIn('AW_PlacementTouches(ref,at,e,1)', carry)
        self.assertIn("e==sv_player && !((int)e->v.flags&FL_ONGROUND)", carry)

    def test_setpos_and_setatstart_adopt_a_room_placement(self):
        setpos = case(self.host, 'case AWF_SETPOS:{', 'case AWF_SETATSTART:{')
        self.assertIn('uint32_t ref=mover_reference(instance,target);', setpos)
        atstart = case(self.host, 'case AWF_SETATSTART:{', 'case AWF_FACE:{')
        self.assertIn('AW_MoverAtStart(mover_reference(instance,target))', atstart)

    def test_the_adoption_is_the_movers_own(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('return ref && AW_MoverAdopt(ref,self_origin(instance,target))?ref:0;', host)
        hinged = code('aw_hinged_door.c')
        self.assertIn('#define HD_ADOPTED 64', hinged)
        self.assertIn('static hd_mover_t movers[HD_MOVERS+HD_ADOPTED];', hinged)
        # the M rows' bound is still the builder's (tools/prepare_door_audio.py HINGED_MOVERS)
        self.assertIn('#define HD_MOVERS 128', hinged)
        # a room's placement 0 moves too: "loaded", never pid 0 for "not loaded"
        self.assertNotIn('m->pid && aw_chim_place_shift', hinged)
        self.assertIn('if(m->loaded && aw_chim_place_shift)', hinged)


class Touches(unittest.TestCase):
    def setUp(self):
        self.host = code('aw_mwhost.c')

    def test_getstandingpc_reads_a_placement_under_the_players_feet(self):
        # before: CHIM scenery without an entity read 0 (the plague rocks, Dagoth Ur's taunts, the rugs)
        standing = case(self.host, 'case AWF_GETSTANDINGPC:{', 'case AWF_GETTARGET:{')
        self.assertIn('result->i=placement_touch(instance,target,sv_player,1);', standing)

    def test_the_clockwork_citys_traps_hurt_whoever_touches_them(self):
        # before: HurtCollidingActor on a placement without an entity hurt no one; the spikes, dicers and tenderizer
        # of the Clockwork City did no harm
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        at = host.index('if(function==AWF_HURTCOLLIDINGACTOR || function==AWF_GETCOLLIDINGPC){')
        colliding = host[at:host.index('if((k=uncalled_call(', at)]
        self.assertIn('hurt_touching(instance,target,0,numbers[0].f*(float)host_frametime,"a trap")', colliding)
        self.assertIn('if(!touch)touch=placement_touch(instance,target,sv_player,0);', colliding)
        # the barrier boxes keep their own test, and the entity path its box rule
        self.assertIn('touch=ref && AW_BarrierTouching(ref);', colliding)
        self.assertIn('sv_player->v.absmin[i]>e->v.absmax[i]+1', colliding)
        at = host.index('if(function==AWF_HURTSTANDINGACTOR){')
        standing = host[at:host.index('if(function==AWF_HURTCOLLIDINGACTOR', at)]
        self.assertIn('hurt_touching(instance,target,1,numbers[0].f*(float)host_frametime,"lava")', standing)
        self.assertIn('aw_lava_script_hurt=realtime;', standing)

    def test_every_living_actor_is_hurt_not_only_the_player(self):
        hurt = self.host[self.host.index('static int hurt_touching('):]
        hurt = hurt[:hurt.index('\n}\n')]
        self.assertIn('AW_CombatHurtPlayer(hurt,cause);', hurt)
        self.assertIn('actor_world_hurt(e,hurt)', hurt)
        self.assertIn('if(!sv.active || !(hurt>0))return 0;', hurt)
        world = self.host[self.host.index('static int actor_world_hurt('):]
        world = world[:world.index('\n}\n')]
        self.assertIn('(a->flags&AWL_DEAD)', world)
        self.assertIn('AW_ActorModCurrent(a,AWA_HEALTH,-loss);', world)
        self.assertIn('script_death(a,e,0,before);', world)
        # a creature too: no NPC-only rule here (the drowning's AW_MwscriptActorHurt keeps its own)
        self.assertNotIn('a->kind!=0', world)

    def test_getstandingactor_and_getcollidingactor_ask_the_placement(self):
        both = case(self.host, 'case AWF_GETSTANDINGACTOR:case AWF_GETCOLLIDINGACTOR:{', 'return 0;\n}')
        self.assertIn('hit=placement_touch(instance,target,a,function==AWF_GETSTANDINGACTOR);', both)

    def test_the_lookup_costs_one_distance_for_a_far_placement(self):
        touch = self.host[self.host.index('static int placement_touch('):]
        touch = touch[:touch.index('\n}\n')]
        self.assertIn('if(DotProduct(d,d)>TOUCH_REACH*TOUCH_REACH)return 0;', touch)
        self.assertLess(touch.index('TOUCH_REACH*TOUCH_REACH'), touch.index('AW_PlacementTouches('))


class RoomSide(unittest.TestCase):
    def test_the_room_finds_a_placement_once_a_load(self):
        room = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')
        self.assertIn('#define ROOM_REFS 64', room)
        self.assertIn('room_refs[k].load == room_loads && room_refs[k].reference == reference', room)
        # the movers' room paths take one placement by its pid (the room record numbers its placements in order)
        self.assertIn('if (pid < (unsigned)room.count && room.places[pid].pid == pid)', room)
        self.assertEqual(room.count('if ((i = RoomPid (pid)) < 0)'), 3)
        # a taken or disabled placement is not solid for its own trace either (a disabled trap hurts no one)
        clip = room[room.index('int ChimRoom_DoorClip (unsigned pid'):]
        clip = clip[:clip.index('\n}\n')]
        self.assertIn('if (!p->linked || !p->ent.model)', clip)


class FrameSide(unittest.TestCase):
    """MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half (v0.0.70): the swinging signs and lanterns of SignRotate, the
    crates of Float outdoors."""

    def setUp(self):
        self.room = (SRC / 'chim' / 'chim_room.c').read_text(encoding='utf-8')

    def test_a_streamed_placement_is_found_where_its_script_object_stands(self):
        # before: the room's search only; outdoors a placement no M row lists was never a mover
        self.assertIn('return room.on ? ChimRoom_Adopt (reference, near, pid) : ChimFrame_Adopt (reference, near, pid);',
                      self.room)
        adopt = self.room[self.room.index('static int ChimFrame_Adopt (unsigned reference, const float *near, unsigned *pid)\n{'):]
        adopt = adopt[:adopt.index('\n}\n')]
        # confirmed by its own record's reference, a few searches a frame, what a search found or missed kept
        self.assertIn('FrameRecordRef (i, j, c->places[j].pid, &ref)', adopt)
        self.assertIn('if (frame_searches_now >= FRAME_ADOPT_SEARCHES)', adopt)
        self.assertRegex(adopt, r'return 0;\s+/\* missed, and no chunk has loaded since \*/')
        self.assertRegex(self.room, r'#define FRAME_ADOPT_SEARCHES\s+4\b')

    def test_the_movers_frame_paths_take_the_copies_from_the_index(self):
        # before: every call of every mover searched every loaded placement (a pass a sign a frame)
        for head in ('int ChimMovers_Turn (unsigned pid', 'int ChimMovers_Shift (unsigned pid',
                     'int ChimMovers_Origin (unsigned pid'):
            body = self.room[self.room.index(head):]
            body = body[:body.index('\n}\n')]
            self.assertIn('FrameFirst (&at, pid)', body)
            self.assertNotIn('for (i=0 ; i<chim_frame.count ; i++)', body)
        self.assertIn('frame_copies_loads != chim_world.chunk_loads', self.room)

    def test_full_adopted_rows_make_room(self):
        hinged = code('aw_hinged_door.c')
        self.assertIn('if(adopted_count>=HD_ADOPTED && !mover_evict()){adopted_refused++;return -1;}', hinged)
        evict = hinged[hinged.index('static int mover_evict(void){'):]
        evict = evict[:evict.index('\n}\n')]
        # a row a script moved for good is never dropped
        self.assertIn('if(!m->adopted || (MOVED(m) && !m->oscillates))continue;', evict)


if __name__ == '__main__':
    unittest.main()
