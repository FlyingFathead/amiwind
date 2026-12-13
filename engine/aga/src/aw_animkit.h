/* SPDX-License-Identifier: GPL-2.0-or-later
 * The animation kit's debug console (dbg animkit, docs/ANIMKIT.md) and its
 * table of Morrowind's own animation groups.
 *
 * Pure parts (aw_animkit_rules.c, host-tested): the group table and the
 * command parser. Engine part (aw_animkit.c): the aw_animkit cvar, the
 * aw_animkit command and the per-frame forced group on one target.
 */
#ifndef AW_ANIMKIT_H
#define AW_ANIMKIT_H

/* Build-time switch: -DAW_ANIMKIT=0 compiles the kit out (movers play idle, dbg animkit only says so);
 * the default 1 keeps it, with the run-time cvar aw_animkit on top. */
#ifndef AW_ANIMKIT
#define AW_ANIMKIT 1
#endif

/* One Morrowind animation group (the skeleton's text keys) and the engine
 * group it plays as (aw_anim.h AW_ANIM_*), or -1: present in the data, not
 * wired yet. */
typedef struct {const char *name;int engine;} aw_animkit_group_t;
extern const aw_animkit_group_t aw_animkit_groups[];
extern const int aw_animkit_group_count;
/* The table row of NAME (case-insensitive), or -1. */
int AW_AnimKitFind(const char *name);
/* The engine group a name plays: an engine group name (idle, walk, run ...)
 * or a Morrowind group that is wired; -1 otherwise. */
int AW_AnimKitEngineGroup(const char *name);

enum {AW_ANIMKIT_HELP, AW_ANIMKIT_STATUS, AW_ANIMKIT_ON, AW_ANIMKIT_OFF, AW_ANIMKIT_LIST,
      AW_ANIMKIT_PLAY, AW_ANIMKIT_STOP, AW_ANIMKIT_SPEED,
      /* the animation stage (SKEL-ANIM-STAGE-52): the table's groups of the target, every group one after
       * another, a cast of skeletal actors lined up in front of the player */
      AW_ANIMKIT_GROUPS, AW_ANIMKIT_CYCLE, AW_ANIMKIT_STAGE};
/* group: an engine group (aw_anim.h), or -1 for a group played straight from a skeletal actor's shared table by
 * name (name); count: stage cast size, or 1 for "cycle all" (every staged or nearby skeletal actor). */
typedef struct {int kind;int group;float speed;int count;char name[32];} aw_animkit_cmd_t;
#define AW_ANIMKIT_STAGE_MAX 8
/* Parse "dbg animkit ..." arguments (argv[0] = the command). Returns 1 and
 * fills out, or 0 with out->kind = AW_ANIMKIT_HELP and a reason in out->name
 * (unknown subcommand, a group name too long, a speed outside 0.1..4, a stage
 * size outside 1..8). play takes any name: a wired one plays the engine group,
 * another is looked up in the target's animation table (skeletal actors). */
int AW_AnimKitParse(int argc,const char **argv,aw_animkit_cmd_t *out);

/* One group of a shared animation table played from its first to its last frame (inclusive) at rate frames a
 * second: *t (seconds into the group) advanced by dt; a loop wraps, a one-shot holds the last frame and sets *done
 * (may be NULL). Returns the table frame. Pure (host-tested). */
int AW_AnimKitSpanFrame(unsigned first,unsigned last,float rate,float *t,float dt,int loop,int *done);
/* HEART-OF-LORKHAN-LOOK-62: 1 when a group MWScript's PlayGroup or LoopGroup plays stays on its last frame once its
 * plays are done, 0 when the actor goes back to what its state plays. Rule from OpenMW 0.53 apps/openmw/mwmechanics/
 * character.cpp (read, not copied): updateAnimQueue leaves a scripted group that does not loop in place ("will stick
 * around forever"), and isLoopingAnimation calls a group looping when it has a "loop start" key (HAS_LOOP_START) or its
 * name, a weapon's short group cut off its end, is a movement, turn, swim, run, sneak, torch, idle (idle, idle2 to
 * idle9, idlesneak, idlestorm, idleswim), jump or inventory group of its list. The Heart of Lorkhan's death1 holds (it
 * shrinks and is hidden: it must not come back on its idle). Pure (host-tested). */
