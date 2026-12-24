/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-SCREEN-REPORT-73: the screen report, schema "aw-screen 1" (docs/DEBUG_SCREEN_REPORT.md): what the screen shows,
 * for a scripted play test: the windows top first, every text drawn, every clickable target with its rectangle,
 * label and record id, the pointer, and a generation per window that moves when what it reports changes.
 *
 * aw_screen_rules.c holds the rules (no engine dependencies: the report's tables, the logical ids, which window a
 * drawn text belongs to, the generations and the line format; host tested by tests/aga_screen_test.c); aw_screen.c the
 * engine's side (dbg screen, the capture of one drawn frame, the push). A window gives its own part through an
 * aw_screen_sink_t, so the window's file needs nothing of these to link (its host tests stay as they are).
 * This header is not in quakedef.h's include closure: nothing here enters the world's keys. */
#ifndef AW_SCREEN_H
#define AW_SCREEN_H

#define AW_SCREEN_PREFIX "aw-screen 1 "     /* every line of a report starts with it, then one JSON object */
#define AW_SCREEN_NAME 24                   /* a window's name, kinds */
#define AW_SCREEN_KIND 12
#define AW_SCREEN_ID 72                     /* a logical id, a record id */
#define AW_SCREEN_TEXT 128                  /* a text, a label, a title (longer ones cut) */
#define AW_SCREEN_KEY 8
#define AW_SCREEN_WINDOWS 16
#define AW_SCREEN_TEXTS 256
#define AW_SCREEN_TARGETS 160
#define AW_SCREEN_LINE 1024                 /* the longest line AW_ScreenLine writes */

typedef struct {
    char name[AW_SCREEN_NAME],title[AW_SCREEN_TEXT];
    int modal,framed,rect[4];               /* framed 0: no frame of its own ("rect":null) */
    unsigned long gen;
} aw_screen_window_t;
typedef struct {
    char win[AW_SCREEN_NAME],kind[AW_SCREEN_KIND],text[AW_SCREEN_TEXT];
    int rect[4];
} aw_screen_text_t;
typedef struct {
    char win[AW_SCREEN_NAME],kind[AW_SCREEN_KIND],id[AW_SCREEN_ID],label[AW_SCREEN_TEXT],rec[AW_SCREEN_ID],
         key[AW_SCREEN_KEY];
    int rect[4],on,hover,sel;               /* rec[0]/key[0] 0: null */
} aw_screen_target_t;
typedef struct {
    unsigned long seq,frame,gen;
    long ms,cost_us;
    int ask;                                /* 1 asked (dbg screen), 0 pushed */
    int width,height;
    int pointer,px,py,down;                 /* pointer 0: none on the screen ("pointer":null) */
    char pointer_win[AW_SCREEN_NAME];
    int windows,texts,targets,hidden,cut;
    aw_screen_window_t window[AW_SCREEN_WINDOWS];
    aw_screen_text_t text[AW_SCREEN_TEXTS];
    aw_screen_target_t target[AW_SCREEN_TARGETS];
    int ordered;                            /* 1: the lines follow the orders below (AW_ScreenOrder) */
    short text_order[AW_SCREEN_TEXTS],target_order[AW_SCREEN_TARGETS];
} aw_screen_t;

/* A window's part of the report: its file calls these through the sink (no link to the rules). WINDOW: RECT NULL when
 * it has no frame of its own. TARGET: the id is ID_KIND ":" ID_NAME (lower case, spaces as one; ID_NAME NULL: ID_KIND
 * alone), "#2", "#3" after it for the same id again in the window; REC and KEY NULL or "": none. POINTER: the window's
 * pointer (the first one given counts). */
typedef struct aw_screen_sink_s {
    void *report;
    int (*window)(void *report,const char *name,const char *title,int modal,const int *rect);
    int (*text)(void *report,const char *win,const char *kind,const int rect[4],const char *text);
    int (*target)(void *report,const char *win,const char *kind,const char *id_kind,const char *id_name,
                  const int rect[4],const char *label,const char *rec,int on,int hover,int sel,const char *key);
    void (*pointer)(void *report,const char *win,int x,int y,int down);
} aw_screen_sink_t;

/* ---- the rules (aw_screen_rules.c) ---- */
void AW_ScreenReset(aw_screen_t *s);
void AW_ScreenSink(aw_screen_sink_t *k,aw_screen_t *s);   /* a sink writing into S */
int AW_ScreenWindow(aw_screen_t *s,const char *name,const char *title,int modal,const int *rect);
int AW_ScreenText(aw_screen_t *s,const char *win,const char *kind,const int rect[4],const char *text);
int AW_ScreenTarget(aw_screen_t *s,const char *win,const char *kind,const char *id_kind,const char *id_name,
                    const int rect[4],const char *label,const char *rec,int on,int hover,int sel,const char *key);
void AW_ScreenPointer(aw_screen_t *s,const char *win,int x,int y,int down);
int AW_ScreenFind(const aw_screen_t *s,const char *name);  /* a window's index, -1 none */
/* the logical id ID_KIND ":" ID_NAME as AW_ScreenTarget writes it, before the "#N" of a repeat */
void AW_ScreenId(char *out,int capacity,const char *id_kind,const char *id_name);

