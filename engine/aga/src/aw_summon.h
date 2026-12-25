/* SPDX-License-Identifier: GPL-2.0-or-later
 * A summoned creature's side in a fight (SUMMONED-CREATURES-62, COMBAT-SUMMON-ALLY-62; docs/MAGIC_EFFECTS.md
 * "Summoning"). Rules from OpenMW 0.53 (read, not copied):
 *  - apps/openmw/mwmechanics/summoning.cpp 112-150 summonCreature: the creature is placed by its summoner and follows
 *    it (an AiFollow package on the summoner, 126-128), so it sides with its summoner (actors.cpp 2149-2205
 *    getActorsSidingWith: a Follow package sides with its target);
 *  - apps/openmw/mwclass/npc.cpp 699-712 (creature.cpp the same) onHit: when a blow, a shot or a harmful spell reaches
 *    an actor, the attacker and the victim each keep the other as their "hit attempt actor" when they keep none yet,
 *    if the attacker is the player or fights the victim (AW_SummonHitNote);
 *  - apps/openmw/mwmechanics/actors.cpp 1553-1561 and 1578-1589: that record is dropped when the one it names is not in
 *    the scene, dead or in no fight, or out of the actors' processing range; an actor's own record when it is dead, in
 *    no fight or out of range (AW_SummonHitKept);
 *  - actors.cpp 618-803 engageCombat, for the summon (actor1) and its summoner (an ally): nothing while it is under its
 *    kind's Calm (646-648) or the summoner is dead (657-658); the summoner's hit attempt actor is fought at once, with
 *    no sight or awareness check (652-668); one the summoner fights is fought once the summon sees and notices it
 *    (670-673, 794-802); its own summoner never (654-655: an ally it fights is passed over). The player has no combat
 *    package and fights no one in that sense: a player's summon takes his foes by his hit attempts alone. Its own aggression by its
 *    Fight never turns it on the player it follows (740-744);
 *  - apps/openmw/mwmechanics/combat.cpp 783-804 friendlyHit: the player's blow or harmful spell on a creature that
 *    follows him (his summon) while it fights no one is a friendly hit: it is counted and the summon does not turn on
 *    him until the fourth (798); while it fights someone none counts; aisequence.cpp 86-89 and 258-262 set the count
 *    back to 0 when its last fight ends. A shot is never friendly (npc.cpp 692).
 * Not as OpenMW: a summon already in a fight keeps its foe until that fight ends (OpenMW adds a fight and turns to the
 * nearest of them, aisequence.cpp 278-339).
 * The same friendly hits on the player's own followers and escorts (GUARDS-FIGHT-EACH-OTHER-65, AW_SummonFollowerHit):
 * friendlyHit 789-792 asks getActorsSidingWith(player) (actors.cpp 2175: a package that sides with its target, an
 * AiFollow or AiEscort, aifollow.hpp 61 and aiescort.hpp 41), never a guard's AiPursue (aipackage.hpp 41: false).
 * aw_summon_rules.c: the rules alone, no engine dependencies (host-tested, tests/aga_summon_test.c); the engine:
 * aw_mwhost.c summons (summon_hit_attempt, summons_fight, summon_friendly_blow) and the hit attempts aw_combat.c
 * reports (aw_combat_hit_attempt). */
#ifndef AW_SUMMON_H
#define AW_SUMMON_H

/* what a summon does about a foe now (AW_SummonFoe) */
#define AW_SUMMON_STAY 0          /* no foe: it follows its summoner (or keeps the fight it is in) */
#define AW_SUMMON_AT_ONCE 1       /* the summoner's hit attempt actor: the fight starts now (actors.cpp 652-668) */
#define AW_SUMMON_ON_SIGHT 2      /* one the summoner fights: once the summon sees and notices it (670-673, 794-802) */
#define AW_SUMMON_FRIENDLY_HITS 4 /* the player's friendly blow that turns his summon on him (combat.cpp 798) */

