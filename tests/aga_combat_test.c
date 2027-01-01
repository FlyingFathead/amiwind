/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_combat.c with a synthetic server: the data files (settings, the
 * bucketed actor sheets), engaging an NPC, the chase with the companion's
 * navigation, the NPC's swing at its hit key, the player's punch at its hit
 * key (watched from the attack button), the enemy health bar's time and
 * fade, battle music on and off, death of either side with its result,
 * a resident hit by the player starting a fight, the player's fatigue
 * return outside fights, the scene change and the cost counters. */
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_combat.h"
#include "aw_character.h"
#include <assert.h>
#include <unistd.h>
#include <sys/stat.h>

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;keydest_t key_dest;
int host_framecount;double host_frametime=.02;char *pr_strings;dprograms_t *progs;double realtime;
unsigned long aw_sv_move_calls;aw_character_t aw_character;
/* the hooks live beside their callers (aw_ui.c, aw_scene.c) */
int (*aw_combat_enemy_bar)(float *,float *);void (*aw_combat_scene)(void);int (*aw_combat_input_locked)(void);
int (*aw_combat_buttons)(int);int (*aw_combat_guard_marker)(void);   /* cl_input.c, aw_ui.c */
void (*aw_defaults_migrate)(int level);                                /* aw_fog.c: the saved configuration's defaults level */
/* the loadout the hands were given last (aw_inventory.c), "" his own */
static char hands_loadout[32];
void AW_InventoryLoadout(const char *name);void AW_CombatWorldLoadout(void);
void AW_InventoryLoadout(const char *name){strcpy(hands_loadout,name?name:"");}
static int arena_visit;                                                 /* aw_arena.c: an Arena visit goes on */
int AW_ArenaActive(void){return arena_visit;}
/* CORPSE-SINKS-INTO-GROUND-70: the body's rest hook and record (aw_combat.c, not in aw_combat.h); the test's hook answers
 * REST_ANSWER with the origin REST_LIFT over where the actor fell, and keeps what it was asked */
extern int (*aw_combat_body_rest)(edict_t *e,const float base[3],int first,float out[3]);
int AW_CombatBodyRestRecord(edict_t *e,float base[3],int *first,int *kind,int *on);
static int rest_asks,rest_answer=1,rest_first=-1;static float rest_lift;static vec3_t rest_seen;
/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1: how far the body is laid along the ground at each ask (the
 * engine's lay reads it from the hook): the first and the last of a death */
float AW_CombatBodyTilt(edict_t *e);
static float tilt_first=-2,tilt_last=-2;
static int test_body_rest(edict_t *e,const float base[3],int first,float out[3]){
    float t=AW_CombatBodyTilt(e);
    if(tilt_first<-1)tilt_first=t;
    tilt_last=t;
    rest_asks++;rest_first=first;VectorCopy(base,rest_seen);
    if(rest_answer<0)return -1;
    VectorCopy(base,out);out[2]+=rest_lift;return rest_answer;
}
/* ACTOR-KNOCKOUT-DRAWN-AWAY-71: the knock rest's hook and record (aw_combat.c, not in aw_combat.h). The test's hook
 * answers the origin KNOCK_LIFT over where the actor was knocked (the ground under its drawn root) and the place it
 * stands up KNOCK_TRAVEL from there (the humanoid knockout's end, 18.2 map units); it says nothing new (-2) while the
 * drawn frame is the one it last walked, unless forced, and keeps what it was asked */
extern int (*aw_combat_knock_rest)(edict_t *e,const float base[3],int first,int force,int *frame_seen,float seen[2],
                                   float out[3],float stand[3]);
int AW_CombatKnockRestRecord(edict_t *e,float base[3],float stand[3],int *kind,int *on);
static int knock_asks,knock_walks,knock_forced,knock_first_seen=-1;static vec3_t knock_base_seen;
static const float knock_lift=3.5f,knock_travel[2]={-9.78f,15.38f};
static int test_knock_rest(edict_t *e,const float base[3],int first,int force,int *frame_seen,float seen[2],
                           float out[3],float stand[3]){
    int key=(int)e->v.frame;
    (void)seen;knock_asks++;knock_first_seen=first;VectorCopy(base,knock_base_seen);
    if(!force && key==*frame_seen)return -2;
    *frame_seen=key;knock_walks++;if(force)knock_forced++;
    VectorCopy(base,out);out[2]+=knock_lift;
    VectorCopy(base,stand);stand[0]+=knock_travel[0];stand[1]+=knock_travel[1];
    return 1;
}
/* aw_items.c (carried weapon/shield entities; its own fixture aga_items_test.c): counted here. */
#include "aw_items.h"
static int items_shown,items_hidden;
/* NPC-NO-SPELLCASTING-65: the fighters' spells (aw_cast.c, aw_magic.c, aw_animkit.c, aw_mwhost.c): no actor record
 * here, so no fighter knows a spell and every fight below stays with weapons and fists (the rules are linked:
 * aw_cast_rules.c, aw_effects.c; their own test is aga_spell_ai_test.c) */
#include "aw_cast.h"
#include "aw_effects.h"   /* FIGHTALL-ALLY-IN-LINE-STALL-74: a spell's damage on the player, taken */
/* NPC-NO-SPELLCASTING-65, the cheaper version: with spell_actor set the fighter has a record that knows two spells;
 * every actor table read of its spells is counted (spell_reads), so the test proves the think reads none after the
 * fight's start */
static int spell_actor,cast_paid;static unsigned long spell_reads;static aw_actor_t spell_record;
/* ACTOR-RANGED-COMBAT-MISSING-66: with ranged_actor set the fighter's record carries ARROWS rounds of AITM row 40 (an
 * arrow, chop 2-6); every round taken off it is counted (removed); the shaft's drawn points are counted; a shot that
 * crosses the player's front (shot_player) hits the player's edict */
static int ranged_actor,arrows,removed,shaft_points;static edict_t *shot_player;
/* ACTOR-SHOTS-ONLY-AT-PLAYER-69: a shot that crosses SHOT_BODY's front (from the +x side) hits that actor's edict; a
 * round a struck actor keeps is counted (kept_rounds: AW_ActorAddItem of the round, on the record this fixture gives) */
static edict_t *shot_body;static int kept_rounds;
int AW_ActorAddItem(aw_actor_t *a,int item,int count){(void)a;assert(item==40 && count==1);kept_rounds++;return 1;}
/* SHOT-STRAY-ACTOR-NO-DAMAGE-70: the actor records' side of a stray shot (aw_mwhost.c fight_sheet, actor_world_hurt): the
 * resident's live sheet ("mevil molor" at BYSTANDER_HEALTH; none once dead) and its health loss on the record, counted;
 * GetAttacked (aw_mwhost.c attacked_hook) counted */
static int bystander_sheets,bystander_hurts,bystander_deaths,attacked;static float bystander_health,bystander_loss;
static int test_bystander_sheet(struct edict_s *e,aw_fighter_t *out){
    (void)e;bystander_sheets++;
    if(bystander_health<1 || !AW_CombatActorLoad("mevil molor",out))return 0;
    out->health=bystander_health;out->health_max=500;return 1;}
static int test_bystander_hurt(struct edict_s *e,float loss){
    (void)e;assert(loss>0 && bystander_health>=1);bystander_hurts++;bystander_loss+=loss;bystander_health-=loss;
    if(bystander_health<1){bystander_deaths++;return 1;}
    return 0;}
static void test_attacked(struct edict_s *e){(void)e;attacked++;}
/* CREATURE-SHIELD-NEVER-BLOCKS-69: the item catalogue's armour class (aw_mwhost.c armour_class_of): the iron shield is
 * heavy here; every ask counted */
static int armour_asks;
static int test_armour_class(const char *id){armour_asks++;return !strcmp(id,"iron_shield")?2:-1;}
/* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the item catalogue's silver and magical flags of an actor's weapon (aw_mwhost.c
 * weapon_flags_of): the silver longsword (61) and the silver arrow (63) are silver, 60 to 66 known, every ask counted;
 * and PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: the player's round (aw_inventory.c inv_round_normal) silver while
 * ROUND_SILVER is set, his bow (inv_weapon_normal) magical while BOW_MAGIC is set. The hooks are aw_combat.c's (weak:
 * this file also builds on the engine before them and fails there by its checks). */
extern int (*aw_combat_weapon_flags)(int item) __attribute__((weak));
extern int (*aw_combat_player_round_normal)(void) __attribute__((weak));
static int weapon_flag_asks,round_silver,bow_magic;
static int test_weapon_flags(int item){
    weapon_flag_asks++;return item==61 || item==63?AW_WEAPON_SILVER:item>=60 && item<=66?0:-1;}
static int test_round_normal(void){return !round_silver;}
static int test_bow_normal(void){return !bow_magic;}
#include "aw_glut.h"   /* AW_SE_* */
/* aw_combat.c's hooks, declared there, not in aw_combat.h (a build stage keys it) */
extern int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
extern int (*aw_combat_player_spend_round)(void);
extern int (*aw_combat_sound_event)(int event,struct edict_s *e,int arg,char *what);
/* PLAYER-RANGED-SHOT-MISSING-70: the player's bow (the inventory's hooks: the right hand ranged, PLAYER_ROUNDS iron
 * arrows of chop 2-6 in the ammunition slot, each spent counted), its sheet (a bow, a sure Marksman) and the sound
 * moments heard (aw_glut.c AW_SoundEvent's events) */
static int player_rounds,rounds_spent,bow_draws,bow_shoots;
/* PLAYER-SHOT-ROUND-NOT-KEPT-70: the round enchanted or not (round_enchanted), its id ("iron arrow") with every ask
 * counted, and every round a struck actor keeps (aw_mwhost.c keep_round): counted, its actor and id checked */
static int round_enchanted,round_id_asks,rounds_kept;static edict_t *round_keeper;
static int test_player_ranged(void){return 1;}
static int test_player_round(unsigned char chop[2],int *enchanted,int *count){
    if(player_rounds<1)return 0;
    chop[0]=2;chop[1]=6;*enchanted=round_enchanted;*count=player_rounds;return 1;}
static int test_player_round_id(char *id,int capacity){
    round_id_asks++;assert(capacity>=11 && player_rounds>0);strcpy(id,"iron arrow");return 1;}
static int test_keep_round(struct edict_s *e,const char *id){
    assert(e==round_keeper && !strcmp(id,"iron arrow"));rounds_kept++;return 1;}
/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70: the animation kit's share of the swing at which a shot of the weapon leaves
 * (aw_animkit.c shot_release): 0.2 for the bow here */
static float test_shot_release(int weapon){return weapon==10?.2f:-1;}
static int test_player_spend(void){assert(player_rounds>0);player_rounds--;rounds_spent++;return 1;}
/* ENCHANTING-61: a round's Cast When Strikes at its shot's hit (aw_cast.c shot_enchant): every call counted with what it
 * names, the struck one's fight state and health at the call kept; with charm_kill set its effects kill the struck one
 * (a harmful spell's death, AW_CombatSpellHit, as aw_mwhost.c AW_MwscriptLandFrom gives it) */
static int charms,charm_state,charm_kill,charm_item;static float charm_health;static edict_t *charm_shooter,*charm_victim;
static char charm_id[40];
static void test_shot_enchant(struct edict_s *shooter,struct edict_s *victim,const char *id,int item){
    charms++;charm_shooter=shooter;charm_victim=victim;charm_item=item;
    strncpy(charm_id,id?id:"",sizeof(charm_id)-1);charm_id[sizeof(charm_id)-1]=0;
    charm_state=AW_CombatSlotState(victim,&charm_health);
    if(charm_kill)(void)AW_CombatSpellHit(victim,0,1);
}
/* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: a round's Cast When Strikes where it stopped on no actor (aw_cast.c
 * shot_enchant_at): every call counted with what it names and the point */
static int walls,wall_item;static float wall_at[3];static edict_t *wall_shooter;static char wall_id[40];
static void test_shot_enchant_at(struct edict_s *shooter,const float at[3],const char *id,int item){
    walls++;wall_shooter=shooter;wall_item=item;wall_at[0]=at[0];wall_at[1]=at[1];wall_at[2]=at[2];
    strncpy(wall_id,id?id:"",sizeof(wall_id)-1);wall_id[sizeof(wall_id)-1]=0;
}
static int test_sound_event(int event,edict_t *e,int arg,char *what){
    (void)arg;(void)what;assert(e);
    if(event==AW_SE_BOW_DRAW)bow_draws++;
    if(event==AW_SE_BOW_SHOOT)bow_shoots++;
    return 1;}
static void test_bow_equipment(aw_fighter_t *sheet){
    sheet->weapon=10;sheet->weapon_skill=AW_SK_MARKSMAN;sheet->skills[AW_SK_MARKSMAN]=200;
    sheet->damage[0][0]=5;sheet->damage[0][1]=20;sheet->reach=1;sheet->speed=1;sheet->weight=2;
    sheet->weapon_health=sheet->weapon_health_max=500;}
/* ARENA-RANGED-NO-AMMO-69: with INV_N set the fighter carries the rows of INV (their counts are the record's now): the
 * live record's with RANGED_ACTOR set, else, with PLAYGROUND set, the record's own list read by its row (11 "mevil
 * molor", 7 the daedroth): a fighter of the combat playground, which has no live record. AITM rows 40 an iron arrow,
 * 41 a short bow, 42 a longsword (AW_ActorItem below). Every change of the hand is counted (wields, wield_last: the
 * row given to aw_items.c, -2 the record's own weapon, -1 empty). */
static struct {int item,count,equipped;} inv[6];static int inv_n,playground,wields,wield_last=-99;
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): the row the fighter's sheet holds in its right hand (-1: none known, the
 * worn marks stand); AITM rows 49 a black dart and 50 a steel dart, both thrown (44-48 are the potion tests') */
static int sheet_right=-1;
/* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: and the row in its left hand (its shield; -1 none) */
static int sheet_left=-1;
int AW_ActorSheetSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]){
    int k;(void)a;for(k=0;k<AW_ACTOR_SLOTS;k++)slots[k]=-1;
    if(sheet_right<0 && sheet_left<0)return 0;
    slots[AW_ACTOR_SLOT_RIGHT]=sheet_right;slots[AW_ACTOR_SLOT_LEFT]=sheet_left;return 1;
}
/* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: a broken shield told to the item layer (aw_combat.c's hook, weak: this file also
 * builds on the engine before it and fails there by its checks) */
extern void (*aw_combat_item_broke)(struct edict_s *actor,int item) __attribute__((weak));
static int broke_calls,broke_row=-9;static struct edict_s *broke_actor;
static void test_item_broke(struct edict_s *actor,int item){broke_calls++;broke_row=item;broke_actor=actor;}
/* the action loop (v0.0.74, slice g): KINDS_ACTOR has the creature record KINDS_RECORD (its kind and flags: how it moves) */
static aw_actor_t kinds_record;static edict_t *kinds_actor;
aw_actor_t *AW_MwscriptActorOf(struct edict_s *e,int *row){
    if(row)*row=-1;
    if(kinds_actor && e==kinds_actor)return &kinds_record;
    return spell_actor || ranged_actor?&spell_record:NULL;}
int AW_ActorItems(const aw_actor_t *a,int *items,int *counts,int *equipped,int max){
    int i,n=0;
    if(inv_n && a && (ranged_actor?a==&spell_record:playground && a!=&spell_record && (a->base==11 || a->base==7))){
        for(i=0;i<inv_n && n<max;i++)if(inv[i].count>0){items[n]=inv[i].item;counts[n]=inv[i].count;equipped[n]=inv[i].equipped;n++;}
        return n;
    }
    if(!ranged_actor || max<1 || arrows<=0)return 0;items[0]=40;counts[0]=arrows;equipped[0]=0;return 1;
}
static aw_actor_t *removed_from;   /* NPC-DRINK-POTIONS-74: the record the last item left */
int AW_ActorRemoveItem(aw_actor_t *a,int item,int count){
    int i;removed_from=a;
    if(inv_n){
        assert(ranged_actor && count==1);               /* a playground fighter's record is never written */
        for(i=0;i<inv_n;i++)if(inv[i].item==item){assert(inv[i].count>0);inv[i].count--;removed++;return 1;}
        assert(!"a round the record does not carry");
    }
    assert(item==40 && count==1 && arrows>0);arrows--;removed++;return 1;
}
static int wield_empties;   /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: the hand emptied (-1) */
int AW_ItemsWield(edict_t *a,edict_t *items[AW_ITEMS_KINDS],int item){
    (void)a;wields++;wield_last=item;wield_empties+=item==-1;items[0]=NULL;return item!=-1;}
int (*aw_items_spares)(edict_t *actor,unsigned short *items,char paths[][AW_ITEMS_PATH],int max);   /* aw_items.c */
int AW_ActorItemHeld(int item,char out[AW_ACTOR_HELD_PATH]){(void)item;out[0]=0;return 0;}
int AW_ActorItemId(int item,char *out,int capacity){
    const char *id=item==40?"iron arrow":item==41?"short bow":item==42?"longsword":item==43?"iron_shield":
                   item==49?"black dart":item==50?"steel dart":item==60?"iron longsword":item==61?"silver longsword":
                   item==62?"chitin arrow":item==63?"silver arrow":item==64?"chitin short bow":
                   item==65?"flame longsword":item==66?"flame arrow":"";
    if(capacity>0){strncpy(out,id,(size_t)capacity-1);out[capacity-1]=0;}
    return id[0]!=0;
}
int AW_ActorWeaponType(int row){(void)row;return -1;}
/* aw_combat.c (not in aw_combat.h); weak, so this file also builds on the engine before it and fails there by a check */
int AW_CombatWieldType(edict_t *e) __attribute__((weak));
int AW_FxParticles(const float at[3],int count,float spread,const float vel[3],float vel_rand,float life,int r,int g,int b,
                   int gravity){(void)at;(void)spread;(void)vel;(void)vel_rand;(void)life;(void)r;(void)g;(void)b;(void)gravity;
    shaft_points+=count;return count;}
int AW_ActorSpells(const aw_actor_t *a,int *out,int max){
    (void)a;if(!spell_actor || max<2)return 0;spell_reads++;out[0]=5;out[1]=6;return 2;
}
int AW_ActorSpellInfo(int spell,int *type,char *name,int capacity,int *cost){
    (void)spell;if(!spell_actor)return 0;spell_reads++;
    if(type)*type=AW_SPELL_TYPE_SPELL;if(cost)*cost=10;if(name && capacity>0)name[0]=0;return 1;
}
static int spell_touch;   /* the action loop (v0.0.74): the two spells on Touch, not on Target */
int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max){
    if(!spell_actor || max<1)return 0;spell_reads++;memset(out,0,sizeof(*out));
    out->effect=(int16_t)(spell==5?14:16);out->range=spell_touch?AW_RANGE_TOUCH:AW_RANGE_TARGET;out->magnitude_min=out->magnitude_max=10;out->duration=1;
    return 1;
}
float AW_PlayerEncumbrance(float *capacity){if(capacity)*capacity=250;return 40;}   /* aw_move.c: the player's load */
int AW_ActorSpellFlags(int spell){(void)spell;if(spell_actor)spell_reads++;return cast_paid?AW_SPELL_ALWAYS:0;}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){(void)index;if(!spell_actor)return 0;spell_reads++;memset(out,0,sizeof(*out));out->base_cost=5;return 1;}
/* NPC-CAST-MAGICKA-NOT-PAID-66: with cast_paid set the fighter's record has MAGICKA points of magicka and good attributes;
 * a change of its magicka (AWA_MAGICKA only: any other stat is ignored, as AW_ActorModCurrent ignores it) is counted */
static int magicka_changes;static float magicka,magicka_last;
float AW_ActorStat(const aw_actor_t *a,int stat){(void)a;
    if(!cast_paid)return 0;
    return stat==AWA_MAGICKA?magicka:stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8?50:0;}
void AW_ActorModCurrent(aw_actor_t *a,int dynamic,float value){(void)a;
    if(cast_paid && dynamic==AWA_MAGICKA){magicka+=value;if(magicka<0)magicka=0;magicka_last=value;magicka_changes++;}}
/* NPC-USE-MAGIC-ITEMS-74: every cast the kit is asked to play (its variant) and every cast look started (its effect and
 * range) counted, then released (the release's ok) */
static int kit_casts,looks_started,look_mgef=-1,look_range=-1,looks_released,look_ok=-2;static char kit_variant[16];
float AW_AnimKitCast(edict_t *e,const char *variant){
    (void)e;kit_casts++;strncpy(kit_variant,variant?variant:"",sizeof(kit_variant)-1);kit_variant[sizeof(kit_variant)-1]=0;
    return -1;}
/* ACTOR-ATTACK-ONE-CLOCK-69: the swing clock of the group the actor is seen to play (aw_animkit.c): none here (the
 * layout's attack group times every swing) unless table_seconds is set; every question is counted with its type */
static float table_seconds,table_hit;static int table_asks,table_attack=-1;
/* aw_combat.c (not in aw_combat.h); weak, so this file also builds on the engine before it and fails there by a check */
int AW_CombatSwingClock(edict_t *e,float *seconds,float *hit,float *progress) __attribute__((weak));
int AW_CombatActorFromAfar(edict_t *e) __attribute__((weak));   /* the same (FIGHT-WALKS-AT-ARCHER-79) */
int AW_AnimKitAttackTiming(edict_t *e,int attack,float *seconds,float *hit_fraction){
    (void)e;table_asks++;table_attack=attack;
    if(!(table_seconds>0))return 0;
    *seconds=table_seconds;*hit_fraction=table_hit;return 1;
}
/* the same for a hit recovery: none (the layout's hit group) unless hit_seconds is set; every question counted */
static float hit_seconds;static int hit_asks;
int AW_CombatHitClock(edict_t *e,float *seconds,float *progress) __attribute__((weak));
int AW_AnimKitHitTiming(edict_t *e,float *seconds){
    (void)e;hit_asks++;
    if(!(hit_seconds>0))return 0;
    *seconds=hit_seconds;return 1;
}
/* ACTOR-KNOCKOUT-NO-GET-UP-69: the send's answer while a fighter gets up from a knockout (aw_animkit.c): -1 it does not
 * play the knockout by its own clock (the layout's knock group times the get-up), 0 still playing, 1 at its stop key */
static int kit_knock_done=-1,kit_knock_asks;
int AW_AnimKitKnockoutDone(edict_t *e){(void)e;kit_knock_asks++;return kit_knock_done;}
int AW_CombatKnockState(edict_t *e) __attribute__((weak));   /* aw_combat.c (not in aw_combat.h); weak as above */
/* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69: the script host's awareness check of the player's first blow (aw_mwhost.c
 * combat_noticed): its answer here, every ask counted */
static int noticed_answer=1,noticed_asks;
/* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69: the kit's count of a creature's own attack groups (aw_animkit.c): none here
 * (its attack is not drawn from its table) unless own_attacks is set; every ask counted */
static int own_attacks,own_asks;
int AW_AnimKitOwnAttacks(edict_t *e){(void)e;own_asks++;return own_attacks;}
static int test_noticed(struct edict_s *victim){(void)victim;noticed_asks++;return noticed_answer;}
unsigned long AW_CastActorCasts(void){return 0;}
/* the action loop (v0.0.74): every release of a fighter's spell counted with whom it was cast at (NULL: the player) */
static int cast_releases,cast_at_player;static edict_t *cast_at;
int AW_CastActorRelease(edict_t *caster,edict_t *target,int row,float reach){
    (void)caster;(void)row;(void)reach;cast_releases++;cast_at=target;if(!target)cast_at_player++;return -1;}
int AW_CastReady(void){return 0;}
float AW_DialwinEffectCostMult(void){return .5f;}
int AW_MagicCastLookStart(int caster,int mgef,int range,float area){(void)caster;(void)area;
    looks_started++;look_mgef=mgef;look_range=range;return 7;}
void AW_MagicCastLookRelease(int handle,int ok){assert(handle==7);looks_released++;look_ok=ok;}
int AW_CompanionPickAim(void){return 0;}      /* aw_companion.c: the right button in pick mode */
/* aw_hand_models.c: the image's hand clip table (FIRST-PERSON-HANDS-IN-C-54): a 0.9 s punch, as the old stamp gave */
float AW_HandDuration(int clip,float fallback){(void)fallback;return clip==3?.9f:fallback;}
/* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: with items_fake set a shown set is two edicts of this fixture (a weapon and a
 * shield, model indices 5 and 6); kit_drawing and kit_sheathes are the animation kit's answers (aw_animkit.c) */
static int items_fake,kit_drawing,kit_sheathes,moved_sets,item_updates;static edict_t item_edicts[2];
int AW_ItemsShow(edict_t *a,edict_t *o[AW_ITEMS_KINDS]){(void)a;o[0]=o[1]=NULL;items_shown++;
    if(!items_fake)return 0;
    memset(item_edicts,0,sizeof(item_edicts));item_edicts[0].v.modelindex=5;item_edicts[1].v.modelindex=6;
    o[0]=&item_edicts[0];o[1]=&item_edicts[1];return 2;}
void AW_ItemsUpdate(edict_t *a,edict_t *i[AW_ITEMS_KINDS]){(void)a;if(i[0] || i[1])item_updates++;}
void AW_ItemsHide(edict_t *i[AW_ITEMS_KINDS]){i[0]=i[1]=NULL;items_hidden++;}
void AW_ItemsMoveSet(edict_t *from[AW_ITEMS_KINDS],edict_t *to[AW_ITEMS_KINDS]){
    to[0]=from[0];to[1]=from[1];from[0]=from[1]=NULL;moved_sets++;}
int AW_AnimKitDrawing(edict_t *e){(void)e;return kit_drawing;}
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the send bringing the stance round (aw_animkit.c); kit_stance_waits: it is */
static int kit_stance_waits,kit_stance_asked,kit_stance_spell;
int AW_AnimKitStanceWaits(edict_t *e,int spell){(void)e;kit_stance_asked++;kit_stance_spell=spell;return kit_stance_waits;}
int AW_AnimKitSheathes(edict_t *e){(void)e;return kit_sheathes;}
/* aw_combat.c (not in aw_combat.h); weak as above */
void AW_CombatItemsInHand(edict_t *e,int in_hand) __attribute__((weak));
void AW_CombatSheathed(edict_t *e) __attribute__((weak));
/* aw_levelup.c (its own fixture aga_levelup_rules_test.c): the skill uses the fights report, counted by skill. */
static int skill_uses[27];
int AW_LevelupUse(int skill,int use,float scale){assert(skill>=0 && skill<27 && use==0 && scale==1);skill_uses[skill]++;return 0;}
/* GYM-MARKSMAN-STATION-74: the player's shots as the stats gym sees them (aw_combat.c aw_combat_shot_seen): loosed, then
 * rolled on an actor or stopped; each event's arguments checked; at the end the Marksman uses so far are kept, so the
 * test sees the shot's use come after it (uses_at_end), and whether it was a hit (last_hit: one use expected) */
static struct {int loosed,rolled,stopped,hits,misses,flying,skill,weapon,uses_at_end,last_hit;edict_t *on;} seen_shot;
static void test_shot_seen(struct edict_s *p,struct edict_s *t,int event,float strength,const aw_swing_t *out,
                           const aw_fighter_t *a,const aw_fighter_t *v){
    assert(p && strength>=0 && strength<=1);
    if(event==0){
        assert(!t && !out && a && !v && !seen_shot.flying);
        seen_shot.loosed++;seen_shot.flying=1;seen_shot.skill=a->weapon_skill;seen_shot.weapon=a->weapon;return;}
    assert(seen_shot.flying);seen_shot.flying=0;seen_shot.on=t;seen_shot.uses_at_end=skill_uses[AW_SK_MARKSMAN];
    if(event==1){
        assert(t && out && a && v && out->outcome!=AW_HIT_BLOCKED);       /* a shot is never blocked */
        seen_shot.rolled++;seen_shot.last_hit=out->outcome!=AW_HIT_MISS;
        if(seen_shot.last_hit)seen_shot.hits++;else seen_shot.misses++;
        assert((out->roll>=out->chance)==!seen_shot.last_hit);           /* a roll 0..99 at or over the chance misses */
        return;}
    assert(event==2 && !out && !a && !v);seen_shot.stopped++;seen_shot.last_hit=0;
}
/* GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: the actors' first-think hook (aw_actors.c Stand) as it acts: an actor
 * waiting for its first think (world.qc aw_npc_floor, here function 7) runs it: solid, its box, its idle next (8) */
static int stand_calls,stand_runs;static float stand_pending;
static void test_actor_stand(struct edict_s *e){
    stand_calls++;stand_pending=e->v.nextthink;
    if(e->v.solid!=SOLID_NOT || e->v.think!=7 || e->v.nextthink<=0)return;
    e->v.solid=SOLID_SLIDEBOX;e->v.maxs[2]=33.25f;e->v.think=8;e->v.nextthink=(float)sv.time+.5f;stand_runs++;
}
static char strings[256];static int string_at=1;
static edict_t edicts[16];static client_t client;static dprograms_t program;static model_t model;
static eval_t fields[16][8];
static int walled,steps,sounds,music_on,music_off,music_death,results[2],printed;static edict_t *target;
static int sight_wall;   /* the action loop (v0.0.74): the fighters' sight blocked (SV_Move below) */
/* COMBAT-MISS-SIDESTEP-OFF-LEDGE-75: a ledge when LEDGE_ON: the level floor (z 0) ends at y LEDGE_EDGE, nothing below it
 * on the -y side (SV_Move below: a box's trace down through the world finds the floor only while the box is over it) */
static int ledge_on;static float ledge_edge;
static char dir[64],last_sound[64];static double clock_now;

static int add_string(const char *s){int at=string_at;strcpy(strings+at,s);string_at+=strlen(s)+1;return at;}
edict_t *EDICT_NUM(int n){return &edicts[n];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-edicts);}   /* COMBAT-ACTOR-VS-ACTOR-62: a slot's target by number */
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    static const char *names[]={"aw_hand_state","aw_hand_started","aw_hand_punch","aw_source_id","aw_ref"};
    int i;for(i=0;i<5;i++)if(!strcmp(name,names[i]))return &fields[e-edicts][i];
    return NULL;
}
/* PLAZA-FABRICANTS-LIVE-AT-START-67: the world change list's answer (aw_mwhost.c AW_ObjectDisabled): the references a
 * script's Disable took out of the world here, at most four */
static unsigned disabled_refs[4];
int AW_ObjectDisabled(unsigned reference){
    int i;for(i=0;i<4;i++)if(reference && disabled_refs[i]==reference)return 1;
    return 0;
}
/* GAENOR-ATTACKS-AT-START-67: sv_main.c SV_SpawnServer's call (declared there, not in aw_combat.h) */
void AW_CombatServerReset(void);
void SV_LinkEdict(edict_t *e,qboolean touch){(void)e;(void)touch;}
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *e){
    trace_t t;(void)ma;(void)e;aw_sv_move_calls++;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
    if(walled){t.startsolid=1;t.fraction=0;return t;}       /* nowhere to go: no path */
    /* the action loop (v0.0.74): a wall between the fighters' eyes (a point trace through the world only) */
    if(sight_wall && type==MOVE_NOMONSTERS && mi==vec3_origin){t.fraction=.5f;return t;}
    /* COMBAT-MISS-SIDESTEP-OFF-LEDGE-75: a box going down through the world (the player's footing under a sidestep)
     * lands on the floor, z 0 under the box's feet; with the ledge only while any of the box is over it, past its edge
     * it falls through */
    if(type==MOVE_NOMONSTERS && mi!=vec3_origin && b[2]<a[2]){
        float from=a[2]+mi[2],to=b[2]+mi[2];
        if((!ledge_on || b[1]+ma[1]>ledge_edge) && from>=-.01f && to<0){
            t.fraction=from>0?from/(from-to):0;t.endpos[2]=a[2]-(from>0?from:0);t.plane.normal[2]=1;t.ent=&edicts[0];
        }
        return t;
    }
    /* a shot (a point trace that hits bodies) crossing the player's front, from the +x side */
    if(shot_player && type==MOVE_NORMAL && mi==vec3_origin && a[0]>shot_player->v.origin[0]+7 &&
       b[0]<=shot_player->v.origin[0]+7){t.fraction=.5f;t.ent=shot_player;return t;}
    if(shot_body && type==MOVE_NORMAL && mi==vec3_origin && a[0]>shot_body->v.origin[0]+7 &&
       b[0]<=shot_body->v.origin[0]+7){t.fraction=.5f;t.ent=shot_body;return t;}
    if(b[2]<0 && a[2]>=0){t.fraction=a[2]/(a[2]-b[2]);t.endpos[2]=0;t.plane.normal[2]=1;}
    return t;
}
int AW_AmbientFlags(struct edict_s *e){(void)e;return 0;}
static int stationary;   /* HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65: the fighter's record moves by no means */
int AW_ActorStationary(struct edict_s *e){(void)e;return stationary;}
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the rule of an actor that cannot fight and the count of their slots (aw_combat.c,
 * not in aw_combat.h); weak as above, so this file builds on the engine before them and fails there by its checks */
int AW_CombatCannotFight(const aw_fighter_t *f,int still) __attribute__((weak));
int AW_CombatPassives(void) __attribute__((weak));
int aw_move_werewolf;   /* the player's werewolf form (aw_move.c): never here */
/* DBG-VANISH-72: the vanished player (aw_vanish.c in the game), when the test says so; the end of the fights on him at
 * vanish on (aw_combat.c, declared in aw_vanish.h), weak as above */
static int vanished;
struct edict_s *AW_VanishedEdict(void);
struct edict_s *AW_VanishedEdict(void){return vanished?&edicts[1]:NULL;}
int AW_CombatVanishEnd(void) __attribute__((weak));
float AW_ActorCarriedWeight(const aw_actor_t *a){(void)a;return 0;}   /* the fighters here carry nothing */
/* the water test (aw_ambient.c): the action loop (v0.0.74, slice g): water up to WATER_TOP when the test sets it, else
 * none (every fighter here walks; the flyer and swimmer chase: test_ambient_lut.py); and the place, an interior when
 * INTERIOR_MAP is set (aw_scene.c AW_Interior) */
static float water_top=-1e9f;static int interior_map;
int AW_AmbientInWater(const float p[3]){return p[2]<water_top;}
int AW_Interior(void){return interior_map;}
/* the magic effects on the actors (aw_mwhost.c effect_magnitude_of, aw_combat_effect_magnitude): FX_SIZE of effect
 * FX_EFFECT on FX_ON, none else */
static edict_t *fx_on;static int fx_effect;static float fx_size;
static float test_fx(struct edict_s *e,int effect){return e==fx_on && effect==fx_effect?fx_size:0;}
qboolean AW_ActorStep(edict_t *e,vec3_t move,double dt){(void)dt;if(walled)return false;e->v.origin[0]+=move[0];e->v.origin[1]+=move[1];aw_sv_move_calls+=3;steps++;return true;}
edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach){(void)p;(void)angles;assert(reach>32 && reach<64);return target;}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the exact mode's column (aw_scene.c AW_NPCMeleeTarget), as the test sets it: the
 * actor it finds and how far along the ground its body begins; the sneak's drop and the original's vertical tolerance
 * it was asked with. The player's blow at an actor in reach is seen by the OnPCHitMe hook (pc_hit below). */
static edict_t *column_target,*large_target,*pc_struck;static float column_near,column_drop,column_z;static int column_calls;
static int column_dead_npc;   /* what the column's DEAD said of the test's NPC (the bodies are passed by) */
edict_t *AW_NPCMeleeTarget(edict_t *p,float drop,float limit,float reach,float angle_z,int (*dead)(edict_t *e),
                           float *near_hit,int large){
    (void)p;column_calls++;column_drop=drop;column_z=angle_z;assert(limit>32 && limit<64 && reach>=32 && reach<limit);
    assert(dead);column_dead_npc=dead(&edicts[2]);
    if(large){*near_hit=column_near;return large_target;}
    if(near_hit)*near_hit=column_target?column_near:-1;
    return column_target;
}
extern void (*aw_combat_pc_hit)(struct edict_s *victim);   /* aw_combat.c: OnPCHitMe (MWSCRIPT-ONPCHITME-NEVER-SET-68) */
static void pc_hit(struct edict_s *victim){pc_struck=victim;}
/* ARMOUR-PIECE-NO-WEAR-73: the last armour hit sound heard (a weight class's), for the piece the blow wears */
static char last_armour_sound[64];
void S_LocalSound(char *s){
    sounds++;strcpy(last_sound,s);
    if(!strcmp(s,"combat/light.wav") || !strcmp(s,"combat/medium.wav") || !strcmp(s,"combat/heavy.wav"))
        strcpy(last_armour_sound,s);
}
void S_LocalSoundBeside(char *s){S_LocalSound(s);}   /* one blow's sounds side by side (snd_dma.c) */
/* the fighters' group sound keys (aw_anim.c, not in the host part): counted */
static int group_sound_calls;
int AW_AnimMedium(edict_t *e){(void)e;return 0;}
void AW_AnimSounds(edict_t *e,const aw_anim_t *a,int group,unsigned long crossed,int medium){(void)e;(void)a;(void)group;(void)crossed;(void)medium;group_sound_calls++;}
void AW_MusicCombat(int on){if(on)music_on++;else music_off++;}
void AW_MusicDeath(void){music_death++;}
double Sys_FloatTime(void){return clock_now+=.0001;}
/* aw_anim.c engine glue: test models have no layout file (previous frames). */
static const aw_anim_t *anim_layout;   /* DAGOTH-UR-NO-ANIMATIONS-65: a skeletal fighter's own .anm layout */
const aw_anim_t *AW_AnimOf(edict_t *e){
    static aw_anim_t a;int i=(int)e->v.modelindex;
    if(anim_layout)return anim_layout;
    AW_AnimDefault(&a,i>0 && i<MAX_MODELS && sv.models[i]?sv.models[i]->numframes:1);return &a;
}
int aw_test_mover_on,aw_test_mover_off;static edict_t *aw_test_worn;
int AW_AnimMover(edict_t *e,int on){if(on){if(aw_test_worn)return 0;aw_test_worn=e;aw_test_mover_on++;return 1;}if(aw_test_worn!=e)return 0;aw_test_worn=NULL;aw_test_mover_off++;return 1;}
int AW_AnimMoving(edict_t *e){return e && aw_test_worn==e;}
void Con_Printf(char *f,...){(void)f;printed++;}
void Sys_Error(char *f,...){(void)f;abort();}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
float Q_atof(char *s){return (float)atof(s);}
int AW_CompanionToggleWord(char *a){
    if(!strcasecmp(a,"on") || !strcmp(a,"1"))return 1;
    if(!strcasecmp(a,"off") || !strcmp(a,"0"))return 0;
    return -1;
}
int COM_FOpenFile(char *name,FILE **file){
    char path[160];long n;sprintf(path,"%s/%s",dir,name);
    *file=fopen(path,"rb");if(!*file)return -1;
    fseek(*file,0,SEEK_END);n=ftell(*file);fseek(*file,0,SEEK_SET);return (int)n;
}
/* The actor record (aw_actorstate.c, aw_mwhost.c): one creature, "daedroth" (COMBAT-DAEDROTH-NO-HIT-51). */
static int actor_tables=1;
int AW_MwscriptActors(void){return actor_tables;}
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: and the Heart of Lorkhan, "heart_akulakhan" (row 12): Morrowind.esm's record */
int AW_ActorFind(const char *id){return !strcmp(id,"daedroth")?7:!strcmp(id,"a guard")?9:
                                        playground && !strcmp(id,"mevil molor")?11:
                                        !strcmp(id,"heart_akulakhan")?12:AW_ACTOR_NONE;}
