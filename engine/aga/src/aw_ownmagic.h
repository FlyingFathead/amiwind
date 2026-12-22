/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_ownmagic.h: the player's own magic, used by a debug run for him (DBG-INTERACT-FIND-LADDER-75, dbg interact ...
 * magic): one effect asked for (Telekinesis, Levitate, Feather, Jump) and one thing he really has at that moment that
 * gives it to himself: a known or made spell his magicka pays for, a magic item with the charge for it, a power, a
 * scroll or a potion he carries. Read from his spell list, his sheet and his inventory, never given by the console.
 * Why: a target seen but out of reach, or up on a ledge, was called UNREACHABLE by the find ladder while a player with
 * the spell for it in his book takes it from where he stands (up to 349784d the ladder's line ended "not tried: the
 * player's own magic"; read in its source, no run in play).
 * USED AS HE USES IT, every step through the game's own ways: a spell, a power, a magic item or a scroll is selected in
 * the Magic window with its own keys (aw_winkeys.h AW_WinKeysRun), the magic stance taken by its key (aw_fight.h
 * AW_FightStanceAsk) and the attack key pressed and let go, so the game takes the magicka or the charge, rolls the
 * chance, trains the skill and shows the cast; a potion is drunk in the inventory window. The spell or item selected
 * before and the stance before are put back at the end. dbg autoheal casts its healing the same way (aw_fight.c).
 * WHAT IT MAY USE is the script's word, the least by default (AW_OM_ACTIVE: nothing is used at all). Never a
 * console-given effect, never Mark, Recall or an Intervention: those move him, and a teleport is declared elsewhere
 * (dbg lane, dbg interact tp).
 * COST: nothing a frame while nothing runs (one pointer test in aw_exec.c AW_ExecFrame); a use's start reads the
 * carried items once a source; no memory is allocated, about 700 bytes stand still. The rules (aw_ownmagic_rules.c)
 * have no engine dependencies and are host-tested (tests/aga_ownmagic_test.c). */
#ifndef AW_OWNMAGIC_H
#define AW_OWNMAGIC_H

/* the policy: ACTIVE only what runs on him already (nothing is used), NAMED only the spells, potions, scrolls and items
 * the script names, ANY whatever he has, with a reserve (AW_OM_RESERVE_SHARE and the last of a kind kept) */
enum {AW_OM_ACTIVE,AW_OM_NAMED,AW_OM_ANY};
#define AW_OM_NAMES 3            /* names one run takes */
#define AW_OM_NAME 40            /* a name or record id, its NUL included */
#define AW_OM_TEXT 64
typedef struct {int policy,n;char name[AW_OM_NAMES][AW_OM_NAME];} aw_om_allow_t;   /* what the script allows */
/* what gives it: a known spell, a made spell, a power (once a day), a magic item (When Used), a scroll, a potion */
enum {AW_OM_SPELL,AW_OM_MADE,AW_OM_ITEM,AW_OM_POWER,AW_OM_SCROLL,AW_OM_POTION,AW_OM_KINDS};
typedef struct {
    int kind,index;              /* AW_OM_*; a spell's row or a made spell's number, -1 for a thing carried */
    char id[AW_OM_TEXT];         /* a carried thing's record id ("" for a spell) */
    char name[AW_OM_TEXT];
    float low,high,seconds;      /* the effect's magnitude (its range) and its time */
    float cost,have,full;        /* the magicka or charge one use takes, what there is now and at most (0: neither) */
    int count;                   /* carried (a scroll, a potion), else 0 */
    int named;                   /* its place in the script's names from 1; 0 not named */
} aw_om_source_t;
/* ANY keeps this much back: a use leaves at least a quarter of the full magicka, the last scroll or potion of a kind is
 * never used (a quest may ask for one), and nothing is used while his health is under a quarter (he needs what he has
 * to live). A name in the script is its own yes: the reserve is not asked then */
#define AW_OM_RESERVE_SHARE 0.25f
/* whether S may be used under POLICY for an effect of NEED magnitude (0: any), with HEALTH of HEALTH_FULL left: OK or
 * the first reason not, in this order: UNNAMED, WEAK (it cannot reach NEED even at its best), SHORT (the magicka or the
 * charge does not pay one use), HURT, RESERVE (it would go under the magicka kept back), LAST (the last of its kind) */
enum {AW_OM_OK,AW_OM_UNNAMED,AW_OM_WEAK,AW_OM_SHORT,AW_OM_HURT,AW_OM_RESERVE,AW_OM_LAST,AW_OM_VERDICTS};
int AW_OwnMagicVerdict(int policy,const aw_om_source_t *s,float need,float health,float health_full);
/* 1 when A goes before B (both OK): the script's own order first; one sure to reach NEED before one that may not; then
 * by what it costs him, the least first: spells, made spells, magic items, powers, scrolls, potions; then the cheaper,
 * the one he has more of, the stronger */
int AW_OwnMagicBefore(const aw_om_source_t *a,const aw_om_source_t *b,float need);
/* the 1-based place among ALLOW's names of a source with this record ID and NAME, without case; 0 none */
int AW_OwnMagicNamed(const aw_om_allow_t *allow,const char *id,const char *name);
/* "the spell Levitate (cost 15 of 60 magicka)", "the potion Rising Force Potion (p_levitation_s, 3 carried)", "the
 * scroll ...", "the magic item ... (id, 20 of 80 charge)", "the power ...". The length written */
int AW_OwnMagicSourceWords(const aw_om_source_t *s,char *out,int size);
/* why nothing was used, from the best verdict of all he has with the effect (AW_OM_OK: he has none at all), e.g. "he
 * has no spell, item, scroll or potion of it", "his magicka or its charge does not pay for it" */
const char *AW_OwnMagicWhy(int verdict);
const char *AW_OwnMagicPolicyWord(int policy);   /* "active", "named", "any" */

/* ---- aw_ownmagic.c, the engine's half ---- */
#define AW_OM_ROLLS 3            /* casts of one spell at most (its chance rolled each time) */
#define AW_OM_USES 5             /* casts and drinks of one run at most */
#define AW_OM_SECONDS 45.0       /* one run at most */
/* 1 when he has something of EFFECT he may use now (NEED: AW_OwnMagicVerdict); nothing is used. 0: WHY says why not */
int AW_OwnMagicHas(int effect,float need,const aw_om_allow_t *allow,char *why,int size);
/* begin: 1 it runs (AW_OwnMagicState), 0 nothing is used, WHY says why. WHO opens its console lines ("interact") */
int AW_OwnMagicStart(int effect,float need,const aw_om_allow_t *allow,const char *who,char *why,int size);
/* RUNS: a use is under way; LANDED: the effect is on him; ENDED: everything tried, none landed; IDLE: nothing asked */
enum {AW_OM_IDLE,AW_OM_RUNS,AW_OM_LANDED,AW_OM_ENDED};
int AW_OwnMagicState(void);
const char *AW_OwnMagicSaid(void);   /* what was used and what it cost, or why it ended ("" nothing yet) */
/* the end: a run stopped midway lets go of the attack key and puts the stance and the selection back */
void AW_OwnMagicEnd(void);
void AW_OwnMagicReset(void);         /* New Game: forgotten, the key let go, nothing put back */

#endif
