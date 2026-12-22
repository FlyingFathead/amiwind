/* SPDX-License-Identifier: GPL-2.0-or-later
 * Active spell effects on every actor record: aw_effects.h. */
#include <string.h>
#include "aw_effects.h"

#define FL_STAT 1        /* acts on a stat (AW_EffectKind >= 0) */
#define FL_PER_SECOND 2
#define FL_CONSTANT 4    /* a worn item's or an ability's: lasts until taken off (AW_EffectsRemoveSource) */
#define FL_STORE 8       /* an always-active spell's of the actor's list (OpenMW Flag_SpellStore): AW_EffectsRemoveStore */
#define FL_BASE 16       /* with FL_STORE: an ability's (OpenMW Flag_AffectsBaseValues): it moves base values */
#define FL_CASTER 32     /* an Absorb's: CASTER gains what the owner loses (MAGIC-ABSORB-CASTER-GAINS-NOTHING-72) */
#define FL_TRAP 64       /* a Soultrap another cast: CASTER kept, whose soul gem the owner's soul fills (ENCHANTING-61) */
#define SAVED_CONSTANT 1e7f   /* the seconds left a constant effect is saved with (its source says it is one) */
/* CARRY (MAGIC-DAMAGE-ATTRIBUTE-SHORT-74): a per-second entry on an attribute or a skill: the part of a point it has
 * built up and not yet acted (act_share); not saved (a load loses less than a point) */
typedef struct {uint32_t owner,caster;unsigned char used,effect,arg,flags;uint16_t source;float magnitude,left,carry;} effect_t;
static effect_t fx[AW_EFFECTS_MAX];
/* MAGIC-ACTIVE-EFFECTS-CAP-32-75: every pass ends at FX_END; no entry from there on is in use. Raised where an entry is
 * taken (free_slot, import_one), brought down to the last one in use by the count, which runs each frame. BOUNDED 0
 * (aw_fx_bound 0): it stays at the pool's size, every pass whole. */
static int fx_end,bounded=1;
static unsigned long refused;
static unsigned long generation=1;   /* moves with every reset and load: the worn items' effects are set again */
static int free_slot(uint32_t owner);
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (aw_effects.h): the sun's share on an owner; a Sun Damage's magnitude times it */
float (*aw_effects_sun)(uint32_t owner);
static float sun_share(uint32_t owner){
    float s=aw_effects_sun?aw_effects_sun(owner):0.0f;
    return s>0?(s<1?s:1.0f):0.0f;
}
static float landing(int effect,uint32_t owner,float m){return effect==AW_EFFECT_SUN_DAMAGE?m*sun_share(owner):m;}

void AW_EffectsReset(void){memset(fx,0,sizeof(fx));fx_end=bounded?0:AW_EFFECTS_MAX;generation++;}
void AW_EffectsBounded(int on);   /* declared here and by its caller, not in aw_effects.h (world stages key it) */
void AW_EffectsBounded(int on){
    on=on!=0;
    if(on!=bounded){bounded=on;fx_end=AW_EFFECTS_MAX;}   /* the next count brings it down when ON */
}
int AW_EffectsCount(void){
    int i,n=0;
    if(bounded)while(fx_end>0 && !fx[fx_end-1].used)fx_end--;
    for(i=0;i<fx_end;i++)n+=fx[i].used;
    return n;
}
int AW_EffectsCountOn(uint32_t owner){int i,n=0;for(i=0;i<fx_end;i++)n+=fx[i].used && fx[i].owner==owner;return n;}
unsigned long AW_EffectsRefused(void){return refused;}

/* the stat blocks of the effect numbers: drain 17-21, damage 22-26, restore 74-78, fortify 79-83, each attribute,
 * health, magicka, fatigue, skill (the original's order); the damage of the elements, poison and the sun hurt health;
 * Absorb Health/Magicka/Fatigue hurt the target's, Absorb Attribute/Skill drain it (OpenMW spelleffects.cpp
 * applyActorMagicEffect); the caster's half of an Absorb is caster_half below (MAGIC-ABSORB-CASTER-GAINS-NOTHING-72) */
int AW_EffectKind(int effect,int *group){
    static const int base[4]={17,22,74,79};int kind;
    for(kind=0;kind<4;kind++)if(effect>=base[kind] && effect<=base[kind]+4){*group=effect-base[kind];return kind;}
    switch(effect){
    case 14:case 15:case 16:case 27:case 135:*group=1;return AW_FX_DAMAGE;
    case 86:case 87:case 88:*group=effect-85;return AW_FX_DAMAGE;
    case 85:*group=0;return AW_FX_DRAIN;
    case 89:*group=4;return AW_FX_DRAIN;
    }
    *group=-1;return -1;
}
/* the effects that act while they last instead of once (OpenMW components/esm3/loadmgef.cpp: those without the
 * applied-once flag): the elements, Damage, Poison, the disintegrations, the cures, Restore, Absorb Health/Magicka/
 * Fatigue, Remove Curse, Sun Damage */
int AW_EffectPerSecond(int effect){
    return (effect>=14 && effect<=16) || (effect>=22 && effect<=27) || effect==37 || effect==38 ||
           (effect>=69 && effect<=78) || (effect>=86 && effect<=88) || effect==100 || effect==135;
}
/* the harmful effects (OpenMW components/esm3/loadmgef.cpp, the hardcoded harmful flag): Burden, the elements, Drain,
 * Damage, Poison, the Weaknesses, the disintegrations, Paralyze, Silence, Blind, Sound, Soultrap, Absorb, Turn Undead */
int AW_EffectHarmful(int effect){
    return effect==7 || (effect>=14 && effect<=38) || (effect>=45 && effect<=48) || effect==58 ||
           (effect>=85 && effect<=89) || effect==101;
}
/* the summoning effects (OpenMW 0.51 apps/openmw/mwmechanics/summoning.cpp isSummoningEffect): Summon Scamp 102 to
 * Summon Storm Atronach 116, Summon Centurion Sphere 134, and the expansions' 137 to 142 */
