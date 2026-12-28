/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_MACRO_RULES_H
#define AW_MACRO_RULES_H
/* The macro recorder's rules (GAME-RECORDER-61; docs/GAME_RECORDER.md "Macros: record, save, repeat"). No engine state:
 * aw_recorder.c runs them in the game, and the native fixture tests/aga_macro_test.c runs them on the host (it also
 * writes the library's sample, tests/macros/mechanics/tooling/recorded_sample.awdbg and its .awr, from its fixture).
 *
 * A MACRO is a recording kept as a script of the macro library (tests/macros/README.md): the recording (.awr, "AWR2")
 * and, beside it, the script (.awdbg) the step executor runs with dbg script run NAME. The recorder writes both when a
 * recording armed with dbg recorder macro NAME stops. The script's steps, in the order they were played:
 *   dbg recorder begin NAME            the recording's save loaded (or, in a "here" repeat, the player where he is)
 *   dbg recorder frames NAME A B       the recorded frames A to B-1 played as recorded (keys, move, view, length)
 *   a console command                  as it was typed, at the frame it was typed (the console's own frames and keys
 *                                      are never in the recording: the world stood while it was open)
 *   dbg recorder end NAME              the last checkpoints compared: one RECORDER RESULT line
 * each followed by its "waitfor line Recorder: NAME ..." step. Every checkpoint is compared field by field as it
 * comes (AW_MacroCompare); the first difference beyond its tolerance ends the run (and a repeat) and names the field,
 * the pass and the checkpoint. */
#include <stdint.h>

/* the frame stream's records (aw_recorder.c keeps them in one buffer while recording) */
#define AW_MACRO_F_MOVE 1      /* a frame: i16 forward, side, up, then i16 pitch, yaw, roll (65536 to the turn) */
#define AW_MACRO_F_KEYS 2      /* a frame: u8 count, then per event u8 key, u8 down */
#define AW_MACRO_F_LINE 4      /* a frame: u16 length and the command lines that came in it (a plain recording) */
#define AW_MACRO_F_STEP 8      /* NO frame: a console command kept as a macro's step: u16 length and its text */
/* a frame (GAME-RECORDER-61, the mouse in windows): u8 count (1..AW_MACRO_MICE), then per move u8 the number of the
 * frame's key events that came before it, i16 dx, i16 dy (the mouse's own deltas, in_amiga.c IN_AWMouseEvent); after
 * the keys, before the command lines. A frame without a move has no such part: a recording without one is the stream
 * it was before */
#define AW_MACRO_F_MOUSE 16
#define AW_MACRO_MICE 32       /* mouse moves one frame keeps */
#define AW_MACRO_FRAME_UNIT 10000.0   /* a frame's length in 1/10000 s */
#define AW_MACRO_EVENTS 32     /* key events one frame keeps */
#define AW_MACRO_LINE 1024     /* command text one record keeps */
#define AW_MACRO_STEP_TEXT 255 /* one step: the executor's limit (aw_exec_rules.h AW_EXEC_STEP_TEXT) */

/* the file: "AWR1" (a plain recording) or "AWR2" (a macro's), then */
#define AW_MACRO_HEAD_BYTES 64     /* the build (32 bytes at 4), u32 seed, save profile, save sequence, frames,
                                    * checkpoints, save bytes, stream bytes (at 36 .. 60) */
#define AW_MACRO_PLACE_BYTES 256   /* AWR2 only: the start place (AW_MacroPlacePut) */
#define AW_MACRO_CHECK1_BYTES 48   /* a plain recording's checkpoint */
#define AW_MACRO_CHECK2_BYTES 136  /* a macro's: the same 48 bytes, then the status a repeat compares */
#define AW_MACRO_CELL 24           /* the place's name a checkpoint keeps (aw_scene.c AW_SceneName) */
/* then the save, the frame stream and the checkpoints */

