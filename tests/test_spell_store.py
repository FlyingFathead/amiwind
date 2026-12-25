# SPDX-License-Identifier: GPL-3.0-only
"""The always-active spells of an actor's list (MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68, v0.0.70; engine
aw_spellstore.c on aw_effects.c and aw_actorstate.c, docs/MAGIC_EFFECTS.md "Always-active spells"): an ability,
disease, blight or curse a script adds acts on the actor's stats while it is in the list, by OpenMW 0.53's rules
(activespells.cpp update, spelleffects.cpp Flag_AffectsBaseValues), and RemoveSpell or a cure takes it away again;
GetEffect and GetSpellEffects see them on any actor; the player's spell changes are kept in the saved game
(PLAYER-SPELLS-NOT-SAVED-70). A small synthetic master (no game data in the repo), the builder's actor table on it,
the engine's C natively on that file."""
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
SRC = ROOT / 'engine/aga/src'


def sub(tag, data):
    if isinstance(data, str):
        data = data.encode('cp1252') + b'\0'
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def record(tag, *subs, flags=0):
    payload = b''.join(subs)
    return tag.encode('ascii') + struct.pack('<III', len(payload), 0, flags) + payload


def enam(effect, attribute=-1, skill=-1, rng=0, duration=0, low=0, high=0):
    return sub('ENAM', struct.pack('<hbbiiiii', effect, skill, attribute, rng, 0, duration, low, high))


def spel(ident, kind, *effects):
    return record('SPEL', sub('NAME', ident), sub('FNAM', ident.title()), sub('SPDT', struct.pack('<3i', kind, 0, 0)),
                  *effects)


SPELLS = {
    # an ability (type 1): Fortify Strength 20 and Fortify Short Blade (skill 5) 30 on the base, Restore Health 5 a
    # second, a resistance (read from the list), and a Touch Drain that a list never applies (Self only)
    'store ability': (1, enam(79, attribute=0, low=20, high=20), enam(83, skill=5, low=30, high=30),
                      enam(75, low=5, high=5), enam(90, low=50, high=50), enam(17, attribute=3, rng=1, low=7, high=7)),
    # a disease (type 3): Drain Intelligence 10-30 (the middle, 20) and Drain Fatigue 5
    'store disease': (3, enam(17, attribute=1, low=10, high=30), enam(20, low=5, high=5)),
    # a blight (type 2): Drain Willpower 20-40 (30)
    'store blight': (2, enam(17, attribute=2, low=20, high=40)),
    # a curse (type 4): Fortify Luck 10, a modifier (not an ability)
    'store curse': (4, enam(79, attribute=7, low=10, high=10)),
    # a castable spell (type 0): AddSpell only teaches it
    'plain spell': (0, enam(79, attribute=0, low=50, high=50)),
    # an ability with Sun Damage only (a vampire's, 5 a second): an entry that lands by the sun's share
    # (ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70; without the host's sun, as here at first, nothing lands)
    'store sun': (1, enam(135, low=5, high=5)),
    # an ability of the actor's own base list (type 1): Fortify Speed 5, on the base from the spawn once the host's
    # hook is set (ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70), not applied before it
    'base ability': (1, enam(79, attribute=4, low=5, high=5)),
    # a disease of a base list (type 3): Drain Luck 10
    'base disease': (3, enam(17, attribute=7, low=10, high=10)),
    # Corprus as the game data has it (a blight): the Corprus effect, Drain Intelligence, Willpower, Personality and
    # Speed 1, Fortify Strength and Endurance 1
    'corprus': (2, enam(132, duration=1, low=1, high=1), enam(17, attribute=1, low=1, high=1),
                enam(17, attribute=2, low=1, high=1), enam(17, attribute=6, low=1, high=1),
                enam(17, attribute=4, low=1, high=1), enam(79, attribute=0, low=1, high=1),
                enam(79, attribute=5, low=1, high=1)),
    # OWN-LIST-REGEN-NOT-ACTING-70: an ability of an own list that regenerates (as the masters' "regenerate"): Restore
    # Health 3-5 (the middle, 4) and Restore Fatigue 2 a second, and a Touch Restore Magicka that a list never applies
    'base regen': (1, enam(75, low=3, high=5), enam(77, low=2, high=2), enam(76, rng=1, low=9, high=9)),
}


