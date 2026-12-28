/* SPDX-License-Identifier: GPL-2.0-or-later
 * Resting and waiting (docs/RESTING.md, REST-WAIT-59). aw_rest_rules.c holds the rules as pure functions (host tested
 * by tests/aga_rest_rules_test.c); aw_wait.c runs the T window, beds and the hours on the player.
 *
 * The rules follow the original as OpenMW 0.51 implements them (reference, own code): mwgui/waitdialog.cpp (rest or
 * wait, the refusals, the interruption roll, the level-up after a full rest), mwworld/worldimp.cpp canRest,
 * mwmechanics/actors.cpp restoreDynamicStats and getHoursToRest, mechanicsmanagerimp.cpp sleepInBed. The numbers are
 * the game settings of the player's own master file (levelup/rest.txt, tools/prepare_levelup.py).
 */
#ifndef AW_REST_H
#define AW_REST_H

typedef struct {
    float rest_magic;          /* fRestMagicMult: magicka per hour of rest per point of Intelligence */
    float end_fatigue;         /* fEndFatigueMult */
    float fatigue_base,fatigue_mult;   /* fFatigueReturnBase, fFatigueReturnMult */
    float sleep_rand,sleep_rest;       /* fSleepRandMod, fSleepRestMod: the wilderness interruption */
    float enc_str;             /* fEncumbranceStrMult: carrying capacity per point of Strength */
} aw_rest_settings_t;
#define AW_REST_SETTING_COUNT 7
int AW_RestSettingSet(aw_rest_settings_t *s,const char *name,float value);

/* The player's numbers the hours change: current and maximum of the three, the modified attributes that set the rates,
 * the carried weight, and the stunted-magicka mark (the Atronach's sign). */
typedef struct {
    float health,magicka,fatigue,health_max,magicka_max,fatigue_max;
    float endurance,intelligence,strength,carried;
    int stunted;
} aw_rest_body_t;

/* HOURS of rest (SLEEPING 1) or of waiting (0): fatigue in both, (fFatigueReturnBase + fFatigueReturnMult x (1 -
 * carried / capacity)) x fEndFatigueMult x Endurance x 3600 per hour, nothing when it is at or above its maximum;
 * resting only: health 0.1 x Endurance and magicka fRestMagicMult x Intelligence per hour (no magicka when stunted).
 * Each stops at its maximum. */
void AW_RestRestore(const aw_rest_settings_t *s,aw_rest_body_t *b,float hours,int sleeping);
/* "Until Healed": the hours that fill health and magicka, at least 1 (getHoursToRest); 0 when both are full (the
 * button is not offered). */
int AW_RestUntilHealed(const aw_rest_settings_t *s,const aw_rest_body_t *b);
/* The wilderness interruption (startWaiting): ROLL is the dice in 0..HOURS-1; the rest is interrupted when ROLL <
 * fSleepRandMod x HOURS and int(fSleepRestMod x HOURS) is not 0. Returns the hour the rest stops after (1..HOURS-1),
 * or 0 for an undisturbed rest. Never for 3 hours or less with the game's settings. */
int AW_RestInterruptAt(const aw_rest_settings_t *s,int hours,int roll);