/* A MACRO'S RECORDING ON DISK IS TEXT: the line "AWR2 BYTES", then the bytes above in base64, 57 bytes (76 characters)
 * a line. The library keeps it beside its macro and ships it with the source, which holds text only (tools/release.py);
 * the test harness carries it into the game's awdbg/ folder line by line, as the macro itself. */
#define AW_MACRO_TEXT_BYTES 57     /* the bytes of one base64 line */
int AW_MacroTextHead(char *out,int size,unsigned long bytes);              /* "AWR2 BYTES\n": its length */
int AW_MacroTextLine(char *out,const unsigned char *in,int n);             /* N (1..57) bytes: a line and its '\n' (OUT
                                                                            * holds 78): its length */
/* The text of a recording (SIZE bytes at TEXT) decoded in place: the bytes; -1 not a macro's recording (no "AWR2 "
 * line), -2 damaged (a character outside base64, a line too long, fewer or more bytes than its first line says). */
long AW_MacroTextRead(unsigned char *text,unsigned long size);

#define AW_MACRO_NAME 58           /* a macro's name, [TYPE/]NAME: 1..57 characters (the library's NAME_MAX) */
#define AW_MACRO_FEATURE 49
#define AW_MACRO_WHAT 201
#define AW_MACRO_SECONDS_MAX 2400  /* a macro holds at most 40 minutes of game time (one script part's timeout) */
#define AW_MACRO_STEPS_MAX 150     /* ... and at most 150 console commands */
#define AW_MACRO_TEXT_MAX 65536    /* the script file's limit (aw_script.c SCRIPT_FILE_MAX) */
/* A LONG RECORDING GOES ON IN PARTS (RECORDER-150-COMMAND-PARTS-77; docs/GAME_RECORDER.md "A long recording in
 * parts"). A part is full at its 150th console command, at 40 minutes of game time, when its script could pass the
 * 64 KiB a script file holds, or when its recording's text nears the 1 MB the macro library takes for one (a source
 * text file's limit); the recorder then saves it, at the next frame in play, and goes on in the next part from
 * a fresh save of the game as it is: NAME, NAME-002, NAME-003 ... NAME-999, each a macro of its own (its save, its
 * frames, its checkpoints). The commands that come before that frame (the rest of a command file, a console still
 * open) stay in the full part. A part's script ends with "dbg recorder next NAME NEXT" after its end step: the script
 * that runs it goes on with NEXT's script (aw_script.h AW_ScriptGoOn), so one run replays the parts in order. */
#define AW_MACRO_PARTS_MAX 999
/* a script's bytes besides its commands and the stretches before them, at most: the header, the notes, the begin,
 * end and next steps and the last stretch (AW_MacroWrite; tests/aga_macro_test.c writes the longest of each) */
#define AW_MACRO_SCRIPT_FIXED 2560
/* the commands and stretches of a part past this many bytes (AW_MacroStepCost summed): the part is full; one that
 * would pass AW_MACRO_TEXT_MAX - AW_MACRO_SCRIPT_FIXED is not kept (it is counted with the lines that did not fit) */
#define AW_MACRO_SCRIPT_FULL (AW_MACRO_TEXT_MAX-8192)
/* a recording's text (its "AWR2 BYTES" line and the base64 lines, as the recorder writes NAME.awr) at most this long
 * in the macro library (tools/release.py TEXT_LIMIT, tools/macro_library.py RECORDING_MAX); a part is full 128 KiB
 * before it, which leaves room for the frames until it ends at the next frame in play (a window open over the game) */
#define AW_MACRO_AWR_TEXT_MAX 1048576UL
#define AW_MACRO_AWR_TEXT_FULL (AW_MACRO_AWR_TEXT_MAX-131072UL)
#define AW_MACRO_HERE_REACH 32.0f  /* a "here" pass starts where the player stands within this many map units of the
                                    * recording's start on its map; farther, it goes there first */
