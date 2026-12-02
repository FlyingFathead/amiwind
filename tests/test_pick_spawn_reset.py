# SPDX-License-Identifier: GPL-3.0-only
"""A new actor in an edict starts its animation picks afresh (CREATURE-SHIELD-ON-STRIKING-HAND-69,
CREATURE-ARMED-SWINGS-HANDTOHAND-69; read only, no build).

The state pick (engine/aga/src/aw_animkit.c AW_AnimPickPreSend) keeps one picker per edict: the stance the actor drew,
whether it fights, its draw or put-away under way. It told a new map by the world model's pointer alone
(pick_world != sv.worldmodel), and the same map spawned again keeps that pointer. The combat playground spawns every
group on the same pit, so its second group found its first fighter's picker in the same edict: on the v0.0.69-dev7
image (a check session of 2026-11-27) the skeleton champion (silver war axe, one-handed, iron shield) came
right after the skeleton (iron warhammer, two-handed close); both are drawn with the skeleton's one model, so the
picker's table matched, it was marked as fighting, and the champion never played its own draw: it kept the two-handed
stance, whose grip puts the left hand, and the shield on it, on the striking hands (the shared table's two-handed chop
keeps the shield bone within 15 units of the weapon bone, the one-handed chop up to 60 apart), hides the axe behind the
shield, and swings the two-handed chop. The same champion as the first group of a session fought as the original.

The original keeps this state per actor (OpenMW apps/openmw/mwmechanics/character.cpp: one CharacterController per
actor, made when the actor is added to the scene; read, not copied). Now a new server drops every picker (sv_main.c
SV_SpawnServer calls AW_AnimPickServerReset, as it calls the item and combat resets) and an actor's spawn drops its
edict's (aw_items.c AW_ItemsPrep, the one call every spawn makes, tells aw_animkit.c through aw_items_spawned).
These are the wiring contracts; aw_animkit.c has no native fixture (it needs the whole server).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


class PickServerResetTests(unittest.TestCase):
    def test_every_server_spawn_drops_the_picks_before_the_new_entities(self):
        server = code('sv_main.c')
        spawn = server[server.index('void SV_SpawnServer (char *server)\n#endif\n{'):]
        spawn = spawn[:spawn.index('\n}\n')]
        reset = spawn.index('AW_AnimPickServerReset();')
        self.assertLess(spawn.index('memset (&sv, 0, sizeof(sv));'), reset)
        self.assertLess(reset, spawn.index('ED_LoadFromFile (sv.worldmodel->entities);'))
        # declared where it is called, not in a header a build stage keys
        self.assertIn('void AW_AnimPickServerReset(void);', spawn)
        for header in ('aw_animkit.h', 'aw_animpick.h', 'aw_anim.h'):
            with self.subTest(header=header):
                self.assertNotIn('AW_AnimPickServerReset', (SRC / header).read_text(encoding='latin-1'))

    def test_the_reset_drops_every_picker_and_every_forced_group(self):
        kit = code('aw_animkit.c')
        reset = body(kit, 'void AW_AnimPickServerReset(void) {')
        self.assertIn('for(i=0;i<PICKERS;i++)pick_drop(&pickers[i]);', reset)
        self.assertIn('pick_world=NULL;', reset)
        self.assertIn('memset(forced,0,sizeof(forced));forced_count=0;forced_world=NULL;', reset)

    def test_a_dropped_picker_is_a_fresh_one(self):
        kit = code('aw_animkit.c')
        drop = kit[kit.index('static void pick_drop(picker_t *p) {'):]
        drop = drop[:drop.index('\n')]
        self.assertIn('memset(p,0,sizeof(*p));', drop)
        # the same marks a new picker gets (picker_of's create path)
        for mark in ('p->over_from=-1;', 'p->gi=-1;', 'p->torso_root=-1;'):
            self.assertIn(mark, drop)
        create = body(kit, 'static picker_t *picker_of(edict_t *e,int create) {')
        self.assertIn('pickers[old].over_from=-1;pickers[old].gi=-1;pickers[old].torso_root=-1;', create)

    def test_a_fresh_picker_draws_the_actors_own_weapon(self):
        # the stance is chosen only at the draw, from the actor's own record: a picker kept as fighting skipped it
        drive = body(code('aw_animkit.c'), 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,')
        draw = drive.index('if(fighting && !p->fighting){')
        self.assertLess(draw, drive.index('p->weapon=were?AW_PW_HANDTOHAND:weapon_of(e);'))
        self.assertIn('int w=AW_MwscriptWeaponType(e);', body(code('aw_animkit.c'), 'static int weapon_of(edict_t *e) {'))


class PickSpawnDropTests(unittest.TestCase):
    def test_every_spawn_tells_the_animation_kit(self):
        items = code('aw_items.c')
        self.assertIn('void (*aw_items_spawned)(edict_t *actor);', items)
        prep = body(items, 'void AW_ItemsPrep(edict_t *actor) {')
        told = prep.index('if(aw_items_spawned)aw_items_spawned(actor);')
        # before any return that would skip it for an actor spawned in play (a script's PlaceAtPC loads its spawn too)
        self.assertLess(told, prep.index('sv.state!=ss_loading)return;'))
        self.assertLess(prep.index('n=NUM_FOR_EDICT(actor);'), told)

    def test_the_kit_drops_only_that_edicts_picker(self):
        kit = code('aw_animkit.c')
        self.assertIn('extern void (*aw_items_spawned)(edict_t *actor);', kit)
        self.assertIn('aw_items_spawned=pick_spawned;', body(kit, 'void AW_AnimPickInit(void) {'))
        spawned = body(kit, 'static void pick_spawned(edict_t *e) {')
        self.assertIn('picker_of(e,0)', spawned)       # never creates one, never another edict's
        self.assertIn('pick_drop(p);', spawned)

    def test_every_spawn_route_calls_the_item_prep(self):
        # the routes an actor comes into play by: a placed actor's spawn function (world.qc aw_npc -> aw_animprep, the
        # builtin preps both), the combat playground, a summoned copy
        self.assertIn('AW_ItemsPrep(G_EDICT(OFS_PARM0));', code('pr_cmds.c'))
        self.assertIn('AW_ItemsPrep(e);', code('aw_arena.c'))
        self.assertIn('AW_ItemsPrep (copy);', code('aw_actors.c'))

    def test_the_counts_are_shown(self):
        kit = code('aw_animkit.c')
        self.assertIn('Picks started afresh: %lu new servers, %lu spawns into an edict that had picks.', kit)


class PickerTableTests(unittest.TestCase):
    """JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: the opening journey's summoned guard took no health off the player from
    v0.0.71-dev2 to dev6. It is the scene's last edict, and from v0.0.71-dev2 (a35cdbc94: Seyda Neen's empty levelled
    points roll again) more actors were driven in a send there than the picker table held (48). The table took the least
    recently seen picker whatever its age, and every actor of a send is seen at the same moment, so the last actors of
    every send took a picker made afresh, each send: the fighting guard's weapon draw started again each send, and the
    fight starts no swing under a draw (ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69). The rule itself is tested natively
    (tests/aga_animkit_test.c through tests/test_animkit.py); here its wiring, by the source."""

    def test_a_new_actor_takes_the_slot_the_rule_gives(self):
        kit = code('aw_animkit.c')
        create = body(kit, 'static picker_t *picker_of(edict_t *e,int create) {')
        self.assertIn('old=AW_AnimKitPickerSlot(PICKERS,used,sent,fighting,pick_sends,fighter)', create)
        self.assertIn('fighter=create>1 || (f && !f->dead);', create)
        self.assertIn('pickers[old].send=pick_sends;', create)
        self.assertNotIn('.seen<', create)                    # no longer the least recently seen, whatever its age
        rules = code('aw_animkit_rules.c')
        self.assertIn('int AW_AnimKitPickerSlot(int count,const unsigned char *used,const unsigned long *last,', rules)
        # declared beside its caller, not in a header a build stage keys
        self.assertNotIn('AW_AnimKitPickerSlot', (SRC / 'aw_animkit.h').read_text(encoding='latin-1'))

    def test_every_drive_marks_its_picker_in_use(self):
        kit = code('aw_animkit.c')
        drive = body(kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,')
        self.assertIn('p->send=pick_sends;', drive)
        presend = body(kit, 'void AW_AnimPickPreSend(void) {')
        self.assertIn('if(!(p=picker_of(e,were?2:1))){pick_past++;pick_past_now++;continue;}', presend)
        self.assertLess(presend.index('pick_sends++;'), presend.index('picker_of(e,were?2:1)'))

    def test_the_table_holds_a_busy_scene(self):
        self.assertRegex(code('aw_animkit.c'), r'#define PICKERS (9[6-9]|\d{3})\b')

    def test_a_draw_the_send_no_longer_plays_holds_no_swing(self):
        drawing = body(code('aw_animkit.c'), 'int AW_AnimKitDrawing(edict_t *e) {')
        self.assertIn('p->send+1>=pick_sends', drawing)

    def test_the_table_is_shown(self):
        self.assertIn('Picker table: %d of %d in use; this send %d actors driven, %d past the table; most in one send %d; ',
                      code('aw_animkit.c'))


if __name__ == '__main__':
    unittest.main()
