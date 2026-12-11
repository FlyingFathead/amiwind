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
    float yaw,pitch;             /* yaw 0..<360, pitch -80..80, to a tenth of a degree */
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

/* ---- aw_spellmark.c ---- */
/* EFFECT (Mark or Recall) landed: on the player (ON_PLAYER), cast by him (BY_PLAYER: told when it is refused). 1 when
 * it landed (acted, was refused, or found no mark); 0 when it does nothing (not on the player, another effect). A
 * Recall starts the load; the player arrives when it is ready. */
int AW_SpellMarkLand(int effect,int on_player,int by_player);
/* The game's mark now: 1 with MARK set, 0 none. */
int AW_SpellMarkGet(aw_spellmark_t *mark);
/* dbg mark spell: the game's mark, the teleporting switch and the counts since the start. */
void AW_SpellMarkReport(void);
#endif