/* What a frame drew (the layout recorder's records, aw_layout.h kinds, in drawing order) given to the windows. */
typedef struct {int kind,x,y,w,h;char text[AW_SCREEN_TEXT];} aw_screen_drawn_t;
/* Each drawn text (AW_LAYOUT_TEXT) not covered whole by a box drawn after it (then it is hidden: counted in
 * s->hidden) goes to the top-most window with a frame that holds its centre; else to the notice window when NOTICE
 * holds it (NULL: no notice shows); else to the top-most window without a frame that is neither the console nor the
 * notices. A text equal to its window's title in the title row is a "title", the notices' texts "notice", the bottom
 * window "game"'s texts "hud" (NAME, the crosshair's name: "name"), others "text". Exact repeats (a frame drawn twice)
 * are one text. */
void AW_ScreenAttribute(aw_screen_t *s,const aw_screen_drawn_t *d,int n,const char *notice,const char *name);
/* The order of the lines: the texts by window (top first), then top to bottom, then left to right; the targets by
 * window, each window's in the order it gave them. */
void AW_ScreenOrder(aw_screen_t *s);

/* The generations: each window's moves when anything it reports changes, apart from hover, sel and the pointer (the
 * bottom window "game" counts its targets only: its HUD texts change every moment); the screen's moves when any
 * window's does or the stack changes. SEEN keeps what the last report held; zero it to start. */
#define AW_SCREEN_SEEN 32
typedef struct {
    char name[AW_SCREEN_SEEN][AW_SCREEN_NAME];
    unsigned long hash[AW_SCREEN_SEEN],gen[AW_SCREEN_SEEN];
    int count;
    unsigned long stack,gen_screen;
} aw_screen_seen_t;
/* sets every window's gen and s->gen; returns 1 when the screen's generation moved */
int AW_ScreenGenerations(aw_screen_t *s,aw_screen_seen_t *seen);

/* The lines: 1 screen line, the windows, the texts, the targets, 1 end line. Line I (0..AW_ScreenLines-1) into OUT
 * (at least AW_SCREEN_LINE bytes), with the prefix and a line end; returns its length. */
int AW_ScreenLines(const aw_screen_t *s);
int AW_ScreenLine(const aw_screen_t *s,int i,char *out,int capacity);
/* The run log's line (aw_screen_logged): ONE line, no line end, never a '|', at most AW_SCREEN_SUMMARY bytes (a longer
 * one ends in "..."):
 *   screen seq=S why=ask|push gen=G f=FRAME top=NAME input=NAME stack=NAME:GEN,NAME:GEN,... title="..."
 *          texts="..." / "..." targets=ID,ID,...
 * the stack every window top first with its own generation; title, texts and targets those of the INPUT window (the
 * top modal one, else game): its texts in reading order without its title (over play: the notice's lines first, the
 * view's HUD lines left out), its targets that take a click now (on). In the quoted strings " and \ are escaped; every
 * byte outside printable ASCII and every '|' (and, in a name or an id, a ',') is written \u00XX. Returns its length. */
#define AW_SCREEN_SUMMARY 900
int AW_ScreenSummary(const aw_screen_t *s,char *out,int capacity);

/* ---- the engine's side (aw_screen.c) ---- */
void AW_ScreenInit(void);
extern void (*aw_screen_after_frame)(void);   /* host.c calls it after the frame's screen; NULL: nothing wanted */
/* the run log (the step executor sets it while a batch runs, NULL by default): called with AW_ScreenSummary's line
 * after every report the engine prints, asked or pushed */
extern void (*aw_screen_logged)(const char *summary);

/* ---- the windows' parts (each in its own file; called only while a report is made) ---- */
void AW_DialScreen(const aw_screen_sink_t *k);        /* aw_dialwin.c: the conversation, when one is open */
unsigned long AW_DialScreenMark(void);                /* its cheap change mark for the push (no text read) */
void AW_InventoryScreen(const aw_screen_sink_t *k);   /* aw_worldui.c: the inventory window */
unsigned long AW_InventoryScreenMark(void);
void AW_MsgBoxScreen(const aw_screen_sink_t *k);      /* aw_msgbox.c: a box with buttons over play or a window */
unsigned long AW_MsgBoxScreenMark(void);
void AW_MsgBoxPointer(int *x,int *y);                 /* its pointer (the middle of the screen before the first move) */
/* aw_view.c (DBG-SCREEN-NO-DEATH-BOX-74): the death box (load the most recent save, the menu, retry the fight) over play,
 * under a message box, while it is drawn; its own pointer as the message box's */
int AW_DeathBoxShown(void);
void AW_DeathBoxScreen(const aw_screen_sink_t *k);
unsigned long AW_DeathBoxScreenMark(void);
void AW_DeathBoxPointer(int *x,int *y);
const char *AW_UINoticeText(const char **speaker);    /* aw_ui.c: the notice line while its box shows, NULL none */
unsigned long AW_UINoticeMark(void);
/* the windows after them: PX PY the world windows' pointer (aw_worldui.c AW_WorldUIPointer), which the list box and
 * the level-up box are given with every click; the reader and the container strip keep their own */
void AW_ListBoxScreen(const aw_screen_sink_t *k,int px,int py);   /* aw_listbox.c: the console-font list box */
unsigned long AW_ListBoxScreenMark(void);
void AW_LevelupScreen(const aw_screen_sink_t *k,int px,int py);   /* aw_levelup.c: the level-up box */
unsigned long AW_LevelupScreenMark(void);
void AW_ReaderScreen(const aw_screen_sink_t *k);      /* aw_reader.c: a book, a scroll or a note open */
unsigned long AW_ReaderScreenMark(void);
void AW_CStripScreen(const aw_screen_sink_t *k);      /* aw_cstrip.c: the container strip */
unsigned long AW_CStripScreenMark(void);

#endif
