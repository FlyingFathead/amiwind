/* SPDX-License-Identifier: GPL-2.0-or-later
 * Melee combat on the server's edicts, for every NPC (docs/COMBAT.md). The
 * rules are aw_combat_rules.c; this file feeds them from the edicts, moves
 * hostile NPCs with the companion's navigation (aw_npcpath.c + AW_ActorStep)
 * and resolves the player's punch at its strike frame.
 *
 * Quake first: a hostile NPC is an edict with a C think on Quake's cadence
 * (0.1 s, from SV_Physics after the companion), like the debug companion.
 * The player's punch stays the QuakeC hand animation (world.qc); this side
 * only watches its state and strikes at the hit key, so the progs CRC does
 * not change. Rolls come from one seeded generator per encounter.
 *
 * Cost per hostile NPC: one slot of about 1.9 KB with its kept spells (no allocation; sixteen slots and their retry
 * rows are about 34 KB resident, "dbg combat" says the bytes), one think per
 * 0.1 s (at most AW_PATH_TRACES search traces plus the step's own moves),
 * and per frame a pointer test and a frame index. Nothing runs while no NPC
 * is hostile apart from the player's fatigue return.
 *
 * Not saved: a save stores the NPCs' health (as before) but no combat
 * state; after loading, nobody is hostile.
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_npcpath.h"
#include "aw_combat.h"
#include "aw_combat_were.h"     /* the werewolf's claws (NPC-WEREWOLF-FIGHTS-ARMED-68): not in aw_combat.h (CHIM-keyed) */
#include "aw_items.h"
#include "aw_character.h"
#include "aw_levelup.h"
#include "aw_anim.h"
#include "aw_move.h"
#include "aw_hand_models.h"
#include "aw_ambient.h"
#include "aw_effects.h"
#include "aw_cast.h"
#include "aw_animkit.h"
#include "aw_state.h"           /* AW_INVENTORY_DROPS: the edicts kept for dropped items (ITEMS_KEPT) */
#include "aw_actor_clip.h"      /* a creature's own contact height (CREATURE-RACER-BODY-ABOVE-POSITION-69) */
#include "aw_glut.h"            /* the shots' sound moments, AW_SE_* (PLAYER-RANGED-SHOT-MISSING-70) */
#include "aw_vanish.h"          /* dbg vanish: the player not there for any fighter (DBG-VANISH-72) */
#include "aw_events.h"          /* dbg events attack (PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74) */
#include "aw_fightway.h"        /* a fighter's way over its room's path grid (ARCHER-WAITS-UNDER-PLAYER-79) */

#define SLOTS 4               /* fighters whose held weapon and shield have edicts kept for them on every map */
/* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: the fight slots. The original has no limit on the actors fighting at once
 * (OpenMW 0.51 mechanicsmanagerimp.cpp startCombat stacks an AiCombat package on the actor); the game's largest single
 * start is fifteen actors in one script tick (the Skaal village attack), and three scripts and one greeting start six
 * at the player. Four slots lost every StartCombat past the fourth. SLOTS above keeps its value and its one reader
 * (tools/map_engine_limits.py runtime_edicts: the edicts every map keeps free for held items); a fighter past those
 * draws its weapon and shield only while the map has edicts to spare beyond what is kept for others (items_spare).
 * aw_combat_slots (1..FIGHTS, not saved; "dbg combat slots N") lowers the slots in use for a comparison: 4 = the cap
 * before v0.0.68. Resident cost: sizeof(slot_t) and one retry row per slot, said by "dbg combat". */
#define FIGHTS 16
typedef char aw_fights_fit_the_list[AW_COMBAT_FIGHTERS_MAX>=FIGHTS?1:-1];
#define SCALE .25f              /* original units -> game units (tools/prepare_quake.py SCALE) */
#define STEP_UP 8.5f
enum {S_CHASE,S_SWING,S_HIT,S_KNOCK,S_DEAD,S_FLEE,S_BLOCK,S_DODGE,S_CAST};
enum {G_IDLE,G_RUN,G_ATTACK,G_HIT,G_KNOCK,G_DEATH,G_BLOCK,G_DODGEL,G_DODGER,G_CAST,G_COUNT};   /* G_CAST: DAGOTH-UR-NO-ANIMATIONS-65 */
#define G_REQUIRED 6            /* the groups a fighters.txt layout must have; block/dodge optional */
/* The dodge (AmiWind extension, docs/COMBAT.md): a quick step aside, 10 game units
 * (40 original) over 0.3 s, a real move through collision. */
#define DODGE_UNITS 10.0f
#define DODGE_SECONDS .3f
/* COMBAT-MISS-SIDESTEP-OFF-LEDGE-75: the player's step ends only on ground he can stand on within a step down (OpenMW
 * sStepSizeDown 62 original units, sv_phys.c AW_STEP_DOWN) */
#define DODGE_DROP 15.5f
/* the action loop (v0.0.74): the kinds of a fighter's next action (OpenMW 0.53 aicombataction.hpp: ActionWeapon,
 * ActionSpell, ActionEnchantedItem, ActionPotion, ActionFlee) */
enum {ACT_WEAPON,ACT_SPELL,ACT_ITEM,ACT_POTION,ACT_FLEE,ACT_KINDS};

typedef struct {
    edict_t *e;
    aw_fighter_t f;
    aw_path_t path;
    short base[G_COUNT];unsigned char count[G_COUNT];float step[G_COUNT];
    float hit_fraction;
    unsigned char state,attack,struck,group,rolled;      /* rolled: no death frames (stand-in) */
    float state_time,next_think,last_think,cooldown,strength,swing_time;
    /* ACTOR-ATTACK-ONE-CLOCK-69: the swing's own clock, set at its start (swing_clock): the share of swing_time at
     * which its blow lands or its shot leaves, and where both came from (0 no swing yet, 1 the layout's attack group
     * with hit_fraction, 2 the keys of the group the actor is seen to play, aw_animkit.c AW_AnimKitAttackTiming) */
    float swing_hit;unsigned char swing_clock;
    /* the same for a hit recovery, set at its start (start_hit): its time, from the layout's hit group (1) or the hitN
     * the actor is seen to play (2, aw_animkit.c AW_AnimKitHitTiming); ACTOR-HIT-CANCELS-OWN-ATTACK-69: hit_under 1 while
     * a person's hit recovery runs under its own swing, shot or cast (hit_recovery; ends with the attack, set_state) */
    float hit_time;unsigned char hit_clock,hit_under;
    unsigned char rising;       /* ACTOR-KNOCKOUT-NO-GET-UP-69: getting up from a knockout (knockout_ends) */
    /* the action loop (v0.0.74, action_turn): its next reaction, the end of its chosen action's cooldown
     * (a flight's 3 s, a potion's or an item's 0.75 s), its next sight test, the chosen action (ACT_*), ACT_FAR 1 when
     * the chosen spell or item is a ranged one (a Target or Self effect), SIGHT its target seen at the last test, READY
     * in range and in sight for it, APPROACH 1 after a reaction that found it out of range or out of sight, TURN_ON 1
     * while it turns to its target each frame (turn_frame) and SHOWN the action the readout last named. 20 bytes; the
     * four clocks they replace (the spells', the potions' twice, the flight's) were 16. */
    float react_at,act_until,sight_at;
    unsigned char act,act_far,sight,ready,approach,turn_on;short shown;
    signed char dodge_dir;      /* +1 right, -1 left */
    unsigned char has_block,has_dodge;
    float dodged;               /* units stepped of this dodge */
    func_t think;float nextthink;
    edict_t *item[AW_ITEMS_KINDS];  /* carried weapon/shield while fighting (aw_items.c) */
    /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the set held out of the hand while the draw plays up to its attach key (the
     * items' model indices kept aside, at most until items_hold_until) */
    unsigned char items_held;short item_model[AW_ITEMS_KINDS];float items_hold_until;
    float run_x;                /* the run group's own speed (layout X, units a second; 0: by time) */
    float step_carry;           /* ACTOR-MECHANICS-USE-STATS-66: the part of a game unit the last step left over */
    float gait;vec3_t gait_at;  /* WALK-CYCLES-57: seconds into the run group by distance, and where it was counted */
    signed char sound_group,sound_frame;   /* the group frame whose sound keys last played (CREATURE-ANIM-SOUND-54) */
    short target_num;           /* COMBAT-ACTOR-VS-ACTOR-62: the actor it fights (edict number), 0 = the player */
    /* NPC-NO-SPELLCASTING-65: the spell it chose (ASPT row, -1 its weapon), that spell's ranges, chance and range (map
     * units), and the cast under way: its release (seconds into S_CAST), end and the look */
    short spell;unsigned char spell_ranges,cast_left;
    float spell_chance,spell_range,cast_release,cast_end;
    int cast_look;
    /* its spells read once when the fight starts (the cheaper version: no disk read in the think after that): the
     * castable spells (ASPT row, cost, always-succeeds, their effects in sp_e/sp_m from FIRST, N of them) */
    unsigned char spells_cached,nspells,neffects;
    struct {short row;unsigned short cost;unsigned char first,n,always;} sp[32];
    aw_spell_effect_t sp_e[48];
    struct {uint32_t flags;float base_cost;int school;} sp_m[48];
    /* NPC-DRINK-POTIONS-74: its potions, read when it first weighs them (and again when a script or the console changes
     * what its record carries): each kind's AITM row, how many it carries, its effects in pot_e/pot_m from FIRST, N of
     * them; its record's change list as read; SPELL_RATING the rating of the spell choose_spell chose. About 280 bytes a
     * slot, 4.5 KB for the 16. */
    unsigned char potions_cached,npotions,npot_effects;
    struct {short item,count;unsigned char first,n;} pot[8];
    aw_spell_effect_t pot_e[10];
    struct {uint32_t flags;float base_cost;} pot_m[10];
    float spell_rating;unsigned long potion_sig;
    /* NPC-USE-MAGIC-ITEMS-74: its Cast When Used and Cast Once items, read with its potions: each one's AITM row, its
     * effects in mi_e/mi_m from FIRST, N of them, its enchantment's TYPE (0 cast once, 2 when used), WORN (an NPC's When
     * Used item counts only worn), its enchantment's cast cost and full charge; MITEM the one chosen as its next action
     * (its index + 1, 0 none: a cleared slot has none) and MITEM_RANGE the gap it casts from; CASTING_ITEM 1 while that
     * cast is under way. About 300 bytes. */
    unsigned char nmitems,nmi_effects,casting_item,mitem;
    struct {short item;unsigned char first,n,type,worn;float cost,full;} mi[4];
    aw_spell_effect_t mi_e[10];
    struct {uint32_t flags;float base_cost;} mi_m[10];
    float mitem_range;
    /* ACTOR-RANGED-COMBAT-MISSING-66: a bow, crossbow or thrown weapon on its sheet: the ammunition read once from its
     * live record (AITM row, rounds left, its chop), and 1 while the swing under way is a shot */
    unsigned char shooting,ammo_known,ammo_chop[2];
    short ammo_item;int ammo_left;
    /* ARENA-RANGED-NO-AMMO-69: its weapons weighed again when the rounds run out (rerate): the ranged weapon its sheet
     * opened with (AITM row, -1 none), the weapon in its hand now (-1 its fists), 1 once it changed weapons (the
     * stance follows: AW_CombatWieldType), 1 while its weapon is being put away (gone at the put-away's detach key, at
     * the latest at stow_until), the signature of its live record's changes last read (a script's or the console's
     * AddItem is seen by it), and the rounds spent by a fighter without a live record (its record's own list is read,
     * never written: the combat playground's fighters). About 32 bytes. */
    short ranged_item,wield_item;unsigned char wield,stowing;float stow_until;unsigned long inv_sig;
    struct {short item,count;} spent[4];
    /* NPC-WEREWOLF-FIGHTS-ARMED-68: 1 while its character is in werewolf form (a script's BecomeWerewolf: claws only,
     * aw_combat_were.h), and what its sheet held before (given back at UndoWerewolf, as the original's actor takes up
     * its best weapon again at its next action; about 48 bytes) */
    unsigned char were;
    /* ACTOR-FIGHT-WEAPON-NEVER-RERATED-69: 1 for a creature that came into the fight holding a weapon (the builder gave
     * it one: its record's "weapon and shield" flag, OpenMW hasInventoryStore); a person always weighs its weapons */
    unsigned char armed;
    /* ACTOR-LOAD-NOT-COUNTED-66: what its load was last read from (fighter_load): its record's change list, Burden less
     * Feather on it, its Strength (load_follow reads it again when one of them moved) */
    unsigned long load_sig;float load_fx,load_str;
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): 1 when its record gained or lost a bound weapon (AW_CombatWeighAgain):
     * its weapons are weighed again at its next think. v0.0.74: WORN_AGAIN 1 when it gained or lost a bound armour
     * piece (AW_CombatWornAgain): its sheet takes it at its next think (worn_bound), with what that changed: the armour
     * rating added (BOUND_ARMOR), the hit-sound bits of the slots bound pieces took (BOUND_HITS_MASK) and their own
     * bits before (BOUND_HITS_OWN), and its own shield while a bound shield is the one it blocks with. About 24 bytes. */
    unsigned char weigh_again,worn_again,bound_shield,own_shield,own_shield_class;
    float bound_armor,own_shield_health,own_shield_health_max;unsigned int bound_hits_mask,bound_hits_own;
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, part b): the same for every slot its record's worn set changed, not the
     * bound pieces' alone (worn_bound), and SHIELD_ITEM the shield it blocks with in place of its own (-1 none). */
    short shield_item;
    /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: the weapon that broke in its hand in this fight (its AITM row + 1, 0 none),
     * weighed at 0 from then on (weapon_broke) */
    short broken_item;
    struct {unsigned char weapon,weapon_skill,shield,shield_class,damage[3][2];unsigned int hit_classes;
            float reach,speed,weight,armor,weapon_health,weapon_health_max,shield_health,shield_health_max;} worn;
    /* CORPSE-SINKS-INTO-GROUND-70: where it fell (its origin at the death, set_state), the rest's state (0 none, 1 while
     * its death plays, 2 rested), the kind of its last rest (aw_corpse_rest.h AW_REST_*, -1 none yet) and the frame it
     * was last rested on (body_rest) */
    vec3_t rest_base;unsigned char rest;signed char rest_kind;short rest_frame;
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: where it was knocked down or out (its origin then, set_state), the knock rest's state
     * (0 none, 1 while its knock group plays, 2 once a walk gave knock_stand), the kind of its last walk, the drawn frame
     * and travel last walked (knock_rest) and where it stands up (knock_stand) */
    vec3_t knock_base,knock_stand;unsigned char knock_rest;signed char knock_kind;int knock_frame;float knock_seen[2];
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: 1 for an actor that cannot fight (AW_CombatCannotFight, set at the engage): its
     * slot only takes the blows, HitOnMe and the health bar; no target, no think of the fight, no swing, no sound */
    unsigned char passive;
    /* MAGIC-PARALYZE-DOES-NOT-HOLD-72: 1 while a Paralyze holds the fighter (paralysis_holds), asked again at held_at */
    unsigned char held;float held_at;
    /* the action loop (v0.0.74, slice g): its hit attempt actor (hit_attempt: an edict number, 0 none), the ways
     * it moves as its record says (move_kinds: MOVES_*, 0 not read yet) and 1 once it gives its fight up (fight_check) */
    short tried_with;unsigned char kinds,give_up;
    /* COMBAT-MUSIC-NEVER-ENDS-65: AWAY, why it last fled from the player (AWAY_*, 0 none since: it reached the player,
     * started an attack, came nearer, or a blow or shot passed between them), from when (AWAY_AT) and at what gap
     * (AWAY_GAP, game units); the battle music's hold (music_counts). 12 bytes.
     * CREATURE-HOSTILE-FLEES-67: OFF_GROUND 1 while it chases beyond the collision (offground_move), OFF_STALLS its
     * refused steps in a row there. 2 bytes more per fight in the 68040 build (its floats align to 2 bytes, so only one
     * of the two fits the byte after AWAY): 32 bytes over the 16 fights (config/engine-static-memory.json). */
    unsigned char away,off_ground,off_stalls;float away_at,away_gap;
} slot_t;
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72 (dbg combat): passive engages, the combat states refused to them, the fights on
 * sight refused to an actor that cannot fight, and the fight frames a passive slot stood through */
static unsigned long passive_engages,passive_states,passive_aggro,passive_frames;

aw_combat_settings_t aw_combat_settings;
aw_combat_ai_t aw_combat_ai;
static float were_level,were_flee_mod;     /* iWereWolfLevelToAttack, iWereWolfFleeMod (0: not in the image) */
/* NPC-WEREWOLF-FIGHTS-ARMED-68: fCombatDistanceWerewolfMod ("werewolf" line of combat/settings.txt; the original's
 * fallback when the image has none), and the hooks aw_mwhost.c sets: whether an actor is a character a script turned
 * (AW_MwscriptWerewolfNpc) and the global WerewolfClawMult now (a quest raises it). NULL: nobody is turned, the global's
 * default (the host tests). Declared here, not in aw_combat.h (the CHIM world stage keys it). */
static float were_distance_mod=AW_WERE_DISTANCE_MOD_DEFAULT;
int (*aw_combat_werewolf)(struct edict_s *e);
float (*aw_combat_claw_mult)(void);
static unsigned long were_turns,were_backs,were_spells_left,were_claw_blows;   /* dbg combat */
/* WEREWOLF-FORM-NO-REACTION-71 (aw_combat_were.h AW_CombatWerewolfFightAdd): iWerewolfFightMod (a "werewolf" line; the
 * masters' 100 when the image has none), the script host's hook for the global PCKnownWerewolf now (aw_mwhost.c; NULL:
 * nobody is known, the host tests), and the fights the werewolf's Fight alone started on sight (dbg combat). Declared
 * here, not in aw_combat.h (the CHIM world stage keys it). */
static float were_fight_mod=AW_WERE_FIGHT_MOD_DEFAULT;
int (*aw_combat_known_werewolf)(void);
static unsigned long were_aggro_starts;
static int settings_ok,ai_ok,settings_tried;   /* settings_tried: read this load already (COMBAT-SETTINGS-REREAD-63) */
/* The attack delay of a creature (GMST fCombatDelayCreature, its own line of combat/settings.txt; OpenMW 0.53
 * aicombat.cpp startAttackIfReady 697-699: a person waits fCombatDelayNPC after an attack, a creature
 * fCombatDelayCreature). Held here, not in aw_combat.h's settings (the CHIM world stage keys that header); -1: the
 * image has no such line (built before v0.0.74), and a creature waits the person's delay as it did. */
static float delay_creature=-1;
/* dbg combat: the attack delays set, by kind; the casts that said no attack line (a first effect not on Target) */
static unsigned long delays_creature,delays_npc,spell_lines_kept;
static char sound_path[AW_SND_COUNT][32];
static const char *const sound_key[AW_SND_COUNT]={"health","miss","punch","light","medium","heavy","swish","critical","fall","punch2"};
enum {SND_HEALTH=AW_SND_HEALTH,SND_MISS=AW_SND_MISS,SND_PUNCH=AW_SND_PUNCH,SND_LIGHT=AW_SND_LIGHT,SND_MEDIUM=AW_SND_MEDIUM,
      SND_HEAVY=AW_SND_HEAVY,SND_SWISH=AW_SND_SWISH,SND_CRITICAL=AW_SND_CRITICAL,SND_FALL=AW_SND_FALL};

static slot_t slots[FIGHTS];
static aw_fighter_t you;        /* the player's sheet while anything is hostile */
static int you_valid,battle,dead_music;
static aw_combat_rng_t rng;
static unsigned long seed_used,encounters;
/* the action loop (v0.0.74): the reactions' own deviation (reaction_time), seeded with the encounter; a generator of its
 * own, so the fight's dice fall as they did */
static unsigned long react_seed=1;
static float punch_started=-1;static int punch_struck;
/* PLAYER-ANIM-GROUPS-NOT-PLAYED-66: the last damaging blow on the player (-1 none) and its random hit group; when the
 * player went down (knocked, the state AW_CombatPlayerReaction last saw); cleared with the fight (AW_CombatClear) */
static float you_hit_at=-1,you_down_at;static int you_hit_roll,you_down_seen;
/* The quick retry of a lost fight (an AmiWind extension, aw_view.c, aw_death_retry): where
 * everyone stood and how they were when the fight began. */
static struct {
    int valid;vec3_t origin,angles;aw_fighter_t you;
    struct {edict_t *e;vec3_t origin,angles;aw_fighter_t f;} npc[FIGHTS];
} retry;
static edict_t *enemy;static float enemy_until;
static aw_combat_stats_t totals;
static struct {unsigned long thinks,swings,traces;double seconds,max;} cost;
/* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68, slice 3: where a fight's time goes, said by "dbg combat". Measured in play
 * with six fighters (v0.0.68-dev8): the mean think 0.3 to 0.5 ms, single thinks of 80 and 111 ms, and one frame with
 * 297 ms in this file of which the thinks were the smaller part. So the worst frame of the encounter is kept with its
 * parts (the thinks, the blows landing, the casts leaving, the player's own part, the music's switch; the rest is the
 * animation and the held items), the worst think with its fighter and its state, and the worst frame of fight starts
 * (the sheets read and the engages); each with its disk wait (the frame's wait counter, aw_spike.h; 0 in a host
 * build). The clock is read around the thinks (as before), around a blow, a release and a start when one happens, and
 * four times a frame while anyone fights: no clock read per fighter and frame. */
#ifdef AMIGA
#define disk_wait() (aw_wait_time[AW_WAIT_DISK])
#else
#define disk_wait() 0.0
#endif
enum {FP_THINK,FP_BLOW,FP_CAST,FP_YOU,FP_MUSIC,FP_COUNT};
typedef struct {double total,disk,part[FP_COUNT];int thinks;long frame;} frame_cost_t;
static frame_cost_t frame_now,frame_worst;
static struct {double seconds,disk;long frame;unsigned char state;char name[32];} think_worst;
static struct {double seconds,disk;int sheets,starts;long frame;} start_now,start_worst;
static void start_cost(double seconds,double disk,int sheet) {
    if(start_now.frame!=(long)host_framecount){memset(&start_now,0,sizeof(start_now));start_now.frame=(long)host_framecount;}
    start_now.seconds+=seconds;start_now.disk+=disk;
    if(sheet)start_now.sheets++;else start_now.starts++;
    if(start_now.seconds>start_worst.seconds)start_worst=start_now;
}
/* The think cap (aw_combat_think_cap, not saved; 0 = off, every fighter thinks when its time comes, the behaviour
 * before): at most that many thinks a frame, taken in turn, so the fighters a script starts in one tick do not all
 * think in one frame for the rest of the fight; a held think runs in a following frame with its true time step. The
 * share grows past the cap when it must, so that no fighter waits longer than the original's reaction time (OpenMW
 * 0.51 aitimer.hpp AI_REACTION_TIME, 0.25 s) at the frame time of the machine. The swings, the casts and the
 * animation run every frame either way. AW_CombatThinkShare: the rule alone, for its test (its prototype here:
 * aw_combat.h is keyed by the CHIM world stage). */
#define THINK_REACTION .25f
static cvar_t think_cap={"aw_combat_think_cap","0"};
static int think_from;static unsigned long thinks_held,think_frames_capped;
int AW_CombatThinkShare(int due,int cap,float frametime);
int AW_CombatThinkShare(int due,int cap,float frametime) {
    int need;
    if(cap<=0 || due<=cap)return due<0?0:due;
    need=frametime>0?(int)ceil(due*frametime/THINK_REACTION):cap;
    if(need<cap)need=cap;
    return need<due?need:due;
}

static cvar_t combat_on={"aw_combat","1"};
static cvar_t readout={"aw_combat_readout","1"};
static cvar_t music={"aw_combat_music","1"};
static cvar_t seed_cvar={"aw_combat_seed","0"};
static cvar_t punch_hit={"aw_combat_punch_hit","0.71"};
static cvar_t think_interval={"aw_combat_think","0.1"};
/* ACTOR-MECHANICS-USE-STATS-66: the chase, flee and flight speed. 0 (default) = each fighter's own speed from its Speed
 * and Athletics (AW_MoveActorSpeed: OpenMW 0.51 npc.cpp / creature.cpp getMaxSpeed; an NPC runs, a creature moves at its
 * walk, a flyer by the fly speeds, a swimmer by the swim speed); above 0 = that fixed speed in game units a second for
 * everyone (the earlier rule, 200, kept selectable). */
static cvar_t chase_speed={"aw_combat_speed","0"};
static aw_move_settings_t move_rules;static int move_rules_set;   /* the original's movement settings (as aw_ambient.c) */
static float fighter_speed(const slot_t *s) {
    int medium=AW_MEDIUM_GROUND;
    if(chase_speed.value>0)return chase_speed.value;
    if(!move_rules_set){AW_MoveSettingsDefault(&move_rules);move_rules_set=1;}
    if(AW_AmbientFlags(s->e)&AW_AMBIENT_FLYER)medium=AW_MEDIUM_AIR;
    else if(AW_AmbientFlags(s->e)&AW_AMBIENT_SWIMMER)medium=AW_MEDIUM_WATER;
    /* row 23: its own load (s->f.encumbrance, set when it engages, fighter_load) */
    return AW_MoveActorLoaded(&move_rules,s->f.creature!=0,medium,
                              AW_MoveActorSpeed(&move_rules,s->f.creature!=0,medium,(float)s->f.attributes[AW_SPD],
                                                (float)s->f.skills[8],1),s->f.encumbrance)*SCALE;
}
/* ACTOR-MECHANICS-USE-STATS-66 row 23 (OpenMW 0.51 mwworld/class.cpp getNormalizedEncumbrance, actor.cpp
 * getEncumbrance): a fighter's own load when it engages: what its live record carries (AW_ActorCarriedWeight) plus
 * Burden less Feather on it, over its Strength x fEncumbranceStrMult; its swings, blocks and speed read it. Read when it
 * engages and again when one of its parts moved (load_follow; about one read per inventory entry); an actor without a
 * live record keeps 0, as before. */
static unsigned long record_sig(const aw_actor_t *a);   /* with the weapons' weighing, below */
static float load_effects(slot_t *s) {
    return aw_combat_effect_magnitude?aw_combat_effect_magnitude(s->e,AW_EFFECT_BURDEN)-
                                      aw_combat_effect_magnitude(s->e,AW_EFFECT_FEATHER):0;
}
static void fighter_load(slot_t *s) {
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);float load,cap;
    if(!a)return;
    if(!move_rules_set){AW_MoveSettingsDefault(&move_rules);move_rules_set=1;}
    load=AW_ActorCarriedWeight(a);
    s->load_fx=load_effects(s);load+=s->load_fx;
    s->load_str=AW_ActorStat(a,AWA_ATTRIBUTE+0);s->load_sig=record_sig(a);
    cap=s->load_str*move_rules.fEncumbranceStrMult;
    s->f.encumbrance=load<=0?0:cap>0?load/cap:1.000001f;
}
/* ACTOR-LOAD-NOT-COUNTED-66: its load as it is now, at each think (OpenMW 0.53 reads getNormalizedEncumbrance at every
 * use: npc.cpp getWalkSpeed, combat.cpp applyFatigueLoss and blockMeleeAttack): read again when a Burden or Feather on it
 * changed, its Strength changed (a Drain or Fortify, its capacity), or its record's items did (a round shot, an
 * AddItem); before, it was read once when the fight began, so a Burden cast on a fighter never slowed it. Per think:
 * two effect sums, its Strength and one pass over its record's change list (record_sig), as the rounds' check reads. */
static void load_follow(slot_t *s) {
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);
    if(!a)return;
    if(load_effects(s)!=s->load_fx || AW_ActorStat(a,AWA_ATTRIBUTE+0)!=s->load_str || record_sig(a)!=s->load_sig){
        float was=s->f.encumbrance;
        fighter_load(s);
        if(readout.value && s->f.encumbrance!=was)
            Con_Printf("Combat: %s carries a load of %.2f now (Burden less Feather %.0f, Strength %.0f)\n",s->f.name,
                       (double)s->f.encumbrance,(double)s->load_fx,(double)s->load_str);
    }
}
/* one think's step in whole game units; the fraction carries to the next think so a slow actor keeps its speed */
static int fighter_step(slot_t *s,float dt) {
    float x=fighter_speed(s)*dt+s->step_carry;int n=(int)x;
    s->step_carry=x-(float)n;
    return n;
}
/* Options (Controls > Combat style / Dice rolls; saved with the game config):
 * aw_combat_miss 1 = AmiWind style (AmiWind extension: a failed roll shows the
 * defender's dodge or block), 0 = Original Morrowind (the swish/miss sound);
 * aw_combat_dice 1 = the original rolls, 0 = no dice (AmiWind extension);
 * aw_combat_best_attack 1 = "always use best attack", 0 = by movement. Options > Prefs "Always use best attack"
 * (aw_menu.c, the original's Preferences tab); OFF by default, the original's default, by decision of the maintainer,
 * 29 December 2026 (BEST-ATTACK-OPTION-62; from 7 November 2026 it had been on by default, and every swing was the
 * weapon's strongest attack, a chop for most blades); a saved configuration from before it is switched off once
 * (AW_CombatDefaultsMigrate). The option stays in Options > Prefs. */
static cvar_t miss_cvar={"aw_combat_miss","1",true};
static cvar_t dice_cvar={"aw_combat_dice","1",true};
static cvar_t best_cvar={"aw_combat_best_attack","0",true};
/* The real Pit fixes both players to movement attacks. Keep the archived
 * preference intact for the campaign and the separate debug arena. */
static int best_locked(void) {
#ifdef AW_PIT_LINK
    extern int AW_PitOwnsInput(void);
    return AW_PitOwnsInput();
#else
    return 0;
#endif
}
static int player_best_enabled(void) {
    return best_cvar.value!=0 && !best_locked();
}
/* COMBAT-DIFFICULTY-NOT-SCALED-69: the game's difficulty, -100 (easiest) to 100 (hardest), 0 the default: Options >
 * Prefs "Difficulty" (aw_menu.c, the original's Preferences slider) and the console's aw_difficulty are this one saved
 * value. It scales the health damage of the hits between the player and another (aw_combat_rules.c
 * AW_CombatDifficultyFactor) by the masters' fDifficultyMult (5: Morrowind.esm and the expansions; the editor's default,
 * OpenMW apps/opencs/model/world/defaultgmsts.cpp). */
static cvar_t difficulty_cvar={"aw_difficulty","0",true};
#define DIFFICULTY_MULT 5.0f
float AW_CombatDifficultyFactor(int difficulty,float mult,int attacker_player,int victim_player);   /* the rules' */
extern float aw_combat_difficulty;                                                                   /* the rules' */
static unsigned long difficulty_scaled;   /* hits the difficulty scaled (dbg combat) */
/* the factor of the next swing (ATTACKER_PLAYER, VICTIM_PLAYER: whether either is the player), and back to none */
static void difficulty_on(int attacker_player,int victim_player) {
    int d=(int)difficulty_cvar.value;
    aw_combat_difficulty=d?AW_CombatDifficultyFactor(d,DIFFICULTY_MULT,attacker_player,victim_player):1;
    if(aw_combat_difficulty!=1)difficulty_scaled++;
}
static void difficulty_off(void) {aw_combat_difficulty=1;}
static char resist_text[128];        /* sMagicTargetResistsWeapons (combat/settings.txt; RESIST-NORMAL-WEAPONS-61) */
static short normal_resistance(edict_t *t,int test);
static void blow_normal(slot_t *s,edict_t *ve,short *resist);   /* ACTOR-WEAPON-ALWAYS-ORDINARY-69 */
static void weapon_broke(slot_t *s);    /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69, below with the weighing */
static void shield_broke(slot_t *v);
static void hit_effects(edict_t *e,aw_fighter_t *f);
static unsigned long god_blows;      /* blows god mode turned away (GODMODE-COMBAT-DAMAGE-61), shown by dbg combat */
/* DBG-VANISH-72: fights on the vanished player refused and ended, and the player's own blows and shots that harmed no
 * one (dbg vanish; aw_vanish.c), shown by dbg combat */
static unsigned long vanish_refused,vanish_ended,vanish_blows;
/* Blocking (Controls > Blocking; docs/COMBAT.md "Blocking"): aw_combat_block 0 = Original Morrowind
 * (automatic: a shield blocks by skill, no button; UESP Block, OpenMW has no block input), the default
 * by decision of the maintainer, 7 November 2026 (COMBAT-BLOCK-DEFAULT-62); 1 = hold to block (AmiWind
 * extension, an option: the player blocks only while the block button, the right mouse button, is held;
 * each blow is still decided by the original formula and settings). NPCs always block the original way. */
static cvar_t block_cvar={"aw_combat_block","0",true};
/* Melee hits (Controls > Melee hits; docs/COMBAT.md "How combat works", reaching the target; PLAYER-MELEE-MISSES-LOW-
 * CREATURE-73, the maintainer's decision of 14 December 2026: the exact test stays the default, the original's cone is the
 * other choice): how the player's melee blow finds its target (melee_target).
 * aw_combat_melee 0 = Exact (the default): the actor the crosshair's vertical line is on, a low or a high one within the
 *   original's vertical tolerance of the view (aw_scene.c AW_NPCMeleeTarget), else the one the view's ray meets (the
 *   earlier test), else the nearest fighter in the original's hit cone (contact_target, AW_RULE_CONTACT);
 * aw_combat_melee 1 = Morrowind cone: the original's hit contact, the nearest actor in reach inside the cone around the
 *   facing, fighting or not (cone_target).
 * aw_combat_melee 2 = Larger hitboxes: Exact first, then a wider aim at small creatures. */
static cvar_t melee_cvar={"aw_combat_melee","0",true};
static unsigned long melee_column,melee_ray,melee_cone,melee_large;   /* dbg combat: the blows each rule found their target by */
#define SNEAK_EYE_DROP .25f   /* the drawn eye's drop while sneaking, of its height over the feet (view.c SNEAK_DROP) */
/* Flee by the Flee rating (OpenMW aicombataction.cpp makeFleeDecision; docs/COMBAT.md "Combat playground"):
 * 0 (default) = a fighter flees only when it cannot reach the player (the earlier rule); 1 = also when its flee
 * rating beats its best action, and a fleeing fighter runs again whenever the player comes within reach. The
 * combat playground's aggro and group modes switch it on for their session.
 * The swing's sounds as OpenMW plays them (AW_CombatSwingSounds, docs/COMBAT.md "Sounds"): 0 = the earlier
 * sounds (one per outcome), 1 (default since v0.0.58, COMBAT-SOUNDS-RULE-OFF-58) = every swing its swing sound, the armour hit sound of the piece struck, the miss sound
 * for the player's misses only, the two punch sounds. The combat playground's modes switch it on for their session.
 * Both switches are AW_CombatRule's (dbg combat flee|sounds on/off), not console variables. */
/* flee on since v0.0.66 (ACTOR-MECHANICS-USE-STATS-66 row 16: the original's rule, as OpenMW plays it; was off for an
 * A/B), sounds on, contact on, spells on (shipped features default on) */
static int rules[AW_RULE_COUNT]={1,1,1,1};
#define spells_on rules[AW_RULE_SPELLS]
#define flee_on rules[AW_RULE_FLEE]
#define sounds_on rules[AW_RULE_SOUNDS]
#define contact_on rules[AW_RULE_CONTACT]
int AW_CombatRule(int rule,int on) {
    int was;
    if(rule<0 || rule>=AW_RULE_COUNT)return 0;
    was=rules[rule];if(on>=0)rules[rule]=on!=0;
    return was;
}
static unsigned long sound_state=0x9e3779b9UL;     /* the sound picks: not the fight's generator (a seed replays a fight) */
static int guard_key;                /* +aw_alt held outside pick mode */
static float block_shown_until;      /* the body's block clip after a blocked blow */
static float knock_seconds=2.667f,block_seconds=1.333f,block_hit=.25f;   /* settings.txt "anim" lines (base_anim clips) */
/* The player's dodge slide, knockdown view and swing hold. */
static struct {
    float dodge_until,dodge_dir[2],down_since,rise_start,view_base;int view_saved;
    float swing_start,held_until;float move_fwd,move_side;int held;
} pv;

extern unsigned long aw_sv_move_calls;
void (*aw_combat_result)(int won);   /* aw_arena.c: an encounter ended */
/* Combat voices (the animation kit's barks: taunts, pain, flee, death lines): one
 * call per event from this shared layer; NULL = silent. Events: aw_combat.h. */
void (*aw_combat_voice)(edict_t *e,int event);
static void voice(edict_t *e,int event) {if(aw_combat_voice && e)aw_combat_voice(e,event);}
static int watching;                 /* the attack button was pressed: follow the punch */

/* ---- data files ---- */
static int read_line(FILE *f,char *line,int size) {
    if(!fgets(line,size,f))return 0;
    line[strcspn(line,"\r\n")]=0;return 1;
}
int AW_CombatSettingsLoad(void) {
    FILE *f=NULL;char line[128],name[64],path[64];float value;int i,n=0,ai=0;
    if(settings_ok)return 1;
    /* COMBAT-SETTINGS-REREAD-63: an incomplete file was re-read (and its warning printed) on every actor spawn, 16 file
     * opens in one frame after an arrival; it is read once per load (AW_CombatSceneSpawn clears the mark) */
    if(settings_tried)return 0;
    settings_tried=1;
    memset(&aw_combat_settings,0,sizeof(aw_combat_settings));memset(sound_path,0,sizeof(sound_path));
    memset(&aw_combat_ai,0,sizeof(aw_combat_ai));ai_ok=0;were_level=were_flee_mod=0;delay_creature=-1;
    were_distance_mod=AW_WERE_DISTANCE_MOD_DEFAULT;were_fight_mod=AW_WERE_FIGHT_MOD_DEFAULT;
    if(COM_FOpenFile("combat/settings.txt",&f)<0 || !f)return 0;
    if(!read_line(f,line,sizeof(line)) || strcmp(line,"AWCS1")){fclose(f);return 0;}
    while(read_line(f,line,sizeof(line))){
        /* "ai NAME VALUE": the aggro and flee ratings' settings (tools/prepare_combat.py AI_SETTINGS) */
        if(Q_sscanf(line,"ai %63s %f",name,&value)==2){if(AW_CombatAiSet(&aw_combat_ai,name,value))ai++;continue;}
        /* "werewolf NAME VALUE" (ACTOR-MECHANICS-USE-STATS-66 row 16; from the expansions' masters, optional) */
        if(Q_sscanf(line,"werewolf %63s %f",name,&value)==2){
            if(!Q_strcasecmp(name,"iWereWolfLevelToAttack"))were_level=value;
            else if(!Q_strcasecmp(name,"iWereWolfFleeMod"))were_flee_mod=value;
            else if(!Q_strcasecmp(name,"fCombatDistanceWerewolfMod"))were_distance_mod=value;   /* NPC-WEREWOLF-FIGHTS-ARMED-68 */
            else if(!Q_strcasecmp(name,"iWerewolfFightMod"))were_fight_mod=value;   /* WEREWOLF-FORM-NO-REACTION-71 */
            continue;
        }
        {float a=0,b=0;
         if(Q_sscanf(line,"anim %63s %f %f",name,&a,&b)>=2){
            if(!strcmp(name,"knockdown") && a>0 && a<10)knock_seconds=a;
            if(!strcmp(name,"block") && a>0 && a<10){block_seconds=a;if(b>=0 && b<1)block_hit=b;}
            continue;
         }}
        /* "text sMagicTargetResistsWeapons TEXT": the game's own words for a weapon with no effect (RESIST-NORMAL-WEAPONS-61) */
        if(!strncmp(line,"text sMagicTargetResistsWeapons ",32)){
            strncpy(resist_text,line+32,sizeof(resist_text)-1);resist_text[sizeof(resist_text)-1]=0;continue;
        }
        /* "fCombatDelayCreature VALUE": a creature's attack delay (delay_creature; not one of the settings counted) */
        if(Q_sscanf(line,"fCombatDelayCreature %f",&value)==1){if(value>=0 && value<10)delay_creature=value;continue;}
        if(Q_sscanf(line,"sound %63s %63s",name,path)==2){
            for(i=0;i<AW_SND_COUNT;i++)if(!strcmp(name,sound_key[i]) && strlen(path)<sizeof(sound_path[i]) && !strstr(path,".."))strcpy(sound_path[i],path);
            continue;
        }
        if(Q_sscanf(line,"%63s %f",name,&value)==2 && AW_CombatSettingSet(&aw_combat_settings,name,value))n++;
    }
    fclose(f);
    ai_ok=ai==AW_COMBAT_AI_COUNT;
    settings_ok=n==AW_COMBAT_SETTING_COUNT;
    if(!settings_ok)Con_Printf("Combat settings incomplete (%ld of %ld); rebuild the image.\n",(long)n,(long)AW_COMBAT_SETTING_COUNT);
    return settings_ok;
}
/* One row of combat/actors.txt (tools/prepare_combat.py write_actors). */
static int parse_actor(char *line,aw_fighter_t *o) {
    char *field[12],*s=line;int i,v[27],n,fields=10;float a,b,c,d;
    for(i=0;i<12;i++){
        field[i]=s;if(i>=10 && !s)break;
        s=s?strchr(s,'\t'):NULL;
        if(i<9){if(!s)return 0;*s++=0;}
        else if(i==9){if(s){*s++=0;fields=11;}else break;}
        else if(i==10){if(s){*s++=0;fields=12;}else break;}
    }
    memset(o,0,sizeof(*o));
    if(strlen(field[0])>=sizeof(o->id) || strlen(field[1])>=sizeof(o->name))return 0;
    strcpy(o->id,field[0]);strcpy(o->name,field[1]);o->level=(short)atoi(field[2]);
    if(Q_sscanf(field[3],"%d %d %d %d %d %d %d %d",v,v+1,v+2,v+3,v+4,v+5,v+6,v+7)!=8)return 0;
    for(i=0;i<8;i++)o->attributes[i]=(unsigned char)(v[i]<0?0:v[i]>255?255:v[i]);
    /* 27 numbers and nothing else: strtol leaves a word where it is, so "40 6 X" once read as 40, 6 and 25 zeroes */
    for(n=0,s=field[4];n<27;n++){char *end;v[n]=(int)strtol(s,&end,10);if(end==s)return 0;s=end;}
    while(*s==' ')s++;
    if(*s)return 0;
    for(i=0;i<27;i++)o->skills[i]=(unsigned char)(v[i]<0?0:v[i]>255?255:v[i]);
    if(Q_sscanf(field[5],"%f %f %f",&a,&b,&c)!=3)return 0;
    o->health=o->health_max=a;o->magicka=b;o->fatigue=o->fatigue_max=c;
    if(Q_sscanf(field[6],"%d %d",v,v+1)!=2)return 0;
    o->fight=(unsigned char)v[0];o->flee=(unsigned char)v[1];
    if(Q_sscanf(field[7],"%d %d %d %d %d %d %d %d %f %f %f",v,v+1,v+2,v+3,v+4,v+5,v+6,v+7,&a,&b,&c)!=11)return 0;
    o->weapon=(unsigned char)v[0];o->weapon_skill=(unsigned char)(v[1]<27?v[1]:AW_SK_H2H);
    for(i=0;i<6;i++)o->damage[i/2][i%2]=(unsigned char)v[2+i];
    o->reach=a;o->speed=b>0?b:1;o->weight=c;
    if(Q_sscanf(field[8],"%f %d",&d,v)!=2)return 0;
    o->armor=d;o->shield=(unsigned char)(v[0]!=0);o->aware=1;
    /* field 11 (optional): weapon condition, shield condition, shield armour class. COMBAT-NO-CONDITION-33: read with
     * field 12 too; since field 12 came (v0.0.54) every row of the builder has both, and this read only a row of 11
     * fields, so every person's weapon and shield fought with no condition (never worn, never broken; the block sound
     * always the light one). ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74: a thrown weapon (weapon 12) has none, whatever the
     * row says (the builder writes the record's; aw_combat_rules.c AW_CombatCreatureWeapon). */
    if(fields>=11 && Q_sscanf(field[10],"%f %f %d",&a,&b,v)==3){
        o->weapon_health=o->weapon_health_max=o->weapon==12?0:a;o->shield_health=o->shield_health_max=b;
        o->shield_class=(unsigned char)(v[0]>=0 && v[0]<=2?v[0]:0);
    }
    /* field 12 (optional): the armour class of each slot a blow can land on, AW_CombatArmorHitSlot order, one
     * letter each: - none, l light, m medium, h heavy (its hit sound) */
    if(fields==12 && strlen(field[11])==AW_ARMOR_HIT_SLOTS)
        for(i=0;i<AW_ARMOR_HIT_SLOTS;i++)
            o->hit_classes|=(unsigned int)(field[11][i]=='l'?1:field[11][i]=='m'?2:field[11][i]=='h'?3:0)<<(2*i);
    return o->health_max>0;
}
static void lower(const char *in,char *out,int size) {
    int i;for(i=0;i<size-1 && in[i];i++)out[i]=(in[i]>='A' && in[i]<='Z')?in[i]+32:in[i];out[i]=0;
}
/* A creature record has no row in combat/actors.txt (NPC records only): its sheet comes from the actor record
 * (docs/ACTOR_STATE.md, one record for every NPC and creature; aw_mwhost.c opens it), COMBAT-DAEDROTH-NO-HIT-51: a
 * creature without a sheet took no blow. */
extern int AW_MwscriptActors(void);
/* CREATURE-SHIELD-NEVER-BLOCKS-69: the shield a creature with the "weapon and shield" flag carries equipped (its actor
 * row's worn entry whose item is armour of the shield type, the builder's equipment choice as for an NPC: tools/
 * mwscript/actors.py, prepare_combat.equipment) goes on its sheet: its condition, and its armour class (light, medium,
 * heavy: the block's hit sound) from the item catalogue (aw_inventory.c sets the hook; NULL or unknown: light). Such a
 * creature has an inventory and blocks by the NPC's rule (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp
 * blockMeleeAttack 71-89: any blocker with an inventory store, its CarriedLeft slot an armour; mwrender/
 * actoranimation.cpp updateCarriedLeftVisible 162-185: not with a two-handed weapon; read, not copied); its shield adds
 * no armour rating (a creature's rating is its Shield effect alone, combat local.lua). Before, the sheet took the weapon
 * alone and such a creature never blocked. */
int (*aw_combat_armour_class)(const char *id);
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74, worn_bound): an armour piece's rating for a fighter's skills and its class,
 * by the item catalogue (aw_mwhost.c armour_value_of); -1 unknown; NULL (the tools' fixtures): its row's armour, light.
 * Declared where it is set (aw_mwhost.c), not in aw_combat.h (the CHIM world's key). */
float (*aw_combat_armour_value)(int item,const unsigned char *skills,int *klass);
#define CREATURE_ARMOR_SHIELD 8         /* the armour type of a shield (AITM type, the ESM armour type) */
static unsigned long creature_shields;
static void creature_shield(int row,aw_fighter_t *o) {
    aw_actor_t own;int items[24],counts[24],equipped[24],n,i,c;aw_item_t it;char id[64];
    memset(&own,0,sizeof(own));own.base=(uint16_t)row;
    n=AW_ActorItems(&own,items,counts,equipped,24);
    for(i=0;i<n;i++){
        if(counts[i]<=0 || !equipped[i] || !AW_ActorItem(items[i],&it) || it.kind!=AWK_ARMOR || it.type!=CREATURE_ARMOR_SHIELD)
            continue;
        o->shield=1;o->shield_health=o->shield_health_max=(float)it.health;
        c=aw_combat_armour_class && AW_ActorItemId(items[i],id,sizeof(id))?aw_combat_armour_class(id):-1;
        o->shield_class=(unsigned char)(c>=0 && c<=2?c:0);
        creature_shields++;
        return;
    }
}
static int creature_sheet(const char *id,aw_fighter_t *out) {
    int row;aw_actor_base_t b;
    if(!id[0] || !AW_MwscriptActors())return 0;
    row=AW_ActorFind(id);
    if(row==AW_ACTOR_NONE || !AW_ActorBase(row,&b))return 0;
    if(!AW_CombatCreatureSheet(&b,id,out))return 0;
    /* NPC-CREATURE-COMBAT-STYLE-STATS-66: a creature with the weapon flag fights with the weapon its row equips */
    {int item;aw_item_t it;(void)AW_ActorWeaponEnchant(row,&item);
     if(item>=0 && AW_ActorItem(item,&it))(void)AW_CombatCreatureWeapon(out,&it);}
    if(out->weapon && !AW_TWO_HANDED(out->weapon))creature_shield(row,out);   /* CREATURE-SHIELD-NEVER-BLOCKS-69 */
    return 1;
}
/* ESSENTIAL-DEATH-60: an actor whose record carries the essential flag (AWR_ESSENTIAL) dies, in a fight or by dbg kill:
 * the game's own message (GMST sKilledEssential, view/settings.txt by tools/prepare_player_view.py; OpenMW 0.51 shows the
 * same GMST in a message box when an essential actor dies). The player goes on; loading a save is the player's choice.
 * Nothing is shown when the image has no such text (a console line says so). */
extern void AW_MsgBoxShow(const char *text,const char *const *buttons,int count);
int AW_CombatEssentialRecord(const char *id,int *essential) {
    int row;aw_actor_base_t b;char want[32];
    *essential=0;
    if(!id || !id[0] || !AW_MwscriptActors())return 0;
    lower(id,want,sizeof(want));
    row=AW_ActorFind(want);
    if(row==AW_ACTOR_NONE || row<0 || !AW_ActorBase(row,&b))return 0;
    *essential=(b.flags&AWR_ESSENTIAL)?1:0;return 1;
}
/* ESSENTIAL-DEATH-MESSAGE-66: the box once per death of REF (0 unknown): a fight's death and the record's own death
 * (aw_actorstate.c AW_ActorKill, a script's SetHealth 0, a spell or a fall: AW_CombatEssentialKilled) both report it */
static void essential_message(unsigned long ref,const char *name) {
    static unsigned long last_ref;static double last_time=-100;
    FILE *f=NULL;char line[320],*s,*bs;const char *key="sKilledEssential ";size_t n=strlen(key);
    if(ref && ref==last_ref && realtime-last_time<10)return;
    last_ref=ref;last_time=realtime;
    Con_Printf("Essential: %s has died.\n",name?name:"?");
    if(COM_FOpenFile("view/settings.txt",&f)>=0 && f){
        while(fgets(line,sizeof(line),f)){
            line[strcspn(line,"\r\n")]=0;
            if(strncmp(line,key,n) || !line[n])continue;
            fclose(f);s=line+n;
            while((bs=strstr(s,"\\n"))!=NULL){bs[0]=' ';memmove(bs+1,bs+2,strlen(bs+2)+1);}   /* the file writes a newline as \n */
            AW_MsgBoxShow(s,NULL,0);return;
        }
        fclose(f);
    }
    Con_Printf("Essential: this image has no death message (view/settings.txt sKilledEssential).\n");
}
static void essential_death(edict_t *e) {
    eval_t *v,*r;int essential;
    if(!(v=GetEdictFieldValue(e,"aw_source_id")) || !v->string || !AW_CombatEssentialRecord(pr_strings+v->string,&essential) || !essential)return;
    r=GetEdictFieldValue(e,"aw_ref");
    essential_message(r && r->_float>=1 && r->_float<=16777215.0f?(unsigned long)r->_float:0,e->v.netname?pr_strings+e->v.netname:NULL);
}
void AW_CombatEssentialKilled(unsigned long ref,const char *name) {essential_message(ref,name);}
/* ACTOR-STATS-ALL-61: the stats of a fighter's sheet from the being's one stat block (the host, aw_mwhost.c: the loaded
 * areas' block of record ID; NULL or none found: the sheet's own numbers, the previous method). Weapon, armour and the
 * attacks stay the sheet's. */
void (*aw_combat_sheet_stats)(const char *id,aw_fighter_t *out);
static int actor_load(const char *id,aw_fighter_t *out);
/* AMBIENT-SOUND-READ-IN-FRAME-68: what a blow reads is in memory BEFORE the blows. Measured in the v0.0.68-dev9
 * session (six fighters on the player): the worst fight frames (219 and 296 ms) were the blows' disk waits: the
 * fight's own sounds read at their first use (sound/combat/swish.wav 152 ms, punch.wav 81 ms) and the fighters'
 * ability lists read again at every blow (aw_actorstate.c AW_ActorPassiveKept). So: the fight's sounds (the ten of
 * combat/settings.txt, about 60 KiB of the sound cache, none of it resident outside the cache) are loaded with the
 * area's first fighter sheet (the area load reads the sheets) and looked at again at every fight's start (a sound
 * the cache dropped is read there, not at a blow); a fight's start reads its fighter's and the player's ability
 * lists once. aw_combat_sound_warm: the sound system's part (aw_anim.c; NULL in the host tests): 1 in memory. */
int (*aw_combat_sound_warm)(const char *path);
static unsigned char sounds_warmed;
static unsigned long warm_calls,warm_sound_reads,warm_list_calls;
static void fight_sounds_warm(void) {
    int i;
    if(!aw_combat_sound_warm || !settings_ok)return;
    for(i=0;i<AW_SND_COUNT;i++){
        double d0=disk_wait();
        if(!sound_path[i][0])continue;
        (void)aw_combat_sound_warm(sound_path[i]);
        if(disk_wait()>d0)warm_sound_reads++;
    }
    sounds_warmed=1;warm_calls++;
}
/* the fight's start of E: its ability list and the player's (one question each fills the kept list), the sounds */
static void fight_warm(edict_t *e) {
    edict_t *p=svs.clients && svs.maxclients==1?svs.clients[0].edict:NULL;
    if(aw_combat_effect_magnitude){
        (void)aw_combat_effect_magnitude(e,AW_EFFECT_PARALYZE);
        if(p && sv.active)(void)aw_combat_effect_magnitude(p,AW_EFFECT_PARALYZE);
        warm_list_calls++;
    }
    fight_sounds_warm();
}
int AW_CombatActorLoad(const char *id,aw_fighter_t *out) {
    double t0=Sys_FloatTime(),d0=disk_wait();
    int ok=actor_load(id,out);
    if(ok && aw_combat_sheet_stats)aw_combat_sheet_stats(id,out);
    if(ok && !sounds_warmed)fight_sounds_warm();   /* with the area's first sheet: the area load, not a blow */
    start_cost(Sys_FloatTime()-t0,disk_wait()-d0,1);
    return ok;
}
static int actor_load(const char *id,aw_fighter_t *out) {
    FILE *f=NULL;char line[512],want[32],*tab;long data,offset[27];int total,i,b,cmp;
    lower(id,want,sizeof(want));
    if(!want[0] || COM_FOpenFile("combat/actors.txt",&f)<0 || !f)return creature_sheet(want,out);
    if(!read_line(f,line,sizeof(line)) || Q_sscanf(line,"AWCA1 %d",&total)!=1 || total<1)goto bad;
    if(!read_line(f,line,sizeof(line)) || line[0]!='I' || strlen(line)!=1+27*9)goto bad;
    for(i=0;i<27;i++)offset[i]=strtol(line+2+i*9,NULL,10);
    b=want[0]>='a' && want[0]<='z'?want[0]-'a':26;
    /* Rows are sorted: seek to the wanted letter and read only its rows. */
    data=ftell(f);
    if(data<0 || fseek(f,data+offset[b],SEEK_SET))goto bad;
    while(read_line(f,line,sizeof(line))){
        tab=strchr(line,'\t');if(!tab)break;*tab=0;
        cmp=strcmp(line,want);*tab='\t';
        if(cmp>0)break;
        if(!cmp){fclose(f);return parse_actor(line,out);}
    }
bad:
    fclose(f);return creature_sheet(want,out);
}
/* The player: the character sheet and the live health. Hand to hand, no
 * armour worn (all slots unarmoured), no shield. */
/* A loadout of arena/player.txt ("AWAP2", "default NAME", rows "loadout:NAME ...");
 * loadout NULL or "" = the default. chosen (24 bytes) gets the name. 0 leaves out and chosen as they were, a row with
 * the name and a field that does not read included (parse_actor clears its sheet first: v0.0.78 cleared the sheet a
 * fighter was using and kept its name and hands). */
int AW_CombatLoadout(const char *loadout,aw_fighter_t *out,char *chosen) {
    FILE *f=NULL;char line[512],want[40],def[24];int ok=0;aw_fighter_t found;
    if(COM_FOpenFile("arena/player.txt",&f)<0 || !f)return 0;
    if(!read_line(f,line,sizeof(line)) || strcmp(line,"AWAP2") || !read_line(f,line,sizeof(line)) ||
       Q_sscanf(line,"default %23s",def)!=1){fclose(f);return 0;}
    if(!loadout || !*loadout)loadout=def;
    if(strlen(loadout)>=24){fclose(f);return 0;}
    strcpy(want,"loadout:");strcat(want,loadout);
    while(!ok && read_line(f,line,sizeof(line))){
        char *tab=strchr(line,'\t');if(!tab)continue;
        if((int)(tab-line)==(int)strlen(want) && !strncmp(line,want,strlen(want)))ok=parse_actor(line,&found);
    }
    fclose(f);
    if(!ok)return 0;
    *out=found;if(chosen)strcpy(chosen,loadout);
    return 1;
}
/* The arena's set fighter for the player (aw_arena.c), NULL = the character. */
const aw_fighter_t *aw_combat_player_preset;
/* Optional inventory adapter: source-derived equipment on the current sheet. */
void (*aw_combat_equipment)(aw_fighter_t *sheet);
void (*aw_combat_equipment_store)(const aw_fighter_t *sheet);
void AW_CombatPlayerSheet(aw_fighter_t *o) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;int i;
    if(aw_combat_player_preset){
        *o=*aw_combat_player_preset;strcpy(o->name,"You");o->aware=1;o->knocked=o->dead=0;
        /* PLAYER-HEALTH-OVER-MAX-63 (v0.0.63-dev5 release check: 920/93 after dbg maxstats in the arena): the arena
         * gives the character the set fighter's maxima at the start (aw_arena.c); later changes of the sheet (dbg
         * maxstats, a level) raise the character's, so a higher maximum of the character is taken, and the current
         * values are never above the maxima */
        if(aw_character.valid && aw_character.maximum[0]>o->health_max)o->health_max=aw_character.maximum[0];
        if(aw_character.valid && aw_character.maximum[2]>o->fatigue_max)o->fatigue_max=aw_character.maximum[2];
        o->health=p?p->v.health:o->health_max;
        if(o->health>o->health_max)o->health=o->health_max;
        o->fatigue=aw_character.valid?aw_character.current[2]:o->fatigue_max;
        if(o->fatigue>o->fatigue_max)o->fatigue=o->fatigue_max;
        if(aw_combat_equipment)aw_combat_equipment(o);
        if(aw_move_werewolf)AW_CombatWerewolfClaws(&aw_combat_settings,o);   /* NPC-WEREWOLF-FIGHTS-ARMED-68 */
        return;
    }
    memset(o,0,sizeof(*o));strcpy(o->id,"player");strcpy(o->name,"You");o->aware=1;
    /* HIT-CHANCE-CHECK-62: the modified attributes (base + fortify - damage), as OpenMW's getModified in every combat
     * formula; the base alone left a Fortify Agility or Luck out of the hit chance */
    for(i=0;i<8;i++){int v=aw_character.valid?aw_character.attributes[i]+aw_character.modifiers[i]-aw_character.damage[i]:50;
                     o->attributes[i]=(unsigned char)(v<0?0:v>255?255:v);}
    for(i=0;i<27;i++){int v=aw_character.valid?aw_character.skills[i]:30;o->skills[i]=(unsigned char)(v<0?0:v>255?255:v);}
    o->level=(short)(aw_character.valid?aw_character.level:1);
    o->health_max=aw_character.valid && aw_character.maximum[0]>0?aw_character.maximum[0]:100;
    o->health=p?p->v.health:o->health_max;
    if(o->health>o->health_max)o->health=o->health_max;   /* PLAYER-HEALTH-OVER-MAX-63: never above the maximum */
    o->fatigue_max=aw_character.valid && aw_character.maximum[2]>0?aw_character.maximum[2]:
        (float)(o->attributes[AW_STR]+o->attributes[AW_WIL]+o->attributes[AW_AGI]+o->attributes[AW_END]);
    o->fatigue=aw_character.valid?aw_character.current[2]:o->fatigue_max;
    o->weapon_skill=AW_SK_H2H;
    o->armor=settings_ok?AW_CombatUnarmoredRating(&aw_combat_settings,o):0;
    if(aw_combat_equipment)aw_combat_equipment(o);
    /* NPC-WEREWOLF-FIGHTS-ARMED-68: the player in werewolf form fights with his claws only (the change of form took
     * every item off already, aw_were_rules.c; a script's Equip in the form changes nothing here) */
    if(aw_move_werewolf)AW_CombatWerewolfClaws(&aw_combat_settings,o);
}
/* HAND-TO-HAND-NO-HIT-64: the fight's sheet of the player is taken when the fight starts and kept until it ends; the
 * character's attributes, skills, level and maxima are read into it again every frame, so a change during the fight (dbg
 * maxstats, a level, a potion or spell on the sheet) counts at the next blow, as OpenMW reads the live stats at each hit.
 * The fight's own state (health, fatigue, knocked down, the worn equipment) stays. The arena's set fighter keeps its
 * own numbers (only higher maxima are taken, as AW_CombatPlayerSheet does). */
static void you_refresh(aw_fighter_t *o) {
    int i;
    if(!aw_character.valid || aw_combat_player_preset)return;
    for(i=0;i<8;i++){int v=aw_character.attributes[i]+aw_character.modifiers[i]-aw_character.damage[i];
                     o->attributes[i]=(unsigned char)(v<0?0:v>255?255:v);}
    for(i=0;i<27;i++){int v=aw_character.skills[i];o->skills[i]=(unsigned char)(v<0?0:v>255?255:v);}
    o->level=(short)aw_character.level;
    if(aw_character.maximum[0]>0)o->health_max=aw_character.maximum[0];
    if(aw_character.maximum[2]>0)o->fatigue_max=aw_character.maximum[2];
    {float cap=0,load=AW_PlayerEncumbrance(&cap);o->encumbrance=load<=0?0:cap>0?load/cap:1.000001f;}   /* getNormalizedEncumbrance */
    /* NPC-WEREWOLF-FIGHTS-ARMED-68: a change of form during the fight counts at the next blow (no load, claws only) */
    if(aw_move_werewolf)AW_CombatWerewolfClaws(&aw_combat_settings,o);
}
/* INVENTORY-NO-ARMOR-RATING-61: the player's armour rating as the inventory window shows it under the picture (OpenMW
 * 0.51 mwgui/inventorywindow.cpp updateArmorRating: the whole number of mwclass/npc.cpp getArmorRating): the worn pieces
 * by slot share, each by its class's skill and its condition, an empty slot by the unarmored skill (the combat sheet,
 * aw_inventory.c inv_combat), plus the magnitude of an active Shield effect. -1 without the game's settings. */
float AW_CombatPlayerArmorRating(void) {
    aw_fighter_t f;edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;float shield;
    if(!settings_ok && !AW_CombatSettingsLoad())return -1;
    AW_CombatPlayerSheet(&f);
    shield=p && aw_combat_effect_magnitude?aw_combat_effect_magnitude(p,AW_EFFECT_SHIELD):0;
    return f.armor+(shield>0?shield:0);
}
/* Inventory transactions store condition before changing slots. Refresh only
 * equipment fields: equipping must never heal or clear an active knockdown. */
void AW_CombatEquipmentStore(void) {
    if(you_valid && aw_combat_equipment_store)aw_combat_equipment_store(&you);
}
void AW_CombatEquipmentChanged(void) {
    aw_fighter_t changed;
    if(!you_valid || !aw_combat_equipment)return;
    changed=you;aw_combat_equipment(&changed);
    you.weapon=changed.weapon;you.weapon_skill=changed.weapon_skill;
    memcpy(you.damage,changed.damage,sizeof(you.damage));
    you.reach=changed.reach;you.speed=changed.speed;you.weight=changed.weight;
    you.armor=changed.armor;you.shield=changed.shield;you.shield_class=changed.shield_class;you.hit_classes=changed.hit_classes;
    you.weapon_health=changed.weapon_health;you.weapon_health_max=changed.weapon_health_max;
    you.shield_health=changed.shield_health;you.shield_health_max=changed.shield_health_max;
    if(aw_move_werewolf)AW_CombatWerewolfClaws(&aw_combat_settings,&you);   /* NPC-WEREWOLF-FIGHTS-ARMED-68 */
}
/* ---- ARMOUR-PIECE-NO-WEAR-73: the player's gear wears and breaks ----
 * The piece a blow lands on (OpenMW 0.53 files/data-mw/scripts/omw/combat/local.lua applyArmor 20-51, common.lua
 * pickRandomArmor 173-206 and data/scripts/omw/mechanics/globalcontroller.lua onModifyItemCondition 25-33; read, not
 * copied): every blow that does the player health damage lands on one armour slot (struck_slot: the roll the swing's
 * sounds take, so the piece heard is the piece struck); the Armor skill of the piece there trains (Unarmored for an empty
 * slot), and a piece worn there loses the damage its armour took off the blow (AW_CombatArmorWear), never below 0, and is
 * taken off at 0. An unarmed creature's blow wears no piece (local.lua 32-35: the setting unarmedCreatureAttacksDamageArmor,
 * off, the original's way). The weapon that breaks on the player's own swing or shot (aw_combat_rules.c wear; combat.cpp
 * reduceWeaponCondition 446-448) and the shield that breaks on a block (combat.cpp blockMeleeAttack) are kept at 0 and
 * taken off the same way: before, the sheet dropped them while the inventory kept them worn at their last condition, so
 * the next change of gear gave them back. aw_combat_gear_wear (aw_inventory.c sets it; NULL: none): the worn piece of
 * combat slot SLOT (AW_CombatArmorHitSlot order, GEAR_WEAPON the right hand's weapon) loses POINTS (below 0: all), -1
 * when nothing with a condition is worn there, 1 when it broke and was taken off, else 0. Declared here, not in
 * aw_combat.h. Cost: per landed health blow on the player one roll, at most one inventory write and one re-read of the
 * worn pieces (the rating); nothing per frame. */
#define GEAR_WEAPON 9
int (*aw_combat_gear_wear)(int slot,int points);
int AW_CombatArmorWear(const aw_combat_settings_t *s,float health,float rating);   /* aw_combat_rules.c */
extern float aw_combat_unarmoured;                                                 /* aw_combat_rules.c */
static unsigned long armour_struck,armour_struck_empty,armour_unarmed,armour_worn,armour_points,gear_broken[3];
static const char *const struck_names[GEAR_WEAPON+1]={"cuirass","helmet","greaves","boots","left pauldron",
    "right pauldron","left gauntlet","right gauntlet","shield","weapon"};
static int struck_slot(void) {return AW_CombatArmorHitSlot((int)((sound_state>>8)%100));}
/* a new roll for a hit that played no swing sounds (a shot), then its slot */
static int struck_draw(void) {
    unsigned long x=sound_state;
    x^=(x<<13)&0xffffffffUL;x^=x>>17;x^=(x<<5)&0xffffffffUL;sound_state=x;
    return struck_slot();
}
static int gear_wear(int slot,int points) {
    int r;
    if(!aw_combat_gear_wear || !you_valid)return -1;
    AW_CombatEquipmentStore();          /* the weapon's and the shield's state first (either may be the piece) */
    r=aw_combat_gear_wear(slot,points);
    AW_CombatEquipmentChanged();        /* the rating, the slots' classes, the weapon and the shield as they are now */
    if(r==1){
        gear_broken[slot==GEAR_WEAPON?0:slot==8?1:2]++;
        if(readout.value)Con_Printf("Combat: your %s broke\n",struck_names[slot]);
    }
    return r;
}
static void player_armour_struck(const aw_fighter_t *attacker,int slot) {
    int c=AW_HIT_CLASS(&you,slot),points;
    AW_LevelupUse(c==1?AW_SK_LIGHT:c==2?AW_SK_MEDIUM:c==3?AW_SK_HEAVY:AW_SK_UNARMORED,0,1);
    armour_struck++;
    if(!c){armour_struck_empty++;return;}
    if(!(aw_combat_unarmoured>0))return;
    if(attacker && attacker->creature && !attacker->weapon){armour_unarmed++;return;}
    points=AW_CombatArmorWear(&aw_combat_settings,aw_combat_unarmoured,you.armor+(you.armor_magic>0?you.armor_magic:0));
    if(points<=0)return;
    if(gear_wear(slot,points)>=0){armour_worn++;armour_points+=(unsigned long)points;}
    if(readout.value)Con_Printf("Combat: the blow lands on your %s: %d points of its condition\n",struck_names[slot],points);
}
/* the weapon or the shield of the player's sheet broke in the swing just resolved: kept at 0 and taken off (a sheet
 * with no inventory behind it, a loadout's, drops it from the sheet alone, once) */
static void gear_broken_check(void) {
    if(you.weapon_health_max>0 && you.weapon_health<=0 && gear_wear(GEAR_WEAPON,-1)<0)you.weapon_health_max=0;
    if(you.shield_health_max>0 && you.shield_health<=0 && gear_wear(8,-1)<0)you.shield_health_max=0;
}
static void you_store(edict_t *p) {
    AW_CombatEquipmentStore();
    gear_broken_check();   /* ARMOUR-PIECE-NO-WEAR-73: a weapon or shield that broke goes off at 0 */
    if(p)p->v.health=you.health;
    if(aw_character.valid){aw_character.current[0]=you.health;aw_character.current[2]=you.fatigue;}
}

/* ---- helpers ---- */
static edict_t *player(void) {
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
/* beside each other: one blow's sounds (swish, the armour struck, Health Damage, critical: at most 4 of the 8
 * dynamic channels) all play (AUDIO-LOCAL-SOUND-CUTS-58) */
static void sound(int which) {if(which>=0 && which<AW_SND_COUNT && sound_path[which][0])S_LocalSoundBeside(sound_path[which]);}
const char *AW_CombatSoundPath(int key) {
    if(!settings_ok)AW_CombatSettingsLoad();
    return key>=0 && key<AW_SND_COUNT?sound_path[key]:"";
}
int AW_CombatSoundPlay(int key) {if(!*AW_CombatSoundPath(key))return 0;sound(key);return 1;}
/* With the sounds rule on (AW_RULE_SOUNDS): the swing's sounds by AW_CombatSwingSounds (out NULL: a swing that reached nobody). 0 when
 * the switch is off (the caller plays the earlier sounds). */
/* WEREWOLF-PLAYER-NO-ATTACK-73 (aw_combat_were.h): the script host's player of the Wolf sounds (aw_mwhost.c) */
int (*aw_combat_wolf_sound)(const char *prefix);
/* WERE: the attacker is a werewolf (the player in the form, a turned character): its swing is a WolfSwing in place of
 * the swish when the game has one, and a blow that connected a WolfHit besides (AW_CombatWerewolfSwingSounds). Before
 * v0.0.74 a werewolf swung and struck with a person's sounds. */
static int swing_sounds(const aw_swing_t *out,const aw_fighter_t *victim,int by_player,int were) {
    int list[4],n,i,wolf=0;unsigned long x=sound_state;
    /* ARMOUR-PIECE-NO-WEAR-73: the roll is drawn with the sounds off too: it is also the slot the blow lands on (the
     * piece that wears and the Armor skill that trains, struck_slot), a new one for every swing */
    x^=(x<<13)&0xffffffffUL;x^=x>>17;x^=(x<<5)&0xffffffffUL;sound_state=x;
    if(!sounds_on)return 0;
    n=AW_CombatSwingSounds(out,victim,by_player,x>>8,list);
    if(were && aw_combat_wolf_sound)wolf=AW_CombatWerewolfSwingSounds(out);
    if((wolf&AW_WOLF_SWING) && !aw_combat_wolf_sound("WolfSwing"))wolf&=~AW_WOLF_SWING;   /* none: the swish stays */
    for(i=0;i<n;i++)if(list[i]!=AW_SND_SWISH || !(wolf&AW_WOLF_SWING))sound(list[i]);
    if(wolf&AW_WOLF_HIT)aw_combat_wolf_sound("WolfHit");
    return 1;
}
static void shield_sound(const aw_fighter_t *f) {sound(SND_LIGHT+(f->shield_class<=2?f->shield_class:0));}
static float field(edict_t *e,char *name,float fallback) {
    eval_t *v=GetEdictFieldValue(e,name);return v?v->_float:fallback;
}
static float gap_to(edict_t *a,edict_t *b,float *dz) {
    float dx=b->v.origin[0]-a->v.origin[0],dy=b->v.origin[1]-a->v.origin[1];
    float r=(a->v.maxs[0]>8?a->v.maxs[0]:7.32f)+(b->v.maxs[0]>8?b->v.maxs[0]:7.32f);
    *dz=(b->v.origin[2]+b->v.mins[2])-(a->v.origin[2]+a->v.mins[2]);
    return (float)AW_PathLength((int)dx,(int)dy)-r;
}
/* signedAngleRadians(attacker - victim, victim facing, up), degrees. NIF
 * characters face local +Y: facing yaw = angles[1] + 90. */
static float bearing(edict_t *victim,edict_t *attacker,float facing_offset) {
    float yaw=(victim->v.angles[1]+facing_offset)*(float)M_PI/180;
    float fx=Q_CosRad(yaw),fy=Q_SinRad(yaw),ax=attacker->v.origin[0]-victim->v.origin[0],ay=attacker->v.origin[1]-victim->v.origin[1];
    return (float)(Q_atan2(ax*fy-ay*fx,ax*fx+ay*fy)*180/M_PI);
}
/* combat.cpp getAggroDistance for a walking actor: the whole 3D distance of the positions, in original units */
static float original_distance(edict_t *a,edict_t *b) {
    vec3_t d;VectorSubtract(a->v.origin,b->v.origin,d);
    return (float)Length(d)/SCALE;
}
static slot_t *slot_of(edict_t *e) {int i;for(i=0;i<FIGHTS;i++)if(slots[i].e==e)return &slots[i];return NULL;}
/* NPC-STRIP-ALL-72: a body placed dead at the start (the class aw_corpse: its record's health is 0, world.qc) is a dead
 * actor from its load, as OpenMW 0.51 makes it (mwclass/npc.cpp 340-342: an NPC whose stats start at health 0 is dead,
 * its death not played): AW_CombatSlotState reads it dead (2) like a fight's body, every rule that asks it treats the
 * two alike (searched by the use key, aw_corpse.c; never talked to, struck or put in a fight: npc.cpp 589 "Can't hit
 * dead actors", mechanicsmanagerimp.cpp 1682 startCombat refuses a dead actor). It takes no fight slot. */
static int placed_dead(edict_t *e) {
    return e && !e->free && e->v.classname && !strcmp(pr_strings+e->v.classname,"aw_corpse");
}
/* OWN: the attacker strikes with a creature's own attacks: its record's attack 1, 2 or 3 (OpenMW mwclass/creature.cpp
 * hit takes them as the chop, slash and thrust types; CREATURE-NIXHOUND-HUMAN-MOVES-67: the readout said "chop", a
 * weapon's word, for a nix-hound's bite) */
/* PLAYTHROUGH-REPORT-FILES-73: dbg logtofile's combat table (aw_shotlog.c logs/NAME/combat.csv), set while a segment
 * is open: a blow's fields as the end of one CSV row (attacker, target, attack, outcome, critical, knockdown, damage,
 * what it took, chance, roll, and what the target had left when the blow's caller gives it), with the readout's lines
 * on or off. NULL (the default, no segment open): one pointer test a blow. */
void (*aw_combat_table)(const char *fields);
static void table_name(char *out,int size,const char *name) {
    int n=0;const char *c;
    if(!name)name="";
    if(!strpbrk(name,",\"\r\n")){snprintf(out,size,"%s",name);return;}
    out[n++]='"';
    for(c=name;*c && n<size-3;c++){if(*c=='"')out[n++]='"';out[n++]=(*c=='\r' || *c=='\n')?' ':*c;}
    out[n++]='"';out[n]=0;
}
static void blow_row(const char *who,const char *whom,int attack,int own,const aw_swing_t *s,const aw_fighter_t *left) {
    static const char *outcome[]={"miss","blocked","fatigue","hit"},*weapon[]={"chop","slash","thrust"},
                      *beast[]={"attack 1","attack 2","attack 3"};
    char row[400],a[72],b[72];int n,landed=s->outcome>=AW_HIT_FATIGUE;
    table_name(a,sizeof a,who);table_name(b,sizeof b,whom);
    if(s->roll<0 && s->roll!=-2){snprintf(row,sizeof row,"%s,%s,,down,,,,,,,,,,,",a,b);aw_combat_table(row);return;}
    n=snprintf(row,sizeof row,"%s,%s,%s,%s,%d,%d,%.1f,%s,",a,b,(own?beast:weapon)[attack>=0 && attack<3?attack:0],
               outcome[s->outcome>=0 && s->outcome<4?s->outcome:0],s->critical?1:0,landed && s->knockdown?1:0,
               landed?(double)s->damage:0.0,s->outcome==AW_HIT_HEALTH?"health":s->outcome==AW_HIT_FATIGUE?"fatigue":"");
    if(n<0 || n>=(int)sizeof row)return;
    if(s->roll==-2)n+=snprintf(row+n,sizeof row-n,",,");   /* no dice */
    else n+=snprintf(row+n,sizeof row-n,"%ld,%ld,",(long)s->chance,(long)s->roll);
    if(n<0 || n>=(int)sizeof row)return;
    if(left && landed)snprintf(row+n,sizeof row-n,"%ld,%ld,%ld,%ld,%s",(long)left->fatigue,(long)left->fatigue_max,
                               (long)left->health,(long)left->health_max,
                               left->dead?"dead":left->knocked==2?"out":left->knocked?"down":"standing");
    else snprintf(row+n,sizeof row-n,",,,,");
    aw_combat_table(row);
}
/* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: what took the player's health last, and when (sv.time): a fighter's blow or shot,
 * a spell's damage effect (its second's total so far), the world's damage; said by a walk that ends with him dead
 * (aw_interact.c died_words, whose hook it fills; "" before anything on this map hurt him: AW_CombatServerReset and
 * AW_CombatSceneSpawn forget it). Kept whether or not the combat readout prints. */
static struct {char words[64];double at;} hurt_last_seen;
static void hurt_last(const char *who,const char *what,float health) {
    if(who)Q_snprintf(hurt_last_seen.words,sizeof(hurt_last_seen.words),"%s's %s, %.1f health",who,what,(double)health);
    else Q_snprintf(hurt_last_seen.words,sizeof(hurt_last_seen.words),"%s, %.1f health",what,(double)health);
    hurt_last_seen.at=sv.time;
}
static const char *hurt_last_words(float *ago) {
    if(!hurt_last_seen.words[0] || sv.time<hurt_last_seen.at)return "";   /* none, or before this map's clock */
    if(ago)*ago=(float)(sv.time-hurt_last_seen.at);
    return hurt_last_seen.words;
}
/* HAND-TO-HAND-NO-HIT-64: LEFT (NULL: none) is the victim's sheet after the blow; a blow that landed then ends with what
 * the victim has left, fatigue and health of their maxima, and whether it is down or out. The fists take fatigue from a
 * standing victim and health only from one that is down (OpenMW 0.51 combat.cpp getHandToHandDamage 478-514), and the
 * health bar shows no fatigue: the player's own lines say where the victim's fatigue stands. */
static void print_swing_at(const char *who,const char *whom,int attack,int own,const aw_swing_t *s,
                           const aw_fighter_t *left) {
    static const char *outcome[]={"miss","BLOCKED","fatigue","HIT"},*weapon[]={"chop","slash","thrust"},
                      *beast[]={"attack 1","attack 2","attack 3"};
    const char *const *type=own?beast:weapon;
    if(aw_combat_table)blow_row(who,whom,attack,own,s,left);   /* PLAYTHROUGH-REPORT-FILES-73: off, this test only */
    if(!readout.value)return;
    if(s->roll<0 && s->roll!=-2){Con_Printf("Combat: %s swings at %s (already down)\n",who,whom);return;}
    if(s->roll==-2)Con_Printf("Combat: %s -> %s: no dice %s%s",who,whom,outcome[s->outcome],s->critical?" CRITICAL":"");
    else Con_Printf("Combat: %s -> %s: chance %ld roll %ld %s%s",who,whom,(long)s->chance,(long)s->roll,outcome[s->outcome],
        s->critical?" CRITICAL":"");
    if(s->outcome==AW_HIT_MISS && miss_cvar.value)Con_Printf(" (%s)",s->miss_style==2?"blocks":"dodges");
    if(s->weapon_broke)Con_Printf(" WEAPON BROKE");
    if(s->shield_broke)Con_Printf(" SHIELD BROKE");
    if(s->blocked_roll>=0)Con_Printf(" (block %ld/%ld)",(long)s->blocked_roll,(long)s->block_chance);
    if(s->outcome>=AW_HIT_FATIGUE)Con_Printf(" %ld.%ld %s",(long)s->damage,(long)(s->damage*10)%10,s->outcome==AW_HIT_HEALTH?"health":"fatigue");
    Con_Printf("%s (%s, swing %ld%%)",s->outcome>=AW_HIT_FATIGUE && s->knockdown?" KNOCKDOWN":"",
        type[attack>=0 && attack<3?attack:0],(long)(s->strength*100));
    if(left && s->outcome>=AW_HIT_FATIGUE)
        Con_Printf(" [fatigue %ld of %ld, health %ld of %ld%s]",(long)left->fatigue,(long)left->fatigue_max,
                   (long)left->health,(long)left->health_max,left->dead?", dead":left->knocked==2?", out":left->knocked?", down":"");
    Con_Printf("\n");
}
static void print_swing(const char *who,const char *whom,int attack,int own,const aw_swing_t *s) {
    print_swing_at(who,whom,attack,own,s,NULL);
}
/* DAMAGE-RED-HUE-67: the red hue of a hurt player is view.c's (V_HitHue: every drop of his health, from any source, in
 * the original's hit colour and strength, faded over half a second, as OpenMW WindowManager::activateHitOverlay); the
 * blow's own stand-in flash here (190 20 20 at 3 x damage + 10 of 256) is gone with it */

/* ---- frames ---- */
static void layout_default(slot_t *s) {
    int i=(int)s->e->v.modelindex,n=i>0 && i<MAX_MODELS && sv.models[i]?sv.models[i]->numframes:1,g;
    /* Animation kit models (<model>.anm, aw_anim.c): their own groups; a group they lack plays idle. */
    static const unsigned char kit[G_COUNT]={AW_ANIM_IDLE,AW_ANIM_RUN,AW_ANIM_ATTACK,AW_ANIM_HIT,AW_ANIM_KNOCK,AW_ANIM_DEATH,
        AW_ANIM_BLOCK,AW_ANIM_DODGEL,AW_ANIM_DODGER,AW_ANIM_CAST};
    const aw_anim_t *a=AW_AnimOf(s->e);
    if(a->from_layout){
        for(g=0;g<G_COUNT;g++){
            const aw_anim_group_t *k=&a->g[kit[g]];
            if(!k->present && kit[g]==AW_ANIM_RUN)k=&a->g[AW_ANIM_WALK];     /* run falls back to walk (OpenMW) */
            if(!k->present && (kit[g]==AW_ANIM_DODGEL || kit[g]==AW_ANIM_DODGER))k=&a->g[a->g[AW_ANIM_WALK].present?AW_ANIM_WALK:AW_ANIM_RUN];
            if(!k->present)k=&a->g[AW_ANIM_IDLE];
            s->base[g]=k->base;s->count[g]=k->count;s->step[g]=k->step;
            if(g==G_RUN)s->run_x=k->x;
        }
        s->hit_fraction=a->g[AW_ANIM_ATTACK].present && a->g[AW_ANIM_ATTACK].x>.05f && a->g[AW_ANIM_ATTACK].x<.95f?a->g[AW_ANIM_ATTACK].x:.5f;
        s->rolled=!a->g[AW_ANIM_DEATH].present;
        s->has_block=a->g[AW_ANIM_BLOCK].present;s->has_dodge=a->g[AW_ANIM_DODGEL].present && a->g[AW_ANIM_DODGER].present;
        return;
    }
    for(g=0;g<G_COUNT;g++){s->base[g]=0;s->count[g]=(unsigned char)(n>=8?8:1);s->step[g]=.15f;}
    if(n==21){s->base[G_RUN]=13;s->count[G_RUN]=8;s->step[G_RUN]=.1f;}   /* town actor layout: walk 13..20 */
    s->base[G_DODGEL]=s->base[G_DODGER]=s->base[G_RUN];s->count[G_DODGEL]=s->count[G_DODGER]=s->count[G_RUN];
    s->step[G_DODGEL]=s->step[G_DODGER]=s->step[G_RUN];s->has_block=s->has_dodge=0;
    s->hit_fraction=.5f;s->rolled=1;
}
/* "idle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 ..." (fighters.txt) */
static int layout_parse(slot_t *s,const char *text) {
    static const char *names[G_COUNT]={"idle","run","attack","hit","knock","death","block","dodgel","dodger","cast"};
    char word[64];int g,base,count,got=0,n;float step,hit;const char *p=text;
    int frames=s->e->v.modelindex>0 && sv.models[(int)s->e->v.modelindex]?sv.models[(int)s->e->v.modelindex]->numframes:0;
    while(*p){
        while(*p==' ')p++;
        for(n=0;*p && *p!=' ' && n<63;)word[n++]=*p++;
        word[n]=0;
        if(!n)break;
        for(g=0;g<G_COUNT;g++){
            int len=strlen(names[g]);
            if(strncmp(word,names[g],len) || word[len]!=':')continue;
            hit=.5f;
            if(Q_sscanf(word+len+1,"%d:%d:%f:%f",&base,&count,&step,&hit)<3)return 0;
            if(base<0 || count<1 || base+count>frames || !(step>0 && step<5))return 0;
            s->base[g]=(short)base;s->count[g]=(unsigned char)count;s->step[g]=step;
            if(g==G_ATTACK)s->hit_fraction=hit>.05f && hit<.95f?hit:.5f;
            got|=1<<g;
        }
    }
    if((got&((1<<G_REQUIRED)-1))!=(1<<G_REQUIRED)-1)return 0;
    s->has_block=(got>>G_BLOCK)&1;s->has_dodge=((got>>G_DODGEL)&1) && ((got>>G_DODGER)&1);
    if(!s->has_block){s->base[G_BLOCK]=s->base[G_IDLE];s->count[G_BLOCK]=1;s->step[G_BLOCK]=block_seconds;}
    if(!s->has_dodge)for(g=G_DODGEL;g<=G_DODGER;g++){s->base[g]=s->base[G_RUN];s->count[g]=s->count[G_RUN];s->step[g]=s->step[G_RUN];}
    if(!((got>>G_CAST)&1)){s->base[G_CAST]=s->base[G_IDLE];s->count[G_CAST]=s->count[G_IDLE];s->step[G_CAST]=s->step[G_IDLE];}
    s->rolled=0;return 1;
}
static float duration(slot_t *s,int g);
/* The sound keys of the frames the fighter's group has passed since the last call (the animation's own keys: a
 * creature's roar in its attack, scream in its hit, steps in its run; aw_anim.c AW_AnimSounds plays them, a
 * creature's from its voice-table row, CREATURE-ANIM-SOUND-54). Only for a fighter that plays its layout's groups. */
static void group_sounds(slot_t *s,int g,int i) {
    static const int kit[G_COUNT]={AW_ANIM_IDLE,AW_ANIM_RUN,AW_ANIM_ATTACK,AW_ANIM_HIT,AW_ANIM_KNOCK,AW_ANIM_DEATH,
                                   AW_ANIM_BLOCK,AW_ANIM_DODGEL,AW_ANIM_DODGER,AW_ANIM_CAST};
    const aw_anim_t *a=AW_AnimOf(s->e);unsigned long crossed=0;int k,last=s->sound_frame;
    if(i<0 || i>=32)return;
    if(s->sound_group!=g){last=-1;s->sound_group=(signed char)g;}
    else if(i==last)return;
    if(i>last)for(k=last+1;k<=i;k++)crossed|=1UL<<k;
    else{for(k=last+1;k<s->count[g] && k<32;k++)crossed|=1UL<<k;for(k=0;k<=i;k++)crossed|=1UL<<k;}   /* a loop wrapped */
    s->sound_frame=(signed char)i;
    if(a && a->from_layout && a->g[kit[g]].present && a->g[kit[g]].base==s->base[g])
        AW_AnimSounds(s->e,a,kit[g],crossed,AW_AnimMedium(s->e));
}
static void animate(slot_t *s) {
    int g=s->group,i;float t=s->state_time;
    /* A dead resident lies in its standing model: the mover's memory goes back (aw_anim.c). */
    if(s->state==S_DEAD && !s->rolled && t>=duration(s,G_DEATH) && AW_AnimMoving(s->e) && AW_AnimMover(s->e,0)){
        const aw_anim_t *a=AW_AnimOf(s->e);
        if(a->g[AW_ANIM_DEATH].present){s->base[G_DEATH]=a->g[AW_ANIM_DEATH].base;s->count[G_DEATH]=a->g[AW_ANIM_DEATH].count;}
        else{s->base[G_DEATH]=0;s->count[G_DEATH]=1;}
    }
    if(s->state==S_DEAD && s->rolled){s->e->v.frame=s->base[G_IDLE];return;}
    {   /* CREATURE-COMBAT-FRAMES-MISSING-61: the groups were laid out on the model worn at the engage; when another
         * part put a different model on the actor since (a walker's mover taken off), the groups are laid out again
         * on the model it wears now, never a frame past its last */
        int mi=(int)s->e->v.modelindex,n=mi>0 && mi<MAX_MODELS && sv.models[mi]?sv.models[mi]->numframes:0;
        if(n>0 && s->base[g]+s->count[g]>n){
            if(readout.value)Con_Printf("Combat: %s changed model (%d frames): its groups laid out again\n",s->f.name,n);
            layout_default(s);
        }
    }
    if(g==G_RUN && s->run_x>0){
        /* WALK-CYCLES-57: the run's phase by the distance covered over the group's own speed (OpenMW
         * CharacterController: the movement animation's speed scaled to the actor's speed), so the feet do not slide
         * at aw_combat_speed or when a step is cut short; a jump of more than two seconds' run (a teleport) is not counted */
        float dx=s->e->v.origin[0]-s->gait_at[0],dy=s->e->v.origin[1]-s->gait_at[1],d=(float)sqrt(dx*dx+dy*dy);
        float clip=s->count[G_RUN]*s->step[G_RUN];
        if(d<s->run_x*2)s->gait+=d/s->run_x;
        if(clip>0 && s->gait>=clip)s->gait-=clip*(float)(int)(s->gait/clip);
        VectorCopy(s->e->v.origin,s->gait_at);
        t=s->gait;
    }else VectorCopy(s->e->v.origin,s->gait_at);
    i=(int)(t/s->step[g]);
    if(g==G_IDLE || g==G_RUN || g==G_DODGEL || g==G_DODGER)i%=s->count[g];
    else if(i>=s->count[g])i=s->count[g]-1;      /* one-shot groups hold the last frame */
    /* Knocked out: the knockdown clip falls and gets up; hold its lowest (middle) frame until fatigue returns, then the
     * get-up plays on from that frame (ACTOR-KNOCKOUT-NO-GET-UP-69, knockout_ends). */
    if(g==G_KNOCK && s->f.knocked==2 && i>s->count[g]/2)i=s->count[g]/2;
    s->e->v.frame=s->base[g]+i;
    group_sounds(s,g,i);
}
/* ACTOR-HIT-CANCELS-OWN-ATTACK-69: a hit recovery that ran under the fighter's own attack ends with it (hit_recovery);
 * ACTOR-KNOCKOUT-NO-GET-UP-69: so does a get-up (knockout_ends) */
static void set_state(slot_t *s,int state,int group) {
    int was_knock=s->state==S_KNOCK && s->knock_rest;   /* ACTOR-KNOCKOUT-DRAWN-AWAY-71 */
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight stands on its idle or dies; never a swing, cast,
     * block, dodge, flight, hit or knock */
    if(s->passive && !(state==S_DEAD || (state==S_CHASE && group==G_IDLE))){passive_states++;return;}
    s->state=(unsigned char)state;s->group=(unsigned char)group;s->state_time=0;s->hit_under=0;s->rising=0;
    /* COMBAT-MUSIC-NEVER-ENDS-65: an attack started: a fighter that fled holds the battle music again (music_counts) */
    if(state==S_SWING || state==S_CAST)s->away=0;
    /* CORPSE-SINKS-INTO-GROUND-70: every death starts its body's rest from where the actor fell (body_rest) */
    if(state==S_DEAD && s->e){VectorCopy(s->e->v.origin,s->rest_base);s->rest=1;s->rest_kind=-1;s->rest_frame=-1;}
    else s->rest=0;
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: a knockdown or knockout starts its rest from where the actor stood (knock_rest); a
     * death while it is down starts the body's from there too: its deathknockdown or deathknockout lies on from the knock
     * group's travel, drawn from that same place */
    if(state==S_DEAD && s->e && was_knock)VectorCopy(s->knock_base,s->rest_base);
    if(state==S_KNOCK && s->e){
        VectorCopy(s->e->v.origin,s->knock_base);s->knock_rest=1;s->knock_kind=-1;s->knock_frame=-1;
        s->knock_seen[0]=s->knock_seen[1]=1e9f;
    }else s->knock_rest=0;
}
static float duration(slot_t *s,int g) {return s->count[g]*s->step[g];}
/* CORPSE-SINKS-INTO-GROUND-70 (aw_corpse_rest.h): a dead fighter's body rests on the ground where its death's fall
 * takes it, as the original carries a dead actor by its death's root and keeps it on the ground. The hook (aw_corpse_rest.c
 * sets it; NULL in the host tests) gives the origin for the death frame drawn now, from where the actor fell, and the
 * AW_REST_* kind (-1: not now, its model is not in the cache). Asked only while the death plays, when its drawn frame
 * changed, and once more when it has played; never for the stand-in that rolls the standing model over (rolled).
 * body_rest_on: dbg combat bodyrest on/off (not saved; off: the body stays at the height it fell, the method before
 * v0.0.71). Declared here, not in aw_combat.h (the CHIM world stage keys it). body_tilt_on: dbg combat bodytilt on/off
 * (not saved; v0.0.76: the hook also lays the body along the ground under it, AW_CombatBodyTilt; off: drawn level). */
int (*aw_combat_body_rest)(edict_t *e,const float base[3],int first,float out[3]);
static int body_rest_on=1;
static int body_tilt_on=1;
#define BODY_REST_KINDS 6     /* aw_corpse_rest.h AW_REST_KINDS (that header is the rules', not linked here) */
static unsigned long body_rests[BODY_REST_KINDS],body_rest_moves;   /* dbg combat */
static void body_rest(slot_t *s) {
    float out[3];int kind,frame=(int)s->e->v.frame,ended=s->state_time>=duration(s,G_DEATH);
    if(!aw_combat_body_rest || !body_rest_on || s->rest!=1 || s->rolled || s->e->free)return;
    if(frame==s->rest_frame && !ended)return;
    if((kind=aw_combat_body_rest(s->e,s->rest_base,s->base[G_DEATH],out))<0)return;
    s->rest_frame=(short)frame;s->rest_kind=(signed char)kind;
    if(!VectorCompare(out,s->e->v.origin)){
        VectorCopy(out,s->e->v.origin);SV_LinkEdict(s->e,false);body_rest_moves++;
    }
    if(ended){
        s->rest=2;
        if(kind<BODY_REST_KINDS)body_rests[kind]++;
        if(readout.value)Con_Printf("Combat: %s's body rests at %.0f %.0f %.1f (rest kind %d)\n",s->f.name,
                                    (double)out[0],(double)out[1],(double)out[2],kind);
    }
}
/* aw_corpse_rest.c's report (`aw_placed body`): E's rest record. 1 when E is a dead fighter: where it fell, its death
 * group's first frame on its layout, the kind of its last rest (-1 none yet) and whether the rest is on. */
int AW_CombatBodyRestRecord(edict_t *e,float base[3],int *first,int *kind,int *on);
/* ACTOR-KNOCKOUT-DRAWN-AWAY-71 (aw_corpse_rest.h AW_CorpseRestWalkTo): a knocked-down or knocked-out fighter lies on the
 * ground under its drawn root and gets up there, as the original moves an actor by its hit group's root travel
 * (character.cpp isMovementAnimationControlled: any hit state) and the get-up ends where the body lies. The engine drew
 * the knock group's travel (the humanoid knockout 18.2 map units at its end) from the origin kept where the actor was
 * knocked: the body lay in or over a slope, and when the get-up ended and the next group stood at the origin, the body
 * jumped back. The hook (aw_corpse_rest.c sets it; NULL in the host tests and the earlier engine) gives, for the knock
 * pose drawn now, the origin OUT that lays the drawn root on the ground where the fall carries it from BASE (where the
 * actor was knocked), and STAND, where its standing box rests at that place; an AW_REST_* kind, -1 not now (its model
 * not in the cache), -2 nothing new (the drawn frame unchanged, or the travel by less than half a unit, since the last
 * walk: FRAME_SEEN and SEEN, kept in the slot; FORCE walks anyway). Asked every fight frame while the knock group plays;
 * the actor stands at STAND when its get-up ends (knock_stand) or when its fight slot is let go while it is down
 * (release). knock_rest_on: dbg combat knockrest on/off (not saved; off: the origin stays where the actor was knocked,
 * the method before v0.0.71-dev6). Declared here, not in aw_combat.h (the CHIM world stage keys it). */
int (*aw_combat_knock_rest)(edict_t *e,const float base[3],int first,int force,int *frame_seen,float seen[2],float out[3],
                            float stand[3]);
static int knock_rest_on=1;
static unsigned long knock_rests[BODY_REST_KINDS],knock_rest_moves,knock_stands;   /* dbg combat */
static float knock_stood_most;                                                     /* dbg combat: the longest get-up move */
static float knock_moved(const slot_t *s) {
    float dx=s->knock_stand[0]-s->knock_base[0],dy=s->knock_stand[1]-s->knock_base[1];
    return (float)sqrt(dx*dx+dy*dy);
}
static void knock_rest(slot_t *s,int force) {
    float out[3],stand[3];int kind;
    if(!aw_combat_knock_rest || !knock_rest_on || !s->knock_rest || !s->e || s->e->free)return;
    kind=aw_combat_knock_rest(s->e,s->knock_base,s->base[G_KNOCK],force,&s->knock_frame,s->knock_seen,out,stand);
    if(kind<0)return;
    s->knock_kind=(signed char)kind;VectorCopy(stand,s->knock_stand);s->knock_rest=2;
    if(kind<BODY_REST_KINDS)knock_rests[kind]++;
    if(!VectorCompare(out,s->e->v.origin)){VectorCopy(out,s->e->v.origin);SV_LinkEdict(s->e,false);knock_rest_moves++;}
    if(readout.value)Con_Printf("Combat: %s lies with its origin at %.1f %.1f %.2f; it gets up at %.1f %.1f %.2f, %.1f "
                                "from where it was knocked (rest kind %d)\n",s->f.name,(double)out[0],(double)out[1],
                                (double)out[2],(double)stand[0],(double)stand[1],(double)stand[2],(double)knock_moved(s),kind);
}
/* the get-up has ended (or the fight lets it go while it is down): it stands where its body lies, never back where it
 * was knocked */
static void knock_stand(slot_t *s) {
    if(!s->knock_rest || !s->e || s->e->free){s->knock_rest=0;return;}
    knock_rest(s,1);
    if(s->knock_rest==2 && knock_rest_on){
        float d=knock_moved(s);
        if(!VectorCompare(s->knock_stand,s->e->v.origin)){VectorCopy(s->knock_stand,s->e->v.origin);SV_LinkEdict(s->e,false);}
        knock_stands++;if(d>knock_stood_most)knock_stood_most=d;
        if(readout.value)Con_Printf("Combat: %s stands up where it lay, %.1f from where it was knocked\n",s->f.name,(double)d);
    }
    s->knock_rest=0;
}
/* the test's and the report's view (aw_corpse_rest.c): E's knock record. 1 while E is a fighter knocked down or out:
 * where it was knocked, where it would stand up (BASE until a walk), the kind of its last walk (-1 none yet) and whether
 * the knock rest is on. */
int AW_CombatKnockRestRecord(edict_t *e,float base[3],float stand[3],int *kind,int *on);
/* ACTOR-ATTACK-ONE-CLOCK-69: the clock of the swing or shot of type s->attack that starts now, at SPEED (the weapon's;
 * 1 without one). Every swing ran on the layout's one attack group (a person's the hand-to-hand chop: about 1 s, the
 * blow at 0.714 of it) whatever group the actor was seen to play. Now a skeletal actor's swing takes the time of the
 * span its picture plays (its weapon group's own keys, AW_AnimKitAttackTiming) and lands its blow, or lets its shot
 * go, at that group's hit key (OpenMW 0.53 character.cpp: the weapon group at its own key times scaled by the
 * weapon's speed, the damage at its "<type> hit" key, a shot at "shoot release"; read, not copied); an actor without
 * such a span (a baked model, a creature's own attacks) keeps the layout's group and its hit fraction as before. */
static void swing_clock(slot_t *s,float speed) {
    float seconds=0,hit=0;
    if(!(speed>0))speed=1;
    s->swing_time=duration(s,G_ATTACK)/speed;s->swing_hit=s->hit_fraction;s->swing_clock=1;
    if(AW_AnimKitAttackTiming(s->e,s->attack,&seconds,&hit) && seconds>0 && hit>=0 && hit<=1){
        s->swing_time=seconds/speed;s->swing_hit=hit;s->swing_clock=2;
    }
}
/* ACTOR-ATTACK-ONE-CLOCK-69: a hit recovery starts. Every hit lasted the layout's hit group (hit1's length) while the
 * actor was seen to play a random hit1..hitN stretched onto it; now it lasts the span of the hitN the pick will show
 * (AW_AnimKitHitTiming rolls it and keeps the roll for the send), as the original's hit state ends with its own group
 * (OpenMW 0.53 character.cpp refreshHitRecoilAnims; read, not copied); an actor without one keeps the layout's group. */
static void start_hit(slot_t *s) {
    float seconds=0;
    set_state(s,S_HIT,G_HIT);
    s->hit_time=duration(s,G_HIT);s->hit_clock=1;
    if(AW_AnimKitHitTiming(s->e,&seconds) && seconds>0){s->hit_time=seconds;s->hit_clock=2;}
}
/* ACTOR-HIT-CANCELS-OWN-ATTACK-69: the hit recovery of a damaging blow on the fighter of slot S that did not knock it
 * down. It replaced the fighter's own swing, shot or cast, so its blow never landed and a fast attacker could keep an
 * enemy from ever striking. The original (OpenMW 0.53 apps/openmw/mwmechanics/character.cpp; read, not copied): a
 * person's hit plays under its attack (Priority_Hit below the weapon's priority, character.hpp), the attack goes on and
 * its blow lands, and the hit is cut off when the attack ends (updateWeaponState 1824-1827: "cancel stagger animation at
 * the end of an attack"); a creature gets no hit recovery at all while it attacks or casts (refreshHitRecoilAnims
 * 401-405: not an NPC and the upper body past WeaponEquipped); only a knockdown or a knockout cancels the attack
 * (464-475), as before here. While a person's recovery runs under its attack it is staggered: it cannot block
 * (combat.cpp blockMeleeAttack refuses getHitRecovery). */
static unsigned long hits_under_attack,hits_attacking_creature;   /* dbg combat */
static void hit_recovery(slot_t *s) {
    if(s->passive)return;   /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight has no hit state */
    if(s->state==S_SWING || s->state==S_CAST){
        if(s->f.creature)hits_attacking_creature++;
        else{s->hit_under=1;s->f.staggered=1;hits_under_attack++;}
        return;
    }
    start_hit(s);
}
/* ACTOR-KNOCKOUT-NO-GET-UP-69: the knocked-out fighter of slot S has its fatigue back. The fight dropped its knockout
 * there and then, so it snapped up from the floor. The original lets the knockout group play on from where it is to its
 * "stop" key, the get-up, with the actor still down (no evasion, the knocked-down damage multiplier, no block), and ends
 * the hit state only when the group stops playing (OpenMW 0.53 apps/openmw/mwmechanics/character.cpp
 * refreshHitRecoilAnims 407-423: setLoopingEnabled off, then the end; read, not copied). Here it stays down (knocked 1)
 * while the send plays the group on to its stop key (aw_animkit.c AW_AnimKitKnockoutFrame), and for an actor the send
 * does not play that way the layout's knock group goes on from the frame it was held at (its middle) to its end. */
static unsigned long knockouts_up,knockouts_up_kit;   /* dbg combat */
static unsigned long own_attack_swings;   /* dbg combat: CREATURE-ATTACK-PICTURE-DAMAGE-APART-69 (think) */
static void knockout_ends(slot_t *s) {
    float held=((float)(s->count[G_KNOCK]/2)+.01f)*s->step[G_KNOCK];   /* inside the held frame, not on its edge */
    s->f.knocked=1;s->rising=1;knockouts_up++;
    if(s->state_time>held)s->state_time=held;    /* animate held this frame while out: on from it */
}

/* ---- traces for aw_npcpath.c (the companion's: player passed through) ---- */
static float player_solid;
static void pass_player(int on) {
    edict_t *p=player();if(!p)return;
    if(on){player_solid=p->v.solid;p->v.solid=SOLID_NOT;}else p->v.solid=player_solid;
}
static int sweep(void *context,int dx,int dy) {
    edict_t *e=context;vec3_t start,end;trace_t tr;
    VectorCopy(e->v.origin,start);start[2]+=STEP_UP;
    VectorCopy(start,end);end[0]+=dx;end[1]+=dy;
    tr=SV_Move(start,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
    return !tr.startsolid && !tr.allsolid && tr.fraction==1;
}
/* ACTOR-WATER-WALKING-NOT-APPLIED-75 (aw_walk.c, aw_links.h): the water's surface is a floor for a fighter with Water
 * Walking, as its step keeps it (a weak "none" in the host fixtures without aw_walk.c) */
int AW_WalkWaterCell(edict_t *e,float x,float y,float z,float span,float *floor_z);
static int cell(void *context,int x,int y,int z,int *floor_z) {
    edict_t *e=context;vec3_t start,end;trace_t tr;float water;int ground;
    start[0]=end[0]=x;start[1]=end[1]=y;start[2]=z+AW_PATH_STEP;end[2]=z-AW_PATH_STEP;
    tr=SV_Move(start,e->v.mins,e->v.maxs,end,MOVE_NORMAL,e);
    ground=!(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<AW_WALKABLE_Z);
    /* the surface where it lies over the ground (or no ground is in the step's reach) */
    if(AW_WalkWaterCell(e,(float)x,(float)y,(float)z,AW_PATH_STEP,&water) && (!ground || water>tr.endpos[2])){
        if(floor_z)*floor_z=(int)floor(water);
        return 1;
    }
    if(!ground)return 0;
    if(floor_z)*floor_z=(int)floor(tr.endpos[2]);
    return 1;
}
static void face_player(edict_t *e,edict_t *p) {
    e->v.angles[1]=AW_PathHeading((int)(p->v.origin[0]-e->v.origin[0]),(int)(p->v.origin[1]-e->v.origin[1]))*360.0f/AW_PATH_FAN-90;
    e->v.angles[0]=e->v.angles[2]=0;
}

/* ---- engagement ---- */
void (*aw_combat_actor_released)(edict_t *e);
void (*aw_combat_actor_died)(edict_t *e);
/* GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: an actor's first think, run now when a fight starts before it (NULL = none:
 * the host tests). aw_actors.c binds it and declares it there (aw_combat.h is keyed by the combat stage). world.qc aw_npc
 * spawns an actor with no box and not solid; its first think, a tenth of a second later (aw_npc_floor), sets it on the
 * floor, gives it its box and makes it solid. A fight holds the actor's think until it ends (AW_CombatEngage below), so
 * one started in that tenth of a second (the stats gym's partner put back after a kill, engaged the next frame; a fight
 * on sight or a script's StartCombat right after a spawn) was fought with no box: a shot passed through the actor. */
void (*aw_combat_actor_stand)(edict_t *e);
/* ACTOR-HEALTH-STATES-74 (FIGHT-START-HEALS-HURT-RESIDENT-74; H1, H2): an actor's health, magicka, fatigue and death are
 * its record's; a fight works on a copy, the slot's sheet (aw_actorhealth.h "THE FIGHT SHEET"). LOAD: a fight that
 * starts takes the record's values into its sheet (1 loaded; 0 no record: the caller's sheet stands; -1 the record is
 * dead: no fight, only a body's slot). STORE: the sheet onto the record before a slot is let go or started again, at a
 * death, before a place unloads and before a save copies the records: the last write of a fight is never lost. NULL:
 * none (the host tests). aw_mwhost.c binds both and declares them there: aw_combat.h is keyed by the CHIM world stage. */
int (*aw_combat_sheet_load)(edict_t *e,aw_fighter_t *sheet);
int (*aw_combat_sheet_store)(edict_t *e,const aw_fighter_t *sheet);
/* what the store after it is, for dbg actorstate trace (aw_actorhealth.c AW_ActorSheetWhy; NULL: none) */
void (*aw_combat_sheet_why)(const char *why);
static unsigned long sheets_loaded,sheets_stored,dead_refused;
/* the counts since the start (dbg actorstate): sheets loaded at a start, stored, fights refused to a dead record */
void AW_CombatSheetCounts(unsigned long out[3]);
void AW_CombatSheetCounts(unsigned long out[3]) {out[0]=sheets_loaded;out[1]=sheets_stored;out[2]=dead_refused;}
static void sheet_store(slot_t *s,const char *why) {
    if(!s->e || s->e->free || !aw_combat_sheet_store)return;
    if(aw_combat_sheet_why)aw_combat_sheet_why(why);
    aw_combat_sheet_store(s->e,&s->f);sheets_stored++;
}
/* a fighter's death: its sheet onto its record (the record dead at once), then onto the change list (aw_actors.c) */
static void actor_died(slot_t *s) {
    sheet_store(s,"death");
    if(aw_combat_actor_died)aw_combat_actor_died(s->e);
}
/* `dbg combat calm` and `dbg combat off` (NULL: none; aw_mwhost.c binds it and declares it there: aw_combat.h is keyed
 * by the CHIM world stage) */
void (*aw_combat_calmed)(void);
/* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the weapon and shield go into the hand at the draw's attach key and leave it at the
 * put-away's detach key, as in the original (OpenMW 0.53 character.cpp 1069-1082; aw_animkit.c over_items). Before,
 * they were in the hand from the draw's first frame and gone before the put-away played. The set is spawned at the
 * engage as before and held out of the hand (its model off the send) until the kit says the key has passed, at most
 * ITEMS_HOLD_SECONDS; at the fight's end a resident whose put-away the send will play (AW_AnimKitSheathes) hands its
 * set to the sheathe list, which keeps it on the hand until the detach key, at most SHEATHE_SECONDS. An actor the kit
 * does not drive (a baked one, the kit off) shows and hides its set as before. Cost: a few compares a fight frame. */
static const float items_hold_seconds=3,sheathe_seconds=2;
static struct {edict_t *e,*item[AW_ITEMS_KINDS];float until;} sheathes[FIGHTS];
static unsigned long items_held_count,sheathes_kept,sheathes_timed_out;   /* dbg combat */
void AW_ItemsMoveSet(edict_t *from[AW_ITEMS_KINDS],edict_t *to[AW_ITEMS_KINDS]);   /* aw_items.c, declared there */
/* ENGINE-FLOAT-INT-STORE-CLOBBER-72: a held item's model index as an integer, returned in a register, never converted
 * straight into the slot's table: in the -O2 engine the 68040 float-to-integer conversion stored into
 * s->item_model[k] used its own FPCR scratch register as the element's index, so the model kept for the draw went to
 * the wrong place (the gate's engine step, tools/check_fpcr_store_clobber.py, refuses that code) */
#if defined(__GNUC__)
#define MODEL_APART __attribute__((noinline))
#else
#define MODEL_APART
#endif
static MODEL_APART int model_index_of(const edict_t *e) {return (int)e->v.modelindex;}
static void items_drawn(slot_t *s,int in_hand) {
    int k;
    for(k=0;k<AW_ITEMS_KINDS;k++){
        edict_t *i=s->item[k];
        if(!i || i->free)continue;
        if(!in_hand && i->v.modelindex>0){s->item_model[k]=(short)model_index_of(i);i->v.modelindex=0;}
        else if(in_hand && s->item_model[k]>0 && i->v.modelindex==0)i->v.modelindex=s->item_model[k];
    }
    if(in_hand)memset(s->item_model,0,sizeof(s->item_model));
}
static void items_hide(slot_t *s) {
    AW_ItemsHide(s->item);s->items_held=0;memset(s->item_model,0,sizeof(s->item_model));
}
void AW_CombatItemsInHand(edict_t *e,int in_hand);   /* aw_animkit.c over_items; not in aw_combat.h (a stage keys it) */
void AW_CombatItemsInHand(edict_t *e,int in_hand) {
    slot_t *s=e?slot_of(e):NULL;
    if(!s)return;
    if(!in_hand && !s->items_held && (s->item[0] || s->item[1])){    /* nothing held: nothing to hold back */
        items_drawn(s,0);s->items_held=1;s->items_hold_until=(float)sv.time+items_hold_seconds;items_held_count++;}
    else if(in_hand && s->items_held){items_drawn(s,1);s->items_held=0;}
}
void AW_CombatSheathed(edict_t *e);                  /* aw_animkit.c over_items, at the put-away's detach key */
int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item);   /* aw_items.c, declared there */
void AW_CombatSheathed(edict_t *e) {
    int i;slot_t *s;
    for(i=0;i<FIGHTS;i++)if(sheathes[i].e && sheathes[i].e==e){AW_ItemsHide(sheathes[i].item);sheathes[i].e=NULL;}
    /* ARENA-RANGED-NO-AMMO-69: a fighter putting its weapon away for its fists (rerate): the weapon goes now */
    if(e && (s=slot_of(e))!=NULL && s->stowing){s->stowing=0;(void)AW_ItemsWield(e,s->item,-1);}
}
/* ARENA-RANGED-NO-AMMO-69 (aw_animkit.c drive): the weapon E's fight holds now for its stance, once the fight changed
 * its weapon (rerate): 0..11 the original's weapon type, -3 hand to hand (aw_animpick.h AW_PW_HANDTOHAND); -100 when
 * it never changed it (the stance stays its record's weapon, as before) or E fights in no slot */
int AW_CombatWieldType(edict_t *e);
int AW_CombatWieldType(edict_t *e) {
    slot_t *s=e?slot_of(e):NULL;
    if(!s || !s->wield || s->were)return -100;
    return s->f.weapon?s->f.weapon-1:-3;
}
/* ---- ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (v0.0.76): an NPC's spell stance ----
 * The original readies the spell when an actor's next action is a spell or a magic item, and draws the weapon again
 * when it is the weapon (OpenMW 0.53 aicombataction.cpp ActionSpell::prepare 50-54, ActionEnchantedItem::prepare 66-75:
 * the Spell draw state; ActionWeapon::prepare 99-117: the Weapon one; read, not copied). The send plays the change
 * (aw_animkit.c drive: the put-away, spellcast equip, idlespell, spellturnleft and spellturnright, spellcast unequip)
 * and no attack or cast starts before it is done (action_turn: AW_AnimKitStanceWaits). A werewolf never: its claws. */
static int spell_stance(const slot_t *s) {
    return !s->were && (s->state==S_CAST || (s->act==ACT_SPELL && s->spell>=0) || (s->act==ACT_ITEM && s->mitem>0));
}
int AW_CombatSpellStance(edict_t *e);   /* aw_animkit.c drive, which declares it */
int AW_CombatSpellStance(edict_t *e) {slot_t *s=e?slot_of(e):NULL;return s && spell_stance(s);}
/* the weapon (the set's first item) out of E's hand while the spell stance is up, from the weapon's put-away
 * (IN_HAND 0, at its detach key) to its next draw (1, when the draw has no group to play; one that plays puts it back at
 * its attach key with the shield: AW_CombatItemsInHand). The shield stays on the arm (OpenMW 0.53: the weapon is shown
 * only in the Weapon draw state, npcanimation.cpp; the carried left unless the weapon type is two-handed,
 * actoranimation.cpp updateCarriedLeftVisible 161-184; read, not copied). Its model index waits in the set's
 * item_model, as a draw's does. */
static unsigned long spell_hands,spell_hands_back;   /* dbg combat */
void AW_CombatSpellHand(edict_t *e,int in_hand);     /* aw_animkit.c, which declares it */
void AW_CombatSpellHand(edict_t *e,int in_hand) {
    slot_t *s=e?slot_of(e):NULL;edict_t *w;
    if(!s || !(w=s->item[0]) || w->free)return;
    if(!in_hand && !s->items_held && w->v.modelindex>0){s->item_model[0]=(short)model_index_of(w);w->v.modelindex=0;spell_hands++;}
    else if(in_hand && !s->items_held && s->item_model[0]>0){
        if(w->v.modelindex==0)w->v.modelindex=s->item_model[0];
        s->item_model[0]=0;spell_hands_back++;
    }
}
int AW_AnimKitStanceWaits(edict_t *e,int spell);     /* aw_animkit.c, declared there */
/* ---- CORPSE-WEAPON-GONE-AFTER-FIGHT-69 (v0.0.72): a body keeps what it died holding ----
 * The original shows a dead actor's weapon in its hand when it died with the weapon drawn, and keeps it there until it
 * is taken from the body's inventory (OpenMW 0.51 mwmechanics/weapontype.cpp getActiveWeapon 17-47: the weapon is shown
 * only in the Weapon draw state; character.cpp 922-943 sets an actor up dead with it shown again; npcanimation.cpp
 * updateParts takes a taken one off; read, not copied). Here the set a fighter died holding went with its fight slot:
 * when a new fighter took the slot and when the body's place was loaded again, the body lay empty handed. Now:
 *  - a death in a fight tells the record whether the set was in the hands (aw_combat_died_armed: AWL_DIED_ARMED, saved);
 *  - a dead fighter's slot that goes hands its set to BODIES, which keeps it on the body (posed again only when the
 *    body's drawn frame or place changes: aw_items.c AW_ItemsPreSend) until the body goes, is fought over again, or
 *    the items are taken (aw_items.c AW_ItemsRecordChanged empties it);
 *  - a saved death laid down again (AW_CombatLayCorpse) shows the set when its record says it died holding it, less
 *    what was taken since (aw_items.c AW_ItemsShow).
 * A body's set takes edicts beyond the slots' kept ones: items_spare counts the bodies' sets with the slots', so a new
 * fighter's items are drawn only with edicts to spare, as before. 16 entries of 12 bytes. */
void (*aw_combat_died_armed)(edict_t *e,int armed);   /* aw_mwhost.c binds and declares them (aw_combat.h: the CHIM */
int (*aw_combat_lay_armed)(edict_t *e);               /* world stage keys it) */
static struct {edict_t *e,*item[AW_ITEMS_KINDS];} bodies[FIGHTS];
static unsigned long bodies_kept,bodies_full,bodies_laid_armed;   /* dbg combat */
static int body_holds(int i) {return bodies[i].e && (bodies[i].item[0] || bodies[i].item[1]);}
/* edict E's body set goes (E is fought over again, or the fights are cleared: NULL every one) */
static void bodies_drop(edict_t *e) {
    int i;
    for(i=0;i<FIGHTS;i++)if(bodies[i].e && (!e || bodies[i].e==e)){AW_ItemsHide(bodies[i].item);bodies[i].e=NULL;}
}
/* S's fighter dies now: its record is told whether its set is in its hands (not held out of them for the draw) */
static void died_holding(slot_t *s) {
    int k,armed=0;
    for(k=0;k<AW_ITEMS_KINDS;k++)if(s->item[k] && !s->item[k]->free && s->item[k]->v.modelindex>0)armed=1;
    if(aw_combat_died_armed && s->e && !s->e->free)aw_combat_died_armed(s->e,armed);
}
/* S's dead fighter lets its slot go: its set in the hands stays on the body (BODIES), or goes when the list is full */
static void body_keep(slot_t *s) {
    int i;
    if(!s->e || s->e->free || s->items_held || (!s->item[0] && !s->item[1]))return;
    for(i=0;i<FIGHTS && body_holds(i) && !bodies[i].e->free;i++){}
    if(i==FIGHTS){bodies_full++;return;}
    AW_ItemsHide(bodies[i].item);     /* a gone body's leftovers, if any */
    AW_ItemsMoveSet(s->item,bodies[i].item);bodies[i].e=s->e;bodies_kept++;
}
/* the fight is over for S's living actor: its set stays on its hand for the put-away the send will play, or goes now */
static void items_put_away(slot_t *s,edict_t *alive) {
    int i;
    if(s->items_held || (!s->item[0] && !s->item[1]) || !alive || !AW_AnimKitSheathes(alive)){items_hide(s);return;}
    AW_CombatSheathed(alive);
    for(i=0;i<FIGHTS && sheathes[i].e;i++){}
    if(i==FIGHTS){items_hide(s);return;}
    AW_ItemsMoveSet(s->item,sheathes[i].item);sheathes[i].e=alive;sheathes[i].until=(float)sv.time+sheathe_seconds;
    sheathes_kept++;
}
/* every fight frame: a set being put away follows its hand (aw_items.c poses it again at the frame sent) until the
 * detach key, its actor gone or hidden (a Disable after StopCombat sets no model) or its time up; NOW 0: all go */
static void sheathes_update(int now) {
    int i;
    for(i=0;i<FIGHTS;i++){
        edict_t *e=sheathes[i].e;
        if(!e)continue;
        if(!now || e->free || e->v.modelindex<=0 || sv.time>=sheathes[i].until){
            if(now && !e->free && e->v.modelindex>0)sheathes_timed_out++;
            AW_ItemsHide(sheathes[i].item);sheathes[i].e=NULL;continue;
        }
        AW_ItemsUpdate(e,sheathes[i].item);
    }
}
/* the action loop (v0.0.74, slice g): the hit attempt actors (OpenMW 0.53 npc.cpp onHit 699-712, creature.cpp
 * onHit 374-387; read, not copied): when a blow, a shot or a harmful spell of A reaches V, a hit or a miss, V keeps A and
 * A keeps V as its hit attempt actor, each only when it has none yet and A fights V or is the player. The player's is
 * PLAYER_TRIED (an edict number, 0 none), a fighter's its slot's tried_with. They go with the fight (actors.cpp
 * 1578-1589: the actor dead or no longer fighting; tried_check, release) and with the map. fight_check asks them: a
 * fighter that cannot fight the player flees after such an attempt between them, else its fight ends (aicombat.cpp
 * 233-242). A fighter's harmful spell is counted where it lands, the host's landing (aw_mwhost.c AW_MwscriptLandFrom,
 * which knows its caster): AW_CombatHitAttempt below (DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75; until v0.0.76 it was not). */
static short player_tried;
static unsigned long hit_attempts;
static void tried_check(void) {
    slot_t *t;
    if(player_tried>0 && player_tried<sv.num_edicts && (t=slot_of(EDICT_NUM(player_tried)))!=NULL && !t->f.dead &&
       t->state!=S_DEAD)return;
    player_tried=0;
}
static void hit_attempt(edict_t *a,edict_t *v) {
    edict_t *p=player();slot_t *sa,*sb;
    if(!a || !v || a==v)return;
    sa=a==p?NULL:slot_of(a);sb=v==p?NULL:slot_of(v);
    if(a!=p && (!sa || (sa->target_num?EDICT_NUM(sa->target_num)!=v:v!=p)))return;   /* A fights V, or is the player */
    tried_check();hit_attempts++;
    /* COMBAT-MUSIC-NEVER-ENDS-65: a blow, shot or spell between a fighter and the player: it holds the battle music again */
    if(a==p && sb)sb->away=0;
    if(v==p && sa)sa->away=0;
    if(v==p){if(!player_tried)player_tried=(short)NUM_FOR_EDICT(a);}
    else if(sb && !sb->tried_with)sb->tried_with=(short)NUM_FOR_EDICT(a);
    if(a==p){if(!player_tried)player_tried=(short)NUM_FOR_EDICT(v);}
    else if(!sa->tried_with)sa->tried_with=(short)NUM_FOR_EDICT(v);
}
/* DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75: an actor's harmful spell (its cast, its bolt, its weapon's or its round's
 * enchantment) reached V, the player or an actor: its hit attempt, as a blow's (OpenMW 0.53 spelleffects.cpp 365-368 calls
 * onHit, npc.cpp 699-712, creature.cpp 374-387). Called by the host's landing, which knows the caster. Before, only blows
 * and shots counted: a caster that had fought the player with spells alone and then could not fight him (he dropped
 * from Dagoth Ur's balcony to the bridge below it, straight under him) ended its fight instead of fleeing and coming back
 * (fight_check). Declared by its caller: aw_combat.h is keyed by the CHIM world stage. */
void AW_CombatHitAttempt(edict_t *a,edict_t *v);
void AW_CombatHitAttempt(edict_t *a,edict_t *v) {
    if(!a || !v || a->free || v->free || a==player())return;   /* the player's own spell: AW_CombatSpellHit counts it */
    hit_attempt(a,v);
}
static void release(slot_t *s) {
    edict_t *alive=s->e && !s->e->free && s->state!=S_DEAD?s->e:NULL;
    if(s->e && player_tried==NUM_FOR_EDICT(s->e))player_tried=0;   /* the action loop (v0.0.74): it goes with the fight */
    sheet_store(s,"release");   /* ACTOR-HEALTH-STATES-74 H1, H2: the fight's last values onto the record */
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: let go while down, it stands where its body lay (the last walk's place; nothing is
     * traced here) */
    if(alive && s->state==S_KNOCK && s->knock_rest==2 && knock_rest_on && !VectorCompare(s->knock_stand,alive->v.origin)){
        VectorCopy(s->knock_stand,alive->v.origin);SV_LinkEdict(alive,false);knock_stands++;
    }
    if(!alive && s->state==S_DEAD)body_keep(s);   /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: the body keeps its set */
    items_put_away(s,alive);
    if(s->cast_look)AW_MagicCastLookRelease(s->cast_look,-1);   /* a cast under way ends with the fight */
    if(alive)AW_AnimMover(alive,0);
    if(alive){alive->v.think=s->think;alive->v.nextthink=s->nextthink>0?(float)sv.time+.1f:0;}
    memset(s,0,sizeof(*s));
    if(alive && aw_combat_actor_released)aw_combat_actor_released(alive);
}
int AW_CombatActorState(edict_t *e) {
    slot_t *s=e?slot_of(e):NULL;
    return !s?0:s->f.dead || s->state==S_DEAD?2:1;
}
int AW_CombatActorEnd(edict_t *e) {
    slot_t *s=e?slot_of(e):NULL;
    if(!s)return 0;
    release(s);if(enemy==e)enemy=NULL;
    return 1;
}
/* DBG-VANISH-72 (aw_vanish.h): vanish on ends every fight on the player that is under way (OpenMW 0.51 aicombat: an
 * actor whose target is magically hidden gives up the attack); a fight between actors and a fallen fighter's slot stay.
 * The count of fights ended. */
int AW_CombatVanishEnd(void) {
    int i,n=0;
    for(i=0;i<FIGHTS;i++){
        slot_t *s=&slots[i];
        if(!s->e || s->target_num || s->f.dead || s->state==S_DEAD)continue;
        if(enemy==s->e)enemy=NULL;
        release(s);n++;
    }
    vanish_ended+=(unsigned long)n;
    return n;
}
int AW_CombatHealthPercent(edict_t *e) {
    slot_t *s=slot_of(e);
    if(!s || !(s->f.health_max>0))return -1;
    return s->f.health<=0?0:(int)(s->f.health*100/s->f.health_max);
}
/* THE "are we in a fight?" check (WAIT-DURING-COMBAT-36): someone fights the player near the player and the player
 * is alive. The battle music follows it (music_counts below, OpenMW music.lua: the battle playlist while an actor has
 * combat targets), and so do books, saves and soul gems. A rest or a wait asks the original's own test instead
 * (REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: aw_wait.c AW_RestEnemiesNear, OpenMW getEnemiesNearby), which reads the
 * fighters through AW_CombatPlayerFighter below.
 * COMBAT-MUSIC-NEVER-ENDS-65 (v0.0.76), OpenMW's rule (read in OpenMW 0.51: mwworld/player.cpp isInCombat 229-232,
 * mwmechanics/actors.cpp getActorsFighting 2276-2295, the music's scripts/omw/music/actor.lua 14-22): a fighter counts
 * while it is alive, its target is the player and it is within the actors processing range of the player, the whole 3D
 * distance (mwlua/types/actor.cpp isInActorsProcessingRange 388-405) of 7168 original units (settings-default.cfg, the
 * setting's default and its largest value, components/settings/categories/game.hpp 28-31). Before, a fighter counted
 * at any distance, so a fighter left far behind (a dbg tp away) held the battle music for good. A fleeing or unreachable
 * fighter within the range still counts here, as in OpenMW (its combat package stays through the flight, aicombat.cpp
 * 201-204 and 345-354): books, saves and waiting follow this. The battle music alone has the hold (music_counts). */
#define PROCESSING_RANGE 7168.0f   /* original units */
static int fights_you(const slot_t *s,const edict_t *p,int *beyond) {
    float dx,dy,dz,r=PROCESSING_RANGE*SCALE;
    if(!s->e || s->e->free || s->f.dead || s->target_num || s->passive)return 0;
    if(!p)return 1;   /* no player in play: counted as before */
    dx=s->e->v.origin[0]-p->v.origin[0];dy=s->e->v.origin[1]-p->v.origin[1];dz=s->e->v.origin[2]-p->v.origin[2];
    if(dx*dx+dy*dy+dz*dz>r*r){if(beyond)(*beyond)++;return 0;}
    return 1;
}
int AW_PlayerInCombat(void) {
    edict_t *p=player();int i;
    if(you.dead)return 0;
    for(i=0;i<FIGHTS;i++)if(fights_you(&slots[i],p,NULL))return 1;
    return 0;
}
/* COMBAT-MUSIC-NEVER-ENDS-65: the battle music's hold, an AmiWind presentation rule on top of OpenMW's (dbg combat music
 * hold N, not saved; 0 = OpenMW's rule alone). OpenMW plays the battle playlist while any fighter within the processing
 * range has a combat target (music.lua 55-63 and 122-123), fleeing or not, so a fighter that flees because it cannot
 * reach or cannot fight the player holds it as long as it stays within 7168 units: a slaughterfish struck from the
 * shore, a wolf whose path is lost. Here a fighter that fled (away_mark: it cannot reach the player, cannot fight it, or
 * fled by its Flee rating) stops holding the battle music MUSIC_HOLD seconds after its flight when none of these came
 * since: it started an attack (set_state), a blow, shot or harmful spell passed between it and the player (hit_attempt),
 * or it came AWAY_NEARER game units nearer the player than where it fled (think). Its fight goes on as in OpenMW (it
 * still counts for AW_PlayerInCombat). The explore playlist then returns at once, as OpenMW's does after the last
 * fighter (music.lua 125-146: no time after it). The cost: the fighters' slots read once a frame, one squared distance
 * each (fights_you), as AW_PlayerInCombat did before with its count. */
#define MUSIC_HOLD_DEFAULT 10.0f
#define AWAY_NEARER 64.0f            /* game units: 256 original units */
enum {AWAY_NONE,AWAY_UNREACHABLE,AWAY_CANNOT_FIGHT,AWAY_FLEE_RATING};
static const char *const away_why[]={"","it cannot reach you","it cannot fight you","by its Flee rating"};
static float music_hold=MUSIC_HOLD_DEFAULT;
static unsigned long music_hold_ends;   /* dbg combat music: the battle music ended by the hold */
static void away_mark(slot_t *s,edict_t *p,int why) {
    float dz;
    if(s->target_num || s->away)return;
    s->away=(unsigned char)why;s->away_at=(float)sv.time;s->away_gap=gap_to(s->e,p,&dz);
}
static int away_long(const slot_t *s) {return s->away && music_hold>0 && sv.time-s->away_at>=music_hold;}
/* the fighters that hold the battle music now; BEYOND and AWAY (when not NULL) count the others by why */
static int music_counts(edict_t *p,int *beyond,int *away) {
    int i,n=0;
    for(i=0;i<FIGHTS;i++){
        if(!fights_you(&slots[i],p,beyond))continue;
        if(away_long(&slots[i])){if(away)(*away)++;continue;}
        n++;
    }
    return n;
}
int AW_CombatHostiles(void) {
    int i,n=0;
    /* COMBAT-ACTOR-VS-ACTOR-62: a slot that fights another actor is no hostile of the player (no battle music, no
     * win; a rest asks AW_CombatPlayerFighter, REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75) */
    for(i=0;i<FIGHTS;i++)if(slots[i].e && !slots[i].e->free && !slots[i].f.dead && !slots[i].target_num && !slots[i].passive)n++;
    return n;      /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: nor is an actor that cannot fight (passive) */
}
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the living actors that cannot fight in a slot (aw_mwhost.c actors_from_fights
 * carries their health to their records; declared there, not in aw_combat.h) */
int AW_CombatPassives(void);
int AW_CombatPassives(void) {
    int i,n=0;
    for(i=0;i<FIGHTS;i++)if(slots[i].e && !slots[i].e->free && !slots[i].f.dead && slots[i].passive)n++;
    return n;
}
/* GAME-RECORDER-FIGHT-SEED-61: while the gameplay recorder records or plays back, the fights draw their seeds from the
 * recording's seed and the recording's own count of fights (recorder_fights), never from this game instance's count
 * (encounters, which differs between the game that recorded and the one that replays) or the clock. At the
 * recording's frame 0 the running generator is set from it too: a fight already on, or begun again by the starting
 * save's load, rolls the same dice in the recording and its replay. 0 = the recorder is off. */
static unsigned long recorder_seed,recorder_fights;
static unsigned long recorder_fight_seed(void) {
    unsigned long s=((recorder_seed^(recorder_fights*2654435761UL))*2246822519UL)&0xffffffUL;
    return s?s:1;
}
void AW_CombatRecorderSeed(unsigned long seed) {
    recorder_seed=seed&0xffffffffUL;recorder_fights=0;
    if(!seed)return;
    seed_used=recorder_fight_seed();AW_CombatSeed(&rng,seed_used);totals.seed=seed_used;
}
/* REST-CUT-TOO-OFTEN-67: the machine's boot seed (sys_amiga.c, after Host_Init) goes into the per-encounter seed, so
 * the first fight of every session no longer rolls the same dice (15808476, 11058447, 6300542 ... for encounters 1, 2,
 * 3 on every boot before). 0 (never set: the host tests) keeps those seeds. aw_combat_seed and the recorder win. */
static unsigned long boot_seed;
void AW_CombatBootSeed(unsigned long seed) {boot_seed=seed&0xffffffffUL;}
/* GYM-SEED-RANDOM-75: the stats gym's encounter observer (aw_gym.c sets it while its log is on or a station runs; NULL:
 * none, one pointer test an encounter): each encounter's seed once it is set, the count of encounters, and where the seed
 * came from (0: drawn, a new one this fight; 1: aw_combat_seed; 2: the gameplay recorder). An unseeded gym run
 * (dbg gym seed random) logs each fight's own seed by it, so any one fight replays with dbg combat seed SEED.
 * Not in aw_combat.h (the CHIM world's key). */
void (*aw_combat_encounter_seen)(unsigned long seed,unsigned long encounter,int source);
static void begin_encounter(void) {
    unsigned long seed=(unsigned long)seed_cvar.value;int source=seed?1:0;
    if(recorder_seed){recorder_fights++;seed=recorder_fight_seed();source=2;}
    /* 24 bits: exact in the float cvar, so a printed seed replays (aw_combat_seed). */
    if(!seed){seed=(0x41c64e6dUL^((boot_seed*2246822519UL)&0xffffffffUL)^((encounters+1)*2654435761UL))&0xffffffUL;if(!seed)seed=1;}
    AW_CombatSeed(&rng,seed);seed_used=seed;encounters++;
    react_seed=seed;   /* the action loop (v0.0.74): the reactions' times from the same seed, so a seed replays them */
    memset(&totals,0,sizeof(totals));totals.seed=seed;totals.started=sv.time;
    memset(&cost,0,sizeof(cost));      /* the thinks per second of dbg combat are this encounter's */
    memset(&frame_worst,0,sizeof(frame_worst));memset(&think_worst,0,sizeof(think_worst));   /* and its worst frame and think */
    thinks_held=think_frames_capped=0;think_from=0;   /* the turns from the first slot: a seed replays the fight */
    /* GYM-SHOOT-LINE-END-EXTRA-SHOT-74: the player's swing under way stays the one it is (watch_punch). The punch's start
     * was set back here, so a fight that began while a swing played out (the first blow on an actor in no fight, the
     * stats gym's partner engaged again after its line or a kill) made that swing a new one: struck again at once, at
     * no strength, a second arrow loosed for one draw. */
    AW_CombatPlayerSheet(&you);you_valid=1;dead_music=0;
    memset(&retry,0,sizeof(retry));
    {edict_t *p=player();
     if(p){retry.valid=1;VectorCopy(p->v.origin,retry.origin);VectorCopy(p->v.v_angle,retry.angles);retry.angles[0]=retry.angles[2]=0;
           retry.you=you;retry.you.health=p->v.health>0?p->v.health:you.health;}}
    if(aw_combat_encounter_seen)aw_combat_encounter_seen(seed,encounters,source);   /* GYM-SEED-RANDOM-75 */
}
/* Make an NPC hostile to the player. fighter: its sheet; layout: frame
 * groups (fighters.txt) or NULL for the model's own frames. */
/* Set by AW_CombatTestEngage(t,1): the slot is taken only to hold a corpse (a killed actor's saved death applied on
 * a scene load): no encounter starts, no weapon is drawn, no battle cry and no "attacks" line (COMBAT-DEAD-ACTOR-RELOAD-59). */
static int engage_dead;
static int lay_saved;       /* AW_CombatLayCorpse: a saved death laid down again (no essential message) */
/* PLAZA-FABRICANTS-LIVE-AT-START-67: 1 when E's reference is out of the world by a script's Disable (or taken): the
 * world change list's answer (aw_mwhost.c AW_ObjectDisabled). OpenMW 0.51 World::disable takes such a reference out of
 * the scene, so nothing fights it and it fights nobody (mwworld/worldimp.cpp; its local script keeps running). Here the
 * disabled edict stays with its model taken off, so every fight it would start is refused at the one engage below. */
static unsigned long disabled_refused;
static int disabled_actor(edict_t *e) {
    eval_t *v=e?GetEdictFieldValue(e,"aw_ref"):NULL;
    return v && v->_float>=1 && v->_float<=16777215.0f && AW_ObjectDisabled((unsigned int)v->_float);
}
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight. The Heart of Lorkhan (heart_akulakhan: Fight 0, every
 * attack value 0, moving by no means) ran the whole attack cycle once it was struck: swings with their sound, the miss's
 * push on the player, an attack line on the console. OpenMW 0.51 (read, not copied): combat.cpp isAggressionCapable
 * keeps an actor that cannot move out of aggression, and aicombat.cpp AiCombat::execute takes no action at all for one
 * ("no actions for totally static creatures"); a creature that holds no weapon and whose own attacks are all 0 has
 * nothing to strike with. The rule: a four-legged creature (its own attacks, not hand to hand) with no weapon and every
 * attack value 0, with Fight 0 or moving by no means (STATIONARY: AW_ActorStationary), cannot fight. A creature with
 * attack values that cannot move (the Kwama Queens) still strikes what comes within its reach
 * (HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65). Its fight slot is passive: it takes the blows, the script's HitOnMe and the
 * health bar, and nothing else (no target, no think of the fight, no swing, cast, block, dodge, hit or knock, no voice).
 * Declared here and by the test: aw_combat.h is keyed by the CHIM world stage. */
int AW_CombatCannotFight(const aw_fighter_t *f,int stationary);
int AW_CombatCannotFight(const aw_fighter_t *f,int stationary) {
    int i;
    if(!f || f->creature!=1 || f->weapon)return 0;
    for(i=0;i<6;i++)if(f->damage[i/2][i%2])return 0;
    return !f->fight || stationary;
}
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: what starts the next engage, said by its caller just before it (the player's blow,
 * on sight, a script's StartCombat with the script and the reference, a crime, an ally) and printed with the actor and
 * its target on the one console line of every move into combat (aw_combat_readout); used by that engage and cleared.
 * The target's name for a fight between two actors (AW_CombatEngageAgainst); none: the player. Declared by its callers
 * (aw_mwhost.c), not in aw_combat.h. */
static char engage_cause[128],engage_target[32];
void AW_CombatEngageCause(const char *cause);
void AW_CombatEngageCause(const char *cause) {
    strncpy(engage_cause,cause?cause:"",sizeof(engage_cause)-1);engage_cause[sizeof(engage_cause)-1]=0;
}
static void engage_target_set(const char *name) {
    strncpy(engage_target,name?name:"",sizeof(engage_target)-1);engage_target[sizeof(engage_target)-1]=0;
}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_events.h; NULL while dbg events attack is off): a fight against the player
 * starts, its attacker and the cause its caller said (the console line's "started by") */
void (*aw_event_attack)(edict_t *e,const char *cause);
/* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: the slots in use at most (aw_combat_slots), a slot whose fighter has fallen
 * (a new fighter may take it), and the slots a new fighter can take now. AW_CombatSlotsFree is declared by its callers
 * (aw_mwhost.c, aw_ambient.c), not in aw_combat.h, which the CHIM world stage keys. */
static cvar_t slots_cvar={"aw_combat_slots","16"};
/* ARCHER-WAITS-UNDER-PLAYER-79: 1 = a walking fighter whose target is on another floor out of its sight, or that lost
 * the straight way, walks its room's path grid to it (aw_fightway.h), as a game starts; 0 (dbg combat ways off, not
 * saved) = the straight walk alone */
static int ways_on=1;
static unsigned long full_refused,items_left_out;
static int slot_cap(void) {int n=(int)slots_cvar.value;return n<1?1:n>FIGHTS?FIGHTS:n;}
static int slot_fallen(const slot_t *s) {return s->e && (s->f.dead || s->state==S_DEAD || s->e->free);}
int AW_CombatSlotsFree(void);
int AW_CombatSlotsFree(void) {
    int i,n=slot_cap();
    for(i=0;i<FIGHTS;i++)if(slots[i].e && !slot_fallen(&slots[i]))n--;
    return n>0?n:0;
}
/* The held weapon and shield of a fighter past the SLOTS the maps keep edicts for: drawn only while the map has edicts
 * to spare beyond everything kept for others (tools/map_engine_limits.py runtime_edicts: the companion and the arena
 * foe, SLOTS x AW_ITEMS_KINDS held items, the dropped items, the guards' torches), so a full map never stops the game
 * for a fifth fighter's sword (ED_Alloc ends the game when no edict is free). ED_Alloc's own rule for a freed edict. */
#define ITEMS_KEPT (2+SLOTS*AW_ITEMS_KINDS+AW_INVENTORY_DROPS+AW_ITEMS_CARRIERS)
int AW_CombatItemsRule(int drawn,int spare);    /* the rule alone, for its test: DRAWN fighters hold items, SPARE edicts */
int AW_CombatItemsRule(int drawn,int spare) {return drawn<SLOTS || spare>=ITEMS_KEPT+AW_ITEMS_KINDS;}
static int items_spare(void) {
    int i,k,n=0,spare=MAX_EDICTS-sv.num_edicts;edict_t *e;
    for(i=0;i<FIGHTS;i++)if(slots[i].e)for(k=0;k<AW_ITEMS_KINDS;k++)if(slots[i].item[k]){n++;break;}
    for(i=0;i<FIGHTS;i++)if(body_holds(i))n++;   /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: the bodies' sets take edicts too */
    if(n<SLOTS)return 1;                        /* the common case: no edict is looked at */
    for(i=svs.maxclients+1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free && (e->freetime<2 || sv.time-e->freetime>.5))spare++;
    }
    return AW_CombatItemsRule(n,spare);
}
/* ---- NPC-WEREWOLF-FIGHTS-ARMED-68 (v0.0.68): a character a script turned fights as the original's werewolf ----
 * OpenMW 0.51 (read, not copied; aw_combat_were.h): mechanicsmanagerimp.cpp setWerewolf takes every item off any actor
 * it turns; aicombataction.cpp prepareNextAction 170-174 gives a werewolf character hand to hand and nothing else (no
 * spell, potion or magic item is weighed, nor fleeing by the rating); combat.cpp getHandToHandDamage 489-514 makes its
 * blow health damage times the global WerewolfClawMult. Asked at the engage and at every think (one bit test for a
 * character not turned, aw_mwhost.c AW_MwscriptWerewolfNpc), so a BecomeWerewolf or an UndoWerewolf in the middle of a
 * fight changes how it fights at once; its own weapon, shield and armour come back with its own form. A creature is no
 * werewolf. The player's form is aw_move_werewolf (his sheet: AW_CombatPlayerSheet, you_refresh). */
static int were_of(edict_t *e) {return e && aw_combat_werewolf && aw_combat_werewolf(e);}
/* the claws' multiplier now: the global WerewolfClawMult (25 when the game has none, as OpenMW's default global) */
static float claw_mult(void) {
    float m=aw_combat_claw_mult?aw_combat_claw_mult():AW_WERE_CLAW_MULT_DEFAULT;
    return m==m && m>=0?m:AW_WERE_CLAW_MULT_DEFAULT;
}
static float claws_of(const slot_t *s) {return s->were?claw_mult():-1;}
static void fighter_were(slot_t *s) {
    int now=!s->f.creature && were_of(s->e);
    if(now==s->were)return;
    if(now){
        s->worn.weapon=s->f.weapon;s->worn.weapon_skill=s->f.weapon_skill;s->worn.shield=s->f.shield;
        s->worn.shield_class=s->f.shield_class;memcpy(s->worn.damage,s->f.damage,sizeof(s->worn.damage));
        s->worn.hit_classes=s->f.hit_classes;s->worn.reach=s->f.reach;s->worn.speed=s->f.speed;s->worn.weight=s->f.weight;
        s->worn.armor=s->f.armor;s->worn.weapon_health=s->f.weapon_health;s->worn.weapon_health_max=s->f.weapon_health_max;
        s->worn.shield_health=s->f.shield_health;s->worn.shield_health_max=s->f.shield_health_max;
        AW_CombatWerewolfClaws(&aw_combat_settings,&s->f);
        if(s->spell>=0)were_spells_left++;
        /* a cast under way is put away with the spell (setWerewolf 1890-1892) */
        if(s->state==S_CAST){
            if(s->cast_look){AW_MagicCastLookRelease(s->cast_look,-1);s->cast_look=0;}
            s->f.attacking=0;set_state(s,S_CHASE,G_IDLE);
        }
        s->spell=-1;s->shooting=0;s->ammo_known=0;   /* no spell, no shot: the claws (prepareNextAction 170-174) */
        s->mitem=0;s->act=ACT_WEAPON;                /* the action loop (v0.0.74): nor a magic item */
        items_hide(s);                               /* nothing held (aw_items.c draws nothing for it either) */
        were_turns++;
    }else{
        s->f.weapon=s->worn.weapon;s->f.weapon_skill=s->worn.weapon_skill;s->f.shield=s->worn.shield;
        s->f.shield_class=s->worn.shield_class;memcpy(s->f.damage,s->worn.damage,sizeof(s->f.damage));
        s->f.hit_classes=s->worn.hit_classes;s->f.reach=s->worn.reach;s->f.speed=s->worn.speed;s->f.weight=s->worn.weight;
        s->f.armor=s->worn.armor;s->f.weapon_health=s->worn.weapon_health;s->f.weapon_health_max=s->worn.weapon_health_max;
        s->f.shield_health=s->worn.shield_health;s->f.shield_health_max=s->worn.shield_health_max;
        fighter_load(s);s->act_until=(float)sv.time;  /* its load again; its next action weighed at its next reaction */
        /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): a bound item that came or went in that form is taken up now */
        if(AW_ActorBoundSlots(AW_MwscriptActorOf(s->e,NULL)) || AW_ActorIsBoundItem(s->wield_item) || s->bound_armor!=0 ||
           s->bound_hits_mask || s->bound_shield)
            s->weigh_again=s->worn_again=1;
        {const aw_actor_t *w=AW_MwscriptActorOf(s->e,NULL);
         if(w && ((w->flags&AWL_WORN) || w->nitems || AW_ActorSheetApart(w)))s->worn_again=1;}
        if(!s->f.dead && items_spare()){
            AW_ItemsShow(s->e,s->item);
            /* ARENA-RANGED-NO-AMMO-69: the weapon it took up when its rounds ran out, not its record's ranged one */
            if(s->wield && s->wield_item!=s->ranged_item)(void)AW_ItemsWield(s->e,s->item,s->wield_item);
        }
        were_backs++;
    }
    s->were=(unsigned char)now;
    if(readout.value)Con_Printf("Combat: %s fights %s\n",s->f.name,now?"as a werewolf: its claws only, no weapon and no spell":
                                "in its own form again: its own weapon and spells");
}
int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {
    slot_t *s=slot_of(e);int i,passive,loaded=0;double t0=Sys_FloatTime(),d0=disk_wait();char cause[128],target[32];
    aw_fighter_t start;
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: what its caller said started it, for this engage only */
    strcpy(cause,engage_cause);strcpy(target,engage_target);engage_cause[0]=engage_target[0]=0;
    if(!combat_on.value || !e || e->free || !fighter || !AW_CombatSettingsLoad())return 0;
    /* DBG-VANISH-72: the vanished player is not there (OpenMW 0.51 actors.cpp engageCombat and aicombat: an actor never
     * starts a fight on a target it cannot see, isTargetMagicallyHidden): no fight on the player starts, from sight, a
     * script's StartCombat or SetFight, a crime or an ally's join alike; a fight between actors and a corpse's slot do */
    if(!engage_dead && !target[0] && AW_Vanished(player())){vanish_refused++;return 0;}
    /* a disabled actor starts no fight and joins none: on sight (the ambient aggro), a script's StartCombat, a crime,
     * an ally's join or a resumed fight of the change list alike (the Plaza's fabricants, which their own script
     * fab_attack_1 / fab_attack_2 disables until FabAttack is 1). A corpse's slot (engage_dead) is not a fight. */
    if(!engage_dead && disabled_actor(e)){disabled_refused++;return 0;}
    if(!s && placed_dead(e))return 0;      /* NPC-STRIP-ALL-72: a body placed dead takes no fight (placed_dead) */
    if(!s && !engage_dead && aw_combat_actor_stand)aw_combat_actor_stand(e);   /* its first think before its fight holds it */
    if(!s){
        int cap=slot_cap(),used=0;
        for(i=0;i<FIGHTS;i++)used+=slots[i].e!=NULL;
        /* every slot in use: a fallen fighter's slot is reused (a pack of more than the slots keeps coming as the
         * first ones die, COMBAT-PACK-SLOTS-57); its death is handed to the actors' change list first, so the corpse
         * stays dead when its cell joins again (aw_actors.c) */
        if(used>=cap)for(i=0;i<FIGHTS;i++)if(slot_fallen(&slots[i])){
            if(!slots[i].e->free)actor_died(&slots[i]);
            release(&slots[i]);used--;break;
        }
        if(used>=cap){full_refused++;Con_Printf("Combat: %ld hostile NPCs already.\n",(long)cap);return 0;}
        for(i=0;i<FIGHTS && slots[i].e;i++){}
        s=&slots[i];}
    /* FIGHT-START-HEALS-HURT-RESIDENT-74 (ACTOR-HEALTH-STATES-74): the fight starts from the record, whatever started it
     * and whatever sheet the caller read (the actor table's full values for a blow, a shot, a spell, sight or a resumed
     * fight); a slot it holds already gives its newer values to the record first. A dead record starts no fight:
     * only a body's slot (engage_dead) */
    start=*fighter;
    if(s->e==e)sheet_store(s,"engage");
    if(aw_combat_sheet_load && (loaded=aw_combat_sheet_load(e,&start))<0 && !engage_dead){dead_refused++;return 0;}
    if(loaded>0)sheets_loaded++;
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight takes a passive slot: no encounter of its own */
    passive=!engage_dead && AW_CombatCannotFight(&start,AW_ActorStationary(e));
    if(!engage_dead && !passive && !AW_CombatHostiles())begin_encounter();
    items_hide(s);              /* a re-engaged NPC: its items again from the start */
    AW_CombatSheathed(e);       /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: a set still being put away goes (a new draw comes) */
    bodies_drop(e);             /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: and the set its body kept (shown again below) */
    memset(s,0,sizeof(*s));s->e=e;s->f=start;s->f.aware=1;s->passive=(unsigned char)passive;
    s->armed=(unsigned char)(start.weapon!=0);   /* ACTOR-FIGHT-WEAPON-NEVER-RERATED-69 */
    s->ranged_item=s->wield_item=-1;   /* ARENA-RANGED-NO-AMMO-69: read with its rounds (ammo_read) */
    s->think=e->v.think;s->nextthink=e->v.nextthink;e->v.nextthink=0;    /* its QuakeC idle stops */
    if(!layout){
        /* A resident fights in its full-kit model. Never silently present a
         * declared mover's standing-only poses as run/attack animation. */
        int declared=AW_AnimOf(e)->mover[0]!=0;
        AW_AnimMover(e,1);
        if(declared && !AW_AnimMoving(e))
            Con_Printf("Combat: %s mover unavailable; standing animation fallback\n",s->f.name);
    }
    if(!layout || !layout_parse(s,layout))layout_default(s);
    AW_PathReset(&s->path,(int)floor(e->v.origin[0]),(int)floor(e->v.origin[1]));
    AW_FightWayForget((int)(s-slots));   /* ARCHER-WAITS-UNDER-PLAYER-79 */
    /* COMBAT-ATTACK-DELAY-CUT-BY-THINK-74: no attack delay at the fight's start (OpenMW 0.53 aicombat.cpp 523,
     * mAttackCooldown 0): the first attack waits for the draw and a reaction in range and in sight; the 0.5 s here before
     * was counted down by the think's time, during the draw too (delay_step) */
    s->next_think=s->last_think=(float)sv.time;s->cooldown=0;
    s->spell=-1;   /* the action loop (v0.0.74): its first reaction, decision and sight test at its first think */
    s->react_at=s->act_until=s->sight_at=(float)sv.time;s->shown=-1;
    fighter_load(s);
    fighter_were(s);                           /* NPC-WEREWOLF-FIGHTS-ARMED-68: a turned character fights with its claws */
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): a fight that starts while its record wears bound items takes them up at
     * its first think (its bound weapon in the hand, its bound armour on its sheet) */
    {aw_actor_t *bound=AW_MwscriptActorOf(e,NULL);if(bound && AW_ActorBoundSlots(bound))s->weigh_again=s->worn_again=1;
     /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, part b): and a record that wears another set than its start set, or whose
      * items changed (a worn piece taken away in a game saved before), or whose start set's armour is not its sheet's
      * (the original's autoEquip against the sheet's first piece of each slot), the set it wears */
     if(bound && ((bound->flags&AWL_WORN) || bound->nitems || AW_ActorSheetApart(bound)))s->worn_again=1;}
    set_state(s,S_CHASE,G_IDLE);
    if(retry.valid && retry.npc[s-slots].e!=e){
        retry.npc[s-slots].e=e;VectorCopy(e->v.origin,retry.npc[s-slots].origin);VectorCopy(e->v.angles,retry.npc[s-slots].angles);
        retry.npc[s-slots].f=s->f;
    }
    if(engage_dead){start_cost(Sys_FloatTime()-t0,disk_wait()-d0,0);return 1;}    /* a corpse: the caller marks it dead at once */
    if(passive)passive_engages++;
    /* a resident draws its weapon and shield (NPC-WEAPON-MESH-33); past the kept edicts only with room to spare */
    /* (a turned character, NPC-WEREWOLF-FIGHTS-ARMED-68: aw_items.c shows nothing in its hands, AW_ItemsShow's turned rule) */
    if(!items_spare())items_left_out++;
    else AW_ItemsShow(e,s->item);
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the one console line of every move into combat: the actor, what started it (its
     * caller's word: the player's blow, on sight, a script's StartCombat with the script and the references, a crime, an
     * ally's fight) and its target; an actor that cannot fight says so (it takes no target) */
    if(readout.value)Con_Printf("Combat: %s (level %ld) %s%s; seed %lu; edict %d, started by %s; target %s\n",s->f.name,
                                (long)s->f.level,passive?"cannot fight (no weapon, no attack; Fight 0 or no movement): it "
                                "only takes the blows":"attacks",s->were?" with its claws (a werewolf)":"",seed_used,
                                NUM_FOR_EDICT(e),cause[0]?cause:"a caller that did not say why",
                                passive?"none":target[0]?target:"the player");
    if(aw_event_attack && !passive && !target[0])aw_event_attack(e,cause[0]?cause:"a caller that did not say why");
    fight_warm(e);              /* AMBIENT-SOUND-READ-IN-FRAME-68: what its blows read, read now */
    if(!passive)voice(e,AW_VOICE_START);   /* an actor that cannot fight says no battle cry */
    start_cost(Sys_FloatTime()-t0,disk_wait()-d0,0);
    return 1;
}
static void shots_clear(void);
static void normal_memo_clear(void);
void AW_CombatClear(void) {
    int i;for(i=0;i<FIGHTS;i++)if(slots[i].e)release(&slots[i]);enemy=NULL;you_valid=0;retry.valid=0;player_tried=0;
    you_hit_at=-1;you_down_seen=0;shots_clear();
    normal_memo_clear();        /* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the weapons looked up are looked up again */
    sheathes_update(0);        /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: a clear puts every set away at once */
    bodies_drop(NULL);          /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: and the bodies' (laid again with their place) */
}
int AW_CombatPlayerReaction(float *age,int *roll) {
    if(age)*age=0;
    if(roll)*roll=0;
    if(!you_valid || you.dead){you_down_seen=0;return 0;}
    if(you.knocked!=you_down_seen){you_down_seen=you.knocked;you_down_at=(float)sv.time;}
    if(you.knocked){if(age)*age=(float)sv.time-you_down_at;return you.knocked==2?3:2;}
    if(you_hit_at<0 || sv.time<you_hit_at)return 0;
    if(age)*age=(float)sv.time-you_hit_at;
    if(roll)*roll=you_hit_roll;
    return 1;
}
/* The player died in the current fight and its start is known (aw_view.c offers "Retry fight"). */
int AW_CombatRetryAvailable(void) {return retry.valid && you_valid && you.dead && player()!=NULL;}
/* The death music is combat's (the death in a fight): aw_view.c does not play it again. */
int AW_CombatDeathMusicPlayed(void) {return music.value && you_valid && you.dead;}
/* Retry: everyone back where the fight began, at the health and fatigue they had then; the
 * opponents still hostile. An AmiWind extension (the original offers only the last save). */
int AW_CombatRetry(void) {
    edict_t *p=player();int i;
    if(!p || !AW_CombatRetryAvailable())return 0;
    if(pv.view_saved)p->v.view_ofs[2]=pv.view_base;
    memset(&pv,0,sizeof(pv));
    VectorCopy(retry.origin,p->v.origin);VectorCopy(vec3_origin,p->v.velocity);
    VectorCopy(retry.angles,p->v.angles);VectorCopy(retry.angles,p->v.v_angle);p->v.fixangle=1;
    if(p->v.movetype==MOVETYPE_NONE)p->v.movetype=MOVETYPE_WALK;
    you=retry.you;you.dead=you.knocked=0;you.staggered=0;you_store(p);
    SV_LinkEdict(p,true);
    for(i=0;i<FIGHTS;i++){
        slot_t *s=&slots[i];
        if(!s->e || s->e->free || retry.npc[i].e!=s->e)continue;
        s->f=retry.npc[i].f;s->f.aware=1;
        VectorCopy(retry.npc[i].origin,s->e->v.origin);VectorCopy(retry.npc[i].angles,s->e->v.angles);
        if(s->state==S_DEAD)s->e->v.solid=SOLID_SLIDEBOX;
        set_state(s,S_CHASE,G_IDLE);s->cooldown=1;s->struck=0;s->away=0;   /* COMBAT-MUSIC-NEVER-ENDS-65 */
        AW_PathReset(&s->path,(int)floor(s->e->v.origin[0]),(int)floor(s->e->v.origin[1]));
        SV_LinkEdict(s->e,false);
    }
    punch_started=-1;dead_music=0;battle=0;enemy=NULL;
    totals.won=0;totals.ended=0;
    if(readout.value)Con_Printf("Combat: the fight restarts (retry, seed %lu)\n",seed_used);
    return 1;
}
const aw_combat_stats_t *AW_CombatStats(void) {return &totals;}
unsigned long AW_CombatSeedUsed(void) {return seed_used;}
const aw_fighter_t *AW_CombatPlayer(void) {return you_valid?&you:NULL;}
const aw_fighter_t *AW_CombatFighter(edict_t *e) {slot_t *s=slot_of(e);return s?&s->f:NULL;}
/* MWSCRIPT-TICK-SHARE-66: the edicts that hold a fight slot now (in slot order), up to MAX; how many */
int AW_CombatFighterEdicts(edict_t **out,int max) {
    int i,n=0;
    for(i=0;i<FIGHTS && n<max;i++)if(slots[i].e && !slots[i].e->free)out[n++]=slots[i].e;
    return n;
}
int AW_CombatAttackType(edict_t *e) {slot_t *s=slot_of(e);return s?s->attack:-1;}
/* The fight in one line: what E does in its fight now, in a word (aw_playstate.c dbg playstate line): "wind" is a
 * swing whose blow has not come yet, "swing" the rest of it. NULL with no fight slot. Declared there, not in aw_combat.h
 * (the CHIM world stage keys that header). */
const char *AW_CombatDoing(edict_t *e);   /* its prototype here, as below */
const char *AW_CombatDoing(edict_t *e) {
    static const char *const word[]={"idle","wind","hurt","down","dead","flee","block","dodge","cast"};   /* S_CHASE.. */
    slot_t *s=e?slot_of(e):NULL;
    if(!s)return NULL;
    if(s->f.dead)return "dead";
    if(s->state==S_CHASE && s->f.moving)return "move";
    if(s->state==S_SWING && s->struck)return "swing";
    return word[s->state];
}
/* ACTOR-ATTACK-ONE-CLOCK-69: E's swing clock for the pick (aw_animkit.c drive shows a table-timed swing by it) and dbg
 * animkit pick; declared there, not in aw_combat.h (the CHIM world stage keys that header) */
int AW_CombatSwingClock(edict_t *e,float *seconds,float *hit,float *progress);   /* its prototype here, as above */
int AW_CombatSwingClock(edict_t *e,float *seconds,float *hit,float *progress) {
    slot_t *s=e?slot_of(e):NULL;
    if(!s || !s->swing_clock)return 0;
    if(seconds)*seconds=s->swing_time;
    if(hit)*hit=s->swing_hit;
    if(progress)*progress=(s->state!=S_SWING || !(s->swing_time>0))?-1.f:
                          (s->state_time>=s->swing_time?1.f:s->state_time/s->swing_time);
    return s->swing_clock;
}
/* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: the strength of E's swing (the roll its blow's damage takes, set before its clock is
 * read), for the kit's wind-up, release and follow-through (aw_animkit.c swing_plan); -1 with no fight slot. Declared
 * there, not in aw_combat.h (the CHIM world stage keys that header). */
float AW_CombatSwingStrength(edict_t *e);   /* its prototype here, as above */
float AW_CombatSwingStrength(edict_t *e) {
    slot_t *s=e?slot_of(e):NULL;
    return s?s->strength:-1;
}
/* ACTOR-KNOCKOUT-NO-GET-UP-69: E's knock state for the pick (aw_animkit.c drive plays a get-up as the knockout let go):
 * 0 no fight slot or standing, 1 knocked down, 2 knocked out, 3 getting up from a knockout (knockout_ends) */
int AW_CombatKnockState(edict_t *e);   /* its prototype here: aw_combat.h is keyed by the CHIM world stage */
int AW_CombatKnockState(edict_t *e) {
    slot_t *s=e?slot_of(e):NULL;
    if(!s || s->f.dead || s->state!=S_KNOCK || !s->f.knocked)return 0;
    return s->f.knocked==2?2:s->rising?3:1;
}
/* the same for E's hit recovery (start_hit): its clock, its seconds and the share played now (-1 after it) */
int AW_CombatHitClock(edict_t *e,float *seconds,float *progress);   /* its prototype here, as above */
int AW_CombatHitClock(edict_t *e,float *seconds,float *progress) {
    slot_t *s=e?slot_of(e):NULL;
    if(!s || !s->hit_clock)return 0;
    if(seconds)*seconds=s->hit_time;
    if(progress)*progress=(s->state!=S_HIT || !(s->hit_time>0))?-1.f:
                          (s->state_time>=s->hit_time?1.f:s->state_time/s->hit_time);
    return s->hit_clock;
}

/* ---- reactions: the AmiWind style miss (dodge or block), stagger ---- */
/* A side step of the NPC (+1 right, -1 left of its facing): the side with room. */
static int dodge_side(slot_t *s,edict_t *p) {
    float yaw=(s->e->v.angles[1]+90)*(float)M_PI/180;int k,dir;
    for(k=0;k<2;k++){
        dir=k?-1:1;
        if(sweep(s->e,(int)(Q_SinRad(yaw)*DODGE_UNITS*dir),(int)(-Q_CosRad(yaw)*DODGE_UNITS*dir)))return dir;
    }
    (void)p;return 0;
}
/* The AmiWind miss style's block (a failed roll shown as a block, npc_react_miss): the clip starts at its hit key
 * ("shield: block hit"), so the shield is up at the attacker's contact time, not a third of a second after it. */
static void start_block(slot_t *s) {
    set_state(s,S_BLOCK,G_BLOCK);
    s->state_time=(s->has_block?duration(s,G_BLOCK):block_seconds)*block_hit;
}
/* ACTOR-BLOCK-RULES-DIFFER-69: a blow the defender of slot S blocked (the roll: AW_CombatSwing). The original plays its
 * block as a hit state from the shield group's own start, "block start" to "block stop", after the blow (OpenMW 0.53
 * apps/openmw/mwmechanics/character.cpp refreshHitRecoilAnims 445-453 and 483-484; read, not copied): here from the
 * clip's first frame, where it began at its hit key. A defender in the middle of its swing or its cast blocks too and
 * goes on with it (combat.cpp blockMeleeAttack asks no idle weapon); the original shows the block on the shield arm
 * over the attack (Priority_Block on the left arm, the weapon's priority above it elsewhere), which one whole-body pose
 * cannot show here, so its swing or cast stays on screen and its blow still lands (counted: blocks_under_attack). */
static unsigned long blocks_under_attack;
static void blocked(slot_t *s) {
    if(s->f.dead || s->state==S_KNOCK)return;
    if(s->state==S_SWING || s->state==S_CAST){blocks_under_attack++;return;}
    set_state(s,S_BLOCK,G_BLOCK);
}
/* AmiWind style: the roll was already resolved at the attacker's hit key; this
 * only presents it (no reroll, no shield wear, no block effects). Only a fighter
 * in its ordinary chase state reacts: never mid-swing, staggered, down, fleeing
 * or dead (those keep their state; the miss is just the swish). */
static void npc_react_miss(slot_t *s,edict_t *p,const aw_swing_t *out) {
    if(!miss_cvar.value || s->passive || s->f.dead || s->f.knocked || s->state!=S_CHASE)return;   /* passive: no block or step */
    if(out->miss_style==2){start_block(s);shield_sound(&s->f);return;}
    /* CREATURE-NIXHOUND-HUMAN-MOVES-67: the side step is for NPCs and two-legged creatures only (rule from OpenMW
     * 0.53 mwmechanics/aicombat.cpp AiCombatStorage::updateCombatMove: "dodge movements (for NPCs and bipedal
     * creatures)"); a four-legged one slid sideways on its run cycle like a person and now only takes the miss */
    if(s->f.creature==1)return;
    s->dodge_dir=(signed char)dodge_side(s,p);s->dodged=0;
    if(s->dodge_dir)set_state(s,S_DODGE,s->dodge_dir>0?G_DODGER:G_DODGEL);
}
/* The player's side (AmiWind style): a slide of the view, or a block kick. */
static void player_react_miss(edict_t *p,const aw_swing_t *out) {
    vec3_t f,r,u;
    if(!miss_cvar.value || you.dead || you.knocked)return;
    if(out->miss_style==2){shield_sound(&you);p->v.punchangle[0]=-4;p->v.punchangle[2]=3;return;}
    if(punch_started>=0 && !punch_struck)return;      /* mid-swing: no slide, the swish only */
    AngleVectors(p->v.v_angle,f,r,u);
    pv.dodge_dir[0]=r[0];pv.dodge_dir[1]=r[1];pv.dodge_until=(float)sv.time+DODGE_SECONDS;
}
/* COMBAT-MISS-SIDESTEP-OFF-LEDGE-75: may the walking player P's dodge step end at END? Only on walkable ground of the
 * world (OpenMW's slope, sMaxSlope 46) within a step down under his box there; a swimming or flying player needs none.
 * The step asked only for a free box before, so a run of misses walked him off a ledge (the dev9 Indoranyon run: six
 * misses, 10 units each to the right, off Qorwynn's ledge into the water 150 units below, where Qorwynn could no
 * longer fight him and fled). */
static int dodge_footing(edict_t *p,vec3_t end) {
    vec3_t down;trace_t tr;
    if(p->v.movetype!=MOVETYPE_WALK || p->v.waterlevel>=2)return 1;
    VectorCopy(end,down);down[2]-=DODGE_DROP;
    tr=SV_Move(end,p->v.mins,p->v.maxs,down,MOVE_NOMONSTERS,p);
    return !tr.startsolid && !tr.allsolid && tr.fraction<1 && tr.plane.normal[2]>AW_OPENMW_WALKABLE_Z;
}
/* One frame of the player's dodge slide: a hull-traced move, right, else left; never off his footing (dodge_footing). */
static void player_dodge_step(edict_t *p,float dt) {
    vec3_t end;trace_t tr;int k;float step=DODGE_UNITS*dt/DODGE_SECONDS;
    if(sv.time>=pv.dodge_until)return;
    for(k=0;k<2;k++){
        end[0]=p->v.origin[0]+pv.dodge_dir[0]*step;end[1]=p->v.origin[1]+pv.dodge_dir[1]*step;end[2]=p->v.origin[2];
        tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
        if(!tr.startsolid && !tr.allsolid && tr.fraction==1 && dodge_footing(p,end)){
            VectorCopy(end,p->v.origin);SV_LinkEdict(p,true);return;
        }
        pv.dodge_dir[0]=-pv.dodge_dir[0];pv.dodge_dir[1]=-pv.dodge_dir[1];
    }
    pv.dodge_until=0;
}
static void ended(int won) {
    totals.ended=sv.time;totals.won=won;
    if(aw_combat_result)aw_combat_result(won);
}
static void elemental_shields(edict_t *ae,const aw_fighter_t *a,edict_t *ve);   /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69 */
/* COMBAT-BLOW-PASSES-NO-DISEASE-69 (aw_mwhost.c sets it; not in aw_combat.h, the CHIM world's key; NULL: none): the
 * VICTIM of a blow by CARRIER that got past the hit chance, blocked or not, may catch the carrier's diseases (OpenMW 0.53
 * mwclass/npc.cpp hit 673 and creature.cpp hit 347: diseaseContact after the block, before the damage; aw_cast.h
 * AW_CastDiseaseThreshold). A shot passes none (combat.cpp projectileHit has no contact). */
void (*aw_combat_disease_contact)(struct edict_s *victim,struct edict_s *carrier);
static unsigned long disease_contacts;
/* STATS-GYM-73: the stats gym's blow observer (aw_gym.c sets it while a ring station runs or its log is on; NULL: none,
 * one pointer test a blow): a melee blow between the player and an actor once its outcome is known and before its skill
 * use, with the attacker's and the victim's sheets after it. Not in aw_combat.h (the CHIM world's key). */
void (*aw_combat_blow_seen)(struct edict_s *attacker,struct edict_s *victim,int attack,const aw_swing_t *out,
                            const aw_fighter_t *a,const aw_fighter_t *v);
/* SERIAL-CONSOLE-PLAIN-TERMINAL-78: the last hit for dbg playstate (aw_playstate.c sets it while its readout is on;
 * NULL: none, one pointer test a hit): a blow or a shot between the player and an actor that landed, with the damage
 * it did (KIND "fatigue": to the fatigue alone; 0 in god mode and against a full resistance), a miss and a block
 * left out. FROM and ON NULL: a new map (AW_CombatServerReset). Not in aw_combat.h (the CHIM world's key). */
void (*aw_combat_hit_seen)(struct edict_s *from,struct edict_s *on,const char *kind,float damage);
static void hit_seen(edict_t *from,edict_t *on,const char *kind,const aw_swing_t *out) {
    if(aw_combat_hit_seen && out->outcome>=AW_HIT_FATIGUE)
        aw_combat_hit_seen(from,on,out->outcome==AW_HIT_FATIGUE?"fatigue":kind,out->no_effect?0:out->damage);
}
/* SUMMONED-CREATURES-62 (COMBAT-SUMMON-ALLY-62): a blow, a shot or a harmful spell that reached its victim (an actor or the
 * player), a hit or a miss, reported for the hit attempt records a summoned creature takes its summoner's foes by
 * (OpenMW 0.53 apps/openmw/mwclass/npc.cpp onHit 699-712; aw_summon.h, aw_mwhost.c summon_hit_attempt; the spells are
 * reported there). AW_FRIENDLY_BLOW: the player's melee blow (MELEE 1) or harmful spell (0) on an actor in no fight that
 * is his own summon, or his own follower or escort (GUARDS-FIGHT-EACH-OTHER-65; a guard pursuing him is none): 1 when it
 * is a friendly hit, which starts no fight and is no assault (combat.cpp friendlyHit 783-804, aw_mwhost.c
 * summon_friendly_blow and follower_friendly_blow; a shot is never one). NULL, as without summons: nothing. Not in
 * aw_combat.h (the CHIM world's key). */
void (*aw_combat_hit_attempt)(struct edict_s *attacker,struct edict_s *victim);
int (*aw_combat_friendly_blow)(struct edict_s *victim,int melee);
static unsigned long friendly_blows;
/* The NPC struck at its hit key: resolve against the player. */
/* ACTOR-LOAD-NOT-COUNTED-66: what one attack costs in fatigue, with the load (aw_combat_rules.c, declared there) */
float AW_CombatAttackFatigue(const aw_combat_settings_t *s,const aw_fighter_t *a,float strength);
static void npc_strike(slot_t *s,edict_t *p) {
    aw_swing_t out;float dz,gap=gap_to(s->e,p,&dz),reach=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE;int mapped;
    float dzr=reach+((AW_AmbientFlags(s->e)&AW_AMBIENT_FLYER)?64:0);   /* a flyer strikes from above the eyes (the engage check's allowance) */
    you.health=p->v.health;
    if(gap>reach || dz>dzr || dz<-dzr || you.dead){
        s->f.fatigue-=AW_CombatAttackFatigue(&aw_combat_settings,&s->f,s->strength);
        totals.npc_swings++;totals.npc_misses++;swing_sounds(NULL,NULL,0,s->were);
        if(readout.value)Con_Printf("Combat: %s swings, out of reach\n",s->f.name);
        return;
    }
    hit_attempt(s->e,p);   /* the action loop (v0.0.74): its blow reached the player, a hit or a miss */
    if(aw_combat_hit_attempt)aw_combat_hit_attempt(s->e,p);   /* SUMMONED-CREATURES-62: its blow reached the player */
    you.staggered=0;
    you.block_off=(unsigned char)(block_cvar.value && !AW_CombatGuarding());
    /* RESIST-NORMAL-WEAPONS-61: the player's own resistance against an NPC's weapon, which only an ordinary weapon meets
     * (ACTOR-WEAPON-ALWAYS-ORDINARY-69: the weapon's own flags and enchantment, blow_normal) */
    blow_normal(s,p,&you.resist_normal);
    hit_effects(s->e,&s->f);hit_effects(p,&you);                     /* HIT-CHANCE-CHECK-62 */
    /* fBlockStillBonus while not moving forward (combat.cpp: movement mPosition[1] <= 0) */
    {aw_fighter_t before=you;
     /* NPC-WEREWOLF-FIGHTS-ARMED-68: a werewolf's blow is its claws' (claws_of: -1 for any other fighter) */
     if(s->were)were_claw_blows++;
     difficulty_on(0,1);   /* COMBAT-DIFFICULTY-NOT-SCALED-69: a hit on the player */
     AW_CombatSwingClaws(&aw_combat_settings,&s->f,&you,s->attack,s->strength,bearing(p,s->e,0),
        svs.clients[0].cmd.forwardmove<=0,claws_of(s),&rng,&out);
     difficulty_off();
     /* GODMODE-COMBAT-DAMAGE-61: dbg god on (Quake's FL_GODMODE): no damage, no knockdown (OpenMW npc.cpp); dbg vanish
      * counts as god (AW_VanishFlags, DBG-VANISH-72) */
     if(AW_VanishFlags(p)&FL_GODMODE){AW_CombatGodVictim(&you,&before,&out);god_blows++;}}
    you.block_off=0;
    if(aw_combat_blow_seen)aw_combat_blow_seen(s->e,p,s->attack,&out,&s->f,&you);   /* STATS-GYM-73 */
    hit_seen(s->e,p,"blow",&out);
    totals.npc_swings++;cost.swings++;
    mapped=swing_sounds(&out,&you,0,s->were);
    if(out.outcome==AW_HIT_BLOCKED){
        totals.npc_misses++;totals.player_blocks++;if(!mapped)shield_sound(&you);p->v.punchangle[0]=-4;p->v.punchangle[2]=3;
        block_shown_until=(float)sv.time+block_seconds*(1-block_hit);
        AW_LevelupUse(AW_SK_BLOCK,0,1);       /* LEVEL-UP-58: Block_Success (OpenMW combat.cpp blockMeleeAttack) */
    }
    else if(out.outcome==AW_HIT_MISS){totals.npc_misses++;if(!mapped)sound(SND_SWISH);player_react_miss(p,&out);}
    else{
        totals.npc_hits++;
        if(out.outcome==AW_HIT_HEALTH && out.damage<=0){if(!mapped)sound(SND_HEALTH);}   /* god mode: the blow lands, nothing more */
        else if(out.outcome==AW_HIT_HEALTH){totals.taken_health+=out.damage;if(!mapped)sound(SND_HEALTH);
            /* LEVEL-UP-58: Armor_HitByOpponent for the piece the blow lands on, Unarmored for an empty slot (OpenMW
             * files/data-mw/scripts/omw/combat/local.lua applyArmor); the slot by the roll the hit sounds used; and
             * the piece wears (ARMOUR-PIECE-NO-WEAR-73) */
            player_armour_struck(&s->f,struck_slot());
            /* the player says a Hit line too (OpenMW npc.cpp onHit: the player is an NPC there; iVoiceHitOdds; his race and
             * sex's lines from the voice table, aw_glut.c player row; COMBAT-VOICES-SILENT-33) */
            if(!you.dead)voice(p,AW_VOICE_HIT);}
        else{totals.taken_fatigue+=out.damage;if(!mapped)sound(SND_PUNCH);}
    }
    if(out.outcome==AW_HIT_HEALTH && out.damage>0)hurt_last(s->f.name,"blow",out.damage);
    print_swing(s->f.name,"you",s->attack,s->f.creature==1,&out);
    /* the hit recovery: a blow that did damage and did not knock the player down (not in god mode: no damage) */
    if(out.outcome!=AW_HIT_BLOCKED && out.outcome!=AW_HIT_MISS && out.damage>0 && !out.knockdown && !you.knocked){
        you_hit_at=(float)sv.time;you_hit_roll=(int)((sound_state>>4)&0xFF);
    }
    if(out.knockdown && you.knocked==1){
        totals.player_down_until=sv.time+knock_seconds;   /* the knockdown clip (base_anim) */
        if(readout.value)Con_Printf("Combat: you are knocked down\n");
    }
    /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69: the player's shields return their element on the NPC (a hit or a block;
     * OpenMW before the blow's damage: an NPC it kills is dead before the player's own death ends the fight) */
    if(out.outcome!=AW_HIT_MISS)elemental_shields(s->e,&s->f,p);
    /* COMBAT-BLOW-PASSES-NO-DISEASE-69: its diseases may pass on to the player (a hit or a block) */
    if(out.outcome!=AW_HIT_MISS && aw_combat_disease_contact){disease_contacts++;aw_combat_disease_contact(p,s->e);}
    you_store(p);
    if(you.dead){
        if(readout.value)Con_Printf("Combat: you have been killed by %s\n",s->f.name);
        voice(p,AW_VOICE_DEATH);    /* Hit, always, when death comes (OpenMW Actors::killDeadActors) */
        sound(SND_FALL);ended(0);
    }
    /* WEAPON-STRIKE-ENCHANT-NOT-CAST-61: the NPC's weapon's Cast When Strikes on the player (a hit or a block) */
    else if(aw_combat_strike_enchant && s->f.weapon && out.outcome!=AW_HIT_MISS)aw_combat_strike_enchant(s->e,p);
    /* MWSCRIPT-INVENTORY-HITONME-62: the weapon's id as the player's last hit object (OpenMW Npc::onHit) */
    if(aw_combat_weapon_hit && s->f.weapon && out.outcome!=AW_HIT_MISS)aw_combat_weapon_hit(s->e,p);
    if(out.weapon_broke && !you.dead)weapon_broke(s);   /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69 */
}
/* ---- fights between two actors (v0.0.63, COMBAT-ACTOR-VS-ACTOR-62; rules from OpenMW 0.51 mechanicsmanagerimp.cpp
 * startCombat, aicombat.cpp, combat.cpp, written independently; the design note of 9 November 2026) ---- */
/* the slot S fights (its target's slot), NULL when the target is the player, dead, gone or not in a fight */
static slot_t *actor_target(slot_t *s) {
    edict_t *t;slot_t *v;
    if(!s->target_num || s->target_num>=sv.num_edicts)return NULL;
    t=EDICT_NUM(s->target_num);
    if(t->free || t==s->e || !(v=slot_of(t)) || v->f.dead || v->state==S_DEAD)return NULL;
    return v;
}
/* the outcome of a blow on the actor slot V (as the player's strike applies it): the block, the miss reaction, the
 * death (the change list, the essential rule), the knockdown or the hit recovery; 1 when V died */
static int victim_outcome(slot_t *v,edict_t *attacker,const aw_swing_t *out) {
    if(out->shield_broke)shield_broke(v);             /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: off its arm */
    if(out->outcome==AW_HIT_BLOCKED)blocked(v);       /* ACTOR-BLOCK-RULES-DIFFER-69 */
    else if(out->outcome==AW_HIT_MISS){if(miss_cvar.value)npc_react_miss(v,attacker,out);}
    if(v->f.dead){
        set_state(v,S_DEAD,G_DEATH);v->e->v.solid=SOLID_NOT;SV_LinkEdict(v->e,false);
        if(v->rolled){v->e->v.angles[2]=90;v->e->v.origin[2]+=2;}
        died_holding(v);    /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: did it die holding its set */
        actor_died(v);
        essential_death(v->e);
        if(readout.value)Con_Printf("Combat: %s is dead\n",v->f.name);
        voice(v->e,AW_VOICE_DEATH);
        return 1;
    }
    if(v->f.knocked && v->state!=S_KNOCK)set_state(v,S_KNOCK,G_KNOCK);
    else if(out->outcome>=AW_HIT_FATIGUE && !out->no_effect && v->state!=S_KNOCK)hit_recovery(v);   /* HIT-CANCELS-OWN-ATTACK-69 */
    if(out->outcome>=AW_HIT_FATIGUE && !out->no_effect)voice(v->e,AW_VOICE_HIT);
    return 0;
}
/* the strike of slot S on the actor slot V: the reach test, the swing between their sheets, its outcome; the swing's
 * sounds only within earshot of the player (the layer's sounds are not placed in the world), no crime */
static unsigned long actor_strikes,actor_hits,actor_deaths;
static void npc_strike_actor(slot_t *s,slot_t *v) {
    aw_swing_t out;float dz,gap=gap_to(s->e,v->e,&dz),reach=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE;
    edict_t *p=player();
    if(v->f.dead)return;
    if(gap>reach || dz>reach || dz<-reach){
        s->f.fatigue-=AW_CombatAttackFatigue(&aw_combat_settings,&s->f,s->strength);
        return;
    }
    hit_attempt(s->e,v->e);   /* the action loop (v0.0.74): its blow reached the actor it fights */
    if(aw_combat_hit_attempt)aw_combat_hit_attempt(s->e,v->e);   /* SUMMONED-CREATURES-62: its blow reached V */
    blow_normal(s,v->e,&v->f.resist_normal);   /* ACTOR-WEAPON-ALWAYS-ORDINARY-69 */
    hit_effects(s->e,&s->f);hit_effects(v->e,&v->f);
    if(s->were)were_claw_blows++;
    AW_CombatSwingClaws(&aw_combat_settings,&s->f,&v->f,s->attack,s->strength,bearing(v->e,s->e,90),!v->f.moving,
                        claws_of(s),&rng,&out);
    v->f.aware=1;actor_strikes++;
    if(p && original_distance(s->e,p)<1024)swing_sounds(&out,&v->f,0,s->were);
    if(out.outcome!=AW_HIT_MISS && out.outcome!=AW_HIT_BLOCKED)actor_hits++;
    if(readout.value || aw_combat_table)print_swing(s->f.name,v->f.name,s->attack,s->f.creature==1,&out);
    /* the victim fights back (OpenMW onHit: the attacked actor takes the attacker as its target) unless it fights
     * the player */
    if(!v->f.dead && v->target_num && v->target_num!=(short)NUM_FOR_EDICT(s->e) && !actor_target(v))
        v->target_num=(short)NUM_FOR_EDICT(s->e);
    if(victim_outcome(v,s->e,&out))actor_deaths++;
    if(aw_combat_strike_enchant && s->f.weapon && out.outcome!=AW_HIT_MISS)aw_combat_strike_enchant(s->e,v->e);
    if(aw_combat_weapon_hit && s->f.weapon && out.outcome!=AW_HIT_MISS)aw_combat_weapon_hit(s->e,v->e);
    if(out.outcome!=AW_HIT_MISS)elemental_shields(s->e,&s->f,v->e);   /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69 */
    /* COMBAT-BLOW-PASSES-NO-DISEASE-69: and its diseases on the actor it strikes (a blow that kills it too: in the
     * original the contact comes before the damage) */
    if(out.outcome!=AW_HIT_MISS && aw_combat_disease_contact){disease_contacts++;aw_combat_disease_contact(v->e,s->e);}
    if(out.weapon_broke && !s->f.dead)weapon_broke(s);   /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69 */
}
/* aw_combat.h: E (sheet A) and V (sheet B) fight each other; an actor already fighting the player keeps the player
 * (only the other one takes it as its target). 1 when at least E fights V. */
int AW_CombatEngageAgainst(edict_t *e,const aw_fighter_t *a,edict_t *v,const aw_fighter_t *b) {
    slot_t *se,*sv_;int was_e,was_v;char cause[128];
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the caller's cause for both engages, each with the other as its target */
    strcpy(cause,engage_cause);engage_cause[0]=engage_target[0]=0;
    if(!e || !v || e==v || e->free || v->free)return 0;
    was_e=slot_of(e)!=NULL;was_v=slot_of(v)!=NULL;
    AW_CombatEngageCause(cause);engage_target_set(b?b->name:slot_of(v)?slot_of(v)->f.name:"an actor");
    if(!was_e && !AW_CombatEngage(e,a,NULL))return 0;
    AW_CombatEngageCause(cause);engage_target_set(a?a->name:"an actor");
    if(!was_v && b && !AW_CombatEngage(v,b,NULL)){if(!was_e)AW_CombatActorEnd(e);return 0;}
    engage_cause[0]=engage_target[0]=0;
    se=slot_of(e);sv_=slot_of(v);
    if(!se || !sv_)return 0;
    if(!was_e || se->target_num)se->target_num=(short)NUM_FOR_EDICT(v);
    if(!was_v)sv_->target_num=(short)NUM_FOR_EDICT(e);
    /* an actor that cannot fight takes no target: it only takes the other's blows (passive) */
    if(se->passive)se->target_num=0;
    if(sv_->passive)sv_->target_num=0;
    return 1;
}
/* aw_combat.h: the actor E fights (NULL: the player or no fight; *player 1 when it fights the player) */
/* The frames a fighter's group NAME plays (fighters.txt names: idle run attack hit knock death block dodgel dodger
 * cast): 1 with *base and *count, 0 when E fights in no slot or NAME is none (DAGOTH-UR-NO-ANIMATIONS-65). */
int AW_CombatGroupFrames(edict_t *e,const char *name,int *base,int *count) {
    static const char *names[G_COUNT]={"idle","run","attack","hit","knock","death","block","dodgel","dodger","cast"};
    slot_t *s=e?slot_of(e):NULL;int g;
    if(!s || !name)return 0;
    for(g=0;g<G_COUNT;g++)if(!strcmp(names[g],name)){*base=s->base[g];*count=s->count[g];return 1;}
    return 0;
}
edict_t *AW_CombatTargetOf(edict_t *e,int *fights_player) {
    slot_t *s=e?slot_of(e):NULL,*v;
    if(fights_player)*fights_player=s && !s->f.dead && !s->target_num && !s->passive;   /* passive: it fights no one */
    if(!s || !s->target_num)return NULL;
    v=actor_target(s);
    return v?v->e:NULL;
}
/* Damage from the world, not from a fighter (lava, aw_lava.c, docs/LAVA.md): the
 * player's live health as combat keeps it; a death ends like a death in combat.
 * GODMODE-LAVA-DEATH-62: every world damage (the lava volume, a lava script's HurtStandingActor, a fall, drowning,
 * dbg camera die) comes through here, so god mode (Quake's FL_GODMODE) is checked here once: no health is lost
 * (OpenMW 0.51: god mode keeps the player's health in every damage path). The held-back damage is counted. */
static unsigned long world_god_held;static float world_god_damage;
unsigned long AW_CombatWorldGodHeld(float *damage) {if(damage)*damage=world_god_damage;return world_god_held;}
int AW_CombatHurtPlayer(float damage,const char *cause) {
    edict_t *p=player();float h;
    if(!p || !(damage>0) || p->v.health<=0)return 0;
    /* DBG-VANISH-72: the vanished player takes no world damage either, as in god mode */
    if(AW_Vanished(p) && AW_CombatGodWorldDamage(1,damage,&world_god_damage)){world_god_held++;return 0;}
    if(AW_CombatGodWorldDamage((int)p->v.flags&FL_GODMODE,damage,&world_god_damage)){world_god_held++;return 0;}
    hurt_last(NULL,cause?cause:"the world",damage);   /* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 */
    h=p->v.health-damage;if(h<0)h=0;
    p->v.health=h;
    if(you_valid)you.health=h;
    if(aw_character.valid)aw_character.current[0]=h;
    if(h>0)return 0;
    if(you_valid)you.dead=1;
    if(readout.value)Con_Printf("Combat: you have been killed by %s\n",cause?cause:"the world");
    sound(SND_FALL);ended(0);
    return 1;
}
/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 (aw_animkit.c shot_release sets it; NULL in fixtures; declared here, not in
 * aw_combat.h, which the CHIM world stage keys): the share of the player's first-person swing with ranged WEAPON (10
 * bow, 11 crossbow, 12 thrown) at which his shot leaves, by the weapon group's own "shoot release" key (the pose of the
 * hands nearest it); -1 unknown. The shot left at the punch's hit moment (aw_combat_punch_hit, 0.71 of the swing),
 * which the bow's release is near (0.7) but not the crossbow's (0.2) or a throw's (0.3). */
float (*aw_combat_shot_release)(int weapon);
static float swing_hit=-1;    /* the share of the swing at which this swing strikes or shoots (set at its start) */
static unsigned long shots_at_release,shots_at_hit;   /* dbg combat */
/* The player's swing strength: the share of the wind-up (start to the hit key, a shot's release)
 * during which the attack button stayed down. The original draws back while the
 * button is held and strikes on release; our QuakeC punch plays at once, so the
 * hold until the hit key stands in for the draw-back. */
static float player_strength(void) {
    float wind=AW_HandDuration(AW_HAND_PUNCH,.9f)*(swing_hit>0?swing_hit:punch_hit.value),held=pv.held_until-pv.swing_start;
    if(!(wind>0))return 1;
    held/=wind;return held<0?0:held>1?1:held;
}
/* The player down (knockdown or knockout): controls locked, the view near the
 * floor, rising over the last 40 % of a knockdown or 0.8 s after a knockout. */
/* A paused combat simulation cannot recover knockdown; it must not lock input. */
static int player_locked(void) {return combat_on.value && you_valid && !you.dead && you.knocked;}
/* MAGIC-PARALYZE-DOES-NOT-HOLD-72: 1 while a Paralyze effect holds the player: its magnitude above 0 on him (his active
 * effects and the always-active spells of his list, the disease Witchwither's included), alive and not in god mode
 * (OpenMW 0.53 creaturestats.cpp isParalyzed: never the player in god mode; dbg vanish counts as god, DBG-VANISH-72).
 * While it holds, the input lock below takes his movement, jump, attack, cast and impulses as a knockdown does (actors.cpp
 * 1719 skipAnim: no movement and no weapon or spell state change), the use key refuses (player.cpp 195; cl_input.c) and
 * the movement rules read it (aw_move.c: no speed, no jump, no flight). The view still turns (not yet held). Declared
 * here and by its callers, not in aw_combat.h (the CHIM world stage keys it). */
int AW_CombatPlayerParalyzed(void);
int AW_CombatPlayerParalyzed(void) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    if(!p || p->free || p->v.health<=0 || !aw_combat_effect_magnitude || (AW_VanishFlags(p)&FL_GODMODE))return 0;
    return aw_combat_effect_magnitude(p,AW_EFFECT_PARALYZE)>0;
}
static int input_locked(void) {return player_locked() || AW_CombatPlayerParalyzed();}
/* The movement rules' view of the player (aw_move.c, docs/PLAYER_MOVEMENT.md): knocked down or
 * out, and the player's one fatigue value (the fight sheet while it is live, else the character
 * sheet). The loss follows OpenMW DynamicStat::setCurrent: never below 0 unless already there. */
int AW_CombatPlayerKnocked(void) {return player_locked();}
float AW_CombatPlayerFatigue(float *maximum) {
    if(you_valid){if(maximum)*maximum=you.fatigue_max;return you.fatigue;}
    if(maximum)*maximum=aw_character.valid?aw_character.maximum[2]:0;
    return aw_character.valid?aw_character.current[2]:0;
}
void AW_CombatPlayerFatigueLoss(float loss) {
    if(loss<=0)return;
    if(you_valid){
        you.fatigue=AW_MoveFatigueAfter(you.fatigue,loss);
        if(aw_character.valid)aw_character.current[2]=you.fatigue;
    }else if(aw_character.valid)aw_character.current[2]=AW_MoveFatigueAfter(aw_character.current[2],loss);
}
/* DBG-SUPERSPEED-62 (aw_combat.h) */
void AW_CombatPlayerFatigueFill(void) {
    if(you_valid && you.fatigue<you.fatigue_max)you.fatigue=you.fatigue_max;
    if(aw_character.valid)aw_character.current[2]=you_valid?you.fatigue:aw_character.maximum[2];
}
static void player_down_view(edict_t *p) {
    float low,base,t,f=1;
    if(!pv.view_saved){
        if(!you.knocked)return;
        pv.view_base=p->v.view_ofs[2];pv.view_saved=1;pv.down_since=(float)sv.time;pv.rise_start=0;
    }
    base=pv.view_base;low=p->v.mins[2]+4;
    if(you.knocked==1){
        float total=(float)(totals.player_down_until-pv.down_since);
        t=(float)(sv.time-pv.down_since);
        if(total>0 && t>total*.6f)f=1-(t-total*.6f)/(total*.4f);
    }else if(you.knocked==0){
        if(!pv.rise_start)pv.rise_start=(float)sv.time;
        f=1-(float)(sv.time-pv.rise_start)/.8f;
    }
    if(f<0)f=0;
    t=(float)(sv.time-pv.down_since);
    if(you.knocked && t<.3f)f*=t/.3f;                     /* the fall: 0.3 s */
    p->v.view_ofs[2]=base+(low-base)*f;
    if(!you.knocked && f<=0){p->v.view_ofs[2]=base;pv.view_saved=0;}
}
/* FIRST-PERSON-WEAPONS-56: 1 while the player's right hand holds a bow, a crossbow or a thrown weapon (aw_inventory.c sets
 * it; NULL in fixtures): such a swing is the shot (player_shoot, PLAYER-RANGED-SHOT-MISSING-70), never a melee blow
 * with it. */
int (*aw_combat_player_ranged)(void);
/* INVENTORY-EQUIP-KINDS-NOT-YET-67 (aw_inventory.c AW_InventoryRoundsBind sets them; NULL in fixtures; declared here,
 * not in aw_combat.h, which the CHIM world stage keys): the player's round for the right-hand weapon (a bow: the arrow
 * of the ammunition slot; a crossbow: its bolt; a thrown weapon: its own stack): 1 when there is one, with its chop
 * (min, max), enchanted 1/0 and the rounds of its stack; and one round spent off that stack (the slot empty with the
 * last one, as OpenMW 0.53 mwrender/weaponanimation.cpp releaseArrow 143 and 170): 1 when done */
int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
int (*aw_combat_player_spend_round)(void);
/* PLAYER-SHOT-ROUND-NOT-KEPT-70 (declared here, not in aw_combat.h; NULL in fixtures): the id of that round, into ID
 * (CAPACITY bytes), 1 when there is one (aw_inventory.c AW_InventoryRoundsBind sets it with the two above); and one
 * round of id ID kept by the actor E the player's shot struck, 1 when kept (aw_mwhost.c sets it: onto E's live record,
 * the round's actor table row by the build's id index, else beside its rows, as Companion Share keeps a thing its
 * record has no row for) */
int (*aw_combat_player_round_id)(char *id,int capacity);
int (*aw_combat_keep_round)(struct edict_s *e,const char *id);
/* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74 (aw_inventory.c AW_InventoryRoundsBind sets it with the three above; NULL in
 * fixtures: ordinary; declared here, not in aw_combat.h): 1 when the player's round counts as an ordinary weapon (not
 * silver, not magical, not enchanted; a thrown weapon is its own round), 1 with no round */
int (*aw_combat_player_round_normal)(void);
/* LOCKPICK-OPEN-67 (aw_security.c sets it; NULL in fixtures; declared there, not in aw_combat.h, which the CHIM world
 * stage keys): 1 while the right hand holds a lockpick or probe, whose strike key it takes for the lock of the focus
 * (OpenMW 0.53 character.cpp 1730-1747: the PickProbe weapon type's attack is Security::pickLock / probeTrap on the
 * focus object, never a blow) */
int (*aw_combat_player_tool)(void);
/* RESIST-NORMAL-WEAPONS-61 (aw_combat.h): the effect list's magnitudes (v061-magic fills it), the player's weapon test
 * (aw_inventory.c), and a test override:
 * dbg combat resistnormal N gives every target N % until "off" (not saved), so the rule can be seen before a
 * creature's abilities reach the effect list. */
float (*aw_combat_effect_magnitude)(struct edict_s *actor,int effect);
/* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (aw_mwhost.c sets it; not in aw_combat.h, the CHIM world's key; NULL: none): the
 * Fight and Flee effects on actor E now (aw_combat.h AW_CombatAiEffects): its Fight and Flee changes in MOD, the flags
 * AW_AI_FX_*; one scan of the effect pool for an actor that carries none */
int (*aw_combat_ai_effects)(struct edict_s *e,int mod[2]);
static unsigned long calm_aggro,ai_flee_reads;   /* aggro refused under a Calm; flee decisions with a changed Flee */
int (*aw_combat_player_weapon_normal)(void);
void (*aw_combat_strike_enchant)(struct edict_s *attacker,struct edict_s *victim);
void (*aw_combat_weapon_hit)(struct edict_s *attacker,struct edict_s *victim);
/* MWSCRIPT-INVENTORY-HITONME-62 (aw_combat.h): the last weapon per victim, a victim's own row or the oldest */
static struct {unsigned long victim,weapon;} last_hit[AW_COMBAT_LAST_HITS];static int last_hit_next;
void AW_CombatLastHitSet(unsigned long victim,unsigned long weapon){
    int k;
    if(!victim)return;
    for(k=0;k<AW_COMBAT_LAST_HITS && last_hit[k].victim!=victim;k++);
    if(k==AW_COMBAT_LAST_HITS){k=last_hit_next;last_hit_next=(last_hit_next+1)%AW_COMBAT_LAST_HITS;}
    last_hit[k].victim=victim;last_hit[k].weapon=weapon;
}
int AW_CombatLastHitTake(unsigned long victim,unsigned long weapon){
    int k;
    if(!victim)return 0;
    for(k=0;k<AW_COMBAT_LAST_HITS;k++)
        if(last_hit[k].victim==victim){
            if(last_hit[k].weapon!=weapon)return 0;
            last_hit[k].victim=last_hit[k].weapon=0;return 1;
        }
    return 0;
}
void AW_CombatLastHitReset(void){memset(last_hit,0,sizeof(last_hit));last_hit_next=0;}
int AW_CombatLastHitCount(void){int k,n=0;for(k=0;k<AW_COMBAT_LAST_HITS;k++)n+=last_hit[k].victim!=0;return n;}
void (*aw_combat_assault)(struct edict_s *victim);
void (*aw_combat_attacked)(struct edict_s *victim);
/* MWSCRIPT-ONPCHITME-NEVER-SET-68 (NULL: none; aw_mwhost.c binds it and declares it there, not aw_combat.h, which the
 * CHIM world stage keys): the player's blow or harmful spell reached for VICTIM */
void (*aw_combat_pc_hit)(struct edict_s *victim);
void (*aw_combat_player_kill)(struct edict_s *victim);
void (*aw_combat_killed)(struct edict_s *victim);
static float resist_test=-1;
const char *AW_CombatResistText(void){return resist_text;}
/* Resist less Weakness to Normal Weapons in percent, clamped to the sheet's short; TEST: the target of the player's
 * swing (the dbg override applies to those only) */
static short normal_resistance(edict_t *t,int test){
    float r=0,w=0;
    if(test && resist_test>=0)return (short)resist_test;
    if(!aw_combat_effect_magnitude)return 0;
    r=aw_combat_effect_magnitude(t,AW_EFFECT_RESIST_NORMAL_WEAPONS)-aw_combat_effect_magnitude(t,AW_EFFECT_WEAKNESS_NORMAL_WEAPONS);
    if(!(r==r))return 0;
    w=r<-10000?-10000:r>10000?10000:r;
    return (short)(w+(w<0?-.5f:.5f));
}
/* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the silver and magical flags of the weapon of AITM row ITEM as the item catalogue
 * holds them (AW_WEAPON_MAGICAL, AW_WEAPON_SILVER; aw_mwhost.c weapon_flags_of reads it, memory first, aw_inventory.c
 * AW_InventoryRead); -1 when the catalogue has no such weapon. The actor table's item rows carry no such flags
 * (tools/mwscript/actors.py AITM: a weapon's flags hold its two-handed bit alone), so a person's or a creature's weapon
 * or round counted as an ordinary weapon whatever it was. NULL (the tools' fixtures): the row's enchantment alone
 * decides. Declared here and where it is set, not in aw_combat.h (the CHIM world's key). */
int (*aw_combat_weapon_flags)(int item);
#define NORMAL_MEMO 32
static struct {unsigned short row;unsigned char normal;} normal_memo[NORMAL_MEMO];   /* ROW + 1 (0: an empty entry) */
static int normal_memo_next;
static unsigned long normal_reads,normal_special;   /* dbg combat: weapon rows looked up, and of those not ordinary */
/* 1 when the weapon of AITM row ROW counts as an ordinary weapon (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp
 * isNormalWeapon 180-191: not silver, not magical, not enchanted, by the default setting that enchanted weapons are
 * magical; read, not copied); no row (-1) or a row that is no weapon counts as ordinary, as before. Each row is looked
 * up once and kept (the actor table's rows do not change in a run); asked only for a blow, a shot or a weighing against
 * a target with a resistance or a weakness to ordinary weapons. */
static int item_normal(int row) {
    aw_item_t it;int k,flags,normal;
    if(row<0 || row>=0xFFFF)return 1;
    for(k=0;k<NORMAL_MEMO;k++)if(normal_memo[k].row==(unsigned short)(row+1))return normal_memo[k].normal;
    if(!AW_ActorItem(row,&it) || it.kind!=AWK_WEAPON)return 1;
    flags=aw_combat_weapon_flags?aw_combat_weapon_flags(row):-1;
    normal=AW_CombatIsNormalWeapon(flags>0?flags:0,it.enchant!=AW_ACTOR_NONE);
    normal_reads++;normal_special+=!normal;
    k=normal_memo_next;normal_memo_next=(normal_memo_next+1)%NORMAL_MEMO;
    normal_memo[k].row=(unsigned short)(row+1);normal_memo[k].normal=(unsigned char)normal;
    return normal;
}
static void normal_memo_clear(void) {memset(normal_memo,0,sizeof(normal_memo));normal_memo_next=0;}
static int sheet_weapon(const slot_t *s,const aw_actor_t *live);   /* below, with the weighing */
/* the AITM row of the weapon in S's hand now: the one it took up, else its sheet's (-1 none, or not known); the
 * weighing's rule (weapons_weigh) */
static int held_weapon(slot_t *s) {
    if(s->wield_item>=0)return s->wield_item;
    if(s->wield)return -1;
    return sheet_weapon(s,AW_MwscriptActorOf(s->e,NULL));
}
/* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the blow of slot S on edict VE: whether its weapon counts as ordinary, and VE's
 * resistance to it into *RESIST (OpenMW 0.53 mwclass/npc.cpp hit 603-604 and 622-625, creature.cpp hit 329-331:
 * resistNormalWeapon of the weapon in the hand, combat.cpp 193-207: nothing for a weapon that is not ordinary). Before,
 * every weapon in an actor's hand counted as ordinary, so a silver, magical or enchanted one did nothing to a target
 * that resists ordinary weapons fully. */
static void blow_normal(slot_t *s,edict_t *ve,short *resist) {
    short r=s->f.weapon?normal_resistance(ve,0):0;
    s->f.weapon_normal=(unsigned char)(s->f.weapon!=0 && (!r || item_normal(held_weapon(s))));
    *resist=s->f.weapon_normal?r:0;
}
/* HIT-CHANCE-CHECK-62: the effects the hit chance counts, on fighter F of actor E, before a swing (OpenMW 0.51 combat.cpp
 * getHitChance, creaturestats.cpp getEvasion): about ten effect sums a swing, never per frame */
static short effect_rounded(edict_t *e,int effect){
    float m=aw_combat_effect_magnitude(e,effect);
    if(!(m==m))return 0;
    if(m>10000)m=10000;
    if(m<-10000)m=-10000;
    return (short)(m+(m<0?-.5f:.5f));
}
static void hit_effects(edict_t *e,aw_fighter_t *f){
    short sanctuary;
    f->attack_mod=0;f->sanctuary=f->unseen=0;f->paralyzed=0;f->armor_magic=0;
    if(!e || !aw_combat_effect_magnitude)return;
    /* ACTOR-MECHANICS-USE-STATS-66 row 4; never the player in god mode (OpenMW 0.53 creaturestats.cpp isParalyzed, as
     * AW_CombatPlayerParalyzed; dbg vanish counts as god): he keeps his evasion and his block (COMBAT-PARALYSED-PUNCH-66) */
    f->paralyzed=aw_combat_effect_magnitude(e,AW_EFFECT_PARALYZE)>0 && !(AW_VanishFlags(e)&FL_GODMODE);
    /* COMBAT-SHIELD-EFFECT-NO-ARMOR-61: a Shield adds its magnitude to the armour a blow on it is lowered by (combat/
     * common.lua getArmorRating), the player's and every other defender's alike, read at the blow */
    {short shield=effect_rounded(e,AW_EFFECT_SHIELD);f->armor_magic=(short)(shield>0?shield:0);}
    f->attack_mod=(short)(effect_rounded(e,AW_EFFECT_FORTIFY_ATTACK)-effect_rounded(e,AW_EFFECT_BLIND));
    sanctuary=effect_rounded(e,AW_EFFECT_SANCTUARY);
    f->sanctuary=(unsigned char)(sanctuary<0?0:sanctuary>100?100:sanctuary);   /* getEvasion: at most 100 */
    f->unseen=AW_CombatUnseen(&aw_combat_settings,aw_combat_effect_magnitude(e,AW_EFFECT_CHAMELEON),
                              aw_combat_effect_magnitude(e,AW_EFFECT_INVISIBILITY));
}
/* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69: a blow or a shot of the attacker AE (sheet A) landed (a hit or a block) on VE: each
 * Fire, Lightning and Frost Shield VE bears hurts the attacker (OpenMW 0.53 combat.cpp applyElementalShields 352-413,
 * called by npc.cpp and creature.cpp hit and by projectileHit; read, not copied; the loss by aw_combat_rules.c
 * AW_CombatElementalShield): its save rolled (dice off: 99, the full loss, as every swing in reach hits then), its
 * resistance to that element (AW_CastResistEffects: its resist and its own shield of the element less its weakness), the
 * difficulty between the two (scaleDamage with the two swapped: the bearer counts as the attacker). The player as the
 * attacker takes it as world damage (AW_CombatHurtPlayer: none in god mode, as applyElementalShields returns there); an
 * actor with a fight slot loses it from its fight sheet and dies under 1 health (AW_CombatSpellHit, not as the player's
 * attack). The Health Damage sound within earshot. The masters' fElementalShieldMult, 0.1 (Morrowind.esm; the
 * expansions do not change it). */
#define ELEMENTAL_SHIELD_MULT 0.1f
float AW_CombatElementalShield(const aw_fighter_t *a,float magnitude,float resistance,float mult,int roll);   /* the rules' */
static unsigned long shield_returns,shield_return_deaths;static float shield_returned;   /* dbg combat */
static void elemental_shields(edict_t *ae,const aw_fighter_t *a,edict_t *ve) {
    static const int shields[3]={4,5,6},elements[3]={14,15,16};   /* Fire, Lightning, Frost; Fire, Shock, Frost Damage */
    edict_t *p=player();int i,attacker_player=ae==p;slot_t *s;
    if(!ae || !ve || ae==ve || !aw_combat_effect_magnitude)return;
    if(attacker_player && (AW_VanishFlags(ae)&FL_GODMODE))return;
    for(i=0;i<3;i++){
        float m=aw_combat_effect_magnitude(ve,shields[i]),res=0,loss;int r,w,sh;
        if(!(m!=0) || !(m==m))continue;
        if(AW_CastResistEffects(elements[i],&r,&w,&sh)){
            res=aw_combat_effect_magnitude(ae,r);
            if(sh>=0)res+=aw_combat_effect_magnitude(ae,sh);
            if(w>=0)res-=aw_combat_effect_magnitude(ae,w);
            if(!(res==res))res=0;
        }
        loss=AW_CombatElementalShield(a,m,res,ELEMENTAL_SHIELD_MULT,aw_combat_dice?AW_CombatRoll100(&rng):99);
        if((int)difficulty_cvar.value)loss*=AW_CombatDifficultyFactor((int)difficulty_cvar.value,DIFFICULTY_MULT,ve==p,attacker_player);
        if(!(loss!=0) || !(loss==loss))continue;
        shield_returns++;shield_returned+=loss;
        if(attacker_player){
            if(AW_CombatHurtPlayer(loss,"an elemental shield"))shield_return_deaths++;
            if(you_valid && !you.dead)sound(SND_HEALTH);
        }else if((s=slot_of(ae))!=NULL && !s->f.dead){
            if(p && original_distance(ae,p)<1024)sound(SND_HEALTH);
            AW_CombatSpellHit(ae,s->f.health-loss,0);
            if(s->f.dead){shield_return_deaths++;break;}
        }
        if(readout.value)Con_Printf("Combat: %s's %s shield returns %.1f\n",ve==p?"your":"the target",
                                    i==0?"fire":i==1?"lightning":"frost",(double)loss);
    }
}
/* ENEMY-HEALTH-BAR-62 / HIT-CHANCE-CHECK-62: the player's hit contact when the crosshair's ray met nobody (OpenMW 0.51
 * combat.cpp getHitContact: the player strikes the nearest actor in the cone in front, not only the one under the
 * crosshair). The fighters (the slots) are asked: a resident not fighting is still struck by aiming at it. A
 * flyer's feet may be higher by the same allowance its own strike has. Line of sight as World::getLOS.
 * HEART-TAKES-NO-BLOW-75: and every actor that cannot fight and moves by no means (passive_still: the Heart of Lorkhan).
 * Such an actor never starts a fight on sight (AW_CombatAggro, HEART-SWINGS-AFTER-DAGOTH-DEAD-72), so it is in no slot
 * before its first blow, and only the aim found it; but the crosshair's column and ray take no one while the player
 * does not walk (aw_scene.c AW_NPCMeleeTarget and AW_NPCTargetReach: noclip, the fly mode), and with the ground in
 * front of the Heart gone (HEART-CHAMBER-FLOOR-FALL-THROUGH-75) no walking player stood in its reach: the blows found
 * Dagoth Ur (a fighter) and never the Heart. The original asks every actor in range (getHitContact:
 * getActorsInRange); a resident that can fight or walk is still left to the aim, as before. */
static int passive_still(edict_t *p,edict_t *e){
    eval_t *v;aw_fighter_t sheet;
    if(e==p || e->free || !e->v.netname || e->v.modelindex<=0 || !e->v.classname ||
       strcmp(pr_strings+e->v.classname,"aw_npc") || slot_of(e) || !AW_ActorStationary(e))return 0;
    v=GetEdictFieldValue(e,"aw_source_id");
    if(!v || !v->string || !*(pr_strings+v->string) || !AW_CombatActorLoad(pr_strings+v->string,&sheet))return 0;
    /* its record dead (a body whose slot was let go): no blow takes it, as AW_CombatEngage starts no fight on it */
    if(aw_combat_sheet_load && aw_combat_sheet_load(e,&sheet)<0)return 0;
    return !sheet.dead && AW_CombatCannotFight(&sheet,1);
}
static edict_t *contact_target(edict_t *p,float reach){
    int i,n;edict_t *e,*best=NULL;float best_gap=0,gap,dz,eye,to[3],forward[3],right[3],up[3];vec3_t from,at;trace_t tr;
    AngleVectors(p->v.v_angle,forward,right,up);
    eye=p->v.view_ofs[2]>1?p->v.view_ofs[2]-p->v.mins[2]:22-p->v.mins[2];   /* eye over the feet; 22: Quake's eye */
    /* the fighters, then the edicts in no slot (HEART-TAKES-NO-BLOW-75: an actor that cannot fight and stands still is
     * taken; its record is read only once it is in the cone and nearer than the best so far) */
    n=FIGHTS+(sv.num_edicts>1?sv.num_edicts-1:0);
    for(i=0;i<n;i++){
        if(i<FIGHTS){
            e=slots[i].e;
            if(!e || e->free || slots[i].f.dead || slots[i].state==S_DEAD)continue;
        }else{
            e=EDICT_NUM(i-FIGHTS+1);
            if(e==p || e->free || !e->v.classname || strcmp(pr_strings+e->v.classname,"aw_npc") || slot_of(e))continue;
        }
        gap=gap_to(p,e,&dz);
        to[0]=e->v.origin[0]-p->v.origin[0];to[1]=e->v.origin[1]-p->v.origin[1];
        to[2]=(e->v.origin[2]+e->v.mins[2])-(p->v.origin[2]+p->v.mins[2]);
        /* the head line: twice the creature's own box's half height, as getHitContact reads it (aw_actor_clip.c;
         * CREATURE-RACER-BODY-ABOVE-POSITION-69), else its box's height */
        if(!AW_CombatContact(&aw_combat_settings,to,eye,AW_CreatureContactHeight(e),gap,dz,reach,
                             (AW_AmbientFlags(e)&AW_AMBIENT_FLYER)?64:0,forward))continue;
        if(best && gap>=best_gap)continue;
        if(i>=FIGHTS && !passive_still(p,e))continue;
        VectorAdd(p->v.origin,p->v.view_ofs,from);
        VectorCopy(e->v.origin,at);at[2]+=(e->v.mins[2]+e->v.maxs[2])*.5f;
        tr=SV_Move(from,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
        if(tr.fraction<1 || tr.startsolid || tr.allsolid)continue;
        best=e;best_gap=gap;
    }
    if(best)totals.player_contacts++;
    return best;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: half the depth of E's bounds as the original measures a reach to it
 * (getHalfExtents().y): a creature's own box (its model's Bounding Box node), else its collision box */
static float half_depth(edict_t *e){
    float mins[3],maxs[3];
    if(AW_CreatureOwnBox(e,mins,maxs))return (maxs[1]-mins[1])*.5f;
    return e->v.maxs[1]>0?e->v.maxs[1]:7.12f;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the Morrowind cone (aw_combat_melee 1): the original's hit contact for the player
 * (OpenMW 0.53 mwmechanics/combat.cpp getHitContact 679-757 with isInMeleeReach and getDistanceToBounds 649-677, read,
 * not copied): every live actor here, not only the fighters; the nearest by the distance between their bounds (the
 * positions' distance less half the depth of each) under the weapon's reach, with the height difference of the feet
 * under it too; in front, within asin(fCombatAngleXY / 90) of the view's heading; its body (feet to twice its own box's
 * half height) within fCombatAngleZ / 90 of the view's sine up or down from the original's eye level, 0.85 of the
 * player's height, not checked while swimming (canActorMoveByZAxis); in sight from the eye (getLOS). A flyer's feet may
 * be higher by the allowance of its own strike, as in contact_target. *GAP_OUT: its distance between the bounds. */
static edict_t *cone_target(edict_t *p,float reach,float *gap_out){
    int i;edict_t *e,*best=NULL;slot_t *s;float best_gap=0,gap,eye,feet[3],to[3],forward[3],right[3],up[3];
    vec3_t from,at;trace_t tr;aw_combat_settings_t free_z;const aw_combat_settings_t *rules_z=&aw_combat_settings;
    AngleVectors(p->v.v_angle,forward,right,up);
    if(p->v.waterlevel>=2){free_z=aw_combat_settings;free_z.fCombatAngleZ=1000;rules_z=&free_z;}  /* any sine passes */
    eye=.85f*(p->v.maxs[2]-p->v.mins[2]);
    feet[0]=p->v.origin[0];feet[1]=p->v.origin[1];feet[2]=p->v.origin[2]+p->v.mins[2];
    VectorAdd(p->v.origin,p->v.view_ofs,from);
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e==p || e->free || !e->v.netname || e->v.modelindex<=0 || !e->v.classname ||
           strcmp(pr_strings+e->v.classname,"aw_npc"))continue;            /* a body placed dead is an aw_corpse */
        if((s=slot_of(e))!=NULL && (s->f.dead || s->state==S_DEAD))continue;
        to[0]=e->v.origin[0]-feet[0];to[1]=e->v.origin[1]-feet[1];to[2]=e->v.origin[2]+e->v.mins[2]-feet[2];
        if(fabs(to[0])>reach+256 || fabs(to[1])>reach+256)continue;     /* far off: no square root */
        gap=(float)sqrt(to[0]*to[0]+to[1]*to[1]+to[2]*to[2])-half_depth(p)-half_depth(e);
        if(best && gap>=best_gap)continue;
        if(!AW_CombatContact(rules_z,to,eye,AW_CreatureContactHeight(e),gap,to[2],reach,
                             (AW_AmbientFlags(e)&AW_AMBIENT_FLYER)?64:0,forward))continue;
        VectorCopy(e->v.origin,at);at[2]+=(e->v.mins[2]+e->v.maxs[2])*.5f;
        tr=SV_Move(from,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
        if(tr.fraction<1 || tr.startsolid || tr.allsolid)continue;
        best=e;best_gap=gap;
    }
    if(gap_out)*gap_out=best_gap;
    return best;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: a body the exact mode's column passes by (a body placed dead, a fighter that died):
 * the original's hit contact skips the dead (OpenMW getHitContact), so a body never stands in a blow's way */
static int melee_body(edict_t *e){
    slot_t *s;
    return placed_dead(e) || ((s=slot_of(e))!=NULL && (s->f.dead || s->state==S_DEAD));
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the actor the player's blow takes by the hit mode (melee_cvar), and in *GAP its
 * distance to the reach: the blow lands when *GAP is not over REACH. In the exact mode the gap is the nearer of the
 * body's near side along the crosshair's column less the player's own half width and the distance between the two
 * collision boxes (gap_to, the measure before: nothing struck before is out of reach now). */
static const char *const blow_ways[6]={"","the Morrowind cone","the crosshair's column","the crosshair's ray",
                                       "the hit cone","larger hitboxes"};
/* the pick alone, no count and no line (WAY: 1 to 5, blow_ways; 0 none): the blow's (melee_target) and the automated
 * fight's question before it swings (AW_CombatBlowTarget), one rule */
static edict_t *blow_target(edict_t *p,float reach,float *gap,int *way){
    edict_t *t;float near,g,dz,half=p->v.maxs[0]>8?p->v.maxs[0]:7.32f,   /* the player's half width, as gap_to's */
          drop=AW_MoveSneaking()?SNEAK_EYE_DROP*(p->v.view_ofs[2]-p->v.mins[2]):0;
    *gap=0;*way=0;
    if(melee_cvar.value && melee_cvar.value!=2){
        if(!(t=cone_target(p,reach,gap)))return NULL;
        *way=1;return t;
    }
    if((t=AW_NPCMeleeTarget(p,drop,reach+16,reach,aw_combat_settings.fCombatAngleZ/90.0f,melee_body,&near,0))!=NULL){
        g=gap_to(p,t,&dz);*gap=near-half<g?near-half:g;
        *way=2;return t;
    }
    if((t=AW_NPCTargetReach(p,p->v.v_angle,reach+16))!=NULL){   /* from the eye: plus the player's own half width */
        *gap=gap_to(p,t,&dz);*way=3;return t;                     /* an actor without a box: the earlier test */
    }
    if(contact_on && (t=contact_target(p,reach))!=NULL){         /* the original's hit cone over the fighters and the
                                                                   * still actors that cannot fight (HEART-TAKES-NO-BLOW-75) */
        *gap=gap_to(p,t,&dz);*way=4;return t;
    }
    /* A direct target always wins. Only look for extra contact if all Exact picks missed. */
    if(melee_cvar.value==2 &&
       (t=AW_NPCMeleeTarget(p,drop,reach+16,reach,aw_combat_settings.fCombatAngleZ/90.0f,melee_body,&near,1))!=NULL){
        g=gap_to(p,t,&dz);*gap=near-half<g?near-half:g;
        *way=5;return t;
    }
    return NULL;
}
static edict_t *melee_target(edict_t *p,float reach,float *gap){
    int way;edict_t *t=blow_target(p,reach,gap,&way);
    if(!t)return NULL;
    if(way==1)melee_cone++;
    else if(way==2)melee_column++;
    else if(way==5)melee_large++;
    else if(way==3)melee_ray++;
    if(readout.value)Con_Printf("Combat: your blow finds %s by %s (gap %ld, reach %ld)\n",
                                t->v.netname?pr_strings+t->v.netname:"an actor",blow_ways[way],(long)*gap,(long)reach);
    return t;
}
/* The actor the player's blow would take now, by the rule a swing's hit uses (blow_target, the reach as
 * player_strike's), no count and no line; *HOW its words. The automated fight asks it before a swing (aw_fight.c,
 * declared there: aw_combat.h is left as it is; its prototype here, the engine build refuses a function without one). */
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how);
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how){
    const aw_fighter_t *f=AW_CombatPlayer();aw_fighter_t sheet;float g=0;int way=0;edict_t *t=NULL;
    if(p){
        if(!f){AW_CombatPlayerSheet(&sheet);f=&sheet;}
        t=blow_target(p,AW_CombatReach(&aw_combat_settings,f)*SCALE,&g,&way);
    }
    if(gap)*gap=g;
    if(how)*how=blow_ways[way];
    return t;
}
static void resist_notice(void){
    if(readout.value)Con_Printf("Combat: your weapon has no effect on this target (it resists normal weapons)\n");
    if(resist_text[0])AW_MsgBoxShow(resist_text,NULL,0);   /* OpenMW messageBox: the timed box, no buttons */
}
/* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69: the player's first blow or shot on an actor that was in no fight counted as a
 * strike on an unaware victim, whoever it was and however the player came at it: the critical multiplier and no
 * evasion, without sneaking. The original counts the victim unaware only when it is in no fight and fails its awareness
 * check of the player (OpenMW 0.53 apps/openmw/mwclass/npc.cpp hit 643-656, mwmechanics/combat.cpp projectileHit
 * 278-280 and getHitChance 329-331, mechanicsmanagerimp.cpp awarenessCheck 1603-1674; read, not copied): a player who
 * does not sneak is always noticed. The check, before the crime's reactions put the victim in a fight: the script host's
 * (aw_mwhost.c combat_noticed, the crime's awareness rule on the victim's live record); NULL (no actor records): noticed.
 * Declared here, not in aw_combat.h (a build stage keys it). */
int (*aw_combat_noticed)(struct edict_s *victim);
static unsigned long opening_blows,opening_unaware;   /* dbg combat */
static unsigned char opening_aware(edict_t *victim) {
    int noticed=!aw_combat_noticed || aw_combat_noticed(victim);
    opening_blows++;if(!noticed)opening_unaware++;
    if(readout.value)Con_Printf("Combat: your first blow on %s: it %s you\n",victim && victim->v.netname?pr_strings+victim->v.netname:
                                "an actor",noticed?"notices":"does not notice (a critical strike)");
    return (unsigned char)(noticed!=0);
}
static void player_shoot(edict_t *p);                   /* PLAYER-RANGED-SHOT-MISSING-70, with the shots below */
static void shot_sound(edict_t *e,int weapon,int release);
/* INVISIBILITY-NEVER-BROKEN-75: an attack's release ends the attacker's Invisibility (OpenMW 0.53 character.cpp 1729,
 * any actor: a blow, a shot, a pick or probe), and a fighter's cast, magic item and potion as the player's (aw_cast.c
 * break_invisibility sets it; NULL, as in a fixture: nothing ends). Declared here and where it is set, not in
 * aw_combat.h (a build stage keys it). */
void (*aw_combat_invisibility_break)(struct edict_s *actor,const char *cause);
/* The player's punch reached its hit key: what is in reach takes it. */
static void player_strike(edict_t *p) {
    edict_t *t,*killed=NULL;slot_t *s;aw_swing_t out;float reach=AW_CombatReach(&aw_combat_settings,&you)*SCALE,gap;
    char id[32];aw_fighter_t sheet;int attack,mapped;
    if(aw_combat_invisibility_break)aw_combat_invisibility_break(p,"an attack");   /* INVISIBILITY-NEVER-BROKEN-75 */
    you.health=p->v.health;
    /* a bow, crossbow or thrown weapon in the right hand: the swing's hit key is the release of a shot, never a blow
     * (before v0.0.70 the console said the shot was not in this engine: PLAYER-RANGED-SHOT-MISSING-70) */
    if(aw_combat_player_ranged && aw_combat_player_ranged()){player_shoot(p);return;}
    if(aw_combat_player_tool && aw_combat_player_tool())return;   /* a pick or probe: the lock's, never a blow */
    /* DBG-VANISH-72: the vanished player's blows strike no one, start no fight, report no assault and make no sound to
     * the world (the swing itself plays); a pick or probe has worked its lock above, a shot is refused in player_shoot */
    if(AW_Vanished(p)){vanish_blows++;return;}
    /* PLAYER-MELEE-MISSES-LOW-CREATURE-73: by the hit mode (Options > Controls "Melee hits"); before, the view's thin ray
     * from the eye, which passed over a low creature looked at level, then the cone over the fighters only */
    t=melee_target(p,reach,&gap);
    /* a body placed dead is struck as a fight's body: no assault, no fight, the swing meets no one (NPC-STRIP-ALL-72) */
    if(t && !(s=slot_of(t)) && !placed_dead(t)){
        /* Any resident: hitting it starts a fight (OpenMW actorAttacked). */
        eval_t *v=GetEdictFieldValue(t,"aw_source_id");
        /* SUMMONED-CREATURES-62: the player's own summon in no fight: a blow that reaches it is a friendly hit until the
         * fourth (combat.cpp friendlyHit 783-804), one out of reach reaches no one; neither starts a fight or an assault.
         * His own follower or escort the same, by its own count (GUARDS-FIGHT-EACH-OTHER-65) */
        if(aw_combat_friendly_blow && aw_combat_friendly_blow(t,gap<=reach)){if(gap<=reach)friendly_blows++;t=NULL;}
        else if(!v || !v->string || !*(pr_strings+v->string)){t=NULL;}
        else{
            unsigned char aware;
            strncpy(id,pr_strings+v->string,sizeof(id)-1);id[sizeof(id)-1]=0;
            /* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69: its awareness while it is in no fight yet (opening_aware) */
            aware=opening_aware(t);
            /* CRIME-59: the assault (OpenMW actorAttacked: canCommitCrimeAgainst, commitCrime OT_Assault) before its
             * fight starts; a witness or the victim itself may start fighting there (the crime's reactions) */
            if(aw_combat_assault)aw_combat_assault(t);
            if(aw_combat_attacked)aw_combat_attacked(t);   /* GetAttacked (MWSCRIPT-GAPS-63) */
            if((s=slot_of(t))!=NULL)s->f.aware=aware;   /* the crime started its fight: the blow is still the first */
            else if(!AW_CombatActorLoad(id,&sheet)){if(readout.value)Con_Printf("Combat: no combat sheet for %s\n",id);t=NULL;}
            else{sheet.aware=aware;AW_CombatEngageCause("the player's blow");
                 if(!AW_CombatEngage(t,&sheet,NULL))t=NULL;else if((s=slot_of(t)))s->f.aware=aware;}
        }
    }
    s=t?slot_of(t):NULL;
    totals.player_swings++;
    if(!s || s->f.dead || gap>reach){
        /* god mode: attacks are free; else the swing's whole cost, its load and its weapon's weight included */
        if(!((int)p->v.flags&FL_GODMODE))you.fatigue-=AW_CombatAttackFatigue(&aw_combat_settings,&you,player_strength());
        totals.player_misses++;you_store(p);swing_sounds(NULL,NULL,1,aw_move_werewolf);
        if(s && !s->f.dead){enemy=t;enemy_until=(float)sv.time+aw_combat_settings.fNPCHealthBarTime;}
        /* HAND-TO-HAND-NO-HIT-64: a swing that meets no one in reach is no hit and no miss (OpenMW 0.51 npc.cpp hit
         * 584-593: no victim, or one out of melee reach, ends the blow before its outcome), but it leaves its line too,
         * while a fight is on or a fighter was aimed at: a swing in the air was not told from no swing at all */
        if(readout.value){
            long swing=(long)(player_strength()*100);
            if(s && !s->f.dead)Con_Printf("Combat: You -> %s: out of reach (gap %ld, reach %ld; swing %ld%%)\n",s->f.name,
                                          (long)gap,(long)reach,swing);
            else if(AW_CombatHostiles())Con_Printf("Combat: You swing at no one in reach (swing %ld%%)\n",swing);
        }
        return;
    }
    enemy=t;enemy_until=(float)sv.time+aw_combat_settings.fNPCHealthBarTime;   /* HUD::setEnemy: on every attempt in reach */
    /* MWSCRIPT-ONPCHITME-NEVER-SET-68: the player's blow at an actor in reach, a hit or a miss (OpenMW 0.51 mwclass/
     * npc.cpp and creature.cpp onHit set the script's OnPCHitMe before the blow's outcome is looked at) */
    if(aw_combat_pc_hit)aw_combat_pc_hit(t);
    hit_attempt(p,t);   /* the action loop (v0.0.74): the hit attempt actors, as OnPCHitMe */
    if(aw_combat_hit_attempt)aw_combat_hit_attempt(p,t);   /* SUMMONED-CREATURES-62: the same moment (npc.cpp onHit) */
    /* The attack type: by the movement at the swing's start, or the best attack
     * (character.cpp); the strength: how long the attack button was held. */
    attack=player_best_enabled()?AW_CombatBestAttackPlayer(&you):AW_CombatMovementAttack(pv.move_fwd,pv.move_side);
    s->f.staggered=s->state==S_HIT || s->hit_under;
    /* RESIST-NORMAL-WEAPONS-61: the target's resistance to ordinary weapons now (its active effects, abilities
     * included) and whether the player's weapon is ordinary; asked only for an ordinary weapon */
    you.weapon_normal=(unsigned char)(you.weapon && (!aw_combat_player_weapon_normal || aw_combat_player_weapon_normal()));
    s->f.resist_normal=you.weapon_normal?normal_resistance(t,1):0;   /* percent */
    hit_effects(p,&you);hit_effects(t,&s->f);                        /* HIT-CHANCE-CHECK-62 */
    {aw_fighter_t before=you;
     /* NPC-WEREWOLF-FIGHTS-ARMED-68: the player in werewolf form strikes with the claws (his sheet: AW_CombatPlayerSheet) */
     if(aw_move_werewolf)were_claw_blows++;
     difficulty_on(1,0);   /* COMBAT-DIFFICULTY-NOT-SCALED-69: the player's own blow */
     AW_CombatSwingClaws(&aw_combat_settings,&you,&s->f,attack,player_strength(),bearing(t,p,90),!s->f.moving,
                         aw_move_werewolf?claw_mult():-1,&rng,&out);
     difficulty_off();
     /* GODMODE-COMBAT-DAMAGE-61: no fatigue, no weapon wear in god mode (OpenMW combat.cpp) */
     if((int)p->v.flags&FL_GODMODE)AW_CombatGodAttacker(&you,&before,&out);}
    s->f.aware=1;cost.swings++;
    if(aw_combat_blow_seen)aw_combat_blow_seen(p,t,attack,&out,&you,&s->f);         /* STATS-GYM-73 */
    hit_seen(p,t,"blow",&out);
    /* LEVEL-UP-58: Weapon_SuccessfulHit for the weapon's skill, Hand-to-hand for fists. MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74:
     * on every blow past the hit chance, a blocked one and one of no effect too (OpenMW 0.53 mwclass/npc.cpp hit 636-641:
     * the use comes after the hit roll, 600-606, and the resistance, 624, and before blockMeleeAttack, 667; read, not
     * copied); it came only with a blow that landed with an effect */
    if(out.outcome!=AW_HIT_MISS)AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_H2H,0,1);
    if(out.no_effect)resist_notice();
    mapped=swing_sounds(&out,&s->f,1,aw_move_werewolf);
    if(out.outcome==AW_HIT_BLOCKED){
        totals.player_misses++;totals.npc_blocks++;if(!mapped)shield_sound(&s->f);
        blocked(s);                                    /* ACTOR-BLOCK-RULES-DIFFER-69 */
        if(out.shield_broke)shield_broke(s);           /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: off its arm */
    }else if(out.outcome==AW_HIT_MISS){
        totals.player_misses++;
        if(miss_cvar.value){if(!mapped)sound(SND_SWISH);npc_react_miss(s,p,&out);}  /* AmiWind style */
        else if(!mapped)sound(SND_MISS);                                       /* original: the miss sound */
    }
    else if(out.no_effect){
        /* the blow lands and does nothing: no hit sound, no hit recovery (damage 0); its skill use came above */
        totals.player_hits++;
        if(!mapped)sound(SND_MISS);
    }
    else{
        totals.player_hits++;
        if(out.outcome==AW_HIT_HEALTH)totals.dealt_health+=out.damage;else totals.dealt_fatigue+=out.damage;
        if(!mapped)sound(out.critical?SND_CRITICAL:out.outcome==AW_HIT_HEALTH?SND_HEALTH:SND_PUNCH);
    }
    print_swing_at("You",s->f.name,attack,0,&out,&s->f);   /* HAND-TO-HAND-NO-HIT-64: with what the victim has left */
    you_store(p);
    if(s->f.dead){
        set_state(s,S_DEAD,G_DEATH);s->e->v.solid=SOLID_NOT;SV_LinkEdict(s->e,false);sound(SND_FALL);
        if(s->rolled){s->e->v.angles[2]=90;s->e->v.origin[2]+=2;}           /* stand-in: lie down */
        died_holding(s);    /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: did it die holding its set */
        /* the death onto the change list at once (CORPSE-LOOT-60): a room captures its actors only every half
         * minute, so a body killed just before the player left came back alive and its search was lost */
        actor_died(s);
        essential_death(s->e);
        if(readout.value)Con_Printf("Combat: %s is dead\n",s->f.name);
        voice(s->e,AW_VOICE_DEATH);
        killed=s->e;   /* CRIME-59: the murder, when it is one, after this strike (its witnesses may take slots) */
        if(!AW_CombatHostiles())ended(1);
    }else if(s->f.knocked && s->passive)s->f.knocked=0;   /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: never down, no fall */
    else if(s->f.knocked && s->state!=S_KNOCK){set_state(s,S_KNOCK,G_KNOCK);sound(SND_FALL);}
    /* hit recovery: every damaging hit; under a person's own attack, none for an attacking creature (hit_recovery) */
    else if(out.outcome>=AW_HIT_FATIGUE && !out.no_effect && s->state!=S_KNOCK)hit_recovery(s);
    if(!s->f.dead && out.outcome>=AW_HIT_FATIGUE && !out.no_effect)voice(s->e,AW_VOICE_HIT);
    /* WEAPON-STRIKE-ENCHANT-NOT-CAST-61: a weapon's Cast When Strikes on a blow that hit or was blocked, the killing
     * blow too (OpenMW npc.cpp hit: the enchantment is cast before the blow's damage; its charge is spent, its effects
     * find a corpse and do nothing) */
    if(aw_combat_strike_enchant && you.weapon && out.outcome!=AW_HIT_MISS)aw_combat_strike_enchant(p,t);
    /* MWSCRIPT-INVENTORY-HITONME-62: the weapon's id as the victim's last hit object (OpenMW Creature/Npc::onHit,
     * successful blows only, the killing one too; HitOnMe reads it) */
    if(aw_combat_weapon_hit && you.weapon && out.outcome!=AW_HIT_MISS)aw_combat_weapon_hit(p,t);
    /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69: the target's shields return their element on the player (a hit or a block) */
    if(out.outcome!=AW_HIT_MISS)elemental_shields(p,&you,t);
    if(killed && aw_combat_killed)aw_combat_killed(killed);   /* CRIME-59: OpenMW actorKilled */
    if(killed && aw_combat_player_kill)aw_combat_player_kill(killed);   /* GetWerewolfKills (MWSCRIPT-GAPS-63) */
}
/* The player's swing now (0 chop, 1 slash, 2 thrust): the same choice player_strike makes, by the movement at the
 * swing's start or the best attack; the third-person body plays its keys (aw_view.c, WEAPONS-57). */
int AW_CombatPlayerAttackType(void) {
    return player_best_enabled()?AW_CombatBestAttackPlayer(&you):AW_CombatMovementAttack(pv.move_fwd,pv.move_side);
}
/* ATTACK-TYPE-ANIMS-62 (v0.0.76): what chose the swing's attack, for its line (aw_view.c, dbg camera swings): the
 * movement at the swing's start (-1..1, FWD and SIDE) and 1 when the best attack chose it instead (not in aw_combat.h:
 * the CHIM world stage keys that header; aw_view.c declares it) */
int AW_CombatSwingChoice(float *fwd,float *side);
int AW_CombatSwingChoice(float *fwd,float *side) {
    if(fwd)*fwd=pv.move_fwd;
    if(side)*side=pv.move_side;
    return player_best_enabled();
}
/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70: the share for the swing that starts now: a ranged weapon's release key when it is
 * known (aw_combat_shot_release), else the punch's hit moment (a melee blow, or the key not known yet) */
static float swing_strike_share(void) {
    float r;
    if(!aw_combat_player_ranged || !aw_combat_player_ranged())return punch_hit.value;
    if(you_valid && AW_COMBAT_RANGED(you.weapon) && aw_combat_shot_release && (r=aw_combat_shot_release(you.weapon))>0 && r<1){
        shots_at_release++;return r;}
    shots_at_hit++;
    return punch_hit.value;
}
/* The punch (aw_hand_models.c AW_HandsTick state 3): strike once at the
 * hit key, aw_combat_punch_hit of the punch duration (the original
 * HandToHand chop: hit key at 0.67 s of a 0.93 s chop); a shot at its group's release key (swing_strike_share). */
static void watch_punch(edict_t *p) {
    float state=field(p,"aw_hand_state",0),started=field(p,"aw_hand_started",-1),length;
    watching=state==3 || p->v.button0;
    if(state!=3){punch_started=-1;return;}
    length=AW_HandDuration(AW_HAND_PUNCH,.9f);
    if(started!=punch_started){
        usercmd_t *c=&svs.clients[0].cmd;
        punch_started=started;punch_struck=0;
        /* movement at the swing's start, -1..1 (forward 400 and side 350 = full) */
        pv.move_fwd=c->forwardmove/400.0f;pv.move_side=c->sidemove/350.0f;
        pv.swing_start=started;pv.held=1;pv.held_until=started;
        /* PLAYER-RANGED-SHOT-MISSING-70: a bow's or crossbow's draw starts: bowPull / crossbowPull (character.cpp) */
        if(aw_combat_player_ranged && aw_combat_player_ranged() && you_valid)shot_sound(p,you.weapon,0);
        swing_hit=swing_strike_share();   /* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 */
    }
    if(punch_struck)return;
    if(pv.held){if(p->v.button0)pv.held_until=(float)sv.time;else pv.held=0;}
    if(sv.time<started+length*(swing_hit>0?swing_hit:punch_hit.value))return;
    punch_struck=1;player_strike(p);
}

/* ---- NPC-NO-SPELLCASTING-65: the fighter's spells (aw_cast.h AW_SpellAi*, OpenMW aicombataction.cpp) ---- */
#define SPELL_LIST 32              /* the spells of one fighter weighed */
#define CAST_FALLBACK .5f           /* the release of a fighter without a spellcast group (seconds) */
#define CAST_TAIL .4f               /* the group's rest after the release, before the next action */
typedef struct {aw_actor_t *self;uint32_t enemy_ref;} spell_ctx_t;
static float ai_has(void *ctx,int who,int effect) {
    spell_ctx_t *c=(spell_ctx_t *)ctx;
    return AW_EffectsMagnitude(who?c->enemy_ref:c->self->reference,effect,AW_EFFECT_NO_ARG);
}
static float ai_resist(void *ctx,int effect) {
    spell_ctx_t *c=(spell_ctx_t *)ctx;int resist=-1,weakness=-1,shield=-1;float r=0;
    if(AW_CastResistEffects(effect,&resist,&weakness,&shield)){
        if(resist>=0)r+=AW_EffectsMagnitude(c->enemy_ref,resist,AW_EFFECT_NO_ARG);
        if(weakness>=0)r-=AW_EffectsMagnitude(c->enemy_ref,weakness,AW_EFFECT_NO_ARG);
    }
    return r;
}
/* the lists here and in item_weigh hold every effect the player can have (he may be the enemy) */
static int ai_active(void *ctx,int who,int spell) {
    spell_ctx_t *c=(spell_ctx_t *)ctx;aw_effect_info_t fx[AW_EFFECTS_PLAYER];
    int i,n=AW_EffectsList(who?c->enemy_ref:c->self->reference,fx,AW_EFFECTS_PLAYER);
    for(i=0;i<n;i++)if(fx[i].source==spell)return 1;
    return 0;
}
/* numEffectsToDispel (OpenMW spellpriority.cpp): WHO's active effects lasting over 3 s more, harmful (NEGATIVE) or
 * helpful, of EFFECT, or with EFFECT -1 those of spells (a spell row as the source; the constant entries of
 * abilities, items and scripts never end, so they are left out by the time) */
static int ai_dispel(void *ctx,int who,int effect,int negative) {
    spell_ctx_t *c=(spell_ctx_t *)ctx;aw_effect_info_t fx[AW_EFFECTS_PLAYER];
    int i,k=0,n=AW_EffectsList(who?c->enemy_ref:c->self->reference,fx,AW_EFFECTS_PLAYER);
    for(i=0;i<n;i++){
        if(effect>=0?fx[i].effect!=effect:(fx[i].source<0 || fx[i].source>=AW_EFFECT_SOURCE_ITEM))continue;
        if(!(fx[i].left>3))continue;
        if((AW_EffectHarmful(fx[i].effect)!=0)==(negative!=0))k++;
    }
    return k;
}
static unsigned long spell_ratings;
/* The action loop (v0.0.74; OpenMW 0.53 prepareNextAction 162-249 weighs every action against the actor's
 * own enemy, whoever it is): the enemy P of S as the rules see it: the player (its sheet, its spell stance, its load,
 * its active effects by AW_ACTOR_PLAYER_REF), or the actor S fights (its fight sheet, a spell chosen or under way as its
 * stance, else its weapon; a character's load from its sheet; its live record's active effects, none without one) */
static void enemy_view(slot_t *s,edict_t *p,aw_spell_ai_t *c,spell_ctx_t *ctx) {
    slot_t *v=s->target_num?actor_target(s):NULL;const aw_fighter_t *f=v?&v->f:&you;aw_actor_t *r;int i;
    r=v?AW_MwscriptActorOf(v->e,NULL):NULL;
    ctx->enemy_ref=v?(r?r->reference:0):AW_ACTOR_PLAYER_REF;
    c->enemy=1;c->enemy_npc=v?!v->f.creature:1;c->enemy_down=f->knocked!=0;c->enemy_underwater=AW_AmbientInWater(p->v.origin);
    if(v)c->enemy_ready=v->state==S_CAST || v->spell>=0?2:1;
    else c->enemy_ready=AW_CastReady()?2:field(p,"aw_hand_goal",0)!=0?1:0;
    c->enemy_armor=f->armor>0;c->enemy_weapon=f->weapon!=0;
    for(i=0;i<8;i++)c->enemy_attributes[i]=f->attributes[i];
    for(i=0;i<27;i++)c->enemy_skills[i]=f->skills[i];
    c->enemy_magicka=f->magicka;c->resist=ai_resist;
    if(!v){c->enemy_inventory=1;c->enemy_encumbrance=AW_PlayerEncumbrance(&c->enemy_capacity);}
    else if(!v->f.creature){
        c->enemy_inventory=1;c->enemy_capacity=(float)f->attributes[AW_STR]*5;   /* fEncumbranceStrMult 5 */
        c->enemy_encumbrance=f->encumbrance*c->enemy_capacity;
    }
}
/* The fighter's castable spells, read from the actor table once per fight (at its first choice): the list, each
 * spell's row, cost and flags, its effects and their MGEF values (about 1 + 3n reads for n spells, then none). A spell
 * whose effects no longer fit the slot's effect store is left out. Powers and abilities are never cast here. */
static void cache_spells(slot_t *s,aw_actor_t *a) {
    int known[SPELL_LIST],n,i,k,type,mcost,ne;char name[32];aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m;
    s->spells_cached=1;s->nspells=s->neffects=0;
    n=AW_ActorSpells(a,known,SPELL_LIST);totals.npc_spell_reads++;
    for(i=0;i<n && s->nspells<(int)(sizeof(s->sp)/sizeof(*s->sp));i++){
        totals.npc_spell_reads++;
        if(!AW_ActorSpellInfo(known[i],&type,name,sizeof(name),&mcost) || type!=AW_SPELL_TYPE_SPELL)continue;
        totals.npc_spell_reads++;
        if((ne=AW_ActorSpellEffects(known[i],e,AW_MADE_EFFECTS))<=0)continue;
        if(s->neffects+ne>(int)(sizeof(s->sp_e)/sizeof(*s->sp_e)))continue;
        s->sp[s->nspells].row=(short)known[i];s->sp[s->nspells].cost=(unsigned short)mcost;
        totals.npc_spell_reads++;
        s->sp[s->nspells].always=(AW_ActorSpellFlags(known[i])&AW_SPELL_ALWAYS)!=0;
        s->sp[s->nspells].first=s->neffects;s->sp[s->nspells].n=(unsigned char)ne;
        for(k=0;k<ne;k++){
            totals.npc_spell_reads++;
            if(!AW_ActorMagicEffect(e[k].effect,&m))memset(&m,0,sizeof(m));
            if(AW_EffectHarmful(e[k].effect))m.flags|=AW_MGEF_HARMFUL;   /* the hardcoded flag the data lacks */
            s->sp_e[s->neffects]=e[k];
            s->sp_m[s->neffects].flags=m.flags;s->sp_m[s->neffects].base_cost=m.base_cost;s->sp_m[s->neffects].school=m.school;
            s->neffects++;
        }
        s->nspells++;
    }
}
/* the cached effects of spell I of S as the rules take them (the MGEF name is not used by the rules) */
static int cached_effects(const slot_t *s,int i,aw_spell_effect_t *e,aw_mgef_t *m) {
    int k,ne=s->sp[i].n;
    for(k=0;k<ne;k++){
        e[k]=s->sp_e[s->sp[i].first+k];memset(&m[k],0,sizeof(m[k]));
        m[k].flags=s->sp_m[s->sp[i].first+k].flags;m[k].base_cost=s->sp_m[s->sp[i].first+k].base_cost;
        m[k].school=s->sp_m[s->sp[i].first+k].school;
    }
    return ne;
}
static int cached_index(const slot_t *s,int row) {int i;for(i=0;i<s->nspells;i++)if(s->sp[i].row==row)return i;return -1;}
/* The spell S weighs for its next action against its enemy P (the player or, since v0.0.74's action loop, the actor
 * it fights: enemy_view): the best spell that rates above OVER, the best of its potions, magic items and the weapon in its
 * hand in the same weighing (OpenMW prepareNextAction 231-240: hand to hand and a creature's own attacks rate 0, so any
 * useful spell wins there); S->spell -1 = none above it. */
static void choose_spell(slot_t *s,edict_t *p,float over) {
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);aw_spell_ai_t c;spell_ctx_t ctx;
    int n,i,best=-1;float best_rating,cost_mult=AW_DialwinEffectCostMult();
    s->spell=-1;
    /* NPC-WEREWOLF-FIGHTS-ARMED-68 (prepareNextAction 170-174): a werewolf weighs no spell: its claws, nothing read */
    if(s->were)return;
    if(!a || !p)return;
    if(!s->spells_cached)cache_spells(s,a);
    n=s->nspells;
    if(n<=0)return;
    if(!(cost_mult>0))cost_mult=.5f;   /* the masters' fEffectCostMult */
    memset(&c,0,sizeof(c));ctx.self=a;
    c.npc=!s->f.creature;c.beast=0;   /* the beast races' helm and boots rule: the race is not on the sheet yet */
    c.health=s->f.health;c.health_max=s->f.health_max;c.fatigue=s->f.fatigue;c.fatigue_max=s->f.fatigue_max;
    for(i=0;i<27;i++)c.skills[i]=AW_ActorStat(a,AWA_SKILL+i);
    c.underwater=AW_AmbientInWater(s->e->v.origin);
    enemy_view(s,p,&c,&ctx);
    c.has=ai_has;c.active=ai_active;c.dispel=ai_dispel;c.ctx=&ctx;
    /* Restore and Absorb Magicka: the need (getRestoreMagickaPriority) from the kept spells' costs */
    c.magicka=AW_ActorStat(a,AWA_MAGICKA);c.magicka_max=a->dyn_base[1];
    for(i=0;i<n;i++)if((float)s->sp[i].cost>c.magicka && (float)s->sp[i].cost<c.magicka_max){c.magicka_need=2;break;}
    /* Burden on the enemy by its load (enemy_view); Feather on itself by the Burden and Feather on it (a character's
     * carried weight is not summed in a fight: 0); no fighter carries arrows here (the bound bow) */
    c.inventory=c.npc;
    c.encumbrance=ai_has(&ctx,0,AW_EFFECT_BURDEN)-ai_has(&ctx,0,AW_EFFECT_FEATHER);if(c.encumbrance<0)c.encumbrance=0;
    c.capacity=AW_ActorStat(a,AWA_ATTRIBUTE+0)*5;   /* Strength x fEncumbranceStrMult (5 in the masters) */
    c.ammo=0;
    /* the masters' values (Morrowind.esm): fAIMagicSpellMult 3, fAIRangeMagicSpellMult 5, fCombatInvisoMult 0.2 */
    c.spell_mult=3;c.range_spell_mult=5;c.effect_cost_mult=cost_mult;
    c.inviso_mult=aw_combat_settings.fCombatInvisoMult>0?aw_combat_settings.fCombatInvisoMult:.2f;
    /* above the best of the same weighing so far: its potions, its magic items and the weapon in its hand (weapon_rating:
     * rateWeapon; hand to hand and a creature's attacks rate 0) */
    best_rating=over;
    for(i=0;i<n;i++){
        aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];int type=AW_SPELL_TYPE_SPELL,mcost=s->sp[i].cost,school,ne,row=s->sp[i].row;
        float chance,base,r;
        ne=cached_effects(s,i,e,m);
        base=AW_CastBaseChance(e,m,ne,c.skills,AW_ActorStat(a,AWA_ATTRIBUTE+2),AW_ActorStat(a,AWA_ATTRIBUTE+7),mcost,cost_mult,&school);
        chance=AW_CastChance(base,type,1,s->sp[i].always,
                             AW_EffectsMagnitude(a->reference,AW_EFFECT_SILENCE,AW_EFFECT_NO_ARG),
                             AW_EffectsMagnitude(a->reference,AW_EFFECT_SOUND,AW_EFFECT_NO_ARG),
                             AW_CastFatigueTerm(1.25f,.5f,s->f.fatigue,s->f.fatigue_max),AW_ActorStat(a,AWA_MAGICKA),mcost,1);
        r=AW_SpellAiRateSpell(&c,row,type,e,m,ne,chance);
        spell_ratings++;
        if(r>best_rating){
            best_rating=r;best=row;s->spell_chance=chance;s->spell_ranges=(unsigned char)AW_CastRanges(e,ne);
        }
    }
    if(best<0)return;
    s->spell=(short)best;totals.npc_spell_choices++;
    s->spell_rating=best_rating;   /* NPC-DRINK-POTIONS-74: the readout's rating of the chosen spell */
    /* the range it casts from (suggestCombatRange), in map units */
    s->spell_range=AW_SpellAiCombatRange(s->spell_ranges,aw_combat_settings.fCombatDistance,
                                         aw_combat_settings.fHandToHandReach)*SCALE;
}
/* the start of the chosen cast (OpenMW startSpellCast: the magicka is paid now; CharacterController plays the
 * spellcast group of the first effect's range and casts on its release key) */
static int start_cast(slot_t *s,edict_t *p) {
    static const char *const variant[3]={"self","touch","target"};
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];
    int mcost,range,ci=cached_index(s,s->spell);float r;
    (void)p;
    if(!a || s->spell<0 || ci<0 || cached_effects(s,ci,e,m)<=0)return 0;
    mcost=s->sp[ci].cost;
    if(AW_ActorStat(a,AWA_MAGICKA)<(float)mcost)return 0;
    AW_ActorModCurrent(a,AWA_MAGICKA,-(float)mcost);   /* NPC-CAST-MAGICKA-NOT-PAID-66: stat 1 was Intelligence, which ModCurrent ignores */
    /* NPC-CAST-MAGICKA-NOT-PAID-66: the fight's sheet pays too. The sheet holds the fight's own values and every frame
     * of the fight stores it onto the record (aw_mwhost.c actors_from_fights, AW_ActorSheetStore): paid on the record
     * alone, the cost was written back over the next frame and the caster never ran out. Never below 0 (GetMagicka). */
    s->f.magicka-=(float)mcost;if(s->f.magicka<0)s->f.magicka=0;
    range=e[0].range<=AW_RANGE_TARGET?(int)e[0].range:AW_RANGE_TARGET;
    r=AW_AnimKitCast(s->e,variant[range]);
    s->cast_release=r>=0 && r<3?r:CAST_FALLBACK;s->cast_end=s->cast_release+CAST_TAIL;s->cast_left=0;
    /* the look (hand glow, cast sound, the orb or egg) starts with the animation and leaves on the release */
    s->cast_look=AW_MagicCastLookStart(NUM_FOR_EDICT(s->e),e[0].effect,range,0);
    set_state(s,S_CAST,r>=0?G_IDLE:G_CAST);s->f.attacking=1;   /* no kit cast (a skeletal creature): its own cast group */
    if(aw_combat_invisibility_break)aw_combat_invisibility_break(s->e,"a cast");   /* INVISIBILITY-NEVER-BROKEN-75 */
    /* the attack line only for a spell whose first effect is on Target (startAttackIfReady 677-684, canShout); before
     * v0.0.74 a Self or Touch spell had it too */
    if(e[0].range==AW_RANGE_TARGET)voice(s->e,AW_VOICE_SWING);
    else spell_lines_kept++;
    if(readout.value){
        char name[32];   /* the readout's name only: one read while the readout is on */
        if(!AW_ActorSpellInfo(s->spell,NULL,name,sizeof(name),NULL))name[0]=0;
        Con_Printf("Combat: %s casts %s (chance %.0f %%)\n",s->f.name,name,s->spell_chance);
    }
    return 1;
}
/* the action loop (v0.0.74): whom S's cast or item lands on: the actor it fights, NULL for the player (aw_cast.c) */
static edict_t *cast_target(slot_t *s) {slot_t *v=s->target_num?actor_target(s):NULL;return v?v->e:NULL;}
/* the release of a cast under way: the roll (CastSpell::cast), then the delivery as the player's */
static void cast_release(slot_t *s) {
    int roll=AW_CombatRoll100(&rng),ok=roll<(int)s->spell_chance || s->spell_chance>=100,sent=-1;
    s->cast_left=1;
    if(s->target_num && !cast_target(s))ok=0;   /* its actor is gone: never the player instead */
    if(ok && (sent=AW_CastActorRelease(s->e,cast_target(s),s->spell,AW_CombatReach(&aw_combat_settings,&s->f)*SCALE))>=0)
        totals.npc_casts++;
    else totals.npc_cast_fails++;
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: what came of the cast, said (before, only its start was: a fight lost to an
     * enemy's spells showed its casts and nothing of them); its landing on the player by effect is aw_mwhost.c
     * AW_MwscriptLandFrom's line, a touch out of reach aw_cast.c AW_CastActorRelease's */
    if(readout.value){
        char name[32];
        if(!AW_ActorSpellInfo(s->spell,NULL,name,sizeof(name),NULL))name[0]=0;
        Con_Printf("Combat: %s's %s %s (roll %d, chance %.0f %%)\n",s->f.name,name,
                   !ok?"fails":sent<0?"is cast but leaves for no one":"is cast",roll,s->spell_chance);
    }
    ok=ok && sent>=0;
    if(s->cast_look){AW_MagicCastLookRelease(s->cast_look,ok);s->cast_look=0;}
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the health a spell's damage effect takes from the player (aw_effects.c
 * aw_effects_player_hurt, told each step of a Damage Health, a Poison, an element's damage, an Absorb Health or a Sun
 * Damage on him; declared here and there, not in aw_effects.h, which world stages key) is taken as a blow's is: added
 * to totals.taken_health, which the automated fights' "taken" reads, and said once a second of play by effect while
 * the readout is on and an enemy fights the player (outside a fight, a vampire's sun damage say, it is counted only).
 * Before, only the blows counted: a fight lost to an enemy's spells showed almost nothing taken. */
extern void (*aw_effects_player_hurt)(int effect,float health);
#define HURT_KINDS 8
static const short hurt_effect[HURT_KINDS-1]={23,27,14,15,16,86,135};
static const char *const hurt_words[HURT_KINDS]={"Damage Health","Poison","Fire Damage","Shock Damage","Frost Damage",
                                                 "Absorb Health","Sun Damage","A damage effect"};
static struct {float health[HURT_KINDS];double from;int on;} hurt;
static unsigned long hurt_steps;static double hurt_total;   /* dbg combat: the steps told and their health, all along */
static void effect_hurt(int effect,float health) {
    int i;
    if(!(health>0))return;
    totals.taken_health+=health;hurt_steps++;hurt_total+=health;
    for(i=0;i<HURT_KINDS-1 && hurt_effect[i]!=effect;i++);
    hurt.health[i]+=health;
    if(!hurt.on){hurt.on=1;hurt.from=sv.time;}
    hurt_last(NULL,hurt_words[i],hurt.health[i]);   /* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: this second's so far */
}
static void hurt_say(void) {
    edict_t *p;int i;
    if(!hurt.on || (sv.time>=hurt.from && sv.time-hurt.from<1))return;   /* a new map's clock: at once */
    if(readout.value && AW_CombatHostiles()){
        p=player();
        for(i=0;i<HURT_KINDS;i++)if(hurt.health[i]>0)
            Con_Printf("Combat: %s took %.1f health from you in %.1f s (health %.1f left)\n",hurt_words[i],
                       (double)hurt.health[i],sv.time-hurt.from,p?(double)p->v.health:0.0);
    }
    memset(&hurt,0,sizeof(hurt));
}

/* ---- the think ---- */
/* ---- ranged fighters (ACTOR-RANGED-COMBAT-MISSING-66; rules from OpenMW 0.51 aicombat.cpp, aicombataction.cpp,
 * projectilemanager.cpp, combat.cpp projectileHit, our own code): an actor whose sheet holds a bow, crossbow or thrown
 * weapon keeps its place while the player is in range and in sight and shoots; the shot is one entry of a 16-entry
 * pool, moved and traced once a frame (one SV_Move each), falling with the original's projectile gravity, drawn as a
 * short shaft of particles; it hits the first body or wall on its path; on the player it is a hit roll and damage as
 * a melee blow with the weapon's and the ammunition's chop, never blocked; one round of ammunition per shot, taken
 * from the actor's live record (so a save keeps it). Out of ammunition: hand to hand. ---- */
/* ACTOR-SHOT-FLIGHT-NUMBERS-69: a shot has no lifetime in the original; it ends at a body or the world, and one farther
 * than 72,000 units from the player is cleared (OpenMW 0.53 apps/openmw/mwworld/projectilemanager.cpp periodicCleanup
 * 489-514; read, not copied). Every shot here ended after 5 s of flight, so a far, slow one vanished in the air. */
#define SHOT_FAR (72000.0f*SCALE)
/* the rules' thrown weapon speed and straight aim (aw_combat_rules.c, declared there; not in aw_combat.h, a build
 * stage keys it) */
float AW_CombatThrowSpeed(float strength);
void AW_CombatShotAimStraight(const float from[3],const float to[3],float dir[3]);
/* ACTOR-SHOT-FLIGHT-NUMBERS-69: the flight speed of a shot of WEAPON (the sheet's 10 bow, 11 crossbow, 12 thrown) by
 * the draw STRENGTH, original units: a thrown weapon's fThrownWeaponMinSpeed .. MaxSpeed, a bow's or crossbow's round
 * fProjectileMinSpeed .. MaxSpeed (weaponanimation.cpp releaseArrow 133-135, 161-163) */
static float shot_speed(int weapon,float strength) {
    return weapon==12?AW_CombatThrowSpeed(strength):AW_CombatShotSpeed(strength);
}
/* the aim of an actor's shot: straight at its target, as the original's (0, the default), or above it by the drop (1,
 * the earlier method: dbg combat shotaim raised, not saved) */
static int shot_aim_raised;
static unsigned long shots_far_cleared;   /* dbg combat */
/* projectilemanager.cpp 570-572: a projectile falls at GravityUnits x 0.1, GravityUnits = 9.8 x 64 units a yard = 627.2
 * (components/misc/constants.hpp 18-24), in game units; it was 686 (9.8 x 70) before v0.0.70 (PLAYER-RANGED-SHOT-MISSING-70,
 * the drop part of ACTOR-SHOT-FLIGHT-NUMBERS-69) */
#define SHOT_GRAVITY (627.2f*.1f*SCALE)
/* PLAYER (PLAYER-RANGED-SHOT-MISSING-70): the player's shot (slot unused); CHOP the round's chop it was fired with;
 * ROUND (PLAYER-SHOT-ROUND-NOT-KEPT-70): the id of the player's round when it is not enchanted, the one a struck actor
 * may keep ("" none: an enchanted round, an actor's shot, no inventory) */
#define SHOT_ROUND_ID 40
/* ENCHANTING-61: CHARM the player's enchanted round's id ("" none), ITEM an actor's round's AITM row (-1 none), for the
 * round's Cast When Strikes at the hit (shot_charm). ACTOR-WEAPON-ALWAYS-ORDINARY-69 and PLAYER-SHOT-ROUND-ORDINARY-NOT-
 * READ-74: NORMAL the player's shot counts as an ordinary weapon (his launcher and his round both, taken as it left);
 * LAUNCHER and AMMO an actor's launcher's and round's AITM rows as it left (-1 not known; a thrown weapon is both),
 * looked at only when its target resists ordinary weapons (shot_normal) */
static struct {
    unsigned char used,slot,player,chop[2],normal;float strength,born;vec3_t pos,vel;edict_t *from;char round[SHOT_ROUND_ID];
    char charm[SHOT_ROUND_ID];short item,launcher,ammo;
} shots[AW_PROJECTILES];
static int shot_now=-1;   /* the shot shots_update resolves now (-1 none): its round for shot_charm */
/* ACTOR-WEAPON-ALWAYS-ORDINARY-69, PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: 1 when shot I meets a resistance to ordinary
 * weapons (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp projectileHit 268-272: resistNormalWeapon of the round when
 * the launcher is the round, a thrown weapon, or the launcher is ordinary; read, not copied): a thrown weapon by itself,
 * a bow's or crossbow's shot only when the launcher and the round are both ordinary. Before, an actor's shot always
 * counted as ordinary and the player's by his launcher alone. */
static int shot_normal(int i) {
    if(i<0 || i>=AW_PROJECTILES)return 1;
    if(shots[i].player)return shots[i].normal;
    return item_normal(shots[i].launcher) && item_normal(shots[i].ammo);
}
/* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: the launcher of S's shot being resolved broke on it (shot_swing's wear: OpenMW
 * 0.53 combat.cpp projectileHit 249 and 266, reduceWeaponCondition): put away when it is still the one in S's hand */
static void shot_launcher_broke(slot_t *s,const aw_swing_t *out) {
    int row=shot_now>=0 && shot_now<AW_PROJECTILES && !shots[shot_now].player?shots[shot_now].launcher:-1;
    if(out->weapon_broke && row>=0 && row==held_weapon(s) && !s->f.dead)weapon_broke(s);
}
static unsigned long shots_fired,shots_hit,shots_missed;
extern int AW_FxParticles(const float at[3],int count,float spread,const float vel[3],float vel_rand,float life,
                          int r,int g,int b,int gravity);
/* ARENA-RANGED-NO-AMMO-69: the weapons a fighter carries, the rounds it has, and its next weapon when its rounds run
 * out, as the original weighs them (OpenMW apps/openmw/mwmechanics/aicombataction.cpp prepareNextAction 202-228 and
 * ActionWeapon::prepare 99-118, weaponpriority.cpp rateWeapon 22-144 and rateAmmo 146-165, the rule itself in
 * aw_combat_rules.c AW_CombatRateWeapon; read, not copied). Where the rounds come from: the fighter's live record (its
 * placed reference: the record's NPCO rows as the actor table holds them, the levelled lists resolved by the builder,
 * with what play changed: the rounds it shot, a script's or the console's AddItem), else, for a fighter without a
 * reference (the combat playground spawns its fighters from the record id), the record's own list in the actor table,
 * read and never written, less the rounds this fight spent. Before, such a fighter had no rounds at all: every bow,
 * crossbow and thrown fighter of the playground was out of ammunition at its first shot, though its record carries
 * them. Out of rounds a bow or crossbow rates 0 (a thrown weapon is its own round: the last one thrown, it is gone):
 * the best weapon left is taken up, from weapon to weapon at once with its stance and its held model (OpenMW
 * character.cpp updateWeaponState 1359-1360, 1426-1442); none above 0 is hand to hand: the weapon put away at the
 * put-away's detach key, then the fists raised (1381-1412, 1442-1480), a creature with its own attacks again
 * (creature.cpp hit). Rounds that come back (an AddItem on its live record) weigh the weapons again, so the bow is taken
 * up again. Cost: one read of the inventory (about one actor table read per entry and item) when the fight first shoots
 * and at each weighing; per think of a fighter that ran dry, one look at its record's change list in memory. */
#define CARRIED 64
#define AI_RANGE_MELEE_WEAPON_MULT 5.0f   /* fAIRangeMeleeWeaponMult, the masters' game setting (prepare_combat.py, 5) */
/* ACTOR-RANGED-RATING-MELEE-REACH-74, COMBAT-FLEE-RULE-PARTIAL-66 (aw_combat_rules.c, declared there) */
float AW_CombatMaxAttackDistance(const aw_combat_settings_t *s,int weapon,float reach,float ammo_speed,int spell,
                                 float spell_speed,int werewolf,float were_mod);
float AW_CombatAntiFleeRatingAmmo(const aw_combat_ai_t *a,const aw_fighter_t *f,int ammo_max,int enemy_swimming,
                                  float range_mult);
int AW_CombatFleeRunsOn(float trigger,float gap,int sight);
float AW_CombatRateWeapon(const aw_combat_settings_t *s,const aw_fighter_t *actor,const aw_fighter_t *enemy,
                          const aw_item_t *it,int ammo,float arrow,float bolt,float melee_mult,float range_mult,
                          int beyond,int wet,float condition,float resist);   /* aw_combat_rules.c, declared there */
int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item);   /* aw_items.c, declared there */
int AW_CombatWieldType(edict_t *e);                                           /* aw_animkit.c drive's stance */
static unsigned long rerates,rerate_melee,rerate_fists,rerate_ranged,wield_unseen,rerate_bound;
/* the change list of a live record as one number: an AddItem or RemoveItem by anyone changes it (NULL: 0) */
static unsigned long record_sig(const aw_actor_t *a) {
    unsigned long h=2166136261UL;int i;
    if(!a)return 0;
    h=(h^(unsigned long)a->nitems)*16777619UL;
    for(i=0;i<a->nitems;i++){
        h=((h^(unsigned long)a->items[i].item)*16777619UL)&0xffffffffUL;
        h=((h^(unsigned long)(unsigned short)a->items[i].change)*16777619UL)&0xffffffffUL;
    }
    return h&0xffffffffUL;
}
/* What S carries now, as AW_ActorItems gives it: its live record's (*LIVE), else its record's own list less what this
 * fight spent (*LIVE NULL; 0 items when the record id names no row) */
static int carried(slot_t *s,aw_actor_t **live,int *items,int *counts,int *equipped,int max) {
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL),own;int n,i,k,row;
    *live=a;
    if(!a){
        if(!s->f.id[0] || (row=AW_ActorFind(s->f.id))==AW_ACTOR_NONE || row<0)return 0;
        memset(&own,0,sizeof(own));own.base=(uint16_t)row;a=&own;
    }
    n=AW_ActorItems(a,items,counts,equipped,max);
    if(!*live)for(i=0;i<n;i++)for(k=0;k<4;k++)if(s->spent[k].count && s->spent[k].item==items[i])counts[i]-=s->spent[k].count;
    return n;
}
/* one round of ITEM spent by a fighter without a live record */
static void spent_add(slot_t *s,int item) {
    int k;
    for(k=0;k<4;k++)if(s->spent[k].count && s->spent[k].item==item){s->spent[k].count++;return;}
    for(k=0;k<4;k++)if(!s->spent[k].count){s->spent[k].item=(short)item;s->spent[k].count=1;return;}
}
/* the weapon row S's sheet was made with (AW_ActorSheetSlots' right hand; LIVE its record, else its record's own list),
 * -1 when none is known */
static int sheet_weapon(const slot_t *s,const aw_actor_t *live) {
    aw_actor_t own;int sheet[AW_ACTOR_SLOTS],row;
    if(!live){
        if(!s->f.id[0] || (row=AW_ActorFind(s->f.id))==AW_ACTOR_NONE || row<0)return -1;
        memset(&own,0,sizeof(own));own.base=(uint16_t)row;live=&own;
    }
    return AW_ActorSheetSlots(live,sheet)?sheet[AW_ACTOR_SLOT_RIGHT]:-1;
}
/* the ammunition of S's ranged weapon now: the best round of the needed type it carries (a thrown weapon: the held
 * weapon itself, its stack), and the ranged weapon's own row (the one rerate takes up again). The weapon held is the
 * one in its hand, else its sheet's (MWSCRIPT-ADDITEM-NO-EQUIP-68, v0.0.74: a person's worn marks are the set the
 * original puts on it, which need not hold the weapon its sheet was made with); the worn marks only when neither is
 * known. */
static void ammo_read(slot_t *s) {
    aw_actor_t *live;int items[CARRIED],counts[CARRIED],equipped[CARRIED],n,i,need=AW_CombatAmmoType(s->f.weapon),best=-1;
    int held,mark;aw_item_t it;
    s->ammo_known=1;s->ammo_item=-1;s->ammo_left=0;s->ammo_chop[0]=s->ammo_chop[1]=0;
    if(need<0)return;
    n=carried(s,&live,items,counts,equipped,CARRIED);
    s->inv_sig=record_sig(live);
    held=s->wield_item>=0?s->wield_item:sheet_weapon(s,live);
    for(i=0;i<n;i++){
        if(!AW_ActorItem(items[i],&it) || it.kind!=AWK_WEAPON || counts[i]<=0)continue;
        mark=held>=0?items[i]==held:equipped[i]>0;
        if(it.type+1==s->f.weapon && (s->ranged_item<0 || mark))s->ranged_item=(short)items[i];
        if(need?it.type+1==need:(it.type==11 && mark)){
            if(best<0 || it.damage[0]+it.damage[1]>best){
                best=it.damage[0]+it.damage[1];s->ammo_item=(short)items[i];s->ammo_left=counts[i];
                s->ammo_chop[0]=it.damage[0];s->ammo_chop[1]=it.damage[1];
            }
        }
    }
    if(!need){s->ammo_chop[0]=s->f.damage[0][0];s->ammo_chop[1]=s->f.damage[0][1];}   /* the weapon is the round */
    if(s->wield_item<0 && !s->wield)s->wield_item=s->ranged_item;
}
/* hand to hand: an NPC's fists; a creature its own attacks (its record's, AW_CombatCreatureSheet) */
static void bare_hands(slot_t *s) {
    aw_actor_base_t b;aw_fighter_t own;int row;
    s->f.weapon=0;s->f.weapon_skill=AW_SK_H2H;memset(s->f.damage,0,sizeof(s->f.damage));
    s->f.reach=0;s->f.speed=1;s->f.weight=0;s->f.weapon_health=s->f.weapon_health_max=0;
    if(s->f.creature && (row=AW_ActorFind(s->f.id))!=AW_ACTOR_NONE && row>=0 && AW_ActorBase(row,&b) &&
       AW_CombatCreatureSheet(&b,s->f.id,&own))memcpy(s->f.damage,own.damage,sizeof(own.damage));
}
/* S's hand takes ITEM (an AITM row; -1 nothing): the held weapon model changes (aw_items.c AW_ItemsWield, the entity
 * the swap leaves freed at once). Into the fists: after the put-away the animation plays (at its detach key,
 * AW_CombatSheathed; at the latest after sheathe_seconds), at once when none plays; from the fists the draw holds the
 * new weapon out of the hand to its attach key (aw_animkit.c drive, AW_CombatItemsInHand). */
static void wield_set(slot_t *s,int item) {
    s->wield=1;
    if(item==s->wield_item)return;                      /* already in the hand */
    s->wield_item=(short)item;s->stowing=0;
    if(item<0){
        if(AW_AnimKitSheathes(s->e)){s->stowing=1;s->stow_until=(float)sv.time+sheathe_seconds;}
        else (void)AW_ItemsWield(s->e,s->item,-1);
        return;
    }
    s->items_held=0;memset(s->item_model,0,sizeof(s->item_model));
    if(!AW_ItemsWield(s->e,s->item,item==s->ranged_item?-2:item))wield_unseen++;   /* no model of it: drawn empty */
}
static void shot_aim_point(edict_t *t,vec3_t out);   /* below, with the shot */
/* ACTOR-RANGED-RATING-MELEE-REACH-74, COMBAT-FLEE-RULE-PARTIAL-66: the greatest attack distance (game units) of S's
 * enemy P now, the player or the actor it fights (aw_combat_rules.c AW_CombatMaxAttackDistance, getMaxAttackDistance):
 * by the weapon on its sheet, an actor's spell when that is its action, its werewolf form. Not counted: the player's
 * readied magic (the engine's ready state is the magic layer's) and a round's own speed (every round of the masters
 * flies at 1). */
static float enemy_attack_distance(slot_t *s,edict_t *p) {
    slot_t *v=s->target_num?actor_target(s):NULL;int were=s->target_num?were_of(p):aw_move_werewolf;
    if(v)return AW_CombatMaxAttackDistance(&aw_combat_settings,v->f.weapon,v->f.reach,1,v->act==ACT_SPELL && v->spell>=0,1,
                                           were,were_distance_mod);
    return AW_CombatMaxAttackDistance(&aw_combat_settings,you.weapon,you.reach,1,0,1,were,were_distance_mod);
}
/* ACTOR-FIGHT-WEAPON-NEVER-RERATED-69: the weighing of S's weapons against P (OpenMW 0.53 aicombataction.cpp
 * prepareNextAction 202-229, weaponpriority.cpp rateAmmo 146-165 and rateWeapon 22-144): what it carries (N entries,
 * its live record's or its record's own list), the best round of each type, then every weapon with its best round;
 * BEST the one that rates best above 0 (-1 none: hand to hand), TOP its rating; a bound weapon its record holds goes
 * first. HELD the row in its hand (the one it took up, else its sheet's; -1 none), HELD_IN 1 when its list holds it. */
typedef struct {
    int n,best,arrow_i,bolt_i,bound,held,held_in;float top;aw_item_t chosen;
    int items[CARRIED],counts[CARRIED],equipped[CARRIED];
} weigh_t;
static weigh_t weighing;   /* one weighing at a time (about 800 bytes, kept off the stack) */
/* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the enemy's resistance RESIST (a fraction) as weapon or round ROW meets it in the
 * weighing: only an ordinary one meets it (OpenMW 0.53 weaponpriority.cpp rateWeapon 82-86, resistNormalWeapon of the
 * item itself, combat.cpp 193-207; read, not copied), so a silver, magical or enchanted one rates in full against it */
static float weigh_resist(float resist,int row) {return resist!=0 && !item_normal(row)?0:resist;}
static int weapons_weigh(slot_t *s,edict_t *p,weigh_t *w) {
    int *items=w->items,*counts=w->counts,*equipped=w->equipped,n,i,best=-1,arrow_i=-1,bolt_i=-1,beyond,wet,bound=-1,held;
    float arrow=0,bolt=0,r,top=0,dz,melee=ai_ok && aw_combat_ai.fAIMeleeWeaponMult>0?aw_combat_ai.fAIMeleeWeaponMult:2;
    /* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the enemy's resistance to ordinary weapons now, by its effects; the enemy sheet's
     * own field, which it read before, holds what the last blow on it was met with (0 after a special weapon's) */
    float resist=normal_resistance(p,0)*.01f;
    aw_actor_t *live;aw_item_t it,chosen;vec3_t at;
    /* the enemy the weapons are weighed against: the player, or (ACTOR-SHOTS-ONLY-AT-PLAYER-69) the actor it fights */
    slot_t *foe_slot=s->target_num?actor_target(s):NULL;const aw_fighter_t *foe=foe_slot?&foe_slot->f:&you;
    memset(&chosen,0,sizeof(chosen));
    n=carried(s,&live,items,counts,equipped,CARRIED);
    s->inv_sig=record_sig(live);
    /* ACTOR-RANGED-RATING-MELEE-REACH-74: beyond the enemy's greatest attack distance (rateWeapon 55), where a ranged
     * weapon rates with fAIRangeMeleeWeaponMult; it was the enemy's melee reach, so an archer facing an archer weighed
     * its bow as out of reach */
    beyond=gap_to(s->e,p,&dz)>=enemy_attack_distance(s,p)*SCALE;
    held=s->wield_item>=0?s->wield_item:s->wield?-1:sheet_weapon(s,live);
    VectorCopy(s->e->v.origin,at);at[2]+=s->e->v.mins[2]+(s->e->v.maxs[2]-s->e->v.mins[2])*.75f;
    wet=AW_AmbientInWater(at);
    if(foe_slot)shot_aim_point(p,at);
    else{VectorCopy(p->v.origin,at);at[2]+=(p->v.view_ofs[2]>1?p->v.view_ofs[2]:22)*.75f;}
    wet|=AW_AmbientInWater(at);
    for(i=0;i<n;i++){
        if(counts[i]<=0 || !AW_ActorItem(items[i],&it) || it.kind!=AWK_WEAPON || it.type<12)continue;
        r=AW_CombatRateWeapon(&aw_combat_settings,&s->f,foe,&it,it.type,0,0,melee,AI_RANGE_MELEE_WEAPON_MULT,beyond,wet,
                              1,weigh_resist(resist,items[i]));
        if(it.type==12 && r>arrow){arrow=r;arrow_i=i;}
        if(it.type==13 && r>bolt){bolt=r;bolt_i=i;}
    }
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): a bound weapon its record holds goes into the hand, whatever it rates
     * (OpenMW 0.53 spelleffects.cpp addBoundItem 184-217: equipped at once; aw_actorstate.h AW_ActorBoundSlots); a
     * bound bow only with arrows to shoot (OpenMW's fight never casts it without: spellpriority.cpp rateEffect) */
    for(i=0;i<n && bound<0;i++)
        if(equipped[i] && counts[i]>0 && AW_ActorIsBoundItem(items[i]) && AW_ActorItem(items[i],&it) && it.kind==AWK_WEAPON &&
           !(s->broken_item && items[i]==s->broken_item-1) &&
           it.type<=11 && (it.type!=9 || arrow_i>=0) && (it.type!=10 || bolt_i>=0)){bound=best=i;chosen=it;rerate_bound++;}
    if(bound>=0){   /* its rating, weighed against its potions and spells as any weapon's */
        r=AW_CombatRateWeapon(&aw_combat_settings,&s->f,foe,&chosen,-1,arrow,bolt,melee,AI_RANGE_MELEE_WEAPON_MULT,beyond,
                              wet,1,weigh_resist(resist,items[bound]));
        top=r>0?r:0;
    }
    for(i=0;i<n && bound<0;i++){
        float condition=1;
        if(counts[i]<=0 || !AW_ActorItem(items[i],&it) || it.kind!=AWK_WEAPON || it.type>11)continue;
        /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: the one that broke in its hand rates 0 (rateWeapon 28), another of the same
         * kind it carries is whole */
        if(s->broken_item && items[i]==s->broken_item-1 && counts[i]<=1)continue;
        if(items[i]==held && s->f.weapon && s->f.weapon_health_max>0)condition=s->f.weapon_health/s->f.weapon_health_max;
        r=AW_CombatRateWeapon(&aw_combat_settings,&s->f,foe,&it,-1,arrow,bolt,melee,AI_RANGE_MELEE_WEAPON_MULT,beyond,wet,
                              condition,weigh_resist(resist,items[i]));
        if(r>top){top=r;best=i;chosen=it;}
    }
    w->n=n;w->best=best;w->arrow_i=arrow_i;w->bolt_i=bolt_i;w->bound=bound;w->held=held;w->top=top;w->chosen=chosen;
    w->held_in=0;
    for(i=0;i<n;i++)if(items[i]==held && counts[i]>0)w->held_in=1;
    return n;
}
/* S takes up what the weighing W chose (ActionWeapon::prepare, aicombataction.cpp: the weapon and its round equipped;
 * none: hand to hand): on its sheet and into its hand. DECIDED 1 at a decision (next_action), 0 when its rounds ran out
 * or a bound weapon came (rerate). */
static void weapons_take(slot_t *s,const weigh_t *w,int decided) {
    const int *items=w->items,*counts=w->counts;int best=w->best,arrow_i=w->arrow_i,bolt_i=w->bolt_i,bound=w->bound;
    aw_item_t chosen=w->chosen;const char *what;
    s->ammo_known=1;s->ammo_item=-1;s->ammo_left=0;s->ammo_chop[0]=s->ammo_chop[1]=0;
    if(best<0){
        bare_hands(s);wield_set(s,-1);rerate_fists++;
        what=s->f.creature?"it puts its weapon away and fights with its own attacks":
             "it puts its weapon away and fights hand to hand";
    }else{
        float health=items[best]==w->held?s->f.weapon_health:-1;
        (void)AW_CombatCreatureWeapon(&s->f,&chosen);
        if(health>=0)s->f.weapon_health=health;          /* the weapon in the hand keeps its wear */
        if(chosen.type<=8){rerate_melee+=bound<0;what="it takes up its";}
        else{
            int k=chosen.type==9?arrow_i:chosen.type==10?bolt_i:best;
            aw_item_t rnd;
            rerate_ranged+=bound<0;what=NULL;
            if(k>=0 && AW_ActorItem(items[k],&rnd)){
                s->ammo_item=(short)items[k];s->ammo_left=counts[k];s->ammo_chop[0]=rnd.damage[0];s->ammo_chop[1]=rnd.damage[1];
            }
            if(chosen.type==11){s->ammo_chop[0]=s->f.damage[0][0];s->ammo_chop[1]=s->f.damage[0][1];}
            /* a bound bow is not the ranged weapon it goes back to (its own model is drawn for that one) */
            if(chosen.type<11 && bound<0)s->ranged_item=(short)items[best];
        }
        wield_set(s,items[best]);
    }
    if(readout.value){
        char id[32];
        if(best<0 || !AW_ActorItemId(items[best],id,sizeof(id)))id[0]=0;
        if(decided && bound<0)
            Con_Printf("Combat: %s weighs its weapons and %s%s%s (rating %.1f)\n",s->f.name,
                       best<0?"fights ":"takes up its ",best<0?(s->f.creature?"with its own attacks":"hand to hand"):
                       id[0]?id:"weapon",best>=0 && AW_COMBAT_RANGED(s->f.weapon)?" to shoot":"",(double)w->top);
        else if(bound>=0)Con_Printf("Combat: %s holds the bound weapon its spell gave it: %s\n",s->f.name,id[0]?id:"?");
        else if(what)Con_Printf("Combat: %s is out of ammunition: %s%s%s\n",s->f.name,what,id[0] && best>=0?" ":"",best>=0?id:"");
        else Con_Printf("Combat: %s takes up its %s (%d rounds)\n",s->f.name,id[0]?id:"ranged weapon",s->ammo_left);
    }
}
/* S weighs its weapons against P and takes up the best: out of rounds, a bound weapon come or gone */
static void rerate(slot_t *s,edict_t *p) {rerates++;(void)weapons_weigh(s,p,&weighing);weapons_take(s,&weighing,0);}
/* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69: an actor's weapon or shield that a blow or shot broke (aw_combat_rules.c wear and
 * the block's wear: its condition at 0, off the sheet) leaves its hand at once, as the original unequips it there
 * (OpenMW 0.53 combat.cpp reduceWeaponCondition 446-448 and blockMeleeAttack 150-156; mwrender/npcanimation.cpp
 * updateParts draws the slots: the part goes; read, not copied). The weapon: its model leaves the hand at once (no
 * put-away: it is not sheathed, it is gone; no sound, as in the original), it fights with its fists (a creature with its
 * own attacks), and at its next think it weighs what it carries again, the broken one rated 0 for the rest of the fight
 * (weaponpriority.cpp rateWeapon 28: an item at 0 health rates 0), so it takes up its best weapon left. The shield: its
 * model leaves the arm through the item layer (aw_combat_item_broke: aw_mwhost.c binds it to aw_items.c
 * AW_ItemsRecordChanged, as a shield taken from it). Before, the sheet lost them and the hand kept drawing them, with
 * the weapon's stance. Not kept: the broken item's condition after the fight (the live record holds no condition,
 * COMBAT-ARMOUR-NEVER-WEARS-69). Declared here and where it is bound, not in aw_combat.h (a build stage keys it). */
void (*aw_combat_item_broke)(struct edict_s *actor,int item);
static unsigned long broke_weapons,broke_shields;   /* dbg combat */
static void weapon_broke(slot_t *s) {
    int row=held_weapon(s);
    broke_weapons++;
    s->broken_item=(short)(row>=0 && row<0x7fff?row+1:0);
    if(row>=0 && row==s->ranged_item)s->ranged_item=-1;   /* not the ranged weapon it goes back to */
    s->ammo_item=-1;s->ammo_left=0;s->ammo_chop[0]=s->ammo_chop[1]=0;
    bare_hands(s);
    /* gone from the hand: the one it took up, or (none taken up yet) its own the item layer shows */
    if(s->wield_item!=-1 || !s->wield)(void)AW_ItemsWield(s->e,s->item,-1);
    s->wield=1;s->wield_item=-1;s->stowing=0;
    s->weigh_again=1;
    if(readout.value)Con_Printf("Combat: %s's weapon breaks\n",s->f.name);
}
static void shield_broke(slot_t *v) {
    /* the shield it blocks with in place of its own (SHIELD_ITEM holds a row only while BOUND_SHIELD is set) */
    aw_actor_t own,*live=AW_MwscriptActorOf(v->e,NULL);int sheet[AW_ACTOR_SLOTS],row=v->bound_shield?v->shield_item:-1;
    broke_shields++;
    v->f.shield=0;v->f.shield_health=0;
    if(row<0){   /* the shield its sheet was made with (AW_ActorSheetSlots' left hand, as sheet_weapon) */
        if(!live && v->f.id[0] && (row=AW_ActorFind(v->f.id))!=AW_ACTOR_NONE && row>=0){
            memset(&own,0,sizeof(own));own.base=(uint16_t)row;live=&own;
        }
        row=live && AW_ActorSheetSlots(live,sheet)?sheet[AW_ACTOR_SLOT_LEFT]:-1;
    }
    if(row>=0 && aw_combat_item_broke)aw_combat_item_broke(v->e,row);
    if(readout.value)Con_Printf("Combat: %s's shield breaks\n",v->f.name);
}
/* 1 when the weighing W chose another weapon than the one in S's hand (or the fists while it holds one) */
static int weapon_changes(const slot_t *s,const weigh_t *w) {
    return w->best<0?s->f.weapon!=0:w->items[w->best]!=w->held;
}
/* MAGIC-SHIELD-NOT-IN-FLEE-RATING-72: the weapon rating a fighter weighs against fleeing with its own Shield now
 * (weaponpriority.cpp vanillaRateWeaponAndAmmo reads getArmorRating, which adds it); the Shield was read only at a
 * blow. COMBAT-FLEE-RULE-PARTIAL-66 (MECHANICS_PARITY row 16): the weapon the weighing W chose with its round
 * (prepareNextAction 226: vanillaRateWeaponAndAmmo of the winner and its ammunition; aw_combat_rules.c
 * AW_CombatAntiFleeRatingAmmo), W NULL the one in its hand with the rounds it has; against an enemy P in the water a
 * ranged weapon's chop counts 0. A bow's round and the ranged multiplier were left out. */
static float weapon_anti_flee(slot_t *s,edict_t *p,const weigh_t *w){
    aw_fighter_t f;int ammo=-1,k;aw_item_t rnd;
    if(aw_combat_effect_magnitude){short shield=effect_rounded(s->e,AW_EFFECT_SHIELD);s->f.armor_magic=(short)(shield>0?shield:0);}
    f=s->f;
    if(w){
        if(w->best<0)f.weapon=0;
        else{
            (void)AW_CombatCreatureWeapon(&f,&w->chosen);
            k=w->chosen.type==9?w->arrow_i:w->chosen.type==10?w->bolt_i:-1;
            if(k>=0 && AW_ActorItem(w->items[k],&rnd))ammo=rnd.damage[1];
        }
    }else if((f.weapon==10 || f.weapon==11) && s->ammo_left>0)ammo=s->ammo_chop[1];
    return AW_CombatAntiFleeRatingAmmo(&aw_combat_ai,&f,ammo,p && AW_AmbientInWater(p->v.origin),AI_RANGE_MELEE_WEAPON_MULT);
}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): the bound armour S's record wears now, on its sheet. Its record wears a bound
 * piece it carries in the piece's slot (aw_actorstate.h AW_ActorBoundSlots; OpenMW 0.53 spelleffects.cpp addBoundItem
 * 184-217 equips it at once), so its armour rating changes by each such slot's weight x (the bound piece's rating less
 * what the slot gave before: the piece of its own list there, else the unarmoured rating). The rule is OpenMW's
 * (mwclass/npc.cpp getArmorRating: cuirass 0.3; shield, helmet, greaves, boots, each pauldron 0.1; each gauntlet 0.05;
 * a piece's rating its armour by its class's skill / iBaseArmorSkill, its own armour when it weighs nothing, armor.cpp
 * getSkillAdjustedArmorRating, x its condition: a bound piece is whole; read, not copied), the one the sheet's own
 * rating was baked with (tools/prepare_combat.py armor_rating). A bound shield is the shield it blocks with
 * (combat.cpp blockMeleeAttack: the armour in the left hand), at its own condition and class; each slot's class is the
 * hit sound of a blow landing there. When the bound pieces go (removeBoundItem 219-276, autoEquip: its own list's
 * pieces again), its sheet is its own again. Reads at a change only: its record's own list and each bound piece's row.
 * MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, part b): every slot, not the bound pieces' alone. Its record wears its set by
 * the original's rule (aw_actorstate.h AW_ActorWornSlots: armour given is put on, a piece taken off leaves its slot
 * empty), so each slot whose piece differs from the one its sheet was made with (AW_ActorSheetSlots) changes the rating
 * by the slot's weight x (now less before: a piece's rating, else the unarmoured rating), takes the piece's hit sound
 * and, in the left hand, the shield it blocks with. The shield counts while the weapon in its sheet takes one hand (a
 * two-handed weapon, a bow or a crossbow none: the sheet's own rule, tools/prepare_combat.py equipment). The record
 * works out the change (aw_actorstate.c AW_ActorWornChange, the item catalogue's rating first); the sheet takes it
 * here, whole, in place of the one it took before. */
static unsigned long worn_bound_sheets,worn_bound_unknown;
static void worn_bound(slot_t *s) {
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);aw_actor_worn_change_t w;aw_item_t it;unsigned int leaving,coming;
    int one_hand=!AW_TWO_HANDED(s->f.weapon) || !s->f.weapon;   /* fists hold no weapon: the left hand is free */
    worn_bound_sheets++;
    if(!a || !AW_ActorWornChange(a,s->f.skills,AW_CombatUnarmoredRating(&aw_combat_settings,&s->f),one_hand,
                                 aw_combat_armour_value,&w)){memset(&w,0,sizeof(w));w.shield=-2;}
    worn_bound_unknown+=(unsigned long)w.unknown;
    s->f.armor+=w.armor-s->bound_armor;s->bound_armor=w.armor;
    /* the hit sounds: a slot a piece left has its own class back, a slot it took keeps its own class aside */
    leaving=s->bound_hits_mask&~w.mask;coming=w.mask&~s->bound_hits_mask;
    s->f.hit_classes=(s->f.hit_classes&~leaving)|(s->bound_hits_own&leaving);
    s->bound_hits_own=(s->bound_hits_own&w.mask&s->bound_hits_mask)|(s->f.hit_classes&coming);
    s->f.hit_classes=(s->f.hit_classes&~w.mask)|w.hits;s->bound_hits_mask=w.mask;
    if(w.shield!=-2){   /* another shield than its sheet's, or none: its own shield (or none) aside */
        if(!s->bound_shield){
            s->own_shield=s->f.shield;s->own_shield_class=s->f.shield_class;
            s->own_shield_health=s->f.shield_health;s->own_shield_health_max=s->f.shield_health_max;
            s->bound_shield=1;s->shield_item=-1;
        }
        if(w.shield>=0 && AW_ActorItem(w.shield,&it)){   /* the one it wears now, whole when it came now */
            if(s->shield_item!=w.shield){s->f.shield_health=s->f.shield_health_max=(float)it.health;s->shield_item=(short)w.shield;}
            s->f.shield=1;s->f.shield_class=(unsigned char)w.shield_class;
        }else{s->f.shield=0;s->shield_item=-1;}   /* taken off: nothing to block with */
    }else if(s->bound_shield){   /* its sheet's shield again */
        s->f.shield=s->own_shield;s->f.shield_class=s->own_shield_class;
        s->f.shield_health=s->own_shield_health;s->f.shield_health_max=s->own_shield_health_max;s->bound_shield=0;
        s->shield_item=-1;
    }
}
/* ARENA-RANGED-NO-AMMO-69 (aw_items.c AW_ItemsPrep: an item model is loaded only while an actor spawns): the melee
 * weapons an actor whose record holds a bow, crossbow or thrown weapon may take up when its rounds run out, its best
 * first by the same rating with no enemy (the builder's opening rule, tools/prepare_combat.py combat_rating), at most
 * MAX: their AITM rows into ITEMS, their held models into PATHS; how many (0 for anyone else: no read but its row and,
 * v0.0.74, its spell list). Before them, the bound weapons its spells can give it (below). */
extern int (*aw_items_spares)(edict_t *actor,unsigned short *items,char paths[][AW_ITEMS_PATH],int max);
int AW_ActorItemHeld(int item,char out[AW_ACTOR_HELD_PATH]);   /* aw_actorstate.c, declared there */
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): bound item I's row (aw_mwhost.c bound_row, looked up once in the run; -1
 * none in the build); declared where it is used, not in a header the CHIM world's key reads */
int AW_MwscriptBoundRow(int i);
static unsigned long spares_bound;
static int spares_of(edict_t *e,unsigned short *out,char paths[][AW_ITEMS_PATH],int max) {
    eval_t *v=e?GetEdictFieldValue(e,"aw_source_id"):NULL;aw_actor_t own;aw_actor_base_t b;aw_fighter_t f,none;aw_item_t it;
    int items[CARRIED],counts[CARRIED],equipped[CARRIED],n,i,k,row,type,got=0,bound=0,effects;float rating[8],r;
    char path[AW_ITEMS_PATH];
    if(max>8)max=8;
    if(max<=0 || !v || !v->string || !AW_MwscriptActors() || (row=AW_ActorFind(pr_strings+v->string))==AW_ACTOR_NONE || row<0)return 0;
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): first the bound weapons its record's spells give (Bound Dagger ..
     * Bound Longbow, effects 120-125; aw_bound.c's order 0-5), so the one it casts is drawn in its hand (rerate takes it
     * up at once); its spells' effects read once in the table's life (AW_ActorBoundEffects), a row looked up once in the
     * run (about 13 reads of the id index, the first time) */
    memset(&own,0,sizeof(own));own.base=(uint16_t)row;
    effects=AW_ActorBoundEffects(&own);
    for(i=0;i<6 && bound<max;i++){
        int item;
        if(!(effects>>i&1) || (item=AW_MwscriptBoundRow(i))<0 || AW_ActorItemHeld(item,path)<=0)continue;
        out[bound]=(unsigned short)item;strcpy(paths[bound],path);bound++;spares_bound++;
    }
    out+=bound;paths+=bound;max-=bound;got=0;
    type=AW_ActorWeaponType(row);
    if(max<=0 || type<9 || type>11 || !AW_ActorBase(row,&b) || !AW_CombatSettingsLoad())return bound;
    memset(&f,0,sizeof(f));memset(&none,0,sizeof(none));    /* NONE: no evasion (not aware) */
    for(i=0;i<8;i++)f.attributes[i]=(unsigned char)(b.attributes[i]>255?255:b.attributes[i]);
    for(i=0;i<27;i++)f.skills[i]=b.skills[i];
    f.fatigue=f.fatigue_max=b.fatigue;f.creature=(unsigned char)(b.kind==1);
    memset(&own,0,sizeof(own));own.base=(uint16_t)row;
    n=AW_ActorItems(&own,items,counts,equipped,CARRIED);
    for(i=0;i<n;i++){
        if(counts[i]<=0 || !AW_ActorItem(items[i],&it) || it.kind!=AWK_WEAPON || it.type>8)continue;
        r=AW_CombatRateWeapon(&aw_combat_settings,&f,&none,&it,-1,0,0,2,AI_RANGE_MELEE_WEAPON_MULT,0,0,1,0);
        if(!(r>0) || (got==max && !(r>rating[max-1])) || AW_ActorItemHeld(items[i],path)<=0)continue;
        for(k=got<max?got:max-1;k>0 && rating[k-1]<r;k--){rating[k]=rating[k-1];out[k]=out[k-1];strcpy(paths[k],paths[k-1]);}
        rating[k]=r;out[k]=(unsigned short)items[i];strcpy(paths[k],path);
        if(got<max)got++;
    }
    return bound+got;
}
/* ACTOR-SHOTS-ONLY-AT-PLAYER-69: the point a shot at T is aimed at, and the sight test looks at: the player's as
 * before (toward its eyes); an actor's body middle, the centre of its box (the original aims a ranged attack at the
 * target's collision box centre: OpenMW apps/openmw/mwworld/worldimp.cpp aimToTarget, getCollisionObjectPosition;
 * read, not copied). An actor's origin is at its feet, so the player's eye height put the aim at its chest by luck. */
static void shot_aim_point(edict_t *t,vec3_t out) {
    VectorCopy(t->v.origin,out);
    if(t==player())out[2]+=(t->v.view_ofs[2]>1?t->v.view_ofs[2]:22)*.7f;
    else out[2]+=(t->v.mins[2]+t->v.maxs[2])*.5f;
}
static unsigned long shots_at_actors,shots_hit_actors,shots_kept,shots_bystander;   /* dbg combat */
/* PLAYER-RANGED-SHOT-MISSING-70: the sound moments of a shot, the original's (OpenMW apps/openmw/mwmechanics/character.cpp:
 * bowPull or crossbowPull as the draw starts, bowShoot or crossbowShoot at the release, a thrown weapon's Weapon Swish;
 * read, not copied), through the voice table's sound events (aw_glut.c AW_GlutInit sets the hook to AW_SoundEvent;
 * NULL: the fight's own swish, as in the tools' fixtures). WEAPON: the sheet's 10 bow, 11 crossbow, 12 thrown. */
int (*aw_combat_sound_event)(int event,struct edict_s *e,int arg,char *what);
static unsigned long shot_sounds;
static void shot_sound(edict_t *e,int weapon,int release) {
    int ev;
    if(weapon==10)ev=release?AW_SE_BOW_SHOOT:AW_SE_BOW_DRAW;
    else if(weapon==11)ev=release?AW_SE_CROSSBOW_SHOOT:AW_SE_CROSSBOW_DRAW;
    else if(release)ev=AW_SE_THROW;
    else return;                                  /* a thrown weapon has no draw sound */
    if(aw_combat_sound_event && e){(void)aw_combat_sound_event(ev,e,-1,NULL);shot_sounds++;}
    else if(release)sound(SND_SWISH);
}
static void shot_fire(slot_t *s,edict_t *p) {
    int i;vec3_t from,to,dir;float speed;aw_actor_t *a;
    for(i=0;i<AW_PROJECTILES && shots[i].used;i++);
    if(i==AW_PROJECTILES)return;                      /* the pool is full: no shot this time */
    if(s->ammo_left<=0)return;                        /* none left: the next think weighs its weapons (rerate) */
    VectorCopy(s->e->v.origin,from);from[2]+=s->e->v.mins[2]+(s->e->v.maxs[2]-s->e->v.mins[2])*.75f;
    shot_aim_point(p,to);
    if(p!=player())shots_at_actors++;
    speed=shot_speed(s->f.weapon,s->strength)*SCALE;   /* ACTOR-SHOT-FLIGHT-NUMBERS-69: a thrown weapon its own */
    if(shot_aim_raised)AW_CombatShotAim(from,to,speed,SHOT_GRAVITY,dir);   /* the earlier method */
    else AW_CombatShotAimStraight(from,to,dir);                            /* the original's */
    shots[i].used=1;shots[i].slot=(unsigned char)(s-slots);shots[i].strength=s->strength;shots[i].born=(float)sv.time;
    shots[i].player=0;shots[i].chop[0]=s->ammo_chop[0];shots[i].chop[1]=s->ammo_chop[1];
    {   /* ENCHANTING-61: an enchanted round's row, for its Cast When Strikes at the hit */
        aw_item_t rnd;shots[i].charm[0]=0;
        shots[i].item=(short)(s->ammo_item>=0 && AW_ActorItem(s->ammo_item,&rnd) && rnd.enchant!=AW_ACTOR_NONE?s->ammo_item:-1);
    }
    /* ACTOR-WEAPON-ALWAYS-ORDINARY-69: the launcher and the round as it leaves (shot_normal at the hit) */
    shots[i].normal=1;shots[i].launcher=(short)held_weapon(s);shots[i].ammo=s->ammo_item;
    shots[i].from=s->e;VectorCopy(from,shots[i].pos);VectorScale(dir,speed,shots[i].vel);
    s->ammo_left--;shots_fired++;
    /* the round leaves the live record (a save keeps it), or is counted spent for a fighter without one */
    if((a=AW_MwscriptActorOf(s->e,NULL))!=NULL){if(s->ammo_item>=0)(void)AW_ActorRemoveItem(a,s->ammo_item,1);s->inv_sig=record_sig(a);}
    else if(s->ammo_item>=0)spent_add(s,s->ammo_item);
    s->f.fatigue-=AW_CombatAttackFatigue(&aw_combat_settings,&s->f,s->strength);   /* with its load (releaseArrow 119) */
    totals.npc_swings++;shot_sound(s->e,s->f.weapon,1);   /* the release: bowShoot, crossbowShoot, a throw's swish */
    if(readout.value)Con_Printf("Combat: %s shoots (%d left)\n",s->f.name,s->ammo_left);
}
/* the shot of the shooter of sheet A (its edict AE; CHOP its round's chop; NORMAL its weapon counts as ordinary, -1 the
 * shot being resolved decides, shot_normal, asked only when the victim resists or is weak to ordinary weapons) on the
 * sheet VICTIM of the edict VE (the player's or an actor's): OpenMW projectileHit (the hit chance, the weapon's and the
 * round's chop by the draw strength, armour; no block); the victim's sheet as it was just before the swing into *BEFORE
 * (god mode's undo); the weapon's wear written back into A. One swing for every shot: an actor's at the player or at
 * an actor, the player's at an actor (PLAYER-RANGED-SHOT-MISSING-70). SHOT-UNAWARE-MELEE-CRITICAL-70: by the shot's own
 * rule (aw_combat_rules.c AW_CombatShotSwing: x fCombatKODamageMult once on a victim down or unaware, never the blow's
 * critical multiplier); it took the melee blow's, four times the damage on an unaware victim. */
void AW_CombatShotSwing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,float strength,aw_combat_rng_t *r,
                        aw_swing_t *out);   /* aw_combat_rules.c, declared there */
static unsigned long shots_unaware,shots_on_downed;   /* dbg combat */
static void shot_swing(aw_fighter_t *a,const unsigned char chop[2],edict_t *ae,int normal,aw_fighter_t *victim,edict_t *ve,
                       float strength,aw_fighter_t *before,aw_swing_t *out) {
    aw_fighter_t shooter;
    AW_CombatShotSheet(a,chop,&shooter);
    victim->staggered=0;victim->block_off=1;          /* a shot is never blocked */
    /* the dbg resistance override applies to the player's targets only (normal_resistance's TEST) */
    {short r=normal_resistance(ve,ae==player());
     if(normal<0)normal=!r || shot_normal(shot_now);
     shooter.weapon_normal=(unsigned char)(normal!=0);victim->resist_normal=normal?r:0;}
    hit_effects(ae,&shooter);hit_effects(ve,victim);
    *before=*victim;
    if(!victim->aware)shots_unaware++;else if(victim->knocked)shots_on_downed++;
    difficulty_on(ae==player(),ve==player());   /* COMBAT-DIFFICULTY-NOT-SCALED-69: a shot of or at the player */
    AW_CombatShotSwing(&aw_combat_settings,&shooter,victim,strength,&rng,out);
    difficulty_off();
    victim->block_off=0;
    a->weapon_health=shooter.weapon_health;
    /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69: a shot that hits returns the target's shields on the shooter (projectileHit
     * 295-297); the target's health is already lowered on its sheet, the shooter's own sheet A takes the loss */
    if(out->outcome!=AW_HIT_MISS)elemental_shields(ae,a,ve);
}
/* ENCHANTING-61: a round's Cast When Strikes on the one its shot struck (aw_cast.c sets it; NULL, as in a fixture:
 * none). SHOOTER the edict that loosed it, VICTIM the struck actor (the player's edict for the player); the round the
 * player's by its inventory ID ("" none) or an actor's by its AITM row ITEM (-1 none). Declared here and where it is
 * set, not in aw_combat.h (a build stage keys it). */
void (*aw_combat_shot_enchant)(struct edict_s *shooter,struct edict_s *victim,const char *id,int item);
/* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: the same for a round of SHOOTER that stopped at AT on no actor (the world, a wall,
 * an object): its Cast When Strikes cast there for its area effects (aw_cast.c sets it; NULL: none). Declared here and
 * where it is set, as the one above. */
void (*aw_combat_shot_enchant_at)(struct edict_s *shooter,const float at[3],const char *id,int item);
static unsigned long shot_charms,shot_charm_kills;   /* dbg combat */
/* OpenMW 0.53 combat.cpp projectileHit 292-293 and applyOnStrikeEnchantment 49-69 (read, not copied): a shot that hit
 * (its hit roll passed: a miss returns before it, 244-251) casts its round's Cast When Strikes on the one struck, once,
 * at the hit, before the shot's damage lands (onHit, 311), its effects applied at once "to allow soul trap to work on
 * one-hit kills". The shot's swing has already taken its damage off the struck actor's sheet F: F goes back to BEFORE's
 * health for the landing (a Soultrap lands on the living), and the shot's loss comes off again after it; 1 when the
 * enchantment's own effects killed it (its death went through the spell's path, AW_CombatSpellHit: the shot's outcome
 * adds no second death). F NULL: the struck one's health is not on a sheet here (the player's; a bystander's record,
 * the shot's loss not yet on it): 1 when it was cast, the caller reads the struck one's state itself. */
static int shot_charm(edict_t *shooter,edict_t *ve,aw_fighter_t *f,const aw_fighter_t *before) {
    float loss;
    if(!aw_combat_shot_enchant || shot_now<0 || (!shots[shot_now].charm[0] && shots[shot_now].item<0))return 0;
    shot_charms++;
    if(!f){aw_combat_shot_enchant(shooter,ve,shots[shot_now].charm,shots[shot_now].item);return 1;}
    loss=before->health-f->health;
    f->health=before->health;f->dead=before->dead;
    aw_combat_shot_enchant(shooter,ve,shots[shot_now].charm,shots[shot_now].item);
    if(f->dead){shot_charm_kills++;return 1;}
    if(loss>0){f->health-=loss;if(AW_ACTOR_HEALTH_DEAD(f->health)){f->health=0;f->dead=1;f->knocked=0;}}
    return 0;
}
/* the shot of slot S reaches the player (CHOP: the round's chop as it was fired; the fighter may have changed weapons
 * since, its rounds run out) */
static void shot_hit(slot_t *s,edict_t *p,float strength,const unsigned char chop[2]) {
    aw_swing_t out;aw_fighter_t before;
    you.health=p->v.health;
    if(you.dead)return;
    hit_attempt(s->e,p);   /* the action loop (v0.0.74): its shot reached the player */
    if(aw_combat_hit_attempt)aw_combat_hit_attempt(s->e,p);   /* SUMMONED-CREATURES-62: its shot reached the player */
    shot_swing(&s->f,chop,s->e,-1,&you,p,strength,&before,&out);   /* its launcher and round (shot_normal) */
    shot_launcher_broke(s,&out);
    if(AW_VanishFlags(p)&FL_GODMODE){AW_CombatGodVictim(&you,&before,&out);god_blows++;}   /* vanish as god (DBG-VANISH-72) */
    hit_seen(s->e,p,"shot",&out);
    if(out.outcome==AW_HIT_MISS || out.outcome==AW_HIT_BLOCKED){totals.npc_misses++;shots_missed++;}
    else{
        totals.npc_hits++;shots_hit++;
        if(out.outcome==AW_HIT_HEALTH && out.damage>0){totals.taken_health+=out.damage;
            /* ARMOUR-PIECE-NO-WEAR-73: a shot lands on a piece as a blow does (OpenMW 0.53 combat.cpp projectileHit
             * 310-311: onHit, local.lua applyArmor): the piece's armour hit sound, its Armor skill, its wear; it took
             * the health sound alone */
            {int slot=struck_draw(),c=AW_HIT_CLASS(&you,slot);
             if(sounds_on && c>=1 && c<=3)sound(SND_LIGHT+c-1);
             sound(SND_HEALTH);
             player_armour_struck(&s->f,slot);}
            if(!you.dead)voice(p,AW_VOICE_HIT);}
        else if(out.outcome==AW_HIT_FATIGUE)totals.taken_fatigue+=out.damage;
    }
    if(out.outcome==AW_HIT_HEALTH && out.damage>0)hurt_last(s->f.name,"shot",out.damage);
    print_swing(s->f.name,"you",0,s->f.creature==1,&out);
    if(out.knockdown && you.knocked==1)totals.player_down_until=sv.time+knock_seconds;
    you_store(p);
    if(you.dead){
        if(readout.value)Con_Printf("Combat: you have been killed by %s\n",s->f.name);
        voice(p,AW_VOICE_DEATH);sound(SND_FALL);ended(0);
    }
    /* ENCHANTING-61: the round's Cast When Strikes on the player, a hit only (as the NPC's blow's, npc_strike) */
    else if(out.outcome!=AW_HIT_MISS && out.outcome!=AW_HIT_BLOCKED)(void)shot_charm(s->e,p,NULL,NULL);
}
/* ACTOR-SHOTS-ONLY-AT-PLAYER-69: the shot of slot S reaches the actor of slot V, its target or another fighter in its
 * path, by the same rule as a shot on the player (OpenMW apps/openmw/mwmechanics/combat.cpp projectileHit 224-314: the
 * hit chance, the weapon's and the round's chop by the draw, armour, no block; read, not copied), with a blow's outcome
 * on an actor (victim_outcome: the knockdown, the hit recovery, the death). The struck actor fights back when the
 * shooter fights it, as after a blow (mechanicsmanagerimp.cpp actorAttacked 1509-1558: an accidental hit of an actor
 * the shooter does not fight is ignored); a round that is not enchanted is kept by the struck actor in
 * fProjectileThrownStoreChance of the hits (the masters' 25: combat.cpp 298-309; never the player's). */
#define SHOT_STORE_CHANCE 25
static void shot_hit_actor(slot_t *s,slot_t *v,float strength,const unsigned char chop[2]) {
    aw_swing_t out;aw_fighter_t before;edict_t *p=player();aw_item_t rnd;aw_actor_t *a;int fights_it,charm_dead=0;
    if(v->f.dead)return;
    hit_attempt(s->e,v->e);   /* the action loop (v0.0.74): its shot reached the actor */
    if(aw_combat_hit_attempt)aw_combat_hit_attempt(s->e,v->e);   /* SUMMONED-CREATURES-62: its shot reached V */
    shot_swing(&s->f,chop,s->e,-1,&v->f,v->e,strength,&before,&out);
    shot_launcher_broke(s,&out);
    v->f.aware=1;
    if(p && original_distance(s->e,p)<1024)swing_sounds(&out,&v->f,0,0);
    if(out.outcome==AW_HIT_MISS || out.outcome==AW_HIT_BLOCKED)shots_missed++;
    else{
        shots_hit_actors++;
        if(s->ammo_item>=0 && AW_ActorItem(s->ammo_item,&rnd) && rnd.enchant==AW_ACTOR_NONE &&
           AW_CombatRoll100(&rng)<SHOT_STORE_CHANCE && (a=AW_MwscriptActorOf(v->e,NULL))!=NULL &&
           AW_ActorAddItem(a,s->ammo_item,1))shots_kept++;
        charm_dead=shot_charm(s->e,v->e,&v->f,&before);   /* ENCHANTING-61: the round's Cast When Strikes */
    }
    if(readout.value || aw_combat_table)print_swing(s->f.name,v->f.name,0,s->f.creature==1,&out);
    fights_it=s->target_num==(short)NUM_FOR_EDICT(v->e);
    if(fights_it && !v->f.dead && v->target_num && v->target_num!=(short)NUM_FOR_EDICT(s->e) && !actor_target(v))
        v->target_num=(short)NUM_FOR_EDICT(s->e);
    if(charm_dead)actor_deaths++;   /* its death went through the spell's path (AW_CombatSpellHit) */
    else if(victim_outcome(v,s->e,&out))actor_deaths++;
}
/* SHOT-STRAY-ACTOR-NO-DAMAGE-70: the shot of slot S meets T, an actor in no fight (a passer-by on the shot's path, a
 * resident beside the fight, a person or a creature). The original hurts every actor a projectile meets, by the one
 * rule (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp projectileHit 224-314: the hit chance, the weapon's and the
 * round's chop by the draw, armour, no block; a round that is not enchanted kept in fProjectileThrownStoreChance of the
 * hits); mwclass/npc.cpp and creature.cpp onHit: an actor struck by one it does not fight counts as attacked
 * (GetAttacked), loses the health, says a Hit line (iVoiceHitOdds) and dies under 1 health; mechanicsmanagerimp.cpp
 * actorAttacked 1509-1558: such a collateral hit starts no fight (its shooter does not fight it), and commitCrime counts
 * the player's alone. Read, not copied. Its sheet is its live record's (the record's health, fatigue and magicka) and the
 * health it loses goes onto that record, its death down the scripts' death path (the body a fight leaves), both through
 * the actor records' hooks (aw_mwhost.c sets them; NULL, as without actor records: the shot stops there and hurts nobody,
 * the engine before this fix). Not shown yet: its hit recovery or knockdown, which only a fight slot plays.
 * ACTOR-SHOT-HITS-NON-TARGETS-70: an actor's shot now flies through an actor it does not fight (shot_passes), as the
 * original's does; this path is the earlier rule's, kept selectable (dbg combat shotpass off). */
int (*aw_combat_bystander_sheet)(struct edict_s *e,aw_fighter_t *out);
int (*aw_combat_bystander_hurt)(struct edict_s *e,float loss);
static unsigned long shots_bystander_hits,shots_bystander_deaths;
static void shot_hit_bystander(slot_t *s,edict_t *t,float strength,const unsigned char chop[2]) {
    aw_swing_t out;aw_fighter_t victim,before,after;edict_t *p=player();aw_item_t rnd;aw_actor_t *a;float loss;
    shots_bystander++;
    if(!aw_combat_bystander_sheet || !aw_combat_bystander_hurt || !aw_combat_bystander_sheet(t,&victim) || victim.dead ||
       !(victim.health>0)){shots_missed++;return;}
    victim.aware=1;                                    /* an unaware victim is the player's shot alone (projectileHit) */
    shot_swing(&s->f,chop,s->e,-1,&victim,t,strength,&before,&out);
    shot_launcher_broke(s,&out);
    if(aw_combat_attacked)aw_combat_attacked(t);      /* GetAttacked: struck by an actor it does not fight (onHit) */
    if(p && original_distance(s->e,p)<1024)swing_sounds(&out,&victim,0,0);
    if(readout.value || aw_combat_table)print_swing(s->f.name,victim.name,0,s->f.creature==1,&out);
    if(out.outcome==AW_HIT_MISS || out.outcome==AW_HIT_BLOCKED){shots_missed++;return;}
    shots_bystander_hits++;
    if(s->ammo_item>=0 && AW_ActorItem(s->ammo_item,&rnd) && rnd.enchant==AW_ACTOR_NONE &&
       AW_CombatRoll100(&rng)<SHOT_STORE_CHANCE && (a=AW_MwscriptActorOf(t,NULL))!=NULL && AW_ActorAddItem(a,s->ammo_item,1))
        shots_kept++;
    /* ENCHANTING-61: the round's Cast When Strikes, before the shot's loss reaches the record (its health is the one
     * before the shot until aw_combat_bystander_hurt below); an enchantment that killed it leaves no sheet to read */
    if(shot_charm(s->e,t,NULL,NULL) && !aw_combat_bystander_sheet(t,&after)){
        shots_bystander_deaths++;voice(t,AW_VOICE_DEATH);
        if(readout.value)Con_Printf("Combat: %s is dead\n",victim.name);
        return;
    }
    loss=before.health-victim.health;
    if(out.no_effect || !(loss>0))return;
    if(aw_combat_bystander_hurt(t,loss)>0){
        shots_bystander_deaths++;voice(t,AW_VOICE_DEATH);
        if(readout.value)Con_Printf("Combat: %s is dead\n",victim.name);
    }else voice(t,AW_VOICE_HIT);
}
/* ---- PLAYER-RANGED-SHOT-MISSING-70: the player's own shot ----
 * The original (OpenMW 0.53, read, not copied): mwmechanics/character.cpp updateWeaponState 1319-1329 (no round of the
 * weapon's kind in the ammunition slot: the attack is cancelled, with no message), the draw's bowPull / crossbowPull and
 * the release's bowShoot / crossbowShoot (a thrown weapon: Weapon Swish); mwrender/weaponanimation.cpp releaseArrow
 * 102-173 (the round leaves from the head along the view: the player's, at fProjectileMinSpeed .. fProjectileMaxSpeed by
 * the draw, the attack strength; one round off the slot, a thrown weapon one off its own stack); mwworld/
 * projectilemanager.cpp (the flight, falling at GravityUnits x 0.1, the first body it collides with); mwmechanics/
 * combat.cpp projectileHit 224-314 (the hit chance by Marksman, the weapon's and the round's chop by the draw, armour;
 * Marksman's skill use on a hit); mechanicsmanagerimp.cpp actorAttacked (a struck actor fights the player, an NPC's
 * assault a crime). The round comes from the inventory (aw_inventory.c AW_InventoryRoundsBind sets both hooks, the
 * ammunition slot's item for a bow or crossbow and the right hand's own stack for a thrown weapon; NULL: no round). The
 * two hooks, aw_combat_player_round and aw_combat_player_spend_round, are defined once, above beside
 * aw_combat_player_ranged (INVENTORY-EQUIP-KINDS-NOT-YET-67). */
static unsigned long player_shots,player_shot_hits,player_no_round,player_rounds_kept;
/* GYM-MARKSMAN-STATION-74 (STATS-GYM-73): the stats gym's shot observer (aw_gym.c sets it while its shooting runs or its
 * log is on; NULL: none, one pointer test a shot): the player's shot at its moments. EVENT 0: loosed (player_shoot, the
 * round spent, the shot in flight; T NULL, A the player's sheet). 1: it struck an actor in a fight and its hit was rolled
 * (player_shot_hit, OUT the outcome, before its skill use; A the player's sheet, V the target's after it). 2: it stopped
 * without a roll (the world, an object, a body, an actor that could not be fought; T what it met; OUT, A and V NULL). A
 * shot cleared in flight (far away, its shooter gone) has no end. Not in aw_combat.h (the CHIM world's key). */
void (*aw_combat_shot_seen)(struct edict_s *p,struct edict_s *t,int event,float strength,const aw_swing_t *out,
                            const aw_fighter_t *a,const aw_fighter_t *v);
static void shot_stray(edict_t *p,edict_t *t,float strength) {
    shots_missed++;
    if(aw_combat_shot_seen)aw_combat_shot_seen(p,t && !t->free?t:NULL,2,strength,NULL,NULL,NULL);
}
static void player_shoot(edict_t *p) {
    unsigned char chop[2]={0,0},normal;int i,enchanted=0,count=0;vec3_t from,f,r,u;float speed,strength;
    char round[SHOT_ROUND_ID],charm[SHOT_ROUND_ID];
    /* DBG-VANISH-72: the vanished player looses no shot: no round spent, no sound, no fatigue (player_strike's blow too) */
    if(AW_Vanished(p)){vanish_blows++;return;}
    if(!aw_combat_player_round || !aw_combat_player_round(chop,&enchanted,&count) || count<1){
        player_no_round++;
        if(readout.value)Con_Printf("Combat: no round for the weapon in your hand: no shot\n");
        return;                                       /* the original cancels the attack, no message */
    }
    for(i=0;i<AW_PROJECTILES && shots[i].used;i++);
    if(i==AW_PROJECTILES)return;                      /* the pool is full: no shot this time */
    /* PLAYER-SHOT-ROUND-NOT-KEPT-70: the round's id before it is spent (the stack's last one empties the slot); an
     * enchanted round is never kept (projectileHit 299: only a round whose enchantment did not strike) */
    round[0]=0;
    if(!enchanted && aw_combat_player_round_id && !aw_combat_player_round_id(round,(int)sizeof(round)))round[0]=0;
    round[sizeof(round)-1]=0;
    /* ENCHANTING-61: an enchanted round's id, for its Cast When Strikes at the hit (asked only when something casts it) */
    charm[0]=0;
    if(enchanted && aw_combat_shot_enchant && aw_combat_player_round_id && !aw_combat_player_round_id(charm,(int)sizeof(charm)))
        charm[0]=0;
    charm[sizeof(charm)-1]=0;
    /* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: ordinary only when his launcher and his round both are (shot_normal; a
     * thrown weapon is both), read before the round is spent (the stack's last one empties its slot) */
    normal=(unsigned char)((!aw_combat_player_weapon_normal || aw_combat_player_weapon_normal()) &&
                           (!aw_combat_player_round_normal || aw_combat_player_round_normal()));
    if(aw_combat_player_spend_round && !aw_combat_player_spend_round())return;
    strength=player_strength();
    VectorAdd(p->v.origin,p->v.view_ofs,from);
    AngleVectors(p->v.v_angle,f,r,u);
    speed=shot_speed(you.weapon,strength)*SCALE;        /* by the draw; a thrown weapon its own (FLIGHT-NUMBERS-69) */
    memset(&shots[i],0,sizeof(shots[i]));
    shots[i].used=1;shots[i].player=1;shots[i].strength=strength;shots[i].born=(float)sv.time;shots[i].from=p;
    shots[i].chop[0]=chop[0];shots[i].chop[1]=chop[1];memcpy(shots[i].round,round,sizeof(round));
    memcpy(shots[i].charm,charm,sizeof(charm));shots[i].item=-1;shots[i].launcher=shots[i].ammo=-1;shots[i].normal=normal;
    VectorCopy(from,shots[i].pos);VectorScale(f,speed,shots[i].vel);
    if(!((int)p->v.flags&FL_GODMODE))   /* god mode: attacks are free, as a blow */
        you.fatigue-=AW_CombatAttackFatigue(&aw_combat_settings,&you,strength);
    totals.player_swings++;player_shots++;shots_fired++;
    if(aw_combat_shot_seen)aw_combat_shot_seen(p,NULL,0,strength,NULL,&you,NULL);   /* GYM-MARKSMAN-STATION-74 */
    shot_sound(p,you.weapon,1);
    you_store(p);
    if(readout.value)Con_Printf("You shoot (%d left)\n",count-1);
}
/* the player's shot reaches edict T: an actor is struck as by the player's blow (a resident not fighting starts its
 * fight, the assault is a crime), by the shot's rule; anything else stops it. ROUND: the shot's round id ("" none).
 * PLAYER-SHOT-ROUND-NOT-KEPT-70: a round that is not enchanted turns up in the struck actor's inventory in
 * fProjectileThrownStoreChance of the hits, the masters' 25 (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp
 * projectileHit 295-309: any victim but the player, a hit, the enchantment not applied; read, not copied), as the
 * round of an actor's shot (shot_hit_actor). It never did for the player's own shots. */
static void player_shot_hit(edict_t *p,edict_t *t,float strength,const unsigned char chop[2],const char *round) {
    slot_t *s;char id[32];aw_fighter_t sheet,victim_before,you_before;aw_swing_t out;int mapped,charm_dead=0;unsigned char aware;
    if(!t || t==sv.edicts || t==p || t->free){shot_stray(p,t,strength);return;}
    /* DBG-VANISH-72: a round the player loosed before vanish lands harmlessly: no hit, no fight, no assault */
    if(AW_Vanished(p)){shots_missed++;vanish_blows++;return;}
    if(!(s=slot_of(t))){
        eval_t *v=GetEdictFieldValue(t,"aw_source_id");
        if(strcmp(pr_strings+t->v.classname,"aw_npc") || !v || !v->string || !*(pr_strings+v->string)){shot_stray(p,t,strength);return;}
        strncpy(id,pr_strings+v->string,sizeof(id)-1);id[sizeof(id)-1]=0;
        aware=opening_aware(t);                      /* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69, as the player's blow */
        if(aw_combat_assault)aw_combat_assault(t);   /* CRIME-59, as the player's blow */
        if(aw_combat_attacked)aw_combat_attacked(t);
        if((s=slot_of(t))!=NULL)s->f.aware=aware;
        else if(!AW_CombatActorLoad(id,&sheet)){shot_stray(p,t,strength);return;}
        else{sheet.aware=aware;AW_CombatEngageCause("the player's shot");
             if(!AW_CombatEngage(t,&sheet,NULL)){shot_stray(p,t,strength);return;}s=slot_of(t);if(s)s->f.aware=aware;}
    }
    if(!s || s->f.dead || s->state==S_DEAD){shot_stray(p,t,strength);return;}
    enemy=t;enemy_until=(float)sv.time+aw_combat_settings.fNPCHealthBarTime;
    if(aw_combat_pc_hit)aw_combat_pc_hit(t);         /* OnPCHitMe */
    hit_attempt(p,t);                                 /* the action loop (v0.0.74): the hit attempt actors */
    if(aw_combat_hit_attempt)aw_combat_hit_attempt(p,t);   /* SUMMONED-CREATURES-62: the player's shot reached T */
    /* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: his launcher and his round as the shot left (player_shoot); the right hand
     * alone at the hit before */
    you.weapon_normal=(unsigned char)(you.weapon && (shot_now>=0?shot_normal(shot_now):
                                      !aw_combat_player_weapon_normal || aw_combat_player_weapon_normal()));
    you_before=you;
    shot_swing(&you,chop,p,you.weapon_normal,&s->f,t,strength,&victim_before,&out);
    if((int)p->v.flags&FL_GODMODE)AW_CombatGodAttacker(&you,&you_before,&out);
    if(aw_combat_shot_seen)aw_combat_shot_seen(p,t,1,strength,&out,&you,&s->f);   /* GYM-MARKSMAN-STATION-74 */
    hit_seen(p,t,"shot",&out);
    s->f.aware=1;cost.swings++;
    if(out.no_effect)resist_notice();
    mapped=swing_sounds(&out,&s->f,1,0);
    if(out.outcome==AW_HIT_MISS || out.outcome==AW_HIT_BLOCKED){totals.player_misses++;shots_missed++;}
    else{
        totals.player_hits++;player_shot_hits++;
        /* Weapon_SuccessfulHit (Marksman) on every shot past the hit chance, one of no effect too
         * (MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74; OpenMW 0.53 combat.cpp projectileHit 244-276: the use comes after the hit
         * roll and the resistance, 272; a shot is never blocked); it came only with a shot that had an effect */
        AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_MARKSMAN,0,1);
        if(!out.no_effect){
            if(out.outcome==AW_HIT_HEALTH)totals.dealt_health+=out.damage;else totals.dealt_fatigue+=out.damage;
            if(!mapped)sound(out.critical?SND_CRITICAL:SND_HEALTH);
        }
        if(round && round[0] && aw_combat_keep_round && AW_CombatRoll100(&rng)<SHOT_STORE_CHANCE &&
           aw_combat_keep_round(t,round))player_rounds_kept++;   /* PLAYER-SHOT-ROUND-NOT-KEPT-70 */
        charm_dead=shot_charm(p,t,&s->f,&victim_before);   /* ENCHANTING-61: the round's Cast When Strikes */
    }
    print_swing("You",s->f.name,0,0,&out);
    you_store(p);
    if(charm_dead){}   /* its death went through the spell's path (AW_CombatSpellHit: the fall, the crime, the count) */
    else if(victim_outcome(s,p,&out)){
        sound(SND_FALL);
        if(aw_combat_killed)aw_combat_killed(t);           /* CRIME-59: OpenMW actorKilled */
        if(aw_combat_player_kill)aw_combat_player_kill(t);
        if(!AW_CombatHostiles())ended(1);
    }
}
/* the slot a shot of S struck when it stopped on edict HIT: a fighter of another slot, alive; NULL otherwise (the world,
 * an object, a body, or an actor in no fight: shot_bystander) */
static slot_t *shot_victim(slot_t *s,edict_t *hit) {
    slot_t *v;
    if(!hit || hit==sv.edicts || hit==s->e || hit->free)return NULL;
    if((v=slot_of(hit))!=NULL && !v->f.dead && v->state!=S_DEAD)return v;
    return NULL;
}
/* SHOT-STRAY-ACTOR-NO-DAMAGE-70: HIT is an actor (a person or a creature, aw_actors.c IsActor) in no fight */
static int shot_bystander(slot_t *s,edict_t *hit) {
    const char *c;
    if(!hit || hit==sv.edicts || hit==s->e || hit->free || slot_of(hit) || !hit->v.classname)return 0;
    c=pr_strings+hit->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
/* ACTOR-SHOT-HITS-NON-TARGETS-70: HIT, the body a shot of slot S (loosed from FROM) met, is an actor it passes through:
 * not the one S fights (its target, the player when it fights the player) but the player, another fighter or a person or
 * creature in no fight. The original gives the projectile of a person or creature its shooter's combat targets as its
 * only valid targets and lets it fly through every other actor (OpenMW 0.53 apps/openmw/mwworld/projectilemanager.cpp
 * moveProjectiles 582-587, mwphysics/projectileconvexcallback.cpp addSingleResult 24-29, projectile.cpp isValidTarget
 * 108-120; read, not copied); the player's shots have no such list and strike any actor. The shot stopped at the first
 * body here, and since SHOT-STRAY-ACTOR-NO-DAMAGE-70 hurt a passer-by. dbg combat shotpass off (not saved): the earlier
 * rule. Decided for the project, 29 November 2026. */
#define SHOT_PASSES 4                 /* the actors one shot's frame passes through at most (a trace each) */
static int shot_pass_on=1;
static unsigned long shots_passed,shots_pass_ended;   /* dbg combat */
static int shot_passes(const slot_t *s,const edict_t *from,edict_t *hit,edict_t *p) {
    edict_t *target;const char *c;
    if(!shot_pass_on || !hit || hit==sv.edicts || hit->free || s->e!=from)return 0;
    target=s->target_num?(s->target_num<sv.num_edicts?EDICT_NUM(s->target_num):NULL):p;
    if(hit==target)return 0;
    if(hit==p || slot_of(hit))return 1;
    c=hit->v.classname?pr_strings+hit->v.classname:"";
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
/* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: HIT, what a shot stopped on, is an actor (the player P, a fighter, a person or a
 * creature, alive or dead), not the world, a wall or an object */
static int shot_on_actor(edict_t *p,edict_t *hit) {
    const char *c;
    if(!hit || hit==sv.edicts || hit->free)return 0;
    if(hit==p || slot_of(hit))return 1;
    c=hit->v.classname?pr_strings+hit->v.classname:"";
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
/* every shot in flight, once a frame: the move, one trace (more for an actor's shot through actors it passes), the
 * shaft */
static void shots_update(edict_t *p,float dt) {
    int i,k;vec3_t next,back;trace_t tr;
    for(i=0;i<AW_PROJECTILES;i++){
        if(!shots[i].used)continue;
        if(shots[i].from->free){shots[i].used=0;continue;}
        /* ACTOR-SHOT-FLIGHT-NUMBERS-69: no lifetime; one far from the player is cleared (periodicCleanup) */
        {vec3_t far;VectorSubtract(shots[i].pos,p->v.origin,far);
         if(DotProduct(far,far)>SHOT_FAR*SHOT_FAR){shots_far_cleared++;shots[i].used=0;continue;}}
        AW_CombatShotStep(shots[i].pos,shots[i].vel,SHOT_GRAVITY,dt,next);
        tr=SV_Move(shots[i].pos,vec3_origin,vec3_origin,next,MOVE_NORMAL,shots[i].from);
        cost.traces++;
        if(!shots[i].player){   /* ACTOR-SHOT-HITS-NON-TARGETS-70: on through the actors it does not fight */
            const slot_t *ss=&slots[shots[i].slot];int pass,crowded=0;
            for(pass=0;(tr.fraction<1 || tr.startsolid) && shot_passes(ss,shots[i].from,tr.ent,p);pass++){
                edict_t *through=tr.ent;vec3_t at;
                if(pass==SHOT_PASSES){crowded=1;break;}
                shots_passed++;VectorCopy(tr.endpos,at);
                tr=SV_Move(at,vec3_origin,vec3_origin,next,MOVE_NORMAL,through);
                cost.traces++;
            }
            if(crowded){shots_pass_ended++;shots_missed++;shots[i].used=0;continue;}   /* never on a body it passes */
        }
        if(tr.fraction<1 || tr.startsolid){
            /* ACTOR-SHOTS-ONLY-AT-PLAYER-69: the first body on its path is struck, the player or a fighter; a wall,
             * the ground or anything else stops it (OpenMW projectilemanager.cpp: the projectile's first collision) */
            slot_t *s=&slots[shots[i].slot],*v;
            shot_now=i;   /* ENCHANTING-61: its round for shot_charm */
            if(shots[i].player)player_shot_hit(p,tr.ent,shots[i].strength,shots[i].chop,shots[i].round);   /* PLAYER-RANGED-SHOT-MISSING-70 */
            else if(s->e!=shots[i].from)shots_missed++;    /* its fighter left the fight */
            else if(tr.ent==p)shot_hit(s,p,shots[i].strength,shots[i].chop);
            else if((v=shot_victim(s,tr.ent))!=NULL)shot_hit_actor(s,v,shots[i].strength,shots[i].chop);
            else if(shot_bystander(s,tr.ent))shot_hit_bystander(s,tr.ent,shots[i].strength,shots[i].chop);   /* SHOT-STRAY-ACTOR-NO-DAMAGE-70 */
            else shots_missed++;
            shot_now=-1;
            /* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: an enchanted round that met no actor casts where it stopped (OpenMW
             * 0.53 projectilemanager.cpp 624-630, combat.cpp projectileHit 293: its victim empty) */
            if(aw_combat_shot_enchant_at && (shots[i].charm[0] || shots[i].item>=0) && !shot_on_actor(p,tr.ent))
                aw_combat_shot_enchant_at(shots[i].from,tr.endpos,shots[i].charm,shots[i].item);
            shots[i].used=0;continue;
        }
        VectorCopy(next,shots[i].pos);
        /* the shaft: four points behind the head, along the flight, for one frame */
        {float len=(float)Length(shots[i].vel);if(len<1)len=1;
         for(k=0;k<4;k++){VectorMA(shots[i].pos,-2.5f*k/len,shots[i].vel,back);
                          (void)AW_FxParticles(back,1,0,NULL,0,.05f,k?110:200,k?80:200,k?50:200,0);}}
    }
}
static void shots_clear(void) {memset(shots,0,sizeof(shots));}
/* An actor's melee swing starts (AiCombat: the best attack, the swing's strength, then its cooldown at the swing's end).
 * CREATURE-ATTACK-PICTURE-DAMAGE-APART-69: a creature that attacks with its own attack1..N rolls the one among them it
 * plays, and its blow's type follows it (attack1 chop, attack2 slash, attack3 thrust: OpenMW 0.53 character.cpp 894-907,
 * 1083-1146); the picture rolled its own before, so a creature with two attack groups still dealt its third attack's
 * damage. The chase's swing and the ring's (ring_think) alike. */
/* The attack delay after S's swing, shot or cast (OpenMW 0.53 aicombat.cpp startAttackIfReady 697-699): the person's
 * fCombatDelayNPC, a creature's fCombatDelayCreature (isNpc: a creature of any kind, a bipedal one too), plus 0.01 x a
 * roll of 0..99, at most 0.9 more. Before v0.0.74 every fighter waited the person's delay. It is counted down in
 * reaction steps (delay_step). */
static float attack_delay(slot_t *s) {
    float base=s->f.creature && delay_creature>=0?delay_creature:aw_combat_settings.fCombatDelayNPC;
    float d=base+.01f*AW_CombatRoll100(&rng);
    if(s->f.creature)delays_creature++;else delays_npc++;
    return d>base+.9f?base+.9f:d;
}
/* COMBAT-ATTACK-DELAY-CUT-BY-THINK-74 (v0.0.74): S's attack delay counts down only at a reaction that finds it ready to
 * attack (its action in range and in sight) and able to start an attack, by the reaction time (AI_REACTION_TIME,
 * aitimer.hpp 9) at each such reaction, which then starts nothing (OpenMW 0.53 aicombat.cpp startAttackIfReady 662-702:
 * mReadyToAttack and readyToStartAttack, character.cpp 3034-3040: no hit recovery, a block allowed, the weapon out; the
 * hit recovery, the knockdown, the swing and the cast end the think before this). So the next attack waits at least one
 * reaction after the swing's end and the delay goes in reaction steps. Before, every think took its whole time since the
 * last think off it, the end of the swing included, and the next attack could follow at once. 1: no attack starts at
 * this reaction (the delay counted down, or still to run while the weapon is drawn or put away). */
static unsigned long delay_steps;
static int delay_step(slot_t *s) {
    if(s->cooldown<=0)return 0;
    if(AW_AnimKitDrawing(s->e) || s->stowing)return 1;   /* readyToStartAttack: the weapon not out yet */
    s->cooldown-=THINK_REACTION;delay_steps++;
    return 1;
}
static void melee_swing(slot_t *s) {
    int own=s->f.creature?AW_AnimKitOwnAttacks(s->e):0;
    if(own>0){s->attack=(unsigned char)(AW_CombatRoll100(&rng)%own);own_attack_swings++;}
    else s->attack=(unsigned char)AW_CombatBestAttack(&s->f,&rng);
    s->strength=AW_CombatRoll01(&rng);
    s->struck=0;s->shooting=0;swing_clock(s,s->f.weapon && s->f.speed>0?s->f.speed:1);
    voice(s->e,AW_VOICE_SWING);
    set_state(s,S_SWING,G_ATTACK);s->f.attacking=1;
}
/* STATS-GYM-73: the stats gym's sparring ring (aw_gym.c sets the hook only while a ring station runs; NULL: none, one
 * pointer test a think). The value for a fighter: 0 the fighter as ever; RING_HOLD it stands in its place facing its
 * target with none of its own choices (no flee, spell, shot, chase or swing): it takes the blows, and blocks by the
 * game's own roll when it carries a shield; RING_STRIKE it stands the same way and swings whenever its target is within
 * its reach and its cooldown is over. Everything else stays the game's: the hit recovery, the knockdown and the getting
 * up, the block, the swing's own rules; a miss's side step plays in place. Not in aw_combat.h (the CHIM world's key):
 * aw_gym.c declares it with the same two values (GYM_RING_HOLD, GYM_RING_STRIKE). */
#define RING_HOLD 1
#define RING_STRIKE 2
int (*aw_combat_ring)(struct edict_s *e);
static unsigned long ring_thinks,ring_swings;
static void ring_think(slot_t *s,edict_t *p,int ring,float dt) {
    float dz,gap,reach;
    ring_thinks++;s->f.moving=0;
    AW_PathIdle(&s->path,(int)s->e->v.origin[0],(int)s->e->v.origin[1]);
    face_player(s->e,p);
    if(s->state==S_SWING || s->state==S_CAST)return;     /* its blow and its end: per frame */
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): its bound items as outside the ring (the think below): equipped at once */
    if(s->worn_again && !s->were){s->worn_again=0;worn_bound(s);}
    if(s->weigh_again){s->weigh_again=0;if(!s->were)rerate(s,p);}
    if(s->state==S_FLEE || (s->state!=S_BLOCK && s->group!=G_IDLE))set_state(s,S_CHASE,G_IDLE);   /* a flee ends */
    if(ring!=RING_STRIKE)return;
    if(s->cooldown>0)s->cooldown-=dt;
    reach=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE;gap=gap_to(s->e,p,&dz);
    if(gap>reach || dz>reach || dz<-reach || s->cooldown>0 || AW_AnimKitDrawing(s->e))return;   /* it never steps in */
    melee_swing(s);ring_swings++;
}
/* MAGIC-PARALYZE-DOES-NOT-HOLD-72 (v0.0.74, reopened: the v0.0.72 fix held the player only): a Paralyze magnitude above 0
 * on a living fighter holds it where it stands. OpenMW 0.53 actors.cpp 1696: no AI package runs for a paralysed actor (no
 * chase, swing, shot, cast, block, dodge or flight); 1719-1720: its animation is not advanced (skipAnim), so a swing or
 * cast under way stops on its frame and its blow or release does not come; creaturestats.cpp 207 isParalyzed: the
 * magnitude above 0. The fight loop then stops its clock (state_time), its think and its frame; its held items follow its
 * hands; a death still plays (the dead are never held). When the effect ends the fighter goes on from that frame. The
 * effect sum is asked once a think interval, not every frame (hit_effects: never per frame); the blows on it are judged
 * as before (hit_effects f->paralyzed: no evasion, no block, a punch does health damage, combat.cpp 80, 331, 488). */
static unsigned long held_frames,held_starts;
static int paralysis_holds(slot_t *s) {
    if(s->state==S_DEAD || s->f.dead || s->passive || !aw_combat_effect_magnitude || !s->e || s->e->free){s->held=0;return 0;}
    if(sv.time>=s->held_at || s->held_at-sv.time>1){
        float every=think_interval.value<.05f?.05f:think_interval.value>.2f?.2f:think_interval.value;
        int was=s->held;
        s->held=aw_combat_effect_magnitude(s->e,AW_EFFECT_PARALYZE)>0;s->held_at=(float)sv.time+every;
        if(s->held && !was){held_starts++;if(readout.value)Con_Printf("Combat: %s is paralysed: held where it stands\n",s->f.name);}
        else if(!s->held && was && readout.value)Con_Printf("Combat: %s moves again (the Paralyze ended)\n",s->f.name);
    }
    return s->held;
}
/* ---- NPC-DRINK-POTIONS-74: a fighter drinks its potions. OpenMW 0.53 (read, not copied): aicombataction.cpp
 * prepareNextAction 162-249 (the potions weighed first, 178-189; a weapon or a spell takes over only by rating above,
 * 212-240; the potion's antiFlee rating the largest float, 187, so no flight that turn), ActionPotion 87-97 (no
 * animation; prepare consumes it) and aicombataction.hpp 66-81 (its cooldown 0.75 s, no attack); spellpriority.cpp
 * ratePotion 132-139; mwclass/actor.cpp consume 79-92 (one taken from the container, then cast on itself);
 * aicombat.cpp execute 205-210 (the next action prepared at the fighter's reaction, aitimer.hpp AI_REACTION_TIME 0.25 s, once
 * the action's cooldown ran out) and attack 249-258; execute 140-147 (no action for an actor that cannot move,
 * paralysed or knocked down); prepareNextAction 170-174 (a werewolf weighs nothing). ----
 * At each of its decisions (next_action, v0.0.74's action loop: a reaction once the last action's cooldown ran out,
 * no swing, shot, cast, hit, knock-down or flight under way; a paralysed fighter does not think), a fighter with a live
 * record that can move and is no werewolf weighs every potion it carries by ratePotion (aw_cast.h AW_SpellAiRatePotion:
 * its own state, no enemy); the best one over 0 is drunk unless the weapon in its hand against its enemy (weapon_rating)
 * or one of its spells rates above it in the same weighing. The drink: one leaves its record (AW_ActorRemoveItem: the
 * change list, which the saved game keeps), then the effects land on it as the player's drink lands them (aw_alchemy.c
 * through aw_combat_potion_drink: AW_MwscriptLand on Self, the effects' hit looks, the Drink sound at its place). For the
 * potion's cooldown it neither attacks nor casts nor decides to flee; then it weighs its next action again. The potions
 * are read once a fight (its record's list; each carried item that is no weapon, armour or clothing asked of the item
 * catalogue through aw_combat_potion_effects), again only when another hand changes its record's change list. No hook
 * (the native fixtures): nothing is read and nobody drinks. dbg combat potions off: the earlier rule (no drinking). The
 * hooks are aw_alchemy.c's (AW_AlchemyInit), declared here and there: aw_combat.h is keyed by the CHIM world stage. */
int (*aw_combat_potion_effects)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max);
int (*aw_combat_potion_drink)(struct edict_s *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n);
#define POTION_COOLDOWN .75f    /* ActionPotion::getActionCooldown (aicombataction.hpp 80) */
#define POTION_RANGE 600.0f     /* ActionPotion::getCombatRange (aicombataction.cpp 87-92), original units */
static int potions_on=1;         /* dbg combat potions on/off (not saved) */
static unsigned long potion_weighs,potion_drinks,potion_reads,potion_kinds,potion_left_out;
/* ---- NPC-USE-MAGIC-ITEMS-74: a fighter uses its enchanted items. OpenMW 0.53 (read, not copied): prepareNextAction
 * 190-198 (an item with an enchantment rated by rateMagicItem in the same loop as the potions, antiFlee the largest
 * float), spellpriority.cpp rateMagicItem 169-208, ActionEnchantedItem aicombataction.cpp 70-85 (selected, the spell
 * stance; its combat range suggestCombatRange 26-48 by the effects' ranges) and aicombataction.hpp 50-64 (cooldown
 * 0.75 s; an attack action: it closes to that range and casts with the spellcast group); spellcasting.cpp
 * CastSpell::cast(item) 221-313 (When Used: the charge less the caster's cost, nothing cast when short, 248-281; Cast
 * Once: one taken, 288-292; then Self on the caster, Touch on the target, Target as a bolt). ----
 * With its potions (next_action) a fighter weighs each Cast When Used and Cast Once item it carries against its enemy,
 * the player or, since v0.0.74's action loop, the actor it fights (aw_cast.h AW_SpellAiRateMagicItem: the enemy as
 * enemy_view gives it). The best item or potion is its next action unless its weapon or a spell rates above it; an item
 * is kept for its cooldown (0.75 s), the fighter closes to the item's range without swinging and casts it as it casts a
 * spell once it is in range and in sight (item_try: the spellcast group of the first effect's range, the hand glow and
 * cast sound, no magicka, no failure roll); at the release (item_release) the charge
 * is spent (or nothing is cast when it is short), a scroll leaves its record, and the effects are delivered as an
 * actor's spell (aw_cast.c through aw_combat_item_cast: Self on itself, Touch within reach, Target as a bolt). An NPC's
 * When Used item counts only worn: the record's equipped flag, and since the actor table marks no clothing equipped,
 * a clothing item it carries alone of its kind (rings: up to two) counts as worn (our rule where the table cannot
 * say; OpenMW equips clothing by value). Its Self effect still on it, or its Touch or Target effect on its enemy for
 * over 3 s more, keeps it unused (the active effects keep no item's identity: an item's effect of the same id counts).
 * The hooks are aw_cast.c's (AW_CastFrame), declared here and there; NULL in the fixtures but their own. dbg combat
 * items off: the earlier rule (no item used). */
int (*aw_combat_item_magic)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max,int *type,float *cost,float *full);
float (*aw_combat_item_charge)(const aw_actor_t *a,int item,float full,float set);   /* SET -1: read only */
int (*aw_combat_item_cast)(struct edict_s *caster,struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,
                           int n,int cost,float reach,int item);   /* ITEM its AITM row: the effects' own source */
#define ITEM_COOLDOWN .75f      /* ActionEnchantedItem::getActionCooldown (aicombataction.hpp 63) */
#define ENCHANT_SKILL_INDEX 9   /* the Enchant skill (getEffectiveEnchantmentCastCost) */
static int items_on=1;           /* dbg combat items on/off (not saved) */
static unsigned long item_reads,item_kinds,item_left_out,item_picks,item_casts,item_spent,item_scrolls;
/* item ROW (its catalogue row IT, EQUIPPED by the record; CLOTHING the count S carries of each clothing kind) into S */
static void item_read(slot_t *s,int row,const aw_item_t *it,int equipped,const int *clothing) {
    aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];int ne,type=-1,k;float ench_cost=0,full=0;
    item_reads++;
    if((ne=aw_combat_item_magic(row,e,m,AW_MADE_EFFECTS,&type,&ench_cost,&full))<=0)return;
    if(type!=AW_SPELL_AI_CAST_ONCE && type!=AW_SPELL_AI_WHEN_USED)return;   /* strikes and constant: never an action */
    if(s->nmitems>=(int)(sizeof(s->mi)/sizeof(*s->mi)) || s->nmi_effects+ne>(int)(sizeof(s->mi_e)/sizeof(*s->mi_e))){
        item_left_out++;return;}
    s->mi[s->nmitems].item=(short)row;s->mi[s->nmitems].first=s->nmi_effects;s->mi[s->nmitems].n=(unsigned char)ne;
    s->mi[s->nmitems].type=(unsigned char)type;s->mi[s->nmitems].cost=ench_cost;s->mi[s->nmitems].full=full;
    s->mi[s->nmitems].worn=(unsigned char)(s->f.creature!=0 || equipped ||
        (it->kind==AWK_CLOTHING && it->type<10 && clothing[it->type]<=(it->type==8?2:1)));
    for(k=0;k<ne;k++){
        s->mi_e[s->nmi_effects]=e[k];
        s->mi_m[s->nmi_effects].flags=m[k].flags|(AW_EffectHarmful(e[k].effect)?AW_MGEF_HARMFUL:0);
        s->mi_m[s->nmi_effects].base_cost=m[k].base_cost;
        s->nmi_effects++;
    }
    s->nmitems++;item_kinds++;
}
/* S's potions and magic items: what its record carries now; an enchanted item asked of the actor table's enchantments
 * (item_read), each other item that is no weapon, armour or clothing asked of the item catalogue */
static void potions_read(slot_t *s) {
    int items[CARRIED],counts[CARRIED],equipped[CARRIED],n,i,k,ne,clothing[10];aw_actor_t *live;aw_item_t it;
    aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];
    s->potions_cached=1;s->npotions=s->npot_effects=0;s->nmitems=s->nmi_effects=0;s->mitem=0;
    n=carried(s,&live,items,counts,equipped,CARRIED);
    s->potion_sig=record_sig(live);
    memset(clothing,0,sizeof(clothing));
    if(aw_combat_item_magic)
        for(i=0;i<n;i++)if(counts[i]>0 && AW_ActorItem(items[i],&it) && it.kind==AWK_CLOTHING && it.type<10)clothing[it.type]+=counts[i];
    for(i=0;i<n;i++){
        if(counts[i]<=0 || !AW_ActorItem(items[i],&it))continue;
        if(it.enchant!=AW_ACTOR_NONE && aw_combat_item_magic){   /* NPC-USE-MAGIC-ITEMS-74: no potion has an enchantment */
            if(it.kind>=AWK_WEAPON && it.kind<=AWK_OTHER)item_read(s,items[i],&it,equipped[i],clothing);
            continue;
        }
        if(it.kind!=AWK_OTHER || !aw_combat_potion_effects)continue;
        potion_reads++;
        if((ne=aw_combat_potion_effects(items[i],e,m,AW_MADE_EFFECTS))<=0)continue;
        if(s->npotions>=(int)(sizeof(s->pot)/sizeof(*s->pot)) ||
           s->npot_effects+ne>(int)(sizeof(s->pot_e)/sizeof(*s->pot_e))){potion_left_out++;continue;}
        s->pot[s->npotions].item=(short)items[i];s->pot[s->npotions].count=(short)(counts[i]<32767?counts[i]:32767);
        s->pot[s->npotions].first=s->npot_effects;s->pot[s->npotions].n=(unsigned char)ne;
        for(k=0;k<ne;k++){
            s->pot_e[s->npot_effects]=e[k];
            /* the hardcoded harmful flag the data lacks, as cache_spells */
            s->pot_m[s->npot_effects].flags=m[k].flags|(AW_EffectHarmful(e[k].effect)?AW_MGEF_HARMFUL:0);
            s->pot_m[s->npot_effects].base_cost=m[k].base_cost;
            s->npot_effects++;
        }
        s->npotions++;potion_kinds++;
    }
}
/* the cached effects of potion K of S as the rules and the landing take them */
static int potion_effects(const slot_t *s,int k,aw_spell_effect_t *e,aw_mgef_t *m) {
    int i,ne=s->pot[k].n;
    for(i=0;i<ne;i++){
        e[i]=s->pot_e[s->pot[k].first+i];memset(&m[i],0,sizeof(m[i]));
        m[i].flags=s->pot_m[s->pot[k].first+i].flags;m[i].base_cost=s->pot_m[s->pot[k].first+i].base_cost;
    }
    return ne;
}
/* ratePotion's view of S (rateEffect with no enemy): its health, fatigue and magicka, its need for magicka (a spell it
 * knows costs more than it has, less than its full magicka: getRestoreMagickaPriority), its load against its capacity,
 * the effects on it; the masters' fAIMagicSpellMult 3, fAIRangeMagicSpellMult 5, fCombatInvisoMult */
static void potion_rater(slot_t *s,aw_actor_t *a,aw_spell_ai_t *c,spell_ctx_t *ctx) {
    int i;float cost_mult=AW_DialwinEffectCostMult();
    memset(c,0,sizeof(*c));ctx->self=a;ctx->enemy_ref=AW_ACTOR_PLAYER_REF;   /* no enemy is asked about */
    c->npc=!s->f.creature;
    c->health=s->f.health;c->health_max=s->f.health_max;c->fatigue=s->f.fatigue;c->fatigue_max=s->f.fatigue_max;
    for(i=0;i<27;i++)c->skills[i]=AW_ActorStat(a,AWA_SKILL+i);
    c->underwater=AW_AmbientInWater(s->e->v.origin);
    c->has=ai_has;c->active=ai_active;c->dispel=ai_dispel;c->ctx=ctx;   /* no resistance: no enemy */
    c->magicka=AW_ActorStat(a,AWA_MAGICKA);c->magicka_max=a->dyn_base[1];
    if(!s->spells_cached)cache_spells(s,a);
    for(i=0;i<s->nspells;i++)if((float)s->sp[i].cost>c->magicka && (float)s->sp[i].cost<c->magicka_max){c->magicka_need=2;break;}
    c->inventory=c->npc;
    c->encumbrance=ai_has(ctx,0,AW_EFFECT_BURDEN)-ai_has(ctx,0,AW_EFFECT_FEATHER);if(c->encumbrance<0)c->encumbrance=0;
    c->capacity=AW_ActorStat(a,AWA_ATTRIBUTE+0)*5;   /* Strength x fEncumbranceStrMult (5 in the masters) */
    c->spell_mult=3;c->range_spell_mult=5;c->effect_cost_mult=cost_mult>0?cost_mult:.5f;
    c->inviso_mult=aw_combat_settings.fCombatInvisoMult>0?aw_combat_settings.fCombatInvisoMult:.2f;
}
/* the weapon in S's hand against FOE (rateWeapon; hand to hand and a creature's own attacks 0) */
static float weapon_rating(const slot_t *s,const aw_fighter_t *foe) {
    float strength,condition;
    if(!s->f.weapon || s->f.creature==1)return 0;
    strength=aw_combat_settings.fDamageStrengthBase+aw_combat_settings.fDamageStrengthMult*s->f.attributes[AW_STR]*.1f;
    condition=s->f.weapon_health_max>0?s->f.weapon_health/s->f.weapon_health_max:1;
    return AW_SpellAiRateWeapon(s->f.damage,strength,condition,(float)AW_CombatHitChance(&aw_combat_settings,&s->f,foe),
                                s->f.speed>0?s->f.speed:1,s->f.skills[s->f.weapon_skill<27?s->f.weapon_skill:AW_SK_H2H],
                                aw_combat_ai.fAIMeleeWeaponMult>0?aw_combat_ai.fAIMeleeWeaponMult:2);
}
/* NPC-USE-MAGIC-ITEMS-74: the cached effects of magic item K of S as the rules and the delivery take them */
static int item_effects(const slot_t *s,int k,aw_spell_effect_t *e,aw_mgef_t *m) {
    int i,ne=s->mi[k].n;
    for(i=0;i<ne;i++){
        e[i]=s->mi_e[s->mi[k].first+i];memset(&m[i],0,sizeof(m[i]));
        m[i].flags=s->mi_m[s->mi[k].first+i].flags;m[i].base_cost=s->mi_m[s->mi[k].first+i].base_cost;
    }
    return ne;
}
/* the charge of S's When Used item K now (its record's, kept by the actor's reference and the item's row; its whole
 * charge without a hook) and what one use costs it (getEffectiveEnchantmentCastCost by its Enchant skill) */
static float item_charge(const slot_t *s,aw_actor_t *a,int k,int *use) {
    *use=AW_CastItemCost(s->mi[k].cost,AW_ActorStat(a,AWA_SKILL+ENCHANT_SKILL_INDEX));
    return aw_combat_item_charge?aw_combat_item_charge(a,s->mi[k].item,s->mi[k].full,-1):s->mi[k].full;
}
/* 1 when one of FX's N active effects is EFFECT from a used or striking item (no worn item's constant one) lasting over
 * OVER seconds more (isSpellActive and getSpellDuration by the item's id: the effects keep no item's identity) */
static int item_effect_on(const aw_effect_info_t *fx,int n,int effect,float over) {
    int i;
    for(i=0;i<n;i++)
        if(fx[i].effect==effect && fx[i].source>=AW_EFFECT_SOURCE_ITEM && fx[i].source<AW_EFFECT_SOURCE_CONSTANT &&
           fx[i].left>over)return 1;
    return 0;
}
/* the best of S's magic items against its enemy P that rates above TOP (raised to its rating), -1 none: rateMagicItem's
 * view is ratePotion's view of S (SELF) with the enemy as enemy_view gives it (since v0.0.74's action loop the player or
 * the actor it fights; before, the player only) */
static int item_weigh(slot_t *s,aw_actor_t *a,edict_t *p,const aw_spell_ai_t *self,float *top) {
    aw_effect_info_t mine[AW_EFFECTS_MAX-AW_EFFECTS_PLAYER],theirs[AW_EFFECTS_PLAYER];   /* S is never the player */
    aw_spell_ai_t c=*self;aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];
    int k,i,ne,best=-1,nm,nt,use;float r;spell_ctx_t *ctx=(spell_ctx_t *)c.ctx;
    enemy_view(s,p,&c,ctx);
    nm=AW_EffectsList(a->reference,mine,AW_EFFECTS_MAX-AW_EFFECTS_PLAYER);
    nt=ctx->enemy_ref?AW_EffectsList(ctx->enemy_ref,theirs,AW_EFFECTS_PLAYER):0;
    for(k=0;k<s->nmitems;k++){
        int self_active=0,enemy_lasts=0,charged=1;
        ne=item_effects(s,k,e,m);
        for(i=0;i<ne;i++){
            if(e[i].range==AW_RANGE_SELF){if(item_effect_on(mine,nm,e[i].effect,0))self_active=1;}
            else if(item_effect_on(theirs,nt,e[i].effect,3))enemy_lasts=1;
        }
        if(s->mi[k].type==AW_SPELL_AI_WHEN_USED)charged=item_charge(s,a,k,&use)>=(float)use;
        r=AW_SpellAiRateMagicItem(&c,s->mi[k].type,e,m,ne,self_active,enemy_lasts,s->mi[k].worn,charged);
        if(r>*top){*top=r;best=k;}
    }
    return best;
}
/* S's next action is its magic item K (rating TOP over OTHER): kept for the action's cooldown (next_action), cast from
 * its range (ActionEnchantedItem::getCombatRange, suggestCombatRange) */
static void item_choose(slot_t *s,int k,float top,float other) {
    aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];int ne=item_effects(s,k,e,m);
    s->mitem=(unsigned char)(k+1);item_picks++;
    s->mitem_range=AW_SpellAiCombatRange(AW_CastRanges(e,ne),aw_combat_settings.fCombatDistance,
                                         aw_combat_settings.fHandToHandReach)*SCALE;
    if(readout.value){
        char id[32];
        if(!AW_ActorItemId(s->mi[k].item,id,sizeof(id)))id[0]=0;
        Con_Printf("Combat: %s takes up %s (%s, rating %.1f, its best other action %.1f; it casts from %.0f)\n",s->f.name,
                   id[0]?id:"a magic item",s->mi[k].type==AW_SPELL_AI_CAST_ONCE?"cast once":"when used",(double)top,
                   (double)other,(double)(s->mitem_range/SCALE));
    }
}
/* the cast of S's chosen item at its enemy, at a reaction that found the enemy within the item's range and in sight
 * (action_turn; as a spell's: the spellcast group of the first effect's range, the hand glow and cast sound; no
 * magicka, no roll). 1 when it started. */
static int item_try(slot_t *s) {
    static const char *const variant[3]={"self","touch","target"};
    int k=s->mitem-1,range;float r;const aw_spell_effect_t *e0;
    if(!items_on || k<0 || k>=s->nmitems || s->cooldown>0)return 0;
    AW_PathIdle(&s->path,(int)s->e->v.origin[0],(int)s->e->v.origin[1]);
    e0=&s->mi_e[s->mi[k].first];
    range=e0->range<=AW_RANGE_TARGET?(int)e0->range:AW_RANGE_TARGET;
    r=AW_AnimKitCast(s->e,variant[range]);
    s->cast_release=r>=0 && r<3?r:CAST_FALLBACK;s->cast_end=s->cast_release+CAST_TAIL;s->cast_left=0;
    s->cast_look=AW_MagicCastLookStart(NUM_FOR_EDICT(s->e),e0->effect,range,0);
    set_state(s,S_CAST,r>=0?G_IDLE:G_CAST);s->f.attacking=1;s->casting_item=1;
    if(aw_combat_invisibility_break)aw_combat_invisibility_break(s->e,"a magic item used");   /* INVISIBILITY-NEVER-BROKEN-75 */
    voice(s->e,AW_VOICE_SWING);
    if(readout.value){
        char id[32];
        if(!AW_ActorItemId(s->mi[k].item,id,sizeof(id)))id[0]=0;
        Con_Printf("Combat: %s casts %s\n",s->f.name,id[0]?id:"a magic item");
    }
    return 1;
}
/* the release of S's item cast (CastSpell::cast(item)): a When Used item's charge less its cost, nothing cast when it
 * is short; a scroll leaves its record; then the effects as an actor's spell (aw_combat_item_cast) */
static void item_release(slot_t *s) {
    aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];
    int k=s->mitem-1,ne=0,use=0,sent=-1;float now=0,left=0;const char *why=NULL;
    s->cast_left=1;s->casting_item=0;s->mitem=0;
    if(!a || k<0 || k>=s->nmitems)why="its item is gone";
    else if(s->target_num && !cast_target(s))why="has no target left";   /* never the player instead */
    else{
        ne=item_effects(s,k,e,m);
        if(s->mi[k].type==AW_SPELL_AI_WHEN_USED){
            now=item_charge(s,a,k,&use);
            if((left=AW_CastItemCharge(now,use))<0){item_spent++;why="has too little charge";}
            else if(aw_combat_item_charge)aw_combat_item_charge(a,s->mi[k].item,s->mi[k].full,left);
        }else{
            use=AW_CastItemCost(s->mi[k].cost,AW_ActorStat(a,AWA_SKILL+ENCHANT_SKILL_INDEX));
            if(AW_ActorRemoveItem(a,s->mi[k].item,1)<1){s->potions_cached=0;why="is no longer carried";}
            else{item_scrolls++;s->potions_cached=0;}   /* a scroll is gone: what it carries is read again */
        }
        if(!why){
            sent=aw_combat_item_cast?aw_combat_item_cast(s->e,cast_target(s),e,m,ne,use,
                                                         AW_CombatReach(&aw_combat_settings,&s->f)*SCALE,s->mi[k].item):-1;
            item_casts++;
        }
    }
    if(readout.value){
        char id[32];
        if(k<0 || k>=s->nmitems || !AW_ActorItemId(s->mi[k].item,id,sizeof(id)))id[0]=0;
        if(why)Con_Printf("Combat: %s's %s %s: nothing is cast\n",s->f.name,id[0]?id:"magic item",why);
        else if(s->mi[k].type==AW_SPELL_AI_WHEN_USED)
            Con_Printf("Combat: %s's %s is cast (charge %.1f -> %.1f, a use costs %d)\n",s->f.name,id[0]?id:"magic item",
                       (double)now,(double)left,use);
        else Con_Printf("Combat: %s's %s is cast and used up\n",s->f.name,id[0]?id:"scroll");
    }
    if(s->cast_look){AW_MagicCastLookRelease(s->cast_look,sent>=0);s->cast_look=0;}
}
/* S drinks its potion BEST (ActionPotion::prepare, mwclass/actor.cpp consume: one leaves its record first, then it
 * lands), its rating TOP over OTHER (the weapon in its hand); 1 when drunk, 0 when it is no longer carried */
static int potion_drink(slot_t *s,aw_actor_t *a,int best,float top,float other) {
    aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];int ne,landed;
    if(AW_ActorRemoveItem(a,s->pot[best].item,1)<1){s->potions_cached=0;return 0;}   /* gone: read again next time */
    s->pot[best].count--;s->potion_sig=record_sig(a);
    /* INVISIBILITY-NEVER-BROKEN-75: the drink ends its Invisibility, the potion's own effects land after it */
    if(aw_combat_invisibility_break)aw_combat_invisibility_break(s->e,"a potion drunk");
    ne=potion_effects(s,best,e,m);
    landed=aw_combat_potion_drink?aw_combat_potion_drink(s->e,e,m,ne):-1;
    potion_drinks++;
    if(readout.value){
        char id[32];   /* the readout's name only: one read while the readout is on */
        if(!AW_ActorItemId(s->pot[best].item,id,sizeof(id)))id[0]=0;
        Con_Printf("Combat: %s drinks %s (rating %.1f, its best other action %.1f; health %ld/%ld; %d of %d effects "
                   "landed; %d left)\n",s->f.name,id[0]?id:"a potion",(double)top,(double)other,(long)s->f.health,
                   (long)s->f.health_max,landed,ne,(int)s->pot[best].count);
    }
    return 1;
}
/* ---- The action loop (v0.0.74). OpenMW 0.53 (read, not copied): aicombat.cpp execute 149-210
 * (the sight through updateLOS 365-376, a test every 0.5 s; the move to the action's range, pathTo with the range as
 * its tolerance while in sight, else to the target itself, 153-165; a fighter in melee that had to come up keeps
 * closing to 64 units of the target's bounds, 167-180; ready, it turns to its target first and nothing more happens
 * until it faces it, 185-197, rotateActorOnAxis 500-509: within 3 degrees, 0.5 for a ranged action; the action's
 * cooldown runs down, 205; the reaction, 207-208, aitimer.hpp AI_REACTION_TIME 0.25 s and AiReactionTimer's 0.1 s
 * deviation, components/misc/timer.hpp), attack 245-305 (no new action while the last one's cooldown runs, 251-252;
 * ready to prepare, the next action is weighed and its cooldown set, 254-258; a flight starts with its voice, 269-275;
 * ready = an attacking action, the bounds within its range and in sight, 292-294; ready, its attack starts, 296-300,
 * else it must approach, 302-305); aicombataction.cpp prepareNextAction 162-249 (the potions and magic items, the
 * weapons, then the spells, each taking over only by rating above all before it; the flight weighed last against the
 * winner's antiFlee rating), the ranges 26-153 and aicombataction.hpp 24-100 (the cooldowns: a flight 3 s, an item or
 * a potion 0.75 s, a weapon or a spell none; a potion and a flight are no attack); steering.cpp smoothTurn 16-37 and
 * steering.hpp getAngularVelocity 17-24 (15 degrees a frame at 60 frames, 900 a second, times the actor's top speed
 * over 200 above it; settings-default.cfg "smooth movement = false" leaves the limit whole). ----
 * One decision per reaction: at a reaction (every 0.15 to 0.35 s) a fighter ready for its next action (S_CHASE or
 * S_BLOCK) whose last action's cooldown ran out weighs everything at once against its enemy, the player or the actor it
 * fights (enemy_view): its potions and magic items, the weapon in its hand, its spells, the flight. A potion is drunk
 * there; an item, a spell or the weapon is its action until the next decision: it starts at a reaction that finds the
 * enemy within the action's range and in sight (its swing, shot or cast; never a swing for a spell or item out of range:
 * it closes in to that range), a fighter in melee that had to close in keeps on to 64 units of the bounds, and a ready
 * fighter faces its enemy before its next reaction. Between the decisions it turns at its own rate every frame
 * (turn_frame), no longer snapped round at each think. Before, the spells were weighed once a second against the player
 * only, the potions and items each reaction on their own clock, the flight at every think; the melee swing had no sight
 * test and the cast and shot traced at every think. */
#define REACTION_DEVIATION .1f     /* AiReactionTimer::sDeviation (aitimer.hpp 14) */
#define SIGHT_EVERY .5f            /* AiCombat::updateLOS losUpdateDuration (aicombat.cpp 368) */
#define FLEE_COOLDOWN 3.0f         /* ActionFlee::getActionCooldown (aicombataction.hpp 30) */
#define CLOSE_GAP 64.0f            /* execute 170: the melee closing, original units between the bounds */
#define TURN_RATE 900.0f           /* getAngularVelocity: degrees a second at a top speed up to 200 */
static unsigned long act_weighs,act_kinds[ACT_KINDS],sight_tests,sight_blocked,turn_waits,turn_limited,closing_steps,
                     out_of_range;
/* the time to the next reaction: THINK_REACTION (the reaction time of aitimer.hpp) +- REACTION_DEVIATION, uniform
 * (Misc::Rng::deviate) */
static float reaction_time(void) {
    react_seed=(react_seed*1103515245UL+12345UL)&0x7fffffffUL;
    return THINK_REACTION+((float)(react_seed>>16)/32767.0f*2-1)*REACTION_DEVIATION;
}
/* updateLOS: S sees its target P (a line through the world from 3/4 of its height to the player's eyes or the actor's
 * middle, as the shots and the casts traced it), tested every SIGHT_EVERY seconds and kept between */
static void sight_update(slot_t *s,edict_t *p) {
    trace_t tr;vec3_t from,to;
    if(sv.time<s->sight_at)return;
    s->sight_at=(float)sv.time+SIGHT_EVERY;
    VectorCopy(s->e->v.origin,from);from[2]+=s->e->v.mins[2]+(s->e->v.maxs[2]-s->e->v.mins[2])*.75f;
    if(s->target_num)shot_aim_point(p,to);   /* an actor: the point the shot flies at (its body's middle) */
    else{VectorCopy(p->v.origin,to);to[2]+=p->v.view_ofs[2]>1?p->v.view_ofs[2]:22;}
    tr=SV_Move(from,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,s->e);
    s->sight=(unsigned char)(tr.fraction>=1 && !tr.startsolid);
    sight_tests++;if(!s->sight)sight_blocked++;
}
/* getCombatRange's isRanged: a bow, crossbow or thrown weapon; a spell or item with a Target or Self effect */
static int action_ranged(const slot_t *s) {
    if(s->act==ACT_SPELL || s->act==ACT_ITEM)return s->act_far;
    return s->act==ACT_WEAPON && AW_COMBAT_RANGED(s->f.weapon);
}
/* the chosen action's combat range in map units (getCombatRange): the weapon's reach (fCombatDistance x its reach,
 * fHandToHandReach without one) or fProjectileMaxSpeed for a shot; a spell's or item's by its effects' ranges
 * (suggestCombatRange); a potion's 600 */
static float action_range(const slot_t *s) {
    if(s->act==ACT_SPELL)return s->spell_range;
    if(s->act==ACT_ITEM)return s->mitem_range;
    if(s->act==ACT_POTION)return POTION_RANGE*SCALE;
    if(s->act==ACT_FLEE)return 0;
    return AW_COMBAT_RANGED(s->f.weapon)?AW_PROJECTILE_MAX_SPEED*SCALE:AW_CombatReach(&aw_combat_settings,&s->f)*SCALE;
}
/* attack 292-294: S is ready for its action against its target GAP away (the bounds) and DZ above its feet: an
 * attacking action (no potion, no flight), within its range, in sight; a melee blow also within its reach in height (a
 * flyer's 64 more: it strikes from above the player's eyes), a shot with a round left (AW_CombatShootNow) */
static int action_ready(const slot_t *s,float gap,float dz) {
    float up;
    if(!s->sight || s->act==ACT_POTION || s->act==ACT_FLEE || gap>action_range(s))return 0;
    if(s->act!=ACT_WEAPON)return 1;
    if(AW_COMBAT_RANGED(s->f.weapon))return AW_CombatShootNow(&s->f,s->ammo_left,gap/SCALE,1);
    up=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE+((AW_AmbientFlags(s->e)&AW_AMBIENT_FLYER)?64:0);
    return dz<up && dz>-up;
}
/* the yaw (angles[1]) that faces E to T: NIF characters face local +Y (bearing: facing = angles[1] + 90) */
static float yaw_to(const edict_t *e,const edict_t *t) {
    return (float)(Q_atan2(t->v.origin[1]-e->v.origin[1],t->v.origin[0]-e->v.origin[0])*180/M_PI)-90;
}
/* WANT less HAVE in degrees, within -180..180 */
static float yaw_off(float want,float have) {
    float d=want-have;
    return d-360.0f*(float)floor((d+180)/360);
}
/* rotateActorOnAxis: S faces its target T within 3 degrees, 0.5 for a ranged action */
static int facing(const slot_t *s,const edict_t *t) {
    float d=yaw_off(yaw_to(s->e,t),s->e->v.angles[1]);
    return (d<0?-d:d)<(action_ranged(s)?.5f:3.0f);
}
/* smoothTurn: S turns toward its target T this frame of DT seconds, at most TURN_RATE degrees a second times its top
 * speed over 200 when above it; on a way over the room's grid (TURN_ON 2, ARCHER-WAITS-UNDER-PLAYER-79) it turns the
 * way it walks, as the original's walker does */
static void turn_frame(slot_t *s,const edict_t *t,float dt) {
    float d=yaw_off(s->turn_on==2?s->path.heading*360.0f/AW_PATH_FAN-90:yaw_to(s->e,t),s->e->v.angles[1]),v=fighter_speed(s)/SCALE/200,limit=TURN_RATE*(v>1?v:1)*dt;
    if(d>limit){d=limit;turn_limited++;}
    else if(d<-limit){d=-limit;turn_limited++;}
    s->e->v.angles[1]=yaw_off(s->e->v.angles[1]+d,0);
    s->e->v.angles[0]=s->e->v.angles[2]=0;
}
/* makeFleeDecision (prepareNextAction 242-243) for S against P with the winner's antiFlee rating ANTI: 1 to flee, said */
static int flee_weighs(slot_t *s,edict_t *p,float anti) {
    float d=original_distance(s->e,p);
    /* ACTOR-MECHANICS-USE-STATS-66 row 16: the werewolf case, and a spell that is the best action rates against
     * fleeing by its own success chance (prepareNextAction: the masters' fAIMagicSpellMult 3, fAIRangeMagicSpellMult 5);
     * NPC-WEREWOLF-FIGHTS-ARMED-68: the enemy a werewolf is the player in that form or a character a script turned
     * (vanillaRateFlee 475-482: any NPC enemy in werewolf form) */
    float were=AW_CombatWerewolfFleeMod(&s->f,s->target_num?were_of(p):aw_move_werewolf,were_level,were_flee_mod);
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (vanillaRateFlee reads the modified Flee): the sheet's Flee with the
     * Demoralize, Rally and Turn Undead on the fighter now, at least 0 */
    aw_fighter_t flee_sheet;const aw_fighter_t *fl=&s->f;int mod[2];
    if(aw_combat_ai_effects && aw_combat_ai_effects(s->e,mod) && mod[1]){
        int v=AW_CombatAiSetting(s->f.flee,mod[1],1);
        flee_sheet=s->f;flee_sheet.flee=(unsigned char)(v>255?255:v);fl=&flee_sheet;ai_flee_reads++;
    }
    if(!AW_CombatFleeDecisionVs(&aw_combat_ai,fl,d,were,anti))return 0;
    totals.npc_flees++;
    if(readout.value)Con_Printf("Combat: %s flees (health %ld/%ld, Flee %ld, rating %ld over %ld)\n",s->f.name,
        (long)s->f.health,(long)s->f.health_max,(long)fl->flee,(long)AW_CombatFleeRatingVs(&aw_combat_ai,fl,d,were),
        (long)anti);
    return 1;
}
/* the readout names S's new action when it differs from its last one (a spell by its row): the weapon or a spell, its
 * rating over WEAPON, its range and the gap GAP now (out of range it closes in without swinging); a potion, an item and
 * a flight say themselves */
static void action_said(slot_t *s,float top,float weapon,float gap) {
    short key=(short)(s->act==ACT_SPELL?-2-s->spell:s->act);
    if(key==s->shown)return;
    s->shown=key;
    if(!readout.value || (s->act!=ACT_WEAPON && s->act!=ACT_SPELL))return;
    if(s->act==ACT_WEAPON){
        Con_Printf("Combat: %s's next action is its %s (rating %.1f; from %.0f, now %.0f away)\n",s->f.name,
                   s->f.weapon?"weapon":s->f.creature?"own attack":"fists",(double)weapon,
                   (double)(action_range(s)/SCALE),(double)(gap/SCALE));
    }else{
        char name[32];
        if(!AW_ActorSpellInfo(s->spell,NULL,name,sizeof(name),NULL))name[0]=0;
        Con_Printf("Combat: %s's next action is its spell %s (rating %.1f, its weapon %.1f; it casts from %.0f, now %.0f "
                   "away%s)\n",s->f.name,name[0]?name:"a spell",(double)top,(double)weapon,(double)(action_range(s)/SCALE),
                   (double)(gap/SCALE),gap>action_range(s)?": it closes in":"");
    }
}
/* prepareNextAction for S against its enemy P (the player or the actor it fights), GAP away: one weighing of its
 * potions and magic items (178-200), the weapon in its hand (202-229), its spells (231-240) and the flight (242-243),
 * each taking over only by rating above all before it; a werewolf weighs nothing (its claws, 170-174). The winner is
 * prepared (a potion drunk now, a flight started) and its cooldown set (attack 254-258); its kind returned. */
static int next_action(slot_t *s,edict_t *p,float gap) {
    aw_actor_t *a=NULL;aw_spell_ai_t c;spell_ctx_t ctx;aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];
    int k,potion=-1,item=-1,ne,drink,use_items,act=ACT_WEAPON,weighed=0;float r,top=0,item_top,weapon=0,anti;slot_t *foe_slot;
    s->spell=-1;s->mitem=0;act_weighs++;
    foe_slot=s->target_num?actor_target(s):NULL;
    if(!s->were){
        /* its potions and magic items: a live record that can move (no record, the playground's fighters: none) */
        drink=potions_on && aw_combat_potion_effects!=NULL;
        use_items=items_on && aw_combat_item_magic!=NULL;
        if((drink || use_items) && !AW_ActorStationary(s->e) && (a=AW_MwscriptActorOf(s->e,NULL))!=NULL){
            if(!s->potions_cached || record_sig(a)!=s->potion_sig)potions_read(s);
            if((drink && s->npotions>0) || (use_items && s->nmitems>0)){
                potion_weighs++;
                potion_rater(s,a,&c,&ctx);
                for(k=0;drink && k<s->npotions;k++){
                    if(s->pot[k].count<=0)continue;
                    ne=potion_effects(s,k,e,m);
                    r=AW_SpellAiRatePotion(&c,e,m,ne);
                    if(r>top){top=r;potion=k;}
                }
                item_top=top;
                if(use_items && s->nmitems>0 && (item=item_weigh(s,a,p,&c,&item_top))>=0){top=item_top;potion=-1;}
            }
        }
        if(potion>=0)act=ACT_POTION;
        else if(item>=0)act=ACT_ITEM;
        /* ACTOR-FIGHT-WEAPON-NEVER-RERATED-69: every weapon it carries, each with its best round, against the same enemy
         * (prepareNextAction 202-229); before, the weapon in its hand alone, so an archer never took up its blade and a
         * fighter never its bow. The weapon in its hand alone still when its list is not known or does not hold that
         * weapon (a sheet given by a caller), and for a creature that came in with its own attacks (no inventory store) */
        weighed=(!s->f.creature || s->armed) && weapons_weigh(s,p,&weighing)>0 &&
                (!s->f.weapon || weighing.held_in || weighing.bound>=0);
        weapon=weighed?weighing.top:weapon_rating(s,foe_slot?&foe_slot->f:&you);
        if(weapon>top){top=weapon;act=ACT_WEAPON;}
        /* its spells, above all that */
        if(spells_on){choose_spell(s,p,top);if(s->spell>=0){top=s->spell_rating;act=ACT_SPELL;}}
        /* the flight, against the winner's antiFlee rating: a potion's and an item's are the largest float (none) */
        if(flee_on && ai_ok && act!=ACT_POTION && act!=ACT_ITEM){
            anti=act==ACT_SPELL?AW_CombatSpellAntiFlee(s->spell_chance,s->spell_ranges,3,5,AW_AmbientInWater(p->v.origin)):
                 weapon_anti_flee(s,p,weighed && act==ACT_WEAPON?&weighing:NULL);
            if(flee_weighs(s,p,anti))act=ACT_FLEE;
        }
    }
    /* ActionWeapon::prepare: the weapon the weighing chose goes on its sheet and into its hand (none: hand to hand) */
    if(weighed && act==ACT_WEAPON && weapon_changes(s,&weighing))weapons_take(s,&weighing,1);
    s->act=(unsigned char)act;s->act_far=0;s->act_until=(float)sv.time;act_kinds[act]++;
    if(act==ACT_POTION){
        s->act_until=(float)sv.time+POTION_COOLDOWN;
        if(!potion_drink(s,a,potion,top,weapon)){s->act=ACT_WEAPON;s->act_until=(float)sv.time;}
    }else if(act==ACT_ITEM){
        item_choose(s,item,top,weapon);
        ne=item_effects(s,item,e,m);
        s->act_far=(unsigned char)((AW_CastRanges(e,ne)&((1<<AW_RANGE_TARGET)|(1<<AW_RANGE_SELF)))!=0);
        s->act_until=(float)sv.time+ITEM_COOLDOWN;
    }else if(act==ACT_SPELL){
        s->act_far=(unsigned char)((s->spell_ranges&((1<<AW_RANGE_TARGET)|(1<<AW_RANGE_SELF)))!=0);
    }else if(act==ACT_FLEE){
        s->act_until=(float)sv.time+FLEE_COOLDOWN;
        voice(s->e,AW_VOICE_FLEE);
        set_state(s,S_FLEE,G_RUN);s->turn_on=0;
        away_mark(s,p,AWAY_FLEE_RATING);   /* COMBAT-MUSIC-NEVER-ENDS-65: the battle music's hold starts */
    }
    if((act==ACT_SPELL || act==ACT_ITEM) && gap>action_range(s))out_of_range++;
    action_said(s,top,weapon,gap);
    return act;
}
static int fight_check(slot_t *s,edict_t *p);   /* the action loop (v0.0.74, slice g): canFight, below action_turn */
static unsigned long stance_waits;   /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: reactions held for a change of stance (dbg combat) */
/* the next reaction (aitimer.hpp AiReactionTimer: 0.25 s, deviating by 0.1) */
static void react_next(slot_t *s) {
    float t=reaction_time();
    s->react_at=s->react_at+t>(float)sv.time?s->react_at+t:(float)sv.time+t;
}
/* S's reaction against its target P (GAP away, DZ above its feet) at its think: READY kept up to date; ready but not
 * yet facing its target, no reaction (execute 185-196); at a reaction it may not be able to fight its target at all
 * (fight_check), else once its action's cooldown ran out its next action is weighed (next_action) and the readiness
 * taken again. -1: the think ends (a flight began, or the fight ends); 1: this reaction may start the ready action (its
 * swing, shot or cast); 0: nothing starts now. */
static int action_turn(slot_t *s,edict_t *p,float gap,float dz) {
    s->ready=(unsigned char)action_ready(s,gap,dz);
    if(s->ready && !facing(s,p)){if(sv.time>=s->react_at)turn_waits++;return 0;}   /* a due reaction held */
    if(sv.time<s->react_at)return 0;
    react_next(s);
    if(fight_check(s,p)<1)return -1;   /* the action loop (v0.0.74, slice g) */
    if(sv.time<s->act_until)return 0;
    if(next_action(s,p,gap)==ACT_FLEE)return -1;
    s->ready=(unsigned char)action_ready(s,gap,dz);
    if(!s->ready){s->approach=1;return 0;}
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: readyToStartAttack: the stance the action needs drawn (the spell readied for a
     * spell or a magic item, the weapon or the fists for a blow or a shot) before it starts */
    if(AW_AnimKitStanceWaits(s->e,spell_stance(s))){stance_waits++;return 0;}
    return 1;
}
/* the action loop (v0.0.74, slice g): can a fighter fight its target at all? OpenMW 0.53 aicombataction.cpp
 * canFight 378-455, asked at each reaction, fleeing or not (aicombat.cpp execute 203-210, attack 226-243), and before a
 * fight on sight starts (actors.cpp engageCombat 709-714); read, not copied. Before v0.0.74 nothing asked it: a fighter
 * went on after a target it could not fight (a water creature after a player on land, anyone after an invisible player)
 * until its path gave up. How it moves (class.cpp, npc.cpp 1271-1279 and 1330-1333: a person walks, swims and is
 * bipedal; creature.cpp 657-675: by its record, Swims or Bipedal swims, Walks or Bipedal walks, Flies flies); an actor
 * with no record moves as a person. */
#define MOVES_WALK 1
#define MOVES_SWIM 2
#define MOVES_FLY 4
#define MOVES_BIPED 8
#define MOVES_READ 16
#define MOVES_ALL (MOVES_WALK|MOVES_SWIM|MOVES_FLY|MOVES_BIPED)
static int kinds_of(edict_t *e) {
    aw_actor_t *a=AW_MwscriptActorOf(e,NULL);int f;
    if(!a || a->kind!=1)return MOVES_WALK|MOVES_SWIM|MOVES_BIPED;
    f=a->record_flags;
    return ((f&(AWR_WALKS|AWR_BIPEDAL))?MOVES_WALK:0)|((f&(AWR_SWIMS|AWR_BIPEDAL))?MOVES_SWIM:0)|((f&AWR_FLIES)?MOVES_FLY:0)|
           ((f&AWR_BIPEDAL)?MOVES_BIPED:0);
}
static int move_kinds(slot_t *s) {   /* its record read once a fight */
    if(!s->kinds)s->kinds=(unsigned char)(kinds_of(s->e)|MOVES_READ);
    return s->kinds&MOVES_ALL;
}
/* class.cpp isPureWaterCreature, isPureFlyingCreature, isPureLandCreature 441-454: that way of moving and no other */
#define PURE(k,way) (((k)&MOVES_ALL)==(way))
#define WADE_HEIGHT .25f   /* worldimp.cpp isWading 2122-2126: knee deep, a quarter of the height over the feet */
#define SWIM_HEIGHT .9f    /* isSwimming 2117-2120: fSwimHeightScale (Morrowind.esm; aw_drown.h AW_DROWN_SWIM_HEIGHT_SCALE) */
/* worldimp.cpp isUnderwater 2128-2139: the point SHARE of E's height over its feet is in the water */
static int under_water(edict_t *e,float share) {
    vec3_t q;
    VectorCopy(e->v.origin,q);q[2]+=e->v.mins[2]+share*(e->v.maxs[2]-e->v.mins[2]);
    return AW_AmbientInWater(q);
}
/* isSwimming: the player by the walk's own water path (aw_walk.c: SV_CheckWater, his middle in the water), any other
 * actor by the original's point (an actor has no swim of its own here) */
static int swims(edict_t *e) {return e==player()?e->v.waterlevel>=2:under_water(e,SWIM_HEIGHT);}
/* REST-REFUSED-AT-ANY-DISTANCE-76, REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75 (WAIT-DURING-COMBAT-36): the player's
 * fighters, for the one check every rest and
 * wait asks (aw_wait.c AW_RestEnemiesNear, which reads each with the rest rule, aw_rest_rules.c AW_RestEnemyNear, as one
 * in combat with the player). OpenMW 0.51 actors.cpp getEnemiesNearby 2297-2318 takes the neighbours within the actors
 * processing range (getObjectsInRange 2125-2134: the whole 3D distance, the range itself counted) and skips a dead one
 * and a pure water creature before it asks whether it fights the player (2309; CHANGELOG bug #3542): a slaughterfish
 * fighting the player does not stop a rest, while it holds the battle music and the books (getActorsFighting
 * 2276-2295 has no such test: AW_PlayerInCombat). The Nth (from 0) of the fighters AW_CombatHostiles counts, at any
 * distance: its name ("an actor" when it has none), *DISTANCE from the player in original units (the origins' 3D distance over SCALE, as fights_you
 * measures it), *PURE_WATER (class.cpp isPureWaterCreature 441-454: it swims and moves no other way, its record as the
 * action loop reads it) and *REFERENCE (0: none); NULL past the last. A fighter that fled keeps its fight (aicombat.cpp
 * 201-204, 345-354) and is one of them. Before, a rest asked AW_CombatHostiles()>0: a fighter at any distance stopped
 * it. The cost: the FIGHTS slots read, one square root for each fighter of the player's; asked when a rest or a wait
 * opens, never in a frame of its own. Declared by its callers (aw_combat.h is keyed by the CHIM world stage), and
 * here before it for the build's prototype check. */
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference);
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference) {
    edict_t *p=player();int i;
    for(i=0;i<FIGHTS;i++){
        slot_t *s=&slots[i];eval_t *v;float dx=0,dy=0,dz=0;
        if(!s->e || s->e->free || s->f.dead || s->target_num || s->passive)continue;
        if(n>0){n--;continue;}
        if(p){dx=s->e->v.origin[0]-p->v.origin[0];dy=s->e->v.origin[1]-p->v.origin[1];dz=s->e->v.origin[2]-p->v.origin[2];}
        if(distance)*distance=(float)sqrt(dx*dx+dy*dy+dz*dz)/SCALE;
        if(pure_water)*pure_water=PURE(move_kinds(s),MOVES_SWIM);
        v=GetEdictFieldValue(s->e,"aw_ref");
        if(reference)*reference=v && v->_float>=1 && v->_float<=16777215.0f?(unsigned long)v->_float:0;
        return s->e->v.netname?pr_strings+s->e->v.netname:"an actor";
    }
    return NULL;
}
static float magnitude(edict_t *e,int effect) {return aw_combat_effect_magnitude?aw_combat_effect_magnitude(e,effect):0;}
/* isWalkingOnWater: Water Walking on it, and its feet on the surface (aw_walk.c water_walk puts them there) */
static int on_water(edict_t *e) {
    vec3_t q;
    if(!(magnitude(e,AW_EFFECT_WATER_WALKING)>0))return 0;
    VectorCopy(e->v.origin,q);q[2]+=e->v.mins[2]+1;
    if(AW_AmbientInWater(q))return 0;
    q[2]-=3;return AW_AmbientInWater(q);
}
/* actorutil.cpp isTargetMagicallyHidden 38-43: Invisibility, or Chameleon of 75 or more */
static int target_hidden(edict_t *t) {return magnitude(t,AW_EFFECT_INVISIBILITY)>0 || magnitude(t,AW_EFFECT_CHAMELEON)>=75;}
/* getMaxAttackDistance 265-376, in original units: a spell or magic item readied (ACT the chosen action), the speed of
 * its first Target effect (the effect records' speeds are not in this engine's tables: 1) x max(1000,
 * fTargetSpellMaxSpeed); a bow, crossbow or thrown weapon fProjectileMaxSpeed (x its round's speed: 1 here); a melee
 * weapon its reach when over 1, else 1; under fCombatDistance multiplied by it (x 1 + fCombatDistanceWerewolfMod for a
 * werewolf). Not here: the first branch, no weapon with both a spell and a magic item selected (fHandToHandReach). */
static float attack_distance(int act,const aw_fighter_t *f,int were) {
    float d=1,combat=were?AW_CombatWerewolfAttackDistance(&aw_combat_settings,1,were_distance_mod):
                         aw_combat_settings.fCombatDistance;
    if(act==ACT_SPELL || act==ACT_ITEM)d=1000;
    else if(f->weapon && AW_COMBAT_RANGED(f->weapon))d=AW_PROJECTILE_MAX_SPEED;
    else if(f->weapon && f->reach>1)d=f->reach;
    return d<combat?d*combat:d;
}
enum {CF_YES,CF_HIDDEN,CF_DRY,CF_ON_WATER,CF_SWIMS,CF_ABOVE,CF_OVER,CF_KINDS};
static const char *const cannot_why[CF_KINDS]={"","hidden by magic and not noticed","out of the water",
    "walking on the water","swimming","levitating above its reach","straight above or below it"};
static unsigned long fight_checks,cannot[CF_KINDS],cannot_flights,cannot_ends,hidden_aggro,cannot_aggro;   /* dbg combat */
/* canFight: CF_YES, or why E (moving by KINDS, its attack distance REACH in original units, its target in sight at its
 * last test: SIGHT) cannot fight T. A target hidden by magic is asked for the player only (T_PLAYER), by the host's
 * awareness check of the player on E's record with E's kept roll (aw_combat_noticed; canFight rolls anew, 384: useCache
 * false); a hidden actor target is not asked (the host has no awareness check of one actor by another). */
static int can_fight(edict_t *e,int kinds,float reach,int sight,edict_t *t,int t_player) {
    vec3_t a,b;float d,dz,halves;
    /* 383-387 */
    if(t_player && aw_combat_noticed && target_hidden(t) && !aw_combat_noticed(e))return CF_HIDDEN;
    /* 389-393 */
    if(PURE(kinds,MOVES_SWIM) && !under_water(t,WADE_HEIGHT))return CF_DRY;
    /* the positions are the feet; getDistanceMinusHalfExtents 251-263 takes half the depth of each off (half_depth) */
    VectorCopy(e->v.origin,a);a[2]+=e->v.mins[2];VectorCopy(t->v.origin,b);b[2]+=t->v.mins[2];
    d=(float)sqrt((a[0]-b[0])*(a[0]-b[0])+(a[1]-b[1])*(a[1]-b[1])+(a[2]-b[2])*(a[2]-b[2]));
    dz=(float)fabs(a[2]-b[2]);halves=half_depth(e)+half_depth(t);
    /* 395-400: within its attack distance, in height too, and in sight */
    if(reach*SCALE>d-halves && reach*SCALE>dz && sight)return CF_YES;
    /* 402-406 */
    if(PURE(kinds,MOVES_WALK) && on_water(t))return CF_ON_WATER;
    /* 408-412 */
    if((PURE(kinds,MOVES_FLY) || PURE(kinds,MOVES_WALK)) && swims(t))return CF_SWIMS;
    /* 414-435: bipedal or flightless, its target levitating higher than its attack distance over its feet and, in an
     * exterior, higher than that over the ground under it (the world straight down: the land, or what stands on it) */
    if(((kinds&MOVES_BIPED) || !(kinds&MOVES_FLY)) && b[2]-a[2]>reach*SCALE && magnitude(t,AW_EFFECT_LEVITATE)>0 &&
       !AW_Interior()){
        vec3_t down;trace_t tr;
        VectorCopy(b,down);down[2]-=8192*SCALE;
        tr=SV_Move(b,vec3_origin,vec3_origin,down,MOVE_NOMONSTERS,t);
        if(b[2]-tr.endpos[2]>reach*SCALE)return CF_ABOVE;
    }
    /* 437-449: one that neither walks nor is bipedal (a flyer, a swimmer), one levitating, one swimming */
    if(!(kinds&(MOVES_WALK|MOVES_BIPED)) || magnitude(e,AW_EFFECT_LEVITATE)>0 || swims(e))return CF_YES;
    /* 451-452: its target straight above or below it, past its attack distance */
    return d-dz-halves<=0?CF_OVER:CF_YES;
}
/* aicombat.cpp attack 226-243 at a reaction: 1 S can fight its target P. Else the attack under way stops (none here: a
 * swing or a cast ends before the think's reaction) and its action's cooldown is 0; against the player, after a hit
 * attempt between them (one's hit attempt actor the other, hitAttemptMatchesTarget 37-41), a flight whose 3 s are set
 * again at each reaction that finds it still unable (0); else its fight ends (-1: give_up, released after the think). A
 * fight between two actors ends; a target on the player's side, against which the original flees too, is not told apart
 * here. */
/* COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75: the numbers the verdict of fight_check was taken from, after its line: its place
 * and its target's (map units), the gap between the bodies and the height of the target's feet over its own (original
 * units, as the next action's line), its sight at its last test and its attack distance (original units) */
static void cannot_numbers(slot_t *s,edict_t *p,float reach) {
    float dz,gap=gap_to(s->e,p,&dz);
    Con_Printf("Combat: %s's numbers: at %ld %ld %ld, %s at %ld %ld %ld; gap %ld, feet %+ld; in sight %s, its reach %ld\n",
               s->f.name,(long)s->e->v.origin[0],(long)s->e->v.origin[1],(long)s->e->v.origin[2],
               s->target_num?"its target":"you",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],
               (long)(gap/SCALE),(long)(dz/SCALE),s->sight?"yes":"no",(long)reach);
}
static int fight_check(slot_t *s,edict_t *p) {
    float reach=attack_distance(s->act,&s->f,s->were);
    int why=can_fight(s->e,move_kinds(s),reach,s->sight,p,!s->target_num);
    fight_checks++;
    if(why==CF_YES)return 1;
    cannot[why]++;s->act_until=(float)sv.time;
    if(!s->target_num){
        tried_check();
        if(s->tried_with==NUM_FOR_EDICT(p) || player_tried==NUM_FOR_EDICT(s->e)){
            if(s->state!=S_FLEE){
                cannot_flights++;voice(s->e,AW_VOICE_FLEE);set_state(s,S_FLEE,G_RUN);s->turn_on=0;s->shown=-1;
                if(readout.value){
                    Con_Printf("Combat: %s cannot fight you (%s) and flees\n",s->f.name,cannot_why[why]);
                    cannot_numbers(s,p,reach);
                }
            }
            s->act=ACT_FLEE;s->act_until=(float)sv.time+FLEE_COOLDOWN;
            away_mark(s,p,AWAY_CANNOT_FIGHT);   /* COMBAT-MUSIC-NEVER-ENDS-65: the battle music's hold starts */
            return 0;
        }
    }
    cannot_ends++;s->give_up=1;
    if(readout.value){
        Con_Printf("Combat: %s cannot fight %s (%s): its fight ends\n",s->f.name,s->target_num?"its target":"you",
                   cannot_why[why]);
        cannot_numbers(s,p,reach);
    }
    return -1;
}
/* CREATURE-HOSTILE-FLEES-67 (v0.0.76): a walking fighter beyond the collision. A CHIM world holds the collision of the
 * chunks around the player only (chim_chunks.c ChimChunks_Tick: the active radius, the view distance plus the world's
 * hysteresis, 396 units at the default 300; chim_world.c Ground), while a fight starts farther out. There each step of
 * the fighter found no ground under it (aw_walk.c AW_ActorStep: the support test), the path finder stalled, pinged,
 * flooded and gave up (aw_npcpath.c AW_PATH_LOST), and the fighter fled from a player it could reach, its flight's step
 * failing the same way: in the v0.0.75-dev13 session two grey wolves in Solstheim (cell -22,18, Hirstaang Forest), on
 * open forest ground 868 and 1186 units from the player, said "cannot reach you and flees" and never moved.
 * OpenMW 0.51 (read): an actor is moved only on loaded collision (the cells around the player; its behaviour runs
 * within the actors processing range, actors.cpp 1562-1576); its path comes from the navigation mesh, and where there is none it goes
 * straight at its destination and leaves the blockages to its physics (pathfinding.cpp 186-189; buildPath 410-416:
 * NavMeshNotFound gives the straight path); a path it cannot build is what makes it flee (aicombat.cpp 307-354).
 * Here, our own code: beyond the collision it goes straight at its target in the plane, with no trace (nothing collides
 * there). Its feet take the far terrain layer's surface where the frame has one (chim_far.c Floor), else they climb or
 * drop toward the target's feet at the walk's steepest slope, within the chunk's lowest and highest ground (the frame's
 * chunk directory, chim_world.c GroundSpan). It does not step onto water (the layer's surface at the water level, or a
 * chunk that is all water) or up a rise the walk does not take (the layer's surface). A step onto the held ground sets it
 * on the floor there (AW_ActorGroundSettle, searched within the chunk's ground range), and the path finder judges the
 * rest on the real collision: a target on a roof, across deep water or up a cliff ends in the flight as before. Its
 * refused steps count as the path finder's stalls: after OFFGROUND_STALLS in a row it gives up and flees, and its flight
 * beyond the collision moves the same way. Cost per think beyond the collision: two ground lookups and at most two chunk
 * ranges (the chunk grid) and two layer lookups of four heights (six at most where the ground falls off under him, five
 * for one who waits); no trace (the path finder's think there cost up to two traces and the step three). The landing: one
 * settle attempt is up to two traces (AW_ActorGroundSettle: up, then down), once, and at each think while it finds no
 * floor.
 * FIGHTER-DROPS-OFF-BRIDGE-FAR-78 (v0.0.78): the terrain is not what holds a fighter who stands on a bridge, a deck, a
 * quay or a rock. Snowy Granius (reference 83144) on the Dwemer bridge before Arkngthand saw the player from 620 units and
 * his first step set his feet from 623 to 391, the valley floor; there the fight ended (straight below its target). So the
 * step asks first what is under him where he stands (offground_over): feet over the terrain under his whole box by more
 * than a stair are on something built (on a slope the box rests on its highest corner, up to 11 over the ground at its
 * middle: judged there alone a man on a steep bank stood on something built). He waits on it, in a flight too, and the
 * wait is no stall: nothing out here says how far a deck goes on, how it slopes or where it is broken, so a step from it
 * would be a guess, into the deck, off its end or over a gap. When the held ground comes to him (the player within the
 * active radius) he is set on the floor at his feet and the path finder brings him over the real deck. Not covered: one
 * who starts on open ground takes the terrain's way, also where a bridge would carry him. */
#define OFFGROUND_STALLS (AW_PATH_STALL*(AW_PATH_PINGS+2))   /* 20 thinks: 2 s at the 0.1 s think */
#define OFFGROUND_CLIMB 1.049f    /* tan(acos(AW_WALKABLE_Z 0.69)): the rise over a unit of the walk's steepest floor */
#define OFFGROUND_WATER 0.0f      /* the exterior frames' water level (chim_far.c FLOOR_WATER, tools/chim/far.py) */
extern int (*aw_chim_floor)(const vec3_t origin,float *lowest,float *surface);   /* aw_walk.c: chim_far.c Floor */
static unsigned long offground_steps,offground_layer,offground_water,offground_steep,offground_lost,offground_landed,
                     offground_missed,offground_waits;   /* dbg combat */
/* 1 when the terrain is not what E stands on: its feet over the layer's surface at its middle and at the four corners of
 * its box, or without a layer over the chunk's highest ground, by more than a stair (above) */
static int offground_over(edict_t *e) {
    float feet=e->v.origin[2]+e->v.mins[2],lowest,surface,zmin,zmax;vec3_t at;int k;
    if(aw_chim_floor && aw_chim_floor(e->v.origin,&lowest,&surface)){
        if(feet-surface<=STEP_UP)return 0;
        for(k=0;k<4;k++){
            at[0]=e->v.origin[0]+(k&1?e->v.maxs[0]:e->v.mins[0]);at[1]=e->v.origin[1]+(k&2?e->v.maxs[1]:e->v.mins[1]);
            at[2]=e->v.origin[2];
            if(aw_chim_floor(at,&lowest,&surface) && feet-surface<=STEP_UP)return 0;
        }
        return 1;
    }
    return aw_chim_ground_span && aw_chim_ground_span(e->v.origin,&zmin,&zmax) && feet-zmax>STEP_UP;
}
/* the fighter of S stands on the held ground now: set on the floor there, searched from the chunk's highest ground (from
 * his own feet when he stood OVER the terrain) down to its lowest (else 16 up and 32 down, as the residents land:
 * aw_ambient.c); 0 when no floor holds it there: it is as it was, still off the ground (think asks again) */
static int offground_land(slot_t *s,int over) {
    edict_t *e=s->e;float feet=e->v.origin[2]+e->v.mins[2],zmin,zmax,up=16,down=32;
    if(aw_chim_ground_span && aw_chim_ground_span(e->v.origin,&zmin,&zmax)){
        if(!over && zmax-feet+8>up)up=zmax-feet+8;
        if(feet-zmin+8>down)down=feet-zmin+8;
    }
    if(!AW_ActorGroundSettle(e,up,down)){offground_missed++;return 0;}
    offground_landed++;s->off_ground=0;s->off_stalls=0;
    AW_PathReset(&s->path,(int)floor(e->v.origin[0]),(int)floor(e->v.origin[1]));
    return 1;
}
/* one step of the fighter of S beyond the collision, STEP units straight toward TX TY, its feet toward TFEET (above);
 * 1 when it moved, -1 when it waits on something built (above) */
static int offground_move(slot_t *s,float tx,float ty,float tfeet,float step) {
    edict_t *e=s->e;vec3_t at,from;int layer=0;
    float dx=tx-e->v.origin[0],dy=ty-e->v.origin[1],len=(float)sqrt(dx*dx+dy*dy),feet,climb,z,lowest,surface,zmin,zmax;
    if(len<.5f || step<=0)return 0;
    if(offground_over(e)){offground_waits++;return -1;}
    if(step>len)step=len;
    feet=e->v.origin[2]+e->v.mins[2];climb=step*OFFGROUND_CLIMB;
    at[0]=e->v.origin[0]+dx*step/len;at[1]=e->v.origin[1]+dy*step/len;at[2]=e->v.origin[2];
    z=tfeet;if(z>feet+climb)z=feet+climb;if(z<feet-climb)z=feet-climb;
    if(aw_chim_floor && aw_chim_floor(at,&lowest,&surface)){
        if(surface<=OFFGROUND_WATER){offground_water++;return 0;}          /* water */
        if(surface-feet>climb+STEP_UP){offground_steep++;return 0;}        /* a rise the walk does not take */
        z=surface;layer=1;
    }else if(aw_chim_ground_span && aw_chim_ground_span(at,&zmin,&zmax)){
        if(zmax<=OFFGROUND_WATER){offground_water++;return 0;}             /* a chunk that is all water */
        if(z>zmax)z=zmax;
        if(z<zmin)z=zmin;
    }
    VectorCopy(e->v.origin,from);
    e->v.origin[0]=at[0];e->v.origin[1]=at[1];e->v.origin[2]=z-e->v.mins[2];
    SV_LinkEdict(e,false);
    /* onto the held ground: on its floor, else back where it stood */
    if(aw_chim_ground && aw_chim_ground(e->v.origin) && !offground_land(s,0)){
        VectorCopy(from,e->v.origin);SV_LinkEdict(e,false);return 0;
    }
    offground_steps++;offground_layer+=layer;
    return 1;
}
/* ARCHER-WAITS-UNDER-PLAYER-79: the walking fighter S after P, whose feet are DZ above its own: 1 while it walks its
 * room's path grid (aw_fightway.h), the point to walk to in GOAL; LOST: its walk found no way on. Never in reach and in
 * sight (READY: it closes in by the straight walk). A way taken or ended starts the path finder's stalls anew. */
static int way_goal(slot_t *s,edict_t *p,float dz,int lost,int goal[3]) {
    int ask=lost?AW_WAY_LOST:!s->sight && (dz>AW_WAY_FLOOR || dz<-AW_WAY_FLOOR)?AW_WAY_ASK:AW_WAY_KEEP,way;
    if(!ways_on || s->ready)return 0;
    way=AW_FightWay((int)(s-slots),s->e,p,ask,s->sight,goal);
    if(way==AW_WAY_TAKEN || way==AW_WAY_DONE)
        AW_PathReset(&s->path,(int)floor(s->e->v.origin[0]),(int)floor(s->e->v.origin[1]));
    if(way==AW_WAY_TAKEN && readout.value)
        Con_Printf("Combat: %s takes the room's path grid to %s (at %ld %ld %ld, its target %+ld in height%s)\n",s->f.name,
            s->target_num?"its target":"you",(long)s->e->v.origin[0],(long)s->e->v.origin[1],(long)s->e->v.origin[2],
            (long)dz,lost?"; the straight way is lost":"");
    return way==AW_WAY_ON || way==AW_WAY_TAKEN || way==AW_WAY_WAIT;   /* WAIT, to LOST alone: no flight yet, it stands */
}
static void think(slot_t *s,edict_t *p,float dt) {
    int self[3],goal[3],heading,moved=0,step,ring,react,lost=0,on_way;float dz,gap,reach,keep;aw_path_io_t io;unsigned long before;
    s->f.moving=0;s->f.attacking=s->state==S_SWING;
    s->turn_on=0;   /* the action loop (v0.0.74): it turns to its target (turn_frame) only past the checks below */
    /* fatigue back after a knockout: the get-up plays (ACTOR-KNOCKOUT-NO-GET-UP-69); it stood up at once before */
    if(AW_CombatRecover(&aw_combat_settings,&s->f,dt)){if(s->state==S_KNOCK)knockout_ends(s);else set_state(s,S_CHASE,G_IDLE);}
    if(s->state==S_DEAD)return;
    fighter_were(s);   /* NPC-WEREWOLF-FIGHTS-ARMED-68: a BecomeWerewolf or UndoWerewolf during the fight counts at once */
    if(s->f.fatigue<0 && !s->f.knocked){s->f.knocked=2;set_state(s,S_KNOCK,G_KNOCK);sound(SND_FALL);}   /* knocked out */
    if(s->state==S_KNOCK){
        /* the knockdown lasts its clip (character.cpp: the hit state ends with the group); a get-up from a knockout
         * lasts until the send has played the knockout group to its stop key, else the layout's knock group's end */
        if(s->f.knocked==1){
            int k=s->rising?AW_AnimKitKnockoutDone(s->e):-1;
            if(k>0 || (k<0 && s->state_time>=duration(s,G_KNOCK))){
                if(s->rising){
                    if(k>0)knockouts_up_kit++;
                    if(readout.value)Con_Printf("Combat: %s gets up from its knockout (%s)\n",s->f.name,
                                                k>0?"its knockout group played to its stop key":"the knock group's end");
                }
                knock_stand(s);   /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: up where the body lies, no jump back */
                s->f.knocked=0;set_state(s,S_CHASE,G_IDLE);
            }
        }
        return;
    }
    s->f.staggered=s->state==S_HIT || s->hit_under;   /* ACTOR-HIT-CANCELS-OWN-ATTACK-69: a recovery under its attack */
    if(s->state==S_HIT){if(s->state_time>=s->hit_time)set_state(s,S_CHASE,G_IDLE);s->f.staggered=s->state==S_HIT;return;}
    /* ACTOR-BLOCK-RULES-DIFFER-69: the block holds the defender no longer than an attack waits: under it the next swing,
     * shot or cast may start (OpenMW 0.53 character.cpp readyToPrepareAttack and readyToStartAttack 3028-3040, the
     * attack's start in updateWeaponState 1509-1513: the block state counts as no hit state), and a move it makes
     * replaces its picture; standing, the block's clip plays out. It held the defender still for the whole clip. */
    if(s->state==S_BLOCK && s->state_time>=(s->has_block?duration(s,G_BLOCK):block_seconds))set_state(s,S_CHASE,G_IDLE);
    if(s->state==S_DODGE){
        if(s->dodged<DODGE_UNITS && !AW_ActorStationary(s->e) && !(aw_combat_ring && aw_combat_ring(s->e))){
            float yaw=(s->e->v.angles[1]+90)*(float)M_PI/180,dstep=DODGE_UNITS*dt/DODGE_SECONDS;vec3_t move;
            if(dstep>DODGE_UNITS-s->dodged)dstep=DODGE_UNITS-s->dodged;
            move[0]=Q_SinRad(yaw)*dstep*s->dodge_dir;move[1]=-Q_CosRad(yaw)*dstep*s->dodge_dir;move[2]=0;
            pass_player(1);if(!AW_ActorStep(s->e,move,host_frametime>0?host_frametime:dt))s->dodged=DODGE_UNITS;pass_player(0);
            s->dodged+=dstep;
        }
        if(s->state_time>=DODGE_SECONDS+.1f)set_state(s,S_CHASE,G_IDLE);
        return;
    }
    /* P is the slot's target: the player, or since v0.0.63 another actor (COMBAT-ACTOR-VS-ACTOR-62; the player's own
     * states below apply only to the player) */
    if(!s->target_num && you.dead){if(s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);return;}
    /* Quake notarget (the camera orbit detaches the player, dbg cam orbit): no chase, no attack */
    if(!s->target_num && ((int)p->v.flags&FL_NOTARGET)){if(s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);return;}
    /* DBG-VANISH-72: the vanished player likewise (a fight on the player that is still there: none is started) */
    if(!s->target_num && AW_Vanished(p)){if(s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);return;}
    /* Unreachable player (no path): flee, never warp, no combat timeout.
     * OpenMW 0.51 aicombat.cpp 295-339 and 363-467: with no route the actor
     * drops the attack and flees; without a pathgrid it runs directly away
     * for 1.0 s, then stands and watches; the decision is retaken every
     * 3.0 s, so it fights again as soon as the player is reachable.
     * The route there is the planned one (a navigation mesh, or the room's path grid): a fighter in a room asks its path
     * grid before it gives up, and at once when its target is out of sight on another floor (way_goal above,
     * ARCHER-WAITS-UNDER-PLAYER-79). */
    /* STATS-GYM-73: a fighter the ring holds makes none of its own choices below, a flee included (ring_think) */
    if(aw_combat_ring && (ring=aw_combat_ring(s->e))!=0){ring_think(s,p,ring,dt);return;}
    sight_update(s,p);   /* the action loop (v0.0.74): updateLOS, fleeing or not (execute 156, updateFleeing 383) */
    if(s->state==S_FLEE){
        /* the action loop (v0.0.74, slice g): its reactions go on in a flight, and each asks whether it can fight its
         * target at all (execute 203-210: attack() at every reaction, fleeing or not; fight_check) */
        if(sv.time>=s->react_at){react_next(s);if(fight_check(s,p)<0)return;}
        if(s->state_time<1.0f && !AW_ActorStationary(s->e)){
            vec3_t away;float len;int fled;
            away[0]=s->e->v.origin[0]-p->v.origin[0];away[1]=s->e->v.origin[1]-p->v.origin[1];away[2]=0;
            len=(float)AW_PathLength((int)away[0],(int)away[1]);if(len<1)len=1;
            VectorScale(away,fighter_speed(s)*dt/len,away);
            /* CREATURE-HOSTILE-FLEES-67: beyond the collision its flight moves as its chase there (offground_move) */
            if(aw_chim_ground && !aw_chim_ground(s->e->v.origin))
                fled=offground_move(s,s->e->v.origin[0]+away[0],s->e->v.origin[1]+away[1],
                                    s->e->v.origin[2]+s->e->v.mins[2],fighter_speed(s)*dt)>0;
            else{pass_player(1);fled=AW_ActorStep(s->e,away,host_frametime>0?host_frametime:dt);pass_player(0);}
            s->e->v.angles[1]=AW_PathHeading((int)-away[0],(int)-away[1])*360.0f/AW_PATH_FAN+90;
            s->f.moving=(unsigned char)fled;s->group=fled?G_RUN:G_IDLE;
            return;
        }
        s->group=G_IDLE;face_player(s->e,p);
        /* the flee rule on: the player caught up: run again (aicombat.cpp updateFleeing, FleeState_Idle -> RunBlindly
         * when the target is within its attack distance) */
        if(flee_on){
            /* COMBAT-FLEE-RULE-PARTIAL-66: by its PURSUER's greatest attack distance (getMaxAttackDistance of the target,
             * aicombat.cpp 393-395, a werewolf's included, NPC-WEREWOLF-FIGHTS-ARMED-68), in sight of it, always when that
             * is 1000 or more (a bow, a spell); it was the fleeing fighter's own reach, with no sight test */
            gap=gap_to(s->e,p,&dz);sight_update(s,p);
            if(AW_CombatFleeRunsOn(enemy_attack_distance(s,p),gap/SCALE,s->sight) && sv.time<s->act_until){
                s->state_time=0;return;
            }
        }
        /* the action loop (v0.0.74): the flight's cooldown (ActionFlee 3 s); then its next reaction weighs again */
        if(sv.time<s->act_until)return;
        AW_PathReset(&s->path,(int)floor(s->e->v.origin[0]),(int)floor(s->e->v.origin[1]));
        AW_FightWayForget((int)(s-slots));
        set_state(s,S_CHASE,G_IDLE);s->act=ACT_WEAPON;
    }
    /* the action loop (v0.0.74): it turns to its target at its own rate every frame (turn_frame,
     * smoothTurn), its swings and casts included; it was snapped round here (face_player) */
    s->turn_on=1;
    if(s->state==S_CAST)return;                         /* the cast and its release: per frame */
    /* A flyer near the player holds its striking place in the air (COMBAT-FLYER-FLEES-57 reopened: it fought from
     * inside the player, drawn at the player's feet): in front of the player, at 70 % of its striking gap from the
     * player's hull, a little above the player's eyes (Quake's 22 when view_ofs is unset), moving there at the chase speed
     * against the world only (touching the player's hull must not pin it), every think, swings included. */
    if((AW_AmbientFlags(s->e)&AW_AMBIENT_FLYER) && gap_to(s->e,p,&dz)<=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE*1.5f){
        edict_t *fe=s->e;vec3_t hold,dv,end;trace_t tr;
        float r=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE,hx=fe->v.origin[0]-p->v.origin[0],hy=fe->v.origin[1]-p->v.origin[1];
        float hl=(float)sqrt(hx*hx+hy*hy),stand=r*.7f+(fe->v.maxs[0]>8?fe->v.maxs[0]:7.32f)+(p->v.maxs[0]>8?p->v.maxs[0]:7.32f),len,mv;
        if(hl<1){hx=1;hy=0;hl=1;}
        hold[0]=p->v.origin[0]+hx/hl*stand;hold[1]=p->v.origin[1]+hy/hl*stand;
        /* above the eyes: a player standing in water has the eyes at the surface, and a flyer at that height is
         * hidden under the drawn water (seen in game, 30 October 2026) */
        hold[2]=p->v.origin[2]+(p->v.view_ofs[2]>1?p->v.view_ofs[2]:22)+16;
        VectorSubtract(hold,fe->v.origin,dv);len=(float)Length(dv);mv=fighter_speed(s)*dt;
        if(len>2){
            if(mv>len)mv=len;
            VectorMA(fe->v.origin,mv/len,dv,end);
            tr=SV_Move(fe->v.origin,fe->v.mins,fe->v.maxs,end,MOVE_NOMONSTERS,fe);
            if(readout.value>=2)Con_Printf("flyer %s: at %.0f %.0f %.0f hold %.0f %.0f %.0f frac %.2f solid %d\n",s->f.name,fe->v.origin[0],
                                           fe->v.origin[1],fe->v.origin[2],hold[0],hold[1],hold[2],tr.fraction,(int)tr.startsolid);
            if(!tr.startsolid && !tr.allsolid && tr.fraction>0){VectorCopy(tr.endpos,fe->v.origin);SV_LinkEdict(fe,false);}
        }
    }    if(s->state==S_SWING)return;                         /* strike and end: per frame */
    reach=AW_CombatReach(&aw_combat_settings,&s->f)*SCALE;
    gap=gap_to(s->e,p,&dz);
    /* COMBAT-MUSIC-NEVER-ENDS-65: a fighter that fled came nearer the player than where it fled: it holds the battle
     * music again (music_counts; only a fighter of the player's is ever away) */
    if(s->away && gap<s->away_gap-AWAY_NEARER)s->away=0;
    s->casting_item=0;   /* NPC-USE-MAGIC-ITEMS-74: no cast is under way here (S_CAST returned above) */
    /* COMBAT-ATTACK-DELAY-CUT-BY-THINK-74: the attack delay is no longer taken off by the think's time (delay_step) */
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): a bound weapon given or taken (aw_mwhost.c bound_actors_tick through
     * AW_CombatWeighAgain): the fighter weighs what it carries now, so it takes the bound weapon up (since v0.0.74 at
     * once, whatever it rates: rerate) and its best weapon left (or its fists) when the bound one goes (OpenMW 0.53
     * spelleffects.cpp: the bound item equipped at the start 184-217; at the end autoEquip for a living actor with an
     * inventory store that is not a werewolf, 249-262); in werewolf form it keeps its claws */
    /* v0.0.74: a bound armour piece put on or taken off (AW_CombatWornAgain): its sheet takes what its record wears now;
     * in werewolf form when it is back in its own (its own sheet aside meanwhile, fighter_were) */
    if(s->worn_again && !s->were){s->worn_again=0;worn_bound(s);}
    load_follow(s);   /* ACTOR-LOAD-NOT-COUNTED-66: its load now */
    if(s->weigh_again){s->weigh_again=0;if(!s->were && (s->target_num || !you.dead))rerate(s,p);}
    /* ARENA-RANGED-NO-AMMO-69: a fighter whose rounds ran out weighs its weapons again when its record's inventory
     * changes (an AddItem of rounds: the bow is taken up again when it rates above what it holds); one compare of the
     * record's change list a think, only for such a fighter */
    /* ACTOR-SHOTS-ONLY-AT-PLAYER-69: against another actor too (P is then that actor, alive: the caller asks); before,
     * a ranged fighter facing an actor took the melee branch below and struck it with its bow */
    if(s->ranged_item>=0 && !AW_COMBAT_RANGED(s->f.weapon) && (s->target_num || !you.dead) && !s->were){
        aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);
        if(a && record_sig(a)!=s->inv_sig)rerate(s,p);
    }
    if(AW_COMBAT_RANGED(s->f.weapon) && (s->target_num || !you.dead)){
        if(s->ammo_known){   /* its live record's rounds changed (a RemoveItem or AddItem): the count read again */
            aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL);
            if(a && record_sig(a)!=s->inv_sig)s->ammo_known=0;
        }
        if(!s->ammo_known)ammo_read(s);
        if(s->ammo_left<=0)rerate(s,p);   /* out of rounds: the bow rates 0, the best weapon left or the fists */
    }
    /* the action loop (v0.0.74): the reaction: its next action weighed once its last one's cooldown ran out, the
     * readiness for it (in its range and in sight, action_ready) taken; a flight begun ends the think */
    if((react=action_turn(s,p,gap,dz))<0)return;
    if(s->ready){
        AW_FightWayForget((int)(s-slots));   /* ARCHER-WAITS-UNDER-PLAYER-79: it came within reach and sight */
        /* in range and in sight: the action starts at this reaction (attack 296-300), once the attack delay of the last
         * swing, shot or cast ran out (startAttackIfReady 659-704), a swing or shot never under the weapon's draw; a
         * reaction that counts the delay down starts nothing (delay_step) */
        if(react && delay_step(s))react=0;
        if(react && s->act==ACT_SPELL && s->cooldown<=0){   /* startAttackIfReady: after the attack delay */
            AW_PathIdle(&s->path,(int)s->e->v.origin[0],(int)s->e->v.origin[1]);
            if(start_cast(s,p))return;
            /* not enough magicka now: the weapon until the next decision */
            s->spell=-1;s->act=ACT_WEAPON;s->ready=(unsigned char)action_ready(s,gap,dz);
        }
        if(react && s->act==ACT_ITEM && item_try(s))return;   /* NPC-USE-MAGIC-ITEMS-74: its magic item */
        /* ACTOR-RANGED-COMBAT-MISSING-66: a bow, crossbow or thrown weapon keeps its place and shoots while its enemy is
         * within the weapon's combat range (fProjectileMaxSpeed) and in sight (action_ready: AW_CombatShootNow) */
        if(s->ready && s->act==ACT_WEAPON && AW_COMBAT_RANGED(s->f.weapon) && s->ammo_left>0){
            if(s->state!=S_BLOCK && s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);   /* a thrower's block plays on */
            AW_PathIdle(&s->path,(int)s->e->v.origin[0],(int)s->e->v.origin[1]);
            if(react && s->cooldown<=0 && !AW_AnimKitDrawing(s->e)){   /* never under the weapon's draw (BEFORE-DRAW-69) */
                /* the draw: the actor's attack strength in OpenMW, min(1, 0.1 + a roll) */
                float x=.1f+AW_CombatRoll01(&rng);
                s->attack=0;s->strength=x>1?1:x;s->struck=0;s->shooting=1;
                shot_sound(s->e,s->f.weapon,0);   /* the draw: bowPull / crossbowPull (PLAYER-RANGED-SHOT-MISSING-70) */
                swing_clock(s,s->f.speed>0?s->f.speed:1);   /* the release at the shoot group's own key */
                /* the attack line as at a swing (startAttackIfReady 686-695: any attack that is no spell's; v0.0.74) */
                voice(s->e,AW_VOICE_SWING);
                set_state(s,S_SWING,G_ATTACK);s->f.attacking=1;
            }
            return;
        }
        /* ACTOR-SWING-FROM-80-PERCENT-REACH-69: the swing starts once the gap between the bodies is within the whole
         * reach (attack 282-300: getDistanceToBounds, the distance less both half extents as gap_to, at most
         * ActionWeapon::getCombatRange, fCombatDistance x the weapon's reach, x fHandToHandReach without one; a flyer
         * strikes from its place above the player's eyes, so its height gap may be larger by 64: action_ready) */
        if(s->ready && s->act==ACT_WEAPON && !AW_COMBAT_RANGED(s->f.weapon) && react &&
           s->cooldown<=0 && !AW_AnimKitDrawing(s->e)){
            /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: not under the draw. AiCombat: best attack, swing strength, then a
             * cooldown (melee_swing) */
            if(s->state!=S_BLOCK && s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);
            melee_swing(s);
            return;
        }
        /* execute 167-180: a melee action that had to come up keeps closing to 64 units of the bounds; a ranged one, or
         * one already that close, stands where it is (its block plays on) */
        if(!s->ready || action_ranged(s) || !s->approach || gap<=CLOSE_GAP*SCALE || AW_ActorStationary(s->e)){
            s->approach=0;
            if(s->state!=S_BLOCK && s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);
            AW_PathIdle(&s->path,(int)s->e->v.origin[0],(int)s->e->v.origin[1]);
            return;
        }
        keep=CLOSE_GAP*SCALE;closing_steps++;
    }else{
        /* HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65: a creature that can move by no means strikes only within its reach */
        if(AW_ActorStationary(s->e)){if(s->state!=S_BLOCK && s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);return;}
        /* execute 153-165: out of range or out of sight it moves to the action's range (pathTo's tolerance) while it
         * sees its enemy, else to the enemy itself; never nearer than 60 % of its reach (the chase's step limit) */
        keep=reach*.6f;
        if(s->sight && s->act!=ACT_FLEE && action_range(s)*.9f>keep)keep=action_range(s)*.9f;
    }
    /* A flying fighter (COMBAT-FLYER-FLEES-57): OpenMW 0.51 aipackage.cpp pathTo lets an actor that can move by the
     * Z axis shortcut straight to its target while it is in line of sight (shortcutPath, UpdateFlag_CanMoveByZ),
     * never the walkers' ground route. Here: the standing hull swept straight toward the player's height in three
     * dimensions (no floor test, no gravity); a blocked sweep keeps it where it is (no flee: the target is reachable
     * through the air). Walkers keep the ground chase below. Our own code. */
    if(AW_AmbientFlags(s->e)&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER)){
        vec3_t d,end;trace_t tr;float len;edict_t *fe=s->e;
        step=fighter_step(s,dt);if(step>(int)(gap-keep))step=(int)(gap-keep);if(step<1)step=1;
        /* the goal is not the player's centre (it flew into the player and fought from inside, drawn out of sight:
         * COMBAT-FLYER-FLEES-57 reopened) but a point in front of the player at striking distance, a flyer at the
         * player's eye height (a swimmer at the player's own height); the player stays solid to the sweep */
        {
            float hx=s->e->v.origin[0]-p->v.origin[0],hy=s->e->v.origin[1]-p->v.origin[1],hl=(float)sqrt(hx*hx+hy*hy),stand=reach*.7f+(fe->v.maxs[0]>8?fe->v.maxs[0]:7.32f)+(p->v.maxs[0]>8?p->v.maxs[0]:7.32f);   /* centre distance at 70 % of the striking gap (gap_to), so it is seen in front, not inside the view */
            vec3_t goal3;
            if(hl<1){hx=1;hy=0;hl=1;}
            goal3[0]=p->v.origin[0]+hx/hl*stand;goal3[1]=p->v.origin[1]+hy/hl*stand;
            goal3[2]=p->v.origin[2]+((AW_AmbientFlags(fe)&AW_AMBIENT_FLYER)?(p->v.view_ofs[2]>1?p->v.view_ofs[2]:22):0);   /* 22: Quake's eye height when view_ofs is not set */
            VectorSubtract(goal3,s->e->v.origin,d);
        }
        len=(float)Length(d);
        if(len>1){
            if((float)step>len)step=(int)len;
            VectorMA(s->e->v.origin,(float)step/len,d,end);
            tr=SV_Move(fe->v.origin,fe->v.mins,fe->v.maxs,end,MOVE_NORMAL,fe);
            /* a swimmer chases the same straight way but never leaves the water (OpenMW: a pure water creature's path
             * stays in water); at the shore it waits there */
            /* blocked on the way (a rock, a roof): a flyer climbs over it first (OpenMW's flyers leave the straight
             * shortcut when it is not clear; here the cheapest way round is up) */
            if((tr.startsolid || tr.allsolid || tr.fraction<1) && (AW_AmbientFlags(fe)&AW_AMBIENT_FLYER)){
                VectorCopy(fe->v.origin,end);end[2]+=step;
                tr=SV_Move(fe->v.origin,fe->v.mins,fe->v.maxs,end,MOVE_NORMAL,fe);
            }
            if(!tr.startsolid && !tr.allsolid && tr.fraction>0 &&
               (!(AW_AmbientFlags(fe)&AW_AMBIENT_SWIMMER) || AW_AmbientInWater(tr.endpos))){VectorCopy(tr.endpos,s->e->v.origin);SV_LinkEdict(s->e,false);moved=1;}
        }
        s->f.moving=(unsigned char)moved;
        if(moved && s->group!=G_RUN)set_state(s,S_CHASE,G_RUN);
        else if(!moved && s->state!=S_BLOCK && s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);
        return;
    }
    self[0]=(int)floor(s->e->v.origin[0]);self[1]=(int)floor(s->e->v.origin[1]);self[2]=(int)floor(s->e->v.origin[2]+s->e->v.mins[2]);
    goal[0]=(int)floor(p->v.origin[0]);goal[1]=(int)floor(p->v.origin[1]);goal[2]=(int)floor(p->v.origin[2]+p->v.mins[2]);
    /* ARCHER-WAITS-UNDER-PLAYER-79: on the room's path grid it walks to the way's next point, whatever its gap to the
     * target on the level (under it that gap is small) */
    on_way=way_goal(s,p,dz,0,goal);
    if(on_way)s->turn_on=2;
    /* the action loop (v0.0.74): the step stops at KEEP from the bounds (the action's range, or 64 units when closing) */
    step=fighter_step(s,dt);
    if(on_way){int left=AW_PathLength(goal[0]-self[0],goal[1]-self[1]);if(step>left)step=left;}
    else if(step>(int)(gap-keep))step=(int)(gap-keep);
    if(step<1)step=1;
    if(aw_chim_ground && !aw_chim_ground(s->e->v.origin)){
        /* CREATURE-HOSTILE-FLEES-67: beyond the collision, straight at its target (offground_move above); its refused
         * steps in a row count as the path finder's stalls */
        if(!s->off_ground){
            s->off_ground=1;s->off_stalls=0;
            AW_PathReset(&s->path,(int)floor(s->e->v.origin[0]),(int)floor(s->e->v.origin[1]));
        }
        moved=offground_move(s,p->v.origin[0],p->v.origin[1],p->v.origin[2]+p->v.mins[2],(float)step);
        if(moved)s->off_stalls=0;          /* a step, or a wait on something built */
        else if(++s->off_stalls>=OFFGROUND_STALLS){s->off_stalls=0;lost=1;offground_lost++;}
        moved=moved>0;
    }else{
        /* the collision holds it again (the ring came to it): on its floor first */
        if(s->off_ground && offground_land(s,offground_over(s->e)))self[2]=(int)floor(s->e->v.origin[2]+s->e->v.mins[2]);
        io.context=s->e;io.sweep=sweep;io.cell=cell;
        pass_player(1);
        if(AW_PathThink(&s->path,&io,self,goal,step,&heading)){
            vec3_t move;
            move[0]=aw_path_fan[heading][0]*step/(float)AW_PATH_FAN_RADIUS;
            move[1]=aw_path_fan[heading][1]*step/(float)AW_PATH_FAN_RADIUS;move[2]=0;
            before=aw_sv_move_calls;
            moved=AW_ActorStep(s->e,move,host_frametime>0?host_frametime:dt);
            cost.traces+=aw_sv_move_calls-before;
            if(moved)s->off_ground=0;      /* the step found the floor its landing did not */
        }
        pass_player(0);
    }
    s->f.moving=(unsigned char)moved;
    /* PROTOTYPE diagnostics (branch v0.0.46-type1-stateful, COMBAT-CHASE-CHIM-STUCK-46): "aw_combat_cmd readout 2"
     * is not a toggle word, so the cvar is set directly: aw_combat_readout 2 prints every chase think. */
    if(readout.value>=2){
        trace_t t;vec3_t end;edict_t *se=s->e;
        VectorCopy(se->v.origin,end);end[2]-=8.75f;
        t=SV_Move(se->v.origin,se->v.mins,se->v.maxs,end,MOVE_NORMAL,se);
        Con_Printf("chase %s: mode %d step %d moved %d at %ld %ld %ld goal %ld %ld %ld onground %d hull %ld..%ld below frac %ld/100 solid %d/%d normz %ld/100 hit %d\n",
            s->f.name,(int)s->path.mode,step,moved,(long)s->e->v.origin[0],(long)s->e->v.origin[1],(long)s->e->v.origin[2],
            (long)goal[0],(long)goal[1],(long)goal[2],((int)s->e->v.flags&FL_ONGROUND)!=0,(long)s->e->v.mins[2],(long)s->e->v.maxs[2],
            (long)(t.fraction*100),(int)t.startsolid,(int)t.allsolid,(long)(t.plane.normal[2]*100),t.ent!=NULL);
    }
    /* ARCHER-WAITS-UNDER-PLAYER-79: the room's path grid before the flight; while its way is searched for it stands
     * (the path finder stays lost meanwhile) */
    if((lost || s->path.mode==AW_PATH_LOST) && !way_goal(s,p,dz,1,goal)){
        totals.npc_flees++;
        /* CREATURE-HOSTILE-FLEES-67: where it gave up, so a sighting carries its own numbers (2026-11-18's sessions on
         * the dev2 image fled 0 times: one scamp on the arena's flat floor, three at once, two on the ground of the
         * maintainer's cliff racer picture): its place and the player's, the gap between the bodies and the height of
         * the player's feet over its feet (a player on a rock above its reach is the original's case to flee) */
        if(readout.value)Con_Printf("Combat: %s cannot reach you and flees (at %ld %ld %ld, you at %ld %ld %ld; gap %ld, "
            "your feet %+ld)\n",s->f.name,(long)s->e->v.origin[0],(long)s->e->v.origin[1],(long)s->e->v.origin[2],
            (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],(long)gap,(long)dz);
        voice(s->e,AW_VOICE_FLEE);
        /* the action loop (v0.0.74): as a chosen flight (attack 307-360): its 3 s, then weighed again */
        set_state(s,S_FLEE,G_RUN);s->act=ACT_FLEE;s->act_until=(float)sv.time+FLEE_COOLDOWN;s->turn_on=0;s->shown=-1;
        away_mark(s,p,AWAY_UNREACHABLE);   /* COMBAT-MUSIC-NEVER-ENDS-65: the battle music's hold starts */
        return;
    }
    if(moved && s->group!=G_RUN)set_state(s,S_CHASE,G_RUN);
    else if(!moved && s->state!=S_BLOCK && s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);
}
/* SV_Physics, after the entities and the companion. */
void AW_CombatPhysics(void) {
    edict_t *p;int i,any=0,fought=0;float dt=(float)host_frametime,interval;double t0,f0,fd0,b0;unsigned int allow=~0u;
    hurt_say();   /* FIGHTALL-ALLY-IN-LINE-STALL-74: the spells' damage on the player, said once a second */
    if(!combat_on.value || !(p=player()))return;
    /* Only for a spawned player (MUSIC-DEATH-TRACK-RANDOM-60): a new map's settle frames (sv_main.c SV_SpawnServer runs
     * SV_Physics twice) and the signon frames after "connect local" see the fresh client edict at health 0 before
     * Host_Spawn_f gives it back (aw_scene.c), and the old map's slots before AW_CombatSceneSpawn empties them: that
     * read as the player's death and played the death track on an area change. */
    if(!svs.clients[0].active || !svs.clients[0].spawned)return;
    aw_combat_dice=dice_cvar.value!=0;
    for(i=0;i<FIGHTS;i++)fought+=slots[i].e!=NULL;
    /* slice 3: this frame's account (only while anyone fights), and the fighters that may think in it */
    if(fought){
        int cap=(int)think_cap.value;
        memset(&frame_now,0,sizeof(frame_now));frame_now.frame=(long)host_framecount;f0=Sys_FloatTime();fd0=disk_wait();
        if(cap>0){
            int due=0,share,j,last=-1;
            for(i=0;i<FIGHTS;i++)due+=slots[i].e && !slots[i].e->free && !slots[i].passive && sv.time>=slots[i].next_think;
            share=AW_CombatThinkShare(due,cap,(float)host_frametime);
            if(share<due){
                allow=0;
                for(j=0;j<FIGHTS && share>0;j++){
                    i=(think_from+j)%FIGHTS;
                    if(slots[i].e && !slots[i].e->free && !slots[i].passive && sv.time>=slots[i].next_think){allow|=1u<<i;share--;last=i;}
                }
                if(last>=0)think_from=(last+1)%FIGHTS;
                think_frames_capped++;
            }
        }
    }else f0=fd0=0;
    for(i=0;i<FIGHTS;i++){
        slot_t *s=&slots[i];
        if(!s->e)continue;
        if(s->e->free){items_hide(s);memset(s,0,sizeof(*s));continue;}
        /* COMBAT-ACTOR-VS-ACTOR-62: a fight against another actor ends when that actor is dead or gone (OpenMW
         * aicombat.cpp: the package ends with its target); the slot is released, the actor calms down */
        if(s->target_num && s->state!=S_DEAD && !s->f.dead && !actor_target(s)){release(s);continue;}
        any=any || (!s->target_num && !s->passive);
        /* MAGIC-PARALYZE-DOES-NOT-HOLD-72: held: no clock, no blow or release, no think, no frame (paralysis_holds) */
        if(paralysis_holds(s)){s->f.moving=0;held_frames++;AW_ItemsUpdate(s->e,s->item);continue;}
        s->state_time+=dt;
        if(s->state==S_SWING){
            if(!s->struck && s->state_time>=s->swing_time*s->swing_hit){   /* this swing's own clock (swing_clock) */
                s->struck=1;b0=Sys_FloatTime();
                /* INVISIBILITY-NEVER-BROKEN-75: the release of a fighter's blow or shot */
                if(aw_combat_invisibility_break)aw_combat_invisibility_break(s->e,"an attack");
                if(s->shooting){   /* the release: at its target, the player or (ACTOR-SHOTS-ONLY-AT-PLAYER-69) an actor */
                    if(s->target_num){slot_t *v=actor_target(s);if(v)shot_fire(s,v->e);}
                    else if(!you.dead && !((int)p->v.flags&FL_NOTARGET))shot_fire(s,p);
                }
                else if(s->target_num){slot_t *v=actor_target(s);if(v)npc_strike_actor(s,v);}
                else if(!you.dead && !((int)p->v.flags&FL_NOTARGET))npc_strike(s,p);
                frame_now.part[FP_BLOW]+=Sys_FloatTime()-b0;
            }
            if(s->state_time>=s->swing_time){
                /* a hit recovery under the swing ends with it (ACTOR-HIT-CANCELS-OWN-ATTACK-69, set_state) */
                s->f.attacking=0;s->shooting=0;set_state(s,S_CHASE,G_IDLE);s->f.staggered=0;
                s->cooldown=attack_delay(s);   /* a person's or a creature's (v0.0.74) */
            }
        }
        /* NPC-NO-SPELLCASTING-65: a cast leaves on its release key, then the group's rest, then the next action */
        if(s->state==S_CAST){
            if(!s->cast_left && s->state_time>=s->cast_release){
                /* NPC-USE-MAGIC-ITEMS-74: a magic item's cast has its own release (no roll, its charge);
                 * the action loop (v0.0.74): at the actor it fights too, whatever became of the player */
                if(s->target_num || !you.dead){b0=Sys_FloatTime();if(s->casting_item)item_release(s);else cast_release(s);frame_now.part[FP_CAST]+=Sys_FloatTime()-b0;}
                else s->cast_left=1;
            }
            if(s->state_time>=s->cast_end){
                s->f.attacking=0;set_state(s,S_CHASE,G_IDLE);s->f.staggered=0;
                s->cooldown=attack_delay(s);   /* a person's or a creature's (v0.0.74) */
            }
        }else if(s->cast_look){AW_MagicCastLookRelease(s->cast_look,-1);s->cast_look=0;}   /* interrupted (a hit) */
        /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight has no think of the fight (no target, no attack
         * timer, no swing); it is never down or staggered (it plays no knock or hit group) and stands on its idle */
        if(s->passive){s->f.knocked=0;s->f.staggered=0;s->f.attacking=0;passive_frames++;}
        else if(sv.time>=s->next_think && !(allow>>i&1))thinks_held++;   /* the think cap: its turn comes in a following frame */
        else if(sv.time>=s->next_think){
            int state=s->state;double d0=disk_wait();
            interval=think_interval.value<.05f?.05f:think_interval.value>.2f?.2f:think_interval.value;
            dt=(float)(sv.time-s->last_think);if(dt>.3f)dt=.3f;if(dt<0)dt=interval;
            s->last_think=(float)sv.time;s->next_think=(float)sv.time+interval;
            t0=Sys_FloatTime();
            {slot_t *v=s->target_num?actor_target(s):NULL;if(!s->target_num || v)think(s,v?v->e:p,dt);}
            t0=Sys_FloatTime()-t0;
            cost.thinks++;cost.seconds+=t0;if(t0>cost.max)cost.max=t0;
            frame_now.part[FP_THINK]+=t0;frame_now.thinks++;
            if(t0>think_worst.seconds){
                think_worst.seconds=t0;think_worst.disk=disk_wait()-d0;think_worst.frame=(long)host_framecount;
                think_worst.state=(unsigned char)state;
                strncpy(think_worst.name,s->f.name,sizeof(think_worst.name)-1);think_worst.name[sizeof(think_worst.name)-1]=0;
            }
            dt=(float)host_frametime;
            /* the action loop (v0.0.74, slice g): it cannot fight its target: its fight ends (fight_check) */
            if(s->give_up){if(enemy==s->e)enemy=NULL;release(s);continue;}
        }
        /* the action loop (v0.0.74): it turns to its target at its own rate every frame (smoothTurn) while it
         * chases, blocks, swings or casts; its think says when (turn_on) */
        if(s->turn_on && !s->passive && (s->state==S_CHASE || s->state==S_BLOCK || s->state==S_SWING || s->state==S_CAST)){
            slot_t *v=s->target_num?actor_target(s):NULL;
            if(v || !s->target_num)turn_frame(s,v?v->e:p,(float)host_frametime);
        }
        if(s->state==S_SWING)s->group=G_ATTACK;
        animate(s);
        if(s->state==S_DEAD)body_rest(s);   /* CORPSE-SINKS-INTO-GROUND-70: the body on the ground where it lies */
        if(s->state==S_KNOCK)knock_rest(s,0);   /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: so is a knocked actor's */
        /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: a set held out of the hand longer than any draw (the kit stopped driving
         * the actor mid-draw) goes into it */
        if(s->items_held && sv.time>=s->items_hold_until){items_drawn(s,1);s->items_held=0;}
        /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: a weapon put away for the spell stance comes back once the fight holds it
         * again and the send is not bringing the stance round (the kit stopped driving the actor) */
        if(s->item_model[0]>0 && !s->items_held && s->f.weapon && !spell_stance(s) && !AW_AnimKitStanceWaits(s->e,0))
            AW_CombatSpellHand(s->e,1);
        /* ARENA-RANGED-NO-AMMO-69: a put-away for the fists that no detach key ended goes now */
        if(s->stowing && sv.time>=s->stow_until){s->stowing=0;(void)AW_ItemsWield(s->e,s->item,-1);}
        AW_ItemsUpdate(s->e,s->item);
    }
    sheathes_update(1);                                /* the sets being put away follow their hands */
    shots_update(p,(float)host_frametime);            /* ACTOR-RANGED-COMBAT-MISSING-66: the shots in flight */
    b0=fought?Sys_FloatTime():0;
    /* The player: punch, fatigue return, the knockout clock. */
    if((watching || p->v.button0 || any) && !you_valid && AW_CombatSettingsLoad()){AW_CombatPlayerSheet(&you);you_valid=1;}
    if(you_valid){
        you_refresh(&you);   /* HAND-TO-HAND-NO-HIT-64: the live attributes and skills, not the fight's start */
        you.health=p->v.health;
        if(you.health<=0)you.dead=1;
        if(!you.dead){
            if(you.fatigue<0 && !you.knocked)you.knocked=2;
            if(AW_CombatRecover(&aw_combat_settings,&you,(float)host_frametime) && readout.value)Con_Printf("Combat: you get up\n");
            if(you.knocked==1 && sv.time>=totals.player_down_until){you.knocked=0;if(readout.value)Con_Printf("Combat: you get up\n");}
            if(!you.knocked && (watching || p->v.button0))watch_punch(p);
            player_dodge_step(p,(float)host_frametime);
            if(aw_character.valid)aw_character.current[2]=you.fatigue;
        }
        player_down_view(p);
        if(!any && !watching && !pv.view_saved && you.fatigue>=you.fatigue_max)you_valid=0;
    }else if(aw_character.valid && aw_character.current[2]<aw_character.maximum[2] && settings_ok){
        /* No fight: the player's fatigue still returns (Actors::calculateRestoration). */
        aw_fighter_t f;AW_CombatPlayerSheet(&f);AW_CombatRecover(&aw_combat_settings,&f,(float)host_frametime);
        aw_character.current[2]=f.fatigue;
    }
    if(enemy && (enemy->free || sv.time>=enemy_until))enemy=NULL;
    if(fought){t0=Sys_FloatTime();frame_now.part[FP_YOU]=t0-b0;b0=t0;}
    /* Battle music while anyone fights the player (OpenMW music.lua:
     * the battle playlist is active while an actor has combat targets). COMBAT-MUSIC-NEVER-ENDS-65: within the
     * processing range, and with the hold for a fighter that fled (music_counts); asked every frame, so a teleport ends
     * it in the next one (a door's new map ends it in AW_CombatSceneSpawn) */
    if(music.value){
        int want=!you.dead && music_counts(p,NULL,NULL)>0;
        if(you_valid && you.dead){if(!dead_music){dead_music=1;AW_MusicDeath();}}
        else if(want!=battle){
            battle=want;AW_MusicCombat(want);
            if(!want && AW_CombatHostiles()){   /* it ends while fighters remain: why, on the fight's readout */
                int beyond=0,away=0;music_counts(p,&beyond,&away);
                if(away)music_hold_ends++;
                if(readout.value)Con_Printf("Combat: the battle music ends: %d still fighting you, %d beyond %ld units, "
                    "%d fled %.0f s ago or more with no attack, blow or approach since (dbg combat music)\n",
                    AW_CombatHostiles(),beyond,(long)PROCESSING_RANGE,away,(double)music_hold);
            }
        }
    }
    /* slice 3: the frame's account closes; the worst of the encounter is kept for "dbg combat" */
    if(fought){
        t0=Sys_FloatTime();frame_now.part[FP_MUSIC]=t0-b0;
        frame_now.total=t0-f0;frame_now.disk=disk_wait()-fd0;
        if(frame_now.total>frame_worst.total)frame_worst=frame_now;
    }
}
/* HUD::setEnemy / updateEnemyHealthBar: shown fNPCHealthBarTime seconds
 * after the player's last attempt in reach, fading over the last
 * fNPCHealthBarFade seconds. */
int AW_CombatEnemyBar(float *fraction,float *alpha) {
    slot_t *s;float left;
    if(!enemy || !(s=slot_of(enemy)) || !sv.active || AW_PlayerDead())return 0;
    left=enemy_until-(float)sv.time;if(left<0)return 0;
    *fraction=s->f.health_max>0?s->f.health/s->f.health_max:0;
    *alpha=aw_combat_settings.fNPCHealthBarFade>0?left/aw_combat_settings.fNPCHealthBarFade:1;
    if(*alpha>1)*alpha=1;
    return 1;
}
/* DBG-COMBAT-CAMERA-73 (aw_view.c, dbg cam fight): the actor the enemy health bar shows now (the player's last attempt
 * in reach, his shot or his harmful spell on it, HUD::setEnemy), while the bar shows and it fights alive in its slot;
 * NULL otherwise. Declared there, not in aw_combat.h (the CHIM world stage keys that header). */
edict_t *AW_CombatEnemyNow(void);   /* its prototype here, as above */
edict_t *AW_CombatEnemyNow(void) {
    slot_t *s;
    if(!enemy || enemy->free || !(s=slot_of(enemy)) || s->f.dead || s->state==S_DEAD || !sv.active || AW_PlayerDead() ||
       enemy_until<(float)sv.time)return NULL;
    return enemy;
}
int AW_CombatAiLoaded(void) {return AW_CombatSettingsLoad() && ai_ok;}
/* WEREWOLF-FORM-NO-REACTION-71 (aw_combat_were.h): the Fight a person adds against the player in werewolf form or known as
 * a werewolf (isAggressive 632-646); one flag and, for the known mark, the host's kept global: no file read */
int AW_CombatWerewolfFightAdd(int npc) {
    int known=npc && !aw_move_werewolf && aw_combat_known_werewolf && aw_combat_known_werewolf();
    return AW_CombatWerewolfFightMod(npc,aw_move_werewolf!=0,known,(int)were_fight_mod);
}
/* Aggro on sight (aw_combat.h): OpenMW Actors::engageCombat's check against the player, run by the caller on the
 * engage timer (actor.hpp mEngageCombat: every 1 s, deviating by 0.25 s). A person's rating adds the werewolf's
 * (AW_CombatWerewolfFightAdd, WEREWOLF-FORM-NO-REACTION-71); a creature's never. The rating's line is
 * AW_CombatAttacksOnSight (aw_combat_rules.c), the same test dbg spawn's Hostile / Not hostile buttons show
 * (GYM-MENU-SPAR-PICKER-75); declared here, as aw_combat.h is keyed by the CHIM world stage. */
int AW_CombatAttacksOnSight(int rating);
int AW_CombatAggro(edict_t *e,const aw_fighter_t *sheet,const char *layout,int disposition,int *rating,float *distance) {
    edict_t *p=player();float d;int r,were;vec3_t from,to;trace_t tr;aw_fighter_t f;
    if(rating)*rating=0;
    if(distance)*distance=0;
    if(!e || e->free || !sheet || !p)return -1;
    if(slot_of(e))return 1;
    if(!combat_on.value || !AW_CombatAiLoaded() || p->v.health<=0)return -1;
    d=original_distance(e,p);were=sheet->creature?0:AW_CombatWerewolfFightAdd(1);
    r=AW_CombatFightRating(&aw_combat_ai,sheet->fight,disposition,d)+were;
    if(rating)*rating=r;
    if(distance)*distance=d;
    if(!AW_CombatAttacksOnSight(r) || sheet->dead)return 0;
    if((int)p->v.flags&FL_NOTARGET)return 0;
    if(AW_Vanished(p))return 0;   /* DBG-VANISH-72: an invisible player is not seen (OpenMW engageCombat) */
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72 (OpenMW 0.51 combat.cpp isAggressionCapable): an actor that cannot fight never
     * starts a fight on sight (AW_CombatCannotFight) */
    if(AW_CombatCannotFight(sheet,AW_ActorStationary(e))){passive_aggro++;return 0;}
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (isAggressionCapable 614-618): nor one under its own kind's Calm */
    {int mod[2];if(aw_combat_ai_effects && (aw_combat_ai_effects(e,mod)&AW_AI_FX_CALM)){calm_aggro++;return 0;}}
    /* World::getLOS: eye to eye, the world only (actors do not block) */
    VectorCopy(e->v.origin,from);from[2]+=e->v.maxs[2]*.9f;
    VectorCopy(p->v.origin,to);to[2]+=p->v.view_ofs[2];
    tr=SV_Move(from,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,e);
    if(tr.fraction<1 || tr.startsolid || tr.allsolid)return 0;
    /* the action loop (v0.0.74, slice g; actors.cpp engageCombat 709-714): none on a player hidden by magic (no
     * awareness roll there), nor on one it cannot fight (can_fight; in sight here) */
    if(target_hidden(p)){hidden_aggro++;return 0;}
    if(can_fight(e,kinds_of(e),attack_distance(ACT_WEAPON,sheet,0),1,p,0)!=CF_YES){cannot_aggro++;return 0;}
    f=*sheet;f.aware=1;
    {char why[128];   /* a caller's own word first (its conversation, AW_MwscriptSpeakerAggro), else on sight */
     sprintf(why,"%.48s (Fight %d, rating %d at %d units)",engage_cause[0]?engage_cause:"on sight",(int)f.fight,r,(int)d);
     AW_CombatEngageCause(why);}
    if(!AW_CombatEngage(e,&f,layout))return -1;
    if(were && r-were<100)were_aggro_starts++;   /* the werewolf's Fight alone made it attack */
    if(readout.value)Con_Printf("Combat: %s attacks on sight (Fight %ld, rating %ld at %ld%s)\n",f.name,(long)f.fight,(long)r,
                                (long)d,were?", a werewolf's +Fight in it":"");
    return 1;
}
int AW_CombatActorFleeing(edict_t *e) {slot_t *s=e?slot_of(e):NULL;return s && s->state==S_FLEE && !s->f.dead;}
/* FIGHT-WALKS-AT-ARCHER-79: E is in the fight and its next action works from afar (a bow, a crossbow, something
 * thrown, a spell or a magic item cast at a distance). Declared in aw_fight.c, not in aw_combat.h (the CHIM world
 * stage keys that header) */
int AW_CombatActorFromAfar(edict_t *e);   /* its prototype here, as AW_CombatSwingClock's */
int AW_CombatActorFromAfar(edict_t *e) {
    slot_t *s=e?slot_of(e):NULL;
    return s && !s->f.dead && s->state!=S_FLEE && action_ranged(s);
}
void AW_CombatCost(float *per_second,float *ms_mean,float *ms_max,int *fighters) {
    double span=sv.time-totals.started;
    if(span<.001)span=.001;
    if(per_second)*per_second=(float)(cost.thinks/span);
    if(ms_mean)*ms_mean=(float)(cost.thinks?cost.seconds*1000/cost.thinks:0);
    if(ms_max)*ms_max=(float)(cost.max*1000);
    if(fighters)*fighters=AW_CombatHostiles();
}
/* GAENOR-ATTACKS-AT-START-67: sv_main.c SV_SpawnServer, before the new map's entities spawn (beside the other
 * modules' "drop every edict pointer kept from the old server"). The slots, the enemy bar's actor, the retry's actors
 * and the shots in flight name edicts of the old server; the new map's edicts take the same places in memory, so a
 * kept slot read as a fight of the new map's actor at that edict number: the actors' change list captured it as
 * fighting during the map's first window tick (aw_actors.c Tick, inside the player's scene set-up, before
 * AW_CombatSceneSpawn below), and its row then started that fight (ApplyLoaded): the two fabricants fighting in the
 * Plaza became both Gaenors of the Temple Courtyard. Every fight of the old map is on its actors' rows already
 * (captured each tick), so nothing is lost here. The rest of the scene set-up (music, the view, the settings mark)
 * stays with AW_CombatSceneSpawn. */
static unsigned long server_resets,stale_dropped;
void AW_CombatServerReset(void);    /* its prototype here: aw_combat.h is keyed by the CHIM world stage (sv_main.c) */
void AW_CombatServerReset(void) {
    int i;
    for(i=0;i<FIGHTS;i++)if(slots[i].e){stale_dropped++;memset(&slots[i],0,sizeof(slots[i]));}
    enemy=NULL;memset(&retry,0,sizeof(retry));shots_clear();server_resets++;
    player_tried=0;   /* the action loop (v0.0.74): the player's hit attempt actor named an edict of the old server */
    memset(sheathes,0,sizeof(sheathes));   /* the old edicts are gone with the server (never freed again here) */
    memset(bodies,0,sizeof(bodies));       /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: the bodies' sets too */
    /* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: and what hurt him last, the old map's: the new map's clock starts again and
     * passes its time (up to 30e2c3b714 a death there named the old map's hurt) */
    memset(&hurt_last_seen,0,sizeof(hurt_last_seen));
    if(aw_combat_hit_seen)aw_combat_hit_seen(NULL,NULL,NULL,0);   /* and the last hit of dbg playstate */
}
/* ACTOR-HEALTH-STATES-74 H2: every fight's sheet onto its record. Before a place unloads (aw_save.c AW_SaveLeave: the
 * slots are emptied after it with no release, AW_CombatServerReset, AW_CombatSceneSpawn) and before a save copies the
 * records (aw_mwhost.c actor_records_export): a blow of this frame, which no frame's sync has carried yet, is kept.
 * Declared by its callers: aw_combat.h is keyed by the CHIM world stage. */
void AW_CombatSheetsStore(void);
void AW_CombatSheetsStore(void) {int i;for(i=0;i<FIGHTS;i++)if(slots[i].e)sheet_store(&slots[i],"all");}
/* aw_scene.c: a new map; the old edicts are gone. */
void AW_CombatSceneSpawn(void) {
    int i;for(i=0;i<FIGHTS;i++)memset(&slots[i],0,sizeof(slots[i]));
    memset(sheathes,0,sizeof(sheathes));   /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the old map's sets are gone with it */
    memset(bodies,0,sizeof(bodies));       /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: and the bodies' (laid again with it) */
    memset(&pv,0,sizeof(pv));block_shown_until=0;settings_tried=0;
    AW_FightWayForget(-1);      /* ARCHER-WAITS-UNDER-PLAYER-79: the old map's path grid and the ways over it */
    sounds_warmed=0;            /* the new area's first sheet looks at the fight's sounds again */
    memset(&start_now,0,sizeof(start_now));memset(&start_worst,0,sizeof(start_worst));think_from=0;
    enemy=NULL;you_valid=0;memset(&retry,0,sizeof(retry));shots_clear();
    memset(&hurt_last_seen,0,sizeof(hurt_last_seen));   /* ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: as the server reset */
    if(battle){battle=0;AW_MusicCombat(0);}
}

/* ---- dbg combat ---- */
static void report(void) {
    int i;double span=sv.time-totals.started;if(span<.001)span=.001;
    AW_CombatSettingsLoad();             /* before any fight the settings are not read yet: say what the image holds */
    Con_Printf("Combat %s, readout %s, music %s, seed %lu (aw_combat_seed %ld)\n",combat_on.value?"on":"off",
        readout.value?"on":"off",music.value?"on":"off",seed_used,(long)seed_cvar.value);
    Con_Printf("Blocking: %s%s; blocks: you %lu, NPCs %lu; guards %lu\n",block_cvar.value?"hold to block (AmiWind)":"automatic (original)",
        AW_CombatGuarding()?", guarding":"",totals.player_blocks,totals.npc_blocks,totals.guards);
    /* ACTOR-BLOCK-RULES-DIFFER-69, CREATURE-SHIELD-NEVER-BLOCKS-69 */
    Con_Printf("Blocks in the middle of the defender's own swing or cast (it goes on) %lu; creature sheets with a shield "
        "%lu\n",blocks_under_attack,creature_shields);
    /* ACTOR-HIT-CANCELS-OWN-ATTACK-69 */
    Con_Printf("Hits in the middle of the victim's own swing or cast (it goes on): a person's recovery under it %lu, an "
        "attacking creature's none %lu\n",hits_under_attack,hits_attacking_creature);
    /* ACTOR-KNOCKOUT-NO-GET-UP-69 */
    Con_Printf("Get-ups after a knockout %lu (ended as the knockout group reached its stop key %lu, the others at the "
        "knock group's end)\n",knockouts_up,knockouts_up_kit);
    /* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69 */
    Con_Printf("Creature swings with their own attack groups, the attack shown and its damage one roll %lu\n",own_attack_swings);
    /* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69 */
    Con_Printf("Your first blows or shots on an actor in no fight %lu, unaware of you (a critical strike) %lu; awareness "
        "check %s\n",opening_blows,opening_unaware,aw_combat_noticed?"connected":"not connected (always noticed)");
    /* SUMMONED-CREATURES-62 */
    Con_Printf("Your blows and harmful spells on your own summon in no fight that started no fight (friendly) %lu; hit "
        "attempts reported %s\n",friendly_blows,aw_combat_hit_attempt?"connected":"not connected");
    Con_Printf("Flee by rating: %s; aggro and flee settings %s; flees %ld\n",flee_on?"on":"off",
        ai_ok?"loaded":"missing (rebuild the image)",(long)totals.npc_flees);
    /* CREATURE-HOSTILE-FLEES-67 */
    Con_Printf("Chases beyond the collision: %lu steps (%lu on the far terrain layer), refused at water %lu and at a rise "
        "too steep %lu, gave up and fled %lu; %lu stood on the held ground (%lu found no floor); waited on something "
        "built %lu times\n",offground_steps,offground_layer,offground_water,offground_steep,offground_lost,
        offground_landed,offground_missed,offground_waits);
    /* ARCHER-WAITS-UNDER-PLAYER-79 */
    {unsigned long w[AW_WAY_COUNTS];AW_FightWayCounts(w);
     Con_Printf("Ways over the room's path grid: %s; plans %lu, taken %lu, points walked to %lu, ended %lu, given up %lu, "
         "none found %lu; the grid held: %lu points, %lu bytes; search weight in a frame: %lu at most (limit %d)\n",
         ways_on?"on":"off (dbg combat ways on)",
         w[AW_WAY_PLANS],w[AW_WAY_TAKES],w[AW_WAY_POINTS],w[AW_WAY_ENDS],w[AW_WAY_GIVEN_UP],w[AW_WAY_REFUSED],
         w[AW_WAY_GRID],w[AW_WAY_BYTES],w[AW_WAY_PEAK],AW_WAY_FRAME);}
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 */
    Con_Printf("Fight and Flee effects: %s; fights on sight refused under a Calm %lu, flee decisions with a changed Flee %lu\n",
        aw_combat_ai_effects?"connected":"not connected",calm_aggro,ai_flee_reads);
    Con_Printf("Sounds: %s\n",sounds_on?"as OpenMW (dbg combat sounds on)":"one per outcome (dbg combat sounds off)");
    /* PLAZA-FABRICANTS-LIVE-AT-START-67, GAENOR-ATTACKS-AT-START-67 */
    Con_Printf("Disabled actors: %lu fights refused; server spawns %lu, old fight slots dropped %lu\n",disabled_refused,
        server_resets,stale_dropped);
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72 */
    Con_Printf("Actors that cannot fight: %d in a slot now, %lu taken in, %lu combat states refused, %lu fights on sight "
        "refused, %lu fight frames stood\n",AW_CombatPassives(),passive_engages,passive_states,passive_aggro,passive_frames);
    /* MAGIC-PARALYZE-DOES-NOT-HOLD-72 */
    Con_Printf("Paralysed fighters: %lu held, %lu fight frames held where they stood\n",held_starts,held_frames);
    Con_Printf("Best attack: %s; hit contact: %s (swings found by the cone %ld)\n",player_best_enabled()?"on":"off",
        contact_on?"cone when the crosshair misses":"crosshair only",(long)totals.player_contacts);
    /* PLAYER-MELEE-MISSES-LOW-CREATURE-73 */
    Con_Printf("Melee hits: %s; blows found by the crosshair's column %lu, by its ray %lu, by the Morrowind cone %lu, by larger hitboxes %lu\n",
        melee_cvar.value==2?"Larger hitboxes (extra aim tolerance for small creatures)":
        melee_cvar.value?"Morrowind cone (the nearest actor in reach in the original's cone; dbg combat melee exact)":
        "exact (the crosshair's column, the original's vertical tolerance; dbg combat melee cone)",melee_column,melee_ray,
        melee_cone,melee_large);
    Con_Printf("Spells: %s; spell choices %lu, casts %lu, failed %lu (ratings %lu; all actors' casts %lu; spell reads %lu, at the fight's start only)\n",
        spells_on?"fighters cast the spells they know (dbg combat spells off: weapons only)":"weapons only",
        totals.npc_spell_choices,totals.npc_casts,totals.npc_cast_fails,spell_ratings,AW_CastActorCasts(),totals.npc_spell_reads);
    Con_Printf("Spell damage on you: %lu steps of damage effects took %.1f health, taken as the blows' is\n",hurt_steps,
        hurt_total);
    /* NPC-DRINK-POTIONS-74 */
    Con_Printf("Potions: %s; weighed %lu times, drunk %lu; carried items asked %lu, potion kinds read %lu (%lu past the "
        "slot's list)%s\n",potions_on?"fighters drink the potions they carry (dbg combat potions off: never)":"never drunk",
        potion_weighs,potion_drinks,potion_reads,potion_kinds,potion_left_out,
        aw_combat_potion_effects?"":"; no item catalogue connected");
    /* NPC-USE-MAGIC-ITEMS-74 */
    Con_Printf("Magic items: %s; taken up %lu times, cast %lu (scrolls used up %lu, too little charge %lu); enchanted "
        "items asked %lu, kept %lu (%lu past the slot's list)%s\n",
        items_on?"fighters use their Cast When Used and Cast Once items against their enemy (dbg combat items off: never)":
        "never used",item_picks,item_casts,item_scrolls,item_spent,item_reads,item_kinds,item_left_out,
        aw_combat_item_magic?"":"; no enchantment table connected");
    /* the action loop (v0.0.74) */
    Con_Printf("Actions: weighed %lu times at the reactions (weapon %lu, spell %lu, magic item %lu, potion %lu, flight %lu; "
        "a spell or item chosen out of its range %lu); sight tested %lu times, blocked %lu; thinks a due reaction waited "
        "for the turn %lu, frames turning at the full rate %lu; closing steps %lu\n",act_weighs,act_kinds[ACT_WEAPON],
        act_kinds[ACT_SPELL],act_kinds[ACT_ITEM],act_kinds[ACT_POTION],act_kinds[ACT_FLEE],out_of_range,sight_tests,
        sight_blocked,turn_waits,turn_limited,closing_steps);
    /* v0.0.74: the attack delays by kind (startAttackIfReady 697-699) and the casts with no attack line (677-684) */
    if(delay_creature>=0)
        Con_Printf("Attack delays: %lu after a person's attack (fCombatDelayNPC %.2f), %lu after a creature's "
            "(fCombatDelayCreature %.2f), counted down at %lu reactions; casts with no attack line (first effect not on "
            "Target) %lu\n",delays_npc,(double)aw_combat_settings.fCombatDelayNPC,delays_creature,(double)delay_creature,
            delay_steps,spell_lines_kept);
    else Con_Printf("Attack delays: %lu after a person's attack, %lu after a creature's, all fCombatDelayNPC %.2f (the "
            "image has no fCombatDelayCreature: rebuild it), counted down at %lu reactions; casts with no attack line "
            "%lu\n",delays_npc,delays_creature,(double)aw_combat_settings.fCombatDelayNPC,delay_steps,spell_lines_kept);
    /* the action loop (v0.0.74, slice g): canFight at the reactions and before a fight on sight */
    Con_Printf("Can fight: asked %lu times at the reactions; cannot, the target %lu hidden, %lu out of the water, %lu "
        "walking on the water, %lu swimming, %lu levitating above, %lu straight above or below; %lu flights, %lu fights "
        "ended; on sight, none on a hidden player %lu, none it cannot fight %lu; hit attempts %lu\n",fight_checks,
        cannot[CF_HIDDEN],cannot[CF_DRY],cannot[CF_ON_WATER],cannot[CF_SWIMS],cannot[CF_ABOVE],cannot[CF_OVER],
        cannot_flights,cannot_ends,hidden_aggro,cannot_aggro,hit_attempts);
    /* NPC-WEREWOLF-FIGHTS-ARMED-68: the werewolves in the fights, their claws' multiplier and attack distance */
    {int n=0;for(i=0;i<FIGHTS;i++)n+=slots[i].e!=NULL && slots[i].were;
     Con_Printf("Werewolves: %d fighting with their claws%s; turned in a fight %lu, back %lu (spells put away %lu); claw "
        "blows %lu; claws x%.0f (the global WerewolfClawMult%s), attack distance x%.2f (fCombatDistanceWerewolfMod)\n",n,
        aw_move_werewolf?", and you":"",were_turns,were_backs,were_spells_left,were_claw_blows,(double)claw_mult(),
        aw_combat_claw_mult?"":", the default",(double)(1+were_distance_mod));}
    /* WEREWOLF-FORM-NO-REACTION-71: the people's attack on sight and flight from a werewolf (two prints: one print of many
     * numbers came out garbled on the Amiga) */
    Con_Printf("Werewolf on sight: people's Fight +%d against you now (iWerewolfFightMod %.0f; you %s, %s); fights it "
        "started %lu;",AW_CombatWerewolfFightAdd(1),(double)were_fight_mod,aw_move_werewolf?"in the form":"not in the form",
        aw_combat_known_werewolf && aw_combat_known_werewolf()?"known as a werewolf":"not known",were_aggro_starts);
    Con_Printf(" below level %.0f they flee (iWereWolfFleeMod %.0f%s)\n",(double)were_level,(double)were_flee_mod,
        were_level>0?"":": not in this image, nobody flees a werewolf");
    /* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68 */
    {int used=0;for(i=0;i<FIGHTS;i++)used+=slots[i].e!=NULL;
     Con_Printf("Fight slots: %d in use of %d (aw_combat_slots %d, built for %d); refused for no slot %lu; held items "
        "left out for no spare edict %lu\n",used,slot_cap(),slot_cap(),FIGHTS,full_refused,items_left_out);}
    /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69 */
    {int n=0;for(i=0;i<FIGHTS;i++)n+=sheathes[i].e!=NULL;
     Con_Printf("Draw and put-away: held out of the hand until the draw's attach key %lu times; put away at the detach "
        "key %lu (%d now, %lu by the time limit)\n",items_held_count,sheathes_kept,n,sheathes_timed_out);}
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 */
    Con_Printf("Spell stance: the weapon put away for it %lu times, back in the hand %lu; reactions held for a change "
        "of stance %lu\n",spell_hands,spell_hands_back,stance_waits);
    /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69 (v0.0.72) */
    {int n=0;for(i=0;i<FIGHTS;i++)n+=body_holds(i);
     Con_Printf("Bodies holding what they died holding: %d now; kept from their fight %lu (%lu with the list full); laid "
        "again holding it %lu\n",n,bodies_kept,bodies_full,bodies_laid_armed);}
    for(i=0;i<FIGHTS;i++)if(slots[i].e)Con_Printf(" %s: health %ld/%ld fatigue %ld/%ld %s\n",slots[i].f.name,
        (long)slots[i].f.health,(long)slots[i].f.health_max,(long)slots[i].f.fatigue,(long)slots[i].f.fatigue_max,
        slots[i].f.dead?"dead":slots[i].f.knocked?"down":"fighting");
    if(you_valid)Con_Printf(" You: health %ld/%ld fatigue %ld/%ld\n",(long)you.health,(long)you.health_max,(long)you.fatigue,(long)you.fatigue_max);
    Con_Printf("thinks %lu (%.1f/s) swings %lu move traces %lu; ms/think avg %.3f max %.3f\n",cost.thinks,cost.thinks/span,
        cost.swings,cost.traces,cost.thinks?cost.seconds*1000/cost.thinks:0.0,cost.max*1000);
    /* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68, slice 3: where the time went, and the think cap */
    {double other=frame_worst.total;int k;for(k=0;k<FP_COUNT;k++)other-=frame_worst.part[k];
     if(other<0)other=0;
     Con_Printf("Worst fight frame: %.1f ms at f%ld (disk wait %.1f ms): %d thinks %.1f ms, blows %.1f, casts %.1f, you %.1f, "
        "music %.1f, animation and held items %.1f\n",frame_worst.total*1000,frame_worst.frame,frame_worst.disk*1000,
        frame_worst.thinks,frame_worst.part[FP_THINK]*1000,frame_worst.part[FP_BLOW]*1000,frame_worst.part[FP_CAST]*1000,
        frame_worst.part[FP_YOU]*1000,frame_worst.part[FP_MUSIC]*1000,other*1000);}
    Con_Printf("Worst think: %.1f ms (disk wait %.1f ms) by %s in state %d at f%ld\n",think_worst.seconds*1000,
        think_worst.disk*1000,think_worst.name[0]?think_worst.name:"nobody",(int)think_worst.state,think_worst.frame);
    Con_Printf("Worst frame of fight starts (since the area loaded): %d sheets read, %d fighters engaged, %.1f ms (disk wait "
        "%.1f ms) at f%ld\n",start_worst.sheets,start_worst.starts,start_worst.seconds*1000,start_worst.disk*1000,start_worst.frame);
    /* AMBIENT-SOUND-READ-IN-FRAME-68: what the blows would read, read before them */
    Con_Printf("Before the blows: the fight's sounds looked at %lu times (%lu read from disk then, %s since this area "
        "loaded), the fighters' ability lists asked at %lu fight starts\n",warm_calls,warm_sound_reads,
        sounds_warmed?"done":"not yet",warm_list_calls);
    {int cap=(int)think_cap.value;
     if(cap>0)Con_Printf("Think cap: at most %d thinks a frame, more when a fighter would wait over %.2f s (aw_combat_think_cap "
        "%d); frames capped %lu, think turns held %lu\n",cap,(double)THINK_REACTION,cap,think_frames_capped,thinks_held);
     else Con_Printf("Think cap: off (aw_combat_think_cap 0: every fighter thinks when its time comes)\n");}
    {int n=0;for(i=0;i<AW_PROJECTILES;i++)n+=shots[i].used;
     Con_Printf("Shots: fired %lu, hit you %lu, missed %lu; in flight %d of %d (%ld bytes)\n",shots_fired,shots_hit,
        shots_missed,n,AW_PROJECTILES,(long)sizeof(shots));
     /* ACTOR-SHOTS-ONLY-AT-PLAYER-69 */
     Con_Printf("Shots at actors: fired %lu, hit an actor %lu (rounds kept by it %lu); met an actor in no fight %lu (hit %lu, "
        "killed %lu)\n",shots_at_actors,shots_hit_actors,shots_kept,shots_bystander,shots_bystander_hits,shots_bystander_deaths);
     /* ACTOR-WEAPON-ALWAYS-ORDINARY-69 */
     Con_Printf("Ordinary weapons: an actor's weapon or round is judged by its own flags and enchantment (%s) against a "
        "resistance to ordinary weapons; %lu weapons looked up, %lu of them silver, magical or enchanted\n",
        aw_combat_weapon_flags?"the item catalogue":"no item catalogue: the enchantment alone",normal_reads,normal_special);
     /* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69 */
     Con_Printf("Broken in a fight: %lu weapons and %lu shields of actors, each out of the hand at once\n",broke_weapons,
        broke_shields);
     /* ACTOR-SHOT-HITS-NON-TARGETS-70 */
     Con_Printf("An actor's shots: %s; passed through actors the shooter does not fight %lu (ended among too many %lu)\n",
        shot_pass_on?"through every actor it does not fight (dbg combat shotpass off: the earlier rule)":
        "stopped by the first body on their path (the earlier rule)",shots_passed,shots_pass_ended);
     /* ACTOR-SHOT-FLIGHT-NUMBERS-69 */
     Con_Printf("Shots' flight: an actor aims %s; a thrown weapon at 300 to 1000 units a second, a bow's or crossbow's round "
        "at 400 to 3000; no lifetime, cleared far from you %lu\n",shot_aim_raised?"above its target by the drop (dbg combat "
        "shotaim raised)":"straight at its target (dbg combat shotaim raised: the earlier method)",shots_far_cleared);
     /* PLAYER-RANGED-SHOT-MISSING-70 */
     Con_Printf("Your shots: %lu fired, %lu hit; refused for want of a round %lu; draw and release sounds %lu\n",player_shots,
        player_shot_hits,player_no_round,shot_sounds);
     /* PLAYER-SHOT-ROUND-NOT-KEPT-70 */
     Con_Printf("Your rounds kept by the actors they struck (a quarter of the hits, not an enchanted round): %lu\n",
        player_rounds_kept);
     /* ENCHANTING-61 */
     Con_Printf("Enchanted rounds' Cast When Strikes: %lu cast at a hit, %lu killed by their effects%s\n",shot_charms,
        shot_charm_kills,aw_combat_shot_enchant?"":" (no caster bound)");
     /* SHOT-UNAWARE-MELEE-CRITICAL-70 */
     Con_Printf("Shots on a victim unaware of the shooter %lu, on one knocked down %lu: x fCombatKODamageMult once, never "
        "a blow's critical multiplier\n",shots_unaware,shots_on_downed);
     /* COMBAT-DIFFICULTY-NOT-SCALED-69 */
     Con_Printf("Difficulty %ld (aw_difficulty, Options > Prefs): your hits x %.2f, the hits on you x %.2f; %lu hits "
        "scaled\n",(long)difficulty_cvar.value,
        (double)AW_CombatDifficultyFactor((int)difficulty_cvar.value,DIFFICULTY_MULT,1,0),
        (double)AW_CombatDifficultyFactor((int)difficulty_cvar.value,DIFFICULTY_MULT,0,1),difficulty_scaled);
     /* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 */
     {float r[3];int k;for(k=0;k<3;k++)r[k]=aw_combat_shot_release?aw_combat_shot_release(10+k):-1;
      Con_Printf("Your shots leave at the weapon group's release key %lu times (bow %.2f, crossbow %.2f, thrown %.2f of the "
         "swing; -1 not known yet), at the punch's hit moment (%.2f) %lu times\n",shots_at_release,(double)r[0],
         (double)r[1],(double)r[2],(double)punch_hit.value,shots_at_hit);}}
    /* CORPSE-SINKS-INTO-GROUND-70 */
    Con_Printf("Bodies: %s; rested %lu (where the root lies %lu, stopped short %lu, no travel %lu, stuck %lu, no ground "
               "%lu, in water %lu); origins moved %lu\n",!aw_combat_body_rest?"no rest in this engine":body_rest_on?
               "on the ground where they lie (dbg combat bodyrest off: the earlier method)":"at the height they fell",
               body_rests[1]+body_rests[2]+body_rests[0]+body_rests[3]+body_rests[4]+body_rests[5],body_rests[1],
               body_rests[2],body_rests[0],body_rests[3],body_rests[4],body_rests[5],body_rest_moves);
    Con_Printf("Bodies on a slope: %s\n",body_tilt_on?"laid along the ground under them (dbg combat bodytilt off: drawn "
               "level, the earlier method)":"drawn level (the earlier method)");
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71 */
    Con_Printf("Knocked actors: %s; walks %lu (where the root lies %lu, stopped short %lu, no travel %lu, stuck %lu, no "
               "ground %lu, in water %lu); origins moved %lu; stood up where they lay %lu (the longest %.1f units from "
               "where they were knocked)\n",!aw_combat_knock_rest?"no rest in this engine":knock_rest_on?
               "on the ground where they lie, up there (dbg combat knockrest off: the earlier method)":
               "drawn from where they were knocked",
               knock_rests[1]+knock_rests[2]+knock_rests[0]+knock_rests[3]+knock_rests[4]+knock_rests[5],knock_rests[1],
               knock_rests[2],knock_rests[0],knock_rests[3],knock_rests[4],knock_rests[5],knock_rest_moves,knock_stands,
               (double)knock_stood_most);
    /* ARENA-RANGED-NO-AMMO-69: the ranged fighters' weighings when their rounds ran out or came back */
    Con_Printf("Out of rounds: weighed %lu times: a melee weapon %lu, the fists %lu, a ranged weapon %lu; drawn without "
               "a model of the weapon %lu\n",rerates,rerate_melee,rerate_fists,rerate_ranged,wield_unseen);
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74) */
    Con_Printf("Bound items: a bound weapon taken up %lu times; bound armour put on a sheet %lu times (%lu pieces rated "
               "without the item catalogue); bound weapon models loaded with their casters %lu\n",rerate_bound,
               worn_bound_sheets,worn_bound_unknown,spares_bound);
    if(god_blows)Con_Printf("god mode turned away %lu blows (no damage, no knockdown)\n",god_blows);
    /* COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69 */
    Con_Printf("Elemental shields returned %lu times on the attacker, %.1f health in all, %lu attackers died of it\n",
               shield_returns,(double)shield_returned,shield_return_deaths);
    Con_Printf("Disease contacts by blows: %lu\n",disease_contacts);   /* COMBAT-BLOW-PASSES-NO-DISEASE-69 */
    /* ARMOUR-PIECE-NO-WEAR-73 */
    Con_Printf("Armour struck: %lu health blows and shots on you, %lu on an empty slot, %lu by an unarmed creature (no "
               "wear); %lu pieces worn, %lu points in all; broke: %lu weapons, %lu shields, %lu other pieces\n",
               armour_struck,armour_struck_empty,armour_unarmed,armour_worn,armour_points,gear_broken[0],gear_broken[1],
               gear_broken[2]);
    if(vanish_refused || vanish_ended || vanish_blows)   /* DBG-VANISH-72 */
        Con_Printf("vanish: %lu fights on the player not started, %lu ended; %lu of the player's blows and shots harmed "
                   "no one\n",vanish_refused,vanish_ended,vanish_blows);
    Con_Printf("bytes: per hostile NPC %ld, all slots %ld, player sheet %ld; no allocation\n",(long)sizeof(slot_t),
        (long)sizeof(slots),(long)sizeof(you));
}
/* +aw_alt (the Amiga right mouse button, keymaps.cfg): one context action. Pick mode
 * (dbg companion pick): pick the companion under the crosshair (the left button picks
 * too). Otherwise the block button (COMBAT-BLOCKING-36): with aw_combat_block 1 (the
 * option; the default 0 is automatic) the player guards while it is held. */
static int shield_ready(void) {
    aw_fighter_t f;const aw_fighter_t *o=&f;
    if(you_valid)o=&you;else{if(!settings_ok && !AW_CombatSettingsLoad())return 0;AW_CombatPlayerSheet(&f);}
    return o->shield && !AW_TWO_HANDED(o->weapon) && !o->dead && !o->knocked;
}
/* The block button would raise a shield now, whether it is held or not: the automated fight asks it before it holds its blow
 * for a block (aw_fight.c, FIGHT-WAITS-BLOCK-WITH-FISTS-79; declared there, aw_combat.h keys the world stage). */
int AW_CombatGuardReady(void);
int AW_CombatGuardReady(void) {
    return block_cvar.value && combat_on.value && player()!=NULL && !AW_PlayerDead() && shield_ready();
}
int AW_CombatGuarding(void) {
    return guard_key && AW_CombatGuardReady();
}
float AW_CombatBlockShown(void) {
    float left=block_shown_until-(float)sv.time;
    return sv.active && left>0 && left<10?left:0;
}
static void alt_down(void) {
    if(AW_PlayerDead())return;
    if(AW_CompanionPickAim())return;
    guard_key=1;
    if(!block_cvar.value || !player())return;
    if(!shield_ready()){if(readout.value)Con_Printf("Combat: no shield to block with (a shield and a one-handed weapon; fists block nothing)\n");}
    else{totals.guards++;if(readout.value && AW_CombatHostiles())Con_Printf("Combat: you raise your shield\n");}
}
static void alt_up(void) {guard_key=0;}
/* No swing while guarding (release the block button to attack). */
static int guard_buttons(int bits) {return AW_CombatGuarding()?bits&~1:bits;}
/* dbg combat loadout NAME: a test loadout of arena/player.txt for fights in the
 * world (the arena sets its own); "off" = the character again. During an Arena visit the fight there is never touched,
 * whoever fights it (aw_arena_player 0 too): NAME is refused, and off only drops the one that would come back after it. */
static aw_fighter_t world_loadout;
static char world_used[24];   /* its name while it is on, "" off: the Arena fights with its own and gives it back */
extern void AW_InventoryLoadout(const char *name);   /* aw_inventory.c: its weapon and shield, in the hands too */
void AW_CombatWorldLoadout(void);
void AW_CombatWorldLoadout(void) {
    aw_combat_player_preset=world_used[0]?&world_loadout:NULL;you_valid=0;
    AW_InventoryLoadout(world_used[0]?world_used:NULL);
}
static void loadout_command(char *name) {
    char used[24];
    if(!Q_strcasecmp(name,"off")){
        world_used[0]=0;
        if(AW_ArenaActive()){Con_Printf("Combat loadout off: after this Arena visit you fight as your character.\n");return;}
        /* none on: nothing to give back, and the fight's own state (a knockdown) stays */
        if(aw_combat_player_preset==&world_loadout)AW_CombatWorldLoadout();
        Con_Printf("Combat loadout off: you fight as your character.\n");return;
    }
    if(AW_ArenaActive()){
        Con_Printf("Combat loadout: not during an Arena visit, which sets its own (dbgmode arenapit loadout NAME, for its next fight).\n");
        return;
    }
    if(!AW_CombatLoadout(name,&world_loadout,used)){Con_Printf("No loadout %s in arena/player.txt (config/arena_player.json).\n",name);return;}
    strcpy(world_used,used);AW_CombatWorldLoadout();
    Con_Printf("Combat loadout %s: %s, level %ld (test sheet; \"dbg combat loadout off\" ends it).\n",used,world_loadout.name,(long)world_loadout.level);
}
/* dbg combat music (COMBAT-MUSIC-NEVER-ENDS-65): the battle music's state and each fighter's part in it; its distance
 * in original units, and since when and why it fled */
static void music_report(void) {
    edict_t *p=player();int i,beyond=0,away=0,n=music_counts(p,&beyond,&away);
    Con_Printf("Battle music: %s (aw_combat_music %s); %d of the %d fighting you hold it, %d beyond %ld units, %d fled "
               "long ago; hold %.0f s%s; ended by the hold: %lu\n",battle?"playing":"not playing",
               music.value?"on":"off",n,AW_CombatHostiles(),beyond,(long)PROCESSING_RANGE,away,(double)music_hold,
               music_hold>0?"":" (0: OpenMW's rule, every fighter within the range holds it)",music_hold_ends);
    if(!p)return;
    for(i=0;i<FIGHTS;i++){
        slot_t *s=&slots[i];float d;
        if(!s->e || s->e->free || s->f.dead || s->target_num || s->passive)continue;
        d=original_distance(s->e,p);
        Con_Printf("  %s: %ld units away%s",s->f.name,(long)d,d>PROCESSING_RANGE?", beyond the range":"");
        if(s->away)Con_Printf(", fled %.1f s ago (%s)",sv.time-s->away_at,away_why[s->away]);
        Con_Printf(": %s\n",!fights_you(s,p,NULL)?"does not hold the music":away_long(s)?"no longer holds the music":
                   "holds the music");
    }
}
static void command(void) {
    char *a=Cmd_Argv(1);int on;
    if(Cmd_Argc()==1){report();return;}
    if(!Q_strcasecmp(a,"loadout") && Cmd_Argc()==3){loadout_command(Cmd_Argv(2));return;}
    /* dbg combat resistnormal N|off (RESIST-NORMAL-WEAPONS-61, test only, not saved): every target resists normal
     * weapons by N % (0..1000); off = the targets' own effects again */
    if(!Q_strcasecmp(a,"resistnormal") && Cmd_Argc()<=3){
        if(Cmd_Argc()==3)resist_test=!Q_strcasecmp(Cmd_Argv(2),"off")?-1:Q_atof(Cmd_Argv(2));
        if(resist_test<0)resist_test=-1;
        if(resist_test>1000)resist_test=1000;
        if(resist_test>=0)Con_Printf("Resist normal weapons: every target %.0f %% (test only)",resist_test);
        else Con_Printf("Resist normal weapons: the targets' own effects");
        Con_Printf("; effect list %s; text %s\n",aw_combat_effect_magnitude?"connected":"not connected",
                   resist_text[0]?resist_text:"(none in this image)");
        return;
    }
    if(!Q_strcasecmp(a,"seed") && Cmd_Argc()<=3){
        if(Cmd_Argc()==3)Cvar_SetValue(seed_cvar.name,Q_atof(Cmd_Argv(2)));
        Con_Printf("Combat seed %ld (0: a new seed per encounter); last used %lu\n",(long)seed_cvar.value,seed_used);return;
    }
    if(!Q_strcasecmp(a,"readout") && Cmd_Argc()==3 && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){Cvar_SetValue(readout.name,(float)on);return;}
    if(!Q_strcasecmp(a,"music") && Cmd_Argc()==3 && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){Cvar_SetValue(music.name,(float)on);return;}
    /* dbg combat music [hold N] (COMBAT-MUSIC-NEVER-ENDS-65): alone, the battle music's state; hold N, the hold in
     * seconds, 0 to 600 (not saved; 0 = OpenMW's rule alone) */
    if(!Q_strcasecmp(a,"music") && (Cmd_Argc()==2 || (Cmd_Argc()==4 && !Q_strcasecmp(Cmd_Argv(2),"hold")))){
        if(Cmd_Argc()==4){music_hold=Q_atof(Cmd_Argv(3));if(!(music_hold>0))music_hold=0;if(music_hold>600)music_hold=600;}
        music_report();return;
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"dice") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){Cvar_SetValue(dice_cvar.name,(float)on);
        Con_Printf("Dice rolls %s.\n",on?"on (the original rolls)":"off (AmiWind extension: every swing in reach hits)");return;}
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"style")){
        if(!Q_strcasecmp(Cmd_Argv(2),"amiwind"))on=1;else if(!Q_strcasecmp(Cmd_Argv(2),"original"))on=0;else on=-1;
        if(on>=0){Cvar_SetValue(miss_cvar.name,(float)on);
            Con_Printf("Combat style: %s.\n",on?"AmiWind (a missed blow is dodged or blocked; AmiWind extension)":"Original Morrowind (the swish)");return;}
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"block")){
        if(!Q_strcasecmp(Cmd_Argv(2),"hold"))on=1;else if(!Q_strcasecmp(Cmd_Argv(2),"auto") || !Q_strcasecmp(Cmd_Argv(2),"original"))on=0;else on=-1;
        if(on>=0){Cvar_SetValue(block_cvar.name,(float)on);
            Con_Printf("Blocking: %s.\n",on?"hold the block button (AmiWind extension; the original formula decides each blow)":"automatic (Original Morrowind)");return;}
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"flee") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){AW_CombatRule(AW_RULE_FLEE,on);
        Con_Printf("Flee by the Flee rating %s.\n",on?"on (OpenMW makeFleeDecision)":"off (only an unreachable player makes a fighter flee)");return;}
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"sounds") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){AW_CombatRule(AW_RULE_SOUNDS,on);
        Con_Printf("Combat sounds: %s.\n",on?"as OpenMW plays them (swing, armour hit, miss for your swings, two punches)":"one sound per outcome (the earlier set)");return;}
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"bestattack") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){
        if(best_locked()){Con_Printf("Always use best attack is disabled in Vivec Arena mode.\n");return;}
        Cvar_SetValue(best_cvar.name,(float)on);
        Con_Printf("Always use best attack: %s (Options > Prefs shows the same setting).\n",on?"on (the weapon's strongest attack)":"off (the attack follows your movement)");return;}
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"contact") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){AW_CombatRule(AW_RULE_CONTACT,on);
        Con_Printf("Hit contact: %s.\n",on?"the original's hit cone when the crosshair misses (OpenMW getHitContact)":"the crosshair's ray only (the earlier rule)");return;}
    /* dbg combat melee exact/cone/large (PLAYER-MELEE-MISSES-LOW-CREATURE-73): the saved hit mode, Options > Controls "Melee hits" */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"melee")){
        if(!Q_strcasecmp(Cmd_Argv(2),"exact"))on=0;else if(!Q_strcasecmp(Cmd_Argv(2),"cone"))on=1;
        else if(!Q_strcasecmp(Cmd_Argv(2),"large"))on=2;else on=-1;
        if(on>=0){Cvar_SetValue(melee_cvar.name,(float)on);
            Con_Printf("Melee hits: %s (Options > Controls shows the same setting).\n",
                       on==2?"Larger hitboxes":on?"Morrowind cone (the nearest actor "
                       "in reach inside the original's cone around the facing)":"exact (the actor the crosshair's vertical "
                       "line is on, low or high within the original's vertical tolerance)");return;}
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"spells") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){AW_CombatRule(AW_RULE_SPELLS,on);
        Con_Printf("Fighters' spells: %s.\n",on?"each fighter weighs its spells against its weapon and casts the best (OpenMW prepareNextAction)":"weapons and fists only (the earlier rule)");return;}
    /* dbg combat potions on/off (NPC-DRINK-POTIONS-74, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"potions") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){potions_on=on;
        Con_Printf("Fighters' potions: %s.\n",on?"each fighter weighs the potions it carries first and drinks the best "
                   "when it rates as high as its weapon and its spell (OpenMW prepareNextAction)":"never drunk (the earlier "
                   "rule)");return;}
    /* dbg combat items on/off (NPC-USE-MAGIC-ITEMS-74, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"items") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){items_on=on;
        Con_Printf("Fighters' magic items: %s.\n",on?"each fighter weighs its Cast When Used and Cast Once items with its "
                   "potions and uses the best against you (OpenMW prepareNextAction)":"never used (the earlier rule)");return;}
    /* dbg combat shotaim straight/raised (ACTOR-SHOT-FLIGHT-NUMBERS-69, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"shotaim")){
        if(!Q_strcasecmp(Cmd_Argv(2),"straight"))on=0;else if(!Q_strcasecmp(Cmd_Argv(2),"raised"))on=1;else on=-1;
        if(on>=0){shot_aim_raised=on;
            Con_Printf("An actor's aim: %s.\n",on?"above its target by the shot's drop (the earlier method)":
                       "straight at its target's middle (the original's)");return;}
    }
    /* dbg combat bodyrest on/off (CORPSE-SINKS-INTO-GROUND-70, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"bodyrest") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){body_rest_on=on;
        Con_Printf("A dead body: %s.\n",on?"rests on the ground where its death's fall takes it (the original's)":
                   "stays at the height where the actor fell (the earlier method)");return;}
    /* dbg combat bodytilt on/off (CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1, not saved): for the deaths
     * from now on */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"bodytilt") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){body_tilt_on=on;
        Con_Printf("A dead body: %s.\n",on?"lies along the ground under it, turned onto its slope (AmiWind's own)":
                   "is drawn level, its uphill part in a slope (the earlier method, as the original draws it)");return;}
    /* dbg combat knockrest on/off (ACTOR-KNOCKOUT-DRAWN-AWAY-71, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"knockrest") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){knock_rest_on=on;
        Con_Printf("A knocked-down or knocked-out actor: %s.\n",on?"lies on the ground where its fall takes it and gets "
                   "up there (the original's)":"is drawn from where it was knocked and jumps back as it gets up (the "
                   "earlier method)");return;}
    /* dbg combat shotpass on/off (ACTOR-SHOT-HITS-NON-TARGETS-70, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"shotpass") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){shot_pass_on=on;
        Con_Printf("An actor's shots: %s.\n",on?"through every actor it does not fight (OpenMW: its combat targets only)":
                   "stopped by the first body on their path, a passer-by hurt (the earlier rule)");return;}
    /* dbg combat ways on/off (ARCHER-WAITS-UNDER-PLAYER-79, not saved) */
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"ways") && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){
        int i;for(i=0;i<FIGHTS;i++)AW_FightWayForget(i);
        ways_on=on;
        Con_Printf("A fighter's way: %s.\n",on?"over its room's path grid when its target is on another floor out of its "
                   "sight, or when the straight way is lost (the original's planned way)":"straight at its target only (the "
                   "earlier rule)");return;}
    /* dbg combat slots [N] (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68, not saved): the fight slots in use at most, 1 to
     * FIGHTS; 4 = the cap before v0.0.68, for a comparison. Fights under way keep their slots. */
    if(!Q_strcasecmp(a,"slots") && Cmd_Argc()<=3){
        if(Cmd_Argc()==3)Cvar_SetValue(slots_cvar.name,(float)(int)Q_atof(Cmd_Argv(2)));
        Con_Printf("Fight slots: at most %d fight at a time (1 to %d; 4 = the cap before v0.0.68); %d free now.\n",
                   slot_cap(),FIGHTS,AW_CombatSlotsFree());return;
    }
    /* dbg combat hit [FATIGUE] (PLAYER-READY-MOVEMENT-39, for tests, not saved): the player as a fighter's damaging blow
     * leaves it, without a fighter, a fight or the damage: the hit recovery from now on (the time and the hit group's roll
     * a blow sets), the fight sheet taken up and FATIGUE points of its fatigue taken (default a quarter of the maximum), so
     * it lives on as after a blow until the fatigue is full again. The smoke's third-person stance check
     * (tools/engine_smoke.py, PLAYER-READY-MOVEMENT-39: from v0.0.66-dev4 a blow left every looping stance of a drawn
     * weapon on its first frame) takes its blow this way in a second; a fight would take tens of them, by chance. */
    if(!Q_strcasecmp(a,"hit") && Cmd_Argc()<=3){
        edict_t *p=player();float take;
        if(!p || p->v.health<=0 || !AW_CombatSettingsLoad()){Con_Printf("Combat: no player in play to take a blow.\n");return;}
        if(!you_valid){AW_CombatPlayerSheet(&you);you_valid=1;}
        if(you.dead || you.knocked){Con_Printf("Combat: you are down: no blow taken.\n");return;}
        take=Cmd_Argc()==3?(float)Q_atof(Cmd_Argv(2)):you.fatigue_max*.25f;
        if(take<1)take=1;
        AW_CombatPlayerFatigueLoss(take);
        you_hit_at=(float)sv.time;you_hit_roll=(int)((sound_state>>4)&0xFF);
        Con_Printf("Combat: you take a blow (dbg combat hit, no damage): the hit recovery plays from now; fatigue %.0f of %.0f\n",
                   (double)you.fatigue,(double)you.fatigue_max);
        return;
    }
    /* DBG-COMBAT-CALM-LEAVES-HOSTILE-MARK-68: the calm also ends the fight orders kept on the actors' records (the
     * script host's, through aw_combat_calmed), so nobody stays marked hostile and no order starts the fight again */
    if(!Q_strcasecmp(a,"calm") && Cmd_Argc()==2){AW_DebugUse(AW_DEBUG_USE_WORLD);AW_CombatClear();if(aw_combat_calmed)aw_combat_calmed();if(battle){battle=0;AW_MusicCombat(0);}Con_Printf("Combat: everyone calms down.\n");return;}
    if((on=AW_CompanionToggleWord(a))>=0 && Cmd_Argc()==2){Cvar_SetValue(combat_on.name,(float)on);if(!on){AW_CombatClear();if(aw_combat_calmed)aw_combat_calmed();}return;}
    Con_Printf("Usage: dbg combat [on/off | seed N | readout on/off | music [on/off | hold N] | dice on/off | style amiwind/original | block hold/auto | flee on/off | sounds on/off | bestattack on/off | contact on/off | melee exact/cone/large | spells on/off | potions on/off | items on/off | shotpass on/off | bodyrest on/off | bodytilt on/off | knockrest on/off | shotaim straight/raised | loadout NAME/off | slots N | ways on/off | calm | hit [FATIGUE]]\n");
}
void AW_CombatInit(void) {
    Cvar_RegisterVariable(&combat_on);Cvar_RegisterVariable(&readout);Cvar_RegisterVariable(&music);
    Cvar_RegisterVariable(&seed_cvar);Cvar_RegisterVariable(&punch_hit);Cvar_RegisterVariable(&think_interval);
    Cvar_RegisterVariable(&chase_speed);Cvar_RegisterVariable(&slots_cvar);Cvar_RegisterVariable(&think_cap);
    Cvar_RegisterVariable(&miss_cvar);Cvar_RegisterVariable(&dice_cvar);Cvar_RegisterVariable(&best_cvar);
    Cvar_RegisterVariable(&difficulty_cvar);   /* COMBAT-DIFFICULTY-NOT-SCALED-69 */
    Cvar_RegisterVariable(&block_cvar);Cvar_RegisterVariable(&melee_cvar);aw_combat_buttons=guard_buttons;aw_combat_guard_marker=AW_CombatGuarding;
    aw_combat_input_locked=input_locked;   /* knocked down or out, or paralysed (MAGIC-PARALYZE-DOES-NOT-HOLD-72) */
    Cmd_AddCommand("aw_combat_cmd",command);   /* not "aw_combat": the cvar of that name would shadow it (CONSOLE-COMMAND-SHADOWED-BY-CVAR-36) */
    Cmd_AddCommand("+aw_alt",alt_down);Cmd_AddCommand("-aw_alt",alt_up);
    aw_combat_enemy_bar=AW_CombatEnemyBar;aw_combat_scene=AW_CombatSceneSpawn;
    {extern float (*aw_worldui_armor_rating)(void);aw_worldui_armor_rating=AW_CombatPlayerArmorRating;}
    {extern void (*aw_defaults_migrate)(int level);aw_defaults_migrate=AW_CombatDefaultsMigrate;}
    aw_effects_player_hurt=effect_hurt;   /* FIGHTALL-ALLY-IN-LINE-STALL-74: a spell's damage on the player is taken */
    {extern const char *(*aw_combat_last_hurt)(float *ago);aw_combat_last_hurt=hurt_last_words;}   /* aw_interact.c */
    aw_items_spares=spares_of;   /* ARENA-RANGED-NO-AMMO-69: the melee weapons a ranged fighter may take up, loaded at its spawn */
}
/* BEST-ATTACK-OPTION-62: run once for a saved configuration of defaults level LEVEL (aw_fog.c horizon_migrate, after
 * config.cfg): before level 6 (v0.0.78) the configuration holds "Always use best attack" at the AmiWind default of
 * 7 November 2026, on, which the maintainer took back on 29 December 2026, so it takes the original's default, off,
 * once; a choice made after that stays. */
void AW_CombatDefaultsMigrate(int level) {
    if(level<6)Cvar_SetValue(best_cvar.name,0);
}

#include "aw_actors.h"
/* PROTOTYPE (branch v0.0.46-type1-stateful, aw_actors.c): the window's
 * stateful actors ask a resident's combat state, start a fight with the
 * nearest one for a test, and let a dead one's slot go before it is freed. */
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72; declared where it is used, aw_mwhost.c, not in aw_combat.h, the CHIM world's
 * key): E's record gained or lost a bound weapon; if E fights, alive, it weighs its weapons again at its next think.
 * 1 when it was asked, 0 when E fights in no slot or is dead. */
int AW_CombatWeighAgain(edict_t *e);
int AW_CombatWeighAgain(edict_t *e) {
    slot_t *s=slot_of(e);
    if(!s || s->f.dead)return 0;
    s->weigh_again=1;return 1;
}
/* v0.0.74 (the same, declared in aw_mwhost.c): E's record gained or lost a bound armour piece; if E fights, alive, its
 * sheet takes what its record wears at its next think (worn_bound). 1 when it was asked. */
int AW_CombatWornAgain(edict_t *e);
int AW_CombatWornAgain(edict_t *e) {
    slot_t *s=slot_of(e);
    if(!s || s->f.dead)return 0;
    s->worn_again=1;return 1;
}
int AW_CombatSlotState(edict_t *e,float *health) {
    slot_t *s=slot_of(e);
    /* NPC-STRIP-ALL-72: a body placed dead is dead as a fight's body is (placed_dead) */
    if(!s){if(placed_dead(e)){if(health)*health=0;return 2;}return 0;}
    if(health)*health=s->f.health;
    return s->f.dead?2:1;
}
int AW_CombatBodyRestRecord(edict_t *e,float base[3],int *first,int *kind,int *on) {
    slot_t *s=slot_of(e);
    if(on)*on=body_rest_on;
    if(!s || s->state!=S_DEAD)return 0;
    if(base)VectorCopy(s->rest_base,base);
    if(first)*first=s->base[G_DEATH];
    if(kind)*kind=s->rest_kind;
    return 1;
}
/* DEAD-BODY-FALLS-72 (aw_fall.c): 1 when E is a body whose death has played (its rest done; a body laid or placed dead),
 * 0 while its death still plays (body_rest moves it), -1 when E is no body. Declared here and by its caller, not in
 * aw_combat.h (the CHIM world stage keys it). */
int AW_CombatBodyStill(edict_t *e);
/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1 (aw_corpse_rest.c lay): how far E's body is laid along the
 * ground under it, its death's played share (0 at the fall's start, 1 when it has played: a standing body turns onto
 * the slope as it falls), -1 with dbg combat bodytilt off or when E is no dead fighter. Declared here and by its caller,
 * not in aw_combat.h (the CHIM world stage keys it). */
float AW_CombatBodyTilt(edict_t *e);
float AW_CombatBodyTilt(edict_t *e) {
    slot_t *s=slot_of(e);float d;
    if(!body_tilt_on || !s || !s->f.dead || s->state!=S_DEAD)return -1;
    d=duration(s,G_DEATH);
    return d>0 && s->state_time<d?s->state_time/d:1;
}
int AW_CombatBodyStill(edict_t *e) {
    slot_t *s=slot_of(e);
    if(!s)return placed_dead(e)?1:-1;
    if(!s->f.dead || s->state!=S_DEAD)return -1;
    return s->rest==2 || s->rolled || !body_rest_on || !aw_combat_body_rest || s->state_time>=duration(s,G_DEATH)?1:0;
}
int AW_CombatKnockRestRecord(edict_t *e,float base[3],float stand[3],int *kind,int *on) {
    slot_t *s=slot_of(e);
    if(on)*on=knock_rest_on;
    if(!s || s->state!=S_KNOCK || !s->knock_rest)return 0;
    if(base)VectorCopy(s->knock_base,base);
    if(stand){if(s->knock_rest==2){VectorCopy(s->knock_stand,stand);}else{VectorCopy(s->knock_base,stand);}}
    if(kind)*kind=s->knock_kind;
    return 1;
}
/* ACTOR-KNOCKED-OUT-IN-WATER-DROWNS-68: a resident's knock state from its fight sheet (0 standing or not fighting, 1
 * knocked down by a hit, 2 knocked out by its fatigue) */
int AW_CombatSlotKnocked(edict_t *e) {
    slot_t *s=slot_of(e);
    return s && !s->f.dead?s->f.knocked:0;
}
int AW_CombatTestEngage(edict_t *t,int dead) {
    slot_t *s=slot_of(t);char id[32];aw_fighter_t sheet;eval_t *v;
    if(!s){
        v=GetEdictFieldValue(t,"aw_source_id");
        if(!v || !v->string || !*(pr_strings+v->string))return 0;
        strncpy(id,pr_strings+v->string,sizeof(id)-1);id[sizeof(id)-1]=0;
        /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: its caller's cause, or this route's own */
        if(!engage_cause[0])AW_CombatEngageCause("a direct engage (the console's chim actors fight, a resumed fight)");
        {int ok;engage_dead=dead?1:0;ok=AW_CombatActorLoad(id,&sheet) && AW_CombatEngage(t,&sheet,NULL);engage_dead=0;
         engage_cause[0]=0;   /* no sheet: the cause goes with this try */
         if(!ok)return 0;}
        s=slot_of(t);if(!s)return 0;
    }
    /* a corpse as the fight leaves one (combat_hit: not solid; the aim test finds it by its model's bounds) */
    if(dead){s->f.dead=1;s->f.health=0;set_state(s,S_DEAD,G_DEATH);s->e->v.solid=SOLID_NOT;
        if(s->rolled && s->e->v.angles[2]!=90){s->e->v.angles[2]=90;s->e->v.origin[2]+=2;}   /* stand-in: lie down */
        SV_LinkEdict(s->e,false);
        actor_died(s);   /* on the record and the change list at once, as a fight's death */
        if(!lay_saved)essential_death(s->e);   /* a saved death laid down again is not a new death */
        /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69 (v0.0.72): a saved death that died holding its set holds it again, less what
         * was taken since (aw_items.c); only with edicts to spare, as a fighter's */
        else if(aw_combat_lay_armed && aw_combat_lay_armed(s->e) && items_spare() && AW_ItemsShow(s->e,s->item))
            bodies_laid_armed++;
    }
    return 1;
}
/* OUTDOOR-DEAD-BODY-GONE-66: a saved death laid down again (a room's, the home map's or a joining cell's body, aw_actors.c):
 * the corpse as AW_CombatTestEngage(t,1) leaves one, without the essential message a new death shows.
 * MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76: and never a new death on its record. When the record does not hold the death (a
 * save of other game data leaves the actor records out, aw_save.c), aw_combat_saved_death puts it there first as the
 * save had it (aw_actorhealth.c AW_ActorSavedDeath: no OnDeath mark, no death report), so the store of the dead sheet
 * (actor_died) finds the record dead and kills nothing. Before, that store was the record's kill (AW_ActorKill, since
 * v0.0.74-dev8): after such a load OnDeath read 1 again and the actor's script ran its death branch a second time.
 * Declared and bound in aw_mwhost.c (aw_combat.h is keyed by the CHIM world stage); NULL: none (the host tests). */
int (*aw_combat_saved_death)(edict_t *e);
int AW_CombatLayCorpse(edict_t *t) {
    int ok;
    if(aw_combat_saved_death && t && !t->free)aw_combat_saved_death(t);
    lay_saved=1;ok=AW_CombatTestEngage(t,1);lay_saved=0;return ok;
}
/* PLAYER-CASTING-59 (aw_mwhost.c AW_MwscriptLand): a spell's effects changed an actor's health to HEALTH. A harmful
 * spell is an attack: an actor not yet fighting joins the fight with the player (OpenMW spellcasting.cpp inflict,
 * the player's harmful spell on a living actor shows its health bar and counts as an attack). Under 1 it dies as by a
 * blow (AW_ACTOR_HEALTH_DEAD, MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66). 1 when the actor has a fight slot. */
int AW_CombatSpellHit(edict_t *e,float health,int harmful) {
    slot_t *s;int dead=AW_ACTOR_HEALTH_DEAD(health);
    if(!e || e->free)return 0;
    s=slot_of(e);
    if(!s && placed_dead(e))return 1;      /* NPC-STRIP-ALL-72: dead, as a fight's body below */
    if(!s){
        eval_t *v=GetEdictFieldValue(e,"aw_source_id");aw_fighter_t sheet;
        if(!harmful || !v || !v->string || !*(pr_strings+v->string))return 0;
        /* SUMMONED-CREATURES-62: on the player's own summon in no fight, a friendly hit until the fourth (combat.cpp
         * friendlyHit; its effects have landed on the record all the same); a spell that kills it goes on below */
        if(!dead && aw_combat_friendly_blow && aw_combat_friendly_blow(e,1)){friendly_blows++;return 0;}
        if(aw_combat_assault)aw_combat_assault(e);   /* CRIME-59: the player's harmful spell is an attack too */
        if(aw_combat_attacked)aw_combat_attacked(e);  /* GetAttacked (MWSCRIPT-GAPS-63) */
        if(!(s=slot_of(e))){
            if(!AW_CombatActorLoad(pr_strings+v->string,&sheet))return 0;
            AW_CombatEngageCause("the player's harmful spell");   /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72 */
            if(!AW_CombatEngage(e,&sheet,NULL) || !(s=slot_of(e)))return 0;
        }
    }
    if(s->f.dead)return 1;
    if(harmful && aw_combat_pc_hit)aw_combat_pc_hit(e);   /* OnPCHitMe: the player's harmful spell is a hit too (OpenMW) */
    if(harmful)hit_attempt(player(),e);   /* the action loop (v0.0.74): and a hit attempt (spelleffects.cpp 366-368) */
    if(harmful){enemy=e;enemy_until=(float)sv.time+aw_combat_settings.fNPCHealthBarTime;}
    s->f.health=!dead && health>0?health:0;
    if(dead){
        s->f.dead=1;
        set_state(s,S_DEAD,G_DEATH);s->e->v.solid=SOLID_NOT;SV_LinkEdict(s->e,false);sound(SND_FALL);
        if(s->rolled){s->e->v.angles[2]=90;s->e->v.origin[2]+=2;}           /* stand-in: lie down */
        died_holding(s);    /* CORPSE-WEAPON-GONE-AFTER-FIGHT-69: did it die holding its set */
        actor_died(s);
        essential_death(s->e);
        if(readout.value)Con_Printf("Combat: %s is dead\n",s->f.name);
        voice(s->e,AW_VOICE_DEATH);
        if(harmful && aw_combat_killed)aw_combat_killed(s->e);   /* CRIME-59: the player's spell killed it */
        if(harmful && aw_combat_player_kill)aw_combat_player_kill(s->e);   /* GetWerewolfKills (MWSCRIPT-GAPS-63) */
        if(!AW_CombatHostiles())ended(1);
    }
    return 1;
}
/* aw_actors.c: a resumed fight keeps the health the save or the change list held. */
int AW_CombatSetHealth(edict_t *e,float health) {slot_t *s=slot_of(e);if(!s || !(health>0))return 0;s->f.health=health;return 1;}
/* OWN-LIST-REGEN-NOT-ACTING-70 (aw_mwhost.c regen_tick; declared there): a living fighter's own list's regenerations
 * on its fight sheet, the live values while it fights: HEALTH, FATIGUE and MAGICKA restored, each up to its maximum
 * (the sheet's health and fatigue maxima, MAGICKA_MAX the record's). 1 when E has a living fight slot. */
int AW_CombatSlotRestore(edict_t *e,float health,float fatigue,float magicka,float magicka_max);
int AW_CombatSlotRestore(edict_t *e,float health,float fatigue,float magicka,float magicka_max) {
    slot_t *s=slot_of(e);
    if(!s || s->f.dead)return 0;
    if(health>0 && s->f.health<s->f.health_max){s->f.health+=health;if(s->f.health>s->f.health_max)s->f.health=s->f.health_max;}
    if(fatigue>0 && s->f.fatigue<s->f.fatigue_max){s->f.fatigue+=fatigue;if(s->f.fatigue>s->f.fatigue_max)s->f.fatigue=s->f.fatigue_max;}
    if(magicka>0 && s->f.magicka<magicka_max){s->f.magicka+=magicka;if(s->f.magicka>magicka_max)s->f.magicka=magicka_max;}
    return 1;
}
void AW_CombatForget(edict_t *e) {slot_t *s=slot_of(e);if(s)release(s);if(enemy==e)enemy=NULL;}