int AW_AnimKitScriptHolds(const char *group,int has_loop_start);
/* ACTOR-KNOCKOUT-NO-GET-UP-69: one frame of a knockout group FROM..TO (table frames) with its inner loop LFROM..LTO
 * ("loop start" .. "loop stop"; out of order or outside the group: none) at RATE frames a second, *T the seconds into
 * the part played, *INNER 1 once in the loop. While OUT it plays from the start into the loop and round it (no loop:
 * held at its end); let go it plays on from where it is to TO and sets *DONE (may be NULL) there. Pure (host-tested). */
int AW_AnimKitKnockoutFrame(int from,int to,int lfrom,int lto,float rate,float *t,int *inner,float dt,int out,int *done);

/* aw_anim.c (pure): 0 = movers play their idle frames (the previous method);
 * the playback rate multiplier of dbg animkit speed. */
extern int aw_anim_kit_enabled;
extern float aw_anim_kit_speed;

/* The combat playground's animation mode (aw_arena.c, docs/COMBAT.md "Combat playground"): E plays every combat
 * group of its shared table in turn, over and over (a baked actor: its layout's groups); 1 table, 2 baked layout,
 * 0 nothing to play. Label: the lead's group and attack phase ("weapononehand: slash"), 0 when no cycle runs.
 * Skeletal: a model with a shared table. Stop: every forced actor given back. */
struct edict_s;
int AW_AnimKitCombatCycle(struct edict_s *e);
int AW_AnimKitLabel(char *out,int size);
int AW_AnimKitSkeletal(int modelindex);
void AW_AnimKitStop(void);
/* The NPC gallery's views for stills (aw_gallery.c, NPC-FACE-GALLERY-RANKED-73): E held still on the first frame of its
 * idle group (its table's, or its baked layout's; *IDLE 0: it has none, its frame kept) until AW_AnimKitStop; the
 * frame, or -1 when it cannot be held. */
int AW_AnimKitHold(struct edict_s *e,int *idle);
void AW_AnimKitInit(void);
void AW_AnimKitTick(void);
/* aw_magic.c: the actor plays its table's spellcast group for "self" / "touch" / "target" once, from the variant's
 * start key to its stop key; the seconds from start to the "<variant> release" key (when the spell leaves), or -1
 * (no table, no group or keys, or the kit off or compiled out). */
struct edict_s;
float AW_AnimKitCast(struct edict_s *e,const char *variant);
/* ACTOR-ATTACK-ONE-CLOCK-69, aw_combat.c at the start of a swing or shot (ATTACK: 0 chop, 1 slash, 2 thrust): 1 and
 * the time of the span the pick will show for it (its weapon group's "<type> start" .. "<type> large follow stop", a
 * shot's "shoot start" .. "shoot follow stop") in seconds at the table's rate, the weapon's speed not in, and the share
 * of it where that group's hit key ("<type> hit", "shoot release"; a creature's own attackN: "hit", else its start) lies;
 * 0 when the pick would not show such a span (no table, the pick or the kit off, a group or key missing): the caller
 * keeps its layout's clock. */
int AW_AnimKitAttackTiming(struct edict_s *e,int attack,float *seconds,float *hit_fraction);
/* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69, aw_combat.c at the start of a creature's swing: how many of its own attack
 * groups (attack1 .. attack3) the pick shows its attack with (the fight rolls its attack type among them: the group
 * shown and the damage dealt are one roll); 0 when its attack is a weapon's group, or under the conditions above. Since
 * v0.0.70-dev6 such a creature's swing is timed by its attack group (the "hit" key, or its start). */
int AW_AnimKitOwnAttacks(struct edict_s *e);
/* ACTOR-ATTACK-ONE-CLOCK-69, aw_combat.c at the start of a hit recovery: 1 and the seconds of the hitN the pick will
 * show for it (rolled here and kept for the send), its "start" .. "stop" at the table's rate; 0 as above (the caller
 * keeps its layout's hit group). */
int AW_AnimKitHitTiming(struct edict_s *e,float *seconds);
/* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69, aw_combat.c: 1 while E plays its draw (no swing or shot starts under it); 1 when
 * the send will play E's put-away after its fight (its weapon and shield stay in the hand until the detach key). */
int AW_AnimKitDrawing(struct edict_s *e);
int AW_AnimKitSheathes(struct edict_s *e);
/* ACTOR-KNOCKOUT-NO-GET-UP-69, aw_combat.c while E gets up from a knockout: 1 once the send has played E's knockout group
 * on to its stop key, 0 while it plays, -1 when the send does not play E's knockout by its own clock (no table, the pick
 * or the kit off, not driven for half a second): the caller times the get-up by its layout's knock group. */
int AW_AnimKitKnockoutDone(struct edict_s *e);
#endif
