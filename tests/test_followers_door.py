# SPDX-License-Identifier: GPL-3.0-only
"""The player's followers through a door, a travel or a region map's load, chosen as OpenMW chooses them.

OpenMW (apps/openmw/mwworld/actionteleport.cpp) collects the followers with includeHostiles set (executeImp), keeps
one within 800 original units in 3D, feet to feet, exactly 800 kept (getFollowers), and in teleport leaves one that is
in combat with
the player behind and stops its combat; a follower that fights anyone else goes along. The ambient module
(aw_ambient.c AW_AmbientFollowersOf) left every follower with a fight slot behind, whoever it fought, and nothing said
which follower went or why: a quest follower that had fought beside the player just before a door could stay behind
with no line in the log. The choice is now one pure rule (AW_AmbientFollowerChoice) and every actor that follows or
followed the player gets one console line per crossing ("Followers: ..."), with the carry, the arrival and every loss
on the script host's side (aw_mwhost.c followers).

The behaviour runs natively: AW_AmbientFollowersOf cut out of aw_ambient.c, on stand-ins for the module's slots and
the fight module's view (tests/aga_followers_door_test.c). AMIWIND_RUNTIME_SOURCE selects another engine tree: against
the engine before the change, the follower fighting another actor stays behind, the one fighting the player keeps its
fight, and no line is printed.

Two more of OpenMW's rules, read in our clone of OpenMW (c0790fc755): only a package that follows its target through
doors makes an actor a follower (mwmechanics/actors.cpp getActorsFollowing 2207-2220; aipackage.hpp 42 the option off
by default, aifollow.hpp 62 on; aipursue.hpp 34 and aiescort.hpp 37-40 leave it off), so a guard pursuing the player
to arrest, which the ambient module runs as a follow of the player, stays at the door; and getFollowers (mwworld/
actionteleport.cpp 97-100, with executeImp 37 for the destination) leaves a follower whose script local stayoutside is
1 while it stands in an exterior cell and the destination is no exterior. Mournhold's districts are interior cells
that behave like an exterior (cell flag 0x80), so they count as interiors on both sides. Against the engine before
the change the pursuer goes through and stayoutside is never read."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

HEAD = 'int AW_AmbientFollowersOf(edict_t *p,edict_t **out,int max) {'


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class FollowersThroughADoorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        ambient = (SRC / 'aw_ambient.c').read_text(encoding='utf-8', errors='replace')
        followers = function(ambient, HEAD)
        defines = ['AW_AMBIENT_HOST_TEST']
        if 'int AW_AmbientMapExterior(' not in ambient:
            defines.append('FOLLOWERS_NO_MAP_RULE')   # an older engine tree: the cases run, the map rule is absent
        with tempfile.TemporaryDirectory(prefix='aw-followers-door-') as tmp:
            tmp = Path(tmp)
            (tmp / 'followers_slice.c').write_text(
                '/* cut from aw_ambient.c by tests/test_followers_door.py */\n' + followers, encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_a_follower_fighting_another_actor_comes_along')
            NativeSourceTests.compile_run(
                case, 'aga_followers_door_test.c', [SRC / 'aw_ambient.c'], defines=defines,
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all'],
                arguments=[str(out)])
            cls.out = out.read_text(encoding='ascii').splitlines()
        cls.cases, cls.exterior, name = {}, {}, None
        for line in cls.out:
            if line.startswith('exterior '):
                words = line.split()
                cls.exterior[words[1]] = int(words[2])
            elif line.startswith('case '):
                name = line[5:]
                cls.cases[name] = {'lines': []}
            elif name and line.startswith('line '):
                cls.cases[name]['lines'].append(line[5:])
            elif name and line.split(' ', 1)[0] in ('taken', 'ended', 'captured', 'asked', 'kept'):
                words = line.split()
                cls.cases[name][words[0]] = words[1:]

    def case(self, name):
        self.assertIn('done', self.out)
        return self.cases[name]

    def test_a_calm_follower_comes_along(self):
        c = self.case('calm')
        self.assertEqual(c['taken'], ['calm'])
        self.assertEqual(c['kept'], ['1'])
        self.assertEqual(c['lines'], ['Followers: calm (ref 1002), 40 units away: comes along'])

    def test_a_follower_fighting_another_actor_comes_along(self):
        # OpenMW: only a fight with the player keeps a follower back (the engine before: any fight slot)
        c = self.case('fights-another')
        self.assertEqual(c['taken'], ['helper'])
        self.assertEqual(c['ended'], [])
        self.assertEqual(c['lines'],
                         ['Followers: helper (ref 1002), 40 units away: comes along; its fight with thug (ref 1009) '
                          'stays here'])

    def test_a_follower_fighting_the_player_stays_and_its_fight_ends(self):
        # OpenMW teleport: stopCombat, not moved; its row taken again so the fight is not taken up on return
        c = self.case('fights-you')
        self.assertEqual(c['taken'], [])
        self.assertEqual((c['ended'], c['captured']), (['angry'], ['angry']))
        self.assertEqual(c['lines'], ['Followers: angry (ref 1002), 40 units away: not taken, it fights you; '
                                      'its fight ends'])
        # too far away: left behind before the fight is looked at, the fight goes on (getFollowers comes first)
        c = self.case('fights-you-far')
        self.assertEqual((c['taken'], c['ended']), ([], []))
        self.assertEqual(c['lines'], ['Followers: angry (ref 1002), 300 units away: left behind, farther than 200'])

    def test_a_dead_follower_stays(self):
        for name, who in (('dead', 'fallen'), ('dead-by-the-engine', 'killed')):
            c = self.case(name)
            self.assertEqual((c['taken'], c['ended']), ([], []), name)
            self.assertEqual(c['lines'], ['Followers: %s (ref 1002): not taken, dead' % who], name)

    def test_the_distance_is_3d_and_800_original_units_are_kept(self):
        c = self.case('distance')
        # 120 160 0 is exactly 200 engine units (800 original): kept, as OpenMW keeps exactly 800
        self.assertEqual(c['taken'], ['edge', 'inside'])
        self.assertIn('Followers: outside (ref 1004), 200 units away: left behind, farther than 200', c['lines'])
        self.assertIn('Followers: above (ref 1005), 201 units away: left behind, farther than 200', c['lines'])

    def test_the_distance_is_feet_to_feet_as_openmw(self):
        # FOLLOWER-FALLS-BEHIND-ON-WALK-74: OpenMW's positions are at the feet (actionteleport.cpp getFollowers 102-104);
        # the player's origin is its box's middle. Before v0.0.76 the distance was taken from there: a follower on the
        # player's floor 799 or 800 original units away was left behind, one 30 units higher up taken from beyond 800
        c = self.case('feet')
        self.assertEqual(c['taken'], ['near', 'rim'])
        self.assertEqual(c['lines'], [
            'Followers: near (ref 1002), 200 units away: comes along',
            'Followers: rim (ref 1003), 200 units away: comes along',
            'Followers: past (ref 1004), 200 units away: left behind, farther than 200',
            'Followers: higher (ref 1005), 200 units away: left behind, farther than 200'])

    def test_no_follow_running_means_no_crossing(self):
        c = self.case('no-follow')
        self.assertEqual(c['taken'], [])
        self.assertEqual(c['lines'], [
            'Followers: escort (ref 1002): not taken, it escorts you (an escort goes through no door)',
            'Followers: walker (ref 1003): not taken, no follow of you runs now (package travel)',
            'Followers: arrived (ref 1004): not taken, no follow of you runs now (package ended)',
            'Followers: wanderer (ref 1005): not taken, no follow of you runs now (package wander)'])
        # an actor that follows someone else: neither taken nor named
        c = self.case('follows-another')
        self.assertEqual((c['taken'], c['lines']), ([], []))

    def test_the_limits_are_named(self):
        c = self.case('too-many')
        self.assertEqual(len(c['taken']), 8)
        self.assertNotIn('ninth', c['taken'])
        self.assertIn('Followers: ninth (ref 1010): not taken, 8 come already (the most at once)', c['lines'])
        c = self.case('packages-full')
        self.assertEqual(c['taken'], ['first'])
        self.assertIn('Followers: second (ref 1003): not taken, no room to keep its package (16 kept)', c['lines'])

    def test_a_pursuer_stays_at_the_door(self):
        # the guard's pursuit runs as a follow of the player (aw_ambient.c pursue), but a pursuit goes through no door
        c = self.case('pursuer')
        self.assertEqual(c['taken'], ['friend'])
        self.assertEqual(c['lines'], [
            'Followers: guard (ref 1002): not taken, it pursues you (a pursuer goes through no door)',
            'Followers: friend (ref 1003), 60 units away: comes along'])
        self.assertEqual((c['ended'], c['captured'], c['kept']), ([], [], ['1']))
        c = self.case('pursuer-far')
        self.assertEqual(c['lines'],
                         ['Followers: guard (ref 1002): not taken, it pursues you (a pursuer goes through no door)'])

    def test_which_maps_hold_exterior_cells(self):
        self.assertEqual(self.exterior, {
            'vf0000': 1, 'vf4095': 1, 'sl0001': 1,      # Vvardenfell's and Solstheim's open-world maps
            'mh0003': 0,                                 # Mournhold's districts: interior cells (flag 0x80)
            'seyda': 1, 'balmora': 1, 'vivec_foreign': 1, 'sn012': 1, 'bm063': 1,   # the towns and their region maps
            'bm064': 0,                                  # past the town's region cap: no map of it
            'census': 0, 'bmfighters': 0, 'vqi000': 0, 'ri0123456789': 0, 'torchtest': 0,   # rooms
            '(none)': 0, 'vf12': 0, '(null)': 0})

    def test_stayoutside_from_an_exterior_into_an_interior(self):
        c = self.case('out-to-room')
        # only the local at exactly 1 stays (getIntVar == 1); 0, 2, none and unreadable come along
        self.assertEqual(c['taken'], ['pal', 'odd', 'plain', 'unread'])
        self.assertEqual(c['asked'], ['packguar', 'pal', 'odd', 'plain', 'unread'])
        self.assertIn('Followers: packguar (ref 1002), 40 units away: not taken, its stayoutside is 1 (it stays out of '
                      'census, an interior)', c['lines'])
        self.assertIn('Followers: unread (ref 1006): its script\'s variable names cannot be read; stayoutside taken '
                      'as 0', c['lines'])
        self.assertEqual(c['kept'], ['4'])
        # into a Mournhold district from outdoors: an interior too
        c = self.case('out-to-district')
        self.assertEqual(c['taken'], ['pal', 'odd', 'plain', 'unread'])
        self.assertIn('Followers: packguar (ref 1002), 40 units away: not taken, its stayoutside is 1 (it stays out of '
                      'mh0003, an interior)', c['lines'])

    def test_stayoutside_counts_on_no_other_crossing(self):
        everyone = ['packguar', 'pal', 'odd', 'plain', 'unread']
        for name in ('room-to-room', 'out-to-out', 'room-to-out', 'district-to-room', 'no-load-known', 'no-reader'):
            c = self.case(name)
            self.assertEqual(c['taken'], everyone, name)
            # the local is not even read: no line about it, no stays-out line
            self.assertEqual(c['asked'], [], name)
            self.assertFalse([line for line in c['lines'] if 'stayoutside' in line], name)

    def test_stayoutside_comes_before_the_distance_and_never_asks_a_pursuer_or_an_escort(self):
        c = self.case('stays-out-far')
        self.assertEqual(c['taken'], [])
        self.assertEqual(c['asked'], ['farguar'])
        self.assertEqual(c['lines'], [
            'Followers: farguar (ref 1002), 300 units away: not taken, its stayoutside is 1 (it stays out of census, '
            'an interior)',
            'Followers: guard (ref 1003): not taken, it pursues you (a pursuer goes through no door)',
            'Followers: escort (ref 1004): not taken, it escorts you (an escort goes through no door)'])

    def test_an_escort_comes_across_a_region_maps_border(self):
        # ESCORT-FOLLOW-QUESTS-IN-PLAY-74: a region map's load is the player walking on in the open world, no door: the
        # original's actors walk across a cell border with their packages (worldimp.cpp moveObject). The escort comes
        # by the follower's rules: in reach, and not fighting the player (before: it stayed, as at a door, and the
        # escort never reached its point in the next area map)
        c = self.case('region-crossing')
        self.assertEqual(c['taken'], ['escort', 'calm'])
        self.assertEqual(c['lines'], [
            'Followers: escort (ref 1002), 40 units away: comes along',
            'Followers: farescort (ref 1003), 300 units away: left behind, farther than 200',
            'Followers: angryescort (ref 1004), 40 units away: not taken, it fights you; its fight ends',
            'Followers: guard (ref 1005): not taken, it pursues you (a pursuer goes through no door)',
            'Followers: calm (ref 1006), 40 units away: comes along'])
        self.assertEqual(c['kept'], ['2'])
        # through a door between two exteriors, and with no load pending (the fare's count before a travel), it stays
        for name in ('door-out-to-out', 'no-load-pending'):
            c = self.case(name)
            self.assertEqual(c['taken'], [], name)
            self.assertEqual(c['lines'],
                             ['Followers: escort (ref 1002): not taken, it escorts you (an escort goes through no door)'],
                             name)


class FollowersWiringTests(unittest.TestCase):
    def test_the_choice_is_the_one_rule(self):
        followers = function(code('aw_ambient.c'), HEAD)
        self.assertIn('choice=AW_AmbientFollowerChoice(running,combat,fights,stay,from_out,to_out,dist2);', followers)
        self.assertIn('running=s->travel==3 || s->travel==4?(AW_CrimePursues((unsigned long)s->ref)?3:1):'
                      's->travel==5?2:0;', followers)
        # an escort at a region map's load only: the load's way as aw_scene.c names it (AW_SceneLoadVia)
        self.assertIn('via=to?AW_SceneLoadVia():NULL;region=via && !strcmp(via,"region crossing");', followers)
        self.assertIn('if(running==2 && region)running=1;', followers)
        scene = code('aw_scene.c')
        self.assertIn('else copy_name(load_via,sizeof(load_via),region_crossing?"region crossing":', scene)
        self.assertIn('const char *AW_SceneLoadVia(void){return load_via;}', scene)
        self.assertNotIn('if(AW_CombatSlotState(s->e,NULL))continue;', followers)
        # the distance feet to feet (OpenMW's positions), at the door and in the read-only list
        self.assertIn('VectorSubtract(s->e->v.origin,p->v.origin,d);d[2]+=s->e->v.mins[2]-p->v.mins[2];dist2=DotProduct(d,d);',
                      followers)
        self.assertIn('VectorSubtract(s->e->v.origin,p->v.origin,d);d[2]+=s->e->v.mins[2]-p->v.mins[2];n++;',
                      function(code('aw_ambient.c'), 'int AW_AmbientFollowersRead(edict_t *p,const char *left_by) {'))
        # the fight with the player ends and the actor's row is taken again (the leave took it before)
        self.assertIn('AW_CombatActorEnd(s->e);AW_ActorsCapture(s->e);', followers)
        # the destination: the map the scene is loading, set before the followers are asked for (aw_scene.c)
        self.assertIn('to=AW_SceneLoadTarget();', followers)
        scene = code('aw_scene.c')
        self.assertIn('const char *AW_SceneLoadTarget(void) {return pending?next.target:NULL;}', scene)
        load = function(scene, 'static void load_scene(aw_scene_link_t *link,int immediate) {')
        self.assertLess(load.index('next=*link;pending=1;'), load.index('aw_scene_followers(p,1);'))
        # the pursuit is the crime row's (aw_crime.c)
        self.assertIn('return row && row->pursue;', function(code('aw_crime.c'), 'int AW_CrimePursues(unsigned long ref){'))

    def test_the_script_local_is_read_and_never_set(self):
        host = code('aw_mwhost.c')
        read = function(host, 'static int ambient_script_local(edict_t *e,const char *name,long *value){')
        self.assertIn('keys=locn_keys(script,&n);', read)
        self.assertIn('AW_MwvmLocalGet(ref,slot,&script,&cell)', read)
        self.assertIn('script_names_done();locn_now_script=-1;', read)   # the names table let go, as OnPCHitMe's
        for call in ('AW_MwvmLocalSet', 'AW_MwvmStateChanged', 'AW_MwvmRun', 'AW_MwvmCall'):
            self.assertNotIn(call, read)
        self.assertIn('aw_ambient_script_local=ambient_script_local;', host)

    def test_the_carry_and_the_arrival_say_what_happened(self):
        host = function(code('aw_mwhost.c'), 'static void followers(edict_t *p,int leave){')
        for line in ('"Followers: ref %lu carried (its entity, %lu bytes)\\n"',
                     '"Followers: ref %lu lost: no entity of it to carry\\n"',
                     '"Followers: ref %lu lost: its row could not be moved here\\n"',
                     '"Followers: ref %lu lost: it could not be spawned here\\n"',
                     '"Followers: %s (ref %lu) arrived at %.0f %.0f %.0f%s; its script %s\\n"',
                     '"Followers: %d carried left behind: another map loaded\\n"'):
            self.assertIn(line, host)
        # every loss counted as before
        self.assertEqual(host.count('crossed_lost++'), 4)


if __name__ == '__main__':
    unittest.main()
