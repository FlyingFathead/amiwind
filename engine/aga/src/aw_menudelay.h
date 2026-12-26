/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_menudelay.h: dbg menudelay MS (DBG-MENUSPEED-75; docs/FS-UAE-DEVELOPMENT.md "Scripted input at a set pace"): the
 * pause in milliseconds before each scripted window key press and the glide time of a scripted pointer move, so a
 * test run of menus, character creation, the name entry and conversations can be watched at a set pace. Only the
 * timing of scripted input changes, never the game's state. 0 or off (the default) is today's speed: every scripted
 * input at once, as before. Not saved: a load and New Game set it off.
 *
 * The queue's rules have no engine dependencies and are host-tested (tests/aga_menudelay_test.c): scripted inputs in
 * the order given; a key press or a button press waits the delay after the input before it (the pointer resting on its
 * target); a button release follows in the next frame; a pointer move glides over the delay in steps proportional to
 * the time passed, its parts adding up to the whole move; a check (the commands' own next decision, their done or
 * FAILED line) runs when the inputs before it are done. AW_MdFrame returns the inputs a frame gives the engine, and
 * keeps the seconds the queue held scripted input waiting (the step executor's waits add them to their timeouts, so a
 * waitfor never runs out because of the delay).
 * dbg watchpace (aw_watchpace.h, TOOLKIT-LIVE-TEST-VIEW-73) uses the same queue for its reading pause: an input may
 * carry a REST, milliseconds it waits before it is given on top of the delay (0, the default: none), so a key or a
 * button waits there while the text it answers is read; the watch pace's turns add their seconds to the same held
 * clock (AW_ScriptHeld). With dbg watchpace off no input carries a rest and nothing here changes. */
#ifndef AW_MENUDELAY_H
#define AW_MENUDELAY_H

#define AW_MD_MAX_MS 10000      /* the longest delay: 10 s */
#define AW_MD_QUEUE 96          /* scripted inputs waiting at most */
#define AW_MD_RELEASE_FRAMES 1  /* a release follows its press in the next frame */

enum {AW_MD_KEY=1,AW_MD_BUTTON,AW_MD_MOVE,AW_MD_CHECK};

typedef struct {
    unsigned char kind;   /* AW_MD_KEY: a key pressed and released; AW_MD_BUTTON: a mouse button DOWN or up; AW_MD_MOVE:
                           * the pointer by DX DY; AW_MD_CHECK: no input, the caller's TAG when the inputs before it are done */
    unsigned char shift;  /* AW_MD_KEY: with Shift held (a capital letter typed) */
    unsigned char down;   /* AW_MD_BUTTON: 1 press, 0 release */
    int key,dx,dy,tag;    /* TAG: the caller's own number, handed back with the input's last action */
    int rest;             /* dbg watchpace's reading pause: milliseconds a key, a button or a check waits before it is
                           * given, on top of the delay; 0: none */
} aw_md_event_t;

/* one input a frame gives the engine: an event's whole key or button, or a glide's part (DX DY); LAST 1 on the action
 * that ends its event (a glide's last part, a zero part when the glide had nothing left) */
typedef struct {
    unsigned char kind,shift,down,last;
    int key,dx,dy,tag;
} aw_md_act_t;

typedef struct {
    int ms;                          /* the delay; 0: off */
    aw_md_event_t q[AW_MD_QUEUE];
    int head,count;
    int started;                     /* the head event's wait or glide has begun (at SINCE) */
    double since;
    int moved_x,moved_y;             /* the head glide's parts given so far */
    double held;                     /* seconds the queue held scripted input waiting, since boot (only grows) */
    double last;                     /* the time of the last frame or queueing */
    unsigned long queued,given;      /* events queued and ended, since boot (the status line) */
} aw_md_t;

/* the words of dbg menudelay: "" status (0 returned, *MS untouched), "off" or "0" (1, *MS 0), a whole number of
 * milliseconds from 0 to AW_MD_MAX_MS (1, *MS set); -1 and WHY otherwise */
int AW_MdParse(const char *word,int *ms,char *why,int size);
/* the delay set; queued inputs keep their order (off: they all go in the next frame) */
void AW_MdSetDelay(aw_md_t *m,int ms);
/* 1 queued at NOW; 0 the queue is full (nothing queued) */
int AW_MdQueue(aw_md_t *m,const aw_md_event_t *e,double now);
/* 1 when an input given now would go at once: the delay off and nothing waiting */
int AW_MdImmediate(const aw_md_t *m);
/* the frame at NOW: up to CAPACITY inputs into OUT, their count returned */
int AW_MdFrame(aw_md_t *m,double now,aw_md_act_t *out,int capacity);
/* everything waiting dropped (New Game, a load, dbg menudelay off with a refusal); the delay kept */
void AW_MdClear(aw_md_t *m);
/* the status line: "Menu delay: ..." */
void AW_MdStatus(const aw_md_t *m,char *out,int size);

/* THE ENGINE SIDE (aw_menudelay.c): every scripted window input goes through these, through the same entry points a
 * real keyboard and mouse use (Key_Event, IN_AWMouseEvent). Each returns 1 when the input was given now (the delay off
 * and nothing waiting: today's behaviour, and the caller goes on at once), 0 when it was queued (TAG's function, set
 * with AW_ScriptOnDone, runs when it has been given), -1 when the queue is full (nothing given). */
int AW_ScriptKey(int key,int shift,int tag);
int AW_ScriptButton(int key,int down,int tag);
int AW_ScriptMove(int dx,int dy,int tag);
int AW_ScriptCheck(int tag);
/* dbg watchpace: a check that waits the reading pause of the text shown now (the book reader's take and close): 1 at
 * once when no pause is due (the watch pace off, or the text read), as without it; else queued (0) or the queue full */
int AW_ScriptRead(int tag);
/* dbg watchpace: SECONDS the automation waited for a turn of the view, added to the held clock (AW_MenuDelayHeld) */
void AW_ScriptHeld(double seconds);
void AW_ScriptOnDone(int tag,void (*fn)(int tag));
int AW_ScriptBusy(void);             /* scripted inputs waiting */
int AW_ScriptNow(void);              /* 1: an input given now goes at once (the delay off, nothing waiting) */
int AW_MenuDelayMs(void);
double AW_MenuDelayHeld(void);       /* the seconds scripted input waited, since boot */
void AW_MenuDelayInit(void);
/* > 0 while the script browser's chain runs (aw_scriptmenu.c, DBG-SCRIPT-MENU-PLAYTHROUGH-76): New Game and a load
 * leave the delay as set (what waits is still dropped), so a whole main quest in one session keeps its pace */
extern int aw_menudelay_keep;
/* the tags (one function each) */
enum {AW_SI_POINTER_MOVE=1,AW_SI_POINTER_PRESS,AW_SI_POINTER_RELEASE,AW_SI_POINTER_RPRESS,AW_SI_POINTER_RRELEASE,
      AW_SI_CHARMENU,AW_SI_READER,AW_SI_MENU,AW_SI_TAGS};   /* AW_SI_MENU: dbg menu pick, dbg exitmenu (aw_menu.c) */

#endif
