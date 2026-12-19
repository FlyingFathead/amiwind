/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_charmenu.h: dbg charactermenu (OPENING-PLAYED-FROM-RESTART-75; docs/FS-UAE-DEVELOPMENT.md "Character creation by
 * script"): the opening's character windows worked by a script the way a player works them, with the keys: the name
 * typed at the ship's name entry, the guard's movement hint closed, the race, the class (from the class list) and the
 * birthsign picked by name, the review accepted. Each step looks at the window as it is now and presses ONE key (an
 * arrow to the named row, Enter, Escape back to the class choice, Backspace, a letter), each through dbg menudelay's
 * pace (aw_menudelay.h), until the window has taken the choice or a check fails. A book window or the container strip
 * open over a character window takes the keys first: the step then fails and says so (the papers the review leaves on
 * the table are taken with the book window's own Take, dbg reader take). Nothing in the game is set directly:
 * the windows take each key as a player's (keys.c -> aw_intro.c AW_IntroKey -> aw_character.c AW_CharacterKey).
 *
 * The decisions have no engine dependencies and are host-tested (tests/aga_charmenu_test.c): AW_CmNext, given the goal
 * and what the windows show, gives the next key, or the done line, or the FAILED line. */
#ifndef AW_CHARMENU_H
#define AW_CHARMENU_H

#define AW_CM_TEXT 32         /* a name typed at most: the name entry's own room (aw_story.name) */
#define AW_CM_PRESSES 96      /* keys one step may press at most: past it the step fails */
#define AW_CM_WAIT 300        /* seconds a step waits for its window to open, then fails */

enum {AW_CM_NAME=1,AW_CM_OK,AW_CM_RACE,AW_CM_CLASS,AW_CM_SIGN,AW_CM_REVIEW};
/* the keys a step presses (the glue gives the engine's codes) */
enum {AW_CMK_ENTER=1,AW_CMK_ESCAPE,AW_CMK_LEFT,AW_CMK_RIGHT,AW_CMK_UP,AW_CMK_DOWN,AW_CMK_BACKSPACE,AW_CMK_CHAR};
/* the character windows' menus (aw_character.c menu) and the class step's windows (AW_CharacterClassWindow) */
#define AW_CM_MENU_RACE 1
#define AW_CM_MENU_CLASS 2
#define AW_CM_MENU_SIGN 3
#define AW_CM_MENU_REVIEW 4
#define AW_CM_CLASS_LIST 0
#define AW_CM_CLASS_CHOICE 3
#define AW_CM_WAY_LIST 1     /* the class choice's row of the class list (aw_character.c way_take) */
#define AW_CM_ROW_OK 4       /* the race window's OK row (aw_character.c row 4) */
#define AW_CM_ROW_STATS 5    /* its View Stats button (STATS_ROW) */

typedef struct {
    int kind;                      /* AW_CM_NAME ... */
    int target,count;              /* the race, class or sign wanted and the catalogue's count */
    char text[AW_CM_TEXT];         /* the name to type; the word asked for (its lines) */
    int on,started,presses,queued; /* under way; its window seen open; keys pressed; a key waits in dbg menudelay */
    double until;                  /* the time its window must have opened by */
} aw_cm_goal_t;

/* what the windows show now */
typedef struct {
    int input;                     /* 1: a key now reaches the game's windows (no console or menu over them) */
    int reader;                    /* a book or a note open (aw_reader.c): it takes the keys first */
    int container;                 /* the container strip open (aw_cstrip.c): it takes the keys first too */
    int prompt;                    /* the ship's prompts (aw_intro.c): 0 none, 1 the name entry, 2 the movement hint */
    char typed[AW_CM_TEXT];        /* the name entry's text */
    int menu,row,race,clas,birth;  /* the open character window and its choice (aw_character.c); menu 0: none */
    int confirming,confirm_yes,stats_open,class_window,way_row;
    int taken_race,taken_class,taken_birth;   /* the character's own (aw_character), what an accepted window left */
} aw_cm_seen_t;

typedef struct {int key,shift,ch;} aw_cm_key_t;   /* AW_CMK_*, Shift held, the letter for AW_CMK_CHAR */

/* the next key (1, *KEY filled), its window not open yet (2: wait), the step done (0, OUT its done line) or failed
 * (-1, OUT its FAILED line) */
int AW_CmNext(aw_cm_goal_t *g,const aw_cm_seen_t *s,aw_cm_key_t *key,char *out,int size);
/* "charactermenu: STEP [WORD]: WHAT\n" into OUT; returns R */
int AW_CmLine(const aw_cm_goal_t *g,char *out,int size,int r,const char *what);
const char *AW_CmStepWord(int kind);     /* "name", "ok", "race", "class", "sign", "review" */
const char *AW_CmWindowWord(int kind);   /* "the name entry", ... */
/* NAME (a catalogue id or name, any case, '_' for a space, a sign's name with or without its leading "The") matches */
int AW_CmMatch(const char *want,const char *id,const char *name);
/* a name as the entry takes it: letters, digits, space ('_' typed as one), apostrophe, hyphen, dot; 0 otherwise */
int AW_CmNameOk(const char *text,char *out,int size);
/* the engine side (aw_charmenu.c): the command, its key callback and its reset; called once by aw_debug.c */
void AW_CharMenuInit(void);

#endif
