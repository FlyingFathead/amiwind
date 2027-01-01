/* SPDX-License-Identifier: GPL-2.0-or-later
 * Extras > Vivec Arena in the menus (aw_menu.c) and the Arena it starts (aw_arena.c, aw_pit_game.inc):
 * MULTIPLAYER-ARENA-DUEL-76, EXTRAS-MENU-54. The page gives the console's own commands (aw_arenapit, aw_pit host,
 * aw_pit join) and nothing else, so there is one way into a fight and every guard of it holds. */
#ifndef AW_ARENA_MENU_H
#define AW_ARENA_MENU_H

/* aw_arena.c: why the practice fight (DUEL 0) or the cable duel (DUEL 1) cannot start now, in plain words for the
 * player; NULL when it can. Nothing is changed, loaded or opened. */
const char *AW_ArenaRefusal(int duel);

#ifdef AW_PIT_LINK
/* aw_pit_game.inc: the serial speed chosen for the next duel (aw_arena_baud, saved): 38400 or 19200; 9600, for
 * debugging, only from the console. A duel takes it once, when the player answers the cable warning. */
#define AW_PIT_BAUD_NAME "aw_arena_baud"
int AW_PitBaud(void);
#endif

/* aw_menu.c: 1 once after the page gave the command that runs now (0 for one typed in the console) */
int AW_MenuArenaAsked(void);
/* aw_menu.c: the page again, on the row the player chose, with WHY in a box when it is not NULL (kept by pointer: a
 * constant text) */
void AW_MenuArenaReturn(const char *why);
/* aw_menu.c: the map or the whole game is about to go (screen.c SCR_BeginLoadingPlaque, the first step of every accepted
 * load, the same map again included; aw_pit_game.inc AW_PitDisconnect, the first step of the game's end). The Duel page
 * goes with it, before anything new is allocated: its picture's memory and palette and a reason shown in its box. LOADING
 * 1: the loading screen is drawn next, 0: whatever comes. A map that is refused never gets here. */
void AW_MenuArenaLeave(int loading);

/* aw_arena_page.c: the Duel page's picture and its four buttons, by number: 0 Host Duel, 1 Join Duel, 2 Setup, 3 Back.
 * aw_menu.c owns the page (what is selected, what a button does) and the memory's times: Open takes it (1: the picture is
 * there; 0: it is not, the console has said why), Close gives it back. */
#define AW_ARENA_BUTTONS 4
int AW_ArenaPageOpen(void);
void AW_ArenaPageClose(void);
void AW_ArenaPageCovered(void);            /* the loading screen covers the closed picture: no black frame of its own */
int AW_ArenaPageHeld(void);
void AW_ArenaPageButton(int button,int *x,int *y,int *w,int *h);
int AW_ArenaPageHit(int x,int y);          /* the button at X Y of the 320 x 200 screen, -1 none */
int AW_ArenaPageMove(int button,int key);  /* the button an arrow key or Tab goes to from BUTTON */
void AW_ArenaPageDraw(int button);         /* the whole screen, BUTTON lit */
int AW_ArenaPageDrawn(void);               /* 1: the picture was drawn in this frame (screen.c: nothing goes over it) */
void AW_ArenaPageCursor(int x,int y);      /* the pointer, in the picture's colours */
void AW_ArenaPageFrame(int on);            /* once a frame, before anything is drawn: whether the picture is this frame's */
unsigned char *AW_ArenaPagePalette(void);  /* the palette of this frame, NULL: not the page's concern */

#endif