/* THE TOLERANCES (ours, not the original's: docs/GAME_RECORDER.md "Macros: record, save, repeat"). A run from the
 * recording's save retraces it: the position within 0.5 units, the bars within 0.01 (a plain playback's lines), and
 * the place, the attributes, the skills, the carried items, the bounty and the world change list equal. A "here" run
 * starts from the player as he is: each field's CHANGE since the pass's start is compared with the recording's change
 * since its start (the move within 8 units, the bars within 5 points; the carried items and the bounty equal), the
 * place equal, and an attribute or a skill may rise (a gain kept) but never fall below the pass's start. */
#define AW_MACRO_POSITION_SAVE 0.5
#define AW_MACRO_BAR_SAVE 0.01
#define AW_MACRO_POSITION_HERE 8.0
#define AW_MACRO_BAR_HERE 5.0

typedef struct {
    int step;                          /* 1: a step record (TEXT its console command); 0: a frame */
    int flags;unsigned dt;             /* a frame's flags and length (AW_MACRO_FRAME_UNIT) */
    short move[3],angle[3];
    int keys;unsigned char key[AW_MACRO_EVENTS][2];
    int mice;short mouse[AW_MACRO_MICE][3];   /* F_MOUSE: per move the key events before it, dx, dy */
    int line;char text[AW_MACRO_LINE+1];   /* a frame's command lines (F_LINE) or a step's text, and its length */
} aw_macro_record_t;
/* The record at P (LEFT bytes) into R: its bytes; 0 when the stream ends inside it or it is damaged. */
unsigned long AW_MacroRecordRead(const unsigned char *p,unsigned long left,aw_macro_record_t *r);
/* A step record of TEXT (1..AW_MACRO_STEP_TEXT characters, its line end left off) into OUT: its bytes; 0 when TEXT is
 * empty, too long, or OUT (SIZE bytes) has no room. */
int AW_MacroStepPut(unsigned char *out,int size,const char *text);
/* A frame record of R (flags, dt, move and view, keys; F_LINE with R's text) into OUT: its bytes; 0 no room. */
int AW_MacroFramePut(unsigned char *out,int size,const aw_macro_record_t *r);
int AW_MacroFrameBytes(const aw_macro_record_t *r);   /* the bytes AW_MacroFramePut writes for R */

/* THE START PLACE, as the debug HUD (dbg hud on) shows it, and the travel a "here" repeat makes to it */
typedef struct {
    char map[16];                      /* the map the player stood in (sv.name) */
    float local[3];                    /* his origin in that map's own units (the HUD's LOCAL XYZ) */
    float yaw,pitch;                   /* the view: yaw 0..<360, pitch -80..80 (as dbg mark keeps them: the travel's) */
    int has_ground;float ground[3];    /* outdoors: the original coordinates of the feet (the travel's dbg tp X Y Z) */
    int has_global;float global[3];    /* outdoors: the original coordinates of the origin (the HUD's GLOBAL XYZ) */
    int kind;                          /* 1 exterior, 2 interior, 0 not known (aw_hud.c AW_HudPlayerCell) */
    int game;                          /* 0 not known, 1 the base game, 2 Tribunal, 3 Bloodmoon */
    int facing,tilt;                   /* the HUD's compass heading (0..359) and its P */
    char cell[96];                     /* an interior's cell, an exterior's "X,Y" */
    char region[64];                   /* an exterior's region ("" none or not known) */
} aw_macro_place_t;
void AW_MacroPlacePut(unsigned char *out,const aw_macro_place_t *p);      /* AW_MACRO_PLACE_BYTES */
int AW_MacroPlaceGet(const unsigned char *in,aw_macro_place_t *p);         /* 0: damaged (a text without its end) */
/* The library's place row ("map ... local ... facing ... tilt ...", tests/macros/README.md) into OUT. 0 none known. */
int AW_MacroPlaceRow(char *out,int size,const aw_macro_place_t *p);

