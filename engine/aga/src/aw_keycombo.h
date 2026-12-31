/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_keycombo.h: dbg sendkeycombo COMBO [MS] / release (SERIAL-CONSOLE-PLAIN-TERMINAL-78; docs/EXPERIMENTAL-SERIAL.md
 * "Keys sent to the game"): keys held together for a set time by a script or over the serial debug link, SHIFT+W for
 * one. Each goes down in the order written and comes up in the reverse order through Key_Event, as the keyboard gives
 * it, so the player's own bindings and settings decide what it does; nothing here names a game action.
 *
 * dbg sendmouse LMB / MMB / RMB [MS] / release is the same command for one mouse button. A button named so, in a combo too,
 * is the game's: with the debug HUD on (dbg hud on) the left one strikes and pins nothing, and the other two leave the HUD
 * open. MOUSE1 to MOUSE3 are the player's click: there the first pins and the others close the HUD (aw_inspect.c).
 * dbg sendmouse move X Y moves the mouse once, by the mouse's own path (in_amiga.c IN_AWMouseEvent): the view turns by the
 * player's own sensitivity, a window's pointer moves.
 *
 * NOTHING STAYS DOWN. The keys this command pressed are kept in a list of at most AW_KEYCOMBO_KEYS, each with its end
 * time (AW_KEYCOMBO_MAX_MS at most). They come up in the first frame served after that time, and at once on: release, the
 * serial debug link closing or giving up a silent transfer (a cable pulled between two commands is not noticed: the
 * hold's own time ends it), a map change, a load, New Game, the player's death, a window or the console opening or
 * a window closing, a demo, the recorder, an arena, another scripted input, a key bound anew, and when the game itself
 * let every key go (its window lost the focus, a video).
 * WHAT A KEY GAVE THE GAME ENDS TOO. The button command a press put in the command buffer (+aw_alt 202) is kept with the
 * key until its own end (-aw_alt 202) is in the buffer, once: also when a window takes the key's up, when the key is
 * bound to something else by then, when the player has taken the key over, and when the buffer has no room (the end then
 * waits for the first frame that has). No other button of the player's is touched for it: what the key is bound to at its
 * up gets no end from it (keys.c Key_Event), since its press gave it nothing.
 * THE PLAYER'S OWN KEYS ARE HIS. A key he holds already is not pressed again and not let go. A key he presses while
 * this command holds it is his from then on. Shift, Ctrl and Alt are looked up on the keyboard itself before they are
 * let go, as the last key or mouse button reported them (keys.c Key_AmigaQualifierHeld): the Amiga gives no key event for
 * one that is down already, and one whose up was lost is up from the next key or button on.
 * COST: nothing held: one pointer test a frame (aw_exec.c), one a key event and one a key bound (keys.c). Held: the
 * list and the few states above looked at once a frame. Nothing allocated, nothing saved. */
#ifndef AW_KEYCOMBO_H
#define AW_KEYCOMBO_H

#define AW_KEYCOMBO_KEYS 8        /* keys held at once at most, all combos together */
#define AW_KEYCOMBO_MAX_MS 10000  /* the longest hold: 10 s */
#define AW_KEYCOMBO_MOVE 2000     /* the farthest move of the mouse one dbg sendmouse gives, in its pixels */
#define AW_KEYCOMBO_BINDING 22    /* the longest button command (+moveright) a key may be bound to for a hold */

/* the named keys dbg sendkey and dbg sendkeycombo share: WORD's key in any case, NAME its spelling; 0 none */
int AW_KeyNamed(const char *word,const char **name);
/* why no scripted key can go in now, for dbg sendkey, sendkeys and sendkeycombo; NULL when one can */
const char *AW_ScriptKeysBlocked(void);
/* the refusal's line, by the command's own word (Cmd_Argv(1)); a script's running step is cancelled with WHY */
void AW_KeySendRefused(const char *why);
/* COMBO read whole: its keys in the order written, their count; 0 and WHY when any part of it is wrong */
int AW_KeyComboParse(const char *combo,unsigned char keys[AW_KEYCOMBO_KEYS],const char **why);
/* aw_winkeys sendkeycombo COMBO [MS] / release, and sendmouse LMB / MMB / RMB [MS] / release */
void AW_KeyComboCommand(void);
void AW_KeyComboInit(void);

#endif