int AW_EffectSummon(int effect){return (effect>=102 && effect<=116) || effect==134 || (effect>=137 && effect<=142);}
/* EFFECT-FIXED-FLAGS-MISSING-73: the flags the original engine fixes for each effect, which the MGEF records do not
 * carry (they hold only Spellmaking, Enchanting and Negative; OpenMW components/esm3/loadmgef.cpp 204-207 masks a
 * record to those and adds its fixed list): of them only the bits the effect editors and the effect line read,
 * AW_EFFECT_FIXED_* (a skill, an attribute, no duration, no magnitude, the three ranges, applied once). By effect number. */
static const unsigned short fixed_flags[AW_EFFECT_COUNT]={
    0x11c8,0x11c0,0x11c8,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x1184,0x1184,0x01c0,0x01c0,   /*   0- 15 */
    0x01c0,0x11c2,0x11c0,0x11c0,0x11c0,0x11c1,0x01c2,0x01c0,0x01c0,0x01c0,0x01c1,0x01c0,0x11c0,0x11c0,0x11c0,0x11c0,   /*  16- 31 */
    0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x01c0,0x01c0,0x11c8,0x11c0,0x11c0,0x11c0,0x11c0,0x1180,0x11c8,0x11c8,0x11c0,   /*  32- 47 */
    0x11c0,0x1180,0x1180,0x1180,0x1180,0x1180,0x1180,0x1180,0x1180,0x11c4,0x1188,0x1040,0x104c,0x104c,0x104c,0x104c,   /*  48- 63 */
    0x1040,0x1040,0x1040,0x11c0,0x11c0,0x01cc,0x01cc,0x01cc,0x01cc,0x01cc,0x01c2,0x01c0,0x01c0,0x01c0,0x01c1,0x11c2,   /*  64- 79 */
    0x11c0,0x11c0,0x11c0,0x11c1,0x11c0,0x1182,0x0180,0x0180,0x0180,0x1181,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,0x11c0,   /*  80- 95 */
    0x11c0,0x11c0,0x11c0,0x11c0,0x01c0,0x1180,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048,   /*  96-111 */
    0x1048,0x1048,0x1048,0x1048,0x1048,0x11c0,0x1180,0x1180,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048,0x1188,0x1048,   /* 112-127 */
    0x1048,0x1048,0x1048,0x1048,0x1048,0x104c,0x1048,0x0040,0x11c8,0x1048,0x1048,0x1048,0x1048,0x1048,0x1048};       /* 128-142 */
unsigned AW_EffectFixedFlags(int effect){return effect>=0 && effect<AW_EFFECT_COUNT?fixed_flags[effect]:0u;}
/* Absorb Attribute 85, Health 86, Magicka 87, Fatigue 88, Skill 89 (OpenMW's MGEF indexes) */
int AW_EffectAbsorb(int effect){return effect>=85 && effect<=89;}
int AW_EffectStat(int group,int arg){
    switch(group){
    case 0:return arg>=0 && arg<8?AWA_ATTRIBUTE+arg:-1;
    case 1:case 2:case 3:return AWA_HEALTH+group-1;
    case 4:return arg>=0 && arg<27?AWA_SKILL+arg:-1;
    }
    return -1;
}

static int dynamic(int stat){return stat>=AWA_HEALTH && stat<=AWA_FATIGUE?stat-AWA_HEALTH:-1;}
static short *mod_of(aw_actor_t *a,int stat){
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8)return &a->attr_mod[stat-AWA_ATTRIBUTE];
    if(stat>=AWA_SKILL && stat<AWA_SKILL+27){
        /* creatures have no skills (OpenMW: a creature's skill effects change nothing); v061-stats' blocks may have
         * no skill part at all */
        if(a->kind==1)return NULL;
#ifdef AW_ACTOR_SKILL_PARTS
        if(!a->skill_mod)return NULL;
#endif
        return &a->skill_mod[stat-AWA_SKILL];
    }
    return NULL;
}
static short clamp_short(float v){return (short)(v>32767?32767:v<-32768?-32768:(v<0?v-0.5f:v+0.5f));}
/* the base of attribute or skill STAT on A, whose modifier mod_of gave */
static float base_value(const aw_actor_t *a,int stat){
    return stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8?(float)a->attr_base[stat-AWA_ATTRIBUTE]:(float)a->skill_base[stat-AWA_SKILL];
}
/* one step of an effect's action: SIGN +1 applies MAGNITUDE, -1 undoes it (Fortify and Drain at their end) */
static void act(aw_actor_t *a,int kind,int stat,float m,int sign){
    int d=dynamic(stat);short *mod=mod_of(a,stat);float has;
    if(d>=0){
        float *base=&a->dyn_base[d],*cur=&a->dyn_cur[d];
        switch(kind){
        case AW_FX_FORTIFY:*base+=sign*m;*cur+=sign*m;if(*cur<0 && sign<0 && d!=0)*cur=0;break;   /* spelleffects.cpp FortifyHealth.. */
        /* DrainHealth..: the current down; at the end back up by the magnitude, never past the maximum, and a current
         * already past it stays (OpenMW 0.53 spelleffects.cpp 1128-1133 adjustDynamicStat without
         * allowIncreaseAboveModified; stat.cpp setCurrent 69-80). Before, the end gave the whole magnitude back
         * whatever the stat had come back to meanwhile: a Drain Fatigue of 10 that ended after the fatigue was full
         * left it 10 over its maximum (SAVE-REFUSED-VALUE-RANGE-NIBANI-75) */
        case AW_FX_DRAIN:
            if(sign>0)*cur-=m;
            else{float v=*cur+m;if(v<=*base)*cur=v;else if(*cur<*base)*cur=*base;}
            break;
        case AW_FX_DAMAGE:*cur-=m;if(d!=0 && *cur<0)*cur=0;break;                     /* DamageHealth..: health may reach 0 */
        case AW_FX_RESTORE:if(*cur<*base){*cur+=m;if(*cur>*base)*cur=*base;}break;   /* RestoreHealth..: up to the base */
        }
        if(d==0 && *cur<0)*cur=0;
        return;
    }
    if(!mod)return;
    switch(kind){
    case AW_FX_FORTIFY:*mod=clamp_short(*mod+sign*m);break;      /* FortifyAttribute / FortifySkill: the modifier */
    case AW_FX_DRAIN:*mod=clamp_short(*mod-sign*m);break;        /* DrainAttribute / DrainSkill: back at the end */
    case AW_FX_DAMAGE:                                           /* DamageAttribute / DamageSkill: lasting until restored, */
        has=base_value(a,stat)+*mod;                             /* never more than the value has (OpenMW 0.53 */
        if(m>has)m=has>0?has:0;                                  /* spelleffects.cpp 87-96, 116-123: so a Restore */
        *mod=clamp_short(*mod-m);break;                          /* after it raises the value at once) */
    case AW_FX_RESTORE:if(*mod<0){*mod=clamp_short(*mod+m);if(*mod>0)*mod=0;}break;   /* RestoreAttribute: the damage back */
    }
}
/* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72 (aw_effects.h aw_effects_caster): the caster's half of an Absorb entry E whose STAT
 * (an AWA_*) the owner A loses by M (OpenMW 0.53 spelleffects.cpp applyActorMagicEffect 872-930, the removal 1193-1207):
 * Health, Magicka and Fatigue each second, the caster's current up by M (adjustDynamicStat: stat.cpp setCurrent 69-91,
 * never past the maximum unless it was past it already, then kept); Attribute and Skill once, the caster's modifier up
 * by M (fortifyAttribute, fortifySkill: a creature has no skills) and down by M at the end (SIGN -1), a dead caster's
 * too (the removal 1195-1198 takes it back from whatever caster it finds). 1 when the caster changed, 0 when it is not
 * there, -1 when it is dead and the step is a gain (its spells on others end: actors.cpp 1849 purgeSpellEffects). */
