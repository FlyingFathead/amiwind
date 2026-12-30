/* SPDX-License-Identifier: GPL-2.0-or-later
 * The scripts' MessageBox (v0.0.51): the text with its numbers formatted in, its buttons, the button the player
 * chose. The rules (aw_msgbox_rules.c) have no engine dependencies and are host-tested (tests/aga_msgbox_test.c);
 * aw_msgbox.c shows the box in the game.
 */
#ifndef AW_MSGBOX_H
#define AW_MSGBOX_H

/* CRIME-RELEASE-LINE-CUT-62: room for a long jail release (its first line and a line for every skill it changed) */
#define AW_MSGBOX_TEXT 1024
#define AW_MSGBOX_LINES 32                         /* at most this many text lines are drawn */
#define AW_MSGBOX_BUTTONS 12
/* SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: the masters' longest button label is 49 characters (48 kept 47: two were cut) */
#define AW_MSGBOX_LABEL 64

typedef struct {
    int open;                                      /* a box with buttons is shown */
    int count,selection;                           /* its buttons, the one the keys are on */
    int pressed;                                   /* the button chosen, -1 none; GetButtonPressed takes it */
    char text[AW_MSGBOX_TEXT];
    char button[AW_MSGBOX_BUTTONS][AW_MSGBOX_LABEL];
} aw_msgbox_t;

/* The keys of a shown box (AW_MsgBoxKey). */
enum {AW_MSGKEY_PREVIOUS=1,AW_MSGKEY_NEXT,AW_MSGKEY_CHOOSE,AW_MSGKEY_DIGIT=10};   /* DIGIT+n: button n (1-9) */

/* MWScript's message text (OpenMW interpreter formatMessage): %% a percent sign; %d %D the whole part of the next
 * number; %f %F %g %G %e %E the next number, with an optional ".N" precision (and a width); %s %S (string arguments
 * the compiler does not pass) are kept as written. A missing number reads 0. Returns the length written. */
int AW_MsgBoxFormat(char *out,int capacity,const char *format,const float *numbers,int number);
/* How long a box without buttons stays (OpenMW: the text's length times fMessageTimePerChar 0.1 s), 3 to 10 s. */
double AW_MsgBoxSeconds(const char *text);
void AW_MsgBoxReset(aw_msgbox_t *m);
/* A box with COUNT buttons (COUNT >= 1): it replaces a shown one (OpenMW createInteractiveMessageBox), and the
 * last choice is forgotten. Buttons past AW_MSGBOX_BUTTONS are left out. */
void AW_MsgBoxOpen(aw_msgbox_t *m,const char *text,const char *const *buttons,int count);
/* A key of a shown box: returns the button chosen (and closes the box), else -1. */
int AW_MsgBoxKey(aw_msgbox_t *m,int key);
/* GetButtonPressed: the button chosen, once; -1 until the next choice. */
int AW_MsgBoxTake(aw_msgbox_t *m);
/* CRIME-RELEASE-LINE-CUT-62: how many of a text's LINES (wrapped) a box with button ROWS shows on a screen SCREEN pixels
 * high, with LINE pixels a line: every line while the box fits (8 above and below the text, 24 a button row, 8 from
 * the screen's edges), else as many as fit (at least 1, at most AW_MSGBOX_LINES). OpenMW's box grows with its text. */
int AW_MsgBoxLinesShown(int lines,int rows,int screen,int line);

/* Where a box and its buttons are (MSGBOX-NO-CURSOR-62; the pointer's hit test and the drawing share them). FRAME
 * and RECT: x, y, w, h. A script's box: TEXT_PX of text on a VW x VH screen; the death box: AW_DEATHBOX_W x _H.
 * ButtonAt: the button under PX, PY, else -1. */