/* The refusals (canRest): bits of what forbids the window; both lines can show together. */
enum {AW_REST_WATER=1,AW_REST_AIR=2,AW_REST_ENEMIES=4};
/* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: "enemies are nearby" (sNotifyMessage2) is not only a fight with the player.
 * The original's rule as OpenMW 0.53 implements it (read, written independently): mwworld/worldimp.cpp canRest 2303 and
 * mechanicsmanagerimp.cpp sleepInBed 935 (a bed too) ask mwworld/player.cpp enemiesNearby, mwmechanics/actors.cpp
 * getEnemiesNearby 2297-2318: every actor within the actors processing range (7168 game units, files/
 * settings-default.cfg; actors.cpp getObjectsInRange: the 3D distance), alive, not a pure water creature (class.cpp
 * isPureWaterCreature: swims, neither walks, flies nor is bipedal), that is in combat with the player (a follower too)
 * or is aggressive toward him and does not follow him (getActorsFollowing: an AiFollow on him, or on one who does).
 * Aggressive (combat.cpp isAggressive 623-647): able to attack (isAggressionCapable 605-621: mobile, not under its own
 * kind's Calm) and its Fight term at 100 or more: Fight (modified: Frenzy and Calm in it) + int(iFightDistanceBase -
 * fFightDistanceMultiplier x the aggro distance + (50 - disposition) x fFightDispMult), a creature's disposition 50,
 * the aggro distance the plane one for a flier or a swimmer in the water, else 3D (getAggroDistance 598-603), plus
 * iWerewolfFightMod for a person against a player in werewolf form or known as one (632-646). No line of sight, no
 * awareness roll, no Invisibility or Chameleon: an unaware actor behind a wall counts. The wait window refuses the
 * same way (the same dialog). ONE ACTOR as the caller read it: RATING its Fight term as above (aw_combat_rules.c
 * AW_CombatFightRating + the werewolf's add), DISTANCE the 3D one in game units. 1 when it keeps the player from
 * resting. Pure. */
#define AW_REST_ENEMY_RANGE 7168.0f
typedef struct {
    float distance;                 /* to the player, 3D, game units */
    int rating;                     /* its Fight term against the player now */
    unsigned char dead,fighting,follower,pure_water,passive;   /* passive: not able to attack (immobile, its Calm) */
} aw_rest_actor_t;
int AW_RestEnemyNear(const aw_rest_actor_t *a);
/* The flags for a player IN_WATER (feet in water), ON_GROUND, FLYING (levitating, noclip), ENEMIES near, BED used
 * (a bed lifts the air rule only). */
int AW_RestRefusal(int in_water,int on_ground,int flying,int enemies,int bed);
/* A bed's use (sleepInBed/isOwned): OWNER and FACTION ('-' or empty for none), the RANK it asks, the rental GLOBAL's
 * value (0 when none or not rented), the player's RANK in that faction (-1 not a member). 1 the player may sleep in it. */
int AW_RestBedAllowed(const char *owner,const char *faction,int rank,int global_value,int player_rank);

