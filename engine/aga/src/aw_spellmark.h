/* SPDX-License-Identifier: GPL-2.0-or-later
 * The game's own Mark and Recall (MARK-RECALL-73; docs/MAGIC_EFFECTS.md "Mark and Recall"). Rules from OpenMW 0.53
 * apps/openmw/mwmechanics/spelleffects.cpp applyMagicEffect 503-536 (read, not copied):
 *  - Mark (effect 60) on the player keeps the place he stands (the cell and the position with the facing): one mark,
 *    the newest replacing the older (Player::markPosition);
 *  - Recall (effect 61) on the player takes him there (ActionTeleport to the marked cell and position, his followers
 *    left behind); with no mark yet nothing happens;
 *  - on anyone else neither does anything (Flag_Invalid);
 *  - while a script has disabled teleporting (DisableTeleporting: aw_story.h AW_CONTROL_TELEPORTING) neither acts, and
 *    the player who cast it is told the game's line sTeleportDisabled.
 * They land through the one landing of every effect (aw_mwhost.c AW_MwscriptLandFrom), so a cast spell (after its
 * magicka, its roll and its Mysticism use: aw_cast.c), a scroll, an enchanted item and a potion act alike; a failed
 * cast lands nothing. Their look and sounds are the cast's and the landing's own (aw_magic.c): the records of effects
 * 60 and 61 name no sound and the Mysticism look of their own, so the school's play: "mysticism cast" with the cast,
 * "mysticism hit" as it lands, "Spell Failure Mysticism" on a failed roll.
 * THE MARK IS KEPT IN THE SAVED GAME, as named facts of the world change list (aw_state.h aw_state_fact_get / _set),
 * never in a fixed slot: it outlives saves, loads, travel and every master's area; New Game clears it with the facts.
 * Outdoors it is the original coordinates of the feet (the coordinate teleport's route takes the player there in any
 * land); in a room, the room's map and the player's place in its own units (the room loaded as a door loads it).
 * aw_spellmark_rules.c: the facts' form and the effect's choice, no engine dependencies (host-tested,
 * tests/aga_spellmark_test.c); aw_spellmark.c: the engine glue. The debug marks (aw_dbgmark.h, dbg mark / dbg recall)
 * never touch this mark; dbg mark spell shows it. */
#ifndef AW_SPELLMARK_H
#define AW_SPELLMARK_H
#include <stdint.h>

#define AW_EFFECT_MARK 60
#define AW_EFFECT_RECALL 61

#define AW_SPELLMARK_MAP 16                   /* a map name: 1..15 of a-z 0-9 _ (as the debug marks') */
#define AW_SPELLMARK_LOCAL_BOUND 32768.0f     /* a room's own units */
#define AW_SPELLMARK_GLOBAL_BOUND 2000000.0f  /* original coordinates, as dbg tp X Y Z */
#define AW_SPELLMARK_FACTS 9                  /* the named facts the mark takes in the saved game */
enum {AW_SPELLMARK_NONE=0,AW_SPELLMARK_ROOM=1,AW_SPELLMARK_OUTDOORS=2};
typedef struct {
    int kind;                    /* AW_SPELLMARK_NONE (no mark), _ROOM or _OUTDOORS */
    char map[AW_SPELLMARK_MAP];  /* the map the player stood in */
    float point[3];              /* outdoors: the original coordinates of the feet; a room: the origin in its units */
    float yaw,pitch;             /* yaw 0..<360, pitch -89..89 (the look range, aw_look.h), to a tenth of a degree */
} aw_spellmark_t;

/* The named fact I (0..AW_SPELLMARK_FACTS-1): "amiwind:mark" (the kind), "amiwind:markmap0".."3" (the map name, four
 * letters each), "amiwind:markx", "y", "z" (tenths of a unit), "amiwind:markview" (the facing); "" past them. */
const char *AW_SpellMarkFactName(int i);
/* MARK as the facts' values (a fact of 0 is not kept, and a missing one reads 0); 0 when it cannot be written (no
 * mark, a bad map name, a point or a facing out of range). */
int AW_SpellMarkPack(const aw_spellmark_t *mark,int32_t out[AW_SPELLMARK_FACTS]);
/* The facts' values back into MARK: 1 a mark, 0 none, -1 damaged (both leave MARK's kind AW_SPELLMARK_NONE). */
int AW_SpellMarkUnpack(const int32_t in[AW_SPELLMARK_FACTS],aw_spellmark_t *mark);
/* What EFFECT does as it lands: ON_PLAYER (it landed on the player), ALLOWED (teleporting is not disabled), HAS_MARK. */
enum {AW_SPELLMARK_NOTHING,AW_SPELLMARK_INVALID,AW_SPELLMARK_REFUSED,AW_SPELLMARK_DO_MARK,AW_SPELLMARK_DO_RECALL,
      AW_SPELLMARK_NO_MARK};