aw_actor_t *(*aw_effects_caster)(uint32_t caster,int *dead);
void (*aw_effects_caster_done)(aw_actor_t *c);
static unsigned long caster_gains,caster_ends;
static int caster_half(const aw_actor_t *a,const effect_t *e,int stat,float m,int sign){
    aw_actor_t *c;int dead=0,d=dynamic(stat);short *mod;
    if(!aw_effects_caster || !(m>0))return 0;
    if(d>=0 && sign<0)return 0;   /* a per-second half is never undone */
    c=aw_effects_caster(e->caster,&dead);
    if(dead && sign>0)return -1;
    if(!c || c==a)return 0;
    if(d>=0){
        float *cur=&c->dyn_cur[d],max=c->dyn_base[d],v=*cur+m;
        if(v<=max)*cur=v;else if(*cur<max)*cur=max;
    }else{
        if(!(mod=mod_of(c,stat)))return 0;
        *mod=clamp_short(*mod+sign*m);
    }
    if(sign>0)caster_gains++;
    if(aw_effects_caster_done)aw_effects_caster_done(c);
    return 1;
}
void AW_EffectsCasterCounts(unsigned long out[2]){out[0]=caster_gains;out[1]=caster_ends;}
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68: an ability's step (OpenMW 0.53 spelleffects.cpp Flag_AffectsBaseValues, rule
 * in aw_effects.h): Fortify Attribute / Skill on the base, Damage of a dynamic on base and current (modDynamicStat: the
 * base not under 0), Damage Skill on the base (not under 0); every other kind as a cast's (act) */