/* aw_wait.c: the engine side. */
int AW_RestOpen(unsigned long bed_reference);   /* T (0) or a bed's ShowRestMenu; 1 when the window opened */
int AW_RestSleeping(void);                      /* GetPCSleep: the hours of a rest are passing (GETPCSLEEP-NOT-CARRIED-OUT-67) */
int AW_RestCanSleep(void);                      /* the window is open in rest mode (sleeping allowed here) */
int AW_RestWake(void);                          /* WakeUpPC: the hours stop, the window closes; 1 when one was there */
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest, one console line a rest, the frame after its end (so what
 * the waking script placed in the same run is in it), with the player's place:
 *   rest: ended: woken by a WakeUpPC from WHO after N of M hours[; the planned wilderness interruption came with it:
 *     sleep list L, roll R of 0..M-1, a cut below C; creature: ...][; placed during the rest: WHAT by VERB from WHO,
 *     ...][ and K more]; at PLACE
 *   rest: ended: the wilderness roll after N of M hours: sleep list L, roll R of 0..M-1, a cut below C; creature: ...
 *   rest: ended: the window closed by other code after N of M hours, not a WakeUpPC
 *   rest: ended: the level-up box after a full rest of M hours
 *   rest: ended: a full rest of M hours, no level-up box   /   rest: ended: a full wait of M hours
 *   rest: ended: no clock after N of M hours
 *   rest: ended: the game ended or was left after N of M hours; at no game
 * every line but the last with the placements and "; at PLACE" (aw_interact.h AW_InteractPlaceWords); "hour" for 1.
 * WHO as aw_mwhost.c names a script instance: "global script ID" (" on reference R" when it runs on one), "script ID
 * on reference R", or "the engine".
 * AW_RestWakeBy: WakeUpPC from WHO (NULL: an unnamed caller); AW_RestWatching: 1 while a rest runs or its line is due
 * (the placements' callers ask it first); AW_RestPlaced: WHAT ("ID (reference R)") placed during the rest by WHO with
 * VERB ("PlaceAtPC"); WHO NULL: the wilderness roll's creature. At most four placements are named, the rest counted. */
int AW_RestWakeBy(const char *who);
int AW_RestWatching(void);
void AW_RestPlaced(const char *what,const char *who,const char *verb);
void AW_RestTick(void);                         /* every frame (host.c), the world held or not: the hours passing */
int AW_RestStart(int count);                    /* COUNT hours: the open window's Enter from code (dbg dbattack) */
/* PLAYTHROUGH-HEALTH-CHECK-REST-77: dbg autorest's rest after a fight (aw_fight.c), the player's T and its Until Healed
 * (the H key): the window opened with its own refusals (AW_RestOpen), its Until Healed hours begun as its H key begins
 * them (the wilderness roll kept), reported one frame after the end as dbg rest reports ("dbg autorest: after: ...",
 * "dbg autorest: OK (kind: full gameplay: ...)"). Nothing restored here: the hours restore by the rules. Returns
 * STARTED (the hours run; AW_RestHealedBusy 1 until the report), FULL (health and magicka full: no Until Healed, the
 * window closed), ENEMIES (refused: enemies near, sNotifyMessage2), WAIT_ONLY (the window offers only Wait here: closed,
 * nothing passed), REFUSED (another refusal: water, the air, no game, a window up); WHY the window's line or the reason.
 * AW_RestHealedAllHours: the last such rest passed all its hours (no wilderness cut, no WakeUpPC, not closed by other
 * code). Its hours only, never that it healed: an hour restores a tenth of the modified Endurance in health, none at 0,
 * so the caller judges healed by the live health against its maximum (round 2, the review of ec750c5199). Its report
 * line ("...: after: ...") ends "; healed: health at its maximum" or "; NOT healed: health H/M, below its maximum";
 * at its maximum with the level-up box opened by the rest, "; health H/M before the level-up box's choices: not judged
 * here" (round 4: the line is a snapshot before choices that can raise the maximum; dbg autorest's own line once the
 * game has the keys again is the verdict, "dbg autorest: healed: ..." or the rest asked again). */
enum {AW_REST_HEALED_REFUSED=-3,AW_REST_HEALED_WAIT_ONLY=-2,AW_REST_HEALED_ENEMIES=-1,AW_REST_HEALED_FULL=0,
      AW_REST_HEALED_STARTED=1};
int AW_RestHealedBegin(char *why,int size);
int AW_RestHealedBusy(void);
int AW_RestHealedAllHours(void);
/* A refused bed (the trespass crime, CRIME-59; NULL until it lands): the bed's reference and its owner or faction. */
extern void (*aw_rest_bed_refused)(unsigned long reference,const char *owner);
/* v0.0.62 (CRIME-59; OpenMW sleepInBed): someone else's bed is a crime when seen; the hook (aw_crime.c) commits it and
 * returns 1 when it was seen: then sNotifyMessage64 and no sleep; unseen, the player sleeps in it. NULL: the bed is
 * refused as before. */
extern int (*aw_rest_bed_crime)(unsigned long reference,const char *owner,int faction);
/* HOURS passed as a rest (SLEEPING) or a wait, without the window: the clock, recharge, effects and the stats by the
 * rules, no interruption and no level-up (the jail's sentence, CRIME-59). */
void AW_RestPass(int hours,int sleeping);
/* The interruption's creature (one from the region's sleep list, levelled at the player's level, within 220 units;
 * NULL until creatures can be placed from a levelled list). */
extern void (*aw_rest_spawn)(const char *sleep_list);
/* aw_mwhost.c: the player's spell effects over SECONDS of passing time. */
void AW_MwscriptEffectsAdvance(float seconds);
#endif