def master_bytes():
    out = [record('GMST', sub('NAME', 'fNPCbaseMagickaMult'), sub('FLTV', struct.pack('<f', 2.0)))]
    for i in range(27):
        out.append(record('SKIL', sub('INDX', struct.pack('<i', i)), sub('SKDT', struct.pack('<ii4f', i % 8, i % 3, 1, 1, 1, 1))))
    radt = struct.pack('<14i', 5, 10, 6, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    radt += b''.join(struct.pack('<2i', 40 + i, 30 + i) for i in range(8)) + struct.pack('<4fi', 1, 1, 1, 1, 0)
    out.append(record('RACE', sub('NAME', 'Test Race'), sub('RADT', radt)))
    cldt = struct.pack('<3i', 0, 5, 0) + b''.join(struct.pack('<2i', m, M) for m, M in ((8, 5), (9, 6), (10, 7), (11, 4), (12, 0)))
    out.append(record('CLAS', sub('NAME', 'Test Class'), sub('CLDT', cldt + struct.pack('<2i', 0, 0))))
    for ident, (kind, *effects) in SPELLS.items():
        out.append(spel(ident, kind, *effects))
    # level 5, attributes 50..57, skills 10..36, health 50, magicka 20, fatigue 100
    npdt = struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 50, 20, 100, 40, 1, 2, 0, 30)
    # the holder's base list gives every spell its actor-table row; the test actor's own list has only the base ability
    out.append(record('NPC_', sub('NAME', 'spell_holder'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)),
                      *[sub('NPCS', k.encode('ascii').ljust(32, b'\0')) for k in SPELLS]))
    out.append(record('NPC_', sub('NAME', 'store_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)),
                      sub('NPCS', b'base ability'.ljust(32, b'\0'))))
    # ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: a character whose own list holds an ability, a disease, Corprus and a castable
    # spell
    out.append(record('NPC_', sub('NAME', 'own_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)),
                      *[sub('NPCS', k.encode('ascii').ljust(32, b'\0'))
                        for k in ('base ability', 'base disease', 'corprus', 'plain spell')]))
    out.append(record('NPC_', sub('NAME', 'player'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0))))
    # OWN-LIST-REGEN-NOT-ACTING-70: a character whose own list regenerates
    out.append(record('NPC_', sub('NAME', 'regen_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)),
                      sub('NPCS', b'base regen'.ljust(32, b'\0'))))
    return b''.join(out)


def build():
    from mwscript.gamedata import GameData
    from mwscript.compiler import compile_program, bindings
    from mwscript import awms
    tmp = Path(tempfile.mkdtemp(prefix='aw-spellstore-'))
    try:
        (tmp / 'Morrowind.esm').write_bytes(master_bytes())
        data = GameData().load(tmp)
        prog, compiled = compile_program(data, handwritten=())
        raw, _sizes = awms.write(prog, compiled, bindings(prog, compiled))
        return prog, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_spellstore.h"
#include "aw_effects.h"
#include "aw_stats.h"
static unsigned char *file;static long size;
/* the host's sun and game clock (aw_mwhost.c sun_share_now, game_minutes): here set by the harness */
static float share;static long minutes;
static float test_sun(uint32_t owner){(void)owner;return share;}
static long test_clock(void){return minutes;}
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
#define P(...) printf(__VA_ARGS__)
static int ARG(char **v,int i){return atoi(v[i]);}
static void stats(const char *w,const aw_actor_t *a){
    P("%s str %.0f/%d int %.0f wil %.0f luck %.0f spd %.0f skill5 %.0f/%d health %.0f/%.0f fatigue %.0f/%.0f\n",w,
      AW_ActorStat(a,AWA_ATTRIBUTE),a->attr_base[0],AW_ActorStat(a,AWA_ATTRIBUTE+1),AW_ActorStat(a,AWA_ATTRIBUTE+2),
      AW_ActorStat(a,AWA_ATTRIBUTE+7),AW_ActorStat(a,AWA_ATTRIBUTE+4),AW_ActorStat(a,AWA_SKILL+5),a->skill_base[5],
      a->dyn_cur[0],a->dyn_base[0],a->dyn_cur[2],a->dyn_base[2]);
}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};aw_actor_t *a,*p;int row;
    int ability,disease,blight,curse,plain,sun,base,corprus,base_disease,regen;
    static unsigned char rec[65536],efb[4096],pl[4096];int nr,ne,np;unsigned long c[3];
    if(!f || argc<12)return 2;
    ability=ARG(argv,2);disease=ARG(argv,3);blight=ARG(argv,4);curse=ARG(argv,5);plain=ARG(argv,6);sun=ARG(argv,7);
    base=ARG(argv,8);corprus=ARG(argv,9);base_disease=ARG(argv,10);regen=ARG(argv,11);
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);if(fread(file,1,size,f)!=(size_t)size)return 2;fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    row=AW_ActorFind("store_npc");a=AW_ActorGet(100,row,1);
    stats("start",a);
    /* an ability: Fortify Strength 20 and Fortify Short Blade 30 on the base, the Touch drain left out */
    {int k=AW_SpellStoreAdd(a,ability);P("add ability %d applied %d entries %d\n",k,AW_ActorSpellApplied(a,ability),AW_EffectsCountOn(100));}
    stats("ability",a);
    /* Restore Health 5 a second, up to the base */
    AW_ActorModCurrent(a,AWA_HEALTH,-30);AW_EffectsTick(a,2.0f);P("regen %.0f\n",a->dyn_cur[0]);
    AW_EffectsTick(a,10.0f);P("regen full %.0f\n",a->dyn_cur[0]);
    /* a disease: Drain Intelligence 20 (the middle of 10-30), Drain Fatigue 5; added again: nothing more */
    AW_SpellStoreAdd(a,disease);AW_SpellStoreAdd(a,disease);stats("disease",a);
    /* a blight, a curse (a modifier), a castable spell (only learnt), the sun (no entry) */
    AW_SpellStoreAdd(a,blight);AW_SpellStoreAdd(a,curse);AW_SpellStoreAdd(a,plain);AW_SpellStoreAdd(a,sun);
    stats("all",a);
    P("plain applied %d has %d sun applied %d entries %d store %d %d\n",AW_ActorSpellApplied(a,plain),AW_ActorHasSpell(a,plain),
      AW_ActorSpellApplied(a,sun),AW_EffectsCountOn(100),AW_EffectsStoreHas(100,ability),AW_EffectsStoreHas(100,sun));
    P("active %d %d %d %d %d\n",AW_SpellStoreActive(a,ability),AW_SpellStoreActive(a,disease),AW_SpellStoreActive(a,plain),
      AW_SpellStoreActive(a,base),AW_SpellStoreActive(a,9999));
    P("getspelleffect-free %d\n",AW_EffectsHasOn(100,75));
    /* the save: the records (AWAR: the applied marks) and the effects (AWEF version 3: the regen entry), then a load */
    nr=AW_ActorStateExportRecords(rec,sizeof(rec));ne=AW_EffectsExport(efb,sizeof(efb));
    P("saved records %d effects version %d bytes %d\n",nr>0,efb[4],ne);
    AW_ActorStateImport(NULL,0);AW_EffectsReset();
    P("loaded %d %d\n",AW_ActorStateImportRecords(rec,nr),AW_EffectsImport(efb,ne));
    a=AW_ActorGet(100,row,0);
    P("after load applied %d %d store %d\n",AW_ActorSpellApplied(a,ability),AW_ActorSpellApplied(a,disease),AW_EffectsStoreHas(100,ability));
    stats("after load",a);
    /* a cure of the common diseases: the disease goes, its drains come back; the blight stays */
    {int k=AW_SpellStoreRemoveType(a,3);P("cured %d has %d %d\n",k,AW_ActorHasSpell(a,disease),AW_ActorHasSpell(a,blight));}
    stats("cured",a);
    /* RemoveSpell: the ability's base changes and its regen go; the curse's modifier goes; the sun's entry goes */
    AW_SpellStoreRemove(a,ability);AW_SpellStoreRemove(a,curse);AW_SpellStoreRemove(a,blight);AW_SpellStoreRemove(a,sun);
    P("removed entries %d store %d\n",AW_EffectsCountOn(100),AW_EffectsStoreHas(100,ability));
    stats("removed",a);
    /* the base list's ability: active, never applied, removed with nothing to undo */
    P("base active %d applied %d\n",AW_SpellStoreActive(a,base),AW_ActorSpellApplied(a,base));
    AW_SpellStoreRemove(a,base);P("base removed active %d\n",AW_SpellStoreActive(a,base));stats("base removed",a);
    /* without an always-active spell the effects block is version 2 again, as it always was */
    ne=AW_EffectsExport(efb,sizeof(efb));P("plain block version %d\n",efb[4]);
    /* the player's spell changes: kept in their own block and put back onto the emptied record */
    p=AW_ActorPlayer();AW_SpellStoreAdd(p,disease);AW_SpellStoreAdd(p,plain);
    np=AW_ActorPlayerSpellsExport(pl,sizeof(pl));
    P("player block %d bytes %d need %d small %d\n",pl[0]=='A' && !memcmp(pl,"AWPL",4),np,AW_ActorPlayerSpellsBytes(pl,(unsigned long)np),
      AW_ActorPlayerSpellsExport(pl+2048,8));
    AW_ActorStateImport(NULL,0);p=AW_ActorPlayer();P("player emptied %d\n",AW_ActorHasSpell(p,disease));
    {int k=AW_ActorPlayerSpellsImport(pl,np);   /* the calls one by one: C leaves the order of a call's arguments open */
     P("player import %d has %d %d applied %d\n",k,AW_ActorHasSpell(p,disease),AW_ActorHasSpell(p,plain),
       AW_ActorSpellApplied(p,disease));
     pl[11]=7;k=AW_ActorPlayerSpellsImport(pl,np);
     P("player bad %d cut %d\n",k,AW_ActorPlayerSpellsBytes(pl,(unsigned long)np-1));}
    AW_SpellStoreCounts(c);P("counts %lu %lu %lu\n",c[0],c[1],c[2]);

    /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (a): the sun's share (OpenMW 0.53 spelleffects.cpp 760-776, weather.cpp
     * 1030-1055): noon clear, noon overcast, 7:00 clear and overcast, 19:00, 21:00, 5:54, 8:00 with a thin glare */
    P("sunshare %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f\n",AW_SpellStoreSunShare(12,1,.5f),AW_SpellStoreSunShare(12,0,.5f),
      AW_SpellStoreSunShare(7,1,.5f),AW_SpellStoreSunShare(7,0,.5f),AW_SpellStoreSunShare(19,1,.5f),
      AW_SpellStoreSunShare(21,1,.5f),AW_SpellStoreSunShare(5.9f,1,.5f),AW_SpellStoreSunShare(8,.25f,.5f));
    /* a vampire's Sun Damage: 5 a second by the host's share, the current health only */
    aw_effects_sun=test_sun;
    {aw_actor_t *s=AW_ActorGet(105,row,1);
     AW_SpellStoreAdd(s,sun);
     share=1;AW_EffectsTick(s,2.0f);P("sun noon %.1f/%.0f\n",s->dyn_cur[0],s->dyn_base[0]);
     share=0;AW_EffectsTick(s,2.0f);P("sun night %.1f\n",s->dyn_cur[0]);
     share=.25f;AW_EffectsTick(s,2.0f);P("sun cloud %.1f\n",s->dyn_cur[0]);
     /* a cast Sun Damage with no duration lands by the share too */
     share=.5f;AW_EffectsLand(s,135,AW_EFFECT_NO_ARG,10,0,AW_EFFECT_NO_SOURCE);P("sun once %.1f\n",s->dyn_cur[0]);
     AW_SpellStoreRemove(s,sun);P("sun removed entries %d\n",AW_EffectsCountOn(105));}
    /* (b) Corprus: its first landing, a worsening a game day, a long wait caught up one a call, the save, a Cure
     * Blight leaves it, RemoveSpell takes every drain back and leaves what the worsenings fortified */
    aw_spellstore_clock=test_clock;minutes=1000;
    {aw_actor_t *k=AW_ActorGet(106,row,1);long next=0;int w;static unsigned char cb[256];
     AW_SpellStoreAdd(k,corprus);
     w=AW_SpellStoreCorprusOf(106,corprus,&next);P("corprus start %d %ld count %d\n",w,next,AW_SpellStoreCorprusCount());
     stats("corprus 0",k);
     minutes=2439;P("corprus early %d\n",AW_SpellStoreCorprusTick(k,minutes));
     minutes=2440;P("corprus due %d\n",AW_SpellStoreCorprusTick(k,minutes));
     stats("corprus 1",k);
     P("corprus again %d\n",AW_SpellStoreCorprusTick(k,minutes));
     minutes=6000;
     {int t1=AW_SpellStoreCorprusTick(k,minutes),t2,t3;t2=AW_SpellStoreCorprusTick(k,minutes);t3=AW_SpellStoreCorprusTick(k,minutes);
      w=AW_SpellStoreCorprusOf(106,corprus,&next);P("corprus catch-up %d %d %d worsenings %d next %ld\n",t1,t2,t3,w,next);}
     stats("corprus 3",k);
     {int nb=AW_SpellStoreCorprusExport(cb,sizeof(cb)),small=AW_SpellStoreCorprusExport(cb+128,8),ok;
      AW_SpellStoreReset();P("corprus saved %d bytes %d small %d reset %d\n",!memcmp(cb,"AWCO",4),nb,small,AW_SpellStoreCorprusCount());
      ok=AW_SpellStoreCorprusImport(cb,nb);w=AW_SpellStoreCorprusOf(106,corprus,&next);
      P("corprus loaded %d %d %ld cut %d\n",ok,w,next,AW_SpellStoreCorprusBytes(cb,(unsigned long)nb-1));}
     {int cured=AW_SpellStoreRemoveType(k,2);P("corprus blight cure %d has %d\n",cured,AW_ActorHasSpell(k,corprus));}
     AW_SpellStoreRemove(k,corprus);
     P("corprus removed has %d kept %d\n",AW_ActorHasSpell(k,corprus),AW_SpellStoreCorprusCount());
     stats("corprus gone",k);}
    /* (c) the game data's own list from the spawn: the host's hook (aw_mwhost.c binds it) */
    aw_actor_made=AW_SpellStoreSpawn;
    {int own=AW_ActorFind("own_npc");aw_actor_t *o=AW_ActorGet(107,own,1);unsigned long g[2];aw_stat_block_t blk;int i;
     P("own flag %d changed %d corprus %d\n",(o->flags&AWL_BASE_SPELLS)!=0,(o->flags&AWL_CHANGED)!=0,
       AW_SpellStoreCorprusOf(107,corprus,NULL));
     stats("own spawn",o);
     /* a cure of its own disease, a RemoveSpell of its own ability and an AddSpell of it back */
     {int cured=AW_SpellStoreRemoveType(o,3);P("own cure %d has %d\n",cured,AW_ActorHasSpell(o,base_disease));}
     stats("own cured",o);
     AW_SpellStoreRemove(o,base);stats("own removed",o);
     AW_SpellStoreAdd(o,base);stats("own back",o);
     /* made again (a respawn): from its base, the list acts again */
     AW_SpellStoreForget(107);AW_ActorForget(107);o=AW_ActorGet(107,own,1);stats("own again",o);
     /* a record made from its area's stat block: the block's own list */
     memset(&blk,0,sizeof(blk));blk.valid=1;blk.kind=AWS_KIND_STORED;blk.level=1;
     for(i=0;i<8;i++)blk.attributes[i]=40;
     for(i=0;i<27;i++)blk.skills[i]=10;
     blk.dynamic[0]=50;blk.dynamic[1]=20;blk.dynamic[2]=100;blk.nspells=2;blk.spells[0]=(uint16_t)base;blk.spells[1]=AWS_NO_SPELL;
     o=AW_ActorFromStats(108,row,&blk);stats("block spawn",o);
     P("player flag %d\n",(AW_ActorPlayer()->flags&AWL_BASE_SPELLS)!=0);
     AW_SpellStoreSpawnCounts(g);P("spawn counts %lu %lu\n",g[0],g[1]);}
    /* OWN-LIST-REGEN-NOT-ACTING-70: a record made from its base with a regenerating ability in its own list keeps its
     * rates by its reference, not in the effect pool; they restore its stats a second at a time up to the base */
    {int rr=AW_ActorFind("regen_npc");aw_actor_t *g=AW_ActorGet(120,rr,1);float rate[3]={0,0,0};unsigned long rc[3];
     int got=AW_SpellStoreRegenRate(120,rate),t;
     P("regen kept %d rates %.1f %.1f %.1f pool %d\n",got,rate[0],rate[1],rate[2],AW_EffectsCountOn(120));
     g->dyn_cur[0]-=30;g->dyn_cur[2]-=50;
     t=AW_SpellStoreRegenTick(g,2.0f);P("regen tick %d health %.0f fatigue %.0f\n",t,g->dyn_cur[0],g->dyn_cur[2]);
     t=AW_SpellStoreRegenTick(g,60.0f);P("regen upto %d health %.0f fatigue %.0f",t,g->dyn_cur[0],g->dyn_cur[2]);
     t=AW_SpellStoreRegenTick(g,1.0f);P(" again %d\n",t);
     /* RemoveSpell of it: no regeneration; AddSpell of it back: again */
     AW_SpellStoreRemove(g,regen);g->dyn_cur[0]-=10;got=AW_SpellStoreRegenRate(120,NULL);
     t=AW_SpellStoreRegenTick(g,2.0f);P("regen removed %d tick %d health %.0f\n",got,t,g->dyn_cur[0]);
     AW_SpellStoreAdd(g,regen);got=AW_SpellStoreRegenRate(120,NULL);
     t=AW_SpellStoreRegenTick(g,2.0f);P("regen back %d tick %d health %.0f\n",got,t,g->dyn_cur[0]);
     /* a save and a load: the table emptied, rebuilt from the loaded records' own lists */
     g->dyn_cur[0]-=20;AW_ActorMarkChanged(g);
     nr=AW_ActorStateExportRecords(rec,sizeof(rec));AW_SpellStoreReset();AW_ActorStateImport(NULL,0);
     {int k=AW_ActorStateImportRecords(rec,nr),b=AW_SpellStoreRegenRebuild();got=AW_SpellStoreRegenRate(120,NULL);
      P("regen load %d rebuilt %d kept %d\n",k,b,got);}
     g=AW_ActorGet(120,rr,0);t=AW_SpellStoreRegenTick(g,1.0f);P("regen after load tick %d health %.0f\n",t,g->dyn_cur[0]);
     /* dead: nothing; forgotten (a respawn): gone; another record without one: none */
     AW_ActorKill(g);t=AW_SpellStoreRegenTick(g,1.0f);P("regen dead tick %d\n",t);
     AW_SpellStoreForget(120);got=AW_SpellStoreRegenRate(120,NULL);P("regen forgotten %d count %d\n",got,AW_SpellStoreRegenCount());
     P("regen none %d\n",AW_SpellStoreRegenRate(107,NULL));
     AW_SpellStoreRegenCounts(rc);P("regen counts %lu %lu %lu\n",rc[0],rc[1],rc[2]);}
    /* SPELL-EFFECTS-57: Cure Corprus Disease (OpenMW 0.53 spelleffects.cpp 451-453, 1208-1228): after two worsenings
     * the cure undoes the drains three times and the fortifications once; the spell stays in the list, spent: no more
     * worsening, an AddSpell changes nothing, a save keeps it, a RemoveSpell undoes nothing more */
    {aw_actor_t *k=AW_ActorGet(130,row,1),*p2;int cured,ok;static unsigned char pb[4096];
     minutes=10000;AW_SpellStoreAdd(k,corprus);
     minutes+=1440;AW_SpellStoreCorprusTick(k,minutes);minutes+=1440;AW_SpellStoreCorprusTick(k,minutes);
     stats("cc 2",k);
     cured=AW_SpellStoreCureCorprus(k);
     P("cc cure %d has %d applied %d spent %d kept %d active %d\n",cured,AW_ActorHasSpell(k,corprus),
       AW_ActorSpellApplied(k,corprus),AW_ActorSpellSpent(k,corprus),AW_SpellStoreCorprusOf(130,corprus,NULL),
       AW_SpellStoreActive(k,corprus));
     stats("cc cured",k);
     cured=AW_SpellStoreCureCorprus(k);minutes+=3*1440;
     {int t=AW_SpellStoreCorprusTick(k,minutes);P("cc again %d tick %d\n",cured,t);}
     ok=AW_SpellStoreAdd(k,corprus);P("cc add %d spent %d\n",ok,AW_ActorSpellSpent(k,corprus));stats("cc added",k);
     nr=AW_ActorStateExportRecords(rec,sizeof(rec));AW_ActorStateImport(NULL,0);
     ok=AW_ActorStateImportRecords(rec,nr);k=AW_ActorGet(130,row,0);
     P("cc loaded %d spent %d has %d\n",ok,AW_ActorSpellSpent(k,corprus),AW_ActorHasSpell(k,corprus));stats("cc after load",k);
     ok=AW_SpellStoreRemove(k,corprus);P("cc removed %d has %d spent %d\n",ok,AW_ActorHasSpell(k,corprus),AW_ActorSpellSpent(k,corprus));
     stats("cc gone",k);
     /* the player's: kept in the AWPL block as spent */
     p2=AW_ActorPlayer();AW_SpellStoreAdd(p2,corprus);cured=AW_SpellStoreCureCorprus(p2);
     np=AW_ActorPlayerSpellsExport(pb,sizeof(pb));AW_ActorStateImport(NULL,0);p2=AW_ActorPlayer();
     ok=AW_ActorPlayerSpellsImport(pb,np);
     P("cc player %d import %d spent %d has %d applied %d\n",cured,ok,AW_ActorSpellSpent(p2,corprus),
       AW_ActorHasSpell(p2,corprus),AW_ActorSpellApplied(p2,corprus));
     /* a base list's Corprus, acting since the spawn: undone once, then spent with a change of its own */
     {int own=AW_ActorFind("own_npc");aw_actor_t *o=AW_ActorGet(131,own,1);
      stats("cc own spawn",o);cured=AW_SpellStoreCureCorprus(o);
      P("cc own cure %d has %d spent %d kept %d\n",cured,AW_ActorHasSpell(o,corprus),AW_ActorSpellSpent(o,corprus),
        AW_SpellStoreCorprusOf(131,corprus,NULL));
      stats("cc own cured",o);AW_SpellStoreRemove(o,corprus);P("cc own removed has %d\n",AW_ActorHasSpell(o,corprus));
      stats("cc own gone",o);}
     P("cc count %lu\n",AW_SpellStoreCorprusCured());}
    AW_ActorStateClose();free(file);return 0;
}
'''


class SourceTests(unittest.TestCase):
    """The script host routes AddSpell, RemoveSpell and the cures through the always-active spells, asks GetEffect of
    any actor with its list, and keeps the player's spells in the save (these read the engine's own source)."""

    @classmethod
    def setUpClass(cls):
        cls.host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')

    def body(self, start):
        i = self.host.index(start)
        return self.host[i:self.host.index('\n}\n', i)]

    def test_addspell_and_removespell_go_through_the_list(self):
        body = self.body('static int32_t host_spell(')
        self.assertIn('AW_SpellStoreAdd(a,spell)', body)
        self.assertIn('AW_SpellStoreRemove(a,spell)', body)
        self.assertIn('player_store(a)', body)

    def test_cures_undo_what_the_disease_did(self):
        self.assertNotRegex(self.host, r'AW_ActorRemoveSpellType\(')
        self.assertGreaterEqual(len(re.findall(r'AW_SpellStoreRemoveType\(', self.host)), 3)

    def test_geteffect_on_any_actor_with_its_list(self):
        i = self.host.index('case AWF_GETEFFECT:')
        body = self.host[i:self.host.index('return AW_MWVM_CALL_READ;}', i)]
        self.assertNotIn('target==AW_MWVM_PLAYER?AW_EffectsHas', body)
        self.assertIn('actor_of(instance,target,&e)', body)
        self.assertIn('passive_of(a,owner,numbers[0].i)', body)

    def test_getspelleffects_sees_the_list(self):
        i = self.host.index('case AWF_GETSPELLEFFECTS:')
        self.assertIn('AW_SpellStoreActive(a,numbers[0].i)', self.host[i:self.host.index('return AW_MWVM_CALL_READ;}', i)])

    def test_player_spells_saved_and_loaded(self):
        self.assertIn('AW_ActorPlayerSpellsExport(', self.body('static int actors_export('))
        body = self.body('static void actors_import(')
        self.assertIn('"AWPL"', body)
        self.assertLess(body.index('AW_ActorStateImport(data,actors)'), body.index('AW_ActorPlayerSpellsImport('))

    def test_a_dead_or_respawned_actors_effects_go(self):
        # OpenMW 0.53 actors.cpp 1847 clears a dead actor's active spells: a corpse's regeneration never ticks, and its
        # entries leave the pool; a respawn starts from the game data, its effects gone; an NPC's added per-second
        # effects tick while its edict is loaded (the edict is kept at the AddSpell)
        tick = self.body('static void npc_effects_tick(')
        self.assertIn('if(a->flags&AWL_DEAD){AW_EffectsForget(owners[i]);continue;}', tick)
        self.assertLess(tick.index('AWL_DEAD){AW_EffectsForget'), tick.index('npc_effects_step(e,a,owners[i],dt);'))
        self.assertIn('if(!AW_EffectsTick(a,dt))return 0;', self.body('static int npc_effects_step('))
        self.assertIn('aw_actors_forget=actor_forget;', self.host)
        self.assertIn('AW_EffectsForget(reference);return AW_ActorForget(reference);', self.host)
        self.assertIn('fx_edict_keep(a->reference,e)', self.body('static int32_t host_spell('))

    def test_engine_builds_the_module(self):
        self.assertIn('aw_spellstore.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))

    # ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: the host's part of the sun, Corprus and the game data's own lists
    def test_host_binds_the_spawn_the_clock_and_the_sun(self):
        init = self.body('void AW_MwscriptInit(void){')
        self.assertIn('aw_actor_made=AW_SpellStoreSpawn;aw_spellstore_clock=game_minutes;aw_effects_sun=sun_share_now;', init)
        sun = self.body('static float sun_share_now(uint32_t owner){')
        # outdoors only (the map draws the sky), by the hour, the weather's Glare View and the game's setting
        self.assertIn('if(!R_SkyExterior() || !AW_ClockEnsure())return 0;', sun)
        self.assertIn('AW_LevelupGameValue("fMagicSunBlockedMult",&sun_blocked)', sun)
        self.assertIn('AW_SpellStoreSunShare((float)ms/3600000.0f,AW_WeatherSunVisibility(),sun_blocked)', sun)
        weather = (SRC / 'aw_weather.c').read_text(encoding='utf-8')
        vis = weather[weather.index('float AW_WeatherSunVisibility(void)'):]
        vis = vis[:vis.index('\n}\n')]
        self.assertIn('glare=table.look[cur].glare/100.0f;', vis)
        self.assertIn('t=(float)state.progress;', vis)

    def test_host_worsens_corprus_and_keeps_it(self):
        tick = self.body('static void corprus_tick(void){')
        self.assertIn('AW_SpellStoreCorprusTick(a,now)', tick)
        self.assertIn('AW_LevelupGameText("sMagicCorprusWorsens",line,sizeof(line))', tick)
        self.assertIn('AW_MsgBoxShow(line,NULL,0);', tick)
        self.assertIn('(a->flags&AWL_DEAD))continue;', tick)
        self.assertIn('if(AW_SpellStoreCorprusCount())corprus_tick();', self.host)
        self.assertIn('AW_SpellStoreCorprusExport(', self.body('static int actors_export('))
        body = self.body('static void actors_import(')
        self.assertIn('AW_SpellStoreReset();', body)
        self.assertIn('"AWCO"', body)
        self.assertLess(body.index('AW_ActorStateImport(data,actors)'), body.index('AW_SpellStoreCorprusImport('))
        self.assertIn('AW_SpellStoreForget(reference);AW_EffectsForget(reference);return AW_ActorForget(reference);', self.host)
        # New Game starts with none, as a fresh boot (the reset check's digest counts them)
        self.assertIn('AW_SpellStoreCorprusCount()', self.body('unsigned long AW_MwscriptDigest(void){'))

    def test_records_call_the_spawn_hook_and_save_the_mark(self):
        state = (SRC / 'aw_actorstate.c').read_text(encoding='utf-8')
        made = state[state.index('static void from_base('):]
        made = made[:made.index('\n}\n')]
        self.assertIn('aw_actor_made(a,s->spells,', made)
        self.assertIn('if(aw_actor_made && reference!=AW_ACTOR_PLAYER_REF)aw_actor_made(a,NULL,-1);', made)
        # the saved flags keep the mark (v0.0.72: and the died-armed flag after it, CORPSE-WEAPON-GONE-AFTER-FIGHT-69)
        self.assertIn('AWL_COMBAT|AWL_BASE_SPELLS|AWL_DIED_ARMED));', state)
        # an ability's Sun Damage hurts the current health only
        self.assertIn('if((e->flags&FL_BASE) && e->effect!=AW_EFFECT_SUN_DAMAGE)act_base(',
                      (SRC / 'aw_effects.c').read_text(encoding='utf-8'))


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prog, raw = build()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-spellstore-'))
        (cls.tmp / 'a.awm').write_bytes(raw)
        (cls.tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(SRC),
                                str(cls.tmp / 'h.c'), str(SRC / 'aw_spellstore.c'), str(SRC / 'aw_effects.c'),
                                str(SRC / 'aw_actorstate.c'), '-o', str(cls.tmp / 'h')], capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        t = prog.actors
        rows = [str(t.spell_index[k]) for k in ('store ability', 'store disease', 'store blight', 'store curse',
                                                'plain spell', 'store sun', 'base ability', 'corprus', 'base disease',
                                                'base regen')]
        r = subprocess.run([str(cls.tmp / 'h'), str(cls.tmp / 'a.awm'), *rows], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = {}
        for line in r.stdout.splitlines():
            for key in ('start', 'add ability', 'ability', 'regen full', 'regen', 'disease', 'all', 'plain applied',
                        'active', 'getspelleffect-free', 'saved records', 'loaded', 'after load applied', 'after load',
                        'cured', 'removed entries', 'removed', 'base active', 'base removed active', 'base removed',
                        'plain block version', 'player block', 'player emptied', 'player import', 'player bad',
                        'counts', 'sunshare', 'sun noon', 'sun night', 'sun cloud', 'sun once', 'sun removed entries',
                        'corprus start', 'corprus 0', 'corprus early', 'corprus due', 'corprus 1', 'corprus again',
                        'corprus catch-up', 'corprus 3', 'corprus saved', 'corprus loaded', 'corprus blight cure',
                        'corprus removed', 'corprus gone', 'own flag', 'own spawn', 'own cure', 'own cured',
                        'own removed', 'own back', 'own again', 'block spawn', 'player flag', 'spawn counts',
                        'regen kept', 'regen tick', 'regen upto', 'regen removed', 'regen back', 'regen load',
                        'regen after load tick', 'regen dead tick', 'regen forgotten', 'regen none', 'regen counts',
                        'cc 2', 'cc cure', 'cc cured', 'cc again', 'cc add', 'cc added', 'cc loaded', 'cc after load',
                        'cc removed', 'cc gone', 'cc player', 'cc own spawn', 'cc own cure', 'cc own cured',
                        'cc own removed', 'cc own gone', 'cc count'):
                if line.startswith(key + ' ') and key not in cls.out:
                    cls.out[key] = line[len(key) + 1:]
                    break

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    START = 'str 50/50 int 51 wil 52 luck 57 spd 54 skill5 15/15 health 50/50 fatigue 100/100'

    def test_ability_moves_the_base(self):
        # OpenMW Flag_AffectsBaseValues: Fortify Strength and Fortify Short Blade raise the base; the Touch Drain of
        # Agility is not a Self effect and stays out; one entry, the Restore Health that acts each second
        self.assertEqual(self.out['start'], self.START)
        self.assertEqual(self.out['add ability'], '1 applied 1 entries 1')
        self.assertEqual(self.out['ability'], 'str 70/70 int 51 wil 52 luck 57 spd 54 skill5 45/45 health 50/50 fatigue 100/100')

    def test_ability_regeneration_each_second(self):
        self.assertEqual(self.out['regen'], '30')        # 50 - 30 + 2 s x 5
        self.assertEqual(self.out['regen full'], '50')   # up to the base

    def test_disease_drains_once(self):
        # Drain Intelligence 20 (the middle of 10-30) and Drain Fatigue 5, applied once although added twice
        self.assertEqual(self.out['disease'], 'str 70/70 int 31 wil 52 luck 57 spd 54 skill5 45/45 health 50/50 fatigue 95/100')

    def test_blight_curse_spell_and_sun(self):
        # the blight drains Willpower 30, the curse fortifies Luck 10 as a modifier, the castable spell only joins the
        # list, the sun-only ability makes its per-second entry (ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70; before, none)
        self.assertEqual(self.out['all'], 'str 70/70 int 31 wil 22 luck 67 spd 54 skill5 45/45 health 50/50 fatigue 95/100')
        self.assertEqual(self.out['plain applied'], '0 has 1 sun applied 1 entries 2 store 1 1')

    def test_getspelleffects_reads_the_list(self):
        # every always-active spell of the list counts, the base list's too; a castable spell and a row none has do not
        self.assertEqual(self.out['active'], '1 1 0 1 0')
        self.assertEqual(self.out['getspelleffect-free'], '1')

    def test_saved_and_loaded(self):
        # the regeneration's entry and the sun's: 6 + 2 x 17 bytes
        self.assertEqual(self.out['saved records'], '1 effects version 3 bytes 40')
        self.assertEqual(self.out['loaded'], '1 1')
        self.assertEqual(self.out['after load applied'], '1 1 store 1')
        self.assertEqual(self.out['after load'], 'str 70/70 int 31 wil 22 luck 67 spd 54 skill5 45/45 health 50/50 fatigue 95/100')

    def test_cure_and_remove_undo(self):
        self.assertEqual(self.out['cured'].split('\n')[0], '1 has 0 1')
        self.assertEqual(self.out['removed entries'], '0 store 0')
        self.assertEqual(self.out['removed'], self.START)

    def test_base_list_ability_unchanged(self):
        self.assertEqual(self.out['base active'], '1 applied 0')
        self.assertEqual(self.out['base removed active'], '0')
        self.assertEqual(self.out['base removed'], self.START)

    def test_effects_block_stays_version_2_without_the_list(self):
        self.assertEqual(self.out['plain block version'], '2')

    def test_player_spells_kept_in_the_save(self):
        # PLAYER-SPELLS-NOT-SAVED-70: 8 + 2 x 4 bytes; too small a buffer is -1; an emptied pool forgets them; the block
        # puts them back with the applied mark; a bad change or a cut block adds nothing
        self.assertEqual(self.out['player block'], '1 bytes 16 need 16 small -1')
        self.assertEqual(self.out['player emptied'], '0')
        self.assertEqual(self.out['player import'], '1 has 1 1 applied 1')
        self.assertEqual(self.out['player bad'], '0 cut -1')

    def test_counts(self):
        # applied: ability, disease, blight, curse, sun, player's disease; undone: disease, ability, curse, blight, sun
        self.assertEqual(self.out['counts'], '6 5 0')

    # ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: what the first slice left
    def test_sun_share_by_the_hour_and_the_weather(self):
        # OpenMW 0.53 spelleffects.cpp 766-770 with weather.cpp getSunPercentage (Sunrise 6 + 2 h, Sunset 18 + 2 h):
        # full at noon in a clear sky, the blocked share (fMagicSunBlockedMult 0.5) under clouds, half the sun at 7:00
        # and 19:00, none at night or before 6:00
        self.assertEqual(self.out['sunshare'], '1.00 0.50 0.50 0.25 0.50 0.00 0.00 0.50')

    def test_vampire_sun_damage_hurts_by_the_share(self):
        # 5 a second for 2 seconds at noon, nothing at night, a quarter under clouds; the current health only (the
        # ability's Sun Damage is not the Damage Health whose ability lowers the maximum); a cast one too; it goes with
        # the spell
        self.assertEqual(self.out['sun noon'], '40.0/50')
        self.assertEqual(self.out['sun night'], '40.0')
        self.assertEqual(self.out['sun cloud'], '37.5')
        self.assertEqual(self.out['sun once'], '32.5')
        self.assertEqual(self.out['sun removed entries'], '0')

    def test_corprus_worsens_a_game_day_at_a_time(self):
        # the first landing: Drain Intelligence, Willpower, Personality, Speed 1 and Fortify Strength, Endurance 1, no
        # worsening, the next due 24 game hours later; then one a call while one is due (a long wait caught up)
        self.assertEqual(self.out['corprus start'], '0 2440 count 1')
        self.assertEqual(self.out['corprus 0'], 'str 51/50 int 50 wil 51 luck 57 spd 53 skill5 15/15 health 50/50 fatigue 100/100')
        self.assertEqual(self.out['corprus early'], '0')
        self.assertEqual(self.out['corprus due'], '1')
        self.assertEqual(self.out['corprus 1'], 'str 52/50 int 49 wil 50 luck 57 spd 52 skill5 15/15 health 50/50 fatigue 100/100')
        self.assertEqual(self.out['corprus again'], '0')
        self.assertEqual(self.out['corprus catch-up'], '1 1 0 worsenings 3 next 6760')
        self.assertEqual(self.out['corprus 3'], 'str 54/50 int 47 wil 48 luck 57 spd 50 skill5 15/15 health 50/50 fatigue 100/100')

    def test_corprus_saved_cure_and_removal(self):
        # the AWCO block (8 + 12 bytes), a cut one refused; a Cure Blight leaves Corprus (OpenMW spells.cpp 175); the
        # removal takes every drain back (spelleffects.cpp 1208-1228) and leaves the worsenings' Fortify Strength
        self.assertEqual(self.out['corprus saved'], '1 bytes 20 small -1 reset 0')
        self.assertEqual(self.out['corprus loaded'], '1 3 6760 cut -1')
        self.assertEqual(self.out['corprus blight cure'], '0 has 1')
        self.assertEqual(self.out['corprus removed'], 'has 0 kept 0')
        self.assertEqual(self.out['corprus gone'], 'str 53/50 int 51 wil 52 luck 57 spd 54 skill5 15/15 health 50/50 fatigue 100/100')

    def test_own_list_acts_from_the_spawn(self):
        # the record's own ability (Fortify Speed 5 on the base), disease (Drain Luck 10) and Corprus act at its spawn;
        # the record is marked, not changed (made the same again from its base); its Corprus is kept from the spawn
        self.assertEqual(self.out['own flag'], '1 changed 0 corprus 0')
        self.assertEqual(self.out['own spawn'], 'str 51/50 int 50 wil 51 luck 47 spd 58 skill5 15/15 health 50/50 fatigue 100/100')
        # a cure of its own disease, a RemoveSpell of its own ability, an AddSpell of it back
        self.assertEqual(self.out['own cure'], '1 has 0')
        self.assertEqual(self.out['own cured'], 'str 51/50 int 50 wil 51 luck 57 spd 58 skill5 15/15 health 50/50 fatigue 100/100')
        self.assertEqual(self.out['own removed'], 'str 51/50 int 50 wil 51 luck 57 spd 53 skill5 15/15 health 50/50 fatigue 100/100')
        self.assertEqual(self.out['own back'], 'str 51/50 int 50 wil 51 luck 57 spd 58 skill5 15/15 health 50/50 fatigue 100/100')
        # made again from its base (a respawn): the list acts again, the cure forgotten with the record
        self.assertEqual(self.out['own again'], self.out['own spawn'])

    def test_own_list_from_the_area_block_and_not_the_player(self):
        # a record made from its area's stat block takes the block's list (a row no spell has is skipped); the
        # player's record is left to its sheet; three records made, seven spells acting
        self.assertEqual(self.out['block spawn'], 'str 40/40 int 40 wil 40 luck 40 spd 45 skill5 10/10 health 50/50 fatigue 100/100')
        self.assertEqual(self.out['player flag'], '0')
        self.assertEqual(self.out['spawn counts'], '3 7')

    # OWN-LIST-REGEN-NOT-ACTING-70 (OpenMW 0.53 activespells.cpp 296-308, spelleffects.cpp 1359-1371 and 751-759)
    def test_own_list_regeneration_kept_by_reference(self):
        # Restore Health 3-5 (its middle, 4) and Restore Fatigue 2 a second; the Touch Restore Magicka is no Self effect;
        # the rates are kept by the reference, no entry of the effect pool is taken
        self.assertEqual(self.out['regen kept'], '1 rates 4.0 0.0 2.0 pool 0')

    def test_own_list_regeneration_acts_each_second_up_to_the_base(self):
        self.assertEqual(self.out['regen tick'], '1 health 28 fatigue 54')        # 20 + 2 s x 4, 50 + 2 s x 2
        self.assertEqual(self.out['regen upto'], '1 health 50 fatigue 100 again 0')

    def test_own_list_regeneration_follows_removespell_and_addspell(self):
        self.assertEqual(self.out['regen removed'], '0 tick 0 health 40')
        self.assertEqual(self.out['regen back'], '1 tick 1 health 48')

    def test_own_list_regeneration_after_a_load_death_and_respawn(self):
        # a load empties the table and rebuilds it from the loaded records' own lists; a dead actor does not regenerate;
        # a forgotten record (a respawn) leaves the table; a record without one has none
        self.assertEqual(self.out['regen load'], '1 rebuilt 1 kept 1')
        self.assertEqual(self.out['regen after load tick'], '1 health 32')
        self.assertEqual(self.out['regen dead tick'], '0')
        self.assertEqual(self.out['regen forgotten'], '0 count 0')
        self.assertEqual(self.out['regen none'], '0')
        self.assertEqual(self.out['regen counts'], '0 0 1')

    # SPELL-EFFECTS-57: Cure Corprus Disease, by OpenMW 0.53 (spelleffects.cpp 451-453 purgeEffect of the Corprus
    # effect, 1208-1228 its removal; activespells.cpp 651-662, 612-628: the spell's active entry kept with no effects)
    def test_cure_corprus_undoes_its_effects_and_keeps_the_spell(self):
        # two worsenings: Strength 50 + 1 + 2, Intelligence 51 - 3, Willpower 52 - 3, Speed 59 (its own list's Fortify
        # Speed 5 from its spawn, the hook being set) - 3
        self.assertEqual(self.out['cc 2'], 'str 53/50 int 48 wil 49 luck 57 spd 56 skill5 15/15 health 50/50 '
                                           'fatigue 100/100')
        # the drains come back three times (once and once per worsening), the fortifications once: the worsenings'
        # Strength stays; the spell stays in the list, spent, its worsening no longer kept; GetSpellEffects still 1
        self.assertEqual(self.out['cc cure'], '1 has 1 applied 0 spent 1 kept -1 active 1')
        self.assertEqual(self.out['cc cured'], 'str 52/50 int 51 wil 52 luck 57 spd 59 skill5 15/15 health 50/50 '
                                               'fatigue 100/100')
        # cured again: nothing; three game days on: no worsening; an AddSpell of it: nothing changes
        self.assertEqual(self.out['cc again'], '0 tick 0')
        self.assertEqual(self.out['cc add'], '1 spent 1')
        self.assertEqual(self.out['cc added'], self.out['cc cured'])

    def test_cured_corprus_saved_and_removed(self):
        # the record's block keeps the spent spell (a change value of its own, 3); a RemoveSpell after it takes the
        # spell out and undoes nothing more; the player's own block keeps it the same
        self.assertEqual(self.out['cc loaded'], '1 spent 1 has 1')
        self.assertEqual(self.out['cc after load'], self.out['cc cured'])
        self.assertEqual(self.out['cc removed'], '1 has 0 spent 0')
        self.assertEqual(self.out['cc gone'], self.out['cc cured'])
        self.assertEqual(self.out['cc player'], '1 import 1 spent 1 has 1 applied 0')

    def test_cure_corprus_of_a_base_list(self):
        # a character whose own list holds Corprus from its spawn: undone once (no worsening yet), spent with a change
        # of its own, still in the list; a RemoveSpell then undoes nothing more
        self.assertEqual(self.out['cc own spawn'], self.out['own spawn'])
        self.assertEqual(self.out['cc own cure'], '1 has 1 spent 1 kept -1')
        self.assertEqual(self.out['cc own cured'], 'str 50/50 int 51 wil 52 luck 47 spd 59 skill5 15/15 health 50/50 '
                                                   'fatigue 100/100')
        self.assertEqual(self.out['cc own removed'], 'has 0')
        self.assertEqual(self.out['cc own gone'], self.out['cc own cured'])
        self.assertEqual(self.out['cc count'], '3')

    def test_landing_cures_corprus(self):
        # the landing carries the effect out at once, before any resistance, with its hit as it lands (OpenMW
        # applyMagicEffect 1351-1358), and ends a cast Corprus effect too
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        land = host[host.index('int AW_MwscriptLandFrom('):]
        land = land[:land.index('\n}\n')]
        i = land.index('if(e[i].effect==AW_EFFECT_CURE_CORPRUS){')
        branch = land[i:land.index('continue;', i)]
        self.assertIn('AW_SpellStoreCureCorprus(a)', branch)
        self.assertIn('AW_EffectsEnd(a,a->reference,AW_EFFECT_CORPRUS)', branch)
        self.assertIn('k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);', branch)
        self.assertLess(i, land.index('AW_CastResistEffects('))
        self.assertIn('#define AW_EFFECT_CURE_CORPRUS 71', (SRC / 'aw_spellstore.h').read_text(encoding='utf-8'))
        self.assertIn('AW_SpellStoreCorprusCured()', host[host.index('void AW_MwscriptResistReport(void){'):])

    def test_host_ticks_the_regenerations_and_rebuilds_them_at_a_load(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('if(AW_SpellStoreRegenCount())regen_tick(dt);', host)
        tick = host[host.index('static void regen_tick(float dt){'):]
        tick = tick[:tick.index('\n}\n')]
        self.assertIn('if(fight==2)continue;', tick)
        self.assertIn('AW_CombatSlotRestore(e,rate[0]*seconds,rate[2]*seconds,rate[1]*seconds,a->dyn_base[1])', tick)
        self.assertIn('AW_SpellStoreRegenTick(a,seconds)', tick)
        body = host[host.index('static void actors_import('):]
        body = body[:body.index('\n}\n')]
        self.assertLess(body.index('AW_ActorStateImport(data,actors)'), body.index('AW_SpellStoreRegenRebuild();'))
        self.assertIn('AW_SpellStoreRegenCount()', host[host.index('unsigned long AW_MwscriptDigest(void){'):])
        combat = (SRC / 'aw_combat.c').read_text(encoding='utf-8')
        self.assertIn('int AW_CombatSlotRestore(edict_t *e,float health,float fatigue,float magicka,float magicka_max) {',
                      combat)


class StartSpellsGuard(unittest.TestCase):
    """PLAYER-START-SPELLS-NOT-KNOWN-61 (SPELL-EFFECTS-57), a guard on what is in source since v0.0.61: the player made
    at character creation knows what the original gives (OpenMW 0.53 mwmechanics/mechanicsmanagerimp.cpp buildPlayer
    and autocalcspell.cpp autoCalcPlayerSpells): the race's powers and abilities, the birthsign's spells, and the
    class's and the skills' starting spells; a change of race, birthsign or class takes the old ones away, and a loaded
    game or a New Game applies them again. One difference is kept on purpose: OpenMW empties the whole list first, here
    only the default player record's own abilities (1) and powers (5) go, so a spell a saved game or a script added
    stays (PLAYER-SPELLS-NOT-SAVED-70). It passes on the base; it fails when one of those parts goes."""

    def setUp(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        body = host[host.index('static void creation_spells(aw_actor_t *a){'):]
        self.spells = body[:body.index('\n}\n')]
        self.host = host

    def test_race_birthsign_class_and_skills(self):
        s = self.spells
        race = s.index('n+=AW_StatRaceSpells(t,tb,AW_StatIdHash(aw_races[aw_character.race].id),want+n,AWS_SPELLS-n);')
        birth = s.index('n+=AW_StatBirthSpells(t,tb,AW_StatIdHash(aw_births[aw_character.birth].id),want+n,AWS_SPELLS-n);')
        start = s.index('int k=start_spells(want,nrace,want+n,')
        self.assertLess(race, birth)
        self.assertLess(birth, start)
        self.assertIn('nrace=n;', s[race:birth])   # the race's own spells count apart for the starting spells' rule
        self.assertIn('for(i=0;i<n;i++)if(!AW_ActorHasSpell(a,want[i]))AW_ActorAddSpell(a,want[i]);', s)
        # the class and the skills: the original's rule in the pure part (aw_cast_rules.c, its harness in
        # test_mwscript.py)
        self.assertIn('AW_CastStartSpells(', c_part(self.host, 'static int start_spells('))

    def test_a_change_takes_the_old_ones_away_and_a_load_applies_again(self):
        s = self.spells
        self.assertIn('if(applied_epoch!=AW_ActorStateEpoch()){applied_race=applied_birth=applied_class=-2;applied_n=0;}', s)
        self.assertIn('}else for(i=0;i<applied_n;i++){for(j=0;j<n && want[j]!=applied[i];j++);'
                      'if(j==n)AW_ActorRemoveSpell(a,applied[i]);}', s)
        # the first time: only the default record's own abilities and powers that are not wanted, never a spell the
        # record's changes hold
        self.assertIn('for(c=0;c<a->nspells;c++)if(a->spells[c].spell==held[i] && a->spells[c].change>0)added=1;', s)
        self.assertIn('(type==1 || type==5)', s)
        # it runs whenever the player's record is read
        self.assertIn('creation_spells(a);', c_part(self.host, 'static aw_actor_t *player_record(void){'))

    def test_the_starting_spells_are_chosen_from_the_base_skills(self):
        """v0.0.76: buildPlayer passes the skills' base (npcStats.getSkills()); the sheet's rebuild adds an active effect's
        share on top (aw_character.c AW_CharacterRebuild, skill_mod), so the copy goes without it first. Fails on the
        base, where a load during a Fortify Skill chose the set from the fortified skill."""
        start = c_part(self.host, 'static int start_spells(')
        zero = start.index('memset(c.skill_mod,0,sizeof(c.skill_mod));')
        self.assertLess(zero, start.index('!AW_CharacterRebuild(&c)'))
        self.assertIn('for(i=0;i<27;i++)skills[i]=c.skills[i];', start)
        # and the rule reads the effects' fixed flags (aw_cast_rules.c start_flags; the native harness in test_mwscript)
        rules = (SRC / 'aw_cast_rules.c').read_text(encoding='utf-8')
        self.assertIn('(s->m[i].flags&~(unsigned)START_FIXED)|AW_EffectFixedFlags(e)', rules)
        self.assertEqual(rules.count('unsigned f=start_flags(s,i);'), 2)


def c_part(text, head):
    """The function of TEXT that starts with HEAD, to its closing brace at the start of a line."""
    body = text[text.index(head):]
    return body[:body.index('\n}\n')]


if __name__ == '__main__':
    unittest.main()