/* ESSENTIAL-DEATH-60: the resident "a guard" has a record whose flags this test sets; the message box is counted */
static int guard_flags,boxes;static char box_text[320];
void AW_MsgBoxShow(const char *text,const char *const *buttons,int count){assert(!buttons && count==0);boxes++;strcpy(box_text,text);}
int AW_ActorBase(int row,aw_actor_base_t *out){
    int i;
    if(row==9){memset(out,0,sizeof(*out));out->flags=(unsigned char)guard_flags;return 1;}
    /* the Heart: a creature of level 1, health 1000, Fight 0, all six attack values 0, no movement flag (the test's
     * STATIONARY answers for it) */
    if(row==12){memset(out,0,sizeof(*out));out->kind=1;out->level=1;out->health=1000;out->fatigue=100;
        for(i=0;i<8;i++)out->attributes[i]=50;
        for(i=0;i<27;i++)out->skills[i]=50;
        return 1;}
    if(row!=7)return 0;
    memset(out,0,sizeof(*out));out->kind=1;out->level=16;out->health=180;out->fatigue=400;out->magicka=50;
    for(i=0;i<8;i++)out->attributes[i]=60;
    for(i=0;i<27;i++)out->skills[i]=70;              /* the combat value in every combat skill (getSkill) */
    out->fight=90;out->attack[0]=15;out->attack[1]=35;out->attack[2]=15;out->attack[3]=35;out->attack[4]=15;out->attack[5]=35;
    return 1;
}
/* NPC-CREATURE-COMBAT-STYLE-STATS-66: the daedroth's row equips no weapon (its own attacks stay) */
/* CREATURE-SHIELD-NEVER-BLOCKS-69: with creature_armed set the daedroth's row equips the longsword (AITM 42), and its
 * row's list (playground, inv) may hold AITM 43, an iron shield (armour of the shield type, condition 300) */
static int creature_armed;
int AW_ActorWeaponEnchant(int row,int *item){if(item)*item=creature_armed && row==7?42:-1;return AW_ACTOR_NONE;}
int AW_ActorItem(int item,aw_item_t *out){
    static const unsigned char bow[6]={1,10,0,0,0,0},sword[6]={2,13,3,14,1,10};
    if(item==43){memset(out,0,sizeof(*out));out->kind=AWK_ARMOR;out->type=8;out->health=300;out->weight=9;return 1;}
    /* NPC-DRINK-POTIONS-74: 44 a potion, 45 a misc item (no weapon, armour or clothing: the catalogue says which) */
    if(item==44 || item==45){memset(out,0,sizeof(*out));out->kind=AWK_OTHER;out->weight=1;out->enchant=AW_ACTOR_NONE;return 1;}
    /* NPC-USE-MAGIC-ITEMS-74: 46 and 48 enchanted amulets (clothing kind 9), 47 an enchanted scroll (a book: no weapon,
     * armour or clothing); their enchantments are test_item_magic's (AENC rows 1, 3 and 2) */
    if(item==46 || item==48){memset(out,0,sizeof(*out));out->kind=AWK_CLOTHING;out->type=9;out->weight=1;
        out->enchant=(uint16_t)(item==46?1:3);return 1;}
    if(item==47){memset(out,0,sizeof(*out));out->kind=AWK_OTHER;out->weight=1;out->enchant=2;return 1;}
    if(item==49 || item==50){   /* MWSCRIPT-ADDITEM-NO-EQUIP-68: thrown, no condition */
        memset(out,0,sizeof(*out));out->kind=AWK_WEAPON;out->type=11;out->damage[0]=out->damage[2]=out->damage[4]=1;
        out->damage[1]=out->damage[3]=out->damage[5]=(unsigned char)(item==49?12:6);out->speed=1;out->reach=1;
        out->weight=0.1f;return 1;}
    /* ACTOR-WEAPON-ALWAYS-ORDINARY-69: 60 an iron longsword, 61 a silver one (its silver flag the catalogue's,
     * test_weapon_flags), 65 an enchanted one; 62 a chitin arrow, 63 a silver arrow, 66 an enchanted arrow; 64 a chitin
     * short bow; none of them enchanted but 65 and 66 (AENC row 5) */
    if(item>=60 && item<=66){
        memset(out,0,sizeof(*out));out->kind=AWK_WEAPON;out->enchant=(uint16_t)(item>=65?5:AW_ACTOR_NONE);
        if(item==62 || item==63 || item==66){out->type=12;out->damage[0]=2;out->damage[1]=6;return 1;}
        if(item==64){out->type=9;memcpy(out->damage,bow,6);out->speed=1;out->reach=1;out->health=500;out->weight=2;return 1;}
        out->type=1;memcpy(out->damage,sword,6);out->speed=1.35f;out->reach=1;out->health=800;out->weight=20;return 1;
    }
    if(item<40 || item>42)return 0;
    memset(out,0,sizeof(*out));out->kind=AWK_WEAPON;
    if(item==40){out->type=12;out->damage[0]=2;out->damage[1]=6;return 1;}   /* an arrow: no condition, no speed */
    out->type=(unsigned char)(item==41?9:1);memcpy(out->damage,item==41?bow:sword,6);
    out->speed=item==41?1.0f:1.35f;out->reach=1;out->health=(unsigned short)(item==41?500:800);
    out->weight=item==41?2.0f:20.0f;
    return 1;
}
static struct {char *name;xcommand_t f;} commands[8];static int command_count;
int AW_CombatSwingChoice(float *fwd,float *side);
#ifdef AW_PIT_LINK
static int pit_active;
int AW_PitOwnsInput(void){return pit_active;}
#endif
static cvar_t *cvars[16];static int cvar_count;
void Cmd_AddCommand(char *name,xcommand_t f){commands[command_count].name=name;commands[command_count++].f=f;}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);cvars[cvar_count++]=v;}
void Cvar_SetValue(char *name,float value){int i;for(i=0;i<cvar_count;i++)if(!strcmp(cvars[i]->name,name))cvars[i]->value=value;}
static char *argv[6];static int argc;
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i<argc?argv[i]:"";}
static void run(const char *line){
    static char buffer[128];char *p;int i;
    strcpy(buffer,line);argc=0;
    for(p=strtok(buffer," ");p && argc<6;p=strtok(NULL," "))argv[argc++]=p;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i].name,argv[0])){commands[i].f();return;}
    assert(!"command not registered");
}
static void result(int won){results[won!=0]++;}
static int voices[5];static void bark(edict_t *e,int event){assert(e && event>=0 && event<5);voices[event]++;}
static void write_file(const char *name,const char *text){
    char path[160];FILE *f;sprintf(path,"%s/%s",dir,name);
    f=fopen(path,"wb");assert(f);fputs(text,f);fclose(f);
}
/* Sheets as tools/prepare_combat.py writes them, with a correct index. */
static void write_actors(void){
    static const char *rows[]={
        "a guard\tA Guard\t5\t40 30 30 40 40 40 30 40\t10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10\t50 20 150\t30 30\t0 26 0 0 0 0 0 0 0 0 0\t1.000 0\tf",
        /* COMBAT-NO-CONDITION-33, ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74: rows of 12 fields, as the builder writes every
         * row since v0.0.54 (field 11 the weapon's and the shield's condition and the shield's class, 12 the hit slots'
         * armour classes): Mevil with darts (a thrown weapon: the record's condition 10 in field 11) and Mevil worn (a
         * mace at 650, a heavy shield at 300) */
        "mevil darts\tMevil Darts\t9\t62 56 36 63 78 47 35 40\t47 15 15 15 32 37 32 32 52 6 16 6 6 6 11 6 6 38 6 6 38 11 33 11 19 6 38\t94 112 208\t30 30\t12 23 2 5 0 0 0 0 1.0 1.0 0.1\t8.814 0\tf\t10 0 0\tmmmmmmmm-",
        "mevil molor\tMevil Molor\t9\t62 56 36 63 78 47 35 40\t47 15 15 15 32 37 32 32 52 6 16 6 6 6 11 6 6 38 6 6 38 11 33 11 19 6 38\t94 112 208\t30 30\t4 4 3 14 3 14 1 2 1.0 1.3 15.0\t8.814 1\tf",
        "mevil worn\tMevil Worn\t9\t62 56 36 63 78 47 35 40\t47 15 15 15 32 37 32 32 52 6 16 6 6 6 11 6 6 38 6 6 38 11 33 11 19 6 38\t94 112 208\t30 30\t4 4 3 14 3 14 1 2 1.0 1.3 15.0\t8.814 1\tf\t650 300 2\tmmmmmmmmh",
        "mevil zz\tOther\t1\t1 1 1 1 1 1 1 1\t1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\t5 5 5\t0 0\t0 26 0 0 0 0 0 0 0 0 0\t0 0\ta",
        "weakling\tWeakling\t1\t10 10 10 10 10 10 10 10\t5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5 5\t3 5 10\t30 30\t0 26 0 0 0 0 0 0 0 0 0\t0.1 0\ta"};
    char text[4096],index[300];long offset[27];int i,b,at=0,n=sizeof(rows)/sizeof(*rows);
    for(b=0;b<27;b++)offset[b]=-1;
    for(i=0;i<n;i++){b=rows[i][0]-'a';if(offset[b]<0)offset[b]=at;at+=strlen(rows[i])+1;}
    for(b=26;b>=0;b--)if(offset[b]<0)offset[b]=b<26?offset[b+1]:at;
    strcpy(index,"I");for(b=0;b<27;b++)sprintf(index+strlen(index)," %08ld",offset[b]);
    sprintf(text,"AWCA1 %ld\n%s\n",(long)n,index);
    for(i=0;i<n;i++){strcat(text,rows[i]);strcat(text,"\n");}
    write_file("actors.txt",text);
}
static void tick(int n){
    int i;for(i=0;i<n;i++){sv.time+=host_frametime;realtime=sv.time;host_framecount++;AW_CombatPhysics();}
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: one blow of the player's punch (pressed, the punch's frames, its hit key) */
static void player_blow(void){
    edict_t *p=&edicts[1];
    p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
    fields[1][0]._float=2;
}
/* the sneak key (aw_move.c AW_MoveSneaking), as the test sets it */
static int sneaking;
int AW_MoveSneaking(void){return sneaking;}
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: N frames of the Heart's script (LorkhanHeart: SetHealth 5000 every frame while
 * HeartDestroyed is 0) as the script host runs it on a fighting actor (aw_mwhost.c host_actor: the record set, then
 * to_fighter writes its health and base back to the slot's sheet), each before the frame's fight physics */
static void heart_script_frames(edict_t *e,int n){
    int i;
    for(i=0;i<n;i++){
        aw_fighter_t *w=(aw_fighter_t *)AW_CombatFighter(e);
        if(w && !w->dead)w->health=w->health_max=5000;
        tick(1);
    }
}
/* the player's punch at E's front, watched from the attack button (as above), with the Heart's script every frame */
static void heart_blow(edict_t *e){
    edict_t *p=&edicts[1];
    p->v.button0=1;heart_script_frames(e,1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
    heart_script_frames(e,50);fields[1][0]._float=2;heart_script_frames(e,1);
}
static int equipment_stores;
static aw_fighter_t equipment_saved;
static void test_equipment_store(const aw_fighter_t *sheet) {
    equipment_saved=*sheet;equipment_stores++;
}
static void test_equipment_apply(aw_fighter_t *sheet) {
    sheet->weapon=2;sheet->weapon_skill=AW_SK_LONG;
    sheet->shield=1;sheet->shield_class=2;sheet->armor=12;
    sheet->weapon_health=123;sheet->weapon_health_max=900;
    sheet->shield_health=45;sheet->shield_health_max=300;
    /* A bad adapter must not let equipment refresh reset active combat. */
    sheet->health=999;sheet->fatigue=999;sheet->knocked=0;sheet->dead=0;
}
/* ARMOUR-PIECE-NO-WEAR-73: the inventory's side, here counted: the piece of each combat slot a blow wears (points) or
 * breaks (below 0); the player's gear: the cuirass light, the helmet medium, the boots' slot empty, every other slot
 * heavy, a weapon of 900 until it is put down broken */
extern int (*aw_combat_gear_wear)(int slot,int points) __attribute__((weak));
#define GEAR_CLASSES (1u|2u<<2|3u<<4|0u<<6|3u<<8|3u<<10|3u<<12|3u<<14|3u<<16)
static int gear_calls,gear_slots[10],gear_points,gear_breaks,gear_weapon_out,gear_heard;
static int test_gear_wear(int slot,int points){
    assert(slot>=0 && slot<=9);gear_calls++;gear_slots[slot]++;
    if(points<0){gear_breaks++;if(slot==9)gear_weapon_out=1;return 1;}
    assert(points>0);gear_points+=points;
    /* the piece worn is the piece heard: the blow's armour hit sound (played just before, from the same roll) is its
     * weight class's (Light, Medium, Heavy Armor Hit), never another slot's */
    {static const char *const heard[4]={"","combat/light.wav","combat/medium.wav","combat/heavy.wav"};
     int c=(int)((GEAR_CLASSES>>(2*slot))&3u);
     if(slot<9){assert(c>=1 && !strcmp(last_armour_sound,heard[c]));gear_heard++;}
     last_armour_sound[0]=0;}
    return 0;
}
/* the inventory keeps the worn weapon's condition the sheet stores (aw_inventory.c inv_store: the worn copy's own, when
 * its maximum is above 0 and the value not below 0), so the next read gives it back as stored, 0 included */
static float gear_weapon_now=900;
static void test_gear_store(const aw_fighter_t *sheet){
    if(sheet->weapon==2 && sheet->weapon_health_max>0 && sheet->weapon_health>=0)gear_weapon_now=sheet->weapon_health;
}
static void test_gear_equipment(aw_fighter_t *sheet){
    sheet->weapon=gear_weapon_out?0:2;sheet->weapon_skill=gear_weapon_out?AW_SK_H2H:AW_SK_LONG;
    sheet->weapon_health_max=gear_weapon_out?0:900;sheet->weapon_health=gear_weapon_out?0:gear_weapon_now;
    sheet->shield=0;sheet->shield_health=sheet->shield_health_max=0;
    sheet->armor=30;sheet->hit_classes=GEAR_CLASSES;
}
/* NPC-WEREWOLF-FIGHTS-ARMED-68: the characters a script turned (aw_mwhost.c AW_MwscriptWerewolfNpc): here WERE_EDICT
 * while WERE_ON is set; the global WerewolfClawMult 25 (Bloodmoon's start value) */
static int were_on;static edict_t *were_edict;
static int test_werewolf(struct edict_s *e){return were_on && e==were_edict;}
static float test_claw_mult(void){return 25;}
/* INVENTORY-NO-ARMOR-RATING-61: an active Shield of 10 on the player */
static int shield_asked=-1;
static float test_shield(struct edict_s *actor,int effect){(void)actor;shield_asked=effect;return effect==3?10:0;}
/* MAGIC-PARALYZE-DOES-NOT-HOLD-72: a Paralyze (effect 45) of PARALYZE_MAGNITUDE on PARALYZED (the player here); the
 * predicate is aw_combat.c's (declared by its callers, not in aw_combat.h) */
int AW_CombatPlayerParalyzed(void);
static float paralyze_magnitude;static edict_t *paralyzed_edict;static int paralyze_asks;
static float test_paralyze(struct edict_s *actor,int effect){
    paralyze_asks++;return effect==45 && actor==paralyzed_edict?paralyze_magnitude:0;}
/* COMBAT-PARALYSED-PUNCH-66 (v0.0.76): the blows on the player as the fight layer resolved them (aw_combat.c's STATS-GYM-73
 * observer, not in aw_combat.h): how many, and whether his sheet was paralysed on the last one */
extern void (*aw_combat_blow_seen)(struct edict_s *attacker,struct edict_s *victim,int attack,const aw_swing_t *out,
                                   const aw_fighter_t *a,const aw_fighter_t *v);
static int seen_blows,seen_paralyzed;
static void see_blow(struct edict_s *attacker,struct edict_s *victim,int attack,const aw_swing_t *out,
                     const aw_fighter_t *a,const aw_fighter_t *v){
    (void)attacker;(void)attack;(void)out;(void)a;
    if(victim==paralyzed_edict){seen_blows++;seen_paralyzed=v->paralyzed;}}
/* SERIAL-CONSOLE-PLAIN-TERMINAL-78: the hits told to dbg playstate (aw_combat.c aw_combat_hit_seen, NULL while its readout
 * is off): since TELL, how many of each kind, their damage, who struck whom last, and the new maps told */
extern void (*aw_combat_hit_seen)(struct edict_s *from,struct edict_s *on,const char *kind,float damage);
static struct {unsigned long blows,shots,fatigue,maps,all;float damage;edict_t *from,*on;} told;
static void see_hit(struct edict_s *from,struct edict_s *on,const char *kind,float damage){
    if(!on){assert(!from && !kind && !damage);told.maps++;return;}
    assert(from && from!=on && damage>=0);
    if(!strcmp(kind,"blow"))told.blows++;else if(!strcmp(kind,"shot"))told.shots++;
    else{assert(!strcmp(kind,"fatigue"));told.fatigue++;}
    told.all++;told.damage+=damage;told.from=from;told.on=on;}
static void tell(int on){memset(&told,0,sizeof(told));aw_combat_hit_seen=on?see_hit:NULL;}
/* the damage the player gave and took, health and fatigue, as the fight counts it */
static float given_all(void){return AW_CombatStats()->dealt_health+AW_CombatStats()->dealt_fatigue;}
static float taken_all(void){return AW_CombatStats()->taken_health+AW_CombatStats()->taken_fatigue;}
/* NPC-DRINK-POTIONS-74: the item catalogue's side of a fighter's potions (aw_alchemy.c in the game): AITM row 44 a
 * potion of Restore Health 20 points for 1 s (base cost 1), any other row no potion; every ask counted. The drink (the
 * landing on the fighter and the Drink sound) is counted with its fighter, its time and its effects; it heals nothing
 * here, so a fighter still hurt weighs again. Weak, so this file builds on the engine before them and fails there by
 * its checks. */
extern int (*aw_combat_potion_effects)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max) __attribute__((weak));
extern int (*aw_combat_potion_drink)(struct edict_s *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n)
    __attribute__((weak));
static int potion_asks,potion_drinks_seen;static edict_t *potion_drinker;static double potion_drunk_at[4];
static int test_potion_effects(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max){
    potion_asks++;
    if(item!=44 || max<1)return 0;
    memset(e,0,sizeof(*e));memset(m,0,sizeof(*m));
    e->effect=75;e->range=AW_RANGE_SELF;e->magnitude_min=e->magnitude_max=20;e->duration=1;e->skill=e->attribute=-1;
    m->base_cost=1;
    return 1;
}
static int test_potion_drink(struct edict_s *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n){
    assert(e && fx && m && n==1 && fx[0].effect==75 && fx[0].range==AW_RANGE_SELF && fx[0].magnitude_max==20);
    potion_drinker=e;if(potion_drinks_seen<4)potion_drunk_at[potion_drinks_seen]=sv.time;potion_drinks_seen++;
    return 1;
}
/* NPC-USE-MAGIC-ITEMS-74: the enchantment table's side of a fighter's magic items (aw_cast.c in the game): AITM 46 an
 * amulet Cast When Used of Fire Damage 10 on the target (cast cost 10, whole charge 30), 47 a scroll Cast Once of the
 * same, 48 an amulet Cast When Strikes (never an action); every ask counted. The charge of the one item a fighter here
 * holds is item_charge_now (-1: never used, the whole charge), every write counted with its value. The cast (the
 * delivery) is counted with its caster, target, effects and cost. Weak, as the potions' hooks. */
extern int (*aw_combat_item_magic)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max,int *type,float *cost,float *full)
    __attribute__((weak));
extern float (*aw_combat_item_charge)(const aw_actor_t *a,int item,float full,float set) __attribute__((weak));
extern int (*aw_combat_item_cast)(struct edict_s *caster,struct edict_s *target,const aw_spell_effect_t *e,
                                  const aw_mgef_t *m,int n,int cost,float reach,int item) __attribute__((weak));
static int item_asks,item_charge_sets,item_casts_seen,item_cast_cost;static float item_charge_now=-1,item_charge_set[4];
static edict_t *item_caster;static double item_cast_at[4];
static int test_item_magic(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max,int *type,float *cost,float *full){
    item_asks++;
    if((item!=46 && item!=47 && item!=48) || max<1)return 0;
    memset(e,0,sizeof(*e));memset(m,0,sizeof(*m));
    e->effect=14;e->range=AW_RANGE_TARGET;e->magnitude_min=e->magnitude_max=10;e->duration=1;e->skill=e->attribute=-1;
    m->base_cost=5;m->flags=AW_MGEF_HARMFUL;
    *type=item==47?0:item==46?2:1;*cost=10;*full=item==47?0:30;
    return 1;
}
static float test_item_charge(const aw_actor_t *a,int item,float full,float set){
    assert(a==&spell_record && item==46 && full==30);
    if(set>=0){if(item_charge_sets<4)item_charge_set[item_charge_sets]=set;item_charge_sets++;item_charge_now=set;}
    return item_charge_now<0?full:item_charge_now;
}
/* the action loop (v0.0.74): whom the last item was cast at; ITEM_AT_ACTOR set, an actor (a fight between actors), else
 * the player (NULL) */