/* A CHECKPOINT: a plain recording keeps its first fields, a macro's all of them */
typedef struct {
    unsigned long frame;
    int phase;                         /* 0 taken before the console commands at its frame, 1 after them */
    float origin[3],health,magicka,fatigue;
    unsigned long changes;             /* the world change list in one number (aw_recorder.c changes_hash) */
    long bounty,items;                 /* the bounty; the count of every item carried */
    short attributes[8],skills[27];    /* as the stats window shows them */
    char cell[AW_MACRO_CELL];
} aw_macro_status_t;
void AW_MacroCheckPut(unsigned char *out,const aw_macro_status_t *s,int macro);   /* CHECK2 (macro) or CHECK1 bytes */
void AW_MacroCheckGet(const unsigned char *in,aw_macro_status_t *s,int macro);
void AW_MacroHeadPut(unsigned char *out,int macro,const char *version,uint32_t seed,uint32_t profile,
                     uint32_t sequence,uint32_t frames,uint32_t checks,uint32_t save,uint32_t stream);

/* THE COMPARE: NOW against the recording's REC at the same checkpoint; in a "here" run (HERE 1) their changes since
 * NOW_START and REC_START (the pass's start, the recording's checkpoint 0). 1 within every tolerance; 0 with the first
 * field that differs in D: position, place, health, magicka, fatigue, the attributes, the skills, the carried items,
 * the bounty, the world change list (a run from the save only). */
enum {AW_MACRO_FIELD_NONE,AW_MACRO_FIELD_POSITION,AW_MACRO_FIELD_CELL,AW_MACRO_FIELD_HEALTH,AW_MACRO_FIELD_MAGICKA,
      AW_MACRO_FIELD_FATIGUE,AW_MACRO_FIELD_ATTRIBUTE,AW_MACRO_FIELD_SKILL,AW_MACRO_FIELD_ITEMS,AW_MACRO_FIELD_BOUNTY,
      AW_MACRO_FIELD_CHANGES};
typedef struct {
    int field,index;                   /* AW_MACRO_FIELD_*; an attribute's or a skill's number (0-based) */
    char text[200];                    /* "fatigue 87.50, recorded 92.00 (tolerance 0.01)" */
} aw_macro_diff_t;
/* the names an attribute (KIND 0) or a skill (KIND 1) is shown by; NULL (the host tests): "attribute 3", "skill 18" */
extern const char *(*aw_macro_stat_name)(int kind,int index);
int AW_MacroCompare(const aw_macro_status_t *now,const aw_macro_status_t *rec,const aw_macro_status_t *now_start,
                    const aw_macro_status_t *rec_start,int here,aw_macro_diff_t *d);

/* THE LINES */
const char *AW_MacroClock(char *out,int size,double seconds);   /* "1:31" */
/* "RECORDER RESULT [pass P/N ]match K/K checkpoints, F frames, macro NAME" (PASSES 0: not a repeat) */
void AW_MacroResultMatch(char *out,int size,const char *name,int pass,int passes,int matched,int checks,
                         unsigned long frames);
/* "RECORDER RESULT [pass P/N ]differs at checkpoint K/C (M:SS, frame F, in CELL): TEXT; macro NAME" */
void AW_MacroResultDiff(char *out,int size,const char *name,int pass,int passes,int check,int checks,double seconds,
                        unsigned long frame,const char *cell,const aw_macro_diff_t *d);
/* the repeat's last line: how it ended (AW_MACRO_REPEAT_*), the pass it ended at, of how many, the passes that matched */
enum {AW_MACRO_REPEAT_DONE,AW_MACRO_REPEAT_TARGET,AW_MACRO_REPEAT_NO_TARGET,AW_MACRO_REPEAT_DIFFERS,
      AW_MACRO_REPEAT_STOPPED,AW_MACRO_REPEAT_ENDED,AW_MACRO_REPEAT_UNREADABLE};
