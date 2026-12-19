# SPDX-License-Identifier: GPL-3.0-only
"""INVISIBILITY-NEVER-BROKEN-75, the worn items' constant effects (gamerules75).

Part 1b: an act of the player's that breaks a worn item's Invisibility (a constant effect) leaves it off through a save
and a load, until the item is taken off and put on again; every other effect of the same item, and of every other worn
item, is landed again by the load at the magnitude the save holds. Part 1c: two sources of Invisibility (a worn ring and
a spell or a potion), both broken by one act, saved and loaded: only the source put on again (the ring) or cast again
(the spell) is active. Part 1d: the constant-effect guard, the effects whose worn items the game leans on (Fortify
Attribute and Skill, the Resists, Water Breathing and Walking, Levitate, Feather, Chameleon, Night Eye, Light, Restore
Health, Fatigue and Magicka, Sanctuary, Shield): worn, saved, loaded, still on at the same magnitude; loaded from a save
whose effects block cannot be read, landed again from what is worn; taken off, gone; put back on, back. The guard is run
a second time with the load's landing of every slot taken out of the code, and must then fail.

The code under test is cut from engine/aga/src/aw_cast.c (break_invisibility, the worn items' block up to worn_frame)
and built with the real effects pool (aw_effects.c) and the cast rules (aw_cast_rules.c); the save is the pool's own
AWEF block (AW_EffectsExport / AW_EffectsImport), the named facts of the world change list a table copied with it, the
player's record saved and restored as the game's is. The rules read (not copied): OpenMW 0.53
apps/openmw/mwmechanics/activespells.cpp purgeEffect 651-662 (the effect leaves the item's active spell), update
261-264 and 440-455 (an equipment spell stays while its item is worn), 330-342 (a load does not land it again; an item
put on starts anew), writeState and readState 684-699 (the active spells are saved with their magnitudes)."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def cut(text, start, end='\n}\n'):
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)]


def slice_of(cast):
    """break_invisibility and the worn items' block of aw_cast.c, with the item_magic_t type they use"""
    typedef = cut(cast, 'typedef struct {int n,type;float cost,charge;', '\n')
    policy = cut(cast, 'static unsigned long invisibility_broken[2];')
    start = cast.index('/* Constant Effect: each equipment slot')
    worn = cast[start:cast.index('static void worn_frame(void){', start)] + cut(cast, 'static void worn_frame(void){')
    return ('/* cut from aw_cast.c by tests/test_worn_constant_effects.py */\n' + typedef +
            'static int item_magic(const aw_inventory_item_t *it,item_magic_t *out);   /* the fixture\'s, below */\n' +
            policy + worn)