/* one summon and its summoner as the engine sees them; actors by their references, 0 none (the player's reference is
 * any value the caller gives him, never 0) */
typedef struct {
    unsigned long summon,summoner;
    int summon_alive,summoner_alive;
    int calm;                 /* its kind's Calm is on the summon */
    unsigned long fights;     /* whom the summon fights now (0: no fight) */
    unsigned long hit;        /* the summoner's hit attempt actor (0 none) */
    unsigned long target;     /* whom the summoner fights (0 none; the player's summoner: always 0) */
} aw_summon_view_t;

/* the summon's foe: AW_SUMMON_STAY (FOE 0), AW_SUMMON_AT_ONCE or AW_SUMMON_ON_SIGHT with FOE the one to fight; never the
 * summon itself or its summoner */
int AW_SummonFoe(const aw_summon_view_t *v,unsigned long *foe);
/* npc.cpp 699-712: KEPT, an actor's hit attempt record, takes OTHER when it holds none and the blow counts
 * (COUNTS: the attacker is the player, or the attacker fights the victim); 1 when it took it */
int AW_SummonHitNote(unsigned long *kept,unsigned long other,int counts);
/* actors.cpp 1553-1589: does an actor's hit attempt record stay. The player's (OWNER_IS_PLAYER): while the one it names
 * is in the scene, alive, in a fight and in range. Another actor's: while that actor is alive, in a fight and in range
 * (and the one it names still in the scene and alive: our fight slot lets go of a dead or gone target) */
int AW_SummonHitKept(int owner_is_player,int owner_alive,int owner_fights,int owner_in_range,int other_here,
                     int other_alive,int other_fights,int other_in_range);
/* combat.cpp 783-804: the player's melee blow or harmful spell on his own summon; SUMMON_FIGHTS: it is in a fight now;
 * HITS: its count of friendly hits, raised here. 1: a friendly hit (no fight with the player); 0: it turns on him */
int AW_SummonFriendlyHit(int summon_fights,unsigned char *hits);
/* GUARDS-FIGHT-EACH-OTHER-65: the player's friendly hits on his own followers and escorts, each follower's own count
 * (OpenMW creaturestats.cpp 282-295: the count is the actor's), kept for AW_SUMMON_FOLLOWERS_KEPT followers at once.
 * Not saved (creaturestats.cpp 524 leaves it out of the save state): emptied at a load and at New Game. REF the
 * follower's reference (never 0), NUM the edict it was when it was last struck (the engine's, unread here), HITS its
 * count, FOUGHT whether it was in a fight at the last look (AW_SummonFollowerLook). */
#define AW_SUMMON_FOLLOWERS_KEPT 8
typedef struct {unsigned long ref;short num;unsigned char hits,fought;} aw_summon_follower_t;
/* combat.cpp 783-804 for the player's melee blow or harmful spell on his follower REF (edict NUM); FIGHTS: it is in a
 * fight now (every hit friendly, none counted: 795-796). Its row of KEPT (N rows) is found or taken (a free one, else
 * the one with the fewest hits, which starts again at 0) and its count raised (AW_SummonFriendlyHit); *COUNT (when
 * given) the count after it. 1: a friendly hit (no fight with the player, no assault); 0: it turns on him (the fourth,
 * 797-799), or no row could be had (REF 0, no table) */
int AW_SummonFollowerHit(aw_summon_follower_t *kept,int n,unsigned long ref,int num,int fights,int *count);
/* a kept ROW as its follower is now (FIGHTS: in a fight): the count back to 0 once a fight seen at an earlier look has
 * ended (aisequence.cpp 83-90 onPackageRemoved: the last combat package gone; 258-262 resetFriendlyHits), the row free
 * again once it keeps no count and no fight */
void AW_SummonFollowerLook(aw_summon_follower_t *row,int fights);

#endif