void AW_MacroResultRepeat(char *out,int size,const char *name,int how,int pass,int passes,int matched,
                          const char *detail);

/* WHERE A "HERE" PASS STARTS: 1 here (the same map, within REACH units of the start); 0 at the start place, gone to
 * first. DISTANCE: how far (-1: another map). */
int AW_MacroHereStart(const char *map_now,const float *now,const char *map_start,const float *start,float reach,
                      float *distance);

/* A MACRO'S NAME, [TYPE/]NAME as the library's (a lower-case first folder, then folders and a name of A-Z a-z 0-9 _ -,
 * at most 57 characters); OUT gets it with "routes/" before a name given without a folder. 1 when it is one. */
int AW_MacroName(const char *name,char *out,int size);

/* THE MACRO FILE the recorder writes at the stop, for the recording's frame STREAM (BYTES) */
typedef struct {
    const char *name;                  /* the macro's name, as its steps name it */
    const char *recording;             /* the recording's file name beside it ("census-door.awr") */
    const char *what;                  /* "" = written from the place and the counts */
    const char *feature;               /* "" = no feature row (the library's import asks for one) */
    const char *version;               /* the build */
    const char *note;                  /* the game's day and time at the start ("" none) */
    const aw_macro_place_t *place;     /* NULL: not known */
    int part;                          /* a long recording's part (1..AW_MACRO_PARTS_MAX); 0: a recording in one part */
    const char *first;                 /* that recording's first part (its name) */
    const char *next;                  /* the part after this one; NULL or "": the last */
} aw_macro_info_t;
/* The file into OUT (SIZE bytes, 0-terminated): its length; -1 the stream is damaged, -2 it does not fit (WHY says
 * which). LEFT: the console commands left out (each with its comment line in the file: a line the step language reads
 * as its own word, or with a character it reserves). A part (PART 1 or more) says so in a note, and a part with a
 * NEXT ends with the step "dbg recorder next NAME NEXT". */
int AW_MacroWrite(const aw_macro_info_t *in,const unsigned char *stream,unsigned long bytes,char *out,int size,
                  int *left,char *why,int wsize);

/* THE PARTS: part PART (1..AW_MACRO_PARTS_MAX) of the recording BASE into OUT: BASE itself, then BASE-002, BASE-003;
 * 1 set, 0 when it would be longer than a macro's name (57 characters) */
int AW_MacroPartName(const char *base,int part,char *out,int size);
/* the most script bytes the console command TEXT (a step record's, AW_MacroStepPut) adds to a macro named with
 * NAME_LEN characters: its lines, or their "# left out" notes, and a stretch's two steps before it */
long AW_MacroStepCost(const char *text,int name_len);
/* the length of a recording of BYTES bytes as text: its head line and its base64 lines (AW_MacroTextHead,
 * AW_MacroTextLine) */
unsigned long AW_MacroTextSize(unsigned long bytes);
/* why a part is full: its COMMANDS kept, COST (their AW_MacroStepCost summed), SECONDS of game time and the BYTES of
 * its recording (the head, the place, the save, the frames and the checkpoints); "" not yet */
const char *AW_MacroPartFull(int commands,long cost,double seconds,unsigned long bytes);
/* A PART'S ROOM: a part's recording carries its own starting save (up to aw_save.h AW_SAVE_MAX_BYTES, 4 MiB), so a
 * save can leave a part no room at all; such a part would be full at its frame 0, saved empty, and the next one would
 * load the same save and be full again. 1 when a part that starts from a save of SAVE_BYTES has room under
 * AW_MacroPartFull's text line for its head, its place, the save, its first and last checkpoints of CHECK_BYTES and
 * AW_MACRO_PART_ROOM bytes of frames (about four minutes of play at 120 bytes a second); 0 with the reason and its
 * numbers in WHY, and the recorder begins no such part (no save loaded, no empty part written). */