#define AW_MSGBOX_PER_ROW 3
#define AW_DEATHBOX_W 280
#define AW_DEATHBOX_H 96
void AW_MsgBoxLayout(int count,int vw,int vh,int text_px,int frame[4]);
void AW_MsgBoxButtonRect(int count,int i,const int frame[4],int rect[4]);
int AW_MsgBoxButtonAt(int count,const int frame[4],int px,int py);
/* UI-TEXT-BOX-CLEARANCE-64: each button as wide as its label plus AW_MSGBOX_BUTTON_PAD on each side, at least
 * AW_MSGBOX_BUTTON_MIN: the shared layout's numbers (aw_layout.c aw_layout_metrics button_pad, button_min, button_h,
 * button_gap); the plan sizes its buttons by aw_layout.c AW_LayoutButtonWidth, the rule AW_LayoutBox uses. */
#define AW_MSGBOX_BUTTON_PAD 12
#define AW_MSGBOX_BUTTON_MIN 48
#define AW_MSGBOX_BUTTON_H 22       /* a button of one line */
#define AW_MSGBOX_ROW_GAP 2         /* between two rows: a row of one-line buttons every 24 rows, as before */
/* SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: THE BOX'S LAYOUT, worked out once from its text and its buttons' labels and used
 * by the drawing and by the pointer's hit test alike (MSGBOX-NO-CURSOR-62). Before it, a box was 300 wide with its
 * buttons in rows of three, each button at most its third of the row, and a longer label was drawn over the frames.
 * The rule is OpenMW 0.51's InteractiveMessageBox (apps/openmw/mwgui/messagebox.cpp 231-387): every button as wide as
 * its label and its padding; the buttons in one centred row only when that row is narrower than the text, else one
 * under another, each centred, and the box as wide as the widest button. On the 320 x 200 screen buttons one under
 * another can need more rows than the screen has; then they stand in the fewest columns (2, 3, ...) that keep the box
 * and all its text lines on the screen, row after row, each row centred. The box is at least as wide as before (300,
 * or the screen less 16), grows to its widest row and never past the screen less 16, and is centred. A label wider
 * than the widest box the screen allows is wrapped at a word into two centred lines (AW_MsgBoxLabelSplit).
 * UI-TEXT-FIT-ALL-BOXES-73, the maintainer's order for any text in any box or button: (1) the box or button widens (up
 * to the screen less 8 when nothing fits the screen less 16: SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72's wolf riddle);
 * (2) a label wraps to a second line and its button grows; (3) only when neither fits, the text is drawn in the console
 * font, the small one (4 pixels a character, a line of 8 rows): a label as one line (small[]), the box's text when its
 * lines do not all fit the screen in the UI font (AW_MsgBoxPlanSmallText); (4) never cut, never over an edge.
 * MEASURE: a text's width in pixels in the buttons' font. LINE_H: that font's line height. TEXT_W: the widest line of
 * the box's text as it is drawn (or the width of whatever the box shows above its buttons); TEXT_LINES its lines. */
#define AW_MSGBOX_SMALL_W 4         /* the console font's small letters: 3 columns and 1 clear */
#define AW_MSGBOX_SMALL_LINE 8      /* a line of them: 5 rows of letters and 3 clear */
typedef int (*aw_msgbox_measure_t)(const char *text);
typedef struct {
    int frame[4];                    /* x, y, w, h */
    int lines;                       /* the text's lines shown: all of them while the box fits the screen, at least 1 */
    int line_h;                      /* the text's line: LINE_H, or AW_MSGBOX_SMALL_LINE in the console font */
    int text_small;                  /* the text in the console font (UI-TEXT-FIT-ALL-BOXES-73 (3)) */
    int count,rows,per_row;          /* the buttons, their rows, and how many stand in a full row */
    int rect[AW_MSGBOX_BUTTONS][4];
    int split[AW_MSGBOX_BUTTONS];    /* a label in two lines: the byte its second line starts at; 0: one line */
    int small[AW_MSGBOX_BUTTONS];    /* a label in the console font, one line (UI-TEXT-FIT-ALL-BOXES-73 (3)) */
} aw_msgbox_plan_t;
void AW_MsgBoxPlan(aw_msgbox_plan_t *p,int count,const char *const *labels,aw_msgbox_measure_t measure,int line_h,
                   int text_w,int text_lines,int vw,int vh);
