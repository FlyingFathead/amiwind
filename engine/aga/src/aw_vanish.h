/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_vanish.h: dbg vanish (DBG-VANISH-72; docs/AMIWIND_CONSOLE_COMMANDS.md "World / Travel"), the player out of the
 * world for clean evidence: no damage of any kind (as god mode), free flight through walls (as noclip), and no actor
 * notices the player (as notarget, and more: OpenMW 0.51 treats a fully invisible player as not there in every
 * awareness check, mwmechanics/actorutil.cpp isTargetMagicallyHidden and mechanicsmanagerimp.cpp awarenessCheck).
 *
 * ONE STATE OF ITS OWN (aw_vanish.c): vanish never writes the player's flags (FL_GODMODE, FL_NOTARGET) or its movetype,
 * so dbg god, noclip, notarget, photo mode and the debug cameras keep exactly their own state, in any order, whatever
 * vanish does. The readers that honour it ask for the effective values here:
 *   god        = FL_GODMODE or vanish                (AW_VanishFlags)
 *   unnoticed  = FL_NOTARGET or vanish               (AW_VanishFlags, AW_Vanished)
 *   noclip     = MOVETYPE_NOCLIP, or vanish while the player walks or flies (AW_VanishMovetype; a scene that holds the
 *                player still, MOVETYPE_NONE, still holds)
 * Not saved: a load or New Game (and dbg restartgame) ends it; a map change keeps it.
 *
 * On the Amiga the accessor is an ordinary function (aw_vanish.c is linked); in the host test programs, which link only
 * the files they test, it is a weak reference: without aw_vanish.c it is NULL and nothing is vanished. */
#ifndef AW_VANISH_H
#define AW_VANISH_H

struct edict_s;

#if defined(AMIGA) && defined(__m68k__)
struct edict_s *AW_VanishedEdict(void);
void AW_VanishFrame(void);
int AW_VanishPhotoHeld(void);
#define AW_VANISHED_EDICT() AW_VanishedEdict()
#define AW_VANISH_FRAME() AW_VanishFrame()
#define AW_VANISH_PHOTO_HELD() AW_VanishPhotoHeld()
#else
struct edict_s *AW_VanishedEdict(void) __attribute__((weak));
void AW_VanishFrame(void) __attribute__((weak));
int AW_VanishPhotoHeld(void) __attribute__((weak));
#define AW_VANISHED_EDICT() (AW_VanishedEdict?AW_VanishedEdict():(struct edict_s *)0)
#define AW_VANISH_FRAME() do{if(AW_VanishFrame)AW_VanishFrame();}while(0)
#define AW_VANISH_PHOTO_HELD() (AW_VanishPhotoHeld?AW_VanishPhotoHeld():0)
#endif

/* 1 when E is the vanished player (E is evaluated twice: pass a plain pointer) */
#define AW_Vanished(e) ((e) && (struct edict_s *)(e)==AW_VANISHED_EDICT())
/* E's flags as the readers see them: FL_GODMODE and FL_NOTARGET added while E is the vanished player */
#define AW_VanishFlags(e) ((int)(e)->v.flags|(AW_Vanished(e)?(FL_GODMODE|FL_NOTARGET):0))
/* E's movetype as the movement code sees it: noclip while E is the vanished player and walks or flies */
#define AW_VanishMovetype(e) (AW_Vanished(e) && ((int)(e)->v.movetype==MOVETYPE_WALK || \
                              (int)(e)->v.movetype==MOVETYPE_FLY)?MOVETYPE_NOCLIP:(int)(e)->v.movetype)

/* aw_vanish.c */
void AW_VanishInit(void);
int AW_VanishCommand(void);          /* aw_godmode vanish [photo] [on/off]: 1 when it was the vanish word (handled) */
/* AW_VanishPhotoHeld (above): 1 while dbg vanish photo (DBG-VANISH-PHOTO-MODE-72) holds vanish and photo mode on
 * together; aw_view.c starts no idle orbit camera then. Either one's own off, a load or New Game ends it. */
int AW_VanishOn(void);
void AW_VanishEnd(const char *why);  /* off with a console line naming WHY (a load); nothing when off */
int AW_VanishSet(int on);            /* dbg facetrack's ghost (DBG-FACETRACK-73): on or off quietly; the state before */
/* aw_combat.c: every fight on the player under way ends (fights between actors stay); the count */
int AW_CombatVanishEnd(void);

/* aw_vanish_rules.c, pure (tests/aga_vanish_test.c) */
/* the switch word: 1 on, 0 off, -1 toggle (no word), -2 not a switch word */
int AW_VanishWord(int argc,const char *word);
/* The HUD's VANISH mark (aw_ui.c): the word in the GOD mark's small letters (AW_SmallString, 3x5 in 4-pixel cells) at
 * the bottom right of the strip under the view (the view ends at VIEW_BOTTOM), left of the guard mark (GUARD_W pixels
 * wide, 0 when none is shown), on the strip's bottom line LIFT pixels up (the HUD's own lift, aw_ui.c hud_lift). 1 with
 * its top left in *X, *Y; 0 when there is no strip of 24 lines or no room right of AW_VANISH_MARK_LEFT (it is then left
 * out: never over the bars, the boxes, the debug strip's key hint, the effect icons, the view or its subtitles). */
#define AW_VANISH_MARK_W 24              /* "VANISH": 6 letters of 4 pixels */
#define AW_VANISH_MARK_H 6               /* 5 lines of letters and one under them */
#define AW_VANISH_MARK_LEFT 220          /* the bars and boxes (to 144) and the key hint (144 to 215) end left of it */
#define AW_VANISH_MARK_GAP 4
int AW_VanishMarkPlace(int width,int height,int view_bottom,int lift,int guard_w,int *x,int *y);
/* the pixels the effect icons leave free for the mark at the right end of their row (0 when not vanished) */
int AW_VanishMarkReserve(int vanished,int guard_w);

#endif