# what the slice needs: the player and his record, the worn items' table, the fact store saved with the game
PRELUDE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_effects.h"
#include "aw_cast.h"
#include "aw_inventory.h"
#include "aw_roll.h"
typedef struct edict_s {int id;} edict_t;
static edict_t player_edict;
static edict_t *sv_player=&player_edict;
aw_state_t aw_state;
static aw_actor_t player,saved_player;
aw_actor_t *AW_MwscriptActorOf(struct edict_s *e,int *row){(void)e;(void)row;return NULL;}
aw_actor_t *AW_MwscriptPlayerRecord(void){return &player;}
void AW_MwscriptPlayerStore(aw_actor_t *a){(void)a;}
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id){(void)state;(void)kind;return id && id[0]?1:0;}
int AW_EffectsHasFrom(uint32_t owner,int effect,int source);
static void Con_DPrintf(const char *fmt,...){(void)fmt;}
static void Q_strncpy(char *d,char *s,int n){strncpy(d,s,(size_t)n);}
#define Q_snprintf snprintf
static unsigned long worn_landed,worn_refused;
/* the world change list's named facts, and their copy in the saved game */
typedef struct {char id[96];int32_t v;} fact_t;
static fact_t facts[32],saved_facts[32];static int fact_n,saved_fact_n;
static int fget(const char *id,int32_t *out){int i;for(i=0;i<fact_n;i++)if(!strcmp(facts[i].id,id)){*out=facts[i].v;return 1;}return 0;}
static int fset(const char *id,int32_t v){
    int i;for(i=0;i<fact_n && strcmp(facts[i].id,id);i++);
    if(i==fact_n){if(fact_n>=32)return 0;fact_n++;strcpy(facts[i].id,id);}
    facts[i].v=v;return 1;
}
int (*aw_state_fact_get)(const char *id,int32_t *out)=fget;
int (*aw_state_fact_set)(const char *id,int32_t value)=fset;
int facts_on(void){int i,n=0;for(i=0;i<fact_n;i++)n+=facts[i].v!=0;return n;}
/* the worn items: an id, its effects (number, attribute or skill, magnitude from, to) */
typedef struct {const char *id;int n;int fx[8][4];} worn_item_t;
static const worn_item_t *items;static int item_count;
int AW_InventoryRead(const char *id,aw_inventory_item_t *it){
    int i;
    for(i=0;i<item_count;i++)if(!strcmp(items[i].id,id)){
        memset(it,0,sizeof(*it));strcpy(it->id,id);strcpy(it->name,id);strcpy(it->enchantment,id);
        it->enchant_kind=AW_ENCH_CONSTANT;return 1;
    }
    return 0;
}
'''

# after the slice: item_magic from the table, the save and the load
AFTER = r'''
static int item_magic(const aw_inventory_item_t *it,item_magic_t *out){
    int i,k;
    memset(out,0,sizeof(*out));
    for(i=0;i<item_count;i++)if(!strcmp(items[i].id,it->id)){
        out->type=AW_ENCH_CONSTANT-1;out->n=items[i].n;
        for(k=0;k<out->n;k++){
            int effect=items[i].fx[k][0],arg=items[i].fx[k][1];
            out->e[k].effect=(int16_t)effect;out->e[k].attribute=-1;out->e[k].skill=-1;
            if(effect==79)out->e[k].attribute=(signed char)arg;
            if(effect==83)out->e[k].skill=(signed char)arg;
            out->e[k].magnitude_min=(unsigned short)items[i].fx[k][2];out->e[k].magnitude_max=(unsigned short)items[i].fx[k][3];
            if(effect==39)out->m[k].flags=AW_MGEF_NO_MAGNITUDE;   /* Invisibility has none */
        }
        return out->n>0;
    }
    return 0;
}
static unsigned char block[2048];static int block_bytes;
static void save(void){
    block_bytes=AW_EffectsExport(block,sizeof(block));
    memcpy(saved_facts,facts,sizeof(facts));saved_fact_n=fact_n;saved_player=player;
}
static void load(int readable){
    if(readable)(void)AW_EffectsImport(block,block_bytes);
    else (void)AW_EffectsImport(block,3);   /* a block that cannot be read: nothing is active */
    memcpy(facts,saved_facts,sizeof(facts));fact_n=saved_fact_n;player=saved_player;
}
static void wear(int slot,const char *id){strcpy(aw_state.inventory.equipped[slot],id);}
static void start(void){
    srand(75);memset(&aw_state,0,sizeof(aw_state));memset(&player,0,sizeof(player));player.reference=AW_ACTOR_PLAYER_REF;
    fact_n=0;AW_EffectsReset();
}
int from(int effect,int slot){return AW_EffectsHasFrom(AW_ACTOR_PLAYER_REF,effect,AW_EFFECT_SOURCE_CONSTANT+slot);}
'''

LRING = 'AW_SLOT_LRING'


def build_run(tmp, cast_text, main):
    (tmp / 'worn_slice.c').write_text(slice_of(cast_text), encoding='utf-8')
    (tmp / 'h.c').write_text(PRELUDE + '#include "worn_slice.c"\n' + AFTER + main, encoding='utf-8')
    exe = tmp / 'h'
    # -Wno-unused-function: the slice's helpers that one fixture does not call (each is called by another)
    built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-Wno-unused-function',
                            '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=all', '-I' + str(SRC), '-I' + str(tmp), str(tmp / 'h.c'),
                            str(SRC / 'aw_effects.c'), str(SRC / 'aw_cast_rules.c'), '-lm', '-o', str(exe)],
                           capture_output=True, text=True)
    if built.returncode:
        raise AssertionError(built.stdout + built.stderr)
    return subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()


def fields(line):
    """'phase: a=1 b=2.5' -> ('phase', {'a': 1.0, 'b': 2.5})"""
    phase, rest = line.split(':', 1)
    return phase, {k: float(v) for k, v in re.findall(r'(\w+)=(-?[\d.]+)', rest)}


# 1b: a ring of Invisibility and Fortify Strength 5 to 25 on the left hand, an amulet of Water Breathing
RING_MAIN = r'''
static const worn_item_t table[]={{"ring_shadow",2,{{39,-1,1,1},{79,0,5,25}}},{"amulet_water",1,{{0,-1,1,1}}}};
static void show(const char *what){
    printf("%s: invisibility=%.0f ring=%d fortify=%.0f strength=%d water=%.0f facts=%d\n",what,
           AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG),from(39,AW_SLOT_LRING),
           AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,79,0),player.attr_mod[0],
           AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,0,AW_EFFECT_NO_ARG),facts_on());
}
int main(void){
    items=table;item_count=2;start();
    wear(AW_SLOT_LRING,"ring_shadow");wear(AW_SLOT_AMULET,"amulet_water");worn_frame();show("worn");
    break_invisibility(NULL,"a door used");show("broken");
    save();load(1);worn_frame();show("loaded");
    load(1);worn_frame();show("loaded again");
    wear(AW_SLOT_LRING,"");worn_frame();show("taken off");
    wear(AW_SLOT_LRING,"ring_shadow");worn_frame();show("put on");
    save();load(1);worn_frame();show("saved worn");
    return 0;
}
'''

# 1b, the inventory window: taken off and put on again while the game stands still (no frame between)
PAUSED_MAIN = r'''
static const worn_item_t table[]={{"ring_shadow",1,{{39,-1,1,1}}}};
static void show(const char *what){
    printf("%s: invisibility=%.0f ring=%d facts=%d\n",what,AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG),
           from(39,AW_SLOT_LRING),facts_on());
}
int main(void){
    items=table;item_count=1;start();
    wear(AW_SLOT_LRING,"ring_shadow");worn_frame();
    break_invisibility(NULL,"an object activated");show("broken");
    save();load(1);worn_frame();show("loaded");
    /* aw_inventory.c slot_clear's order: the slot emptied, then told */
    wear(AW_SLOT_LRING,"");worn_slot_emptied(AW_SLOT_LRING,"ring_shadow");show("taken off, paused");
    wear(AW_SLOT_LRING,"ring_shadow");save();worn_frame();show("put on, a frame later");
    load(1);worn_frame();show("the save made in the pause");
    return 0;
}
'''

# 1c: the ring and a spell's Invisibility (source 5), or a potion's (an item's source); one act breaks both
TWO_MAIN = r'''
static const worn_item_t table[]={{"ring_shadow",1,{{39,-1,1,1}}}};
static void show(const char *what,int other){
    printf("%s: ring=%d other=%d total=%.0f\n",what,from(39,AW_SLOT_LRING),
           AW_EffectsHasFrom(AW_ACTOR_PLAYER_REF,39,other),AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG));
}
static void run(const char *name,int other){
    char line[64];
    start();wear(AW_SLOT_LRING,"ring_shadow");worn_frame();
    AW_EffectsLand(&player,39,AW_EFFECT_NO_ARG,1,30,other);
    snprintf(line,sizeof(line),"%s both",name);show(line,other);
    break_invisibility(NULL,"an object activated");
    snprintf(line,sizeof(line),"%s broken",name);show(line,other);
    save();load(1);worn_frame();
    snprintf(line,sizeof(line),"%s loaded",name);show(line,other);
    /* the ring taken off and put on again: the ring's alone */
    wear(AW_SLOT_LRING,"");worn_frame();wear(AW_SLOT_LRING,"ring_shadow");worn_frame();
    snprintf(line,sizeof(line),"%s ring again",name);show(line,other);
    /* the same save loaded, and the other source used again instead: its alone */
    load(1);worn_frame();AW_EffectsLand(&player,39,AW_EFFECT_NO_ARG,1,30,other);
    snprintf(line,sizeof(line),"%s other again",name);show(line,other);
}
int main(void){
    items=table;item_count=1;
    run("spell",5);run("potion",AW_EFFECT_SOURCE_ITEM);
    return 0;
}
'''

# 1d: the guard. Each effect: number, attribute or skill (-1 none), magnitude from, to. Fortify Attribute (Strength),
# Fortify Skill (Athletics), Resist Fire, Frost, Shock, Magicka, Common and Blight Disease, Poison, Water Breathing,
# Water Walking, Levitate, Feather, Chameleon, Night Eye, Light, Restore Health, Magicka, Fatigue, Sanctuary, Shield
# (OpenMW 0.53 components/esm3/loadmgef.cpp, the effect names in number order from line 435)
GUARD = [(79, 0, 5, 25), (83, 8, 10, 30), (90, -1, 10, 40), (91, -1, 10, 40), (92, -1, 10, 40), (93, -1, 5, 20),
         (94, -1, 20, 60), (95, -1, 20, 60), (97, -1, 10, 40), (0, -1, 1, 1), (2, -1, 1, 1), (10, -1, 5, 15),
         (8, -1, 10, 30), (40, -1, 5, 25), (43, -1, 10, 30), (41, -1, 5, 20), (75, -1, 1, 3), (76, -1, 1, 3),
         (77, -1, 2, 6), (42, -1, 5, 25), (3, -1, 5, 25)]


def guard_main():
    per_item = [GUARD[i:i + 4] for i in range(0, len(GUARD), 4)]
    slots = ['AW_SLOT_AMULET', 'AW_SLOT_LRING', 'AW_SLOT_RRING', 'AW_SLOT_BELT', 'AW_SLOT_BOOTS', 'AW_SLOT_SHIRT']
    rows = []
    for n, fx in enumerate(per_item):
        rows.append('{"c_item_%d",%d,{%s}}' % (n, len(fx), ','.join('{%d,%d,%d,%d}' % e for e in fx)))
    effects = ','.join('{%d,%d}' % (e, a) for e, a, _, _ in GUARD)
    return r'''
