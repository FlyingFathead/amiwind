/* SPDX-License-Identifier: GPL-2.0-or-later
 * The player's standing (v0.0.57): crime level (bounty), reputation, and per faction the rank, the expelled mark and
 * the faction reputation, as the scripts read and change them (docs/MWSCRIPT_BYTECODE.md). The rules are OpenMW's
 * (apps/openmw/mwscript/statsextensions.cpp OpGetPCCrimeLevel .. OpPcClearExpelled, dialogueextensions.cpp
 * OpGetReputation; apps/openmw/mwmechanics/npcstats.cpp getFactionRank, joinFaction, setFactionRank, setReputation),
 * written independently. A fixed table, no allocation; faction ids are compared without case.
 *
 * Pure C, no engine headers (native tests: tests/test_mwscript.py StandingTests). */
#ifndef AW_PCSTANDING_H
#define AW_PCSTANDING_H

#define AW_STANDING_FACTIONS 32    /* factions the player can belong to or be known by at once */
#define AW_STANDING_RANKS 10       /* rank slots of a faction record (FACT RNAM), so the highest rank is 9 */

void AW_StandingReset(void);
int AW_StandingCrime(void);                      /* GetPCCrimeLevel: the bounty */
void AW_StandingSetCrime(int bounty);            /* SetPCCrimeLevel (as given) */
void AW_StandingModCrime(int change);            /* ModPCCrimeLevel: never below 0 */
int AW_StandingReputation(void);
void AW_StandingSetReputation(int value);        /* clamped to 0..255 as in the original */
/* Factions: FACTION an id (any case). Rank -1: not a member. */
int AW_StandingRank(const char *faction);
void AW_StandingJoin(const char *faction);       /* PCJoinFaction: rank 0 when not a member */
void AW_StandingRaise(const char *faction);      /* PCRaiseRank: joins when not a member, else one rank up (capped) */
void AW_StandingLower(const char *faction);      /* PCLowerRank: one down; below 0 leaves and clears the expelled mark */
int AW_StandingExpelled(const char *faction);
void AW_StandingSetExpelled(const char *faction,int expelled);
int AW_StandingFactionReputation(const char *faction);
void AW_StandingSetFactionReputation(const char *faction,int value);
/* FACTION-STATS-PAGE-64: the factions known, in the order first met (the stats page lists the members' ones);
 * the id of entry I (0..count-1), NULL past the end */
int AW_StandingCount(void);
const char *AW_StandingAt(int i);
/* 1 when the table had no room for a new faction (the call did nothing) since the last reset. */
int AW_StandingFull(void);
/* v0.0.62 (CRIME-59): the crimes' numbers (OpenMW Player getNewCrimeId, recordCrimeId, getCrimeId: the last crime and
 * the last one paid for, -1 none). The stolen goods are the world change list's stolen pairs (aw_ledger.h). */
int AW_StandingCrimeNew(void);                   /* a new crime's number */
void AW_StandingCrimePaid(void);                 /* recordCrimeId: every crime so far is paid for */
int AW_StandingCrimeLast(void);                  /* the last paid crime's number (-1 none) */
/* Saved games: the standing as a byte block (AWPS2; AWPS1 still loads); Export returns the bytes (-1 too small),
 * Import 1 or 0 for a bad block (then the standing is empty). */
int AW_StandingExport(unsigned char *out,int capacity);
int AW_StandingImport(const unsigned char *data,int bytes);
/* DBG-GAME-EVENT-LINES-73 (aw_events.h): a setter above changed WHAT from BEFORE to AFTER (FACTION the faction's id as
 * first given, NULL for the bounty and the reputation; the expelled mark 0 or 1, a rank -1 for not a member); NULL
 * while dbg events is off (the native tests). Reset and Import (a new game, a load) change it without a line. */
#define AW_STANDING_BOUNTY 0
#define AW_STANDING_REPUTATION 1
#define AW_STANDING_RANK 2
#define AW_STANDING_EXPELLED 3
#define AW_STANDING_FACTION_REPUTATION 4
extern void (*aw_standing_changed)(int what,const char *faction,int before,int after);
#endif