int AW_SpellMarkAction(int effect,int on_player,int allowed,int has_mark);

/* ---- THE LAST TRAVEL SPELL (MARK-RECALL-73, dbg mark spell's verdict) ----
 * Mark, Recall, Divine and Almsivi Intervention as the last of them landed on the player: where he stood, where it
 * sent him, what it did and the followers it left behind; dbg mark spell then judges the place he stands now against
 * it, so a test reads one verdict line instead of working out coordinates. One record (the newest replaces it), held
 * from the start of the program like the counts; New Game and a load keep it. A place is kept as the mark keeps one:
 * outdoors the original coordinates of the feet, in a room (Mournhold's districts included) the origin in its units. */
#define AW_SPELLTRIP_WORDS 64                 /* the cell in words, as the debug HUD says it */
#define AW_SPELLTRIP_REACH_ROOM 16.0f         /* "at the place": within this across, a room's units (64 original) */
#define AW_SPELLTRIP_REACH_OUTDOORS 64.0f     /* the same outdoors, the original's units */
enum {AW_SPELLTRIP_KEPT=1,AW_SPELLTRIP_NOT_KEPT,AW_SPELLTRIP_SENT,AW_SPELLTRIP_REFUSED,AW_SPELLTRIP_NO_MARK,
      AW_SPELLTRIP_NO_MARKER,AW_SPELLTRIP_NOT_HELD,AW_SPELLTRIP_NOT_POSSIBLE};
typedef struct {
    aw_spellmark_t at;                 /* kind, map, point and view, as the mark keeps them */
    float local[3];                    /* the origin in the map's own units (in a room the same as AT's point) */
    char words[AW_SPELLTRIP_WORDS];    /* "CELL x,y Region" or "INT name", "-" unknown */
} aw_spellplace_t;
typedef struct {
    int effect;                        /* AW_EFFECT_MARK .. 63 (Almsivi Intervention); 0: none since the start */
    int result;                        /* AW_SPELLTRIP_* */
    aw_spellplace_t from;              /* where the player stood as it landed (kind NONE: not read) */
    aw_spellmark_t to;                 /* where it sent him (SENT): the mark or the marker */
    char to_words[AW_SPELLTRIP_WORDS]; /* the marker's cell; "the mark" */
    unsigned long marker;              /* the marker's reference, 0 none */
    int left_behind;                   /* followers left behind (SENT), -1 not read */
} aw_spelltrip_t;
/* A and B on one land: 1 when both are rooms of the same map, or both outdoors (the original coordinates, whatever
 * map holds them), with *ACROSS the distance across and *UP the height from A to B in those units; 0 else (both 0). */
int AW_SpellPlaceApart(const aw_spellmark_t *a,const aw_spellmark_t *b,float *across,float *up);
/* The verdict on TRIP with the player at NOW (*ACROSS, *UP from the place judged against): one of AW_SPELLTRIP_V_*.
 * SENT is judged against where it sent him, everything else against where he stood as it landed; within the reach
 * of that kind of place across (AW_SPELLTRIP_REACH_*, the height shown, not judged: a room's arrival stands on its
 * floor below the point). */
enum {AW_SPELLTRIP_V_NONE,AW_SPELLTRIP_V_UNKNOWN,AW_SPELLTRIP_V_ARRIVED,AW_SPELLTRIP_V_NOT_ARRIVED,AW_SPELLTRIP_V_STAYED,
      AW_SPELLTRIP_V_MOVED};
int AW_SpellTripVerdict(const aw_spelltrip_t *trip,const aw_spellmark_t *now,float *across,float *up);
/* The words of a result and of a verdict, for the console ("" for none). */
const char *AW_SpellTripResultWords(int result);
const char *AW_SpellTripVerdictWords(int verdict);

/* ---- aw_spellmark.c ---- */
/* EFFECT (Mark or Recall) landed: on the player (ON_PLAYER), cast by him (BY_PLAYER: told when it is refused). 1 when
 * it landed (acted, was refused, or found no mark); 0 when it does nothing (not on the player, another effect). A
 * Recall starts the load; the player arrives when it is ready. */
int AW_SpellMarkLand(int effect,int on_player,int by_player);
/* The game's mark now: 1 with MARK set, 0 none. */
int AW_SpellMarkGet(aw_spellmark_t *mark);
/* dbg mark spell: the game's mark, the teleporting switch and the counts since the start; then the last travel spell
 * with its verdict on the place the player stands now, and the followers with him on this map. */
void AW_SpellMarkReport(void);
#endif
