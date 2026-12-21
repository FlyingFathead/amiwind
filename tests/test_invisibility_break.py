# SPDX-License-Identifier: GPL-3.0-only
"""INVISIBILITY-NEVER-BROKEN-75: an actor's own act ends its Invisibility, as the original's does: a cast (refused for
magicka too, never a power already used today), an attack's release (a blow, a shot, a pick or probe), an item used (a
magic item, a scroll, a potion, an ingredient that takes), an item picked up or dropped, an alchemy, repair or recharge
try, and a constant effect item put on (before its own effects land). Walking and talking keep it. Before v0.0.75
nothing ended it but its clock.

Natively: the pool's rule (aw_effects.c AW_EffectsBreak, every entry of the effect but a script's SetInvisible) and the
one policy (aw_cast.c break_invisibility, cut from the source and built with the real pool): the player's own act and
an actor's, an object's act ends nothing, the counts and the last act for dbg cast spell list. In the source: each act
calls it at its own place, before what the act brings lands (a potion's own Invisibility stays), each call behind a
test of its pointer, and every pointer set by AW_CastFrame and stood in for in the fixtures. The rules read: OpenMW
0.53 worldimp.cpp breakInvisibility, activespells.cpp purgeEffect and 338-341, character.cpp 1562, 1575 and 1729,
mwclass/actor.cpp 86-88, inventorywindow.cpp 838, hud.cpp 172, worlditemmodel.hpp 27, alchemy.cpp 556, repair.cpp 25,
recharge.cpp 47 (read, not copied)."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
HOOKS = {'aw_combat.c': 'aw_combat_invisibility_break', 'aw_inventory.c': 'aw_inventory_invisibility_break',
         'aw_alchemy.c': 'aw_alchemy_invisibility_break', 'aw_security.c': 'aw_security_invisibility_break',
         'aw_soulgem.c': 'aw_soulgem_invisibility_break', 'aw_scene.c': 'aw_scene_invisibility_break'}


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


def build_run(tmp, sources):
    exe = tmp / 'h'
    built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=all', '-I' + str(SRC)] + [str(s) for s in sources] + ['-o', str(exe)],
                           capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    return subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()


# the pool: a spell's, a potion's and a worn ring's Invisibility, a script's SetInvisible, a Fortify Strength of the
# player, an actor's Invisibility
POOL_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
int main(void){
    static aw_actor_t p,q;int n;
    memset(&p,0,sizeof(p));p.reference=AW_ACTOR_PLAYER_REF;memset(&q,0,sizeof(q));q.reference=0x42;
    AW_EffectsReset();
    AW_EffectsLand(&p,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,30,5);
    AW_EffectsLand(&p,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,60,AW_EFFECT_SOURCE_ITEM);
    AW_EffectsLand(&p,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_CONSTANT+3);
    AW_EffectsBaseModify(AW_ACTOR_PLAYER_REF,AW_EFFECT_INVISIBILITY,1);
    AW_EffectsLand(&p,79,0,10,30,5);
    AW_EffectsLand(&q,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,30,7);
    printf("before %.1f %.1f strength %d\n",AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG),
           AW_EffectsMagnitude(0x42,39,AW_EFFECT_NO_ARG),p.attr_mod[0]);
    n=AW_EffectsBreak(NULL,AW_ACTOR_PLAYER_REF,AW_EFFECT_INVISIBILITY);
    printf("broken %d now %.1f other %.1f strength %d count %d\n",n,AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG),
           AW_EffectsMagnitude(0x42,39,AW_EFFECT_NO_ARG),p.attr_mod[0],AW_EffectsCountOn(AW_ACTOR_PLAYER_REF));
    printf("again %d\n",AW_EffectsBreak(NULL,AW_ACTOR_PLAYER_REF,AW_EFFECT_INVISIBILITY));
    n=AW_EffectsBreak(&p,AW_ACTOR_PLAYER_REF,79);
    printf("fortify %d strength %d\n",n,p.attr_mod[0]);
    AW_EffectsBaseModify(AW_ACTOR_PLAYER_REF,AW_EFFECT_INVISIBILITY,-1);
    printf("script gone %.1f count %d\n",AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG),
           AW_EffectsCountOn(AW_ACTOR_PLAYER_REF));
    return 0;
}
'''

# the policy, cut from aw_cast.c: the player (NULL or the player's edict), an actor by its record, an object
POLICY_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
typedef struct edict_s {int id;} edict_t;
static edict_t player_edict,npc_edict,object_edict;
static edict_t *sv_player=&player_edict;
static aw_actor_t npc;
aw_actor_t *AW_MwscriptActorOf(struct edict_s *e,int *row){(void)row;return e==&npc_edict?&npc:NULL;}
static int said;
static void Con_DPrintf(const char *fmt,...){(void)fmt;said++;}
#include "invisibility_slice.c"
/* the worn items' part (aw_cast.c worn_broken, tests/test_worn_constant_effects.py): asked on each of the player's acts */
static int worn_asked;
static void worn_broken(int number){if(number==39)worn_asked++;}
static void show(const char *what){
    printf("%s: %.1f %.1f mine %lu theirs %lu last %s said %d worn %d\n",what,AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG),
           AW_EffectsMagnitude(0x42,39,AW_EFFECT_NO_ARG),invisibility_broken[0],invisibility_broken[1],invisibility_cause,said,
           worn_asked);
}
int main(void){
    static aw_actor_t p;
    memset(&p,0,sizeof(p));p.reference=AW_ACTOR_PLAYER_REF;memset(&npc,0,sizeof(npc));npc.reference=0x42;
    AW_EffectsReset();
    AW_EffectsLand(&p,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,30,5);
    AW_EffectsLand(&npc,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,30,7);
    show("start");
    break_invisibility(&object_edict,"an attack");show("object");
    break_invisibility(&npc_edict,"a cast");show("actor");
    break_invisibility(NULL,"a cast");show("cast");
    break_invisibility(NULL,"an attack");show("nothing left");
    AW_EffectsLand(&p,AW_EFFECT_INVISIBILITY,AW_EFFECT_NO_ARG,1,30,AW_EFFECT_SOURCE_ITEM);
    break_invisibility(sv_player,"an item picked up");show("pick-up");
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_the_pool_ends_every_entry_but_a_scripts(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-invis-'))
        try:
            (tmp / 'h.c').write_text(POOL_HARNESS, encoding='utf-8')
            out = build_run(tmp, [tmp / 'h.c', SRC / 'aw_effects.c'])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # three entries and the script's 1; the spell's, the potion's and the ring's go, the script's stays, the
        # actor's and the Fortify untouched; a second break finds nothing; a stat effect broken with its record is
        # undone; SetInvisible 0 takes the script's (fails on v0.0.75-dev2: no AW_EffectsBreak)
        self.assertEqual(out, ['before 4.0 1.0 strength 10', 'broken 3 now 1.0 other 1.0 strength 10 count 2', 'again 0',
                               'fortify 1 strength 0', 'script gone 0.0 count 0'])

    def test_the_policy_ends_the_actors_own(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-invis-'))
        try:
            cast = code('aw_cast.c')
            start = cast.index('static unsigned long invisibility_broken[2];')
            (tmp / 'invisibility_slice.c').write_text(
                '/* cut from aw_cast.c by tests/test_invisibility_break.py */\n' +
                cast[start:cast.index('\n}\n', start) + 3], encoding='utf-8')
            (tmp / 'h.c').write_text(POLICY_HARNESS, encoding='utf-8')
            out = build_run(tmp, ['-I' + str(tmp), tmp / 'h.c', SRC / 'aw_effects.c'])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # the worn items are asked on each of the player's acts, before the break (gamerules75; fails on 67ff9f8c6:
        # no worn_broken, the build stops on the definition being unused)
        self.assertEqual(out, ['start: 1.0 1.0 mine 0 theirs 0 last none said 0 worn 0',
                               'object: 1.0 1.0 mine 0 theirs 0 last none said 0 worn 0',
                               'actor: 1.0 0.0 mine 0 theirs 1 last none said 1 worn 0',
                               'cast: 0.0 0.0 mine 1 theirs 1 last a cast said 2 worn 1',
                               'nothing left: 0.0 0.0 mine 1 theirs 1 last a cast said 2 worn 2',
                               'pick-up: 0.0 0.0 mine 2 theirs 1 last an item picked up said 3 worn 3'])


class EachAct(unittest.TestCase):
    """Each act ends it at its own place, before what the act brings lands; fails on v0.0.75-dev2: no call at all."""

    def test_the_players_cast_and_magic_item(self):
        cast = uncommented(code('aw_cast.c'))
        now = function(cast, 'static void cast_now(void){')
        call = ('if(!(spell.type==AW_SPELL_TYPE_POWER && sel_kind==0 && !power_ready(sel_index)))'
                'break_invisibility(NULL,"a cast");')
        self.assertLess(now.index('lock_until=(float)sv.time+CAST_SECONDS;'), now.index(call))
        self.assertLess(now.index(call), now.index('if(!cast_allowed(p,'))   # refused for magicka: still broken
        use = function(cast, 'static int use_item(const aw_inventory_item_t *it){')
        self.assertLess(use.index('break_invisibility(NULL,"a magic item used");'), use.index('if(!item_cast(it,&mg,NULL,1))'))
        # the release casts nothing new: one break per cast
        self.assertNotIn('break_invisibility', function(cast, 'static void cast_release(void){'))

    def test_a_constant_effect_item_put_on(self):
        worn = uncommented(function(code('aw_cast.c'), 'static void worn_frame(void){'))
        call = 'if(!all)break_invisibility(NULL,"a constant effect item worn");'
        self.assertLess(worn.index('mg.type!=AW_ENCH_CONSTANT-1)continue;'), worn.index(call))
        self.assertLess(worn.index(call), worn.index('if(AW_EffectsLand(p,mg.e[k].effect,'))

    def test_attacks_casts_items_and_potions_of_every_fighter(self):
        combat = uncommented(code('aw_combat.c'))
        strike = function(combat, 'static void player_strike(edict_t *p) {')
        call = 'if(aw_combat_invisibility_break)aw_combat_invisibility_break(p,"an attack");'
        self.assertLess(strike.index(call), strike.index('if(aw_combat_player_ranged && aw_combat_player_ranged()){player_shoot(p);'))
        self.assertLess(strike.index(call), strike.index('if(aw_combat_player_tool && aw_combat_player_tool())return;'))
        release = combat[combat.index('s->struck=1;b0=Sys_FloatTime();'):]
        self.assertLess(release.index('aw_combat_invisibility_break(s->e,"an attack");'), release.index('if(s->shooting){'))
        start = function(combat, 'static int start_cast(slot_t *s,edict_t *p) {')
        self.assertLess(start.index('AW_ActorModCurrent(a,AWA_MAGICKA,-(float)mcost);'),
                        start.index('aw_combat_invisibility_break(s->e,"a cast");'))
        self.assertIn('aw_combat_invisibility_break(s->e,"a magic item used");', function(combat, 'static int item_try(slot_t *s) {'))
        drink = function(combat, 'static int potion_drink(slot_t *s,aw_actor_t *a,int best,float top,float other) {')
        self.assertLess(drink.index('AW_ActorRemoveItem(a,s->pot[best].item,1)'), drink.index('aw_combat_invisibility_break(s->e,"a potion drunk");'))
        self.assertLess(drink.index('aw_combat_invisibility_break(s->e,"a potion drunk");'), drink.index('landed=aw_combat_potion_drink?'))

    def test_pick_up_and_drop(self):
        inventory = uncommented(code('aw_inventory.c'))
        take = function(inventory, 'static int take_row(focus_row_t *row){')
        call = 'if(aw_inventory_invisibility_break)aw_inventory_invisibility_break(NULL,"an item picked up");'
        # before the take and its theft: the witness sees a visible thief
        self.assertLess(take.index(call), take.index('if(!AW_ItemAdd(&aw_state,item.id,1))'))
        use = function(inventory, 'int AW_InventoryUse(void){')
        self.assertEqual(use.count(call), 2)                                   # a drop of either table picked up again
        self.assertLess(use.index(call), use.index('if(!AW_LedgerPickup(&aw_state,&aw_ledger,map_drops[i].key)){'))
        self.assertLess(use.rindex(call), use.index('if(!AW_InventoryPickup(&aw_state,i)){'))
        drop = function(inventory, 'int AW_InventoryDropHere(const aw_inventory_item_t *item,int32_t count){')
        call = 'if(aw_inventory_invisibility_break)aw_inventory_invisibility_break(NULL,"an item dropped");'
        self.assertLess(drop.index('if(!inv_support(low,high))return 0;'), drop.index(call))
        self.assertLess(drop.index(call), drop.index('AW_CombatEquipmentStore();'))
        # a bound item's refusal comes first: no drop, nothing broken
        self.assertLess(drop.index('drop_reason=bound;return 0;'), drop.index(call))

    def test_potions_ingredients_alchemy_repair_recharge(self):
        alchemy = uncommented(code('aw_alchemy.c'))
        drink = function(alchemy, 'static int drink(const aw_inventory_item_t *it){')
        call = 'if(aw_alchemy_invisibility_break)aw_alchemy_invisibility_break(NULL,"a potion drunk");'
        self.assertLess(drink.index('if(!AW_ItemAdd(&aw_state,it->id,-1)){AW_TX_CAUSE_END();return 0;}'),
                        drink.index(call))
        self.assertLess(drink.index(call), drink.index('landed=AW_MwscriptLand('))   # the potion's own effects stay
        eat = function(alchemy, 'static int eat(const aw_inventory_item_t *it){')
        call = 'if(aw_alchemy_invisibility_break)aw_alchemy_invisibility_break(NULL,"an ingredient eaten");'
        self.assertLess(eat.index('if(ok){'), eat.index(call))                    # only an ingredient that takes
        self.assertLess(eat.index(call), eat.index('ok=AW_MwscriptLand('))
        brew = function(alchemy, 'static int brew(int count){')
        self.assertLess(brew.index('if(ready!=AW_ALCHEMY_OK && ready!=AW_ALCHEMY_NO_EFFECTS)break;'),
                        brew.index('if(!i && aw_alchemy_invisibility_break)aw_alchemy_invisibility_break(NULL,"an alchemy try");'))
        repair = function(uncommented(code('aw_security.c')), 'static void repair_chosen(void *ctx,int row){')
        self.assertLess(repair.index('if(x->max<=0)return;'),
                        repair.index('aw_security_invisibility_break(NULL,"a repair try");'))
        recharge = function(uncommented(code('aw_soulgem.c')), 'static void recharge_chosen(void *ctx,int row){')
        self.assertLess(recharge.index('aw_soulgem_invisibility_break(NULL,"a recharge try");'), recharge.index('r=AW_Roll(100);'))

    def test_walking_and_talking_keep_it(self):
        # walking, running, sneaking, a jump and the dialogue window end nothing; the activation that opened the talk
        # did (below)
        for name in ('aw_move.c', 'aw_dialwin.c', 'aw_doors.c', 'aw_cstrip.c'):
            path = SRC / name
            if path.is_file():
                self.assertNotIn('invisibility_break', code(name), name)

    def test_every_activation_ends_it(self):
        """gamerules75: the player's use key on any focus ends it before what the use does (a door, locked or not; a
        container; a person, a body, a ride; an activator, an item, a plant; a refusal), as OpenMW 0.53
        activationhandlers.lua 46 does before every standard activation; E on nothing does not. Fails on 67ff9f8c6:
        AW_SceneUse has no call (ValueError at use.index(call))."""
        use = function(uncommented(code('aw_scene.c')), 'int AW_SceneUse(void) {')
        call = 'if(aw_scene_invisibility_break)aw_scene_invisibility_break(NULL,act);'
        self.assertLess(use.index('if(AW_PlayerDead())return 1;'), use.index(call))   # dead: nothing used
        self.assertLess(use.index('if(pending || door_ready || recall_ready)return 1;'), use.index(call))
        self.assertLess(use.index('kind=focus_kind();'), use.index('if(kind!=AW_FOCUS_NONE){'))
        self.assertLess(use.index('if(kind!=AW_FOCUS_NONE){'), use.index(call))
        for then in ('if(aw_corpse_use && aw_corpse_use())return 1;', 'travel_use(', 'AW_InventoryUse()', 'use_link(',
                     'aw_hinged_use'):
            self.assertLess(use.index(call), use.index(then), then)
        self.assertEqual(use.count('aw_scene_invisibility_break('), 1)
        # a script's Activate (OpenMW: interpretercontext.cpp executeActivation, no Lua handler) ends nothing
        scene = uncommented(code('aw_scene.c'))
        self.assertEqual(scene.count('aw_scene_invisibility_break('), 1)
        self.assertNotIn('invisibility_break', function(uncommented(code('aw_inventory.c')),
                                                         'int AW_ContainerActivate(unsigned reference){'))
        self.assertNotIn('invisibility_break', uncommented(code('aw_corpse.c')))

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_activation_words_by_focus(self):
        """The block of AW_SceneUse built natively with each focus kind: nothing aimed at ends nothing; a person or
        creature, an object, a load door and a hinged door each end it with their own words for dbg cast spell list."""
        use = function(code('aw_scene.c'), 'int AW_SceneUse(void) {')
        start = use.index('    if(kind!=AW_FOCUS_NONE){')
        block = use[start:use.index('\n    }\n', start) + 7]
        harness = ('#include <stdio.h>\n#include "aw_activate.h"\nstruct edict_s;\n'
                   'static void said(struct edict_s *actor,const char *cause){printf("%s %s\\n",actor?"actor":"player",cause);}\n'
                   'static void (*aw_scene_invisibility_break)(struct edict_s *actor,const char *cause)=said;\n'
                   'static void use(int kind){\n' + block + '}\n'
                   'int main(void){int k;for(k=AW_FOCUS_NONE;k<AW_FOCUS_KINDS;k++){printf("kind %d\\n",k);use(k);}return 0;}\n')
        tmp = Path(tempfile.mkdtemp(prefix='aw-invis-'))
        try:
            (tmp / 'h.c').write_text(harness, encoding='utf-8')
            out = build_run(tmp, [tmp / 'h.c'])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(out, ['kind 0', 'kind 1', 'player a person or creature activated', 'kind 2',
                               'player an object activated', 'kind 3', 'player a door used', 'kind 4', 'player a door used'])


class Wiring(unittest.TestCase):
    def test_every_pointer_defined_once_set_by_the_cast_frame_and_stood_in_for(self):
        cast = uncommented(code('aw_cast.c'))
        frame = function(cast, 'void AW_CastFrame(void){')
        self.assertIn('aw_combat_invisibility_break=aw_inventory_invisibility_break=aw_alchemy_invisibility_break=\n'
                      '        aw_security_invisibility_break=aw_soulgem_invisibility_break=break_invisibility;', frame)
        self.assertIn('aw_scene_invisibility_break=break_invisibility;', frame)   # every activation (gamerules75)
        stubs = (ROOT / 'tests' / 'aga_hook_stubs.c').read_text(encoding='utf-8')
        for name, hook in HOOKS.items():
            defined = [n for n in os.listdir(SRC) if n.endswith('.c') and
                       re.search(r'^void \(\*%s\)\(struct edict_s \*actor,const char \*cause\);' % hook,
                                 (SRC / n).read_text(encoding='latin-1'), re.M)]
            self.assertEqual(defined, [name], hook)
            self.assertIn('WEAK void (*%s)(struct edict_s *actor,const char *cause);' % hook, stubs)
            # each call behind a test of its pointer: a fixture without aw_cast.c ends nothing
            text = uncommented(code(name))
            for m in re.finditer(r'\b%s\(' % hook, text):
                before = text[max(0, m.start() - 200):m.start()]
                self.assertRegex(before, r'if\((!i && )?%s\)\s*$' % hook, '%s: %s without a test of it' % (name, hook))

    def test_the_count_line_and_the_pool_rule(self):
        cast = code('aw_cast.c')
        self.assertIn('Con_Printf("Invisibility broken: %lu of yours (the last by %s), %lu of other actors\'\\n",'
                      'invisibility_broken[0],', cast)
        pool = uncommented(function(code('aw_effects.c'), 'int AW_EffectsBreak(aw_actor_t *a,uint32_t owner,int number){'))
        self.assertIn('e->source==AW_EFFECT_SOURCE_SCRIPT)continue;', pool)
        self.assertIn('int AW_EffectsBreak(aw_actor_t *a,uint32_t owner,int number);', code('aw_effects.h'))

    def test_the_release_list_carries_the_test(self):
        self.assertIn('"tests/test_invisibility_break.py"', (ROOT / 'tools/release-files.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