/* the same plan with the box's text in the console font: SMALL_W its widest line and SMALL_LINES its lines, as
 * AW_MsgBoxSmallText counts them at the width the UI font's lines were counted at; LINE_H stays the buttons' font's */
void AW_MsgBoxPlanSmallText(aw_msgbox_plan_t *p,int count,const char *const *labels,aw_msgbox_measure_t measure,
                            int line_h,int small_w,int small_lines,int vw,int vh);
/* a line of TEXT in the console font WIDTH pixels wide into OUT, as aw_ui.c AW_UILine: whole words while they fit, a
 * longer word split; returns the rest. AW_MsgBoxSmallText: the text's lines so (at most AW_MSGBOX_LINES), its widest
 * line in pixels in WIDEST. AW_MsgBoxSmallWidth: a text's width in that font. */
const char *AW_MsgBoxSmallLine(const char *text,int width,char *out,int capacity);
int AW_MsgBoxSmallText(const char *text,int width,int *widest);
int AW_MsgBoxSmallWidth(const char *text);
int AW_MsgBoxPlanButtonAt(const aw_msgbox_plan_t *p,int px,int py);
/* THE FIT HELPER for any boxed label: 0 when LABEL fits in ROOM pixels (or has no space between words), else the byte
 * its second line starts at, the word break that leaves the two lines most even */
int AW_MsgBoxLabelSplit(const char *label,int room,aw_msgbox_measure_t measure);
/* line LINE (0 or 1) of button I's LABEL as the plan splits it, in OUT */
const char *AW_MsgBoxPlanLabelLine(const aw_msgbox_plan_t *p,int i,const char *label,int line,char *out,int capacity);
void AW_DeathBoxButtonRect(int count,int i,int vw,int vh,int rect[4]);
int AW_DeathBoxButtonAt(int count,int vw,int vh,int px,int py);

/* The game (aw_msgbox.c): show a box (no buttons: a timed notice), its keys and drawing (1 = the key was used). */
void AW_MsgBoxShow(const char *text,const char *const *buttons,int count);
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: who raises the next AW_MsgBoxShow, for dbg events box ("global script ID",
 * "script ID on reference R"; NULL or none: "the engine"); used by that one call, kept with its box for the press */
void AW_MsgBoxRaisedBy(const char *who);
int AW_MsgBoxActive(void);
int AW_MsgBoxGameKey(int key);
void AW_MsgBoxDraw(void);
/* UI-TEXT-FIT-ALL-BOXES-73 (3): a plan's text (text_small) and a label (small[]) in the console font, in COLOUR */
void AW_MsgBoxSmallTextDraw(const int frame[4],const char *text,int width,int shown,int colour);
void AW_MsgBoxSmallLabelDraw(const int rect[4],const char *label,int colour);
int AW_MsgBoxPressed(void);
void AW_MsgBoxClear(void);
/* MULTIPLAYER-ARENA-DUEL-76: the engine's own question (the Arena cable warning): drawn and keyed as a script's box and
 * over it, button 0 selected; CHOSEN gets the button pressed (Esc: 0), never GetButtonPressed; VALID (may be NULL) is asked
 * every frame whether it still stands, else it closes as button 0, as it does when another question or a script's box with
 * buttons replaces it or AW_MsgBoxAskClose is called. A script's open box and its pending choice are left alone. */
void AW_MsgBoxAsk(const char *text,const char *const *buttons,int count,void (*chosen)(int button),int (*valid)(void));
void AW_MsgBoxAskClose(void);
int AW_MsgBoxAskOpen(void);
#endif