static edict_t *item_target;static int item_at_actor;
static int test_item_cast(struct edict_s *caster,struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,
                          int cost,float reach,int item){
    assert(caster && (item_at_actor?target && target!=caster:!target) && e && m && n==1 && e[0].effect==14 &&
           e[0].range==AW_RANGE_TARGET && reach>0 && item>=0);
    item_caster=caster;item_target=target;item_cast_cost=cost;if(item_casts_seen<4)item_cast_at[item_casts_seen]=sv.time;item_casts_seen++;
    return 1;
}
int main(void){
    edict_t *p=&edicts[1],*npc=&edicts[2],*resident=&edicts[3];aw_fighter_t f;const aw_fighter_t *sheet;
    float fraction,alpha;int i,before;
    /* MWSCRIPT-INVENTORY-HITONME-62: the last weapon per victim (OpenMW OpHitOnMe: read 1 and cleared on a match, a
     * mismatch keeps it; a victim keeps one row; a new victim past the rows takes the oldest) */
    AW_CombatLastHitReset();assert(AW_CombatLastHitCount()==0 && !AW_CombatLastHitTake(7,0x11));
    AW_CombatLastHitSet(0,0x11);assert(AW_CombatLastHitCount()==0);          /* no reference: nothing kept */
    AW_CombatLastHitSet(7,0x11);AW_CombatLastHitSet(7,0x22);assert(AW_CombatLastHitCount()==1);
    assert(!AW_CombatLastHitTake(7,0x11) && AW_CombatLastHitTake(7,0x22) && !AW_CombatLastHitTake(7,0x22));
    for(i=1;i<=AW_COMBAT_LAST_HITS+1;i++)AW_CombatLastHitSet((unsigned long)i,0x100+(unsigned long)i);
    assert(AW_CombatLastHitCount()==AW_COMBAT_LAST_HITS && !AW_CombatLastHitTake(1,0x101));
    assert(AW_CombatLastHitTake(AW_COMBAT_LAST_HITS+1,0x100+AW_COMBAT_LAST_HITS+1) && AW_CombatLastHitTake(2,0x102));
    AW_CombatLastHitReset();assert(AW_CombatLastHitCount()==0 && !AW_CombatLastHitTake(3,0x103));
    assert(aw_combat_weapon_hit==NULL);
    strcpy(dir,"/tmp/awcombatXXXXXX");assert(mkdtemp(dir));
    {char sub[96];sprintf(sub,"%s/combat",dir);mkdir(sub,0700);}
    write_file("combat/settings.txt","AWCS1\nfFatigueBase 1.25\nfFatigueMult 0.5\nfCombatDistance 128\nfHandToHandReach 1\n"
        "fMinHandToHandMult 0.1\nfMaxHandToHandMult 0.5\nfHandtoHandHealthPer 0.1\nfDamageStrengthBase 0.5\n"
        "fDamageStrengthMult 0.1\nfCombatArmorMinMult 0.25\nfCombatKODamageMult 1.5\nfCombatCriticalStrikeMult 4\n"
        "fKnockDownMult 0.5\niKnockDownOddsBase 50\niKnockDownOddsMult 50\nfFatigueAttackBase 2\nfFatigueAttackMult 0\n"
        "fWeaponFatigueMult 0.25\nfFatigueReturnBase 2.5\nfFatigueReturnMult 0.02\nfUnarmoredBase1 0.1\nfUnarmoredBase2 0.065\n"
        "iBlockMinChance 10\niBlockMaxChance 50\nfSwingBlockBase 1\nfSwingBlockMult 1\nfBlockStillBonus 1.25\n"
        "fFatigueBlockBase 4\nfFatigueBlockMult 0\nfWeaponFatigueBlockMult 1\nfCombatBlockLeftAngle -90\n"
        "fCombatBlockRightAngle 30\nfCombatDelayNPC 0.1\nfNPCHealthBarTime 3\nfNPCHealthBarFade 0.5\nfWeaponDamageMult 0.1\n"
        "fCombatAngleXY 60\nfCombatAngleZ 60\nfCombatInvisoMult 0.2\n"
        /* a creature's attack delay, its own line (v0.0.74); longer than the person's here, so it shows */
        "fCombatDelayCreature 1\n"
        "anim knockdown 2.667\nanim block 1.333 0.25\n"
        "sound health combat/health.wav\nsound miss combat/miss.wav\nsound ../bad x\n"
        /* ARMOUR-PIECE-NO-WEAR-73: the armour hit sounds by weight class (Light, Medium, Heavy Armor Hit) */
        "sound light combat/light.wav\nsound medium combat/medium.wav\nsound heavy combat/heavy.wav\n");
    write_actors();
    {char from[160],to[160];sprintf(from,"%s/actors.txt",dir);sprintf(to,"%s/combat/actors.txt",dir);assert(!rename(from,to));}

    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=4;sv.models[1]=&model;model.numframes=31;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=p;client.active=client.spawned=1;cls.state=ca_connected;key_dest=key_game;
    fields[0][2]._float=.9f;                                         /* worldspawn aw_hand_punch */
    p->v.origin[0]=300;p->v.origin[2]=16.625f;p->v.mins[2]=-16.625f;p->v.maxs[0]=7.32f;p->v.health=60;
    aw_character.valid=1;for(i=0;i<8;i++)aw_character.attributes[i]=50;for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.current[0]=aw_character.maximum[0]=60;aw_character.current[2]=aw_character.maximum[2]=200;
    npc->v.classname=add_string("aw_npc");npc->v.netname=add_string("Mevil Molor");npc->v.modelindex=1;
    npc->v.solid=SOLID_BBOX;npc->v.nextthink=2;npc->v.think=7;
    npc->v.mins[0]=-7.32f;npc->v.mins[1]=-7.12f;npc->v.maxs[0]=7.32f;npc->v.maxs[1]=7.12f;npc->v.maxs[2]=33.25f;
    *resident=*npc;resident->v.origin[1]=500;resident->v.netname=add_string("A Guard");
    fields[3][3].string=add_string("a guard");
    AW_CombatInit();aw_combat_result=result;aw_combat_voice=bark;
    assert(aw_combat_enemy_bar && aw_combat_scene && aw_defaults_migrate==AW_CombatDefaultsMigrate);

    /* data files */
    assert(AW_CombatSettingsLoad() && aw_combat_settings.fNPCHealthBarTime==3);
    assert(AW_CombatActorLoad("Mevil Molor",&f) && !strcmp(f.name,"Mevil Molor") && f.level==9 && f.health_max==94);
    assert(f.weapon==4 && f.weapon_skill==AW_SK_BLUNT && f.damage[0][1]==14 && f.shield && f.attributes[AW_AGI]==63);
    assert(f.skills[AW_SK_H2H]==38 && f.fatigue_max==208 && f.armor>8.8f && f.armor<8.82f);
    assert(AW_CombatActorLoad("weakling",&f) && f.health==3);
    /* a creature: no row in combat/actors.txt, its sheet from the actor record (COMBAT-DAEDROTH-NO-HIT-51) */
    assert(AW_CombatActorLoad("Daedroth",&f) && f.creature==1 && f.health_max==180 && f.fight==90 && f.armor==0);
    assert(f.damage[0][0]==15 && f.damage[2][1]==35 && !f.weapon && f.skills[AW_SK_H2H]==70);
    actor_tables=0;assert(!AW_CombatActorLoad("daedroth",&f));actor_tables=1;
    assert(!AW_CombatActorLoad("nobody at all",&f));
    assert(AW_CombatActorLoad("a guard",&f) && f.level==5);
    assert(!AW_CombatActorLoad("mevil",&f) && !AW_CombatActorLoad("nobody",&f) && !AW_CombatActorLoad("",&f));
    /* the arena's set fighter replaces the character's sheet while set */
    {
        aw_fighter_t preset;char sub[96];sprintf(sub,"%s/arena",dir);mkdir(sub,0700);
        char used[24];
        write_file("arena/player.txt","AWAP2\ndefault fists\nloadout:fists\tArena Challenger\t9\t67 36 59 60 66 55 35 40\t"
            "23 6 16 11 33 11 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15 47\t93.0 72 241\t0 0\t0 26 0 0 0 0 0 0 0 0 0\t8.618 0\tp\t0 0 0\n"
            "loadout:sword_shield\tArena Challenger\t9\t67 36 59 60 66 55 35 40\t"
            "40 6 16 11 33 40 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15 47\t93.0 72 241\t0 0\t2 5 2 14 1 20 4 18 1.0 1.35 20.0\t9.5 1\tp\t900 300 2\n"
            /* its name is right and its attributes are not eight numbers */
            "loadout:broken\tArena Challenger\t9\t67 36 59\t"
            "40 6 16 11 33 40 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15 47\t93.0 72 241\t0 0\t2 5 2 14 1 20 4 18 1.0 1.35 20.0\t9.5 1\tp\t900 300 2\n"
            /* its skills are not 27 numbers: a word after the second, a word after the last, one number too many or too few */
#define SKILLS_ROW(NAME,SKILLS) "loadout:" NAME "\tArena Challenger\t9\t67 36 59 60 66 55 35 40\t" SKILLS \
            "\t93.0 72 241\t0 0\t2 5 2 14 1 20 4 18 1.0 1.35 20.0\t9.5 1\tp\t900 300 2\n"
            SKILLS_ROW("word","40 6 X")
            SKILLS_ROW("after","40 6 16 11 33 40 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15 47 X")
            SKILLS_ROW("many","40 6 16 11 33 40 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15 47 9")
            SKILLS_ROW("few","40 6 16 11 33 40 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15")
            SKILLS_ROW("spaced","40 6 16 11 33 40 16 11 38 6 6 6 6 6 6 23 6 38 15 47 47 32 15 32 15 15 47 "));
#undef SKILLS_ROW
        assert(AW_CombatLoadout("",&preset,used) && !strcmp(used,"fists") && preset.skills[AW_SK_H2H]==47 && preset.health_max==93);
        assert(AW_CombatLoadout("sword_shield",&preset,used) && preset.weapon==2 && preset.shield && preset.weapon_health_max==900 &&
               preset.shield_health_max==300 && preset.shield_class==2);
        assert(!AW_CombatLoadout("claymore",&preset,used) && !AW_CombatLoadout("sword",&preset,used));
        /* a row that does not read leaves the sheet and the name as they were */
        assert(!AW_CombatLoadout("broken",&preset,used) && preset.weapon==2 && preset.health_max==93 && preset.level==9 &&
               !strcmp(used,"sword_shield"));
        {
            static const char *const bad[]={"word","after","many","few"};aw_fighter_t before=preset;
            for(i=0;i<4;i++)assert(!AW_CombatLoadout(bad[i],&preset,used) && !memcmp(&preset,&before,sizeof(before)) &&
                                   !strcmp(used,"sword_shield"));
            assert(AW_CombatLoadout("spaced",&preset,used) && !memcmp(&preset.skills,&before.skills,sizeof(before.skills)));
        }
        assert(AW_CombatLoadout(NULL,&preset,used));
        aw_combat_player_preset=&preset;AW_CombatPlayerSheet(&f);
        assert(f.skills[AW_SK_H2H]==47 && f.health==60 && f.health_max==93 && !strcmp(f.name,"You") && f.armor>8.6f);
        aw_combat_player_preset=NULL;
        /* dbg combat loadout, and an Arena visit in between (ARENA-LOADOUT-WEAPON-LOST-78): the Arena sets its own sheet
         * and hands, and AW_CombatWorldLoadout gives the practice loadout back */
        run("aw_combat_cmd loadout sword_shield");
        assert(aw_combat_player_preset && aw_combat_player_preset->weapon==2 && !strcmp(hands_loadout,"sword_shield"));
        aw_combat_player_preset=&preset;AW_InventoryLoadout("fists");
        AW_CombatWorldLoadout();
        assert(aw_combat_player_preset!=&preset && aw_combat_player_preset->weapon==2 && !strcmp(hands_loadout,"sword_shield"));
        /* an unknown name, or a row that does not read, changes nothing */
        run("aw_combat_cmd loadout nobody");run("aw_combat_cmd loadout broken");
        assert(aw_combat_player_preset && aw_combat_player_preset->weapon==2 && aw_combat_player_preset->health_max==93 &&
               !strcmp(hands_loadout,"sword_shield"));
        /* another name in the Arena is refused: its fight keeps its own, and the one before comes back after it */
        arena_visit=1;aw_combat_player_preset=&preset;AW_InventoryLoadout("fists");run("aw_combat_cmd loadout fists");
        assert(aw_combat_player_preset==&preset && !strcmp(hands_loadout,"fists"));
        arena_visit=0;AW_CombatWorldLoadout();
        assert(aw_combat_player_preset!=&preset && aw_combat_player_preset->weapon==2 && !strcmp(hands_loadout,"sword_shield"));
        /* off in the Arena: the Arena's stays for its fight, the rematch too, and nothing comes back after it */
        arena_visit=1;aw_combat_player_preset=&preset;AW_InventoryLoadout("fists");
        run("aw_combat_cmd loadout sword_shield");run("aw_combat_cmd loadout off");
        assert(aw_combat_player_preset==&preset && !strcmp(hands_loadout,"fists"));
        aw_combat_player_preset=&preset;run("aw_combat_cmd loadout off");
        assert(aw_combat_player_preset==&preset && !strcmp(hands_loadout,"fists"));
        arena_visit=0;AW_CombatWorldLoadout();assert(!aw_combat_player_preset && !hands_loadout[0]);
        /* his own character in the Arena (aw_arena_player 0): neither changes his hands */
        arena_visit=1;run("aw_combat_cmd loadout sword_shield");assert(!aw_combat_player_preset && !hands_loadout[0]);
        run("aw_combat_cmd loadout off");assert(!aw_combat_player_preset && !hands_loadout[0]);
        arena_visit=0;AW_CombatWorldLoadout();assert(!aw_combat_player_preset && !hands_loadout[0]);
        /* off in the world: his own hands at once */
        run("aw_combat_cmd loadout fists");assert(aw_combat_player_preset && !strcmp(hands_loadout,"fists"));
        run("aw_combat_cmd loadout off");assert(!aw_combat_player_preset && !hands_loadout[0]);
    }
    AW_CombatPlayerSheet(&f);
    assert(f.health==60 && f.fatigue_max==200 && f.skills[AW_SK_H2H]==30 && !f.weapon && f.armor>5.84f && f.armor<5.86f);
    /* INVENTORY-NO-ARMOR-RATING-61: the inventory window's rating (OpenMW npc.cpp getArmorRating): the sheet's, plus
     * the magnitude of an active Shield effect (effect 3) */
    {
        extern float (*aw_worldui_armor_rating)(void);float r=AW_CombatPlayerArmorRating();
        assert(r>5.84f && r<5.86f && aw_worldui_armor_rating==AW_CombatPlayerArmorRating);
        aw_combat_effect_magnitude=test_shield;r=AW_CombatPlayerArmorRating();
        assert(r>15.84f && r<15.86f && shield_asked==3);
        aw_combat_effect_magnitude=NULL;
    }

    /* engage from 300 units: it runs in, then swings */
    assert(AW_CombatActorLoad("mevil molor",&f));
    run("aw_combat_cmd seed 777");
    assert(AW_CombatEngage(npc,&f,"idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 knock:21:4:0.6667 death:25:6:0.3333"));
    assert(items_shown==1);                       /* engage draws the carried items */
    assert(AW_CombatHostiles()==1 && npc->v.nextthink==0 && AW_CombatSeedUsed()==777);
    tick(1);assert(music_on==1 && AW_PlayerInCombat());              /* battle music at once: in a fight */
    tick(10);assert(steps>0 && npc->v.frame>=4 && npc->v.frame<10);  /* run frames */
    for(i=0;i<400 && AW_CombatStats()->npc_swings==0;i++)tick(1);
    assert(AW_CombatStats()->npc_swings==1);
    assert(p->v.origin[0]-npc->v.origin[0]<40);                      /* in reach when it struck */
    /* every swing is replayable: the readout went to the console */
    assert(printed>0);

    /* the player's punch: watched from the button, strikes at 0.71 of the punch */
    target=npc;p->v.button0=1;tick(1);
    fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
    before=AW_CombatStats()->player_swings;
    tick(10);assert(AW_CombatStats()->player_swings==before);        /* 0.2 s: not yet */
    tick(30);assert(AW_CombatStats()->player_swings==before+1);      /* at 0.64 s: struck once */
    tick(10);assert(AW_CombatStats()->player_swings==before+1);
    /* the enemy bar: 3 s from the attempt, fading over the last 0.5 s */
    assert(aw_combat_enemy_bar(&fraction,&alpha) && alpha==1 && fraction>0 && fraction<=1);
    fields[1][0]._float=2;
    tick(120);assert(aw_combat_enemy_bar(&fraction,&alpha) && alpha<1 && alpha>0);
    tick(20);assert(!aw_combat_enemy_bar(&fraction,&alpha));
    /* ENEMY-HEALTH-BAR-62: the crosshair's ray meets nobody (a flyer or a small creature beside the crosshair); the
     * swing takes the fighter in the original's hit cone, and the bar shows its health share from that first swing */
    {int contacts=AW_CombatStats()->player_contacts,swings;const aw_fighter_t *foe=AW_CombatFighter(npc);
     target=NULL;p->v.v_angle[1]=npc->v.origin[0]<p->v.origin[0]?180:0;
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);fields[1][0]._float=2;
     assert(AW_CombatStats()->player_contacts==contacts+1);
     assert(aw_combat_enemy_bar(&fraction,&alpha) && alpha==1 && foe && fabsf(fraction-foe->health/foe->health_max)<.001f);
     tick(160);assert(!aw_combat_enemy_bar(&fraction,&alpha));       /* gone after fNPCHealthBarTime */
     /* facing away: no contact, no bar */
     p->v.v_angle[1]+=180;swings=AW_CombatStats()->player_swings;
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);fields[1][0]._float=2;
     assert(AW_CombatStats()->player_swings==swings+1 && AW_CombatStats()->player_contacts==contacts+1 && !aw_combat_enemy_bar(&fraction,&alpha));
     /* dbg combat contact off: the ray alone (the earlier rule) */
     p->v.v_angle[1]-=180;run("aw_combat_cmd contact off");
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);fields[1][0]._float=2;
     assert(AW_CombatStats()->player_contacts==contacts+1 && !aw_combat_enemy_bar(&fraction,&alpha));
     run("aw_combat_cmd contact on");p->v.v_angle[1]=0;target=npc;}
    /* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the exact mode (the default) asks the crosshair's column first (a low creature
     * under the view's ray, looked at level or down at), with the original's vertical tolerance (fCombatAngleZ 60 / 90)
     * and, while sneaking, the drawn eye's drop (view.c SNEAK_DROP: .25 of the eye's height over the feet); then the ray,
     * then the fighters' cone. Before, the column was never asked: the ray, then the cone over the fighters only. */
    {int contacts=AW_CombatStats()->player_contacts,calls=column_calls;float was_eye=p->v.view_ofs[2];
     aw_combat_pc_hit=pc_hit;pc_struck=NULL;target=NULL;column_target=npc;column_near=10;
     player_blow();
     assert(column_calls==calls+1 && column_drop==0 && fabsf(column_z-60/90.0f)<.001f && column_dead_npc==0);
     assert(pc_struck==npc && AW_CombatStats()->player_contacts==contacts);   /* in reach by the column, not the cone */
     /* the column before the ray: the actor the column is on is struck, not the one the ray meets */
     pc_struck=NULL;target=resident;player_blow();assert(pc_struck==npc && !AW_CombatFighter(resident));
     /* sneaking: the column looks from the drawn eye, lowered */
     sneaking=1;p->v.view_ofs[2]=22;pc_struck=NULL;target=NULL;player_blow();
     assert(fabsf(column_drop-.25f*(22+16.625f))<.01f && pc_struck==npc);
     sneaking=0;p->v.view_ofs[2]=was_eye;
     /* dbg combat melee cone: the Morrowind cone alone (no column, no ray); the fighter in front in reach is struck */
     run("aw_combat_cmd melee cone");
     {int k,found=0;for(k=0;k<cvar_count;k++)if(!strcmp(cvars[k]->name,"aw_combat_melee")){
          found=1;assert(!strcmp(cvars[k]->string,"0") && cvars[k]->archive && cvars[k]->value==1);}
      assert(found);}
     calls=column_calls;column_target=resident;target=resident;pc_struck=NULL;
     p->v.v_angle[1]=npc->v.origin[0]<p->v.origin[0]?180:0;player_blow();
     assert(pc_struck==npc && column_calls==calls && AW_CombatStats()->player_contacts==contacts);
     p->v.v_angle[1]+=180;pc_struck=NULL;player_blow();assert(!pc_struck);   /* facing away: nothing */
     /* Same view facing away from the fighter cone. Only the extra column sees this synthetic target. */
     column_target=target=NULL;large_target=npc;
     run("aw_combat_cmd melee exact");pc_struck=NULL;player_blow();assert(!pc_struck);
     run("aw_combat_cmd melee large");calls=column_calls;player_blow();
     assert(pc_struck==npc && column_calls==calls+2);
     column_target=npc;large_target=resident;pc_struck=NULL;calls=column_calls;player_blow();
     assert(pc_struck==npc && column_calls==calls+1);
     large_target=NULL;
     run("aw_combat_cmd melee exact");p->v.v_angle[1]=0;
     aw_combat_pc_hit=NULL;column_target=NULL;target=npc;}
    /* BEST-ATTACK-OPTION-62: off by default (the original's, 29 December 2026); a configuration from before level 6 (saved
     * while it was on by default) is switched off once; a later choice stays */
    {int i,found=0;
     for(i=0;i<cvar_count;i++)if(!strcmp(cvars[i]->name,"aw_combat_best_attack")){found=1;assert(!strcmp(cvars[i]->string,"0"));
         Cvar_SetValue("aw_combat_best_attack",1);AW_CombatDefaultsMigrate(1);assert(cvars[i]->value==0);
         Cvar_SetValue("aw_combat_best_attack",1);AW_CombatDefaultsMigrate(5);assert(cvars[i]->value==0);
         Cvar_SetValue("aw_combat_best_attack",1);AW_CombatDefaultsMigrate(6);assert(cvars[i]->value==1);
         run("aw_combat_cmd bestattack off");assert(cvars[i]->value==0);
         run("aw_combat_cmd bestattack on");assert(cvars[i]->value==1);
         assert(AW_CombatSwingChoice(NULL,NULL));
#ifdef AW_PIT_LINK
         {float forward,side;
          pit_active=1;
          assert(!AW_CombatSwingChoice(&forward,&side));
          assert(AW_CombatPlayerAttackType()==AW_CombatMovementAttack(forward,side));
          run("aw_combat_cmd bestattack off");assert(cvars[i]->value==1);
          pit_active=0;
          assert(AW_CombatSwingChoice(NULL,NULL));
          Cvar_SetValue("aw_combat_best_attack",0);
          pit_active=1;run("aw_combat_cmd bestattack on");assert(cvars[i]->value==0);
          Cvar_SetValue("aw_combat_best_attack",1);
          assert(!AW_CombatSwingChoice(NULL,NULL));
          pit_active=0;assert(AW_CombatSwingChoice(NULL,NULL));}
#endif
     }
     assert(found);}

    /* the opponent dies: result won, explore music again */
    sheet=AW_CombatFighter(npc);assert(sheet);
    ((aw_fighter_t *)sheet)->health=.01f;((aw_fighter_t *)sheet)->knocked=1;((aw_fighter_t *)sheet)->shield=0;
    aw_character.skills[AW_SK_H2H]=100;
    for(i=0;i<20 && !results[1];i++){
        p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
        fields[1][0]._float=2;tick(1);
    }
    assert(results[1]==1 && sheet->dead && npc->v.solid==SOLID_NOT);
    assert(voices[AW_VOICE_START]==1 && voices[AW_VOICE_SWING]>=1 && voices[AW_VOICE_DEATH]==1);
    assert(AW_CombatHostiles()==0 && !AW_PlayerInCombat());          /* the fight is over: calm */
    tick(2);assert(music_off==1);
    assert(npc->v.frame>=25 && npc->v.frame<31);                      /* death frames */

    /* a resident struck by the player starts a fight (its record's sheet) */
    target=resident;p->v.origin[0]=0;p->v.origin[1]=480;
    p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
    fields[1][0]._float=2;
    assert(AW_CombatFighter(resident) && !strcmp(AW_CombatFighter(resident)->name,"A Guard") && AW_CombatHostiles()==1);
    assert(column_dead_npc==1);   /* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the column passes the dead fighter by */
    tick(2);assert(music_on==2);

    /* an unreachable player: the NPC flees (runs away 1 s, never warps), re-decides after 3 s */
    {
        float x0,gap0;aw_fighter_t runner;assert(AW_CombatActorLoad("weakling",&runner));
        aw_combat_scene();npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-200;npc->v.origin[1]=p->v.origin[1];
        assert(AW_CombatEngage(npc,&runner,NULL));
        walled=1;
        for(i=0;i<3000 && !AW_CombatStats()->npc_flees;i++)tick(1);
        assert(AW_CombatStats()->npc_flees>=1 && voices[AW_VOICE_FLEE]>=1);
        walled=0;x0=npc->v.origin[0];gap0=p->v.origin[0]-x0;
        /* runs away at its own run (ACTOR-MECHANICS-USE-STATS-66: Speed 10, Athletics 5: 110 x 1.80 = 198 original units,
         * 49.5 game units a second: about 22.8 in these 25 ticks; the old fixed 200 went about 92), no warp */
        tick(25);assert(p->v.origin[0]-npc->v.origin[0]>gap0+18 && p->v.origin[0]-npc->v.origin[0]<gap0+28);
        tick(25);x0=npc->v.origin[0];tick(50);assert(npc->v.origin[0]==x0);   /* stands and watches */
        tick(200);assert(p->v.origin[0]-npc->v.origin[0]<gap0);              /* re-decided after 3 s: back in (at its own run) */
    }
    /* the player dies: result lost, the death track, no battle music switching while dead */
    {
        aw_fighter_t killer;assert(AW_CombatActorLoad("mevil molor",&killer));
        killer.skills[AW_SK_BLUNT]=255;
        p->v.health=.5f;
        aw_combat_scene();assert(AW_CombatHostiles()==0 && music_off>=2);
        npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
        assert(AW_CombatEngage(npc,&killer,NULL));                   /* the model's own frames */
        for(i=0;i<600 && !results[0];i++)tick(1);
        assert(results[0]==1 && music_death==1);
        assert(AW_CombatHostiles()==1 && !AW_PlayerInCombat());          /* dead: no longer "in a fight" */
        tick(5);assert(music_death==1);
        /* the quick retry (aw_view.c "Retry fight", an AmiWind extension): everyone back where and as the
         * fight began, the opponent still hostile; dying again plays the death track again */
        assert(AW_CombatRetryAvailable() && AW_CombatDeathMusicPlayed() && p->v.health<=0);
        {float start_x=p->v.origin[0]-20;npc->v.origin[0]+=7;p->v.origin[1]+=3;
         assert(AW_CombatRetry());
         assert(p->v.health==.5f && !AW_CombatRetryAvailable() && !AW_CombatDeathMusicPlayed() && AW_CombatHostiles()==1);
         assert(npc->v.origin[0]==start_x && p->v.origin[1]==npc->v.origin[1] && AW_CombatPlayer() && !AW_CombatPlayer()->dead);}
        assert(!AW_CombatRetry());                                   /* only after a death */
        for(i=0;i<600 && results[0]<2;i++)tick(1);
        assert(results[0]==2 && music_death==2 && AW_CombatRetryAvailable());
        AW_CombatClear();assert(!AW_CombatRetryAvailable());
    }

    /* outside fights the player's fatigue returns: 2.5 + 0.02 x 50 = 3.5 per second */
    aw_combat_scene();p->v.health=60;
    aw_character.current[2]=100;tick(50);
    assert(aw_character.current[2]>103 && aw_character.current[2]<104);

    /* Blocking (COMBAT-BLOCKING-36). aw_combat_block 1 (option, AmiWind extension): the player blocks
     * only while the block button (+aw_alt, the right mouse button) is held, and every blow is still
     * decided by the original formula; no swing while guarding. 0 (default): the original automatic block. */
    {
        aw_fighter_t shieldp,brute;char used[24];unsigned long held_blocks,free_blocks,auto_blocks;
        assert(aw_combat_buttons && aw_combat_guard_marker==AW_CombatGuarding);
        {   /* COMBAT-BLOCK-DEFAULT-62: the default is the original automatic block (aw_combat_block 0) */
            int i,found=0;
            for(i=0;i<cvar_count;i++)if(!strcmp(cvars[i]->name,"aw_combat_block")){found=1;assert(!strcmp(cvars[i]->string,"0"));}
            assert(found);
        }
        run("aw_combat_cmd block hold");              /* the held block is the option under test here */
        AW_CombatClear();aw_combat_scene();
        run("+aw_alt");assert(!AW_CombatGuarding() && aw_combat_buttons(1)==1);   /* the character: no shield */
        run("-aw_alt");
        assert(AW_CombatLoadout("sword_shield",&shieldp,used) && shieldp.shield);
        aw_combat_player_preset=&shieldp;
        run("+aw_alt");assert(AW_CombatGuarding() && aw_combat_guard_marker() && aw_combat_buttons(3)==2);  /* attack masked */
        run("-aw_alt");assert(!AW_CombatGuarding() && aw_combat_buttons(3)==3);
        {   /* FIGHT-WAITS-BLOCK-WITH-FISTS-79: the same answer without the button; bare hands and two hands on a weapon raise
             * nothing, and no swing is masked for them */
            int was=shieldp.weapon;extern int AW_CombatGuardReady(void);
            assert(AW_CombatGuardReady());
            shieldp.weapon=0;run("+aw_alt");assert(!AW_CombatGuardReady() && !AW_CombatGuarding() && aw_combat_buttons(3)==3);
            run("-aw_alt");shieldp.weapon=3;run("+aw_alt");
            assert(!AW_CombatGuardReady() && !AW_CombatGuarding() && aw_combat_buttons(3)==3);run("-aw_alt");
            shieldp.weapon=was;assert(AW_CombatGuardReady());
        }
        assert(AW_CombatActorLoad("mevil molor",&brute));
        brute.skills[AW_SK_BLUNT]=100;brute.health=brute.health_max=100000;
        p->v.health=100000;p->v.angles[1]=180;                  /* facing the attacker on -X */
        npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
        run("aw_combat_cmd seed 4242");
        /* held: blocks happen */
        assert(AW_CombatEngage(npc,&brute,NULL));run("+aw_alt");
        for(i=0;i<20000 && AW_CombatStats()->npc_swings<40;i++)tick(1);
        held_blocks=AW_CombatStats()->player_blocks;assert(AW_CombatStats()->npc_swings>=40 && held_blocks>0);
        assert(AW_CombatStats()->guards==1);
        /* not held: no block at all under the held-block rule */
        run("-aw_alt");AW_CombatClear();p->v.health=100000;
        assert(AW_CombatEngage(npc,&brute,NULL));
        for(i=0;i<20000 && AW_CombatStats()->npc_swings<40;i++)tick(1);
        free_blocks=AW_CombatStats()->player_blocks;assert(AW_CombatStats()->npc_swings>=40 && free_blocks==0);
        /* the original automatic block: blocks without the button */
        run("aw_combat_cmd block auto");AW_CombatClear();p->v.health=100000;
        assert(AW_CombatEngage(npc,&brute,NULL));
        for(i=0;i<20000 && AW_CombatStats()->npc_swings<40;i++)tick(1);
        auto_blocks=AW_CombatStats()->player_blocks;assert(auto_blocks>0);
        run("+aw_alt");assert(!AW_CombatGuarding() && aw_combat_buttons(1)==1);    /* automatic: no guard, attack free */
        run("-aw_alt");run("aw_combat_cmd block hold");
        AW_CombatClear();aw_combat_player_preset=NULL;p->v.health=60;p->v.angles[1]=0;
        printf("blocking ok: held %lu, not held %lu, automatic %lu of 40 blows\n",held_blocks,free_blocks,auto_blocks);
        /* LEVEL-UP-58: every block the player made is one Block use */
        assert(skill_uses[AW_SK_BLOCK]==(int)(held_blocks+auto_blocks));
    }

    /* Actual equipment updates preserve live vital/status state and condition. */
    {
        aw_fighter_t *live;float hp,fp;int hostiles;
        AW_CombatClear();p->v.health=60;
        assert(AW_CombatActorLoad("mevil molor",&f));
        assert(AW_CombatEngage(npc,&f,NULL));
        live=(aw_fighter_t *)AW_CombatPlayer();assert(live);
        live->health=37;live->fatigue=-5;live->knocked=2;
        live->weapon_health=67;live->shield_health=12;
        hp=live->health;fp=live->fatigue;hostiles=AW_CombatHostiles();
        aw_combat_equipment_store=test_equipment_store;
        aw_combat_equipment=test_equipment_apply;
        AW_CombatEquipmentStore();
        assert(equipment_stores==1 && equipment_saved.weapon_health==67 &&
               equipment_saved.shield_health==12);
        AW_CombatEquipmentChanged();
        assert(live->health==hp && live->fatigue==fp && live->knocked==2 &&
               AW_CombatHostiles()==hostiles && aw_combat_input_locked());
        assert(live->weapon==2 && live->shield && live->armor==12 &&
               live->weapon_health==123 && live->shield_health==45);
        /* dbg combat loadout in an Arena fight, and off with none on in the world: the fighter who is down stays down,
         * his sheet the same one (ARENA-LOADOUT-WEAPON-LOST-78) */
        arena_visit=1;run("aw_combat_cmd loadout sword_shield");run("aw_combat_cmd loadout off");arena_visit=0;
        run("aw_combat_cmd loadout off");
        assert(AW_CombatPlayer()==live && live->health==hp && live->fatigue==fp && live->knocked==2 &&
               live->weapon_health==123 && aw_combat_input_locked() && !aw_combat_player_preset);
        /* A disabled combat simulation must not retain its movement lock:
         * recovery is suspended while the raw cvar is off. */
        Cvar_SetValue("aw_combat",0);
        assert(!aw_combat_input_locked());
        Cvar_SetValue("aw_combat",1);
        assert(aw_combat_input_locked());
        aw_combat_equipment_store=NULL;aw_combat_equipment=NULL;
        AW_CombatClear();
    }
    /* MAGIC-PARALYZE-DOES-NOT-HOLD-72: a Paralyze magnitude above 0 on the living player locks his input as a knockdown
     * does (no move, jump, attack, cast or impulse; aw_intro.c), outside a fight and with the fight layer off too
     * (OpenMW 0.53 actors.cpp 1719 skipAnim); never in god mode (creaturestats.cpp isParalyzed), never on another
     * actor's Paralyze, never dead; the lock goes with the effect. Before the change only a knockdown locked it. */
    {
        float was_health=p->v.health;int was_flags=(int)p->v.flags;
        AW_CombatClear();p->v.health=60;paralyzed_edict=p;paralyze_magnitude=0;paralyze_asks=0;
        aw_combat_effect_magnitude=test_paralyze;
        assert(!aw_combat_input_locked() && !AW_CombatPlayerParalyzed() && paralyze_asks>0);
        paralyze_magnitude=1;assert(aw_combat_input_locked() && AW_CombatPlayerParalyzed());
        Cvar_SetValue("aw_combat",0);assert(aw_combat_input_locked());Cvar_SetValue("aw_combat",1);
        p->v.flags=(float)(was_flags|FL_GODMODE);assert(!aw_combat_input_locked() && !AW_CombatPlayerParalyzed());
        p->v.flags=(float)was_flags;assert(aw_combat_input_locked());
        paralyzed_edict=npc;assert(!aw_combat_input_locked());paralyzed_edict=p;
        p->v.health=0;assert(!AW_CombatPlayerParalyzed());p->v.health=60;
        paralyze_magnitude=0;assert(!aw_combat_input_locked());
        paralyze_magnitude=1;aw_combat_effect_magnitude=NULL;assert(!aw_combat_input_locked());
        paralyze_magnitude=0;paralyzed_edict=NULL;p->v.health=was_health;
    }
    /* COMBAT-DEAD-ACTOR-RELOAD-59: a killed actor's saved death applied on a scene load (aw_actors.c ApplyLoaded,
     * "chim actors kill") takes a combat slot only to hold the corpse: no "attacks" line, no encounter, no weapon
     * drawn, no battle cry, never counted as a hostile. */
    {int was_printed,was_shown,was_start;float h=-1;
     AW_CombatClear();run("aw_combat_cmd readout on");
     was_printed=printed;was_shown=items_shown;was_start=voices[AW_VOICE_START];
     assert(AW_CombatTestEngage(resident,1));
     assert(printed==was_printed && items_shown==was_shown && voices[AW_VOICE_START]==was_start);
     assert(AW_CombatSlotState(resident,&h)==2 && h==0 && AW_CombatHostiles()==0 && !AW_PlayerInCombat());
     AW_CombatClear();
     /* a living engage still announces itself */
     assert(AW_CombatTestEngage(resident,0));
     assert(printed==was_printed+1 && items_shown==was_shown+1 && voices[AW_VOICE_START]==was_start+1);
     assert(AW_CombatSlotState(resident,NULL)==1 && AW_CombatHostiles()==1);
     AW_CombatClear();}
    /* ESSENTIAL-DEATH-60: a death shows the game's own sKilledEssential text (view/settings.txt) only for a record with
     * the essential flag (AWR_ESSENTIAL 2); the record flags come from the actor table, the words from the file */
    {int shown_before;char sub[96];
     sprintf(sub,"%s/view",dir);mkdir(sub,0700);
     write_file("view/settings.txt","AWVS1\nfVanityDelay 30\nsKilledEssential Test essential words\\none line.\n");
     AW_CombatClear();guard_flags=0;shown_before=boxes;
     assert(AW_CombatTestEngage(resident,1));
     assert(boxes==shown_before);                                   /* an ordinary record: no box */
     AW_CombatClear();guard_flags=2;                                /* essential */
     assert(AW_CombatTestEngage(resident,1));
     assert(boxes==shown_before+1 && !strcmp(box_text,"Test essential words one line."));
     /* ESSENTIAL-DEATH-MESSAGE-66: a death of the actor record alone (a script, a spell, a fall) shows it too, once per
      * death: the record's report of the same reference right after is not a second box; another reference's is */
     AW_CombatEssentialKilled(4242,"Caius");assert(boxes==shown_before+2 && !strcmp(box_text,"Test essential words one line."));
     AW_CombatEssentialKilled(4242,"Caius");assert(boxes==shown_before+2);
     AW_CombatEssentialKilled(4243,NULL);assert(boxes==shown_before+3);
     /* OUTDOOR-DEAD-BODY-GONE-66: a saved death laid down again (a room's, the home map's or a joining cell's body) is
      * the same corpse but no new death: no box, even long after the last one */
     AW_CombatClear();guard_flags=2;realtime+=100;
     assert(AW_CombatLayCorpse(resident));
     assert(boxes==shown_before+3 && AW_CombatSlotState(resident,NULL)==2);
     {int essential=0;assert(AW_CombatEssentialRecord("a guard",&essential) && essential);
      guard_flags=0;assert(AW_CombatEssentialRecord("a guard",&essential) && !essential);
      assert(!AW_CombatEssentialRecord("nobody",&essential) && !essential);}
     guard_flags=0;AW_CombatClear();}
    /* MUSIC-DEATH-TRACK-RANDOM-60: an area change mid-fight. The new map's settle frames and the signon frames see the
     * fresh client edict at health 0 and the old map's slots: no death, no death track; play goes on once spawned. */
    {int deaths=music_death;
     AW_CombatClear();p->v.health=60;p->v.button0=0;
     assert(AW_CombatActorLoad("mevil molor",&f) && AW_CombatEngage(npc,&f,NULL));
     tick(2);assert(AW_PlayerInCombat());
     client.spawned=0;p->v.health=0;                             /* settle frames / before Host_Spawn_f */
     tick(3);assert(music_death==deaths && !AW_CombatDeathMusicPlayed() && results[0]==2);
     client.active=0;tick(2);assert(music_death==deaths);       /* before "connect local" */
     aw_combat_scene();client.active=client.spawned=1;p->v.health=60;   /* the scene set-up, the health back */
     tick(3);assert(music_death==deaths && !AW_CombatDeathMusicPlayed());
     AW_CombatClear();}
    /* CREATURE-COMBAT-FRAMES-MISSING-61: a fighter laid out on the model it wore at the engage (the walker's 38-frame
     * mover) and then put back on a smaller model (its 16-frame standing one) plays only frames that model has */
    {static model_t standing;int seen=0,top=-1;
     AW_CombatClear();p->v.health=60;p->v.button0=0;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-200;npc->v.origin[1]=p->v.origin[1];
     assert(AW_CombatActorLoad("mevil molor",&f));
     assert(AW_CombatEngage(npc,&f,"idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 knock:21:4:0.6667 death:25:6:0.3333"));
     tick(2);
     standing.numframes=16;sv.models[2]=&standing;npc->v.modelindex=2;   /* the mover taken off under the fight */
     for(i=0;i<400;i++){tick(1);seen++;if(npc->v.frame>top)top=(int)npc->v.frame;assert(npc->v.frame>=0 && npc->v.frame<16);}
     assert(seen==400 && top>=0);
     npc->v.modelindex=1;sv.models[2]=NULL;AW_CombatClear();}
    /* HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65: a fighter whose creature record can move by no means (the Heart of Lorkhan)
     * stays where it stands 200 units off for 10 s; the same fighter able to walk closes in */
    {float x0;
     AW_CombatClear();p->v.health=60;p->v.button0=0;stationary=1;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-200;npc->v.origin[1]=p->v.origin[1];x0=npc->v.origin[0];
     assert(AW_CombatActorLoad("mevil molor",&f) && AW_CombatEngage(npc,&f,NULL));
     tick(500);assert(npc->v.origin[0]==x0 && npc->v.origin[1]==p->v.origin[1]);
     AW_CombatClear();stationary=0;
     assert(AW_CombatEngage(npc,&f,NULL));tick(100);assert(npc->v.origin[0]>x0+50);
     AW_CombatClear();printf("stationary fighter ok: stayed at %.0f, the walker moved\n",(double)x0);}
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight never enters combat (OpenMW 0.51 combat.cpp
     * isAggressionCapable: an actor that cannot move is never aggressive; aicombat.cpp: no actions for a totally static
     * creature). The Heart of Lorkhan's record (a creature, Fight 0, every attack value 0, no movement, 1000 health),
     * struck by the player standing in its reach: it takes a slot only for the blows (the health bar, HitOnMe) and
     * fights no one: no hostile, no battle music, no battle cry, no target, no swing (its sound, its attack, its
     * readout), no push on the player, no knock. With its script's SetHealth 5000 every frame (heart_script_frames: the
     * script host writes the record's health and base back to the slot's sheet) it stays alive and its bar full under
     * every blow. The engine before ran the whole attack cycle on it: a hostile that swung at the player in reach. */
    {edict_t saved=*resident,*was_target=target;eval_t was_id=fields[3][3];vec3_t was_at;aw_fighter_t heart,other;
     const aw_fighter_t *hf;int k,was_start,was_music,was_swings,was_sounds,was_player_swings,was_printed,was_shown,pl;
     float was_readout=0,was_dice=1;
     for(k=0;k<cvar_count;k++){
         if(!strcmp(cvars[k]->name,"aw_combat_readout"))was_readout=cvars[k]->value;
         if(!strcmp(cvars[k]->name,"aw_combat_dice"))was_dice=cvars[k]->value;
     }
     VectorCopy(p->v.origin,was_at);
     AW_CombatClear();p->v.health=60;p->v.button0=0;stationary=1;run("aw_combat_cmd readout on");
     run("aw_combat_cmd dice off");                      /* every blow in reach lands: the blows are certain */
     assert(AW_CombatActorLoad("heart_akulakhan",&heart) && heart.creature==1 && !heart.fight && !heart.weapon);
     assert(heart.health_max==1000 && !heart.damage[0][1] && !heart.damage[2][1]);
     /* the rule: a creature with no weapon, every attack 0, and Fight 0 or no movement. A creature that cannot move
      * but has attack values (the Kwama Queens) still strikes; a person (hand to hand) is never such an actor */
     if(AW_CombatCannotFight){
         assert(AW_CombatCannotFight(&heart,1) && AW_CombatCannotFight(&heart,0));
         assert(AW_CombatActorLoad("daedroth",&other) && !AW_CombatCannotFight(&other,1) && !AW_CombatCannotFight(&other,0));
         other.fight=0;assert(!AW_CombatCannotFight(&other,1));                 /* still: its attacks strike */
         memset(other.damage,0,sizeof(other.damage));other.fight=90;
         assert(AW_CombatCannotFight(&other,1) && !AW_CombatCannotFight(&other,0));
         assert(AW_CombatActorLoad("mevil molor",&other) && !other.creature && !AW_CombatCannotFight(&other,1));
         heart.weapon=4;assert(!AW_CombatCannotFight(&heart,1));heart.weapon=0;
     }
     /* the Heart 30 units in front of the player, struck */
     fields[3][3].string=add_string("heart_akulakhan");resident->v.netname=add_string("Heart of Lorkhan");
     resident->v.solid=SOLID_BBOX;resident->v.origin[0]=p->v.origin[0]=0;p->v.origin[1]=470;resident->v.origin[1]=500;
     target=resident;
     was_start=voices[AW_VOICE_START];was_music=music_on;was_swings=AW_CombatStats()->npc_swings;
     was_player_swings=AW_CombatStats()->player_swings;
     heart_blow(resident);
     hf=AW_CombatFighter(resident);
     assert(hf && AW_CombatSlotState(resident,NULL)==1 && AW_CombatStats()->player_swings==was_player_swings+1);
     assert(AW_CombatHostiles()==0 && !AW_PlayerInCombat());                 /* it does not fight the player */
     assert(!AW_CombatTargetOf(resident,&pl) && !pl);                        /* and no one else */
     assert(voices[AW_VOICE_START]==was_start && music_on==was_music);       /* no battle cry, no battle music */
     if(AW_CombatPassives)assert(AW_CombatPassives()==1);
     /* ten seconds in its reach: no swing, no sound of one, no blow on the player, no step; it stands on its idle */
     was_sounds=sounds;
     heart_script_frames(resident,500);
     assert(AW_CombatStats()->npc_swings==was_swings && sounds==was_sounds && p->v.health==60);
     assert(resident->v.origin[0]==0 && resident->v.origin[1]==500 && p->v.origin[1]==470);
     assert(AW_CombatHostiles()==0 && music_on==was_music && voices[AW_VOICE_START]==was_start);
     /* ten more blows under its script: alive, at the script's 5000 of 5000, its bar full; never down */
     for(k=0;k<10;k++){
         float fraction,alpha;
         heart_blow(resident);hf=AW_CombatFighter(resident);
         assert(hf && !hf->dead && !hf->knocked && hf->health==5000 && hf->health_max==5000);
         assert(aw_combat_enemy_bar(&fraction,&alpha) && fraction>.98f);
     }
     assert(AW_CombatStats()->player_swings==was_player_swings+11 && AW_CombatStats()->npc_swings==was_swings);
     assert(AW_CombatSlotState(resident,NULL)==1 && AW_CombatHostiles()==0 && p->v.health==60);
     /* the same blow without its script's frame lands (the blows above were real, the script held the health) */
     {float h=hf->health,fa=hf->fatigue;
      p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
      fields[1][0]._float=2;hf=AW_CombatFighter(resident);
      assert(hf && (hf->health<h || hf->fatigue<fa) && !hf->knocked);}
     /* a direct engage (the console's chim actors fight) takes it in the same way, with one console line */
     AW_CombatClear();was_printed=printed;was_shown=items_shown;
     assert(AW_CombatTestEngage(resident,0));
     assert(printed==was_printed+1 && items_shown==was_shown+1 && voices[AW_VOICE_START]==was_start);
     assert(AW_CombatSlotState(resident,NULL)==1 && AW_CombatHostiles()==0 && !AW_PlayerInCombat());
     tick(200);assert(AW_CombatStats()->npc_swings==was_swings && p->v.health==60);
     /* the same record able to walk, with Fight 0 and no attack, still cannot fight */
     AW_CombatClear();stationary=0;
     assert(AW_CombatTestEngage(resident,0) && AW_CombatHostiles()==0);
     AW_CombatClear();Cvar_SetValue("aw_combat_dice",was_dice);Cvar_SetValue("aw_combat_readout",was_readout);
     *resident=saved;fields[3][3]=was_id;target=was_target;VectorCopy(was_at,p->v.origin);
     printf("cannot-fight actor ok: struck 12 times, no hostile, no swing, held at its script's health\n");}
    /* HEART-TAKES-NO-BLOW-75: the Heart of Lorkhan in no fight, 30 units in front of the player, while the crosshair's
     * column and ray take no one (as while the player does not walk: aw_scene.c refuses the aim in noclip): the blow
     * finds it by the hit cone, as the original's getHitContact asks every actor in range, and it takes the blow (a
     * slot that only takes the blows). Before, the cone asked the fighters alone; the Heart, which never starts a fight,
     * was in none, so the swing met no one. Facing away it is not struck; a guard in no fight in the same place, and the
     * Heart's record able to walk, are still left to the aim (the cone takes neither). */
    {edict_t saved=*resident,*was_target=target,*was_column=column_target;eval_t was_id=fields[3][3];vec3_t was_at;
     int k,was_contacts;float was_dice=1,was_yaw=p->v.v_angle[1];
     for(k=0;k<cvar_count;k++)if(!strcmp(cvars[k]->name,"aw_combat_dice"))was_dice=cvars[k]->value;
     VectorCopy(p->v.origin,was_at);
     AW_CombatClear();p->v.health=60;p->v.button0=0;stationary=1;run("aw_combat_cmd dice off");
     aw_combat_pc_hit=pc_hit;pc_struck=NULL;target=NULL;column_target=NULL;
     fields[3][3].string=add_string("heart_akulakhan");resident->v.netname=add_string("Heart of Lorkhan");
     resident->v.solid=SOLID_BBOX;resident->v.origin[0]=p->v.origin[0]=0;p->v.origin[1]=470;resident->v.origin[1]=500;
     p->v.v_angle[1]=90;                                                     /* facing +y: the Heart in front */
     assert(!AW_CombatFighter(resident));
     was_contacts=AW_CombatStats()->player_contacts;
     heart_blow(resident);
     assert(pc_struck==resident && AW_CombatFighter(resident) && AW_CombatSlotState(resident,NULL)==1);
     assert(AW_CombatStats()->player_contacts==was_contacts+1 && AW_CombatHostiles()==0 && !AW_PlayerInCombat());
     /* facing away: no one */
     AW_CombatClear();pc_struck=NULL;p->v.v_angle[1]=270;heart_blow(resident);
     assert(!pc_struck && !AW_CombatFighter(resident) && AW_CombatStats()->player_contacts==was_contacts+1);
     /* the same record able to walk: the aim's, not the cone's */
     AW_CombatClear();pc_struck=NULL;p->v.v_angle[1]=90;stationary=0;heart_blow(resident);
     assert(!pc_struck && !AW_CombatFighter(resident));
     /* a guard in no fight, still, in the same place: the aim's, not the cone's */
     AW_CombatClear();stationary=1;fields[3][3]=was_id;resident->v.netname=saved.v.netname;pc_struck=NULL;
     player_blow();
     assert(!pc_struck && !AW_CombatFighter(resident) && AW_CombatStats()->player_contacts==was_contacts+1);
     AW_CombatClear();stationary=0;aw_combat_pc_hit=NULL;Cvar_SetValue("aw_combat_dice",was_dice);
     *resident=saved;fields[3][3]=was_id;target=was_target;column_target=was_column;
     VectorCopy(was_at,p->v.origin);p->v.v_angle[1]=was_yaw;
     printf("passive still actor ok: struck by the hit cone in no fight; facing away, able to walk or a guard: not\n");}
    /* DAGOTH-UR-NO-ANIMATIONS-65: a skeletal fighter (Dagoth Ur's table layout from tools/creature_tables.py, with
     * its spellcast group) plays its own run, attack and cast frames, not the idle's; without a cast group the cast
     * stands on the idle */
    {static aw_anim_t a;int base=-1,count=-1;
     static const char dagoth[]="idle:30:8:0.1250 walk:116:9:0.1289:46.59 run:133:8:0.1289:75.75 "
         "attack:96:8:0.1250:0.400 hit:249:5:0.1467 death:320:11:0.1333 cast:141:12:0.1250 @attack:2:roar";
     assert(AW_AnimParse(&a,dagoth,400) && a.from_layout && a.g[AW_ANIM_CAST].present);
     anim_layout=&a;AW_CombatClear();p->v.health=60;p->v.button0=0;
     assert(AW_CombatActorLoad("mevil molor",&f) && AW_CombatEngage(npc,&f,NULL));
     assert(AW_CombatGroupFrames(npc,"run",&base,&count) && base==133 && count==8);
     assert(AW_CombatGroupFrames(npc,"attack",&base,&count) && base==96 && count==8);
     assert(AW_CombatGroupFrames(npc,"cast",&base,&count) && base==141 && count==12);
     assert(AW_CombatGroupFrames(npc,"idle",&base,&count) && base==30 && count==8);
     assert(!AW_CombatGroupFrames(npc,"swim",&base,&count) && !AW_CombatGroupFrames(resident,"run",&base,&count));
     AW_CombatClear();
     assert(AW_AnimParse(&a,"idle:30:8:0.1250 run:133:8:0.1289:75.75 attack:96:8:0.1250:0.400",400));
     assert(AW_CombatEngage(npc,&f,NULL) && AW_CombatGroupFrames(npc,"cast",&base,&count) && base==30 && count==8);
     AW_CombatClear();anim_layout=NULL;printf("skeletal fighter groups ok: run, attack and cast found\n");}
    /* CORPSE-SINKS-INTO-GROUND-70: a dead fighter's body rests where its death's fall takes it. The rest hook (the
     * engine's aw_corpse_rest.c walks the drawn root's place over the world) is asked from where the actor fell, once
     * per drawn death frame and once more when the death has played, and its origin is taken: here the hook answers
     * the ground 7.5 units over where it fell (the slope of the maintainer's assassin). Before, nothing moved a body: it
     * lay at the height it fell, 7.5 units under that ground. dbg combat bodyrest off is that earlier method; an answer
     * of -1 (its model not in the cache now) is asked again in the next frame; the stand-in that rolls a model without
     * death frames over is never asked. */
    {static aw_anim_t a;vec3_t fell;int asks,frames=model.numframes;
     static const char assassin[]="idle:0:21:0.1270 run:1164:7:0.1333:55.71 hit:689:8:0.1250 knock:806:21:0.1270 "
         "death:735:14:0.1282 attack:2340:8:0.1253:0.714";
     assert(AW_AnimParse(&a,assassin,2932) && a.from_layout && a.g[AW_ANIM_DEATH].present);
     anim_layout=&a;model.numframes=2932;AW_CombatClear();p->v.health=60;p->v.button0=0;
     aw_combat_body_rest=test_body_rest;rest_asks=0;rest_answer=1;rest_lift=7.5f;
     VectorCopy(resident->v.origin,fell);
     assert(AW_CombatTestEngage(resident,1) && AW_CombatSlotState(resident,NULL)==2);
     tick(2);assert(rest_asks>=1 && rest_first==735 && VectorCompare(rest_seen,fell));
     tick(150);       /* 14 frames of 0.1282 s, and the end */
     assert(rest_asks>=14 && rest_asks<=16);
     assert(resident->v.origin[2]==fell[2]+7.5f && resident->v.origin[0]==fell[0] && resident->v.origin[1]==fell[1]);
     asks=rest_asks;tick(50);assert(rest_asks==asks);                  /* rested: never asked again */
     /* v0.0.76: laid along the ground as far as the death has played: upright at its first frame, whole at the end;
      * none for an actor that is no dead fighter */
     assert(tilt_first>=0 && tilt_first<.2f && tilt_last==1 && AW_CombatBodyTilt(npc)==-1);
     {float base[3];int first=-1,kind=-2,on=-1;
      assert(AW_CombatBodyRestRecord(resident,base,&first,&kind,&on) && VectorCompare(base,fell) && first==735 &&
             kind==1 && on==1);
      assert(!AW_CombatBodyRestRecord(npc,base,&first,&kind,&on) && on==1);}   /* no fight, no record */
     /* the earlier method: the body stays at the height it fell */
     VectorCopy(fell,resident->v.origin);AW_CombatClear();run("aw_combat_cmd bodyrest off");
     assert(AW_CombatTestEngage(resident,1));tick(150);
     assert(rest_asks==asks && VectorCompare(resident->v.origin,fell));
     run("aw_combat_cmd bodyrest on");
     /* dbg combat bodytilt off: still rested, never laid along the ground (the hook is told -1) */
     VectorCopy(fell,resident->v.origin);AW_CombatClear();run("aw_combat_cmd bodytilt off");tilt_first=tilt_last=-2;
     assert(AW_CombatTestEngage(resident,1));tick(150);
     assert(rest_asks>asks && tilt_first==-1 && tilt_last==-1 && resident->v.origin[2]==fell[2]+7.5f);
     run("aw_combat_cmd bodytilt on");asks=rest_asks;
     /* not now: asked again next frame, the origin untouched, then taken */
     VectorCopy(fell,resident->v.origin);AW_CombatClear();rest_answer=-1;asks=rest_asks;
     assert(AW_CombatTestEngage(resident,1));tick(5);
     assert(rest_asks==asks+5 && VectorCompare(resident->v.origin,fell));
     rest_answer=1;tick(150);assert(resident->v.origin[2]==fell[2]+7.5f);
     /* the stand-in (a model without death frames rolled over): never asked */
     VectorCopy(fell,resident->v.origin);AW_CombatClear();anim_layout=NULL;model.numframes=frames;asks=rest_asks;
     assert(AW_CombatTestEngage(resident,1));tick(150);assert(rest_asks==asks);
     /* no hook (the earlier engine): nothing moves */
     VectorCopy(fell,resident->v.origin);resident->v.angles[2]=0;AW_CombatClear();aw_combat_body_rest=NULL;
     anim_layout=&a;model.numframes=2932;
     assert(AW_CombatTestEngage(resident,1));tick(150);assert(VectorCompare(resident->v.origin,fell));
     AW_CombatClear();anim_layout=NULL;model.numframes=frames;VectorCopy(fell,resident->v.origin);
     printf("body rest ok: asked %d times, rested %.1f over where it fell\n",rest_asks,(double)rest_lift);}
    /* ACTOR-ATTACK-ONE-CLOCK-69: a swing's clock is asked once at its start. Without an answer (a baked actor) the
     * layout's attack group times it as before (attack:10:8:0.1500:0.667, 1.2 s over the weapon's speed 1.25, the blow
     * at 0.667 of it); with the table's answer (here 1 s, the blow at 0.5: a one-handed thrust's own keys) the swing
     * lasts that time over the speed, its blow lands at that share and the chase comes back at its end. Fails on the
     * code before: every swing ran on the layout's group whatever the table said. */
    {int k,asks,swings,run_no;float q,sec,hit,started,struck,ended;
     assert(AW_CombatSwingClock);
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
         assert(AW_CombatActorLoad("mevil molor",&f) && f.weapon);f.speed=1.25f;
         table_seconds=run_no?1.f:0;table_hit=.5f;asks=table_asks;
         assert(AW_CombatEngage(npc,&f,"idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                                       "knock:21:4:0.6667 death:25:6:0.3333"));
         assert(!AW_CombatSwingClock(npc,&sec,&hit,&q));                 /* no swing yet */
         for(k=0;k<400 && !AW_CombatSwingClock(npc,&sec,&hit,&q);k++)tick(1);
         started=(float)sv.time;swings=AW_CombatStats()->npc_swings;
         assert(q>=0 && q<.001f && table_asks==asks+1 && table_attack==AW_CombatAttackType(npc));
         for(k=0;k<400 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
         struck=(float)sv.time;
         for(k=0;k<400 && AW_CombatSwingClock(npc,&sec,&hit,&q) && q>=0;k++)tick(1);
         ended=(float)sv.time;
         assert(AW_CombatSwingClock(npc,&sec,&hit,&q)==(run_no?2:1) && q<0);   /* the last swing's clock is kept */
         if(run_no)assert(fabsf(sec-.8f)<1e-4f && hit==.5f);
         else assert(fabsf(sec-1.2f/1.25f)<1e-4f && fabsf(hit-.667f)<1e-4f);
         assert(fabsf(struck-started-sec*hit)<=.021f && fabsf(ended-started-sec)<=.021f);
         assert(table_asks==asks+1);                                       /* once a swing, nothing in between */
         printf("swing clock ok (%s): %.3f s, the blow after %.3f s, the chase again after %.3f s\n",
                run_no?"the table's keys":"the layout's group",(double)sec,(double)(struck-started),(double)(ended-started));
     }
     assert(!AW_CombatSwingClock(resident,&sec,&hit,&q));
     AW_CombatClear();table_seconds=0;p->v.health=60;}
    /* ACTOR-ATTACK-ONE-CLOCK-69: a hit recovery's time is asked once, at its start. Without an answer the layout's hit
     * group times it (hit:18:3:0.3333, 1 s); with the table's answer (0.6 s, a shorter hitN) it lasts that and the
     * chase comes back at its end (by the think, every 0.1 s). Fails on the code before: every hit lasted hit1's
     * length. The fighter swings once (a cooldown of 100 s after it) and every blow in reach lands (dice off). */
    {int k,run_no,asks=0;float sec,q,started,ended;
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333";
     assert(AW_CombatHitClock);
     Cvar_SetValue("aw_combat_dice",0);aw_combat_settings.fCombatDelayNPC=100;
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.v_angle[1]=180;target=npc;
         assert(AW_CombatActorLoad("mevil molor",&f));f.health=f.health_max=100000;
         hit_seconds=run_no?.6f:0;
         assert(AW_CombatEngage(npc,&f,layout));
         assert(!AW_CombatHitClock(npc,&sec,&q));                       /* no hit yet */
         for(k=0;k<20;k++){
             asks=hit_asks;
             p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
             for(i=0;i<50 && hit_asks==asks;i++)tick(1);
             fields[1][0]._float=2;
             if(hit_asks!=asks)break;
             tick(1);
         }
         assert(hit_asks==asks+1);started=(float)sv.time;               /* the tick the blow landed in */
         assert(AW_CombatHitClock(npc,&sec,&q)==(run_no?2:1) && q>=0 && q<.05f);
         for(i=0;i<200 && AW_CombatHitClock(npc,&sec,&q) && q>=0;i++)tick(1);
         ended=(float)sv.time;
         assert(AW_CombatHitClock(npc,&sec,&q)==(run_no?2:1) && q<0);   /* the last hit's clock is kept */
         if(run_no)assert(fabsf(sec-.6f)<1e-4f);else assert(fabsf(sec-3*.3333f)<1e-3f);
         assert(ended-started>=sec-.021f && ended-started<=sec+.121f && hit_asks==asks+1);
         printf("hit clock ok (%s): %.3f s, the chase again after %.3f s\n",run_no?"the table's hitN":"the layout's group",
                (double)sec,(double)(ended-started));
     }
     assert(!AW_CombatHitClock(resident,&sec,&q));
     AW_CombatClear();hit_seconds=0;Cvar_SetValue("aw_combat_dice",1);aw_combat_settings.fCombatDelayNPC=.1f;p->v.health=60;}
    /* KEEP, the AmiWind miss style (aw_combat_miss; docs/COMBAT.md, ANIMATION.md "Block and dodge"): a failed attack
     * roll shows the defender's block or sidestep. Its default is 1, and with it the player's miss at a fighter standing
     * in its chase plays the block group (a one-handed weapon and a shield facing the blow) or a dodge group; with 0
     * neither. Every change to the fight's rules and timings keeps this (the attack clock above included). */
    {int k,run_no,misses,swings,frame,found=0,skill=aw_character.skills[AW_SK_H2H];aw_fighter_t *foe;
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333 block:31:4:0.3333 dodgel:35:3:0.2000 dodger:38:3:0.2000";
     for(k=0;k<cvar_count;k++)if(!strcmp(cvars[k]->name,"aw_combat_miss")){
         found=1;assert(!strcmp(cvars[k]->string,"1") && cvars[k]->value==1);}
     assert(found);
     model.numframes=48;aw_combat_settings.fCombatDelayNPC=100;
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.v_angle[1]=180;target=npc;
         assert(AW_CombatActorLoad("mevil molor",&f));
         assert(AW_CombatEngage(npc,&f,layout));
         swings=AW_CombatStats()->npc_swings;
         for(k=0;k<400 && AW_CombatStats()->npc_swings==swings;k++)tick(1);   /* its one swing */
         tick(100);                                                          /* then it stands in its chase */
         /* the player's roll always fails: no skill against the fighter's best evasion (about 15 against 95) */
         foe=(aw_fighter_t *)AW_CombatFighter(npc);assert(foe);
         foe->attributes[AW_AGI]=foe->attributes[AW_LUC]=255;foe->aware=1;aw_character.skills[AW_SK_H2H]=0;
         Cvar_SetValue("aw_combat_miss",run_no?0:1);misses=AW_CombatStats()->player_misses;
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
         for(k=0;k<50 && AW_CombatStats()->player_misses==misses;k++)tick(1);
         fields[1][0]._float=2;
         assert(AW_CombatStats()->player_misses==misses+1 && !AW_CombatStats()->npc_blocks);
         tick(2);frame=(int)npc->v.frame;
         printf("miss style %d: the missed fighter shows frame %d (%s)\n",run_no?0:1,frame,
                frame>=31 && frame<35?"its block":frame>=35 && frame<41?"its sidestep":"neither");
         if(run_no)assert(frame<31);else assert(frame>=31 && frame<41);
     }
     Cvar_SetValue("aw_combat_miss",1);aw_combat_settings.fCombatDelayNPC=.1f;model.numframes=31;AW_CombatClear();
     aw_character.skills[AW_SK_H2H]=(unsigned char)skill;p->v.health=60;}
    /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the set is spawned at the engage and held out of the hand (its models off the
     * send) while the kit plays the draw, until its attach key, at most 3 s; no swing starts under the draw; when the
     * fight ends for a resident whose put-away the kit plays, its set stays on the hand and follows it until the detach
     * key, at most 2 s, or until the actor is hidden; without that put-away it goes at once, as before. Fails on the
     * code before: no hold, no put-away (the weak functions are missing). */
    {int k,swings,hidden,moved,updates;
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333";
     assert(AW_CombatItemsInHand && AW_CombatSheathed);
     items_fake=1;
     AW_CombatClear();aw_combat_scene();p->v.health=100000;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
     assert(AW_CombatActorLoad("mevil molor",&f));
     assert(AW_CombatEngage(npc,&f,layout) && item_edicts[0].v.modelindex==5 && item_edicts[1].v.modelindex==6);
     /* the draw starts (the kit, at its first send): out of the hand, and no swing under it, however long it plays */
     AW_CombatItemsInHand(npc,0);assert(!item_edicts[0].v.modelindex && !item_edicts[1].v.modelindex);
     kit_drawing=1;swings=AW_CombatStats()->npc_swings;tick(50);
     assert(AW_CombatStats()->npc_swings==swings && !item_edicts[0].v.modelindex);
     /* its attach key: in the hand; the draw over: the swing comes */
     AW_CombatItemsInHand(npc,1);assert(item_edicts[0].v.modelindex==5 && item_edicts[1].v.modelindex==6);
     kit_drawing=0;for(k=0;k<200 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
     assert(AW_CombatStats()->npc_swings==swings+1);
     /* a draw the kit stops driving: in the hand after at most 3 s */
     AW_CombatItemsInHand(npc,0);tick(140);assert(!item_edicts[0].v.modelindex);
     tick(20);assert(item_edicts[0].v.modelindex==5 && item_edicts[1].v.modelindex==6);
     /* the fight ends (StopCombat) for a resident whose put-away the kit plays: its set stays on its hand and follows
      * it; the detach key takes it */
     kit_sheathes=1;hidden=items_hidden;moved=moved_sets;
     assert(AW_CombatActorEnd(npc) && items_hidden==hidden && moved_sets==moved+1);
     updates=item_updates;tick(5);assert(item_updates>updates && items_hidden==hidden);
     AW_CombatSheathed(npc);assert(items_hidden==hidden+1);
     /* ... or the time limit */
     assert(AW_CombatEngage(npc,&f,layout));hidden=items_hidden;
     assert(AW_CombatActorEnd(npc) && items_hidden==hidden);
     tick(90);assert(items_hidden==hidden);tick(20);assert(items_hidden==hidden+1);
     /* ... or the actor hidden (a Disable after its StopCombat), at once */
     assert(AW_CombatEngage(npc,&f,layout));hidden=items_hidden;assert(AW_CombatActorEnd(npc) && items_hidden==hidden);
     npc->v.modelindex=0;tick(1);assert(items_hidden==hidden+1);npc->v.modelindex=1;
     /* without the kit's put-away (a baked actor, the kit off) at once, as before; a set still out of the hand too */
     kit_sheathes=0;assert(AW_CombatEngage(npc,&f,layout));hidden=items_hidden;
     assert(AW_CombatActorEnd(npc) && items_hidden==hidden+1);
     kit_sheathes=1;assert(AW_CombatEngage(npc,&f,layout));AW_CombatItemsInHand(npc,0);hidden=items_hidden;
     assert(AW_CombatActorEnd(npc) && items_hidden==hidden+1);
     printf("draw and put-away ok: held to the attach key, no swing under the draw, kept to the detach key\n");
     items_fake=kit_sheathes=0;AW_CombatClear();p->v.health=60;}
    /* commands and cost */
    run("aw_combat_cmd");run("aw_combat_cmd readout off");run("aw_combat_cmd calm");run("aw_combat_cmd off");
    assert(!AW_CombatEngage(npc,&f,NULL));
    run("aw_combat_cmd on");
    /* LEVEL-UP-58: the player's landed blows report their skill, the blows the player took the armour or Unarmored */
    {int armour=skill_uses[AW_SK_LIGHT]+skill_uses[AW_SK_MEDIUM]+skill_uses[AW_SK_HEAVY]+skill_uses[AW_SK_UNARMORED];
     assert(skill_uses[AW_SK_H2H]>0 && armour>0);
     printf("skill uses ok: hand-to-hand %ld, block %ld, armour or unarmored %ld\n",(long)skill_uses[AW_SK_H2H],
            (long)skill_uses[AW_SK_BLOCK],(long)armour);}
    /* ARMOUR-PIECE-NO-WEAR-73: every blow that does the player health damage lands on the slot its sounds' roll names
     * (OpenMW 0.53 files/data-mw/scripts/omw/combat/local.lua applyArmor 20-51): that slot's Armor skill trains (Unarmored
     * on the empty one) and the piece worn there loses condition through the inventory (aw_combat_gear_wear), one call
     * per blow, on the piece that trained; an unarmed creature's blow trains and wears nothing; a weapon the sheet shows
     * broken is put down at the next store, once. Fails on the code before: no hook, and no piece but the shield wore. */
    {aw_fighter_t g;int k,s0[4],light,medium,heavy,bare,hits,calls;float was_at[3],was_yaw;
     if(!&aw_combat_gear_wear){printf("FAIL: no gear wear hook\n");assert(!"gear wear hook missing");}
     /* the player is put back where he stood at the end: every miss slides him sideways (player_react_miss), and the
      * tests after this one place their fighters by fixed numbers */
     for(k=0;k<3;k++)was_at[k]=p->v.origin[k];
     was_yaw=p->v.angles[1];
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.angles[1]=180;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
     run("aw_combat_cmd seed 4242");
     aw_combat_equipment=test_gear_equipment;aw_combat_equipment_store=test_gear_store;aw_combat_gear_wear=test_gear_wear;
     s0[0]=skill_uses[AW_SK_LIGHT];s0[1]=skill_uses[AW_SK_MEDIUM];s0[2]=skill_uses[AW_SK_HEAVY];s0[3]=skill_uses[AW_SK_UNARMORED];
     assert(AW_CombatActorLoad("mevil molor",&g));g.health=g.health_max=100000;
     assert(AW_CombatEngage(npc,&g,NULL));AW_CombatEquipmentChanged();
     assert(AW_CombatPlayer() && AW_CombatPlayer()->hit_classes==GEAR_CLASSES);
     for(k=0;k<200000 && AW_CombatStats()->npc_hits<60;k++)tick(1);
     hits=(int)AW_CombatStats()->npc_hits;
     light=skill_uses[AW_SK_LIGHT]-s0[0];medium=skill_uses[AW_SK_MEDIUM]-s0[1];heavy=skill_uses[AW_SK_HEAVY]-s0[2];
     bare=skill_uses[AW_SK_UNARMORED]-s0[3];
     printf("armour wear: %d hits: light %d (cuirass worn %d), medium %d (helmet %d), heavy %d, unarmored %d (boots' "
            "slot worn %d); %d points\n",hits,light,gear_slots[0],medium,gear_slots[1],heavy,bare,gear_slots[3],gear_points);
     assert(hits>=60 && light+medium+heavy+bare==hits && gear_calls==light+medium+heavy && !gear_breaks);
     assert(gear_heard==gear_calls);   /* every piece worn was the piece heard (its weight class's Armor Hit) */
     assert(light==gear_slots[0] && medium==gear_slots[1] && !gear_slots[3] && !gear_slots[9]);
     assert(heavy==gear_slots[2]+gear_slots[4]+gear_slots[5]+gear_slots[6]+gear_slots[7]+gear_slots[8]);
     assert(light>0 && medium>0 && heavy>0 && bare>0 && gear_points>=gear_calls);
     /* an unarmed creature: the skill trains, nothing wears */
     AW_CombatClear();aw_combat_scene();p->v.health=100000;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
     assert(AW_CombatActorLoad("daedroth",&g) && g.creature==1 && !g.weapon);g.health=g.health_max=100000;
     calls=gear_calls;s0[0]=skill_uses[AW_SK_LIGHT]+skill_uses[AW_SK_MEDIUM]+skill_uses[AW_SK_HEAVY]+skill_uses[AW_SK_UNARMORED];
     assert(AW_CombatEngage(npc,&g,NULL));AW_CombatEquipmentChanged();
     for(k=0;k<200000 && AW_CombatStats()->npc_hits<20;k++)tick(1);
     hits=(int)AW_CombatStats()->npc_hits;
     assert(hits>=20 && gear_calls==calls &&
            skill_uses[AW_SK_LIGHT]+skill_uses[AW_SK_MEDIUM]+skill_uses[AW_SK_HEAVY]+skill_uses[AW_SK_UNARMORED]-s0[0]==hits);
     /* the weapon broken on the sheet: put down at the next store, once, and gone from the sheet */
     AW_CombatClear();aw_combat_scene();p->v.health=100000;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
     assert(AW_CombatActorLoad("mevil molor",&g));g.health=g.health_max=100000;
     assert(AW_CombatEngage(npc,&g,NULL));AW_CombatEquipmentChanged();
     assert(AW_CombatPlayer()->weapon==2 && AW_CombatPlayer()->weapon_health_max==900);
     /* (a blow on an armour piece before the next store re-reads the gear: the 0 is stored first, as the inventory keeps it) */
     ((aw_fighter_t *)AW_CombatPlayer())->weapon_health=0;
     for(k=0;k<200000 && AW_CombatStats()->npc_hits<5;k++)tick(1);
     printf("broken weapon: %ld hits, weapon slot calls %d, breaks %d, put down %d, stored %.0f\n",
            (long)AW_CombatStats()->npc_hits,gear_slots[9],gear_breaks,gear_weapon_out,gear_weapon_now);
     assert(AW_CombatStats()->npc_hits>=5 && gear_slots[9]==1 && gear_breaks==1 && gear_weapon_out);
     assert(!AW_CombatPlayer()->weapon && !AW_CombatPlayer()->weapon_health_max);
     printf("armour wear ok: each health blow trains and wears the piece it lands on; an unarmed creature wears none; "
            "a broken weapon put down once\n");
     aw_combat_equipment=NULL;aw_combat_equipment_store=NULL;aw_combat_gear_wear=NULL;gear_weapon_out=0;gear_weapon_now=900;
     printf("armour wear: the player slid %.0f, %.0f units in it (misses), put back\n",(double)(p->v.origin[0]-was_at[0]),
            (double)(p->v.origin[1]-was_at[1]));
     AW_CombatClear();aw_combat_scene();p->v.health=60;p->v.angles[1]=was_yaw;
     for(k=0;k<3;k++)p->v.origin[k]=was_at[k];}
    /* COMBAT-ACTOR-VS-ACTOR-62 (v0.0.63): two actors set against each other fight each other, not the player: each
     * targets the other, no battle music, no hostile of the player; the blows land between them (the guard's health
     * falls); the fight ends when one is dead: the other is released, and a fight with the player is untouched */
    {aw_fighter_t a,b;int fights=0,k;
     AW_CombatClear();p->v.health=60;p->v.button0=0;music_on=0;
     npc->v.solid=resident->v.solid=SOLID_BBOX;npc->v.health=resident->v.health=0;
     npc->v.origin[0]=1000;npc->v.origin[1]=0;resident->v.origin[0]=1020;resident->v.origin[1]=0;
     p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatActorLoad("a guard",&b));
     b.health=b.health_max=8;
     assert(AW_CombatEngageAgainst(npc,&a,resident,&b));
     assert(AW_CombatTargetOf(npc,&fights)==resident && !fights);
     assert(AW_CombatTargetOf(resident,&fights)==npc && !fights);
     assert(AW_CombatHostiles()==0 && !AW_PlayerInCombat());     /* no hostile of the player */
     for(k=0;k<4000 && AW_CombatActorState(resident)==1 && AW_CombatActorState(npc)==1;k++)tick(1);
     assert(AW_CombatActorState(resident)==2 || AW_CombatActorState(npc)==2);   /* one of them died of the other's blows */
     tick(2);
     assert(!AW_CombatTargetOf(npc,&fights) && !AW_CombatTargetOf(resident,&fights));
     assert(AW_CombatActorState(npc)!=1 || AW_CombatActorState(resident)!=1);  /* the survivor was released */
     assert(music_on==0);
     AW_CombatClear();
     printf("actor vs actor ok: %ld ticks\n",(long)k);}
    /* NPC-NO-SPELLCASTING-65, the cheaper version: a fighter that knows two spells reads them (list, row, effects,
     * flags, MGEF: 1 + 4 x 2 reads) once, at its first choice; the next choices (one a second) read nothing */
    {aw_fighter_t a;unsigned long at_start,stats_reads;int k;
     AW_CombatClear();p->v.health=60;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=1000;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a));
     spell_actor=1;spell_reads=0;stats_reads=AW_CombatStats()->npc_spell_reads;
     assert(AW_CombatEngage(npc,&a,NULL));
     assert(spell_reads==0);                                   /* nothing read before its first think */
     for(k=0;k<100 && spell_reads==0;k++)tick(1);
     at_start=spell_reads;
     assert(at_start==9 && AW_CombatStats()->npc_spell_reads-stats_reads==9);
     for(k=0;k<600;k++)tick(1);                                /* several more choices */
     assert(spell_reads==at_start && AW_CombatStats()->npc_spell_reads-stats_reads==9);
     AW_CombatClear();
     /* a new fight reads them again (the slot is new) */
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<100 && spell_reads==at_start;k++)tick(1);
     assert(spell_reads==2*at_start);
     AW_CombatClear();spell_actor=0;
     printf("spell cache ok: %lu reads at the fight's start, none in the next %ld ticks\n",at_start,(long)600);}
    /* NPC-CAST-MAGICKA-NOT-PAID-66: a fighter with magicka for two casts of a 10-point spell casts twice, the magicka
     * falling by the cost each time (20, 10, 0), and then cannot cast (OpenMW 0.51 worldimp.cpp startSpellCast pays at
     * the start) */
    {aw_fighter_t a;int k;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a));
     spell_actor=1;cast_paid=1;magicka=20;magicka_changes=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && magicka_changes<2;k++)tick(1);
     assert(magicka_changes==2 && magicka==0 && magicka_last==-10);   /* two casts, each paid in magicka */
     tick(2000);
     assert(magicka_changes==2 && magicka==0);                        /* none left: no third cast */
     AW_CombatClear();spell_actor=0;cast_paid=0;
     printf("cast pays magicka ok: two casts of 10, none after\n");}
    /* NPC-CAST-MAGICKA-NOT-PAID-66, the fight's sheet: a fight works on its sheet, and the game stores the sheet onto
     * the record every frame (aw_mwhost.c actors_from_fights), done here after each tick. The cast's cost comes off the
     * sheet too: 20, 10, 0 on both, two casts and no third. Charged on the record alone (the engine before), the next
     * store gave the cost back: the sheet stayed at 20 and the caster cast on without end. */
    {aw_fighter_t a;const aw_fighter_t *sheet;int k,after;vec3_t was;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;VectorCopy(p->v.origin,was);
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.magicka=20;   /* the sheet loaded from the record (aw_combat_sheet_load in the game) */
     spell_actor=1;cast_paid=1;magicka=20;magicka_changes=0;
     assert(AW_CombatEngage(npc,&a,NULL) && (sheet=AW_CombatFighter(npc))!=NULL);
     /* until the second cast, then as long again as the block above waits for a third */
     for(k=0,after=0;k<3000 && after<2000 && magicka_changes<3;k++){
         tick(1);if((sheet=AW_CombatFighter(npc))!=NULL)magicka=sheet->magicka;   /* the frame's store */
         if(magicka_changes>=2)after++;
     }
     if(magicka_changes!=2 || !sheet || sheet->magicka!=0)
         fprintf(stderr,"sheet pays magicka: %d casts, the sheet at %.0f, the record at %.0f\n",magicka_changes,
                 sheet?(double)sheet->magicka:-1.0,(double)magicka);
     assert(magicka_changes==2 && sheet && sheet->magicka==0 && magicka==0);   /* two casts, paid on the sheet */
     AW_CombatClear();spell_actor=0;cast_paid=0;VectorCopy(was,p->v.origin);
     printf("cast pays magicka on the sheet ok: two casts of 10, the sheet at 0, none in the %d ticks after\n",after);}
    /* ACTOR-RANGED-COMBAT-MISSING-66: an archer (a bow on its sheet, 3 arrows on its record) 200 units away keeps its
     * place and shoots: each shot takes one arrow off the record, flies (drawn as a shaft) and hits the player (a sure
     * Marksman); a shot that crosses nobody misses; out of arrows it closes in by hand */
    {aw_fighter_t a;int k,lines0;float x0,h0;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;x0=npc->v.origin[0];h0=p->v.health;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
     ranged_actor=1;arrows=3;removed=0;shaft_points=0;shot_player=p;
     assert(AW_CombatEngage(npc,&a,NULL));
     lines0=voices[AW_VOICE_SWING];
     /* FIGHT-WALKS-AT-ARCHER-79: with its bow it acts from afar from the fight's start on; out of arrows no more */
     assert(AW_CombatActorFromAfar && AW_CombatActorFromAfar(npc) && !AW_CombatActorFromAfar(NULL) && !AW_CombatActorFromAfar(p));
     for(k=0;k<3000 && removed<3;k++)tick(1);
     assert(AW_CombatActorFromAfar(npc));
     /* slice f (v0.0.74; startAttackIfReady 686-695): a shot's start has the attack line as a swing's (none before) */
     if(voices[AW_VOICE_SWING]-lines0<3)fprintf(stderr,"ranged: %d attack lines at 3 shots\n",voices[AW_VOICE_SWING]-lines0);
     assert(voices[AW_VOICE_SWING]-lines0>=3);
     if(!(removed==3 && arrows==0 && npc->v.origin[0]==x0))
         fprintf(stderr,"ranged: %d arrows taken, %d left, the archer at %.2f %.2f (from %.2f), the player at %.2f %.2f %.2f\n",
                 removed,arrows,(double)npc->v.origin[0],(double)npc->v.origin[1],(double)x0,(double)p->v.origin[0],
                 (double)p->v.origin[1],(double)p->v.origin[2]);
     assert(removed==3 && arrows==0 && npc->v.origin[0]==x0);     /* three shots from where it stood */
     tick(300);                                                   /* the last one lands */
     assert(shaft_points>0 && p->v.health<h0);
     shot_player=NULL;
     for(k=0;k<600 && npc->v.origin[0]==x0;k++)tick(1);
     assert(npc->v.origin[0]<x0);                                 /* out of arrows: it closes in */
     assert(!AW_CombatActorFromAfar(npc));
     printf("ranged ok: 3 arrows shot from %.0f, health %.0f -> %.0f, shaft points %ld\n",(double)x0,(double)h0,
            (double)p->v.health,(long)shaft_points);
     AW_CombatClear();ranged_actor=0;p->v.health=60;}
    /* ARENA-RANGED-NO-AMMO-69: a fighter of the combat playground has no live record (no reference): it reads its
     * record's own list (a short bow, 2 iron arrows, a longsword) and shoots its 2 rounds from where it stands (the
     * engine before found none: "out of ammunition" at its first shot, and it punched). Out of rounds the bow rates 0
     * (OpenMW weaponpriority.cpp rateWeapon): it takes up the longsword, on its sheet, in its hand and in its stance,
     * closes in and swings. The record's own list is never written. */
    {aw_fighter_t a;const aw_fighter_t *f;int k,swings;float x0;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;x0=npc->v.origin[0];
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=1;a.damage[0][1]=10;a.reach=1;a.speed=1;
     playground=1;inv_n=3;inv[0].item=41;inv[0].count=1;inv[0].equipped=1;inv[1].item=40;inv[1].count=2;inv[1].equipped=0;
     inv[2].item=42;inv[2].count=1;inv[2].equipped=0;wields=0;wield_last=-99;shaft_points=0;shot_player=p;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && (f=AW_CombatFighter(npc))!=NULL && f->weapon==10;k++){
         assert(npc->v.origin[0]==x0);                                  /* it shoots from where it stands */
         tick(1);
     }
     f=AW_CombatFighter(npc);swings=AW_CombatStats()->npc_swings;
     assert(swings==2 && shaft_points>0);                               /* its 2 rounds */
     assert(f && f->weapon==2 && f->weapon_skill==AW_SK_LONG && f->damage[1][1]==14);   /* the longsword */
     assert(wields==1 && wield_last==42);                               /* into its hand */
     assert(AW_CombatWieldType && AW_CombatWieldType(npc)==1);         /* and its stance */
     assert(!AW_CombatActorFromAfar(npc));                             /* no more from afar (FIGHT-WALKS-AT-ARCHER-79) */
     assert(inv[1].count==2);                                           /* its record's own list is not written */
     shot_player=NULL;
     for(k=0;k<1500 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
     assert(npc->v.origin[0]<x0 && AW_CombatStats()->npc_swings>swings);   /* it closed in and swung */
     printf("ranged playground ok: %ld rounds from its record, then its longsword (stance %d)\n",(long)swings,
            AW_CombatWieldType(npc));
     AW_CombatClear();playground=0;inv_n=0;p->v.health=60;}
    /* ... a fighter with a live record and no melee weapon (a short bow, 3 iron arrows): its shot takes the round off
     * its record; a RemoveItem of the other 2 (a script's or the console's: its change list changes) is counted at
     * once, so it shoots no more; it puts the bow away (the hand empty, the stance hand to hand) and fights with its
     * fists. An AddItem of 3 rounds on its record weighs its weapons again: it takes the bow up again and shoots. */
    {aw_fighter_t a;const aw_fighter_t *f;int k,before;static struct aw_actor_item_s given;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=1;a.damage[0][1]=10;a.reach=1;a.speed=1;
     memset(&spell_record,0,sizeof(spell_record));
     ranged_actor=1;inv_n=2;inv[0].item=41;inv[0].count=1;inv[0].equipped=1;inv[1].item=40;inv[1].count=3;inv[1].equipped=0;
     removed=0;wields=0;wield_last=-99;shot_player=p;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && removed==0;k++)tick(1);
     assert(removed==1 && inv[1].count==2);                             /* the round left its record */
     inv[1].count=0;given.item=40;given.change=-2;spell_record.items=&given;spell_record.nitems=1;   /* RemoveItem 2 */
     for(k=0;k<3000 && (f=AW_CombatFighter(npc))!=NULL && f->weapon==10;k++)tick(1);
     f=AW_CombatFighter(npc);
     assert(removed==1 && inv[1].count==0);                             /* no shot past what its record holds */
     assert(f && f->weapon==0 && f->weapon_skill==AW_SK_H2H);            /* its fists */
     assert(wields==1 && wield_last==-1 && AW_CombatWieldType && AW_CombatWieldType(npc)==-3);   /* the bow put away */
     inv[1].count=3;given.change=1;                                     /* AddItem 3: the change list -2 + 3 */
     for(k=0;k<200 && (f=AW_CombatFighter(npc))!=NULL && f->weapon!=10;k++)tick(1);
     f=AW_CombatFighter(npc);
     assert(f && f->weapon==10 && wields==2 && wield_last==-2 && AW_CombatWieldType(npc)==9);   /* the bow again */
     before=removed;
     for(k=0;k<3000 && removed==before;k++)tick(1);
     assert(removed==before+1);                                         /* and it shoots */
     printf("ranged record ok: 1 round shot, 2 taken, its fists, 3 given, the bow again (%ld left)\n",(long)inv[1].count);
     AW_CombatClear();ranged_actor=0;inv_n=0;memset(&spell_record,0,sizeof(spell_record));p->v.health=60;}
    /* ACTOR-FIGHT-WEAPON-NEVER-RERATED-69 (OpenMW 0.53 aicombataction.cpp prepareNextAction 202-229: every carried weapon
     * with its best round rated at every decision, the winner equipped, ActionWeapon::prepare): a fighter that comes in
     * holding its longsword (its sheet's, AITM 42) and carries a short bow (41) and 3 iron arrows (40) stands beyond the
     * player's reach (the fists: fCombatDistance), where the bow rates with fAIRangeMeleeWeaponMult; at its first decision
     * it takes up the bow (on its sheet, in its hand, as its ranged weapon) and shoots. Before, its decision rated the
     * longsword in its hand alone and it walked in to swing. */
    {aw_fighter_t a;const aw_fighter_t *f;int k;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=2;a.weapon_skill=AW_SK_LONG;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=2;a.damage[0][1]=13;a.damage[1][0]=3;a.damage[1][1]=14;a.damage[2][0]=1;a.damage[2][1]=10;
     a.reach=1;a.speed=1.35f;a.weight=20;
     memset(&spell_record,0,sizeof(spell_record));
     ranged_actor=1;inv_n=3;inv[0].item=42;inv[0].count=1;inv[0].equipped=1;inv[1].item=41;inv[1].count=1;inv[1].equipped=0;
     inv[2].item=40;inv[2].count=3;inv[2].equipped=0;sheet_right=42;
     removed=0;wields=0;wield_last=-99;shot_player=p;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<400 && (f=AW_CombatFighter(npc))!=NULL && f->weapon!=10;k++)tick(1);
     f=AW_CombatFighter(npc);
     if(!f || f->weapon!=10)fprintf(stderr,"weighing: after %d frames it still holds weapon %d (wields %d)\n",k,f?f->weapon:-1,
                                    wields);
     assert(f && f->weapon==10 && f->weapon_skill==AW_SK_MARKSMAN);       /* the bow on its sheet */
     assert(wields==1 && wield_last==-2 && AW_CombatWieldType(npc)==9);   /* in its hand, its ranged stance */
     for(k=0;k<3000 && removed==0;k++)tick(1);
     assert(removed==1 && inv[2].count==2);                               /* and it shoots its first round */
     printf("weapon weighing ok: the longsword in its hand, the bow taken up at its first decision, a round shot\n");
     AW_CombatClear();ranged_actor=0;inv_n=0;sheet_right=-1;memset(&spell_record,0,sizeof(spell_record));p->v.health=60;}
    /* ACTOR-LOAD-NOT-COUNTED-66 (OpenMW 0.53 class.cpp getNormalizedEncumbrance, read at every use: npc.cpp getWalkSpeed,
     * combat.cpp applyFatigueLoss): a Burden of 125 cast on a fighter in the middle of its fight (Strength 50 x
     * fEncumbranceStrMult 5 = a capacity of 250) is a load of 0.5 at its next think, and a Feather of the same takes it
     * off again. Before, the load was read once when the fight began. */
    {aw_fighter_t a;const aw_fighter_t *f;int k,paid=cast_paid;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a));
     memset(&spell_record,0,sizeof(spell_record));ranged_actor=1;arrows=0;cast_paid=1;
     aw_combat_effect_magnitude=test_fx;fx_on=npc;fx_effect=AW_EFFECT_BURDEN;fx_size=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<20;k++)tick(1);
     f=AW_CombatFighter(npc);assert(f && f->encumbrance==0);
     fx_size=125;
     for(k=0;k<20;k++)tick(1);
     f=AW_CombatFighter(npc);
     if(!f || fabsf(f->encumbrance-.5f)>.001f)fprintf(stderr,"load: %.3f under a Burden of 125\n",f?(double)f->encumbrance:-1.0);
     assert(f && fabsf(f->encumbrance-.5f)<=.001f);                       /* the Burden counts at once */
     fx_effect=AW_EFFECT_FEATHER;
     for(k=0;k<20;k++)tick(1);
     f=AW_CombatFighter(npc);assert(f && f->encumbrance==0);              /* a Feather of the same lifts it */
     printf("live load ok: a Burden of 125 mid-fight is a load of 0.5 at once\n");
     AW_CombatClear();ranged_actor=0;cast_paid=paid;aw_combat_effect_magnitude=NULL;fx_on=NULL;fx_size=0;
     memset(&spell_record,0,sizeof(spell_record));p->v.health=60;}
    /* NPC-DRINK-POTIONS-74 (OpenMW 0.53 aicombataction.cpp prepareNextAction 178-189, spellpriority.cpp ratePotion,
     * mwclass/actor.cpp consume): a fighter with a live record carrying 2 potions of Restore Health (AITM 44) and a misc
     * item (45), its longsword in hand, 200 units from the player:
     * a. hurt (health 20 of 94): it drinks one at its first reaction, the potion leaving its live record (the change list
     *    the saved game keeps), the effects landing on itself; the catalogue asked once per carried item, never again
     *    while it fights; still hurt, it drinks the second no sooner than the potion action's 0.75 s; then none is left
     *    and it drinks no more;
     * b. unhurt (94 of 94): Restore Health rates below 0, it never drinks;
     * c. no potion (only the misc item): nothing drunk;
     * d. dbg combat potions off: hurt, it never drinks (the earlier rule). */
    {aw_fighter_t a;int k,asks;
     if(!&aw_combat_potion_effects || !&aw_combat_potion_drink){
         printf("FAIL: no potion hooks (fighters never drink)\n");assert(!"potion hooks missing");}
     aw_combat_potion_effects=test_potion_effects;aw_combat_potion_drink=test_potion_drink;
     /* a. hurt */
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon && a.health_max>=90);
     a.health=20;
     memset(&spell_record,0,sizeof(spell_record));
     ranged_actor=1;inv_n=2;inv[0].item=44;inv[0].count=2;inv[0].equipped=0;inv[1].item=45;inv[1].count=1;inv[1].equipped=0;
     removed=0;removed_from=NULL;potion_asks=0;potion_drinks_seen=0;potion_drinker=NULL;
     assert(AW_CombatEngage(npc,&a,NULL));
     assert(potion_asks==0);                                            /* nothing read before its first think */
     for(k=0;k<100 && !potion_drinks_seen;k++)tick(1);
     if(potion_drinks_seen!=1)fprintf(stderr,"potions: %d drinks after %d ticks, %d asks\n",potion_drinks_seen,k,potion_asks);
     assert(potion_drinks_seen==1 && potion_drinker==npc);               /* drunk at its first reaction, on itself */
     assert(k<30);
     assert(inv[0].count==1 && removed==1 && removed_from==&spell_record);   /* one left its live record */
     assert(potion_asks==2);                                            /* each carried item asked once */
     asks=potion_asks;
     for(k=0;k<1000 && potion_drinks_seen<2;k++)tick(1);
     assert(potion_drinks_seen==2 && inv[0].count==0 && removed==2);    /* still hurt: the second */
     assert(potion_drunk_at[1]-potion_drunk_at[0]>=.75-1e-6);           /* not before the potion action's cooldown */
     tick(500);
     assert(potion_drinks_seen==2 && inv[0].count==0 && removed==2);    /* none left: no more */
     assert(potion_asks==asks);                                         /* nothing asked again while it fights */
     printf("potions hurt ok: 2 drunk %.2f s apart, %d catalogue asks\n",potion_drunk_at[1]-potion_drunk_at[0],potion_asks);
     /* b. unhurt */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv[0].count=2;inv[1].count=1;removed=0;potion_asks=0;potion_drinks_seen=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     tick(600);
     assert(potion_asks==2 && potion_drinks_seen==0 && inv[0].count==2 && removed==0);
     printf("potions unhurt ok: none drunk in 600 ticks\n");
     /* c. no potion */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));a.health=20;
     inv_n=1;inv[0].item=45;inv[0].count=1;removed=0;potion_asks=0;potion_drinks_seen=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     tick(600);
     assert(potion_asks==1 && potion_drinks_seen==0 && removed==0 && inv[0].count==1);
     printf("potions none ok: the misc item asked once, nothing drunk\n");
     /* d. the switch off */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));a.health=20;
     inv_n=2;inv[0].item=44;inv[0].count=2;inv[1].item=45;inv[1].count=1;removed=0;potion_asks=0;potion_drinks_seen=0;
     run("aw_combat_cmd potions off");
     assert(AW_CombatEngage(npc,&a,NULL));
     tick(600);
     assert(potion_asks==0 && potion_drinks_seen==0 && inv[0].count==2 && removed==0);
     run("aw_combat_cmd potions on");
     printf("potions off ok: nothing read, nothing drunk\n");
     AW_CombatClear();ranged_actor=0;inv_n=0;memset(&spell_record,0,sizeof(spell_record));p->v.health=60;
     aw_combat_potion_effects=NULL;aw_combat_potion_drink=NULL;}
    /* NPC-USE-MAGIC-ITEMS-74 (OpenMW 0.53 aicombataction.cpp prepareNextAction 190-198, ActionEnchantedItem,
     * spellpriority.cpp rateMagicItem 169-208, spellcasting.cpp CastSpell::cast(item) 248-292): a fighter with a live
     * record, its longsword in hand, 200 units from the player (within a Target item's range), its Enchant 0 (a use of
     * the cast cost 10 costs it 11):
     * a. an amulet Cast When Used (46), its only amulet (worn): it casts it at the player with the spellcast group of
     *    Target and the cast look of Fire Damage, the charge falling 30 -> 19 -> 8 at the releases; with 8 left (below
     *    a use) it never takes it up again;
     * b. two amulets, the When Used one not equipped: not worn, never cast; equipped (a new fight): cast;
     * c. 2 scrolls Cast Once (47): each cast leaves its live record, then none is left;
     * d. the charge short at the release (another hand spent it): nothing cast, the charge kept, the look released as
     *    failed;
     * e. an amulet Cast When Strikes (48) is never used; dbg combat items off: nothing read, nothing cast. */
    {aw_fighter_t a;int k,looks;
     if(!&aw_combat_item_magic || !&aw_combat_item_charge || !&aw_combat_item_cast){
         printf("FAIL: no magic item hooks (fighters never use their enchanted items)\n");assert(!"magic item hooks missing");}
     aw_combat_item_magic=test_item_magic;aw_combat_item_charge=test_item_charge;aw_combat_item_cast=test_item_cast;
     /* a. When Used, worn */
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon);
     memset(&spell_record,0,sizeof(spell_record));
     ranged_actor=1;inv_n=1;inv[0].item=46;inv[0].count=1;inv[0].equipped=0;
     removed=0;item_asks=0;item_charge_sets=0;item_casts_seen=0;item_charge_now=-1;item_caster=NULL;
     kit_casts=0;looks_started=0;looks_released=0;look_ok=-2;kit_variant[0]=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     assert(item_asks==0);                                              /* nothing read before its first think */
     for(k=0;k<2000 && item_casts_seen<2;k++)tick(1);
     if(item_casts_seen!=2)fprintf(stderr,"items: %d casts after %d ticks, %d asks, %d charge writes, %d kit casts\n",
                                   item_casts_seen,k,item_asks,item_charge_sets,kit_casts);
     assert(item_casts_seen==2 && item_caster==npc && item_cast_cost==11);
     assert(item_charge_sets==2 && item_charge_set[0]==19 && item_charge_set[1]==8);   /* the charge spent per use */
     assert(kit_casts==2 && !strcmp(kit_variant,"target"));            /* the cast gesture of a Target item */
     assert(looks_started==2 && look_mgef==14 && look_range==AW_RANGE_TARGET && looks_released==2 && look_ok==1);
     assert(item_asks==1 && removed==0 && inv[0].count==1);            /* read once; a When Used item stays */
     tick(1500);
     assert(item_casts_seen==2 && item_charge_sets==2 && item_charge_now==8 && kit_casts==2);   /* 8 is below a use */
     printf("magic items used ok: 2 casts %.2f s apart, charge 30 -> 19 -> 8, then the sword\n",
            item_cast_at[1]-item_cast_at[0]);
     /* b. two amulets: the When Used one not worn, then worn */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv_n=2;inv[0].item=46;inv[0].count=1;inv[0].equipped=0;inv[1].item=48;inv[1].count=1;inv[1].equipped=0;
     item_asks=0;item_casts_seen=0;item_charge_sets=0;item_charge_now=-1;kit_casts=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     tick(800);
     assert(item_asks==2 && item_casts_seen==0 && kit_casts==0 && item_charge_sets==0);
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv[0].equipped=1;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<1000 && !item_casts_seen;k++)tick(1);
     assert(item_casts_seen==1 && item_charge_sets==1 && item_charge_set[0]==19);
     printf("magic items worn ok: the second amulet keeps it unused until it is equipped\n");
     /* c. scrolls */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv_n=1;inv[0].item=47;inv[0].count=2;inv[0].equipped=0;
     removed=0;removed_from=NULL;item_asks=0;item_casts_seen=0;item_charge_sets=0;kit_casts=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<2000 && item_casts_seen<2;k++)tick(1);
     assert(item_casts_seen==2 && removed==2 && inv[0].count==0 && removed_from==&spell_record && item_cast_cost==11);
     assert(item_charge_sets==0);                                       /* a scroll has no charge */
     tick(800);
     assert(item_casts_seen==2 && removed==2 && kit_casts==2);          /* none left */
     printf("magic items scrolls ok: 2 cast, each left its record\n");
     /* d. the charge short at the release */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv_n=1;inv[0].item=46;inv[0].count=1;inv[0].equipped=0;
     item_casts_seen=0;item_charge_sets=0;item_charge_now=12;kit_casts=0;looks_started=0;looks_released=0;look_ok=-2;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<1000 && !kit_casts;k++)tick(1);
     assert(kit_casts==1 && looks_started==1);                          /* 12 covers a use: the cast starts */
     item_charge_now=5;looks=looks_released;
     for(k=0;k<200 && looks_released==looks;k++)tick(1);
     assert(looks_released==looks+1 && look_ok==0);                     /* released as failed */
     assert(item_casts_seen==0 && item_charge_sets==0 && item_charge_now==5);   /* nothing cast, nothing spent */
     tick(800);
     assert(item_casts_seen==0 && kit_casts==1);                        /* 5 is below a use: never again */
     printf("magic items short ok: nothing cast at the release\n");
     /* e. When Strikes; the switch off */
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv_n=1;inv[0].item=48;inv[0].count=1;inv[0].equipped=1;item_asks=0;item_casts_seen=0;kit_casts=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     tick(800);
     assert(item_asks==1 && item_casts_seen==0 && kit_casts==0);
     AW_CombatClear();npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a));
     inv[0].item=46;inv[0].equipped=0;item_asks=0;item_casts_seen=0;item_charge_now=-1;kit_casts=0;
     run("aw_combat_cmd items off");
     assert(AW_CombatEngage(npc,&a,NULL));
     tick(800);
     assert(item_asks==0 && item_casts_seen==0 && kit_casts==0);
     run("aw_combat_cmd items on");
     printf("magic items off ok: a When Strikes item never used; switched off, nothing read or cast\n");
     AW_CombatClear();ranged_actor=0;inv_n=0;memset(&spell_record,0,sizeof(spell_record));p->v.health=60;
     aw_combat_item_magic=NULL;aw_combat_item_charge=NULL;aw_combat_item_cast=NULL;}
    /* The action loop (v0.0.74; OpenMW 0.53 aicombat.cpp execute 149-210, attack 245-305, updateLOS
     * 365-376, rotateActorOnAxis 500-509; aicombataction.cpp prepareNextAction 162-249; steering.cpp smoothTurn 16-37):
     * a. one decision per reaction: a fighter that cannot move, its spells out of their range, weighs them at each
     *    reaction, 0.15 to 0.35 s apart (the engine before: once a second), and casts nothing and swings at nothing;
     * b. no swing without sight: within its reach of the player behind a wall it never swings; the wall gone, it does;
     * c. a spell out of its range: with a Touch spell chosen and a long weapon's reach on the player it closes in to the
     *    spell's range and casts, with no swing first (the engine before swung its weapon);
     * d. a melee fighter that had to come up keeps closing to 64 units (16 here) of the player's bounds;
     * e. it turns at its own rate: from facing away, at most a frame's turn each frame (900 degrees a second, times its
     *    top speed over 200 above it), facing the player within half a second; never snapped round;
     * f. its spells and its magic items against an actor it fights: cast at that actor, never at the player. */
    {aw_fighter_t a,b;int k,swings0,most=0,lines0;unsigned long chosen0,chosen;float gap,yaw,turn,worst=0;
     /* a. */
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=1000;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&a));
     spell_actor=1;cast_paid=1;magicka=100;magicka_changes=0;stationary=1;
     assert(AW_CombatEngage(npc,&a,NULL));
     swings0=AW_CombatStats()->npc_swings;                              /* the fight's own count from here */
     tick(50);
     chosen0=AW_CombatStats()->npc_spell_choices;
     tick(150);                                                         /* 3 s */
     chosen=AW_CombatStats()->npc_spell_choices-chosen0;
     if(chosen<9 || chosen>21 || magicka_changes || AW_CombatStats()->npc_swings!=swings0)
         fprintf(stderr,"action loop a: %lu spell choices in 3 s, %d casts, %d swings, at %.0f\n",chosen,magicka_changes,
                 AW_CombatStats()->npc_swings-swings0,(double)npc->v.origin[0]);
     assert(chosen>=9 && chosen<=21);                                   /* at 0.25 +- 0.1 s: 9 to 21 in 3 s */
     assert(magicka_changes==0 && AW_CombatStats()->npc_swings==swings0);   /* out of range: nothing started */
     AW_CombatClear();stationary=0;
     printf("action loop a ok: %lu spell weighings in 3 s, nothing cast out of range\n",chosen);
     /* b. */
     spell_actor=0;cast_paid=0;
     npc->v.origin[0]=320;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon);
     /* it stands where it is (the wall here hides the player but holds no one up, and its steps here pass through his
      * box: two bodies within each other out of sight cannot fight, canFight 451-452, slice g below) */
     sight_wall=1;stationary=1;
     assert(AW_CombatEngage(npc,&a,NULL));
     swings0=AW_CombatStats()->npc_swings;
     tick(150);
     if(AW_CombatStats()->npc_swings!=swings0)fprintf(stderr,"action loop b: %d swings without sight\n",
                                                      AW_CombatStats()->npc_swings-swings0);
     assert(AW_CombatStats()->npc_swings==swings0);                    /* no sight: no swing */
     sight_wall=0;
     for(k=0;k<150 && AW_CombatStats()->npc_swings==swings0;k++)tick(1);
     assert(AW_CombatStats()->npc_swings>swings0);                     /* in sight: it swings */
     AW_CombatClear();stationary=0;
     printf("action loop b ok: no swing in 3 s behind the wall, the first %d ticks after it\n",k);
     /* c. */
     spell_actor=1;cast_paid=1;magicka=100;magicka_changes=0;spell_touch=1;
     npc->v.origin[0]=355;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;   /* 40 between the bodies */
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon);
     a.reach=1.5f;                                                      /* 48 of reach; Touch casts from 32 */
     for(k=0;k<3;k++)a.damage[k][0]=a.damage[k][1]=1;                   /* a poor weapon: the spell rates above it */
     assert(AW_CombatEngage(npc,&a,NULL));
     swings0=AW_CombatStats()->npc_swings;lines0=voices[AW_VOICE_SWING];
     for(k=0;k<500 && !magicka_changes && AW_CombatStats()->npc_swings==swings0;k++)tick(1);
     gap=npc->v.origin[0]-p->v.origin[0]-2*7.32f;
     if(magicka_changes!=1 || AW_CombatStats()->npc_swings!=swings0)
         fprintf(stderr,"action loop c: %d casts, %d swings after %d ticks, %.1f between the bodies\n",magicka_changes,
                 AW_CombatStats()->npc_swings-swings0,k,(double)gap);
     assert(magicka_changes==1 && AW_CombatStats()->npc_swings==swings0);   /* the cast first, no swing */
     assert(gap<=32+1e-3);                                              /* from the Touch range */
     /* slice f (v0.0.74; startAttackIfReady 677-684): a spell whose first effect is on Touch says no attack line */
     if(voices[AW_VOICE_SWING]!=lines0)fprintf(stderr,"action loop c: %d attack lines at the Touch cast\n",
                                               voices[AW_VOICE_SWING]-lines0);
     assert(voices[AW_VOICE_SWING]==lines0);
     AW_CombatClear();spell_touch=0;spell_actor=0;cast_paid=0;
     printf("action loop c ok: closed in to %.1f and cast, no swing first, no attack line at the Touch cast\n",(double)gap);
     /* c2. ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the same fighter in range waits while the send brings its spell stance
      * round (readyToStartAttack: no cast and no swing before the spell is readied), and casts once it is up */
     spell_actor=1;cast_paid=1;magicka=100;magicka_changes=0;spell_touch=1;
     npc->v.origin[0]=355;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon);
     a.reach=1.5f;
     for(k=0;k<3;k++)a.damage[k][0]=a.damage[k][1]=1;
     assert(AW_CombatEngage(npc,&a,NULL));
     swings0=AW_CombatStats()->npc_swings;kit_stance_waits=1;kit_stance_asked=0;kit_stance_spell=-1;
     for(k=0;k<300;k++)tick(1);
     if(magicka_changes || AW_CombatStats()->npc_swings!=swings0 || !kit_stance_asked || kit_stance_spell!=1)
         fprintf(stderr,"stance wait: %d casts, %d swings, %d asks (the last for the spell: %d) while the stance comes round\n",
                 magicka_changes,AW_CombatStats()->npc_swings-swings0,kit_stance_asked,kit_stance_spell);
     assert(!magicka_changes && AW_CombatStats()->npc_swings==swings0 && kit_stance_asked>0 && kit_stance_spell==1);
     kit_stance_waits=0;
     for(k=0;k<500 && !magicka_changes;k++)tick(1);
     if(magicka_changes!=1)fprintf(stderr,"stance wait: %d casts %d ticks after the stance was up\n",magicka_changes,k);
     assert(magicka_changes==1);
     AW_CombatClear();spell_touch=0;spell_actor=0;cast_paid=0;
     printf("stance wait ok: no cast or swing in 300 ticks while the spell stance came round (%d asks), the cast %d ticks "
            "after it was up\n",kit_stance_asked,k);
     /* d. */
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=100000;
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon);
     assert(AW_CombatEngage(npc,&a,NULL));
     swings0=AW_CombatStats()->npc_swings;
     for(k=0;k<1000 && AW_CombatStats()->npc_swings==swings0;k++)tick(1);
     assert(AW_CombatStats()->npc_swings>swings0);
     tick(150);
     gap=npc->v.origin[0]-p->v.origin[0]-2*7.32f;
     if(!(gap<=16+2 && gap>=0))fprintf(stderr,"action loop d: %.1f between the bodies after its swings\n",(double)gap);
     assert(gap<=16+2 && gap>=0);                                       /* closed to 64 units of the bounds */
     AW_CombatClear();
     printf("action loop d ok: %.1f between the bodies after the first swing (its reach 32)\n",(double)gap);
     /* e. */
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.health=100000;
     npc->v.angles[1]=-90;                                              /* facing +x, the player at -x: 180 off */
     assert(AW_CombatActorLoad("mevil molor",&a));
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<25;k++){
         yaw=npc->v.angles[1];tick(1);
         turn=npc->v.angles[1]-yaw;while(turn>180)turn-=360;while(turn<-180)turn+=360;
         if(turn<0)turn=-turn;
         if(turn>worst)worst=turn;
         if(turn>1)most++;
     }
     /* off the bearing to the player (NIF characters face local +Y: the yaw is the bearing less 90) */
     yaw=npc->v.angles[1]-(float)(atan2(p->v.origin[1]-npc->v.origin[1],p->v.origin[0]-npc->v.origin[0])*180/M_PI-90);
     while(yaw>180)yaw-=360;while(yaw<-180)yaw+=360;
     if(!(worst<=40 && most>=4 && yaw<3 && yaw>-3))
         fprintf(stderr,"action loop e: at most %.1f a frame, %d frames turning, %.1f off at 0.5 s (at %.1f %.1f)\n",
                 (double)worst,most,(double)yaw,(double)npc->v.origin[0],(double)npc->v.origin[1]);
     assert(worst<=40 && most>=4);                                      /* a turn over frames, never a snap */
     assert(yaw<3 && yaw>-3);                                           /* and it faces the player */
     AW_CombatClear();
     printf("action loop e ok: at most %.1f degrees a frame, %d frames to face the player\n",(double)worst,most);
     /* f. spells */
     npc->v.origin[0]=1000;npc->v.origin[1]=0;resident->v.origin[0]=1020;resident->v.origin[1]=0;p->v.origin[0]=300;
     npc->v.solid=resident->v.solid=SOLID_BBOX;npc->v.health=resident->v.health=0;p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatActorLoad("a guard",&b));
     b.health=b.health_max=1000;a.health=a.health_max=1000;
     spell_actor=1;cast_paid=1;magicka=100;magicka_changes=0;cast_releases=0;cast_at_player=0;cast_at=NULL;
     assert(AW_CombatEngageAgainst(npc,&a,resident,&b));
     for(k=0;k<2000 && !cast_releases;k++)tick(1);
     if(!cast_releases || cast_at_player)fprintf(stderr,"action loop f: %d casts paid, %d released, %d at the player\n",
                                               magicka_changes,cast_releases,cast_at_player);
     assert(magicka_changes>=1 && cast_releases>=1 && !cast_at_player && (cast_at==npc || cast_at==resident));
     AW_CombatClear();spell_actor=0;cast_paid=0;
     printf("action loop f ok: spells cast at the actor it fights (%d released, none at the player)\n",cast_releases);
     /* f. magic items */
     aw_combat_item_magic=test_item_magic;aw_combat_item_charge=test_item_charge;aw_combat_item_cast=test_item_cast;
     npc->v.origin[0]=1000;npc->v.origin[1]=0;resident->v.origin[0]=1020;resident->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatActorLoad("a guard",&b));
     b.health=b.health_max=1000;a.health=a.health_max=1000;
     memset(&spell_record,0,sizeof(spell_record));
     ranged_actor=1;inv_n=1;inv[0].item=46;inv[0].count=1;inv[0].equipped=0;
     item_asks=0;item_charge_sets=0;item_casts_seen=0;item_charge_now=-1;item_caster=NULL;item_target=NULL;item_at_actor=1;
     assert(AW_CombatEngageAgainst(npc,&a,resident,&b));
     for(k=0;k<2000 && !item_casts_seen;k++)tick(1);
     if(!item_casts_seen)fprintf(stderr,"action loop f: no item cast at an actor in %d ticks (%d asks)\n",k,item_asks);
     assert(item_casts_seen>=1 && item_target && item_target!=item_caster && (item_target==npc || item_target==resident));
     AW_CombatClear();ranged_actor=0;inv_n=0;item_at_actor=0;memset(&spell_record,0,sizeof(spell_record));p->v.health=60;
     aw_combat_item_magic=NULL;aw_combat_item_charge=NULL;aw_combat_item_cast=NULL;
     printf("action loop f ok: a magic item cast at the actor it fights\n");}
    /* ... a creature archer of the playground (the daedroth's record with a short bow and 1 arrow, no melee weapon):
     * out of rounds it fights with its own attacks again (OpenMW creature.cpp hit: with no weapon the record's attack),
     * where the engine before zeroed its damage */
    {aw_fighter_t a;const aw_fighter_t *f;int k;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("daedroth",&a) && a.creature);
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.damage[0][0]=1;a.damage[0][1]=10;
     a.reach=1;a.speed=1;
     playground=1;inv_n=2;inv[0].item=41;inv[0].count=1;inv[0].equipped=1;inv[1].item=40;inv[1].count=1;inv[1].equipped=0;
     shot_player=p;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && (f=AW_CombatFighter(npc))!=NULL && f->weapon==10;k++)tick(1);
     f=AW_CombatFighter(npc);
     assert(AW_CombatStats()->npc_swings==1);                           /* its one round */
     assert(f && f->weapon==0 && f->damage[0][0]==15 && f->damage[0][1]==35 && f->damage[2][1]==35);   /* its attacks */
     printf("ranged creature ok: its own attacks %d-%d out of rounds\n",f->damage[0][0],f->damage[0][1]);
     AW_CombatClear();playground=0;inv_n=0;shot_player=NULL;p->v.health=60;}
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, part b): a thrower whose sheet holds black darts while the set it wears (a
     * person's start set, by the original's rule) holds steel darts: what it throws is the sheet's kind, the darts in
     * its hand; the steel darts stay on its record. Before, the rounds were read from the worn marks: it threw steel
     * darts from a hand holding a black dart. */
    {aw_fighter_t a;int k;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=12;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=1;a.damage[0][1]=12;a.reach=1;a.speed=1;
     memset(&spell_record,0,sizeof(spell_record));
     ranged_actor=1;inv_n=2;inv[0].item=50;inv[0].count=5;inv[0].equipped=1;inv[1].item=49;inv[1].count=3;inv[1].equipped=0;
     sheet_right=49;removed=0;wields=0;wield_last=-99;shot_player=p;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && removed==0;k++)tick(1);
     assert(removed==1 && inv[1].count==2 && inv[0].count==5);          /* a black dart left its record */
     printf("thrown sheet ok: a black dart thrown, its %d steel darts kept\n",inv[0].count);
     AW_CombatClear();ranged_actor=0;inv_n=0;sheet_right=-1;memset(&spell_record,0,sizeof(spell_record));
     shot_player=NULL;p->v.health=60;}
    /* ACTOR-SHOTS-ONLY-AT-PLAYER-69: an archer (a bow, 3 arrows on its record) that fights another actor, not the player
     * (COMBAT-ACTOR-VS-ACTOR-62), shoots at it from where it stands: each shot takes an arrow off its record, flies at
     * the actor and hurts it by a shot's rule (the hit roll, the bow's and the arrow's chop, armour, no block); the
     * player, away from the shots' path, is not hurt; the struck actor keeps fighting the archer; a round it keeps is
     * the arrow (never more rounds than hits). Neither can step here. The engine before ran the melee branch against an
     * actor: the archer stood (here) or walked up and struck it with its bow, no arrow left its record; and a shot that
     * met an actor stopped there and hurt nobody (OpenMW combat.cpp projectileHit). */
    {aw_fighter_t a,b;const aw_fighter_t *vf;int k;float x0,h0,v0;unsigned long hits_before;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;p->v.origin[0]=0;p->v.origin[1]=600;
     npc->v.solid=resident->v.solid=SOLID_BBOX;npc->v.health=resident->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;resident->v.origin[0]=300;resident->v.origin[1]=0;
     x0=npc->v.origin[0];h0=p->v.health;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatActorLoad("mevil molor",&b));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
     b.health=b.health_max=500;                                  /* lives through every shot */
     ranged_actor=1;arrows=3;removed=0;shaft_points=0;shot_body=resident;kept_rounds=0;stationary=1;
     assert(AW_CombatEngageAgainst(npc,&a,resident,&b));
     /* the encounter's own count starts with its first fighter (it read the last fight's before:
      * the action loop (v0.0.74) moved the dice of the fights before this one) */
     hits_before=(unsigned long)AW_CombatStats()->npc_hits;
     vf=AW_CombatFighter(resident);assert(vf);v0=vf->health;
     for(k=0;k<3000 && removed<3;k++)tick(1);
     assert(removed==3 && arrows==0 && npc->v.origin[0]==x0);     /* three shots from where it stood */
     tick(300);                                                   /* the last one lands */
     vf=AW_CombatFighter(resident);
     assert(vf && vf->health<v0 && shaft_points>0);              /* the actor is hurt by the shots */
     if(!(p->v.health==h0 && AW_CombatStats()->npc_hits==hits_before))
         fprintf(stderr,"ranged at an actor: the player %.0f (was %.0f), %d hits (was %lu)\n",(double)p->v.health,(double)h0,
                 AW_CombatStats()->npc_hits,hits_before);
     assert(p->v.health==h0 && AW_CombatStats()->npc_hits==hits_before);   /* the player is not */
     assert(AW_CombatTargetOf(resident,NULL)==npc);              /* it fights the archer */
     assert(kept_rounds<=3);
     printf("ranged at an actor ok: 3 arrows shot from %.0f, its health %.0f -> %.0f, %d rounds kept, the player %.0f\n",
            (double)x0,(double)v0,(double)vf->health,kept_rounds,(double)p->v.health);
     AW_CombatClear();ranged_actor=0;shot_body=NULL;stationary=0;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;}
    /* SHOT-STRAY-ACTOR-NO-DAMAGE-70: an archer (a bow, 3 arrows on its record) fights the player; a resident in no fight
     * stands on the shots' path. Every shot meets it first and hurts it by a shot's rule (OpenMW combat.cpp projectileHit:
     * every actor a projectile meets; npc.cpp onHit): the health it loses goes onto its record (the hook's loss), it counts
     * as attacked (GetAttacked), it says a Hit line, and no fight starts (a collateral hit: mechanicsmanagerimp.cpp
     * actorAttacked); the player behind it is not hurt. A resident with 1.5 health dies at the first hit (the record's
     * death, its death line) and is struck no more. The engine before: the shot stopped there and hurt nobody (no record touched,
     * no GetAttacked). The hooks are weak here, so this file builds on the engine before and fails there by the checks.
     * Since ACTOR-SHOT-HITS-NON-TARGETS-70 this is the earlier rule, kept selectable: dbg combat shotpass off. */
    {aw_fighter_t a;int k,hit_voices,death_voices;float x0,h0;
     extern int (*aw_combat_bystander_sheet)(struct edict_s *e,aw_fighter_t *out) __attribute__((weak));
     extern int (*aw_combat_bystander_hurt)(struct edict_s *e,float loss) __attribute__((weak));
     run("aw_combat_cmd shotpass off");
     AW_CombatClear();p->v.health=1000;p->v.button0=0;p->v.origin[0]=100;p->v.origin[1]=0;
     npc->v.solid=resident->v.solid=SOLID_BBOX;npc->v.health=resident->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;resident->v.origin[0]=300;resident->v.origin[1]=0;
     x0=npc->v.origin[0];h0=p->v.health;
     if(&aw_combat_bystander_sheet)aw_combat_bystander_sheet=test_bystander_sheet;
     if(&aw_combat_bystander_hurt)aw_combat_bystander_hurt=test_bystander_hurt;
     aw_combat_attacked=test_attacked;attacked=0;
     bystander_health=500;bystander_sheets=bystander_hurts=bystander_deaths=0;bystander_loss=0;
     hit_voices=voices[AW_VOICE_HIT];death_voices=voices[AW_VOICE_DEATH];
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
     ranged_actor=1;arrows=3;removed=0;shot_body=resident;kept_rounds=0;stationary=1;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && removed<3;k++)tick(1);
     tick(300);                                                   /* the last one lands */
     assert(removed==3 && npc->v.origin[0]==x0);
     assert(bystander_sheets==3 && bystander_hurts==3 && bystander_loss>0);   /* every shot hurt it, on its record */
     assert(bystander_health>500-bystander_loss-.01f && bystander_health<500-bystander_loss+.01f && bystander_deaths==0);
     assert(attacked==3);                                         /* GetAttacked, each hit */
     assert(voices[AW_VOICE_HIT]==hit_voices+3 && voices[AW_VOICE_DEATH]==death_voices);
     assert(!AW_CombatFighter(resident) && AW_CombatHostiles()==1);    /* no fight: a collateral hit */
     {int fights_player=0;assert(AW_CombatTargetOf(npc,&fights_player)==NULL && fights_player);}   /* still the player */
     assert(p->v.health==h0);                                     /* the shots stopped at the resident */
     assert(kept_rounds<=3);
     printf("stray shot ok: 3 arrows met a resident in no fight: %.1f health off its record, attacked %d, no fight\n",
            (double)bystander_loss,attacked);
     /* a resident with 1.5 health: the first hit (1 at least) is its death; the shots after it meet a dead record */
     AW_CombatClear();arrows=3;removed=0;bystander_health=1.5f;bystander_sheets=bystander_hurts=bystander_deaths=0;
     death_voices=voices[AW_VOICE_DEATH];
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && removed<3;k++)tick(1);
     tick(300);
     assert(removed==3 && bystander_hurts==1 && bystander_deaths==1 && bystander_sheets==3);
     assert(voices[AW_VOICE_DEATH]==death_voices+1 && !AW_CombatFighter(resident));
     printf("stray shot death ok: the resident died at the first hit, %d later shots found a dead record\n",bystander_sheets-1);
     AW_CombatClear();ranged_actor=0;shot_body=NULL;stationary=0;aw_combat_attacked=NULL;
     if(&aw_combat_bystander_sheet)aw_combat_bystander_sheet=NULL;
     if(&aw_combat_bystander_hurt)aw_combat_bystander_hurt=NULL;
     run("aw_combat_cmd shotpass on");
     p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;}
    /* ACTOR-SHOT-HITS-NON-TARGETS-70: the same archer fighting the player, the same resident in no fight on the line, by
     * the original's rule (the default): every arrow flies through the resident (its record untouched, no GetAttacked, no
     * fight) and on to the player behind it, its target, who is hit (OpenMW 0.53 projectilemanager.cpp moveProjectiles
     * 582-587, projectileconvexcallback.cpp 24-29). Then the player's own arrow at a resident in no fight: it strikes it,
     * and its fight starts (the player's shots strike any actor). The code before (ad6285156): every arrow stopped at the
     * resident and hurt it, the player was never hit. */
    {aw_fighter_t a;int k;float h0,was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];unsigned long hits0;
     const aw_fighter_t *vf;edict_t *was_target=target;
     extern int (*aw_combat_bystander_sheet)(struct edict_s *e,aw_fighter_t *out) __attribute__((weak));
     extern int (*aw_combat_bystander_hurt)(struct edict_s *e,float loss) __attribute__((weak));
     AW_CombatClear();p->v.health=1000;p->v.button0=0;p->v.origin[0]=100;p->v.origin[1]=0;
     npc->v.solid=resident->v.solid=SOLID_BBOX;npc->v.health=resident->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;resident->v.origin[0]=300;resident->v.origin[1]=0;
     h0=p->v.health;hits0=AW_CombatStats()->npc_hits;
     if(&aw_combat_bystander_sheet)aw_combat_bystander_sheet=test_bystander_sheet;
     if(&aw_combat_bystander_hurt)aw_combat_bystander_hurt=test_bystander_hurt;
     aw_combat_attacked=test_attacked;attacked=0;
     bystander_health=500;bystander_sheets=bystander_hurts=bystander_deaths=0;bystander_loss=0;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
     ranged_actor=1;arrows=3;removed=0;shot_body=resident;shot_player=p;kept_rounds=0;stationary=1;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && removed<3;k++)tick(1);
     tick(300);                                                   /* the last one lands */
     printf("shots past a bystander: %d of its records read, %d hurt, attacked %d; the player %.0f -> %.0f\n",
            bystander_sheets,bystander_hurts,attacked,(double)h0,(double)p->v.health);
     assert(removed==3 && bystander_sheets==0 && bystander_hurts==0 && attacked==0);   /* through the resident */
     assert(!AW_CombatFighter(resident) && AW_CombatHostiles()==1);    /* no fight of its own */
     assert(p->v.health<h0 && AW_CombatStats()->npc_hits>hits0);      /* on to its target */
     /* the player's own arrow at a resident in no fight: it is struck, its fight starts */
     AW_CombatClear();ranged_actor=0;shot_player=NULL;stationary=1;aw_combat_attacked=NULL;
     p->v.health=1000;p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
     p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;target=NULL;
     resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
     shot_body=resident;player_rounds=1;rounds_spent=0;
     aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
     aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
     assert(!AW_CombatFighter(resident));
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
     fields[1][0]._float=2;tick(100);
     vf=AW_CombatFighter(resident);
     printf("the player's shot at a bystander: rounds %d, its fight %s, health %.0f of %.0f\n",rounds_spent,
            vf?"started":"not started",vf?(double)vf->health:0.0,vf?(double)vf->health_max:0.0);
     assert(rounds_spent==1 && vf && vf->health<vf->health_max);     /* struck: a hit, its fight started */
     AW_CombatClear();shot_body=NULL;stationary=0;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;
     aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;
     if(&aw_combat_bystander_sheet)aw_combat_bystander_sheet=NULL;
     if(&aw_combat_bystander_hurt)aw_combat_bystander_hurt=NULL;
     p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* ACTOR-SWING-FROM-80-PERCENT-REACH-69: a fighter (Mevil Molor, his mace's reach 1.0 x fCombatDistance 128: 32 game
     * units) that cannot step (stationary) stands with 90 % of its reach between the bodies: it swings, as the original
     * starts an attack once the gap is within the action's whole combat range (OpenMW aicombat.cpp attack 282-300,
     * aicombataction.cpp getCombatRange). At 105 % it does not. Fails on the code before: it swung only from 80 %. */
    {int k,run_no;unsigned long swings;float reach,was_z=p->v.origin[2],was_mins=p->v.mins[2];
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;
         npc->v.solid=SOLID_BBOX;npc->v.health=0;npc->v.maxs[0]=0;npc->v.origin[2]=0;npc->v.mins[2]=0;
         p->v.origin[0]=300;p->v.origin[1]=0;p->v.origin[2]=0;p->v.mins[2]=0;
         assert(AW_CombatActorLoad("mevil molor",&f) && f.weapon && f.reach==1);
         reach=AW_CombatReach(&aw_combat_settings,&f)*.25f;assert(reach>31.9f && reach<32.1f);
         npc->v.origin[0]=p->v.origin[0]-(run_no?1.05f:.9f)*reach-2*7.32f;npc->v.origin[1]=p->v.origin[1];
         stationary=1;
         assert(AW_CombatEngage(npc,&f,NULL));swings=AW_CombatStats()->npc_swings;
         for(k=0;k<300 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
         printf("reach ok: a gap of %.0f %% of its reach (%.1f units): %s\n",run_no?105.0:90.0,(double)reach,
                AW_CombatStats()->npc_swings>swings?"it swings":"no swing");
         if(run_no)assert(AW_CombatStats()->npc_swings==swings);else assert(AW_CombatStats()->npc_swings>swings);
     }
     AW_CombatClear();stationary=0;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.origin[2]=was_z;
     p->v.mins[2]=was_mins;}
    /* MAGIC-PARALYZE-DOES-NOT-HOLD-72 (reopened in v0.0.74-dev5: a paralysed gym partner swung 9 times in 12 s): a
     * Paralyze above 0 on a fighter holds it (OpenMW 0.53 actors.cpp 1696 no AI package, 1719 skipAnim): (1) paralysed
     * from the engage, within its reach, it starts no swing in 6 s and its frame stays; (2) the effect ended, it swings;
     * (3) paralysed in the middle of its swing, the swing stops on its frame (no new swing, the frame stays) and goes on
     * when the effect ends. Fails on the code before: it swung through the effect. */
    {int k;unsigned long swings;float reach,was_z=p->v.origin[2],was_mins=p->v.mins[2],frame;
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;
     npc->v.solid=SOLID_BBOX;npc->v.health=0;npc->v.maxs[0]=0;npc->v.origin[2]=0;npc->v.mins[2]=0;
     p->v.origin[0]=300;p->v.origin[1]=0;p->v.origin[2]=0;p->v.mins[2]=0;
     assert(AW_CombatActorLoad("mevil molor",&f) && f.weapon);
     reach=AW_CombatReach(&aw_combat_settings,&f)*.25f;
     npc->v.origin[0]=p->v.origin[0]-.9f*reach-2*7.32f;npc->v.origin[1]=p->v.origin[1];stationary=1;
     aw_combat_effect_magnitude=test_paralyze;paralyzed_edict=npc;paralyze_magnitude=10;
     assert(AW_CombatEngage(npc,&f,NULL));swings=AW_CombatStats()->npc_swings;tick(5);frame=npc->v.frame;
     tick(300);
     printf("paralyze ok: held 6 s within its reach: %lu swings, frame %.0f -> %.0f\n",
            AW_CombatStats()->npc_swings-swings,(double)frame,(double)npc->v.frame);
     assert(AW_CombatStats()->npc_swings==swings && npc->v.frame==frame);
     paralyze_magnitude=0;
     for(k=0;k<300 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
     assert(AW_CombatStats()->npc_swings>swings);                       /* (2) free: it swings */
     tick(3);swings=AW_CombatStats()->npc_swings;paralyze_magnitude=10;tick(12);frame=npc->v.frame;
     tick(200);
     printf("paralyze ok: held in its swing: frame %.0f -> %.0f, %lu new swings\n",(double)frame,(double)npc->v.frame,
            AW_CombatStats()->npc_swings-swings);
     assert(npc->v.frame==frame && AW_CombatStats()->npc_swings==swings);
     paralyze_magnitude=0;tick(30);assert(npc->v.frame!=frame);           /* (3) the swing goes on */
     AW_CombatClear();aw_combat_effect_magnitude=NULL;paralyzed_edict=NULL;paralyze_magnitude=0;stationary=0;
     p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.origin[2]=was_z;p->v.mins[2]=was_mins;}
    /* COMBAT-PARALYSED-PUNCH-66 (v0.0.76): a Paralyze on the player in god mode leaves his sheet unparalysed for the blows
     * on him (OpenMW 0.53 creaturestats.cpp isParalyzed: never the player in god mode), so he keeps his evasion and his
     * block; out of god mode the same Paralyze holds on the blow. Fails on the code before: the blow's sheet read him
     * paralysed in god mode too (aw_combat.c hit_effects). */
    {int k,god,was_flags=(int)p->v.flags;float reach,was_z=p->v.origin[2],was_mins=p->v.mins[2];
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;
     npc->v.solid=SOLID_BBOX;npc->v.health=0;npc->v.maxs[0]=0;npc->v.origin[2]=0;npc->v.mins[2]=0;
     p->v.origin[0]=300;p->v.origin[1]=0;p->v.origin[2]=0;p->v.mins[2]=0;
     assert(AW_CombatActorLoad("mevil molor",&f) && f.weapon);
     reach=AW_CombatReach(&aw_combat_settings,&f)*.25f;
     npc->v.origin[0]=p->v.origin[0]-.9f*reach-2*7.32f;npc->v.origin[1]=p->v.origin[1];stationary=1;
     aw_combat_effect_magnitude=test_paralyze;paralyzed_edict=p;paralyze_magnitude=10;aw_combat_blow_seen=see_blow;
     for(god=1;god>=0;god--){
         p->v.flags=(float)(god?(was_flags|FL_GODMODE):(was_flags&~FL_GODMODE));
         AW_CombatClear();assert(AW_CombatEngage(npc,&f,NULL));seen_blows=0;seen_paralyzed=-1;
         for(k=0;k<600 && !seen_blows;k++)tick(1);
         printf("paralyze ok: the player paralysed %s god mode: %d blow seen, his sheet paralysed on it %d\n",
                god?"in":"out of",seen_blows,seen_paralyzed);
         fflush(stdout);assert(seen_blows>0 && seen_paralyzed==!god);
     }
     AW_CombatClear();aw_combat_blow_seen=NULL;aw_combat_effect_magnitude=NULL;paralyzed_edict=NULL;paralyze_magnitude=0;
     stationary=0;p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.origin[2]=was_z;
     p->v.mins[2]=was_mins;}
    /* SERIAL-CONSOLE-PLAIN-TERMINAL-78: every blow of an NPC that lands on the player is told once, with the damage the
     * fight counts, and no miss and no block is; in god mode it is told with no damage */
    {int k,god,was_flags=(int)p->v.flags;float taken0,was_z=p->v.origin[2],was_mins=p->v.mins[2];unsigned long hits0,past0;
     for(god=0;god<2;god++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;p->v.origin[2]=0;p->v.mins[2]=0;
         npc->v.solid=SOLID_BBOX;npc->v.health=0;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
         npc->v.origin[2]=0;stationary=1;p->v.flags=(float)(god?(was_flags|FL_GODMODE):(was_flags&~FL_GODMODE));
         assert(AW_CombatActorLoad("mevil molor",&f) && f.weapon);assert(AW_CombatEngage(npc,&f,NULL));
         hits0=AW_CombatStats()->npc_hits;past0=AW_CombatStats()->npc_misses;taken0=taken_all();tell(1);
         for(k=0;k<20000 && (AW_CombatStats()->npc_hits<hits0+5 || AW_CombatStats()->npc_misses==past0);k++)tick(1);
         printf("hits told (an NPC's blows%s): %lu of %lu hits, %lu missed or blocked, damage %.2f of %.2f\n",god?", god mode":"",
                told.all,AW_CombatStats()->npc_hits-hits0,AW_CombatStats()->npc_misses-past0,(double)told.damage,
                (double)(taken_all()-taken0));
         fflush(stdout);
         assert(told.all>=5 && told.all==AW_CombatStats()->npc_hits-hits0 && told.blows==told.all);
         assert(AW_CombatStats()->npc_misses>past0 && told.from==npc && told.on==p && !told.maps);
         assert(fabsf(told.damage-(taken_all()-taken0))<.01f && (god?told.damage==0:told.damage>0));
     }
     tell(0);AW_CombatClear();stationary=0;p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[2]=was_z;p->v.mins[2]=was_mins;}
    /* ACTOR-BLOCK-RULES-DIFFER-69: Mevil Molor (a mace and a shield) faces the player's blows, every one he can block
     * blocked (iBlockMinChance 100). (1) Standing, held from swinging (the kit's draw): the block plays from its clip's
     * first frame, "block start" (the code before: from its hit key, frame 32), and once the draw is over his next swing
     * starts under the block, at his next think (OpenMW character.cpp readyToStartAttack: the block counts as no hit
     * state; the code before held him the rest of the clip, about 1 s). (2) In the middle of his own slow swing he
     * blocks too and his swing goes on (OpenMW combat.cpp blockMeleeAttack asks no idle weapon; before: no block, the
     * blow landed). The block group: block:31:4:0.3333 (1.333 s). */
    {int k,blocks,frame;float sec,hit,q,blocked_at,swung_at=-1;
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333 block:31:4:0.3333 dodgel:35:3:0.2000 dodger:38:3:0.2000";
     model.numframes=48;aw_combat_settings.iBlockMinChance=100;aw_combat_settings.iBlockMaxChance=100;
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.v_angle[1]=180;target=npc;
     assert(AW_CombatActorLoad("mevil molor",&f) && f.shield && !AW_TWO_HANDED(f.weapon));
     kit_drawing=1;                                                      /* no swing of his yet */
     assert(AW_CombatEngage(npc,&f,layout));tick(40);
     blocks=AW_CombatStats()->npc_blocks;
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
     for(k=0;k<60 && AW_CombatStats()->npc_blocks==blocks;k++)tick(1);
     fields[1][0]._float=2;
     assert(AW_CombatStats()->npc_blocks==blocks+1);blocked_at=(float)sv.time;
     tick(2);frame=(int)npc->v.frame;
     printf("block ok: the blocked blow shows frame %d (block start 31, its hit key 32)\n",frame);
     assert(frame==31);
     kit_drawing=0;                                                      /* the draw is over */
     for(k=0;k<100;k++){tick(1);if(AW_CombatSwingClock(npc,&sec,&hit,&q) && q>=0){swung_at=(float)sv.time;break;}}
     printf("block ok: his next swing starts %.2f s into the 1.33 s block\n",(double)(swung_at-blocked_at));
     assert(swung_at>0 && swung_at-blocked_at<.4f);
     /* (2) a slow swing (speed 0.05: about 24 s), the player's blow in the middle of it */
     AW_CombatClear();aw_combat_scene();p->v.health=100000;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
     assert(AW_CombatActorLoad("mevil molor",&f));f.speed=.05f;
     assert(AW_CombatEngage(npc,&f,layout));
     for(k=0;k<200;k++){tick(1);if(AW_CombatSwingClock(npc,&sec,&hit,&q) && q>=0)break;}
     assert(q>=0 && q<.1f);
     blocks=AW_CombatStats()->npc_blocks;
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
     for(k=0;k<60 && AW_CombatStats()->npc_blocks==blocks && AW_CombatStats()->player_hits==0;k++)tick(1);
     fields[1][0]._float=2;tick(2);frame=(int)npc->v.frame;
     printf("block mid-swing ok: blocks %lu -> %lu, his swing at %.2f, frame %d (attack 10-17)\n",(unsigned long)blocks,
            (unsigned long)AW_CombatStats()->npc_blocks,AW_CombatSwingClock(npc,&sec,&hit,&q)?(double)q:-1.0,frame);
     assert(AW_CombatStats()->npc_blocks==blocks+1);                   /* blocked in the middle of his swing */
     assert(AW_CombatSwingClock(npc,&sec,&hit,&q) && q>0 && q<1 && frame>=10 && frame<18);   /* which goes on */
     AW_CombatClear();aw_combat_settings.iBlockMinChance=10;aw_combat_settings.iBlockMaxChance=50;model.numframes=31;
     kit_drawing=0;p->v.health=60;}
    /* ACTOR-HIT-CANCELS-OWN-ATTACK-69: the player's punch lands in the middle of a fighter's own slow swing (6 s). (1) A
     * person (Mevil Molor, no shield): his swing goes on and its blow lands; he is staggered under it, and no hit
     * recovery is left once his swing is over (OpenMW 0.53 character.cpp updateWeaponState 1824-1827: the stagger is
     * cut off at the attack's end). (2) A creature (the daedroth, its own attacks, a swing of 6 s by its table's keys):
     * no hit recovery while it attacks (refreshHitRecoilAnims 401-405), its swing goes on and its blow lands. The code
     * before replaced either swing with the hit recovery at once: its clock read -1 after the punch, no blow landed. */
    {int k,who;unsigned long swings,hits;float sec,hit,q=-1;aw_fighter_t a;const aw_fighter_t *live;
     int was_h2h=aw_character.skills[AW_SK_H2H];
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333";
     aw_character.skills[AW_SK_H2H]=100;            /* the punch lands: (100 + 10 + 5) x 1.25 against at most 22.5 */
     for(who=0;who<2;who++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.v_angle[1]=180;target=npc;
         if(!who){assert(AW_CombatActorLoad("mevil molor",&a));a.speed=.2f;a.shield=0;}   /* 1.2 s / 0.2 */
         else{assert(AW_CombatActorLoad("daedroth",&a) && a.creature==1 && !a.weapon);table_seconds=6;table_hit=.667f;}
         assert(AW_CombatEngage(npc,&a,layout));
         for(k=0;k<300;k++){tick(1);if(AW_CombatSwingClock(npc,&sec,&hit,&q) && q>=0)break;}
         assert(q>=0 && q<.1f && sec>5.9f && sec<6.1f);
         swings=AW_CombatStats()->npc_swings;hits=AW_CombatStats()->player_hits;tell(1);
         {float given0=given_all();
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
         for(k=0;k<60 && AW_CombatStats()->player_hits==hits;k++)tick(1);
         fields[1][0]._float=2;tick(2);
         assert(AW_CombatStats()->player_hits==hits+1 && AW_CombatStats()->npc_swings==swings);
         /* SERIAL-CONSOLE-PLAIN-TERMINAL-78: his fist on a standing foe takes fatigue alone, told so with what it took */
         assert(told.all==1 && told.fatigue==1 && told.from==p && told.on==npc && told.damage>0);
         assert(fabsf(told.damage-(given_all()-given0))<.01f);tell(0);}
         printf("hit mid-swing (%s): its swing at %.2f after the blow\n",who?"a creature":"a person",
                AW_CombatSwingClock(npc,&sec,&hit,&q)?(double)q:-1.0);
         assert(AW_CombatSwingClock(npc,&sec,&hit,&q) && q>0 && q<1);         /* it goes on */
         live=AW_CombatFighter(npc);assert(live && live->staggered==!who);    /* a person is staggered under it */
         assert(!AW_CombatHitClock(npc,&sec,&q));                              /* no hit recovery of its own */
         for(k=0;k<400 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
         assert(AW_CombatStats()->npc_swings==swings+1);                      /* its blow lands */
         for(k=0;k<400 && AW_CombatSwingClock(npc,&sec,&hit,&q) && q>=0;k++)tick(1);
         tick(6);live=AW_CombatFighter(npc);
         assert(!AW_CombatHitClock(npc,&sec,&q) && live && !live->staggered);   /* none left after the swing */
     }
     AW_CombatClear();table_seconds=0;table_hit=0;aw_character.skills[AW_SK_H2H]=was_h2h;p->v.health=60;}
    /* ACTOR-KNOCKOUT-NO-GET-UP-69: Mevil Molor knocked out (fatigue -30; his layout's knock group 21..24, 0.667 s a
     * frame) is held at its middle frame, 23, while out. Once his fatigue is back he stays down (knocked 1) and the
     * group plays on from there to its end, then he stands (OpenMW 0.53 character.cpp refreshHitRecoilAnims 407-423: the
     * knockout let go plays on to its stop key; the hit state ends with it). (1) The send does not play his knockout
     * by its own clock: the layout's group times the get-up, 1.33 s. (2) The send plays it: he stays down past that
     * until the send says the group reached its stop key. The code before: up at once, on his idle frames. */
    {int k,phase,last_frame;aw_fighter_t *live;float back_at,up_at;
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333";
     for(phase=0;phase<2;phase++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];kit_knock_done=-1;
         assert(AW_CombatActorLoad("mevil molor",&f) && AW_CombatEngage(npc,&f,layout));tick(2);
         live=(aw_fighter_t *)AW_CombatFighter(npc);assert(live);live->fatigue=-30;
         for(k=0;k<20 && live->knocked!=2;k++)tick(1);
         assert(live->knocked==2);
         tick(100);assert(live->knocked==2 && (int)npc->v.frame==23);          /* held at the middle while out */
         if(phase)kit_knock_done=0;                                             /* the send plays it on */
         for(k=0;k<1000 && live->fatigue<0;k++)tick(1);
         back_at=(float)sv.time;tick(1);
         printf("knockout (%s): fatigue %.1f back, knocked %d, frame %d\n",phase?"the send's clock":"the layout's",
                (double)live->fatigue,live->knocked,(int)npc->v.frame);
         assert(live->fatigue>=0 && live->knocked==1);                         /* still down: the get-up */
         assert((int)npc->v.frame==23 && AW_CombatKnockState && AW_CombatKnockState(npc)==3);
         last_frame=23;
         for(k=0;k<(phase?250:400) && live->knocked;k++){tick(1);if(live->knocked)last_frame=(int)npc->v.frame;}
         if(phase){                                                             /* past the layout's 1.33 s: down */
             assert(live->knocked==1 && last_frame==24 && kit_knock_asks>0);
             kit_knock_done=1;
             for(k=0;k<20 && live->knocked;k++)tick(1);
         }
         up_at=(float)sv.time;
         printf("knockout (%s): up %.2f s after the fatigue came back, last knock frame %d\n",
                phase?"the send's clock":"the layout's",(double)(up_at-back_at),last_frame);
         assert(!live->knocked && AW_CombatKnockState(npc)==0 && last_frame==24);
         if(!phase)assert(up_at-back_at>1.2f && up_at-back_at<1.6f);
         else assert(up_at-back_at>5);
         tick(2);assert((int)npc->v.frame<21);                                  /* standing: out of the knock group */
     }
     AW_CombatClear();kit_knock_done=-1;p->v.health=60;}
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: Mevil Molor knocked out lies where his knockout's fall carries him and gets up there.
     * The knock rest hook (the engine's aw_corpse_rest.c walks the drawn root's place over the world) is asked from
     * where he was knocked with his layout's knock group (21), walks once per drawn frame (21, 22, 23: nothing new while
     * the middle frame is held), and its origin is taken: the ground under his drawn root, 3.5 over where he was knocked.
     * When the get-up ends he stands where his body lay, 18.2 units on (a forced walk at the end), not back where he was
     * knocked. The code before kept the origin where he was knocked and stood him up there: the body jumped back. With
     * dbg combat knockrest off (that earlier method) the hook is never asked and nothing moves him; a fight let go while
     * he is down stands him where he lay. */
    {int k,asks,kind=-2,on=-1;aw_fighter_t *live;vec3_t b,st,b2;
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333";
     aw_combat_knock_rest=test_knock_rest;knock_asks=knock_walks=knock_forced=0;
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];kit_knock_done=-1;
     assert(AW_CombatActorLoad("mevil molor",&f) && AW_CombatEngage(npc,&f,layout));tick(2);
     assert(!AW_CombatKnockRestRecord(npc,b,st,&kind,&on) && on==1);              /* standing: no knock record */
     live=(aw_fighter_t *)AW_CombatFighter(npc);assert(live);live->fatigue=-30;
     for(k=0;k<20 && live->knocked!=2;k++)tick(1);
     assert(live->knocked==2 && AW_CombatKnockRestRecord(npc,b,st,&kind,&on) && on==1);
     tick(2);
     assert(knock_asks>=1 && knock_first_seen==21 && VectorCompare(knock_base_seen,b));
     assert(npc->v.origin[0]==b[0] && npc->v.origin[1]==b[1] && npc->v.origin[2]==b[2]+knock_lift);
     assert(AW_CombatKnockRestRecord(npc,NULL,st,&kind,NULL) && kind==1 &&
            st[0]==b[0]+knock_travel[0] && st[1]==b[1]+knock_travel[1] && st[2]==b[2]);
     tick(100);assert(live->knocked==2 && knock_walks==3 && !knock_forced);         /* 21, 22, 23; the hold: nothing new */
     for(k=0;k<1000 && live->fatigue<0;k++)tick(1);
     for(k=0;k<400 && live->knocked;k++)tick(1);
     printf("knock rest: asked %d times, %d walks (%d forced), up at %.2f %.2f %.2f, knocked at %.2f %.2f %.2f\n",
            knock_asks,knock_walks,knock_forced,(double)npc->v.origin[0],(double)npc->v.origin[1],(double)npc->v.origin[2],
            (double)b[0],(double)b[1],(double)b[2]);
     assert(!live->knocked && knock_forced==1 && knock_walks==5);                   /* 24, and the forced one at the end */
     assert(npc->v.origin[0]==b[0]+knock_travel[0] && npc->v.origin[1]==b[1]+knock_travel[1] && npc->v.origin[2]==b[2]);
     assert(!AW_CombatKnockRestRecord(npc,b2,st,&kind,&on));                       /* up: no knock record */
     /* the earlier method: never asked, the origin stays where he was knocked */
     AW_CombatClear();run("aw_combat_cmd knockrest off");asks=knock_asks;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];npc->v.origin[2]=b[2];
     assert(AW_CombatEngage(npc,&f,layout));tick(2);
     live=(aw_fighter_t *)AW_CombatFighter(npc);assert(live);live->fatigue=-30;
     for(k=0;k<20 && live->knocked!=2;k++)tick(1);
     assert(live->knocked==2 && AW_CombatKnockRestRecord(npc,b2,st,&kind,&on) && on==0);
     tick(50);assert(knock_asks==asks && VectorCompare(npc->v.origin,b2));
     run("aw_combat_cmd knockrest on");
     /* let go while down: he stands where his body lay */
     tick(2);assert(knock_asks>asks && npc->v.origin[2]==b2[2]+knock_lift);
     assert(AW_CombatActorEnd(npc));
     assert(npc->v.origin[0]==b2[0]+knock_travel[0] && npc->v.origin[1]==b2[1]+knock_travel[1] && npc->v.origin[2]==b2[2]);
     /* no hook (the earlier engine): nothing moves him */
     aw_combat_knock_rest=NULL;VectorCopy(b2,npc->v.origin);
     assert(AW_CombatEngage(npc,&f,layout));tick(2);
     live=(aw_fighter_t *)AW_CombatFighter(npc);assert(live);live->fatigue=-30;
     for(k=0;k<20 && live->knocked!=2;k++)tick(1);
     VectorCopy(npc->v.origin,b);tick(50);assert(VectorCompare(npc->v.origin,b));
     AW_CombatClear();kit_knock_done=-1;p->v.health=60;
     printf("knock rest ok: lies %.1f over where it was knocked, stands up %.1f on\n",(double)knock_lift,
            (double)sqrt(knock_travel[0]*knock_travel[0]+knock_travel[1]*knock_travel[1]));}
    /* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69: the player's punch on a resident in no fight ("a guard", a sure hit). Its
     * awareness check (aw_combat_noticed) says it notices the player (one who does not sneak): an ordinary blow; it does
     * not (a sneak attack): the critical strike, four times the fatigue the same punch takes (OpenMW 0.53 npc.cpp hit
     * 643-656). Asked once, at the first blow. The code before took every first blow as on an unaware victim: both
     * were critical, and nothing was asked. */
    {extern int (*aw_combat_noticed)(struct edict_s *victim) __attribute__((weak));
     float lost[2];int k,who,was_h2h=aw_character.skills[AW_SK_H2H];const aw_fighter_t *vf;
     aw_character.skills[AW_SK_H2H]=100;
     for(who=0;who<2;who++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;
         resident->v.solid=SOLID_BBOX;resident->v.health=0;
         resident->v.origin[0]=p->v.origin[0]-20;resident->v.origin[1]=p->v.origin[1];
         p->v.v_angle[1]=180;target=resident;noticed_answer=!who;noticed_asks=0;
         if(&aw_combat_noticed)aw_combat_noticed=test_noticed;
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
         for(k=0;k<60 && !AW_CombatFighter(resident);k++)tick(1);
         fields[1][0]._float=2;
         vf=AW_CombatFighter(resident);assert(vf);lost[who]=vf->fatigue_max-vf->fatigue;
         printf("first blow (%s): its fatigue %.1f lost, the awareness asked %d time(s)\n",
                who?"unaware":"it notices you",(double)lost[who],noticed_asks);
         assert(noticed_asks==1);
     }
     assert(lost[0]>0 && fabsf(lost[1]-4*lost[0])<.01f);
     if(&aw_combat_noticed)aw_combat_noticed=NULL;
     AW_CombatClear();aw_character.skills[AW_SK_H2H]=was_h2h;target=npc;p->v.health=60;tick(60);}
    /* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69: the daedroth (its own attacks; its table here has two attack groups,
     * own_attacks 2) swings at the player 30 times: every swing's type is 0 or 1, the groups it has, both seen, the kit
     * asked at every swing (OpenMW 0.53 character.cpp 894-907: the group rolled, the damage by its number; the pick
     * shows the group of that number, aga_animpick_test.c). The code before rolled a creature's blow among all three
     * types apart from the group shown: the third attack's damage from a creature with two attack groups. */
    {int k,seen[3]={0,0,0},swings=0,in_swing=0;float sec,hit,q;aw_fighter_t a;
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
     assert(AW_CombatActorLoad("daedroth",&a) && a.creature==1 && !a.weapon);
     own_attacks=2;own_asks=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<6000 && swings<30;k++){
         tick(1);
         if(AW_CombatSwingClock(npc,&sec,&hit,&q) && q>=0){
             if(!in_swing){int t=AW_CombatAttackType(npc);assert(t>=0 && t<3);seen[t]++;swings++;in_swing=1;}
         }else in_swing=0;
     }
     printf("creature attack types: chop %d, slash %d, thrust %d of %d swings; the kit asked %d times\n",seen[0],seen[1],
            seen[2],swings,own_asks);
     assert(swings==30 && seen[0] && seen[1] && !seen[2] && own_asks>=30);
     AW_CombatClear();own_attacks=0;p->v.health=60;}
    /* Slice f of the action loop (v0.0.74): after an attack a creature waits fCombatDelayCreature, a person
     * fCombatDelayNPC, each plus 0.01 x a roll of 0..99, at most 0.9 more (OpenMW 0.53 aicombat.cpp startAttackIfReady
     * 697-699); the settings here are 1 and 0.1. Before v0.0.74 every fighter waited the person's delay.
     * COMBAT-ATTACK-DELAY-CUT-BY-THINK-74: the delay counts down 0.25 s (the reaction time) at each reaction that finds
     * the fighter ready to attack, after the swing's end, and that reaction starts nothing (startAttackIfReady 662-702),
     * so the next swing waits at least one reaction past the first one after the end: over 40 swings each, Mevil
     * Molor's shortest wait from the end of one swing to the start of the next is at least the shortest reaction
     * (0.15 s; 0.06 s on the engine before, whose thinks took their whole time since the last think off the delay, the
     * swing's end included) and the daedroth's at least four (its delay of 1 to 1.9 s in steps of 0.25), longer than
     * his. */
    {int k,who,att,gaps;float end,least[2],gap;aw_fighter_t a;const aw_fighter_t *f;
     for(who=0;who<2;who++){
         AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];
         if(who==0)assert(AW_CombatActorLoad("daedroth",&a) && a.creature==1 && !a.weapon);
         else assert(AW_CombatActorLoad("mevil molor",&a) && !a.creature);
         assert(AW_CombatEngage(npc,&a,NULL));
         for(k=0,att=0,gaps=0,end=-1,least[who]=99;k<20000 && gaps<40;k++){
             tick(1);
             if(!(f=AW_CombatFighter(npc)))break;
             if(att && !f->attacking)end=(float)sv.time;
             else if(!att && f->attacking && end>=0){gap=(float)sv.time-end;if(gap<least[who])least[who]=gap;gaps++;}
             att=f->attacking;
         }
         assert(gaps==40);
     }
     printf("attack delays: the shortest wait between swings %.2f s for the creature, %.2f s for the person\n",
            (double)least[0],(double)least[1]);
     if(least[1]<.15f-1e-3f)fprintf(stderr,"attack delays: the person swung %.2f s after a swing's end\n",(double)least[1]);
     assert(least[1]>=.15f-1e-3f && least[0]>=4*.15f-1e-3f && least[1]<least[0]);
     AW_CombatClear();p->v.health=60;}
    /* Slice g of the action loop (v0.0.74): at each reaction a fighter asks whether it can fight
     * its target at all (OpenMW 0.53 aicombataction.cpp canFight 378-455; aicombat.cpp attack 226-243). It cannot: a
     * water creature whose target is not even knee deep in the water (389-393); anyone whose target is hidden by magic
     * and not noticed (383-387); a creature that only walks against a swimming target (408-412); a bipedal or flightless
     * one against a target levitating above its reach in an exterior (414-435); a walker whose target is straight above
     * or below it out of reach (451-452). Then, against the player, after a hit attempt between them it flees (and stays
     * in its fight), else its fight ends. Each case one second of frames from its start; the engine before asked none of
     * this, and every one of these fights went on. */
    {aw_fighter_t a;int k,state[2],fled;unsigned long swings;float was_z=p->v.origin[2];
     extern int (*aw_combat_noticed)(struct edict_s *victim) __attribute__((weak));
     /* a: a creature that only swims, the player on land: its fight ends at its first reaction */
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];npc->v.origin[2]=0;
     memset(&kinds_record,0,sizeof(kinds_record));kinds_record.kind=1;kinds_record.record_flags=AWR_SWIMS;kinds_actor=npc;
     assert(AW_CombatActorLoad("daedroth",&a) && a.creature==1);
     assert(AW_CombatEngage(npc,&a,NULL));tick(50);state[0]=AW_CombatActorState(npc);
     /* the player knee deep: it fights, and swings at him; then he steps out of the water: it flees, still fighting */
     AW_CombatClear();water_top=5;   /* his knee (a quarter of his height over his feet: 4.2) in the water */
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0,swings=AW_CombatStats()->npc_swings;k<2000 && AW_CombatStats()->npc_swings==swings;k++)tick(1);
     tick(30);water_top=-1e9f;tick(50);
     state[1]=AW_CombatActorState(npc);fled=AW_CombatActorFleeing(npc);
     printf("can fight, a water creature: the player on land: its fight %s; knee deep, swung at, then out: %s\n",
            state[0]?"goes on":"ends",state[1]!=1?"its fight ended":fled?"it flees, still fighting":"it fights on");
     assert(state[0]==0 && AW_CombatStats()->npc_swings>swings && state[1]==1 && fled);
     /* b: the player invisible (Invisibility 1): unnoticed (the awareness check says no) its fight ends; noticed, on */
     AW_CombatClear();kinds_actor=NULL;npc->v.origin[0]=p->v.origin[0]-100;
     aw_combat_effect_magnitude=test_fx;fx_on=p;fx_effect=AW_EFFECT_INVISIBILITY;fx_size=1;
     if(&aw_combat_noticed)aw_combat_noticed=test_noticed;
     assert(AW_CombatActorLoad("mevil molor",&a) && !a.creature);
     for(k=0;k<2;k++){
         AW_CombatClear();noticed_answer=k;noticed_asks=0;
         assert(AW_CombatEngage(npc,&a,NULL));tick(50);state[k]=AW_CombatActorState(npc);
         assert(noticed_asks>=1);
     }
     printf("can fight, the player invisible: unnoticed its fight %s, noticed it %s\n",state[0]?"goes on":"ends",
            state[1]==1?"fights on":"stops");
     assert(state[0]==0 && state[1]==1);
     if(&aw_combat_noticed)aw_combat_noticed=NULL;
     /* c: the player levitating (Levitate 5), his feet 100 units up and 80 aside: in an exterior out of its reach (its
      * fight ends), in an interior not (on; it stands where it is: under him it would be straight below, e) */
     fx_effect=AW_EFFECT_LEVITATE;fx_size=5;p->v.origin[2]=was_z+100;npc->v.origin[0]=p->v.origin[0]-80;stationary=1;
     for(k=0;k<2;k++){
         AW_CombatClear();interior_map=k;
         assert(AW_CombatEngage(npc,&a,NULL));tick(50);state[k]=AW_CombatActorState(npc);
     }
     printf("can fight, the player levitating above: in an exterior its fight %s, in an interior %s\n",
            state[0]?"goes on":"ends",state[1]==1?"on":"ended");
     assert(state[0]==0 && state[1]==1);
     /* e: the player straight above him, not levitating: its fight ends (interior or not) */
     AW_CombatClear();interior_map=1;fx_on=NULL;stationary=0;npc->v.origin[0]=p->v.origin[0];
     assert(AW_CombatEngage(npc,&a,NULL));tick(50);
     printf("can fight, the player straight above: its fight %s\n",AW_CombatActorState(npc)?"goes on":"ends");
     assert(AW_CombatActorState(npc)==0);
     /* f, DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75: the same place after its harmful spell reached the player (the host's landing,
      * aw_mwhost.c AW_MwscriptLandFrom, tells the fight: AW_CombatHitAttempt): a hit attempt between them, so it flees,
      * still fighting, as after a blow (aicombat.cpp 233-242). Dagoth Ur fought the maintainer with spells from his
      * balcony; he dropped to the bridge below it, straight under him, and the fight ended: the spell was no attempt. */
     {extern void AW_CombatHitAttempt(edict_t *a,edict_t *v) __attribute__((weak));
      if(!&AW_CombatHitAttempt)fprintf(stderr,"can fight: no AW_CombatHitAttempt (a fighter's spell is no hit attempt)\n");
      assert(&AW_CombatHitAttempt);
      AW_CombatClear();
      assert(AW_CombatEngage(npc,&a,NULL));
      AW_CombatHitAttempt(npc,p);tick(50);
      state[0]=AW_CombatActorState(npc);fled=AW_CombatActorFleeing(npc);
      printf("can fight, the player straight above after its spell reached him: %s\n",
             state[0]!=1?"its fight ended":fled?"it flees, still fighting":"it fights on");
      assert(state[0]==1 && fled);
      /* the player's own spell is not counted here (AW_CombatSpellHit counts it): the same place, its fight ends */
      AW_CombatClear();
      assert(AW_CombatEngage(npc,&a,NULL));
      AW_CombatHitAttempt(p,npc);tick(50);
      assert(AW_CombatActorState(npc)==0);}
     interior_map=0;p->v.origin[2]=was_z;aw_combat_effect_magnitude=NULL;
     /* d: the player swimming, 100 units off: a creature that only walks gives its fight up, a bipedal one not */
     p->v.waterlevel=2;npc->v.origin[0]=p->v.origin[0]-100;kinds_actor=npc;
     assert(AW_CombatActorLoad("daedroth",&a) && a.creature==1);
     for(k=0;k<2;k++){
         AW_CombatClear();memset(&kinds_record,0,sizeof(kinds_record));kinds_record.kind=1;
         kinds_record.record_flags=(unsigned char)(AWR_WALKS|(k?AWR_BIPEDAL:0));
         assert(AW_CombatEngage(npc,&a,NULL));tick(50);state[k]=AW_CombatActorState(npc);
     }
     printf("can fight, the player swimming: a walking creature's fight %s, a bipedal one's %s\n",
            state[0]?"goes on":"ends",state[1]==1?"goes on":"ends");
     assert(state[0]==0 && state[1]==1);
     AW_CombatClear();p->v.waterlevel=0;kinds_actor=NULL;npc->v.origin[0]=p->v.origin[0]-20;p->v.health=60;}
    /* COMBAT-MISS-SIDESTEP-OFF-LEDGE-75: the player's sidestep on a missed blow (the AmiWind style, aw_combat_miss 1, the
     * default) ends only on ground he can stand on within a step down (sStepSizeDown 62). On a ledge whose edge is 9 units
     * to his right, a run of misses never carries his box off it: the first step is taken, the next stops at the edge and
     * goes left. The code before asked only for a free box, so the dev9 run in Indoranyon walked him off Qorwynn's ledge
     * into the water 150 units below in six misses; here he went past the edge at the second miss. */
    {aw_fighter_t g;int k;float was_at[3],was_view=p->v.v_angle[1],was_move=p->v.movetype,start,lowest;
     float was_side[2]={p->v.mins[1],p->v.maxs[1]};unsigned long misses;
     for(k=0;k<3;k++)was_at[k]=p->v.origin[k];
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;
     p->v.v_angle[1]=0;p->v.movetype=MOVETYPE_WALK;p->v.waterlevel=0;   /* facing +x: his right is -y */
     p->v.mins[1]=-7.12f;p->v.maxs[1]=7.12f;                           /* the player's box across (world.qc) */
     start=lowest=p->v.origin[1];ledge_edge=start-9;ledge_on=1;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];npc->v.origin[2]=0;
     assert(AW_CombatActorLoad("mevil molor",&g));g.health=g.health_max=100000;
     assert(AW_CombatEngage(npc,&g,NULL));
     misses=AW_CombatStats()->npc_misses;
     for(k=0;k<200000 && AW_CombatStats()->npc_misses<misses+8;k++){
         tick(1);if(p->v.origin[1]<lowest)lowest=p->v.origin[1];
     }
     misses=AW_CombatStats()->npc_misses-misses;
     printf("sidestep on a ledge: %lu misses; he went %.2f to his right, his box's side %.2f over the floor's edge "
            "(over 0: still on it)\n",misses,(double)(start-lowest),(double)(lowest+p->v.maxs[1]-ledge_edge));
     assert(misses>=8);
     assert(start-lowest>=9.5f);                       /* the style stays: the first whole step (10) is taken */
     assert(lowest+p->v.maxs[1]>ledge_edge);           /* never off the ledge */
     ledge_on=0;AW_CombatClear();p->v.movetype=was_move;p->v.v_angle[1]=was_view;
     p->v.mins[1]=was_side[0];p->v.maxs[1]=was_side[1];
     for(k=0;k<3;k++)p->v.origin[k]=was_at[k];
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.health=60;}
    /* CREATURE-SHIELD-NEVER-BLOCKS-69: a creature with the weapon-and-shield flag whose row equips a longsword and an
     * iron shield (the daedroth's row here) gets the shield on its sheet: its condition 300 and the catalogue's class
     * (heavy), and it blocks the player's blow as a person does (OpenMW combat.cpp blockMeleeAttack: any blocker with an
     * inventory). The code before took the weapon alone: no shield, no block. */
    {aw_fighter_t a;int k,blocks;
     extern int (*aw_combat_armour_class)(const char *id) __attribute__((weak));
     static const char *layout="idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                               "knock:21:4:0.6667 death:25:6:0.3333 block:31:4:0.3333";
     if(&aw_combat_armour_class)aw_combat_armour_class=test_armour_class;
     creature_armed=1;playground=1;inv_n=2;inv[0].item=42;inv[0].count=1;inv[0].equipped=1;
     inv[1].item=43;inv[1].count=1;inv[1].equipped=1;armour_asks=0;
     assert(AW_CombatActorLoad("daedroth",&a) && a.creature && a.weapon==2);
     printf("creature shield: weapon %d, shield %d (condition %.0f, class %d), class asked %d\n",a.weapon,a.shield,
            (double)a.shield_health_max,a.shield_class,armour_asks);
     assert(a.shield && a.shield_health==300 && a.shield_health_max==300 && a.shield_class==2 && armour_asks==1);
     assert(a.armor==0);                                                  /* a creature's shield adds no rating */
     model.numframes=48;aw_combat_settings.iBlockMinChance=100;aw_combat_settings.iBlockMaxChance=100;
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.v_angle[1]=180;target=npc;
     kit_drawing=1;assert(AW_CombatEngage(npc,&a,layout));tick(20);
     blocks=AW_CombatStats()->npc_blocks;
     p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
     for(k=0;k<60 && AW_CombatStats()->npc_blocks==blocks;k++)tick(1);
     fields[1][0]._float=2;
     assert(AW_CombatStats()->npc_blocks==blocks+1);
     printf("creature shield ok: the daedroth blocked the player's blow with its shield\n");
     AW_CombatClear();aw_combat_settings.iBlockMinChance=10;aw_combat_settings.iBlockMaxChance=50;model.numframes=31;
     kit_drawing=0;creature_armed=0;playground=0;inv_n=0;p->v.health=60;
     if(&aw_combat_armour_class)aw_combat_armour_class=NULL;}
    /* PLAYER-RANGED-SHOT-MISSING-70: the player holds a bow and has 2 arrows in the ammunition slot; an actor that fights
     * the player stands 150 units ahead in the view. Each swing draws (bowPull) and at its hit key looses an arrow
     * (bowShoot) from the eye along the view: the arrow leaves the slot, flies, falls, and hurts the actor by a shot's
     * rule (the hit roll by Marksman, the bow's and the arrow's chop, armour); the third swing has no round: no shot, no
     * round spent, as the original cancels the attack. The engine before said the shot was not in it. */
    {aw_fighter_t b;const aw_fighter_t *vf;int k;float v0,h0,was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];
     edict_t *was_target=target;
     AW_CombatClear();p->v.health=1000;h0=p->v.health;p->v.button0=0;target=NULL;
     p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
     p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;               /* looking toward -x */
     resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=500;
     stationary=1;shot_body=resident;player_rounds=2;rounds_spent=0;bow_draws=bow_shoots=0;
     aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
     aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
     aw_combat_sound_event=test_sound_event;
     assert(AW_CombatEngage(resident,&b,NULL));
     vf=AW_CombatFighter(resident);assert(vf);v0=vf->health;
     for(k=0;k<3;k++){
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
         fields[1][0]._float=2;tick(100);                                  /* the swing, then the flight */
     }
     vf=AW_CombatFighter(resident);
     assert(rounds_spent==2 && player_rounds==0);                         /* two arrows shot, none for the third */
     assert(bow_shoots==2 && bow_draws==3);                               /* the release twice, the draw each swing */
     assert(vf && vf->health<v0);                                         /* the actor is hurt by the arrows */
     assert(p->v.health==h0);                                             /* never the shooter */
     printf("player shot ok: 2 arrows, the actor's health %.0f -> %.0f, draws %d, releases %d\n",(double)v0,
            (double)vf->health,bow_draws,bow_shoots);
     AW_CombatClear();shot_body=NULL;stationary=0;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;
     aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;aw_combat_sound_event=NULL;
     p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* PLAYER-SHOT-ROUND-NOT-KEPT-70: the player (in god mode, his shots free) shoots 40 iron arrows, not enchanted, at an
     * actor that fights him 150 units ahead, every one a hit (a sure Marksman): the struck actor keeps about a quarter of
     * them, each kept round given to it by its id (fProjectileThrownStoreChance 25, OpenMW 0.53 combat.cpp projectileHit
     * 295-309), as the rounds of an actor's shots are; then 20 enchanted rounds: none kept, the id never asked. The code
     * before kept none of the player's rounds. */
    {extern int (*aw_combat_player_round_id)(char *id,int capacity) __attribute__((weak));
     extern int (*aw_combat_keep_round)(struct edict_s *e,const char *id) __attribute__((weak));
     aw_fighter_t b;int k,kept_plain=0,was_flags=(int)p->v.flags,was_marksman=aw_character.skills[AW_SK_MARKSMAN];
     unsigned long hits0,misses0;float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];edict_t *was_target=target;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
     aw_character.skills[AW_SK_MARKSMAN]=200;                   /* the character's (the sheet takes it every frame) */
     p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
     p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
     resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=100000;
     stationary=1;shot_body=resident;round_keeper=resident;player_rounds=60;rounds_spent=0;
     round_enchanted=0;round_id_asks=rounds_kept=0;
     aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
     aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
     if(&aw_combat_player_round_id)aw_combat_player_round_id=test_player_round_id;
     if(&aw_combat_keep_round)aw_combat_keep_round=test_keep_round;
     assert(AW_CombatEngage(resident,&b,NULL));
     hits0=AW_CombatStats()->player_hits;misses0=AW_CombatStats()->player_misses;
     for(k=0;k<60;k++){
         if(k==40){kept_plain=rounds_kept;round_enchanted=1;round_id_asks=0;}
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
         fields[1][0]._float=2;tick(100);
     }
     printf("player rounds kept: %d of 40 plain rounds that hit, %d of 20 enchanted (%lu hits, %lu misses, %d spent; the "
            "id asked %d times for the enchanted)\n",kept_plain,rounds_kept-kept_plain,AW_CombatStats()->player_hits-hits0,
            AW_CombatStats()->player_misses-misses0,rounds_spent,round_id_asks);
     fflush(stdout);
     assert(rounds_spent==60 && AW_CombatStats()->player_hits-hits0==60);   /* every arrow shot and a hit */
     assert(kept_plain>=4 && kept_plain<=18);                               /* about a quarter */
     assert(rounds_kept==kept_plain && round_id_asks==0);                   /* never an enchanted one */
     AW_CombatClear();shot_body=NULL;stationary=0;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;
     aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;round_enchanted=0;round_keeper=NULL;
     if(&aw_combat_player_round_id)aw_combat_player_round_id=NULL;
     if(&aw_combat_keep_round)aw_combat_keep_round=NULL;
     aw_character.skills[AW_SK_MARKSMAN]=was_marksman;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* ACTOR-WEAPON-ALWAYS-ORDINARY-69 and PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74 (OpenMW 0.53 combat.cpp isNormalWeapon
     * 180-191, resistNormalWeapon 193-207, projectileHit 268-272; npc.cpp hit 603-625; weaponpriority.cpp rateWeapon
     * 82-86), dice off so every blow and shot in reach lands, on a target with Resist Normal Weapons 100:
     * a. an actor's blow with an iron longsword does nothing; with an enchanted or a silver one it hurts;
     * b. an actor's shot from a chitin bow with an enchanted or a silver arrow hurts;
     * c. an archer with only chitin arrows weighs its bow at 0 against it (its rounds would do nothing) and puts it away;
     * d. the player's shot from a plain bow with a plain arrow does nothing, with a silver arrow it hurts; from a magical
     *    bow with a plain arrow it hurts (the launcher is not ordinary).
     * Before, an actor's weapon and round always counted as ordinary (a. and b. did nothing), its weighing read the
     * resistance the last blow had left on its enemy's sheet (c. kept shooting), and the player's shot was judged by his
     * bow alone (d.'s silver arrow did nothing). */
    {int (*was_normal)(void)=aw_combat_player_weapon_normal;
     aw_fighter_t a,b;const aw_fighter_t *f;int k,run_no,was_flags=(int)p->v.flags,was_marksman=aw_character.skills[AW_SK_MARKSMAN];
     float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2],was_dice=1,lost[3];edict_t *was_target=target;unsigned long hits0;
     static const int blade[3]={60,65,61};static const char *const blade_name[3]={"an iron","an enchanted","a silver"};
     static const int round_row[3]={66,63,62};static const char *const round_name[3]={"enchanted","silver","chitin"};
     static const struct {int silver,magic,hurts;const char *what;} shot_runs[3]={{0,0,0,"a plain bow, a plain arrow"},
         {1,0,1,"a plain bow, a silver arrow"},{0,1,1,"a magical bow, a plain arrow"}};
     if(!&aw_combat_weapon_flags || !&aw_combat_player_round_normal)
         printf("FAIL: no catalogue flags for an actor's weapon or the player's round (every one counts as ordinary)\n");
     for(k=0;k<cvar_count;k++)if(!strcmp(cvars[k]->name,"aw_combat_dice"))was_dice=cvars[k]->value;
     Cvar_SetValue("aw_combat_dice",0);weapon_flag_asks=0;
     if(&aw_combat_weapon_flags)aw_combat_weapon_flags=test_weapon_flags;
     aw_combat_effect_magnitude=test_fx;fx_effect=AW_EFFECT_RESIST_NORMAL_WEAPONS;fx_size=100;
     /* a. an actor's blows on the player */
     for(run_no=0;run_no<3;run_no++){
         AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=330;npc->v.origin[1]=0;p->v.origin[0]=300;fx_on=p;
         assert(AW_CombatActorLoad("mevil molor",&a));
         memset(&spell_record,0,sizeof(spell_record));ranged_actor=1;arrows=0;inv_n=0;sheet_right=blade[run_no];
         hits0=AW_CombatStats()->npc_hits;
         assert(AW_CombatEngage(npc,&a,NULL));
         for(k=0;k<3000 && AW_CombatStats()->npc_hits<hits0+3;k++)tick(1);
         lost[run_no]=1000-p->v.health;
         printf("ordinary weapons: %s longsword's %lu blows on the player resisting ordinary weapons, health lost %.1f\n",
                blade_name[run_no],AW_CombatStats()->npc_hits-hits0,(double)lost[run_no]);
         fflush(stdout);
         assert(AW_CombatStats()->npc_hits>=hits0+3);
     }
     assert(lost[0]==0 && lost[1]>0 && lost[2]>0);
     /* b. and c. an actor's shots on the player from a chitin bow */
     for(run_no=0;run_no<3;run_no++){
         AW_CombatClear();p->v.health=1000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;fx_on=p;
         assert(AW_CombatActorLoad("mevil molor",&a));
         a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
         a.damage[0][0]=1;a.damage[0][1]=10;a.reach=1;a.speed=1;
         memset(&spell_record,0,sizeof(spell_record));
         ranged_actor=1;inv_n=2;inv[0].item=64;inv[0].count=1;inv[0].equipped=1;
         inv[1].item=round_row[run_no];inv[1].count=3;inv[1].equipped=0;sheet_right=64;
         removed=0;wields=0;wield_last=-99;shot_player=p;stationary=1;
         assert(AW_CombatEngage(npc,&a,NULL));
         for(k=0;k<3000 && removed<3 && (f=AW_CombatFighter(npc))!=NULL && f->weapon==10;k++)tick(1);
         tick(300);
         f=AW_CombatFighter(npc);
         printf("ordinary weapons: a chitin bow with %s arrows: %d shot, the archer holds weapon %d, the player's health "
                "%.1f of 1000\n",round_name[run_no],removed,f?f->weapon:-1,(double)p->v.health);
         fflush(stdout);
         if(run_no<2)assert(removed==3 && p->v.health<1000);                /* b. the rounds hurt */
         else assert(removed==0 && f && f->weapon==0 && p->v.health==1000);   /* c. the bow put away unshot */
     }
     /* d. the player's shots at an actor resisting ordinary weapons */
     for(run_no=0;run_no<3;run_no++){
         float v0;
         AW_CombatClear();p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
         aw_character.skills[AW_SK_MARKSMAN]=200;
         p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
         p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
         resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
         assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=100000;
         stationary=1;shot_body=resident;shot_player=NULL;player_rounds=10;rounds_spent=0;round_enchanted=0;fx_on=resident;
         round_silver=shot_runs[run_no].silver;bow_magic=shot_runs[run_no].magic;
         aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
         aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
         aw_combat_player_weapon_normal=test_bow_normal;
         if(&aw_combat_player_round_normal)aw_combat_player_round_normal=test_round_normal;
         assert(AW_CombatEngage(resident,&b,NULL) && (f=AW_CombatFighter(resident))!=NULL);
         v0=f->health;
         for(k=0;k<3;k++){
             p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
             fields[1][0]._float=2;tick(100);
         }
         f=AW_CombatFighter(resident);
         printf("ordinary weapons: the player's shots, %s: %d spent, the actor's health %.1f -> %.1f\n",shot_runs[run_no].what,
                rounds_spent,(double)v0,f?(double)f->health:-1.0);
         fflush(stdout);
         assert(rounds_spent==3 && f && (shot_runs[run_no].hurts?f->health<v0:f->health==v0));
     }
     AW_CombatClear();Cvar_SetValue("aw_combat_dice",was_dice);
     if(&aw_combat_weapon_flags)aw_combat_weapon_flags=NULL;
     if(&aw_combat_player_round_normal)aw_combat_player_round_normal=NULL;
     aw_combat_effect_magnitude=NULL;fx_on=NULL;fx_size=0;fx_effect=0;round_silver=bow_magic=0;
     ranged_actor=0;inv_n=0;sheet_right=-1;shot_player=NULL;shot_body=NULL;stationary=0;
     memset(&spell_record,0,sizeof(spell_record));
     aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;
     aw_combat_player_weapon_normal=was_normal;aw_character.skills[AW_SK_MARKSMAN]=was_marksman;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;
     assert(&aw_combat_weapon_flags && &aw_combat_player_round_normal && weapon_flag_asks>0);
     printf("ordinary weapons ok: an actor's special blade and round hurt a target that resists ordinary weapons, its plain "
            "rounds are weighed at 0, the player's silver arrow hurts (%d catalogue asks)\n",weapon_flag_asks);}
    /* COMBAT-NO-CONDITION-33 (seen again), ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74 and ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69:
     * a. a sheet row of 12 fields (the builder's since v0.0.54) gives its fighter field 11: the mace at 650, the heavy
     *    shield at 300 and its class (the block's sound); a thrown weapon has no condition whatever the row says (OpenMW
     *    0.53 store.cpp 919-920). Before, only a row of 11 fields was read: every person fought with no condition.
     * b. Mevil's longsword at 1 point of its condition breaks on his first blow on the player (wear: at least 1 point a
     *    blow, combat.cpp reduceWeaponCondition 440-448): out of his hand at once (no put-away), his fists and their
     *    stance, never taken up again (rateWeapon 28: 0 health rates 0); with a second one of the same kind he takes
     *    that up, whole. Before, the broken one stayed in his hand and was weighed as whole again.
     * c. his heavy shield at 1 point breaks on the player's blow he blocks (blockMeleeAttack 150-156): off his arm (the
     *    item layer told its row), he blocks no more. Before, it stayed on the arm. */
    {aw_fighter_t a;const aw_fighter_t *f;int k,run_no,broke_at,was_wields,blocks,was_dice=1,stance;edict_t *was_target=target;
     unsigned long hits0,hits2;
     if(!&aw_combat_item_broke)printf("FAIL: no broken item told to the item layer\n");
     for(k=0;k<cvar_count;k++)if(!strcmp(cvars[k]->name,"aw_combat_dice"))was_dice=cvars[k]->value;
     /* a. */
     assert(AW_CombatActorLoad("mevil worn",&a));
     printf("condition from the sheet: weapon %.0f of %.0f, shield %.0f of %.0f, class %d, hit classes %08x\n",
            (double)a.weapon_health,(double)a.weapon_health_max,(double)a.shield_health,(double)a.shield_health_max,
            a.shield_class,a.hit_classes);
     fflush(stdout);
     assert(a.weapon_health==650 && a.weapon_health_max==650 && a.shield_health==300 && a.shield_health_max==300 &&
            a.shield_class==2 && a.hit_classes);
     assert(AW_CombatActorLoad("mevil darts",&a) && a.weapon==12 && a.weapon_health==0 && a.weapon_health_max==0);
     /* b. */
     Cvar_SetValue("aw_combat_dice",0);
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
         npc->v.origin[0]=330;npc->v.origin[1]=0;p->v.origin[0]=300;
         assert(AW_CombatActorLoad("mevil worn",&a));a.shield=0;a.weapon_health=1;
         memset(&spell_record,0,sizeof(spell_record));ranged_actor=1;arrows=0;
         inv_n=1;inv[0].item=60;inv[0].count=run_no?2:1;inv[0].equipped=1;sheet_right=60;wields=0;wield_last=-99;
         broke_at=-1;
         assert(AW_CombatEngage(npc,&a,NULL));hits0=AW_CombatStats()->npc_hits;   /* after the start: it counts anew */
         /* the frame its hand is emptied: its swing at 1 point of condition wears it to 0, hit or miss */
         for(k=0;k<3000 && broke_at<0;k++){
             int empties=wield_empties;
             tick(1);
             if(wield_empties>empties)broke_at=k;
         }
         f=AW_CombatFighter(npc);stance=AW_CombatWieldType(npc);
         printf("broken weapon, %d carried: the hand emptied in frame %d (blows %ld), in that frame weapon %d, the hand %d, "
                "stance %d\n",inv[0].count,broke_at,(long)(AW_CombatStats()->npc_hits-hits0),f?f->weapon:-1,wield_last,stance);
         fflush(stdout);
         assert(broke_at>=0 && f && f->weapon==0 && f->weapon_health==0 &&  /* out of the hand at once: its fists */
                wield_last==-1 && stance==-3);
         was_wields=wields;
         for(k=0;k<600;k++)tick(1);
         f=AW_CombatFighter(npc);stance=AW_CombatWieldType(npc);
         printf("broken weapon, %d carried: 600 frames on: weapon %d (condition %.0f), the hand %d, stance %d, %d changes, "
                "%lu blows\n",inv[0].count,f?f->weapon:-1,f?(double)f->weapon_health:-1.0,wield_last,stance,
                wields-was_wields,AW_CombatStats()->npc_hits-hits0);
         fflush(stdout);
         if(!run_no)assert(f && f->weapon==0 && wield_last==-1 && stance==-3 &&      /* never again: its fists */
                           wields==was_wields && AW_CombatStats()->npc_hits>hits0+1);
         else assert(f && f->weapon==2 && wield_last==60 && f->weapon_health>1);        /* the whole one */
     }
     /* c. (the dice back on: the block is a roll, aw_combat_rules.c blocks; at a chance of 100 it always blocks) */
     Cvar_SetValue("aw_combat_dice",was_dice);
     aw_combat_settings.iBlockMinChance=100;aw_combat_settings.iBlockMaxChance=100;broke_calls=0;broke_row=-9;
     if(&aw_combat_item_broke)aw_combat_item_broke=test_item_broke;
     model.numframes=48;kit_drawing=1;   /* the block group of the layout below, as the creature shield's */
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=p->v.origin[0]-20;npc->v.origin[1]=p->v.origin[1];p->v.v_angle[1]=180;target=npc;
     npc->v.angles[1]=0;   /* he faces the player (part b left him facing the other way) */
     assert(AW_CombatActorLoad("mevil worn",&a) && a.shield);a.shield_health=1;
     inv_n=0;sheet_right=-1;sheet_left=43;
     assert(AW_CombatEngage(npc,&a,"idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 "
                                   "knock:21:4:0.6667 death:25:6:0.3333 block:31:4:0.3333"));tick(20);
     blocks=AW_CombatStats()->npc_blocks;hits2=AW_CombatStats()->player_hits;tell(1);
     for(run_no=0;run_no<3;run_no++){   /* three swings: the first blocked breaks the shield, the others land */
         unsigned long hits1=AW_CombatStats()->player_hits,blocks1=AW_CombatStats()->npc_blocks;
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;
         for(k=0;k<60 && AW_CombatStats()->npc_blocks==blocks1 && AW_CombatStats()->player_hits==hits1;k++)tick(1);
         fields[1][0]._float=2;tick(60);
     }
     f=AW_CombatFighter(npc);
     printf("broken shield: blocks %lu, the player's hits %lu, the item layer told %d times (row %d), the shield %s\n",
            AW_CombatStats()->npc_blocks-blocks,AW_CombatStats()->player_hits-hits2,broke_calls,broke_row,
            f && f->shield?"on":"off");
     fflush(stdout);
     assert(AW_CombatStats()->npc_blocks==blocks+1 && broke_calls==1 && broke_row==43 && broke_actor==npc && f && !f->shield);
     assert(told.all==AW_CombatStats()->player_hits-hits2);tell(0);   /* the blocked blow is not told */
     AW_CombatClear();Cvar_SetValue("aw_combat_dice",was_dice);model.numframes=31;kit_drawing=0;
     aw_combat_settings.iBlockMinChance=10;aw_combat_settings.iBlockMaxChance=50;
     if(&aw_combat_item_broke)aw_combat_item_broke=NULL;
     ranged_actor=0;inv_n=0;sheet_right=-1;sheet_left=-1;memset(&spell_record,0,sizeof(spell_record));
     p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     assert(&aw_combat_item_broke);
     printf("broken weapons ok: field 11 read, a thrown weapon without condition, the broken weapon and shield gone\n");}
    /* ENCHANTING-61: an enchanted round's Cast When Strikes at its shot's hit (OpenMW 0.53 combat.cpp projectileHit 244-251
     * and 292-293). (1) The player (god mode, his shots free, Marksman 50: some miss) shoots 20 enchanted rounds at an
     * actor that fights him 150 units ahead: every hit casts once, never a miss (as many casts as hits), named with the
     * round's id, the player and the one struck, alive at the cast. (2) A round that kills (the actor at 1 health) casts on
     * it living, with the health it had before the shot; it dies after, once. (3) An enchantment whose own effects kill it
     * (a harmful spell's death): the shot adds no second death. (4) An archer's enchanted round (AITM 40) on the player:
     * cast with its row, as many casts as its hits. (5) A round not enchanted: no cast (its id asked for the keeping only,
     * as before). The engine
     * before cast nothing from a round, and this does not build. (The archer's arrow, AITM 40 of this fixture, reads as
     * enchanted: its row's enchantment is 0, not AW_ACTOR_NONE.) */
    {extern int (*aw_combat_player_round_id)(char *id,int capacity) __attribute__((weak));
     extern void (*aw_combat_shot_enchant)(struct edict_s *shooter,struct edict_s *victim,const char *id,int item);
     aw_fighter_t b,a;int k,run_no,deaths,was_flags=(int)p->v.flags,was_marksman=aw_character.skills[AW_SK_MARKSMAN];
     unsigned long hits0,misses0;float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];edict_t *was_target=target;
     edict_t was_resident=*resident;
     for(run_no=0;run_no<4;run_no++){
         AW_CombatClear();*resident=was_resident;p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
         aw_character.skills[AW_SK_MARKSMAN]=run_no?200:50;
         p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
         p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
         resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
         assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=run_no==1?1:100000;
         stationary=1;shot_body=resident;player_rounds=60;rounds_spent=0;round_enchanted=run_no<3;round_id_asks=0;
         charms=0;charm_kill=run_no==2;charm_state=-1;charm_health=-1;charm_item=-2;charm_id[0]=0;
         charm_shooter=charm_victim=NULL;deaths=voices[AW_VOICE_DEATH];
         aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
         aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
         if(&aw_combat_player_round_id)aw_combat_player_round_id=test_player_round_id;
         aw_combat_shot_enchant=test_shot_enchant;
         assert(AW_CombatEngage(resident,&b,NULL));
         hits0=AW_CombatStats()->player_hits;misses0=AW_CombatStats()->player_misses;
         for(k=0;k<(run_no?5:20) && AW_CombatSlotState(resident,NULL)!=2;k++){
             p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
             fields[1][0]._float=2;tick(100);
         }
         printf("enchanted rounds, run %d: %d cast of %lu hits (%lu misses, %d spent, the id asked %d times: %s), the one "
                "struck %s at the cast with %.0f health, now %s, %d deaths\n",run_no,charms,
                AW_CombatStats()->player_hits-hits0,AW_CombatStats()->player_misses-misses0,rounds_spent,round_id_asks,
                charm_id,charm_state==1?"alive":"not alive",(double)charm_health,
                AW_CombatSlotState(resident,NULL)==2?"dead":"alive",voices[AW_VOICE_DEATH]-deaths);
         fflush(stdout);
         if(run_no==3){   /* (5) not enchanted: its id asked once a shot for the keeping (PLAYER-SHOT-ROUND-NOT-KEPT-70) */
             assert(charms==0 && !charm_id[0] && round_id_asks==5 && rounds_spent==5 &&
                    AW_CombatStats()->player_hits-hits0==5);
             continue;
         }
         assert((unsigned long)charms==AW_CombatStats()->player_hits-hits0 && charms>0);   /* every hit, never a miss */
         assert(round_id_asks==rounds_spent && !strcmp(charm_id,"iron arrow"));
         assert(charm_shooter==p && charm_victim==resident && charm_item==-1 && charm_state==1);
         if(run_no==0)assert(rounds_spent==20 && AW_CombatStats()->player_misses-misses0>0 && voices[AW_VOICE_DEATH]==deaths);
         else assert(charms==1 && AW_CombatSlotState(resident,NULL)==2 && voices[AW_VOICE_DEATH]==deaths+1);
         if(run_no==1)assert(charm_health==1);                    /* living, its health before the shot */
         if(run_no==2)assert(charm_health==100000);
     }
     /* (4) the archer's round on the player */
     AW_CombatClear();*resident=was_resident;charm_kill=0;p->v.health=1000;p->v.flags=(float)was_flags;p->v.origin[0]=300;p->v.origin[1]=0;
     p->v.origin[2]=was_z;p->v.view_ofs[2]=was_eye;p->v.v_angle[1]=0;
     npc->v.solid=SOLID_BBOX;npc->v.health=0;npc->v.origin[0]=500;npc->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
     /* stationary: out of arrows an archer closes in by hand (ACTOR-RANGED-COMBAT-MISSING-66), and that blow is no round's
      * hit; with the archer held in place every hit counted here is a shot (gate 17767: 3 casts of 4 hits, stationary 0) */
     ranged_actor=1;arrows=3;removed=0;shot_player=p;shot_body=NULL;stationary=1;charms=0;charm_item=-2;
     assert(AW_CombatEngage(npc,&a,NULL));hits0=AW_CombatStats()->npc_hits;tell(1);
     for(k=0;k<3000 && removed<3;k++)tick(1);
     tick(300);
     printf("enchanted rounds, an archer's: %d cast of %lu hits on the player, row %d, the archer at %.0f (from 500)\n",charms,
            AW_CombatStats()->npc_hits-hits0,charm_item,(double)npc->v.origin[0]);
     fflush(stdout);
     assert(removed==3 && charms>0 && (unsigned long)charms==AW_CombatStats()->npc_hits-hits0);
     assert(told.shots==(unsigned long)charms && told.all==told.shots && told.from==npc && told.on==p && told.damage>0);tell(0);
     assert(charm_shooter==npc && charm_victim==p && charm_item==40 && !charm_id[0]);
     AW_CombatClear();ranged_actor=0;shot_player=NULL;stationary=0;aw_combat_shot_enchant=NULL;
     aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;
     if(&aw_combat_player_round_id)aw_combat_player_round_id=NULL;
     round_enchanted=0;aw_character.skills[AW_SK_MARKSMAN]=was_marksman;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: an enchanted round that meets no actor casts its Cast When Strikes where it
     * stopped, for its area effects (OpenMW 0.53 projectilemanager.cpp 624-630 and combat.cpp projectileHit 293: every
     * round that stops comes there, its victim empty on the world; read, not copied). (1) The player (god mode) shoots 5
     * enchanted rounds while he fights an actor off their line: no body on their path, each falls to the floor ahead of
     * him and casts once where it stopped (on the floor, z 0, ahead of him), with the round's id, never as a hit on anyone.
     * (2) Rounds not enchanted cast nothing. (3) The archer's enchanted rounds (AITM 40) with no body at the player's place
     * here: each passes him and casts on the floor beyond, with its row. The engine before cast nothing there and had no
     * such hook (weak: NULL), so this fails on it by its first check. */
    {extern int (*aw_combat_player_round_id)(char *id,int capacity) __attribute__((weak));
     extern void (*aw_combat_shot_enchant)(struct edict_s *shooter,struct edict_s *victim,const char *id,int item);
     extern void (*aw_combat_shot_enchant_at)(struct edict_s *shooter,const float at[3],const char *id,int item)
         __attribute__((weak));
     aw_fighter_t b,a;int k,run_no,was_flags=(int)p->v.flags,was_marksman=aw_character.skills[AW_SK_MARKSMAN];
     float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];edict_t *was_target=target,was_resident=*resident;
     printf("enchanted rounds on no actor: the cast where they stop is %s\n",&aw_combat_shot_enchant_at?"bound":"missing");
     fflush(stdout);
     assert(&aw_combat_shot_enchant_at);
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();*resident=was_resident;p->v.health=1000;p->v.button0=0;target=NULL;
         p->v.flags=(float)(was_flags|FL_GODMODE);aw_character.skills[AW_SK_MARKSMAN]=200;
         p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
         p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
         resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=300;
         assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=100000;
         stationary=1;shot_body=NULL;player_rounds=60;rounds_spent=0;round_enchanted=run_no==0;round_id_asks=0;
         charms=0;walls=0;wall_item=-2;wall_id[0]=0;wall_shooter=NULL;wall_at[0]=wall_at[1]=wall_at[2]=-1;
         aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
         aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
         if(&aw_combat_player_round_id)aw_combat_player_round_id=test_player_round_id;
         aw_combat_shot_enchant=test_shot_enchant;aw_combat_shot_enchant_at=test_shot_enchant_at;
         assert(AW_CombatEngage(resident,&b,NULL));
         for(k=0;k<5;k++){
             p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
             fields[1][0]._float=2;tick(100);
         }
         printf("enchanted rounds on no actor, run %d: %d spent, %d cast where they stopped (%s, the last at %.0f %.0f %.0f),"
                " %d cast as a hit\n",run_no,rounds_spent,walls,wall_id,(double)wall_at[0],(double)wall_at[1],
                (double)wall_at[2],charms);
         fflush(stdout);
         assert(rounds_spent==5 && charms==0);
         if(run_no==1){assert(walls==0);continue;}   /* (2) not enchanted: nothing */
         assert(walls==5 && wall_shooter==p && wall_item==-1 && !strcmp(wall_id,"iron arrow"));
         assert(wall_at[2]==0 && wall_at[0]<600 && wall_at[1]>-1 && wall_at[1]<1);   /* on the floor, ahead of him */
     }
     /* (3) the archer's rounds: no body at the player's place, each falls to the floor beyond him */
     AW_CombatClear();*resident=was_resident;p->v.health=1000;p->v.flags=(float)was_flags;p->v.origin[0]=300;p->v.origin[1]=0;
     p->v.origin[2]=was_z;p->v.view_ofs[2]=was_eye;p->v.v_angle[1]=0;
     npc->v.solid=SOLID_BBOX;npc->v.health=0;npc->v.origin[0]=500;npc->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&a));
     a.weapon=10;a.weapon_skill=AW_SK_MARKSMAN;a.skills[AW_SK_MARKSMAN]=200;a.shield=0;
     a.damage[0][0]=5;a.damage[0][1]=20;a.reach=1;a.speed=1;
     ranged_actor=1;arrows=3;removed=0;shot_player=NULL;shot_body=NULL;stationary=1;charms=0;walls=0;wall_item=-2;
     wall_shooter=NULL;
     assert(AW_CombatEngage(npc,&a,NULL));
     for(k=0;k<3000 && removed<3;k++)tick(1);
     tick(600);
     printf("enchanted rounds on no actor, an archer's: %d of %d spent cast where they stopped (row %d, the last at %.0f %.0f"
            " %.0f), %d cast as a hit\n",walls,removed,wall_item,(double)wall_at[0],(double)wall_at[1],(double)wall_at[2],charms);
     fflush(stdout);
     assert(removed==3 && walls==3 && charms==0 && wall_shooter==npc && wall_item==40);
     assert(wall_at[2]==0 && wall_at[0]<300);                   /* past the player, on the floor */
     AW_CombatClear();ranged_actor=0;shot_player=NULL;stationary=0;aw_combat_shot_enchant=NULL;aw_combat_shot_enchant_at=NULL;
     aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;
     if(&aw_combat_player_round_id)aw_combat_player_round_id=NULL;
     round_enchanted=0;aw_character.skills[AW_SK_MARKSMAN]=was_marksman;*resident=was_resident;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* GYM-MARKSMAN-STATION-74 (STATS-GYM-73): the stats gym's shot observer (aw_combat_shot_seen, declared in aw_combat.c,
     * set by aw_gym.c). The player (god mode, his shots free, Marksman 50: some miss) shoots 30 arrows at an actor that
     * fights him 150 units ahead, then one turned away and down at the floor. Every arrow is seen loosed (the bow's skill)
     * and then rolled on the actor, its outcome seen before its skill use: a hit trains Marksman once (one of no effect
     * too), a miss never (OpenMW 0.53 combat.cpp projectileHit 244-276); the arrow at the floor is seen stopped on
     * nothing, no use. The engine before had no observer (weak here, so this file builds there and fails by its check). */
    {extern void (*aw_combat_shot_seen)(struct edict_s *p,struct edict_s *t,int event,float strength,const aw_swing_t *out,
                                        const aw_fighter_t *a,const aw_fighter_t *v) __attribute__((weak));
     aw_fighter_t b;int k,uses0,was_flags=(int)p->v.flags,was_marksman=aw_character.skills[AW_SK_MARKSMAN];
     float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];edict_t *was_target=target;unsigned long hits0;
     assert(&aw_combat_shot_seen);                                        /* the observer exists */
     AW_CombatClear();p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
     aw_character.skills[AW_SK_MARKSMAN]=50;
     p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
     p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
     resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=100000;
     stationary=1;shot_body=resident;player_rounds=31;rounds_spent=0;round_enchanted=0;
     aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
     aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
     aw_combat_shot_seen=test_shot_seen;memset(&seen_shot,0,sizeof(seen_shot));
     assert(AW_CombatEngage(resident,&b,NULL));
     uses0=skill_uses[AW_SK_MARKSMAN];hits0=AW_CombatStats()->player_hits;tell(1);
     for(k=0;k<31;k++){
         if(k==30){p->v.v_angle[0]=45;p->v.v_angle[1]=0;}                /* the last one away from it, down at the floor */
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
         fields[1][0]._float=2;tick(100);
         assert(!seen_shot.flying);                                       /* each shot ended before the next */
         assert(skill_uses[AW_SK_MARKSMAN]==seen_shot.uses_at_end+seen_shot.last_hit);   /* the use after the roll */
     }
     printf("shot observer: %d loosed, %d rolled (%d hits, %d misses), %d stopped on %s; Marksman uses %d\n",
            seen_shot.loosed,seen_shot.rolled,seen_shot.hits,seen_shot.misses,seen_shot.stopped,
            seen_shot.on?"an edict":"nothing",skill_uses[AW_SK_MARKSMAN]-uses0);
     fflush(stdout);
     assert(rounds_spent==31 && seen_shot.loosed==31 && seen_shot.rolled==30 && seen_shot.stopped==1 && !seen_shot.on);
     assert(seen_shot.hits>0 && seen_shot.misses>0 && seen_shot.skill==AW_SK_MARKSMAN && seen_shot.weapon==10);
     assert(skill_uses[AW_SK_MARKSMAN]-uses0==seen_shot.hits);           /* a hit trains, a miss and a stop never */
     assert(AW_CombatStats()->player_hits-hits0==(unsigned long)seen_shot.hits);   /* the observer's hits are the game's */
     assert(told.shots==(unsigned long)seen_shot.hits && told.all==told.shots && told.from==p && told.on==resident);
     assert(told.damage>0);tell(0);                                       /* no miss and no stopped shot is told */
     AW_CombatClear();shot_body=NULL;stationary=0;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;
     aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;aw_combat_shot_seen=NULL;
     aw_character.skills[AW_SK_MARKSMAN]=was_marksman;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[0]=0;p->v.v_angle[1]=0;
     target=was_target;p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* GYM-SHOOT-LINE-END-EXTRA-SHOT-74 (STATS-GYM-73): a fight that begins while the player's swing plays out does not make
     * that swing a new one. (1) The stats gym's shooting line, as the v0.0.74-dev4 session played it: a full draw at the
     * partner 40 units ahead, the shot rolled on it while the bow's swing still plays; then the line ends and lets its
     * fight go, and its fight starts again on sight, a new encounter (no other hostile). The code before took the swing
     * under way as a new one there (begin_encounter set the punch's start back): a second arrow left at no draw, "swing
     * 0%", a round the line never pressed for; the same after a partner put back (its fight a new encounter after the
     * kill). (2) The fists: the first punch on a resident in no fight starts its fight, and the code before struck the same
     * punch a second time at no strength. One swing, one blow. */
    {extern void (*aw_combat_shot_seen)(struct edict_s *p,struct edict_s *t,int event,float strength,const aw_swing_t *out,
                                        const aw_fighter_t *a,const aw_fighter_t *v) __attribute__((weak));
     aw_fighter_t b;int k,was_flags=(int)p->v.flags;float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2],start;
     edict_t *was_target=target;unsigned long swings;
     AW_CombatClear();p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
     p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
     p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
     resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=560;resident->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=100000;
     stationary=1;shot_body=resident;player_rounds=5;rounds_spent=0;
     aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
     aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
     if(&aw_combat_shot_seen)aw_combat_shot_seen=test_shot_seen;
     memset(&seen_shot,0,sizeof(seen_shot));
     assert(AW_CombatEngage(resident,&b,NULL) && AW_CombatHostiles()==1);      /* the line's fight */
     p->v.button0=1;tick(1);fields[1][0]._float=3;start=(float)sv.time;fields[1][1]._float=start;
     for(k=0;k<50 && !rounds_spent;k++)tick(1);                                /* held to the release: the full draw */
     p->v.button0=0;                                                           /* let go as the arrow leaves */
     for(;k<50 && AW_CombatStats()->player_hits+AW_CombatStats()->player_misses<1;k++)tick(1);   /* it reaches the actor */
     assert(rounds_spent==1 && AW_CombatStats()->player_hits+AW_CombatStats()->player_misses==1);
     assert(sv.time-start<.85f);                                               /* the swing still plays (0.9 s) */
     assert(AW_CombatActorEnd(resident) && !AW_CombatHostiles());              /* the line ends: its fight let go */
     assert(AW_CombatEngage(resident,&b,NULL) && AW_CombatHostiles()==1);      /* on sight again: a new encounter */
     for(;k<50;k++)tick(1);                                                    /* the rest of the swing */
     fields[1][0]._float=2;tick(100);
     printf("a fight begun in the swing's tail: %d round(s) spent, %d arrow(s) loosed (one swing)\n",rounds_spent,
            &aw_combat_shot_seen?seen_shot.loosed:-1);
     fflush(stdout);
     assert(rounds_spent==1);                                                  /* no second arrow at no draw */
     if(&aw_combat_shot_seen)assert(seen_shot.loosed==1);
     /* (2) the fists: the first punch on a resident in no fight, which starts its fight */
     AW_CombatClear();shot_body=NULL;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;aw_combat_player_round=NULL;
     aw_combat_player_spend_round=NULL;if(&aw_combat_shot_seen)aw_combat_shot_seen=NULL;
     aw_combat_scene();p->v.health=100000;p->v.button0=0;p->v.origin[0]=300;p->v.origin[1]=0;
     resident->v.solid=SOLID_BBOX;resident->v.health=0;
     resident->v.origin[0]=p->v.origin[0]-20;resident->v.origin[1]=p->v.origin[1];
     p->v.v_angle[1]=180;target=resident;
     assert(!AW_CombatFighter(resident) && !AW_CombatHostiles());
     player_blow();tick(1);
     swings=AW_CombatStats()->player_swings;                                   /* counted from its fight's start */
     printf("the first punch that starts a fight: %lu blow(s) struck (one swing)\n",swings);
     fflush(stdout);
     assert(AW_CombatFighter(resident) && swings==1);
     AW_CombatClear();stationary=0;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[0]=0;p->v.v_angle[1]=0;
     target=was_target;p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: a fight that starts before an actor's first think runs that think first
     * (the actors' hook), then holds the think the actor has after it. world.qc aw_npc spawns an actor with no box and
     * not solid, and its first think (aw_npc_floor) a tenth of a second later sets it up; the fight held that first think
     * until it ended, so the stats gym's partner put back after a kill, engaged the next frame, was fought with no box and
     * every shot passed through it (the v0.0.74-dev4 session: three shots stopped short and the bow line ended at one of
     * ten). The fight's end gives back its idle, not the first think again. */
    {extern void (*aw_combat_actor_stand)(struct edict_s *e) __attribute__((weak));
     aw_fighter_t b;edict_t was_resident=*resident;
     printf("the actors' first-think hook: %s\n",&aw_combat_actor_stand?"in the combat layer":"none");
     fflush(stdout);
     assert(&aw_combat_actor_stand);
     AW_CombatClear();aw_combat_actor_stand=test_actor_stand;stand_calls=stand_runs=0;
     assert(AW_CombatActorLoad("mevil molor",&b));
     resident->v.solid=SOLID_NOT;resident->v.maxs[2]=0;resident->v.health=0;
     resident->v.think=7;resident->v.nextthink=(float)sv.time+.1f;              /* spawned this frame */
     assert(AW_CombatEngage(resident,&b,NULL));
     printf("a fight started before the first think: %d first think(s) run, solid %d, height %.2f\n",stand_runs,
            (int)resident->v.solid,resident->v.maxs[2]);
     fflush(stdout);
     assert(stand_calls==1 && stand_pending>0);                                 /* asked before its think was held */
     assert(stand_runs==1 && resident->v.solid==SOLID_SLIDEBOX && resident->v.maxs[2]==33.25f);
     assert(resident->v.nextthink==0);                                          /* the fight holds its think */
     assert(AW_CombatActorEnd(resident));
     assert(resident->v.think==8 && resident->v.nextthink>0);                   /* its idle back after the fight */
     /* one that has stood up: its fight holds its idle, nothing else runs */
     resident->v.solid=SOLID_SLIDEBOX;resident->v.think=8;resident->v.nextthink=(float)sv.time+.3f;
     assert(AW_CombatEngage(resident,&b,NULL));
     assert(stand_calls==2 && stand_runs==1 && resident->v.nextthink==0);
     assert(AW_CombatActorEnd(resident) && resident->v.think==8 && resident->v.nextthink>0);
     AW_CombatClear();aw_combat_actor_stand=NULL;*resident=was_resident;}
    /* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70: the player's bow shot leaves at its group's release key (the animation kit's
     * share of the swing, here 0.2: the crossbow's, aw_combat_rules.c AW_CombatShotReleaseShare): 0.18 s into the 0.9 s
     * swing; with the share not known (NULL) at the punch's hit moment, 0.71 x 0.9 = 0.64 s, as every shot left before.
     * The code before shot at the hit moment either way. */
    {extern float (*aw_combat_shot_release)(int weapon) __attribute__((weak));
     float left[2],start;int k,run_no,was_flags=(int)p->v.flags;float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];
     edict_t *was_target=target;aw_fighter_t b;
     for(run_no=0;run_no<2;run_no++){
         AW_CombatClear();p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
         p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
         p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
         resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
         assert(AW_CombatActorLoad("mevil molor",&b));b.health=b.health_max=100000;
         stationary=1;shot_body=resident;player_rounds=5;rounds_spent=0;
         aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
         aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
         if(&aw_combat_shot_release)aw_combat_shot_release=run_no?NULL:test_shot_release;
         assert(AW_CombatEngage(resident,&b,NULL));
         p->v.button0=1;tick(1);fields[1][0]._float=3;start=(float)sv.time;fields[1][1]._float=start;p->v.button0=0;
         for(k=0;k<60 && !rounds_spent;k++)tick(1);
         left[run_no]=(float)sv.time-start;
         fields[1][0]._float=2;tick(100);
         printf("player shot release (%s): %.2f s into the 0.9 s swing\n",run_no?"the punch's hit moment":"the group's key",
                (double)left[run_no]);
         fflush(stdout);
         assert(rounds_spent==1);
     }
     assert(left[0]>.15f && left[0]<.22f);       /* 0.2 x 0.9 s, within a frame */
     assert(left[1]>.62f && left[1]<.68f);       /* 0.71 x 0.9 s */
     AW_CombatClear();shot_body=NULL;stationary=0;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;
     aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;
     if(&aw_combat_shot_release)aw_combat_shot_release=NULL;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* SHOT-UNAWARE-MELEE-CRITICAL-70: the player's arrow (the weakest draw, a sure Marksman) at a resident in no fight, "a
     * guard" (armour 1): once it notices him (aw_combat_noticed 1), once not (0). Unaware it takes the shot's x 1.5
     * (fCombatKODamageMult; 10.5 before armour, 9.59 after, against 7 and 6.13: 1.56 times), never the blow's critical x 4
     * (OpenMW 0.53 combat.cpp projectileHit 278-289). The code before: 28 before armour, 27.03 after, 4.41 times. */
    /* COMBAT-DIFFICULTY-NOT-SCALED-69: the third time at difficulty 100 (aw_difficulty, the Options > Prefs value): the
     * player's arrow on the guard who notices him does x 0.8 after armour (combat/common.lua adjustDamageForDifficulty);
     * before, no difficulty. */
    {extern int (*aw_combat_noticed)(struct edict_s *victim) __attribute__((weak));
     float lost[3];int who,was_flags=(int)p->v.flags,was_marksman=aw_character.skills[AW_SK_MARKSMAN];
     float was_eye=p->v.view_ofs[2],was_z=p->v.origin[2];edict_t *was_target=target;const aw_fighter_t *vf;
     aw_character.skills[AW_SK_MARKSMAN]=200;
     for(who=0;who<3;who++){
         Cvar_SetValue("aw_difficulty",who==2?100.0f:0.0f);
         AW_CombatClear();p->v.health=1000;p->v.button0=0;target=NULL;p->v.flags=(float)(was_flags|FL_GODMODE);
         p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;
         p->v.v_angle[0]=0;p->v.v_angle[1]=180;p->v.v_angle[2]=0;
         resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=450;resident->v.origin[1]=0;
         stationary=1;shot_body=resident;player_rounds=1;rounds_spent=0;noticed_answer=who!=1;noticed_asks=0;
         if(&aw_combat_noticed)aw_combat_noticed=test_noticed;
         aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
         aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
         assert(!AW_CombatFighter(resident));
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
         fields[1][0]._float=2;tick(100);
         vf=AW_CombatFighter(resident);assert(vf && rounds_spent==1);lost[who]=vf->health_max-vf->health;
         printf("shot on %s: %.2f health lost (asked %d)\n",who==1?"the unaware":who?"one that notices you, difficulty 100":
                "one that notices you",(double)lost[who],noticed_asks);
         fflush(stdout);
     }
     Cvar_SetValue("aw_difficulty",0);
     assert(lost[0]>6 && lost[0]<6.3f);                         /* 7 x 7 / 8 */
     assert(lost[1]/lost[0]>1.45f && lost[1]/lost[0]<1.7f);     /* x 1.5 before armour, not x 4 */
     assert(fabsf(lost[2]-lost[0]*.8f)<.02f);                   /* difficulty 100: x 0.8 after armour */
     if(&aw_combat_noticed)aw_combat_noticed=NULL;
     AW_CombatClear();shot_body=NULL;stationary=0;aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;
     aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;aw_character.skills[AW_SK_MARKSMAN]=was_marksman;
     p->v.flags=(float)was_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;target=was_target;
     p->v.view_ofs[2]=was_eye;p->v.origin[2]=was_z;}
    /* PLAZA-FABRICANTS-LIVE-AT-START-67 (Tribunal.esm, the game data's numbers): the Plaza's Verminous Fabricant
     * fabricant_verm_attack, reference 24388 of Tribunal.esm (key 4218692), Fight 100, script fab_attack_2 ("if
     * FabAttack == 1 enable ... else disable"), disables itself at its first run on a game that never started An Attack
     * on Mournhold. Disabled, it starts no fight by any route (the ambient aggro, StartCombat, a crime, an ally's join, a
     * resumed fight of the change list all engage here); before v0.0.67 it attacked on sight from 2,506 original units,
     * drawn again by its fight's mover. A body's slot is no fight and is still laid; enabled, it fights again. */
    {aw_fighter_t fab;
     AW_CombatClear();aw_combat_scene();p->v.health=1000;p->v.button0=0;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-100;npc->v.origin[1]=p->v.origin[1];npc->v.nextthink=2;
     assert(AW_CombatActorLoad("mevil molor",&fab));fab.fight=100;
     fields[2][4]._float=4218692;disabled_refs[0]=4218692;
     assert(!AW_CombatEngage(npc,&fab,NULL) && AW_CombatHostiles()==0 && !AW_CombatFighter(npc));
     assert(AW_CombatSlotState(npc,NULL)==0 && !AW_PlayerInCombat());
     tick(20);assert(AW_CombatHostiles()==0 && npc->v.nextthink==2);   /* no fight: its own think untouched */
     /* the level 50 Gaenor (gaenor_b, key 4218889, Gaenor_bScript: Disable while MS_Natural < 25) alike */
     fields[2][4]._float=4218889;disabled_refs[1]=4218889;assert(!AW_CombatEngage(npc,&fab,NULL));
     /* a body (a saved death laid down again) keeps its slot whatever its state: no fight */
     fields[3][4]._float=4218692;assert(AW_CombatLayCorpse(resident) && AW_CombatSlotState(resident,NULL)==2);
     assert(AW_CombatHostiles()==0);
     AW_CombatClear();fields[3][4]._float=0;
     /* the same reference enabled again (FabAttack 1: its script's Enable): it fights */
     disabled_refs[0]=disabled_refs[1]=0;fields[2][4]._float=4218692;
     assert(AW_CombatEngage(npc,&fab,NULL) && AW_CombatHostiles()==1);
     AW_CombatClear();fields[2][4]._float=0;
     printf("disabled actors ok: key 4218692 and 4218889 refused while disabled, a body laid, the enabled one fights\n");}
    /* GAENOR-ATTACKS-AT-START-67: the fight slots name edicts; a server spawn (any map change: a door, a teleport, a
     * load, in Vvardenfell or Mournhold alike) frees the old map's edicts and the new map's take the same memory, so a
     * slot kept over it read as a fight of the new map's actor at that edict number (the actors' change list captured it
     * during the map's first window tick and resumed it). Measured on v0.0.67-dev3: the two Verminous Fabricants
     * fighting in Plaza Brindisi Dorom (its 2nd and 4th actors, keys 4218689 and 4218692) became both Gaenors of the
     * Temple Courtyard (its 2nd and 4th, keys 4218593 and 4218889; Fight 30, no script of theirs attacks), and Dravil
     * Indrano and Gureryne Selvilo of the Great Bazaar. Here first a plain map change in Vvardenfell: a mudcrab of the
     * Seyda Neen shore (Morrowind.esm reference 341046, Fight 83) in a fight, then a door, and the next map's resident
     * (here reference 128964, Fargoth, Fight 30) takes its edict; the Mournhold case after it. */
    {aw_fighter_t crab,fab;
     AW_CombatClear();aw_combat_scene();p->v.health=1000;
     assert(AW_CombatActorLoad("mevil molor",&crab));crab.fight=83;
     npc->v.solid=SOLID_BBOX;npc->v.origin[0]=p->v.origin[0]-100;npc->v.origin[1]=p->v.origin[1];
     fields[2][4]._float=341046;assert(AW_CombatEngage(npc,&crab,NULL) && AW_CombatSlotState(npc,NULL)==1);
     /* the map changes: SV_SpawnServer drops the old server's fights before the new map's entities spawn */
     tell(1);AW_CombatServerReset();
     assert(told.maps==1 && !told.all);tell(0);   /* SERIAL-CONSOLE-PLAIN-TERMINAL-78: the last hit is the old map's */
     npc->v.netname=add_string("Fargoth");fields[2][4]._float=128964;      /* the new map's resident at that edict */
     assert(AW_CombatSlotState(npc,NULL)==0 && !AW_CombatFighter(npc) && AW_CombatHostiles()==0);
     assert(!AW_PlayerInCombat() && !AW_CombatRetryAvailable());
     /* Mournhold: two fighters in the Plaza, then the Temple Courtyard's actors at their edicts */
     assert(AW_CombatActorLoad("mevil molor",&fab));fab.fight=100;
     fields[2][4]._float=4218689;fields[3][4]._float=4218692;resident->v.solid=SOLID_BBOX;
     assert(AW_CombatEngage(npc,&fab,NULL) && AW_CombatEngage(resident,&fab,NULL) && AW_CombatHostiles()==2);
     AW_CombatServerReset();
     fields[2][4]._float=4218593;fields[3][4]._float=4218889;              /* gaenor, gaenor_b */
     assert(AW_CombatSlotState(npc,NULL)==0 && AW_CombatSlotState(resident,NULL)==0 && AW_CombatHostiles()==0);
     AW_CombatServerReset();                                                 /* nothing kept: nothing dropped */
     fields[2][4]._float=fields[3][4]._float=0;aw_combat_scene();
     printf("server spawn ok: no fight of the old map reaches the new map's actors\n");}
    /* NPC-STRIP-ALL-72: a body placed dead at the start (aw_corpse) is dead as a fight's body is (OpenMW 0.51
     * mwclass/npc.cpp 340-342, 589; mechanicsmanagerimp.cpp 1682): the slot state reads dead with health 0, no fight
     * takes it, a harmful spell on it is no attack. Fails on the code before: state 0 (no fight), so its body was never
     * searched, and a blow or a spell started a fight with it. */
    {float h=5;int keep=resident->v.classname,before=AW_CombatHostiles();
     resident->v.classname=add_string("aw_corpse");
     assert(AW_CombatSlotState(resident,&h)==2 && h==0);
     assert(AW_CombatActorLoad("mevil molor",&f) && !AW_CombatEngage(resident,&f,NULL) && AW_CombatHostiles()==before);
     assert(AW_CombatSpellHit(resident,0,1)==1 && AW_CombatHostiles()==before && AW_CombatSlotState(resident,NULL)==2);
     resident->v.classname=keep;assert(AW_CombatSlotState(resident,NULL)==0);
     printf("placed dead ok: a body placed dead is dead, no fight takes it\n");}
    /* NPC-WEREWOLF-FIGHTS-ARMED-68 (v0.0.68): a character a script turned fights as the original's werewolf (OpenMW 0.51
     * mechanicsmanagerimp.cpp setWerewolf, aicombataction.cpp prepareNextAction 170-174, combat.cpp getHandToHandDamage
     * 489-514). Mevil Molor (a steel mace and a chitin shield on its sheet, two spells and the magicka for two casts on
     * its record) turned: its claws only (no weapon, no shield, unarmoured, no load), not one spell read or cast, its
     * blows health damage and never fatigue; its UndoWerewolf in the fight gives the mace and the shield back (and its
     * spells are weighed again), a BecomeWerewolf takes them again. A turned hand-to-hand fighter (the guard) on another
     * actor wounds it at once (claws x 25); the player in werewolf form fights with his claws: his worn sword and shield
     * do not count and his blows are health damage. Fails on the code before: the mace, the shield and two casts, and the
     * hand-to-hand blows of the turned guard and of the player were fatigue damage. */
    {aw_fighter_t a,b;const aw_fighter_t *w;int k;
     extern int (*aw_combat_werewolf)(struct edict_s *e);extern float (*aw_combat_claw_mult)(void);
     AW_CombatClear();aw_combat_scene();p->v.health=100000;p->v.button0=0;npc->v.solid=SOLID_BBOX;npc->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.origin[1]=0;
     aw_combat_werewolf=test_werewolf;aw_combat_claw_mult=test_claw_mult;were_edict=npc;were_on=1;
     assert(AW_CombatActorLoad("mevil molor",&a) && a.weapon==4 && a.shield);
     spell_actor=1;cast_paid=1;magicka=20;magicka_changes=0;spell_reads=0;
     assert(AW_CombatEngage(npc,&a,NULL));
     w=AW_CombatFighter(npc);
     assert(w && !w->weapon && !w->shield && w->weapon_skill==AW_SK_H2H && !w->damage[0][1] && !w->hit_classes);
     assert(w->encumbrance==0 && w->armor>9.38f && w->armor<9.39f);   /* Unarmored 38: (0.1 x 38) x (0.065 x 38) */
     for(k=0;k<3000 && AW_CombatStats()->npc_hits<3;k++)tick(1);
     assert(AW_CombatStats()->npc_hits>=3 && AW_CombatStats()->taken_health>0 && AW_CombatStats()->taken_fatigue==0);
     assert(magicka_changes==0 && spell_reads==0 && AW_CombatStats()->npc_casts==0 && AW_CombatStats()->npc_spell_choices==0);
     printf("werewolf ok: claws only, %ld hits for %.1f health, no fatigue blow, no spell read or cast\n",
            (long)AW_CombatStats()->npc_hits,(double)AW_CombatStats()->taken_health);
     /* UndoWerewolf during the fight: its own mace and shield again, its spells weighed again; BecomeWerewolf again */
     were_on=0;tick(10);
     w=AW_CombatFighter(npc);assert(w && w->weapon==4 && w->shield && w->weapon_skill==AW_SK_BLUNT && w->damage[0][1]==14);
     for(k=0;k<200 && spell_reads==0;k++)tick(1);
     assert(spell_reads>0);
     were_on=1;tick(10);
     w=AW_CombatFighter(npc);assert(w && !w->weapon && !w->shield);
     AW_CombatClear();spell_actor=0;cast_paid=0;
     /* a turned hand-to-hand fighter on another actor: health damage at the first blows (dice off: every blow lands) */
     Cvar_SetValue("aw_combat_dice",0);
     npc->v.health=resident->v.health=0;npc->v.solid=resident->v.solid=SOLID_BBOX;
     npc->v.origin[0]=1000;npc->v.origin[1]=0;resident->v.origin[0]=1020;resident->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatActorLoad("a guard",&b) && !b.weapon);
     /* the victim's mace swings slowly (speed 0.05: 24 s a swing), so the guard's blows are never cut short by its */
     a.health=a.health_max=500;a.speed=.05f;b.health=b.health_max=5000;were_edict=resident;were_on=1;
     assert(AW_CombatEngageAgainst(npc,&a,resident,&b));
     for(k=0;k<1500 && AW_CombatFighter(npc) && AW_CombatFighter(npc)->health>=500;k++)tick(1);
     w=AW_CombatFighter(npc);
     if(!w || !(w->health<500) || w->dead)
         fprintf(stderr,"werewolf on an actor: after %ld ticks the victim %s (health %.1f, dead %d), the guard %s (health %.1f)\n",
                (long)k,w?"fights":"has no slot",w?(double)w->health:0.0,w?w->dead:-1,AW_CombatFighter(resident)?"fights":
                "has no slot",AW_CombatFighter(resident)?(double)AW_CombatFighter(resident)->health:0.0);
     assert(w && w->health<500 && !w->dead);
     printf("werewolf on an actor ok: the turned guard's claws took %.1f health in %ld ticks\n",(double)(500-w->health),(long)k);
     AW_CombatClear();were_on=0;
     /* the player in werewolf form: his worn sword and shield (the inventory adapter) do not count, his blows are his claws */
     aw_move_werewolf=1;aw_combat_equipment=test_equipment_apply;
     AW_CombatPlayerSheet(&a);
     assert(!a.weapon && !a.shield && a.weapon_skill==AW_SK_H2H && a.armor<12);
     aw_combat_equipment=NULL;
     resident->v.solid=SOLID_BBOX;resident->v.health=0;resident->v.origin[0]=p->v.origin[0]+20;resident->v.origin[1]=p->v.origin[1];
     p->v.v_angle[1]=0;target=resident;
     assert(AW_CombatActorLoad("a guard",&b));b.health=b.health_max=5000;
     assert(AW_CombatEngage(resident,&b,NULL));
     for(k=0;k<6 && AW_CombatStats()->player_hits<2;k++){
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
         fields[1][0]._float=2;tick(1);
     }
     assert(AW_CombatStats()->player_hits>=2 && AW_CombatStats()->dealt_health>0 && AW_CombatStats()->dealt_fatigue==0);
     printf("werewolf player ok: claws only, %ld blows for %.1f health, no fatigue blow\n",
            (long)AW_CombatStats()->player_hits,(double)AW_CombatStats()->dealt_health);
     AW_CombatClear();aw_move_werewolf=0;Cvar_SetValue("aw_combat_dice",1);target=npc;
     aw_combat_werewolf=NULL;aw_combat_claw_mult=NULL;p->v.health=60;}
    /* DBG-VANISH-72 (aw_vanish.h; OpenMW 0.51 actors.cpp engageCombat and aicombat.cpp isTargetMagicallyHidden: no actor
     * fights a target it cannot see): while the player has vanished the fight on him under way ends at vanish on
     * (AW_CombatVanishEnd), no fight on him starts (on sight, a script's StartCombat or a crime alike: the engage is
     * refused) and no blow reaches him, the world's damage takes nothing, and his own blows strike no one and start no
     * fight; a fight between two actors goes on; once vanish ends an actor engages him again. Fails on the code before:
     * no AW_CombatVanishEnd, the engage and its blows on the vanished player, the world damage, his blows on the guard. */
    {aw_fighter_t a,b;int k;float keep_flags=p->v.flags;unsigned long swings0,player_swings0;
     assert(AW_CombatVanishEnd);
     AW_CombatClear();aw_combat_scene();p->v.health=60;p->v.button0=0;p->v.flags=0;
     npc->v.solid=resident->v.solid=SOLID_BBOX;npc->v.health=resident->v.health=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;p->v.origin[0]=300;p->v.origin[1]=0;p->v.v_angle[1]=0;
     resident->v.origin[0]=1000;resident->v.origin[1]=0;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatEngage(npc,&a,NULL) && AW_CombatHostiles()==1);
     vanished=1;
     assert(AW_CombatVanishEnd()==1 && AW_CombatHostiles()==0 && !AW_CombatFighter(npc));
     assert(!AW_CombatEngage(npc,&a,NULL) && AW_CombatHostiles()==0 && !AW_CombatFighter(npc));
     swings0=AW_CombatStats()->npc_swings;
     for(k=0;k<400;k++)tick(1);
     assert(AW_CombatStats()->npc_swings==swings0 && p->v.health==60);
     AW_CombatHurtPlayer(25,"a test");assert(p->v.health==60);
     /* his blows on the guard beside him: no swing lands, no fight starts */
     resident->v.origin[0]=p->v.origin[0]+20;resident->v.origin[1]=p->v.origin[1];target=resident;
     player_swings0=AW_CombatStats()->player_swings;
     for(k=0;k<3;k++){
         p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
         fields[1][0]._float=2;tick(1);
     }
     if(AW_CombatStats()->player_swings!=player_swings0 || AW_CombatFighter(resident) || AW_CombatHostiles()){
         fprintf(stderr,"vanish: the player's blows: %ld swings, the guard %s, %d hostiles (expected none)\n",
                 (long)(AW_CombatStats()->player_swings-player_swings0),AW_CombatFighter(resident)?"fights":"is calm",
                 AW_CombatHostiles());
         assert(0);
     }
     /* two actors fight on while he is away */
     AW_CombatClear();Cvar_SetValue("aw_combat_dice",0);
     npc->v.origin[0]=1000;npc->v.origin[1]=0;resident->v.origin[0]=1020;resident->v.origin[1]=0;
     npc->v.health=resident->v.health=0;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatActorLoad("a guard",&b));
     a.health=a.health_max=5000;b.health=b.health_max=5000;
     assert(AW_CombatEngageAgainst(npc,&a,resident,&b));
     for(k=0;k<1500 && AW_CombatFighter(resident) && AW_CombatFighter(resident)->health>=5000;k++)tick(1);
     assert(AW_CombatFighter(npc) && AW_CombatFighter(resident) && AW_CombatFighter(resident)->health<5000);
     /* back: an actor engages him again */
     AW_CombatClear();Cvar_SetValue("aw_combat_dice",1);vanished=0;
     npc->v.origin[0]=500;npc->v.origin[1]=0;npc->v.health=0;
     assert(AW_CombatActorLoad("mevil molor",&a) && AW_CombatEngage(npc,&a,NULL) && AW_CombatHostiles()==1);
     printf("vanish ok: the fight on him ended, none started, no world damage, his blows struck no one; actors fight on\n");
     AW_CombatClear();p->v.flags=keep_flags;p->v.health=60;p->v.origin[0]=300;p->v.origin[1]=0;target=npc;}
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: a spell's damage on the player is taken as a blow's is. Each step of a damage
     * effect on his record (the real aw_effects.c) is told, and the combat layer adds it to the totals the automated
     * fights' "taken" reads; before, only the blows counted (a fight lost to an enemy's spells showed almost nothing
     * taken). A heal, a drain and another's loss are not the player's damage; at the death only what it took counts. */
    {aw_actor_t you_rec,other;float taken=AW_CombatStats()->taken_health;
     memset(&you_rec,0,sizeof(you_rec));you_rec.reference=AW_ACTOR_PLAYER_REF;you_rec.dyn_cur[0]=you_rec.dyn_base[0]=60;
     other=you_rec;other.reference=4321;
     AW_EffectsReset();
     assert(AW_EffectsLandBy(&you_rec,AW_EFFECT_POISON,AW_EFFECT_NO_ARG,2,3,0,4321));    /* Poison 2 a second for 3 s */
     assert(fabsf(AW_CombatStats()->taken_health-taken)<.001f);                          /* nothing yet: each second */
     for(i=0;i<3;i++)AW_EffectsTick(&you_rec,1);
     if(fabsf(you_rec.dyn_cur[0]-54)>=.001f || fabsf(AW_CombatStats()->taken_health-taken-6)>=.001f){
         fprintf(stderr,"spell damage: health %.1f (expected 54), taken %.1f more (expected 6)\n",
                 (double)you_rec.dyn_cur[0],(double)(AW_CombatStats()->taken_health-taken));
         assert(0);
     }
     assert(AW_EffectsLandBy(&you_rec,14,AW_EFFECT_NO_ARG,10,0,0,4321));                  /* Fire Damage 10 at once */
     assert(fabsf(you_rec.dyn_cur[0]-44)<.001f && fabsf(AW_CombatStats()->taken_health-taken-16)<.001f);
     assert(AW_EffectsLandBy(&you_rec,75,AW_EFFECT_NO_ARG,5,0,0,AW_ACTOR_PLAYER_REF));    /* Restore Health 5 */
     assert(AW_EffectsLandBy(&you_rec,18,AW_EFFECT_NO_ARG,5,2,0,4321));                   /* Drain Health 5 for 2 s */
     assert(fabsf(you_rec.dyn_cur[0]-44)<.001f);
     assert(AW_EffectsLandBy(&other,AW_EFFECT_POISON,AW_EFFECT_NO_ARG,7,0,0,AW_ACTOR_PLAYER_REF));   /* another's */
     assert(fabsf(other.dyn_cur[0]-53)<.001f && fabsf(AW_CombatStats()->taken_health-taken-16)<.001f);
     you_rec.dyn_cur[0]=3;assert(AW_EffectsLandBy(&you_rec,23,AW_EFFECT_NO_ARG,10,0,0,4321));   /* Damage Health 10 */
     assert(you_rec.dyn_cur[0]==0 && fabsf(AW_CombatStats()->taken_health-taken-19)<.001f);
     AW_EffectsReset();
     printf("spell damage ok: Poison, Fire Damage and Damage Health on the player taken (19), a heal, a drain and "
            "another's loss not\n");}
    /* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: what hurt the player last is the map's own. A new server (sv_main.c
     * SV_SpawnServer: AW_CombatServerReset) and a new scene (aw_combat_scene) forget it, so a walk that dies on the
     * next map, its clock past the old hurt's time, never names the old map's hurt. Fails on 30e2c3b714: kept across
     * both, "a test, 2.0 health" 1.0 s before */
    {extern const char *(*aw_combat_last_hurt)(float *ago);double keep_time=sv.time;float keep_flags=p->v.flags,ago;
     int k;const char *w;
     assert(aw_combat_last_hurt);
     for(k=0;k<2;k++){
         AW_CombatClear();p->v.flags=0;p->v.health=60;sv.time=5;ago=-1;
         AW_CombatHurtPlayer(2,"a test");
         w=aw_combat_last_hurt(&ago);
         if(strcmp(w,"a test, 2.0 health") || ago!=0){
             fprintf(stderr,"last hurt: \"%s\" %.1f s before (expected \"a test, 2.0 health\" 0.0)\n",w,(double)ago);
             assert(0);
         }
         if(k)aw_combat_scene();else AW_CombatServerReset();
         sv.time=6;ago=-1;w=aw_combat_last_hurt(&ago);   /* the next map's clock, past the hurt's own time */
         if(w[0]){
             fprintf(stderr,"last hurt after %s: \"%s\" %.1f s before (expected none)\n",k?"a new scene":"a new server",
                     w,(double)ago);
             assert(0);
         }
     }
     sv.time=keep_time;p->v.flags=keep_flags;p->v.health=60;AW_CombatClear();
     printf("last hurt ok: forgotten at a new server and at a new scene\n");}
    printf("combat ok: %ld steps, %ld sounds\n",(long)steps,(long)sounds);
    AW_CombatClear();assert(items_hidden>=items_shown);   /* every release hides them */
    return 0;
}