static const worn_item_t table[]={%s};
static const char *slot_item[]={%s};static const int slot_of[]={%s};
static const int fx[][2]={%s};
static void show(const char *what){
    unsigned k;
    for(k=0;k<sizeof(fx)/sizeof(fx[0]);k++)
        printf("%%s: effect=%%d arg=%%d magnitude=%%.0f\n",what,fx[k][0],fx[k][1],
               AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,fx[k][0],fx[k][1]>=0?fx[k][1]:AW_EFFECT_NO_ARG));
    printf("%%s: strength=%%d athletics=%%d\n",what,player.attr_mod[0],player.skill_mod[8]);
}
static void wear_all(int on){unsigned s;for(s=0;s<sizeof(slot_of)/sizeof(slot_of[0]);s++)wear(slot_of[s],on?slot_item[s]:"");}
int main(void){
    items=table;item_count=%d;start();
    wear_all(1);worn_frame();show("worn");
    save();load(1);worn_frame();show("loaded");
    load(1);worn_frame();show("loaded again");
    load(0);memset(player.attr_mod,0,sizeof(player.attr_mod));memset(player.skill_mod,0,sizeof(player.skill_mod));
    worn_frame();show("unreadable block");
    wear_all(0);worn_frame();show("taken off");
    wear_all(1);worn_frame();show("put back on");
    return 0;
}
''' % (','.join(rows), ','.join('"c_item_%d"' % n for n in range(len(per_item))),
       ','.join(slots[:len(per_item)]), effects, len(per_item))


def by_phase(out):
    phases = {}
    for line in out:
        phase, f = fields(line)
        if 'effect' in f:
            phases.setdefault(phase, {})[(int(f['effect']), int(f['arg']))] = f['magnitude']
        else:
            phases.setdefault(phase + ' stats', {}).update(f)
    return phases


def guard_failures(out):
    """the guard's verdict on a run: a list of what failed, empty when every effect held"""
    p, bad = by_phase(out), []
    ranges = {(e, a): (lo, hi) for e, a, lo, hi in GUARD}
    for phase in ('worn', 'loaded', 'loaded again', 'unreadable block', 'put back on'):
        for key, (lo, hi) in ranges.items():
            m = p.get(phase, {}).get(key, 0)
            if not lo <= m <= hi:
                bad.append('%s: effect %d arg %d magnitude %g, not %d to %d' % (phase, key[0], key[1], m, lo, hi))
    for phase in ('loaded', 'loaded again'):
        for key in ranges:
            if p.get(phase, {}).get(key) != p.get('worn', {}).get(key):
                bad.append('%s: effect %d arg %d magnitude %s, worn %s' % (phase, key[0], key[1], p.get(phase, {}).get(key),
                                                                          p.get('worn', {}).get(key)))
        if p.get(phase + ' stats') != p.get('worn stats'):
            bad.append('%s: stats %s, worn %s' % (phase, p.get(phase + ' stats'), p.get('worn stats')))
    worn = p.get('worn stats', {})
    if not (worn.get('strength', 0) == p['worn'][(79, 0)] and worn.get('athletics', 0) == p['worn'][(83, 8)]):
        bad.append('worn: the Fortify magnitudes are not on the stats: %s' % worn)
    for key in ranges:
        if p.get('taken off', {}).get(key, 1):
            bad.append('taken off: effect %d arg %d still %s' % (key[0], key[1], p.get('taken off', {}).get(key)))
    if p.get('taken off stats') != {'strength': 0, 'athletics': 0}:
        bad.append('taken off: stats %s' % p.get('taken off stats'))
    return bad


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class WornItems(unittest.TestCase):
    def run_main(self, main, cast_text=None):
        tmp = Path(tempfile.mkdtemp(prefix='aw-worn-'))
        try:
            return build_run(tmp, cast_text or (SRC / 'aw_cast.c').read_text(encoding='latin-1'), main)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_broken_ring_stays_off_through_a_load(self):
        """1b. Fails on 67ff9f8c6 at the first check of 'loaded' (line 328): the load landed the ring's Invisibility
        again (ring=1) and rolled its Fortify again."""
        out = dict(fields(line) for line in self.run_main(RING_MAIN))
        worn, m = out['worn'], out['worn']['fortify']
        self.assertTrue(5 <= m <= 25 and worn['strength'] == m, worn)
        self.assertEqual((out['loaded']['invisibility'], out['loaded']['ring'], out['loaded']['fortify']), (0, 0, m),
                         'the load landed the broken ring again, or rolled its Fortify again')
        self.assertEqual(worn, {'invisibility': 1, 'ring': 1, 'fortify': m, 'strength': m, 'water': 1, 'facts': 0})
        self.assertEqual(out['broken'], {'invisibility': 0, 'ring': 0, 'fortify': m, 'strength': m, 'water': 1, 'facts': 1})
        self.assertEqual(out['loaded'], out['broken'])        # off, the rest at the saved magnitude
        self.assertEqual(out['loaded again'], out['broken'])
        self.assertEqual(out['taken off'], {'invisibility': 0, 'ring': 0, 'fortify': 0, 'strength': 0, 'water': 1, 'facts': 0})
        put = out['put on']
        self.assertTrue(5 <= put['fortify'] <= 25 and put['strength'] == put['fortify'], put)
        self.assertEqual({k: put[k] for k in ('invisibility', 'ring', 'water', 'facts')},
                         {'invisibility': 1, 'ring': 1, 'water': 1, 'facts': 0})
        self.assertEqual(out['saved worn'], put)

    def test_taken_off_and_put_on_in_the_inventory_window(self):
        """1b. The game stands still while the inventory window is open: the slot emptied and filled again with no
        frame between is a putting on (aw_inventory.c slot_clear tells aw_cast.c). Fails on 67ff9f8c6 (line 345):
        no worn_slot_emptied, the fixture does not build."""
        out = dict(fields(line) for line in self.run_main(PAUSED_MAIN))
        self.assertEqual(out['broken'], {'invisibility': 0, 'ring': 0, 'facts': 1})
        self.assertEqual(out['loaded'], {'invisibility': 0, 'ring': 0, 'facts': 1})
        self.assertEqual(out['taken off, paused'], {'invisibility': 0, 'ring': 0, 'facts': 0})
        self.assertEqual(out['put on, a frame later'], {'invisibility': 1, 'ring': 1, 'facts': 0})
        self.assertEqual(out['the save made in the pause'], {'invisibility': 1, 'ring': 1, 'facts': 0})

    def test_two_sources_only_the_one_used_again(self):
        """1c. Fails on 67ff9f8c6 at 'spell loaded' (line 359): the load landed the ring's again (ring=1), so at
        'other again' both sources would be on."""
        out = dict(fields(line) for line in self.run_main(TWO_MAIN))
        for name in ('spell', 'potion'):
            self.assertEqual(out[name + ' both'], {'ring': 1, 'other': 1, 'total': 2}, name)
            self.assertEqual(out[name + ' broken'], {'ring': 0, 'other': 0, 'total': 0}, name)
            self.assertEqual(out[name + ' loaded'], {'ring': 0, 'other': 0, 'total': 0}, name)
            self.assertEqual(out[name + ' ring again'], {'ring': 1, 'other': 0, 'total': 1}, name)
            self.assertEqual(out[name + ' other again'], {'ring': 0, 'other': 1, 'total': 1}, name)

    def test_the_constant_effects_hold_through_a_load(self):
        """1d, the guard. Fails on 67ff9f8c6 (line 367) at 'loaded': each effect with a range of magnitudes was
        rolled again by the load (a Fortify Strength worn at one figure came back at another)."""
        out = self.run_main(guard_main())
        self.assertEqual(guard_failures(out), [])

    def test_the_guard_fails_without_the_loads_landing(self):
        """The guard itself: the load's landing of every slot taken out of worn_frame (the generation's compare), the
        save with an unreadable effects block must come back without the worn items' effects, and the guard says
        so."""
        cast = (SRC / 'aw_cast.c').read_text(encoding='latin-1')
        line = 'int all=AW_EffectsGeneration()!=worn_generation;'
        self.assertEqual(cast.count(line), 1)
        out = self.run_main(guard_main(), cast.replace(line, 'int all=0;'))
        failed = guard_failures(out)
        self.assertTrue(any(f.startswith('unreadable block: ') for f in failed), failed)

    def test_the_guard_lists_every_effect_the_brief_names(self):
        self.assertEqual(sorted(e for e, _, _, _ in GUARD),
                         [0, 2, 3, 8, 10, 40, 41, 42, 43, 75, 76, 77, 79, 83, 90, 91, 92, 93, 94, 95, 97])


class Source(unittest.TestCase):
    def test_the_inventory_tells_the_worn_items_a_slot_was_emptied(self):
        inventory = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_inventory.c').read_text(encoding='latin-1'), flags=re.S)
        clear = cut(inventory, 'static void slot_clear(aw_state_t *s,int slot){')
        self.assertLess(clear.index('memset(s->inventory.equipped[slot],0,64);'),
                        clear.index('if(id[0] && s==&aw_state && aw_inventory_slot_emptied)aw_inventory_slot_emptied(slot,id);'))
        self.assertIn('void (*aw_inventory_slot_emptied)(int slot,const char *id);', inventory)
        cast = (SRC / 'aw_cast.c').read_text(encoding='latin-1')
        self.assertIn('aw_inventory_slot_emptied=worn_slot_emptied;', cut(cast, 'void AW_CastFrame(void){'))
        self.assertIn('WEAK void (*aw_inventory_slot_emptied)(int slot,const char *id);',
                      (ROOT / 'tests' / 'aga_hook_stubs.c').read_text(encoding='utf-8'))

    def test_the_broken_state_is_saved_as_a_named_fact(self):
        cast = (SRC / 'aw_cast.c').read_text(encoding='latin-1')
        self.assertIn('#define WORN_OFF_FACT "amiwind:ceoff:"', cast)
        policy = cut(cast, 'static void break_invisibility(edict_t *actor,const char *cause){')
        self.assertLess(policy.index('if(you)worn_broken(AW_EFFECT_INVISIBILITY);'),
                        policy.index('if(AW_EffectsBreak(NULL,owner,AW_EFFECT_INVISIBILITY)<1)return;'))

    def test_the_release_list_carries_the_test(self):
        self.assertIn('"tests/test_worn_constant_effects.py"',
                      (ROOT / 'tools/release-files.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