#define AW_MACRO_PART_ROOM 32768UL
int AW_MacroPartRoom(unsigned long save_bytes,int check_bytes,char *why,int size);
/* A PART THAT NEVER COMES INTO PLAY: from a part's end until its next part's frame 0 (the next part's save loading)
 * the recorder takes the keys and a remote command file waits, unread; the next part waits at most this many seconds
 * of frames (each frame's length as the host caps it, host.c Host_FilterTime: at most 0.1 s, so a load that holds one
 * frame counts once) for play, then it is given up: the part before it is the recording's last, the keys and the
 * waiting command file are the game's again */
#define AW_MACRO_ROLL_WAIT 30.0

/* THE RECORDER'S KEYS (RECORDER-CTRL-R-TOGGLES-SNEAK-77; docs/GAME_RECORDER.md "The keys"). Two keys of their own,
 * each a setting (aw_recorder_key, F7 by default: start and stop; aw_recorder_mark_key, F3: a benchmark segment's
 * mark while a recording runs), with no modifier: Ctrl stays the game's (sneak) and no chord with Alt or Ctrl types or
 * swallows a character in a text field. What the recorder does with the live key event KEY (DOWN 1 pressed, 0
 * released): RECORD_KEY and MARK_KEY the two keys; STATE what runs (AW_MACRO_KEYS_*); TAKEN the keys whose press it
 * took (bit 1 the record key, bit 2 the mark key): a repeat of a held key and its release are taken too, never acted
 * on. In no state does it look at the key destination: a window, a text field or the console under it never gets the
 * record key. AW_MACRO_KEY_PASS: the game's key (a recording keeps it); TAKE: no one's; TOGGLE: start or stop; MARK:
 * a segment's mark. While a playback or a macro's run plays, every live key but the record key is taken. */
enum {AW_MACRO_KEY_PASS,AW_MACRO_KEY_TAKE,AW_MACRO_KEY_TOGGLE,AW_MACRO_KEY_MARK};
enum {AW_MACRO_KEYS_ARMED,AW_MACRO_KEYS_RECORDING,AW_MACRO_KEYS_PLAYING};
int AW_MacroKeyAction(int key,int down,int record_key,int mark_key,int state,int *taken);
/* a key the recorder can take as one of its two (KEY a keys.h number): not one that types a character (32..126),
 * Enter, Tab, Escape, Backspace, Shift, Ctrl or Alt (keys.h K_ENTER 13, K_TAB 9, K_ESCAPE 27, K_BACKSPACE 127, K_ALT
 * 132, K_CTRL 133, K_SHIFT 134), and not F10 (K_F10 144): the console's key on an Amiga keyboard whose grave key
 * lies elsewhere (keys.c Key_Event), which the recorder, asked first, would take before the console while armed */
#define AW_MACRO_KEY_CONSOLE 144
int AW_MacroKeyUsable(int key);
/* THE TWO KEYS FROM THEIR SETTINGS: RECORD_WANTED and MARK_WANTED the keys the two settings name (-1 none, as
 * keys.c Key_StringToKeynum gives it) into RECORD and MARK. A key the recorder cannot take gives way to its default
 * (F7, F3); one key is never both: the record key keeps it and the mark key takes its default, or F7 when the record
 * key is F3. The bits of what gave way (0: both keys as set) */
#define AW_MACRO_RECORD_KEY_DEFAULT 141   /* keys.h K_F7 */
#define AW_MACRO_MARK_KEY_DEFAULT 137     /* keys.h K_F3 */
#define AW_MACRO_KEYS_RECORD_REFUSED 1
#define AW_MACRO_KEYS_MARK_REFUSED 2
#define AW_MACRO_KEYS_SAME 4
int AW_MacroKeysPick(int record_wanted,int mark_wanted,int *record,int *mark);
#endif