static short *base_of(aw_actor_t *a,int stat){
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8)return &a->attr_base[stat-AWA_ATTRIBUTE];
    if(stat>=AWA_SKILL && stat<AWA_SKILL+27 && mod_of(a,stat))return &a->skill_base[stat-AWA_SKILL];   /* no creature */
    return NULL;
}
static void act_base(aw_actor_t *a,int kind,int stat,float m,int sign){
    int d=dynamic(stat);short *base;
    if(d>=0 && kind==AW_FX_DAMAGE){
        a->dyn_base[d]-=sign*m;if(a->dyn_base[d]<0)a->dyn_base[d]=0;
        a->dyn_cur[d]-=sign*m;if(d==0 && a->dyn_cur[0]<0)a->dyn_cur[0]=0;
        return;
    }
    if(d<0 && (kind==AW_FX_FORTIFY || (kind==AW_FX_DAMAGE && stat>=AWA_SKILL)) && (base=base_of(a,stat))!=NULL){
        *base=clamp_short(*base+(kind==AW_FX_FORTIFY?sign*m:-sign*m));
        if(kind==AW_FX_DAMAGE && *base<0)*base=0;
        return;
    }
    act(a,kind,stat,m,sign);
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: told the health each step of a damage effect (a Damage Health, a Poison, an element's
 * damage, an Absorb Health, a Sun Damage) took from the player: EFFECT its number, HEALTH what it took (never a drain,
 * never an effect's end). The combat layer counts it as taken and says it (aw_combat.c effect_hurt); NULL in the
 * fixtures. Declared here and by its setter, not in aw_effects.h (world stages key it). */
void (*aw_effects_player_hurt)(int effect,float health);
/* one step of entry E on its owner A; -1 when it did not act because the caster of its Absorb is dead (the entry is
 * to end: a dead actor's spells on others end, OpenMW 0.53 actors.cpp 1849); an end (SIGN -1) always undoes A's part */
static int act_entry(aw_actor_t *a,const effect_t *e,float m,int sign){
    int group,kind=AW_EffectKind(e->effect,&group),stat=kind>=0?AW_EffectStat(group,e->arg):-1;float before;
    if(stat<0)return 0;
    /* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: the caster's half first, so a dead caster's Absorb takes nothing more */
    if((e->flags&FL_CASTER) && caster_half(a,e,stat,m,sign)<0 && sign>0)return -1;
    /* an ability's Sun Damage hurts the current health only (OpenMW 0.53 spelleffects.cpp 760-776 adjustDynamicStat:
     * not the Damage Health branch whose ability lowers the maximum, 697-722) */
    before=a->dyn_cur[0];
    if((e->flags&FL_BASE) && e->effect!=AW_EFFECT_SUN_DAMAGE)act_base(a,kind,stat,m,sign);else act(a,kind,stat,m,sign);
    if(aw_effects_player_hurt && kind==AW_FX_DAMAGE && sign>0 && a->reference==AW_ACTOR_PLAYER_REF && a->dyn_cur[0]<before)
        aw_effects_player_hurt(e->effect,before-a->dyn_cur[0]);
    return 0;
}
static int entry_stat(const effect_t *e){int group,kind=AW_EffectKind(e->effect,&group);return kind>=0?AW_EffectStat(group,e->arg):-1;}

int AW_EffectsHasOn(uint32_t owner,int number){
    int i;
    for(i=0;i<fx_end;i++)   /* the active spells' (OpenMW OpGetEffect), not a script's base modifier */
        if(fx[i].used && fx[i].owner==owner && fx[i].effect==number && fx[i].source!=AW_EFFECT_SOURCE_SCRIPT)return 1;
    return 0;
}
int AW_EffectsHas(int number){return AW_EffectsHasOn(AW_ACTOR_PLAYER_REF,number);}
int AW_EffectsEntries(uint32_t owner,int number){
    int i,n=0;
    for(i=0;i<fx_end;i++)
        if(fx[i].used && fx[i].owner==owner && fx[i].effect==number && fx[i].source!=AW_EFFECT_SOURCE_SCRIPT)n++;
    return n;
}
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg){
    int i;float m=0;
    for(i=0;i<fx_end;i++)
        if(fx[i].used && fx[i].owner==owner && fx[i].effect==effect && (arg==AW_EFFECT_NO_ARG || fx[i].arg==arg))m+=fx[i].magnitude;
    return m;
}
/* DBG-LEVITATE-73 (aw_move.c, dbg levitate's look a frame; declared there, not in aw_effects.h, which world stages
 * key): 1 = OWNER has an entry of EFFECT from SOURCE; no copy of the list */
int AW_EffectsHasFrom(uint32_t owner,int effect,int source);
int AW_EffectsHasFrom(uint32_t owner,int effect,int source){
    int i;
    for(i=0;i<fx_end;i++)
        if(fx[i].used && fx[i].owner==owner && fx[i].effect==effect && fx[i].source==(uint16_t)source)return 1;
    return 0;
}
/* ENCHANTING-61 (aw_effects.h) */
int AW_EffectsTrapCasters(uint32_t owner,uint32_t *out,int max){
    int i,n=0;
    for(i=0;i<fx_end && n<max;i++)
        if(fx[i].used && fx[i].owner==owner && fx[i].effect==AW_EFFECT_SOULTRAP && (fx[i].flags&FL_TRAP) &&
           fx[i].magnitude>0)out[n++]=fx[i].caster;
    return n;
}
/* NIGHT-EYE-DETECT-NO-EFFECT-71 (aw_effects.h): OpenMW 0.53 player.cpp 502-503 and renderingmanager.cpp 1328-1329 */
int AW_EffectsNightEyeLight(float magnitude){
    int m=(int)magnitude;                   /* static_cast<int> of the magnitude */
    if(m<=0)return 0;                       /* the factor adds only when above 0 */
    if(m>100)m=100;                         /* min(1, magnitude / 100) */
    return (m*AW_NIGHT_EYE_LIGHT_X10+500)/1000;   /* 0.7 of full light (255) times the factor, rounded */
}
int AW_EffectsOwners(uint32_t *out,int max){
    int i,j,n=0;
    for(i=0;i<fx_end;i++){
        if(!fx[i].used || fx[i].owner==AW_ACTOR_PLAYER_REF)continue;
        for(j=0;j<n && out[j]!=fx[i].owner;j++);
        if(j==n && n<max)out[n++]=fx[i].owner;
    }
    return n;
}
int AW_EffectsForget(uint32_t owner){
    int i,n=0;
    for(i=0;i<fx_end;i++)if(fx[i].used && fx[i].owner==owner){
        /* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: an Absorb Attribute or Skill on it ends, so its caster's gain is undone
         * (OpenMW 0.53 actors.cpp 1847 clears a dead actor's spells: spelleffects.cpp 1193-1207) */
        if((fx[i].flags&FL_CASTER) && !(fx[i].flags&FL_PER_SECOND))caster_half(NULL,&fx[i],entry_stat(&fx[i]),fx[i].magnitude,-1);
        fx[i].used=0;n++;
    }
    return n;
}
int AW_EffectsRemoveSource(aw_actor_t *a,int source){
    int i,n=0;
    if(!a)return 0;
    for(i=0;i<fx_end;i++){
        effect_t *e=&fx[i];
        if(!e->used || e->owner!=a->reference || e->source!=(uint16_t)source)continue;
        if(!(e->flags&FL_PER_SECOND) && (e->flags&FL_STAT))act_entry(a,e,e->magnitude,-1);   /* undone, as at its end */
        e->used=0;n++;
    }
    return n;
}
int AW_EffectsPurgeTemporary(aw_actor_t *a){
    int i,n=0;
    if(!a)return 0;
    for(i=0;i<fx_end;i++){
        effect_t *e=&fx[i];
        if(!e->used || e->owner!=a->reference || (e->flags&FL_CONSTANT))continue;   /* worn and script entries stay */
        if(!(e->flags&FL_PER_SECOND) && (e->flags&FL_STAT))act_entry(a,e,e->magnitude,-1);   /* undone, as at its end */
        e->used=0;n++;
    }
    return n;
}
/* MAGIC-DISPEL-NO-EFFECT-72 (aw_effects.h) */
int AW_EffectsDispel(aw_actor_t *a,float magnitude,int current,int (*roll)(void),int (*is_spell)(int source),
                     int *current_gone){
    uint16_t met[AW_EFFECTS_MAX+1];unsigned char gone[AW_EFFECTS_MAX+1];int i,j,k=0,n=0;
    if(current_gone)*current_gone=0;
    if(!a || !roll || !is_spell || !(magnitude>0))return 0;   /* roll0to99 < 0 never holds: nothing goes */
    for(i=0;i<fx_end;i++){
        effect_t *e=&fx[i];
        if(!e->used || e->owner!=a->reference || (e->flags&(FL_CONSTANT|FL_STORE)) || e->source>=AW_EFFECT_SOURCE_ITEM)continue;
        for(j=0;j<k && met[j]!=e->source;j++);
        if(j==k){   /* a spell met for the first time: its kind, then its one roll (the kind first, as the original) */
            met[k]=e->source;gone[k]=(unsigned char)(is_spell(e->source) && (float)roll()<magnitude);k++;
        }
        if(!gone[j])continue;
        if(!(e->flags&FL_PER_SECOND) && (e->flags&FL_STAT))act_entry(a,e,e->magnitude,-1);   /* undone, as at its end */
        e->used=0;n++;
    }
    if(current>=0 && current<AW_EFFECT_SOURCE_ITEM){   /* the Dispel's own spell: on the list too, the last one */
        for(j=0;j<k && met[j]!=(uint16_t)current;j++);
        if(j==k){met[k]=(uint16_t)current;gone[k]=(unsigned char)(is_spell(current) && (float)roll()<magnitude);k++;}
        if(current_gone)*current_gone=gone[j];
    }
    return n;
}
int AW_EffectsEnd(aw_actor_t *a,uint32_t owner,int number){
    int i,n=0;
    for(i=0;i<fx_end;i++){
        effect_t *e=&fx[i];
        if(!e->used || e->owner!=owner || e->effect!=number)continue;
        if(a && a->reference==owner && !(e->flags&FL_PER_SECOND) && (e->flags&FL_STAT))act_entry(a,e,e->magnitude,-1);
        e->used=0;n++;
    }
    return n;
}
/* INVISIBILITY-NEVER-BROKEN-75 (aw_effects.h): as AW_EffectsEnd, a script's base modifier kept */
int AW_EffectsBreak(aw_actor_t *a,uint32_t owner,int number){
    int i,n=0;
    for(i=0;i<fx_end;i++){
        effect_t *e=&fx[i];
        if(!e->used || e->owner!=owner || e->effect!=number || e->source==AW_EFFECT_SOURCE_SCRIPT)continue;
        if(a && a->reference==owner && !(e->flags&FL_PER_SECOND) && (e->flags&FL_STAT))act_entry(a,e,e->magnitude,-1);
        e->used=0;n++;
    }
    return n;
}
unsigned long AW_EffectsGeneration(void){return generation;}
static void info_of(const effect_t *e,aw_effect_info_t *out){
    out->owner=e->owner;out->effect=e->effect;out->arg=e->arg==AW_EFFECT_NO_ARG?-1:e->arg;
    out->source=e->source==AW_EFFECT_NO_SOURCE?-1:e->source;out->magnitude=e->magnitude;out->left=e->left;
    out->kind=(e->flags&FL_STORE)?2:(e->flags&FL_CONSTANT)?1:0;
}
int AW_EffectsList(uint32_t owner,aw_effect_info_t *out,int max){
    int k,n=0;
    for(k=0;k<fx_end && n<max;k++){
        if(!fx[k].used || fx[k].owner!=owner)continue;
        info_of(&fx[k],&out[n]);n++;
    }
    return n;
}
int AW_EffectsAt(int i,aw_effect_info_t *out){
    int k;
    for(k=0;k<fx_end;k++){
        if(!fx[k].used)continue;
        if(i--)continue;
        info_of(&fx[k],out);
        return 1;
    }
    return 0;
}
int AW_EffectsNext(int *at,aw_effect_info_t *out){
    while(*at<fx_end){
        const effect_t *e=&fx[(*at)++];
        if(e->used){info_of(e,out);return 1;}
    }
    return 0;
}
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68 (aw_effects.h): the always-active spells' effects */
int AW_EffectsStoreAct(aw_actor_t *a,int effect,int arg,float m,int ability,int sign){
    int group,kind,stat;
    if(!a || effect<0 || effect>=AW_EFFECT_COUNT || !(m>=0) || m>1e6f || AW_EffectPerSecond(effect))return 0;
    kind=AW_EffectKind(effect,&group);stat=kind>=0?AW_EffectStat(group,arg):-1;
    if(stat<0)return 0;
    sign=sign<0?-1:1;
    if(ability)act_base(a,kind,stat,m,sign);else act(a,kind,stat,m,sign);
    return 1;
}
int AW_EffectsLandStore(aw_actor_t *a,int effect,int arg,float m,int spell,int ability){
    int i,group,kind;effect_t *e;
    if(!a || effect<0 || effect>=AW_EFFECT_COUNT || !(m>=0) || m>1e6f || spell<0 || spell>=AW_EFFECT_SOURCE_ITEM ||
       !AW_EffectPerSecond(effect))return 0;
    kind=AW_EffectKind(effect,&group);
    if(kind<0 || AW_EffectStat(group,arg)<0)return 0;
    if((i=free_slot(a->reference))<0){refused++;return -1;}
    e=&fx[i];memset(e,0,sizeof(*e));
    e->used=1;e->owner=a->reference;e->effect=(unsigned char)effect;
    e->arg=(unsigned char)(arg>=0 && arg<255?arg:AW_EFFECT_NO_ARG);
    e->flags=(unsigned char)(FL_STAT|FL_PER_SECOND|FL_CONSTANT|FL_STORE|(ability?FL_BASE:0));
    e->source=(uint16_t)spell;e->magnitude=m;e->left=SAVED_CONSTANT;
    return 1;
}
int AW_EffectsStoreHas(uint32_t owner,int spell){
    int i;
    for(i=0;i<fx_end;i++)
        if(fx[i].used && (fx[i].flags&FL_STORE) && fx[i].owner==owner && fx[i].source==(uint16_t)spell)return 1;
    return 0;
}
int AW_EffectsRemoveStore(aw_actor_t *a,int spell){
    int i,n=0;
    if(!a)return 0;
    for(i=0;i<fx_end;i++)
        if(fx[i].used && (fx[i].flags&FL_STORE) && fx[i].owner==a->reference && (spell<0 || fx[i].source==(uint16_t)spell)){
            fx[i].used=0;n++;   /* each acts each second: nothing to undo */
        }
    return n;
}

static int free_slot(uint32_t owner){
    int i,player=AW_EffectsCountOn(AW_ACTOR_PLAYER_REF),others=AW_EffectsCount()-player;
    if(owner==AW_ACTOR_PLAYER_REF?player>=AW_EFFECTS_PLAYER:others>=AW_EFFECTS_MAX-AW_EFFECTS_PLAYER)return -1;
    for(i=0;i<AW_EFFECTS_MAX && fx[i].used;i++);
    if(i==AW_EFFECTS_MAX)return -1;
    if(i>=fx_end)fx_end=i+1;
    return i;
}
int AW_EffectsLand(aw_actor_t *a,int effect,int arg,float m,float seconds,int source){
    return AW_EffectsLandBy(a,effect,arg,m,seconds,source,AW_EFFECT_NO_CASTER);
}
int AW_EffectsLandBy(aw_actor_t *a,int effect,int arg,float m,float seconds,int source,uint32_t caster){
    int i,group,kind,per_second,linked,trap;effect_t *e;
    if(!a || effect<0 || effect>=AW_EFFECT_COUNT || !(m>=0) || m>1e6f)return 0;
    kind=AW_EffectKind(effect,&group);per_second=AW_EffectPerSecond(effect);
    /* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: an Absorb another cast keeps its caster (never a worn item's own) */
    linked=AW_EffectAbsorb(effect) && caster!=AW_EFFECT_NO_CASTER && caster!=a->reference && seconds!=AW_EFFECT_CONSTANT;
    /* ENCHANTING-61: a Soultrap another cast keeps its caster too (OpenMW 0.53 actors.cpp soulTrap 177-185: the soul goes
     * into the gem of the caster of an active Soultrap); it acts on no stat, so its caster gains nothing else */
    trap=effect==AW_EFFECT_SOULTRAP && caster!=AW_EFFECT_NO_CASTER && caster!=a->reference && seconds!=AW_EFFECT_CONSTANT;
    if(kind>=0 && AW_EffectStat(group,arg)<0)return 0;   /* an attribute or skill effect without its attribute or skill */
    if(seconds==AW_EFFECT_CONSTANT){                /* a worn item's: until its source is taken off */
        if(source<AW_EFFECT_SOURCE_CONSTANT || source>=AW_EFFECT_NO_SOURCE)return 0;
        if((i=free_slot(a->reference))<0){refused++;return 0;}
        e=&fx[i];memset(e,0,sizeof(*e));
        e->used=1;e->owner=a->reference;e->effect=(unsigned char)effect;
        e->arg=(unsigned char)(arg>=0 && arg<255?arg:AW_EFFECT_NO_ARG);
        e->flags=(unsigned char)((kind>=0?FL_STAT:0)|(per_second?FL_PER_SECOND:0)|FL_CONSTANT);
        e->source=(uint16_t)source;e->magnitude=m;e->left=SAVED_CONSTANT;
        if(!per_second)act_entry(a,e,m,1);
        return 1;
    }
    if(!(seconds>0)){                               /* once: a per-second effect acts its whole magnitude */
        if(per_second && kind>=0 && m>0){
            float l=landing(effect,a->reference,m);effect_t once;
            memset(&once,0,sizeof(once));
            once.owner=a->reference;once.effect=(unsigned char)effect;once.arg=(unsigned char)(arg>=0 && arg<255?arg:AW_EFFECT_NO_ARG);
            once.flags=(unsigned char)(FL_STAT|(linked?FL_CASTER:0));once.caster=caster;   /* an Absorb's caster gains it too */
            if(l>0)act_entry(a,&once,l,1);
        }
        return 1;
    }
    if((i=free_slot(a->reference))<0){refused++;return 0;}
    e=&fx[i];memset(e,0,sizeof(*e));
    e->used=1;e->owner=a->reference;e->effect=(unsigned char)effect;
    e->arg=(unsigned char)(arg>=0 && arg<255?arg:AW_EFFECT_NO_ARG);
    e->flags=(unsigned char)((kind>=0?FL_STAT:0)|(per_second?FL_PER_SECOND:0)|(linked?FL_CASTER:0)|(trap?FL_TRAP:0));
    e->caster=linked || trap?caster:AW_EFFECT_NO_CASTER;
    e->source=(uint16_t)(source>=0 && source<0xFFFF?source:AW_EFFECT_NO_SOURCE);
    e->magnitude=m;e->left=seconds>1e7f?1e7f:seconds;
    if(!per_second && act_entry(a,e,m,1)<0){e->used=0;caster_ends++;}   /* its caster is dead: it ends at once */
    return 1;
}
int AW_EffectsBaseModify(uint32_t owner,int effect,float delta){
    int i,group;effect_t *e=NULL;
    if(effect<0 || effect>=AW_EFFECT_COUNT || AW_EffectKind(effect,&group)>=0 || !(delta>-1e6f && delta<1e6f))return 0;
    for(i=0;i<fx_end && !e;i++)
        if(fx[i].used && fx[i].owner==owner && fx[i].effect==effect && fx[i].source==AW_EFFECT_SOURCE_SCRIPT)e=&fx[i];
    if(!e){
        if(delta==0)return 1;
        if((i=free_slot(owner))<0){refused++;return 0;}
        e=&fx[i];memset(e,0,sizeof(*e));
        e->used=1;e->owner=owner;e->effect=(unsigned char)effect;e->arg=AW_EFFECT_NO_ARG;
        e->flags=(unsigned char)((AW_EffectPerSecond(effect)?FL_PER_SECOND:0)|FL_CONSTANT);
        e->source=AW_EFFECT_SOURCE_SCRIPT;e->left=SAVED_CONSTANT;
    }
    e->magnitude+=delta;
    if(e->magnitude>-0.5f && e->magnitude<0.5f)e->used=0;   /* back to none: the entry goes */
    return 1;
}
int AW_EffectsAdd(aw_actor_t *a,int kind,int stat,float m,float seconds){
    static const int base[4]={17,22,74,79};int group,arg;
    if(kind<AW_FX_DRAIN || kind>AW_FX_FORTIFY || !(m>0))return 0;
    if(stat>=AWA_ATTRIBUTE && stat<AWA_SKILL){group=0;arg=stat-AWA_ATTRIBUTE;}
    else if(stat>=AWA_SKILL && stat<AWA_HEALTH){group=4;arg=stat-AWA_SKILL;}
    else if(stat>=AWA_HEALTH && stat<=AWA_FATIGUE){group=stat-AWA_HEALTH+1;arg=AW_EFFECT_NO_ARG;}
    else return 0;
    return AW_EffectsLand(a,base[kind]+group,arg,m,seconds,AW_EFFECT_NO_SOURCE);
}
/* MAGIC-DAMAGE-ATTRIBUTE-SHORT-74: one step's SHARE of per-second entry E on A (its magnitude x the step's seconds, OpenMW
 * 0.53 spelleffects.cpp 1359-1371). A health, magicka or fatigue (a fraction on the record) takes it whole. An attribute
 * or a skill is a whole number on the record (attr_mod, skill_mod): the share builds up on the entry (CARRY) and its whole
 * points act, the rest kept for the next step. Before, each step's share was rounded on its own and a step under half a
 * point was lost: a Damage Attribute of 10 at 30 frames a second is 0.33 a frame, so it took nothing, and a point only on
 * a frame of 0.05 s or longer (OpenMW keeps an attribute's damage as a fraction: stat.cpp AttributeValue::damage).
 * Damage Skill and Restore Attribute / Skill alike. -1 as act_entry. */
static int act_share(aw_actor_t *a,effect_t *e,float share){
    int stat=entry_stat(e);float whole;
    if(stat<0 || dynamic(stat)>=0)return act_entry(a,e,share,1);
    e->carry+=share;
    whole=(float)(int)e->carry;   /* the whole points built up (toward 0) */
    if(whole==0)return 0;
    e->carry-=whole;
    return act_entry(a,e,whole,1);
}
int AW_EffectsTick(aw_actor_t *a,float dt){
    int i,changed=0;
    if(!a || dt<=0)return 0;
    for(i=0;i<fx_end;i++){
        effect_t *e=&fx[i];float step,m;
        if(!e->used || e->owner!=a->reference)continue;
        /* a Sun Damage lands by the sun's share (ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70): nothing indoors or at night */
        m=landing(e->effect,a->reference,e->magnitude);
        if(e->flags&FL_CONSTANT){   /* never ends on the clock; a per-second one acts each second it is worn */
            if((e->flags&FL_PER_SECOND) && (e->flags&FL_STAT) && m>0){act_share(a,e,m*dt);changed=1;}
            continue;
        }
        step=dt<e->left?dt:e->left;
        /* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: an Absorb whose caster died ends (OpenMW 0.53 actors.cpp 1849
         * purgeSpellEffects): one that acts each second takes nothing more, an Attribute or Skill one is undone */
        if((e->flags&FL_CASTER) && !(e->flags&FL_PER_SECOND)){
            int dead=0;
            if(aw_effects_caster)aw_effects_caster(e->caster,&dead);
            if(dead){act_entry(a,e,e->magnitude,-1);e->used=0;caster_ends++;changed=1;continue;}
        }
        if(e->flags&FL_PER_SECOND){
            if((e->flags&FL_STAT) && m>0){
                changed=1;
                if(act_share(a,e,m*step)<0){e->used=0;caster_ends++;continue;}
            }
        }
        e->left-=dt;
        if(e->left<=0){
            if(!(e->flags&FL_PER_SECOND) && (e->flags&FL_STAT))act_entry(a,e,e->magnitude,-1);
            else if((e->flags&FL_STAT) && e->carry>=0.5f)act_entry(a,e,1,1);   /* the last part of a point, rounded */
            e->used=0;changed=1;
        }
    }
    return changed;
}

static unsigned char *put32(unsigned char *p,float f){
    unsigned long u;unsigned int v;memcpy(&v,&f,4);u=v;
    p[0]=(unsigned char)(u>>24);p[1]=(unsigned char)(u>>16);p[2]=(unsigned char)(u>>8);p[3]=(unsigned char)u;return p+4;}
static uint32_t get_u32(const unsigned char *p){
    return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static float get32(const unsigned char *p){
    unsigned int v=(unsigned int)get_u32(p);float f;
    memcpy(&f,&v,4);return f;}
int AW_EffectsExport(unsigned char *out,int capacity){
    int i,n=0,store=0,linked=0,size;unsigned char *p=out;
    for(i=0;i<fx_end;i++){
        if(!fx[i].used || fx[i].source==AW_EFFECT_SOURCE_DEBUG)continue;   /* DBG-LEVITATE-73: a debug entry is never saved */
        n++;
        if(fx[i].flags&FL_STORE)store=1;
        if(fx[i].flags&(FL_CASTER|FL_TRAP))linked=1;
    }
    /* version 4 only with an Absorb's or a Soultrap's caster (MAGIC-ABSORB-CASTER-GAINS-NOTHING-72, ENCHANTING-61),
     * version 3 only with an always-active spell's entry: else the bytes of version 2 */
    size=linked?21:store?17:16;
    if(6+size*n>capacity)return -1;
    memcpy(p,"AWEF",4);p[4]=(unsigned char)(linked?4:store?3:2);p[5]=(unsigned char)n;p+=6;
    for(i=0;i<fx_end;i++)if(fx[i].used && fx[i].source!=AW_EFFECT_SOURCE_DEBUG){
        uint32_t o=fx[i].owner;
        *p++=(unsigned char)(o>>24);*p++=(unsigned char)(o>>16);*p++=(unsigned char)(o>>8);*p++=(unsigned char)o;
        *p++=fx[i].effect;*p++=fx[i].arg;*p++=(unsigned char)(fx[i].source>>8);*p++=(unsigned char)fx[i].source;
        p=put32(p,fx[i].magnitude);p=put32(p,fx[i].left);
        if(store || linked)*p++=(unsigned char)(((fx[i].flags&FL_STORE)?((fx[i].flags&FL_BASE)?3:1):0)|
                                                ((fx[i].flags&(FL_CASTER|FL_TRAP))?4:0));
        if(linked){
            uint32_t c=(fx[i].flags&(FL_CASTER|FL_TRAP))?fx[i].caster:AW_EFFECT_NO_CASTER;
            *p++=(unsigned char)(c>>24);*p++=(unsigned char)(c>>16);*p++=(unsigned char)(c>>8);*p++=(unsigned char)c;
        }
    }
    return 6+size*n;
}
static int import_one(int i,uint32_t owner,int effect,int arg,int source,float m,float left){
    int group,kind;
    if(effect>=AW_EFFECT_COUNT || !((m>=0 || (source==AW_EFFECT_SOURCE_SCRIPT && m>-1e6f)) && m<1e6f) ||
       !(left>0 && left<=1e7f))return 0;
    kind=AW_EffectKind(effect,&group);
    if(source==AW_EFFECT_SOURCE_SCRIPT && kind>=0)return 0;
    if(kind>=0 && AW_EffectStat(group,arg)<0)return 0;
    if(i>=fx_end)fx_end=i+1;
    fx[i].used=1;fx[i].owner=owner;fx[i].effect=(unsigned char)effect;fx[i].arg=(unsigned char)arg;
    fx[i].source=(uint16_t)source;fx[i].magnitude=m;fx[i].left=left;
    fx[i].flags=(unsigned char)((kind>=0?FL_STAT:0)|(AW_EffectPerSecond(effect)?FL_PER_SECOND:0)|
                                (source>=AW_EFFECT_SOURCE_CONSTANT && source<AW_EFFECT_NO_SOURCE && left==SAVED_CONSTANT?FL_CONSTANT:0));
    return 1;
}
int AW_EffectsBlockBytes(const unsigned char *data,unsigned long available){
    unsigned long n;
    if(available<6 || memcmp(data,"AWEF",4) || data[4]<1 || data[4]>4)return -1;
    n=6+(data[4]==1?10UL:data[4]==2?16UL:data[4]==3?17UL:21UL)*data[5];
    return n>available?-1:(int)n;
}
int AW_EffectsImport(const unsigned char *data,int bytes){
    static const int base[4]={17,22,74,79};int i,n,size,mine=0;
    AW_EffectsReset();
    if(bytes<6 || memcmp(data,"AWEF",4) || data[4]<1 || data[4]>4)return 0;
    n=data[5];size=data[4]==1?10:data[4]==2?16:data[4]==3?17:21;
    if(n>AW_EFFECTS_MAX || bytes!=6+size*n)return 0;
    for(i=0;i<n;i++){
        const unsigned char *p=data+6+size*i;int ok;
        if(data[4]==1){   /* v0.0.57: u8 kind u8 stat f32 magnitude f32 left, the player's */
            int kind=p[0],stat=p[1],group,arg;
            if(kind>AW_FX_FORTIFY || stat>=AWA_LEVEL){AW_EffectsReset();return 0;}
            if(stat<AWA_SKILL){group=0;arg=stat;}else if(stat<AWA_HEALTH){group=4;arg=stat-AWA_SKILL;}
            else{group=stat-AWA_HEALTH+1;arg=AW_EFFECT_NO_ARG;}
            ok=import_one(i,AW_ACTOR_PLAYER_REF,base[kind]+group,arg,AW_EFFECT_NO_SOURCE,get32(p+2),get32(p+6));
            if(ok && !(fx[i].magnitude>0))ok=0;
        }else ok=import_one(i,get_u32(p),p[4],p[5],(p[6]<<8)|p[7],get32(p+8),get32(p+12));
        if(ok && data[4]>=3 && (p[16]&3)){   /* an always-active spell's entry: per second, never on the clock */
            if(p[16]>(data[4]==3?3:7) || !(fx[i].flags&FL_STAT) || !(fx[i].flags&FL_PER_SECOND) ||
               fx[i].source>=AW_EFFECT_SOURCE_ITEM || fx[i].left!=SAVED_CONSTANT || (p[16]&4))ok=0;
            else fx[i].flags=(unsigned char)(fx[i].flags|FL_CONSTANT|FL_STORE|((p[16]&2)?FL_BASE:0));
        }
        if(ok && data[4]==4 && (p[16]&4)){   /* an Absorb's or a Soultrap's caster: a cast's, never a constant one's */
            uint32_t c=get_u32(p+17);int absorb=AW_EffectAbsorb(fx[i].effect);
            if(p[16]>7 || !(absorb || fx[i].effect==AW_EFFECT_SOULTRAP) || (fx[i].flags&FL_CONSTANT) ||
               c==AW_EFFECT_NO_CASTER || c==fx[i].owner)ok=0;
            else{fx[i].flags=(unsigned char)(fx[i].flags|(absorb?FL_CASTER:FL_TRAP));fx[i].caster=c;}
        }
        if(ok && data[4]>=3 && p[16]>(data[4]==3?3:7))ok=0;   /* a kind byte this version does not know */
        /* MAGIC-ACTIVE-EFFECTS-CAP-32-75: each share by itself, as free_slot keeps them: a list of the player's effects
         * has room for his share and no more */
        if(ok && fx[i].owner==AW_ACTOR_PLAYER_REF)mine++;
        if(!ok || mine>AW_EFFECTS_PLAYER || i+1-mine>AW_EFFECTS_MAX-AW_EFFECTS_PLAYER){AW_EffectsReset();return 0;}
    }
    return 1;
}
