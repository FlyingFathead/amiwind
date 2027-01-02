/* SPDX-License-Identifier: GPL-2.0-or-later
 * The gameplay recorder (GAME-RECORDER-61; docs/GAME_RECORDER.md).
 *
 * SLICE 1, A RECORDING AND ITS PLAYBACK. dbg recorder arms it; the recorder's key (F7 by default, the setting
 * aw_recorder_key: THE KEYS below) or dbg recorder start takes a save of the game
 * as it is (the character, the inventory, the world change list: aw_save.c AW_SaveEncodeNow), loads that save at once,
 * and records from the first frame in play after the load, so a recording and its replay both start from the same
 * fresh load. Each frame keeps its length, the move and view the client sent, the key events (every key: movement, E,
 * menus, console typing) and the remote command lines (headless test sessions), keyed to the frame number, never to
 * the clock; the random generator is seeded at frame 0 and its seed kept. Checkpoints every 5 s of game time hold the
 * player's position, health, place and a hash of the world change list. Everything stays in RAM and is written once,
 * when the recording stops, to recordings/NNN.awr in the game folder (no disk write during play). dbg recorder play
 * FILE loads the recording's save and replays the frames: the recorded keys go through Key_Event as typed, the
 * recorded move, view and frame length replace the live ones, the live keys are taken (the recorder's key stops), and
 * every checkpoint is compared.
 *
 * THE KEYS (RECORDER-CTRL-R-TOGGLES-SNEAK-77; aw_macro_rules.h AW_MacroKeyAction): two keys of their own, each a
 * setting saved with the game's settings, a key name as bind takes it: aw_recorder_key (F7) starts and stops a
 * recording, a playback and a macro's run, in every key destination; aw_recorder_mark_key (F3) marks a benchmark
 * segment while a recording runs. No modifier is part of either: the recorder never looks at Ctrl (sneak stays the
 * game's, as a plain tap or a hold) or Alt (a chord with Alt types a character on an Amiga keymap). Until
 * v0.0.77-dev4 they were Ctrl+R and Ctrl+B, and the Ctrl press reached the game as the sneak toggle. The recorder is
 * asked for every key before the console and the bindings (keys.c Key_Event), so F10, the console's key on an Amiga
 * keyboard, is never one of its two; one key is never both (AW_MacroKeysPick); and a key the player's bindings also
 * use (F9 is quickload, config/keymaps.cfg) is named once with what it loses: the binding does not run from it while
 * the recorder is armed (the record key) or while a recording runs (the mark key).
 *
 * SLICE 2, MACROS (docs/GAME_RECORDER.md "Macros: record, save, repeat"; the file formats, the macro's text and the
 * compare: aw_macro_rules.c, host-tested by tests/aga_macro_test.c). dbg recorder macro [TYPE/]NAME arms a recording
 * whose stop writes two files in the game's awdbg/ folder: TYPE/NAME.awr (the recording, "AWR2": the start place, and
 * checkpoints that also hold magicka, fatigue, the bounty, the carried items, the attributes and the skills; kept as
 * text, the line "AWR2 BYTES" and the bytes in base64, so the macro library ships it with the source) and
 * TYPE/NAME.awdbg (a script of the macro library: its header written by the game, never typed, and its steps), which
 * dbg script run TYPE/NAME runs with the one step executor. While a macro is recorded the console is never in the
 * recording: the frames it is open are left out (the world stands in them: aw_ui.c holds it while the recorder says
 * so, AW_RecorderHolds) and each console command is kept as a step at its frame (dbg recorder lines off: not kept).
 * The macro's steps the recorder answers:
 *   dbg recorder begin NAME       the recording read once (a repeat keeps it); its save loaded; in a repeat "here" the
 *                                 player as he is, taken to the start place first when he stands more than 32 units
 *                                 from it or on another map
 *   dbg recorder frames NAME A B  the recorded frames A to B-1 played as recorded; between the stretches the world is
 *                                 held as the console held it, and the console commands run as the macro's own steps
 *   dbg recorder end NAME         the last checkpoints compared: RECORDER RESULT
 * Every checkpoint is compared field by field as the run reaches it; the first difference beyond its tolerance ends
 * the run and its script (RECORDER RESULT names the field, the pass and the checkpoint). dbg recorder repeat NAME
 * [N | until CONDITION] [here] [max N] runs the macro's script again and again: N passes, or until a condition of the
 * executor (a skill or an attribute, a line, ...) is seen; one RECORDER RESULT line a pass and one at the end; the
 * recorder's key or dbg recorder stop ends it.
 *
 * A LONG RECORDING IN PARTS (RECORDER-150-COMMAND-PARTS-77; aw_macro_rules.h): a macro's part is full at its 150th
 * console command, at 40 minutes, near its script's 64 KiB or its frames' 2 MB; at the next frame in play the part is
 * saved as a macro of its own and the recording goes on in NAME-002 (then -003 ...) from a fresh save of the game as it
 * is, loaded at once as at any start: keys and remote command files wait until its frame 0. Each part's script ends
 * with dbg recorder next NAME NEXT, so a run of the first part goes on with the next ones, in order, as one script.
 * A part always moves the recording on: a save that leaves a part no room for its frames (aw_macro_rules.h
 * AW_MacroPartRoom: a save of about 630 KiB or more) begins no part, so the part before it is the last, or the macro is
 * not recorded, said once; a part full before its first frame is not saved; and a next part not in play within
 * AW_MACRO_ROLL_WAIT seconds of frames (a window or the console open over the game, a load that never ends) is given
 * up, the part before it made the last, and the keys and the waiting command file are the game's again.
 *
 * The version line at the top of the screen reads "AmiWind <version> (RECORDING)" or "(PLAYBACK)" (the maintainer's
 * decision, 6 November 2026), "(PLAYBACK, pass P/N)" while repeating; at the stop it names the file.
 *
 * File (little-endian): "AWR1" (a macro's: "AWR2"), the build (32 bytes), u32 seed, profile, sequence, frames,
 * checkpoints, save bytes, stream bytes, (AWR2: the start place, 256 bytes,) then the save, the frame stream and the
 * checkpoints. A frame: u8 flags, u16 length (1/10000 s); with F_MOVE i16 forward, side, up and i16 pitch, yaw, roll
 * (65536 to the turn); with F_KEYS u8 count and per event u8 key, u8 down; with F_LINE u16 length and the text. A
 * macro's console command: u8 8, u16 length and its text, no frame. A checkpoint (48 bytes; a macro's 136): u32 frame,
 * f32 x, y, z, health, u32 change-list hash, the place's name (24 bytes) (aw_macro_rules.h).
 *
 * Budget (docs/GAME_RECORDER.md "Budget"): off, one test per hook and frame and about 2 KB of static data; recording,
 * 3 to 15 bytes a frame plus 2 per key event in a RAM buffer that grows from 32 KB up to 2 MB, a 48-byte checkpoint
 * (a macro's 136) every 5 s in one buffer of at most 172,800 bytes, and the starting save held from the start to the
 * stop.
 */
#include "quakedef.h"
#include "amiwind_version.h"
#include "aw_save.h"
#include "aw_ledger.h"
#include "aw_placemark.h"
#include "aw_world.h"
#include "aw_tryalloc.h"
#include "aw_combat.h"
#include "aw_mwvm.h"
#include "aw_inventory.h"
#include "aw_macro_rules.h"
#include "aw_exec.h"
#include "aw_script.h"
#include "aw_state.h"
#include "aw_statswin.h"
#include "aw_pcstanding.h"
#include "aw_dbgmark.h"
#include "aw_clock.h"
#include "aw_reset.h"
#include "aw_segment_rules.h"
#include <ctype.h>
#ifdef AMIGA
#include <proto/dos.h>
#else
#include <sys/stat.h>
#endif

enum {IDLE,REC_START,RECORDING,PLAY_START,PLAYING,RUN_WAIT,RUN_START,RUN_HOLD,RUN_PLAY};
#define FRAME_UNIT 10000.0        /* a frame's length in 1/10000 s */
#define CHECK_EVERY 5.0           /* seconds of game time between checkpoints */
#define STREAM_START 32768
#define STREAM_MAX 2097152        /* about three hours at 10 frames a second */
#define CHECKS_MAX 3600           /* five hours of a recording's checkpoints */
#define CHECK_BYTES 48            /* a recording's checkpoint (a macro's: AW_MACRO_CHECK2_BYTES) */
#define CELL_BYTES 24
#define EVENTS_MAX 32             /* key events kept in one frame */
#define LINE_MAX 1024             /* command line text kept in one frame */
#define HEAD_BYTES 64
#define F_MOVE 1
#define F_KEYS 2
#define F_LINE 4
#define F_MOUSE 16                /* the mouse's moves (the pointer in the windows) */
#define REPEAT_MAX 1000           /* the most passes of a repeat */
#define REPEAT_DEFAULT_MAX 100    /* a repeat until a condition: its passes when "max N" is not given */
#define TRAVEL_FRAMES 150         /* a "here" pass's travel to its start place: the frames in play it may take */
/* the checkpoints' one buffer at most, whatever their size: 172,800 bytes (a macro's 136-byte ones: 1,270, 105 min) */
#define CHECK_SPACE ((unsigned long)CHECKS_MAX*CHECK_BYTES)
/* the file's layout is aw_macro_rules.h's: the same numbers */
typedef char aw_recorder_layout_same[(CHECK_BYTES==AW_MACRO_CHECK1_BYTES && CELL_BYTES==AW_MACRO_CELL &&
                                      EVENTS_MAX==AW_MACRO_EVENTS && LINE_MAX==AW_MACRO_LINE &&
                                      HEAD_BYTES==AW_MACRO_HEAD_BYTES && F_MOVE==AW_MACRO_F_MOVE &&
                                      F_KEYS==AW_MACRO_F_KEYS && F_LINE==AW_MACRO_F_LINE && F_MOUSE==AW_MACRO_F_MOUSE)?1:-1];
/* held only while recording or playing back (dbg recorder), freed at the stop */
AW_RESIDENT_GROWS("recorder frames (GAME-RECORDER-61)",STREAM_MAX,1);
AW_RESIDENT_GROWS("recorder checkpoints (GAME-RECORDER-61)",CHECKS_MAX,CHECK_BYTES);

static int mode,armed,keys_taken,injecting,cur_open;   /* keys_taken: AW_MacroKeyAction's TAKEN */
/* THE KEYS: the two settings (saved), a key name as bind takes it; a name that is no key the recorder can take keeps
 * the default, said once a value (aw_macro_rules.h AW_MacroKeyUsable) */
static cvar_t record_key_setting={"aw_recorder_key","F7",true},mark_key_setting={"aw_recorder_mark_key","F3",true};
static unsigned keys_said;
static unsigned char *stream,*file;           /* the frames: written while recording; a playback's file */
static unsigned long used,capacity,cursor,stream_bytes;
static unsigned char *checks;                 /* the checkpoints as the file holds them (a playback's: in its file) */
static int checks_owned,check_size=CHECK_BYTES;
static int check_count,check_capacity,check_next,matched,diverged;
static unsigned char *save;                   /* the starting save while recording */
static int save_bytes;
static uint32_t seed,save_profile,save_sequence;
static unsigned long frames,frame_count,dropped_keys,dropped_lines,dropped_mice;
static double game_time,next_check,message_until,diverged_time;
/* the world's clock while recording or playing (AW_RecorderClock, GAME-RECORDER-WORLD-CLOCK-73): the game time of the
 * frames kept or played before this one; a playback's last frame's length, added when the next frame or a hold comes */
static double world_time,world_last;
static aw_macro_record_t cur;                 /* the frame recorded or played (its text: the command lines it brings) */
/* SLICE 2, THE SEGMENT MARKS (aw_segment_rules.h): the mark key (F3 by default, aw_recorder_mark_key) while a
 * recording runs begins and ends a benchmark segment;
 * a playback measures each one on the replaying machine (the host clock from one frame to the next), one RECORDER
 * SEGMENT line each at its end. seg_last: the host clock when the last played frame began; seg_rec: its recorded length */
static aw_seg_t seg;
static double seg_last;
static float seg_rec;
static int last_saved;   /* the number of the recording saved last since the boot (dbg recorder play last), 0 none */
extern int (*aw_recorder_mouse)(int dx,int dy);   /* in_amiga.c: the mouse's moves while recording or playing back */
static char message[160],name[48],diverged_cell[CELL_BYTES];   /* message: "Macro NAME differs at checkpoint N: ..." */

/* THE MACRO RECORDED (dbg recorder macro) */
static struct {
    int armed,lines_off,on,steps_here,commands,full;
    unsigned long left_out;                   /* console frames left out */
    char name[AW_MACRO_NAME],feature[AW_MACRO_FEATURE],what[AW_MACRO_WHAT],note[64];
    unsigned char down[32];                   /* the keys whose press was kept: their release is kept too */
    int carry;unsigned char carried[EVENTS_MAX][2];   /* a left-out frame's keys, kept with the next frame kept */
    aw_macro_place_t place;
    /* A LONG RECORDING IN PARTS: the part being recorded (1 the first, named BASE; NAME is the part's own name), its
     * script's bytes so far (AW_MacroStepCost), the part full and waiting for play said once, and ROLLING from a
     * part's end until the next part's frame 0 (its save loading: keys and remote command files wait), WAITED the
     * frames' seconds of that wait (AW_MACRO_ROLL_WAIT) */
    int part,said_full,rolling;long cost;double waited;
    char base[AW_MACRO_NAME];
} macro;
/* A MACRO'S RUN (begin ... end) AND ITS REPEAT */
static unsigned char *mfile;                  /* the macro's recording, read once at its first begin (a repeat's: all) */
static char mfile_name[AW_MACRO_NAME];
static struct {
    char name[AW_MACRO_NAME];
    int here,scripted,travel,wait;
    unsigned long play_from,play_to;
    aw_macro_place_t place;
    aw_macro_status_t start_now,start_rec;    /* a "here" run: the player and the recording at the pass's start */
    float angles[3];                          /* the view held between the stretches */
} run;
static struct {
    int on,passes,pass,matched,max,here,next,ended_ok,reached;
    char name[AW_MACRO_NAME],condition[200],seen[160];
    aw_exec_batch_t *until;                   /* the condition as an assert step (NULL: N passes) */
} rep;

/* S into D of N bytes, cut to fit and always ended; D given as its own source (say(message, ...)) is left as it is */
static void copy_text(char *d,const char *s,int n)
{
    int i;
    if(n<1 || s==d)return;
    for(i=0;s && i<n-1 && s[i];i++)d[i]=s[i];
    d[i]=0;
}

static void say(const char *text,double seconds)
{
    copy_text(message,text,sizeof(message));message_until=realtime+seconds;
}
/* THE KEYS: the two keys the settings name (aw_macro_rules.h AW_MacroKeysPick: one the recorder cannot take, F10
 * among them, and the record key named for the mark key too give way to a default); what gave way, and a key the
 * player's bindings also use, said once a pair of values */
int Key_StringToKeynum(char *str);   /* keys.c, as bind reads a key's name (declared in no header) */
typedef char aw_recorder_key_numbers[(K_F7==AW_MACRO_RECORD_KEY_DEFAULT && K_F3==AW_MACRO_MARK_KEY_DEFAULT &&
                                      K_F10==AW_MACRO_KEY_CONSOLE)?1:-1];
static void not_a_key(const cvar_t *v,int instead)
{
    Con_Printf("Recorder: %s \"%s\" is not a key the recorder can take (a function key is, but F10, the console's key; "
               "not a key that types, Enter, Tab, Escape, Backspace, Shift, Ctrl or Alt); %s is used.\n",v->name,v->string,
               Key_KeynumToString(instead));
}
/* KEY bound to a command of the player's too (F9: aw_quickload, config/keymaps.cfg): the recorder is asked first
 * (keys.c Key_Event), so WHEN it is the recorder's the binding does not run from it */
static void bound_key(int key,const char *setting,const char *when)
{
    const char *b=key>0 && key<256?keybindings[key]:NULL;
    if(b && *b)Con_Printf("Recorder: %s (%s) is also bound to \"%s\"; %s it is the recorder's, and \"%s\" does not run "
                          "from it.\n",Key_KeynumToString(key),setting,b,when,b);
}
static void keys_now(int *record,int *mark)
{
    int gave;unsigned h=5381;const char *p;
    gave=AW_MacroKeysPick(Key_StringToKeynum(record_key_setting.string),Key_StringToKeynum(mark_key_setting.string),
                          record,mark);
    for(p=record_key_setting.string;*p;p++)h=h*33+(unsigned char)*p;
    h=h*33+1;
    for(p=mark_key_setting.string;*p;p++)h=h*33+(unsigned char)*p;
    if(h==keys_said)return;
    keys_said=h;
    if(gave&AW_MACRO_KEYS_RECORD_REFUSED)not_a_key(&record_key_setting,*record);
    if(gave&AW_MACRO_KEYS_MARK_REFUSED)not_a_key(&mark_key_setting,*mark);
    if(gave&AW_MACRO_KEYS_SAME)
        Con_Printf("Recorder: %s \"%s\" names the record key (%s); one key is never both: %s marks the segments.\n",
                   mark_key_setting.name,mark_key_setting.string,record_key_setting.name,Key_KeynumToString(*mark));
    bound_key(*record,record_key_setting.name,"while the recorder is armed");
    bound_key(*mark,mark_key_setting.name,"while a recording runs");
}
static int record_key(void){int r,m;keys_now(&r,&m);return r;}
static int mark_key(void){int r,m;keys_now(&r,&m);return m;}
static const char *record_key_name(void){return Key_KeynumToString(record_key());}
/* GAME-RECORDER-WORLD-CLOCK-73: frame 0 of a recording, a playback or a macro's run from its save. The world's clock
 * (aw_ui.c AW_WorldClock, which times the actors' animation picks and forced groups) is the recorder's from here on:
 * the game time of the frames kept or played, never the wall clock. The animation picks start afresh, after the seed:
 * the frames between the start's load and frame 0 made pickers and rolled their first idle choices with rolls of no
 * seed, and a playback's load makes others (aw_animkit.c; declared here as sv_main.c does, not in a header a build
 * stage keys). */
void AW_AnimPickServerReset(void);
static void start_world_clock(void)
{
    world_time=world_last=0;
    AW_AnimPickServerReset();
}
/* the world's clock while the recorder records or plays: 1 and T, the game time of the frames kept or played before
 * this one (a hold between a macro's stretches: through the frame played last); 0 otherwise (aw_ui.c) */
int AW_RecorderClock(double *t)
{
    if(mode!=RECORDING && mode!=PLAYING && mode!=RUN_HOLD && mode!=RUN_PLAY)return 0;
    *t=world_time;
    return 1;
}
static int room(unsigned long n)
{
    unsigned char *grown;unsigned long want=capacity?capacity:STREAM_START;
    if(used+n<=capacity)return 1;
    while(want<used+n)want*=2;
    if(want>STREAM_MAX || !(grown=(unsigned char *)AW_TryRealloc(stream,want)))return 0;
    stream=grown;capacity=want;return 1;
}
static uint32_t get32(const unsigned char *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static uint32_t fnv(uint32_t h,uint32_t v)
{
    int i;for(i=0;i<4;i++){h^=(v>>(8*i))&255;h*=16777619U;}
    return h;
}
/* the world change list (aw_ledger.h) in one number: its rows and the size of every table */
static uint32_t changes_hash(void)
{
    uint32_t h=2166136261U;int i,facts=0;const aw_ledger_row_t *r;const aw_ledger_actor_t *a;
    /* the fact a game's first save adds (aw_placemark.h) is none of the world's */
    for(i=0;i<aw_ledger.fact_count;i++)facts+=strcmp(aw_ledger.fact[i].id,AW_PLACES_FACT)!=0;
    for(i=0;i<aw_ledger.count;i++){
        r=&aw_ledger.row[i];
        h=fnv(h,r->key);h=fnv(h,(uint32_t)r->fields|(uint32_t)r->lock<<8|(uint32_t)r->at<<16);h=fnv(h,(uint32_t)r->where);
    }
    for(i=0;i<aw_ledger.actor_count;i++){
        a=&aw_ledger.actor[i];
        h=fnv(h,a->key);h=fnv(h,(uint32_t)a->dead|(uint32_t)a->moved<<8|(uint32_t)a->fight<<16|(uint32_t)a->follow<<24);
    }
    h=fnv(h,(uint32_t)aw_ledger.stolen_count);h=fnv(h,(uint32_t)aw_ledger.content_count);h=fnv(h,(uint32_t)aw_ledger.rank_count);
    for(i=0;i<AW_LEDGER_TABLES;i++)h=fnv(h,(uint32_t)aw_ledger.value_count[i]);
    h=fnv(h,(uint32_t)facts);h=fnv(h,(uint32_t)aw_ledger.local_count);h=fnv(h,(uint32_t)aw_ledger.script_count);
    return h;
}
/* every item carried, counted (the inventory's rows) */
static long carried_items(void)
{
    long n=0;int i;
    for(i=0;i<aw_state.items.count;i++)if(AW_ITEM_ROW(&aw_state,i)->value>0)n+=AW_ITEM_ROW(&aw_state,i)->value;
    return n;
}
/* the player now; FULL: a macro's checkpoint (the bars, the attributes and the skills as the stats window shows them,
 * the bounty, the carried items) */
static void capture(aw_macro_status_t *c,int full)
{
    aw_stats_sheet_t sheet;   /* (1.2 KB on the stack only while it is read, as aw_security.c reads it; never resident) */
    edict_t *p=svs.clients[0].edict;int i;
    memset(c,0,sizeof(*c));c->frame=frames;
    VectorCopy(p->v.origin,c->origin);c->health=p->v.health;c->changes=changes_hash();
    copy_text(c->cell,AW_SceneName(),CELL_BYTES);
    if(!full)return;
    c->phase=macro.steps_here;
    if(AW_StatsSheet(&sheet)){
        c->magicka=sheet.current[1];c->fatigue=sheet.current[2];
        for(i=0;i<8;i++)c->attributes[i]=sheet.attributes[i];
        for(i=0;i<27;i++)c->skills[i]=sheet.skills[i];
    }
    c->bounty=AW_StandingCrime();c->items=carried_items();
}
static int add_check(void)
{
    aw_macro_status_t c;unsigned char *grown;int want,full=check_size==AW_MACRO_CHECK2_BYTES;
    if(check_count==check_capacity){
        want=check_capacity?check_capacity*2:64;
        if((unsigned long)want*check_size>CHECK_SPACE)want=(int)(CHECK_SPACE/check_size);
        if(want<=check_count || !(grown=(unsigned char *)AW_TryRealloc(checks,(unsigned long)want*check_size)))return 0;
        checks=grown;check_capacity=want;checks_owned=1;
    }
    capture(&c,full);
    AW_MacroCheckPut(checks+(unsigned long)check_count*check_size,&c,full);
    check_count++;return 1;
}
static void check_at(int i,aw_macro_status_t *c)
{
    AW_MacroCheckGet(checks+(unsigned long)i*check_size,c,check_size==AW_MACRO_CHECK2_BYTES);
}
static unsigned long check_frame(int i){return get32(checks+(unsigned long)i*check_size);}
static int check_phase(int i){return check_size==AW_MACRO_CHECK2_BYTES && checks[(unsigned long)i*check_size+134];}
/* in play after a load: the same moment for a recording and its replay */
static int ready(void)
{
    return sv.active && cls.state==ca_connected && cls.signon==SIGNONS && svs.clients && svs.clients[0].edict &&
        !AW_SaveLoadPending() && key_dest==key_game && !AW_LoadingScreen();
}
/* GAME-RECORDER-FIGHT-SEED-61: every random stream the game logic draws from follows the recording's seed. At frame 0
 * each stream is set from it (a fight that was on when the recording started, or that began again in the starting
 * save's load, re-seeded in the same way for the recording and its replay; a fight that begins later draws its seed
 * from the recording's own count of fights, never from how many fights this game instance has seen); and the C
 * library's generator (QuakeC random, monster moves, spells, persuasion, rests, harvest rolls) is set again at the
 * start of EVERY frame from the seed and the frame number, so a roll drawn on one frame and not on the other (a
 * wall-clock pacing, an effect) cannot shift the rolls of the frames after it. */
static uint32_t stream_seed(uint32_t salt)
{
    uint32_t h=seed^(salt*2654435761U);
    h^=h>>16;h*=0x7feb352dU;h^=h>>15;h*=0x846ca68bU;h^=h>>16;
    return h?h:1;
}
static void seed_streams(void)
{
    AW_CombatRecorderSeed(stream_seed(0xC0DE0001U));     /* the fight's dice (aw_combat.c) */
    AW_MwvmSeed(stream_seed(0xC0DE0002U));               /* MWScript Random (aw_mwvm.c) */
    AW_MwvmStartSeed(stream_seed(0xC0DE0002U));          /* ... and its start at a load inside the recording, not the
                                                          * boot's (REST-CUT-TOO-OFTEN-67: the boot seed differs) */
    aw_levelled_seed=stream_seed(0xC0DE0003U)|1U;        /* the levelled container rolls (aw_inventory.c) */
}
static void frame_seed(unsigned long n){srand((unsigned)stream_seed((uint32_t)n));}
static void release(void)
{
    if(mode==REC_START || mode==RECORDING)free(stream);   /* a playback's and a macro run's frames lie in their file */
    if(checks_owned)free(checks);
    free(file);free(save);
    stream=file=save=checks=NULL;checks_owned=0;check_size=CHECK_BYTES;
    used=capacity=cursor=stream_bytes=0;check_count=check_capacity=0;save_bytes=0;
    if(mode==RECORDING || mode==PLAYING || mode==RUN_HOLD || mode==RUN_PLAY){
        AW_CombatRecorderSeed(0);AW_MwvmStartSeed(0);}   /* the fights' own seeds and Random's boot start again */
    cur_open=0;macro.on=0;mode=IDLE;
    AW_SegClear(&seg);aw_recorder_mouse=NULL;
}
static void minutes(double t,long *m,long *s){long n=(long)t;*m=n/60;*s=n%60;}
static short move_code(float v){return v>32767?32767:v<-32768?-32768:(short)v;}
static short angle_code(float a)
{
    double v;a=anglemod(a);if(a>=180)a-=360;
    v=a*65536.0/360.0;v+=v<0?-0.5:0.5;
    return v>32767?32767:v<-32768?-32768:(short)v;
}
static float angle_value(short v,int yaw)
{
    float a=(float)(v*360.0/65536.0);
    return yaw && a<0?a+360:a;
}
/* a frame begins: nothing in it yet (the 1 KB text is not cleared: its length says what it holds) */
static void cur_clear(unsigned dt)
{
    cur.step=0;cur.flags=0;cur.dt=dt;cur.keys=0;cur.mice=0;cur.line=0;cur.text[0]=0;
    memset(cur.move,0,sizeof(cur.move));memset(cur.angle,0,sizeof(cur.angle));
}
static int commit(void)
{
    int n=AW_MacroFrameBytes(&cur);
    if(!room((unsigned long)n))return 0;
    AW_MacroFramePut(stream+used,(int)(capacity-used),&cur);used+=n;
    frames++;cur_open=0;macro.steps_here=0;return 1;
}
static int make_folder(const char *folder)
{
#ifdef AMIGA
    BPTR lock=CreateDir((char *)folder);
    if(lock)UnLock(lock);
    return 1;
#else
    mkdir(folder,0777);return 1;
#endif
}
/* the recording into recordings/NNN.awr (the first free number): one write at the stop */
static int write_file(char *shown,int capacity_shown)
{
    char folder[MAX_OSPATH+16],path[MAX_OSPATH+32];unsigned char head[HEAD_BYTES],marks[AW_SEG_BLOCK_BYTES(AW_SEG_MAX)];
    FILE *f;int n,ok,mark_bytes;
    mark_bytes=AW_SegBlockPut(marks,sizeof(marks),&seg);   /* the segments after the checkpoints (none: no block) */
    if(mark_bytes<0)mark_bytes=0;
    snprintf(folder,sizeof(folder),"%s/recordings",com_gamedir);make_folder(folder);
    for(n=1;n<1000;n++){
        snprintf(path,sizeof(path),"%s/%03d.awr",folder,n);
        if(!(f=fopen(path,"rb")))break;
        fclose(f);
    }
    if(n==1000)return 0;
    AW_MacroHeadPut(head,0,AMIWIND_VERSION,seed,save_profile,save_sequence,(uint32_t)frames,(uint32_t)check_count,
                    (uint32_t)save_bytes,(uint32_t)used);
    if(!(f=fopen(path,"wb")))return 0;
    ok=fwrite(head,1,HEAD_BYTES,f)==HEAD_BYTES && fwrite(save,1,save_bytes,f)==(size_t)save_bytes &&
       (!used || fwrite(stream,1,used,f)==used) &&
       (!check_count || fwrite(checks,1,(size_t)check_count*CHECK_BYTES,f)==(size_t)check_count*CHECK_BYTES) &&
       (!mark_bytes || fwrite(marks,1,(size_t)mark_bytes,f)==(size_t)mark_bytes);
    if(fclose(f))ok=0;
    snprintf(shown,capacity_shown,"recordings/%03d.awr",n);
    if(ok)last_saved=n;
    return ok;
}

/* ---- A MACRO RECORDED ---- */
int AW_SaveMapGame(const char *map);   /* aw_save_codec.c: 1 base game, 2 Tribunal, 3 Bloodmoon, 0 not a map */
/* the macro's start place, as the debug HUD shows it (aw_hud.c: LOCAL XYZ, GLOBAL XYZ, the compass heading and P, the
 * cell and region) and as dbg mark keeps it for the travel (aw_dbgmark.c AW_DbgMarkPlace) */
static void macro_begins(void)
{
    aw_dbgmark_t m;long x,y;const char *region;char id[96];int kind,year,month,day,hour,minute;
    edict_t *p=svs.clients[0].edict;aw_macro_place_t *pl=&macro.place;
    memset(pl,0,sizeof(*pl));memset(macro.down,0,sizeof(macro.down));
    macro.carry=0;macro.commands=0;macro.steps_here=0;macro.left_out=0;macro.full=0;macro.cost=0;macro.said_full=0;
    copy_text(pl->map,sv.name,sizeof(pl->map));
    VectorCopy(p->v.origin,pl->local);
    pl->yaw=anglemod(cl.viewangles[YAW]);pl->pitch=cl.viewangles[PITCH];
    if(AW_DbgMarkPlace(p,&m)){pl->yaw=m.yaw;pl->pitch=m.pitch;pl->has_ground=m.global;VectorCopy(m.ground,pl->ground);}
    pl->has_global=AW_WorldToSource(sv.name,p->v.origin,pl->global);   /* the HUD's GLOBAL XYZ (its first route) */
    kind=AW_HudPlayerCell(&x,&y,id,sizeof(id),&region);
    if(kind==1){
        pl->kind=1;snprintf(pl->cell,sizeof(pl->cell),"%ld,%ld",x,y);
        if(region)copy_text(pl->region,region,sizeof(pl->region));
    }else if(kind==2){pl->kind=2;copy_text(pl->cell,id,sizeof(pl->cell));}
    pl->facing=(int)anglemod(90-cl.viewangles[YAW]+360);pl->tilt=(int)cl.viewangles[PITCH];   /* aw_hud.c compass_heading */
    pl->game=AW_SaveMapGame(sv.name);   /* (aw_save_codec.c, beside the map tables: no second copy of them here) */
    macro.note[0]=0;
    if(AW_ClockReady()){
        AW_ClockDate(&year,&month,&day,&hour,&minute);
        snprintf(macro.note,sizeof(macro.note),"game day %d.%d.%d %02d:%02d",day,month,year,hour,minute);
    }
}
/* a console command (or the lines of a remote command file) kept as the macro's step, at the frame it came in. A full
 * part (A LONG RECORDING IN PARTS) still keeps the commands that come until it ends at the next frame in play: they ran
 * in it; only one its script could not hold, or its memory, is left out (counted with the lines that did not fit) */
static void keep_step(const char *text)
{
    const char *p=text,*e;int n,k;long cost;unsigned char rec[3+AW_MACRO_STEP_TEXT];char one[AW_MACRO_STEP_TEXT+1];
    if(macro.lines_off)return;
    while(*p){
        e=strchr(p,'\n');n=e?(int)(e-p):(int)strlen(p);
        if(n>AW_MACRO_STEP_TEXT){dropped_lines++;p+=n+(e?1:0);continue;}
        memcpy(one,p,n);one[n]=0;p+=n+(e?1:0);
        if(!one[strspn(one," \t\r")] || strstr(one,"recorder"))continue;   /* blank; the recorder's own commands */
        cost=AW_MacroStepCost(one,(int)strlen(macro.name));
        if(macro.cost+cost>AW_MACRO_TEXT_MAX-AW_MACRO_SCRIPT_FIXED){macro.full=1;dropped_lines++;continue;}
        if(!(k=AW_MacroStepPut(rec,sizeof(rec),one)) || !room((unsigned long)k)){macro.full=1;dropped_lines++;continue;}
        memcpy(stream+used,rec,k);used+=k;macro.commands++;macro.steps_here=1;macro.cost+=cost;
    }
}
/* the frame the console held: not in the macro's recording (its keys go with the next frame that is) */
static void leave_out(void)
{
    int i;
    game_time-=cur.dt/FRAME_UNIT;macro.left_out++;
    for(i=0;i<cur.keys;i++){
        if(macro.carry<EVENTS_MAX){macro.carried[macro.carry][0]=cur.key[i][0];macro.carried[macro.carry][1]=cur.key[i][1];
                                   macro.carry++;}
        else dropped_keys++;
    }
    cur_open=0;
}
static void carry_in(void)
{
    int i;
    for(i=0;i<macro.carry && cur.keys<EVENTS_MAX;i++){
        cur.key[cur.keys][0]=macro.carried[i][0];cur.key[cur.keys][1]=macro.carried[i][1];cur.keys++;}
    if(i<macro.carry)dropped_keys+=macro.carry-i;
    if(cur.keys)cur.flags|=F_KEYS;
    macro.carry=0;
}
/* the folders of the macro's name in the game's awdbg/ */
static void macro_folders(void)
{
    char folder[MAX_OSPATH+80];int i,n;
    n=snprintf(folder,sizeof(folder),"%s/awdbg",com_gamedir);make_folder(folder);
    for(i=0;macro.name[i];i++)
        if(macro.name[i]=='/'){snprintf(folder+n,sizeof(folder)-n,"/%.*s",i,macro.name);make_folder(folder);}
}
/* the bytes of a recording written as base64 lines of 57 bytes, the parts one after another */
static unsigned char text_line[AW_MACRO_TEXT_BYTES];static int text_pending;
static void text_put(FILE *f,const unsigned char *p,unsigned long n,int *ok)
{
    char line[80];int k,len;
    while(n && *ok){
        k=AW_MACRO_TEXT_BYTES-text_pending;if((unsigned long)k>n)k=(int)n;
        memcpy(text_line+text_pending,p,k);text_pending+=k;p+=k;n-=k;
        if(text_pending==AW_MACRO_TEXT_BYTES){
            len=AW_MacroTextLine(line,text_line,text_pending);text_pending=0;
            if(fwrite(line,1,(size_t)len,f)!=(size_t)len)*ok=0;
        }
    }
}
/* the macro's two files at the stop: awdbg/NAME.awr and awdbg/NAME.awdbg (earlier ones of that name replaced); NEXT:
 * the part the recording goes on in (NULL: none). 1 written */
static int macro_write(const char *why,const char *next)
{
    char base[AW_MACRO_NAME+8],path[MAX_OSPATH+80],problem[120],clock[16];unsigned char head[HEAD_BYTES],
         place[AW_MACRO_PLACE_BYTES];char *out;FILE *f;int n,left=0,ok;const char *slash=strrchr(macro.name,'/');
    aw_macro_info_t in;
    snprintf(base,sizeof(base),"%s.awr",slash?slash+1:macro.name);
    if(!(out=(char *)AW_TryMalloc(AW_MACRO_TEXT_MAX))){
        Con_Printf("Recorder: not enough memory to write macro %s; nothing saved.\n",macro.name);say("Macro NOT saved",8);return 0;}
    in.name=macro.name;in.recording=base;in.what=macro.what;in.feature=macro.feature;in.version=AMIWIND_VERSION;
    in.note=macro.note;in.place=macro.place.map[0]?&macro.place:NULL;
    /* a long recording's part: its number, the first part, the next one (a recording in one part: none) */
    in.part=next || macro.part>1?macro.part:0;in.first=macro.base;in.next=next;
    n=AW_MacroWrite(&in,stream,used,out,AW_MACRO_TEXT_MAX,&left,problem,sizeof(problem));
    if(n<0){free(out);Con_Printf("Recorder: macro %s NOT saved: %s.\n",macro.name,problem);say("Macro NOT saved",8);return 0;}
    macro_folders();
    AW_MacroHeadPut(head,1,AMIWIND_VERSION,seed,save_profile,save_sequence,(uint32_t)frames,(uint32_t)check_count,
                    (uint32_t)save_bytes,(uint32_t)used);
    AW_MacroPlacePut(place,&macro.place);
    snprintf(path,sizeof(path),"%s/awdbg/%s.awr",com_gamedir,macro.name);
    ok=(f=fopen(path,"wb"))!=NULL;
    if(ok){   /* the recording as text: its line "AWR2 BYTES", then the bytes in base64 (aw_macro_rules.h) */
        char line[80];int k;
        k=AW_MacroTextHead(line,sizeof(line),(unsigned long)HEAD_BYTES+AW_MACRO_PLACE_BYTES+save_bytes+used+
                                             (unsigned long)check_count*check_size);
        ok=fwrite(line,1,(size_t)k,f)==(size_t)k;
        text_pending=0;
        text_put(f,head,HEAD_BYTES,&ok);text_put(f,place,AW_MACRO_PLACE_BYTES,&ok);text_put(f,save,save_bytes,&ok);
        text_put(f,stream,used,&ok);text_put(f,checks,(unsigned long)check_count*check_size,&ok);
        if(text_pending && ok){k=AW_MacroTextLine(line,text_line,text_pending);ok=fwrite(line,1,(size_t)k,f)==(size_t)k;}
        if(fclose(f))ok=0;
    }
    if(ok){
        snprintf(path,sizeof(path),"%s/awdbg/%s.awdbg",com_gamedir,macro.name);
        ok=(f=fopen(path,"wb"))!=NULL;
        if(ok){ok=fwrite(out,1,(size_t)n,f)==(size_t)n;if(fclose(f))ok=0;}
    }
    free(out);
    if(!ok){Con_Printf("Recorder: macro %s could not be written (the game's awdbg/ folder full or not writable).\n",macro.name);
            say("Macro NOT saved",8);return 0;}
    Con_Printf("Recorder: macro %s saved: awdbg/%s.awdbg and its recording %s (%lu frames, %s of game time, %d console "
               "commands kept%s, %lu console frames left out, %d checkpoints; %s). dbg script run %s runs it; dbg "
               "recorder repeat %s repeats it.\n",macro.name,macro.name,base,frames,AW_MacroClock(clock,sizeof(clock),game_time),
               macro.commands,macro.lines_off?" (dbg recorder lines off)":"",macro.left_out,check_count,why,macro.name,
               macro.name);
    if(left)Con_Printf("Recorder: %d console command%s left out of the macro's steps (see its comments).\n",left,left==1?"":"s");
    if(in.part)   /* one line a part (A LONG RECORDING IN PARTS) */
        Con_Printf("Recorder: part %d of the recording %s saved as %s; %s%s.\n",macro.part,macro.base,macro.name,
                   next?"the recording goes on in ":"its last part",next?next:"");
    if(in.part)snprintf(message,sizeof(message),"Saved part %d, %s",macro.part,macro.name);
    else snprintf(message,sizeof(message),"Saved macro %s",macro.name);
    say(message,8);
    return 1;
}
/* A PART WHOSE NEXT PART NEVER BEGAN (stopped before its frame 0, its save not loaded): its script's next step and
 * note made its last again, so a run ends with it */
static void unchain(const char *part)
{
    static const char last[]=", its last.";
    char path[MAX_OSPATH+80],*text,*at,*end;FILE *f;size_t n;int ok=0;
    snprintf(path,sizeof(path),"%s/awdbg/%s.awdbg",com_gamedir,part);
    if(!(text=(char *)AW_TryMalloc(AW_MACRO_TEXT_MAX+1)))return;
    if((f=fopen(path,"rb"))!=NULL){
        n=fread(text,1,AW_MACRO_TEXT_MAX,f);fclose(f);text[n]=0;
        if((at=strstr(text,"\ndbg recorder next "))!=NULL){at[1]=0;ok=1;}
        if((at=strstr(text,"; it goes on in "))!=NULL && (end=strchr(at,'\n'))!=NULL){
            memmove(at+sizeof(last)-1,end,strlen(end)+1);memcpy(at,last,sizeof(last)-1);}
        if(ok && (f=fopen(path,"wb"))!=NULL){
            n=strlen(text);ok=fwrite(text,1,n,f)==n;if(fclose(f))ok=0;}
        else ok=0;
    }
    free(text);
    if(!ok)Con_Printf("Recorder: awdbg/%s.awdbg could not be made the recording's last part: its next step names a part "
                      "that was never saved.\n",part);
}
static int record_end(const char *why,const char *next)   /* 1: saved */
{
    char shown[40],text[96],prev[AW_MACRO_NAME];long m,s;int ok=0;
    prev[0]=0;
    if(mode==REC_START){
        int rolled=macro.rolling;
        release();macro.rolling=0;
        if(rolled){   /* a part's next part stopped before its frame 0: the part before it is the last */
            if(AW_MacroPartName(macro.base,macro.part-1,prev,sizeof(prev)))unchain(prev);
            Con_Printf("Recorder: stopped before part %d began; the recording ends with part %d, %s.\n",macro.part,
                       macro.part-1,prev);
            say("Recording stopped",5);macro.armed=0;return 1;
        }
        Con_Printf("Recorder: stopped before the recording started; nothing saved.\n");say("Recording cancelled",5);return 0;}
    /* the open frame is left out: the state is the one after the last kept frame, as its checkpoint says */
    cur_open=0;
    if(!add_check())Con_Printf("Recorder: no room for the last checkpoint.\n");
    minutes(game_time,&m,&s);
    if(seg.open){AW_SegClose(&seg,(uint32_t)frames);
                 if(!seg.open)Con_Printf("Recorder: the open segment ends at the stop (frame %lu).\n",frames);}
    if(macro.on){ok=macro_write(why,next);macro.armed=0;}
    else if(write_file(shown,sizeof(shown))){
        Con_Printf("Recorder: saved %s (%lu frames, %ld:%02ld of game time, %d checkpoints, %lu bytes of frames, %d bytes of save; %s).\n",
                   shown,frames,m,s,check_count,used,save_bytes,why);
        if(seg.count)Con_Printf("Recorder: %d benchmark segment%s marked (%s); its playback measures each.\n",seg.count,
                                seg.count==1?"":"s",Key_KeynumToString(mark_key()));
        snprintf(text,sizeof(text),"Saved %s",shown);say(text,8);ok=1;
    }else{
        Con_Printf("Recorder: the recording could not be written (recordings folder full or not writable).\n");say("Recording NOT saved",8);
    }
    if(dropped_keys || dropped_lines || dropped_mice)
        Con_Printf("Recorder: %lu key events, %lu mouse moves and %lu command lines did not fit their frame; a replay may "
                   "differ.\n",dropped_keys,dropped_mice,dropped_lines);
    release();
    return ok;
}
static void record_stop(const char *why){record_end(why,NULL);}
/* a recording begins from the save S (N bytes; NULL: one taken now): it loads at once, and the recording starts at the
 * first frame in play after the load. 1 begun (S is the recording's from here; freed when it does not begin) */
static int record_begin(unsigned char *s,int n,uint32_t profile,uint32_t sequence)
{
    int r;char why[300];
    if(mode!=IDLE){free(s);return 0;}
    if(!s && !(s=AW_SaveEncodeNow(&n,&profile,&sequence)))return 0;
    /* A PART'S ROOM (aw_macro_rules.h AW_MacroPartRoom): a macro whose part this save leaves no room is not begun */
    if(macro.armed && !AW_MacroPartRoom((unsigned long)n,AW_MACRO_CHECK2_BYTES,why,sizeof(why))){
        free(s);
        Con_Printf("Recorder: macro %s not recorded: %s; nothing loaded, nothing saved.\n",macro.name,why);
        say("Macro NOT recorded: the save is too large",8);return 0;}
    save=s;save_profile=profile;save_sequence=sequence;
    save_bytes=n;used=0;check_count=0;dropped_keys=dropped_lines=dropped_mice=0;
    macro.on=macro.armed;check_size=macro.on?AW_MACRO_CHECK2_BYTES:CHECK_BYTES;
    r=AW_SaveLoadBytes(save,n,save_profile,save_sequence);
    if(r!=1){free(save);save=NULL;save_bytes=0;macro.on=0;check_size=CHECK_BYTES;
             Con_Printf("Recorder: the starting save does not load here; nothing recorded.\n");return 0;}
    seed=(uint32_t)(Sys_FloatTime()*1000.0)^(uint32_t)host_framecount;if(!seed)seed=1;
    mode=REC_START;
    Con_Printf("Recorder: starting save taken (%d bytes); the game loads it and records %s%s from the first frame in play.\n",
               n,macro.on?"macro ":"",macro.on?macro.name:"");
    return 1;
}
static void record_start(void)   /* the key or dbg recorder start: a macro's first part */
{
    if(mode!=IDLE)return;
    macro.part=1;macro.rolling=0;
    if(macro.armed)snprintf(macro.name,sizeof(macro.name),"%s",macro.base);
    record_begin(NULL,0,0,0);
}
/* A LONG RECORDING IN PARTS: the full part saved, and the recording on in the next part from a save of the game as it
 * is now (the state after the part's last kept frame, which its last checkpoint holds), loaded at once */
static void next_part(const char *why)
{
    char next[AW_MACRO_NAME],prev[AW_MACRO_NAME],no_room[300];unsigned char *s;int n,part=macro.part;
    uint32_t profile,sequence;
    if(!AW_MacroPartName(macro.base,part+1,next,sizeof(next))){
        Con_Printf("Recorder: part %d of %s is full (%s), and the next would have no name (more than %d parts, or a name "
                   "too long for the part's number); the recording ends with it.\n",part,macro.base,why,AW_MACRO_PARTS_MAX);
        record_stop(why);return;}
    if(!(s=AW_SaveEncodeNow(&n,&profile,&sequence))){
        Con_Printf("Recorder: no memory for part %d's save; the recording ends with part %d.\n",part+1,part);
        record_stop(why);return;}
    /* A PART'S ROOM: a next part from this save would be full at its frame 0, saved empty, and the one after it would
     * load the same save: this part is the last, and nothing is loaded */
    if(!AW_MacroPartRoom((unsigned long)n,check_size,no_room,sizeof(no_room))){
        free(s);
        Con_Printf("Recorder: part %d cannot begin: %s; the recording ends with part %d, %s.\n",part+1,no_room,part,
                   macro.name);
        record_stop(why);return;}
    snprintf(prev,sizeof(prev),"%s",macro.name);
    if(!record_end(why,next)){free(s);return;}   /* the part not written: the recording ends with what it said */
    /* the frames until the next part's frame 0 with nothing held, as its replay has them (a held key presses again
     * with its next repeat, in the part) */
    IN_AWClearButtons();Key_ClearStates();
    macro.armed=1;macro.part=part+1;snprintf(macro.name,sizeof(macro.name),"%s",next);
    if(!record_begin(s,n,profile,sequence)){
        unchain(prev);macro.armed=0;
        Con_Printf("Recorder: part %d could not begin; the recording ends with part %d, %s.\n",part+1,part,prev);return;}
    macro.rolling=1;macro.waited=0;
}
/* A PART THAT NEVER KEPT A FRAME (its save's load never came into play, or it was full at its frame 0): nothing of it
 * is saved, its save is let go, and the part before it, when there is one, is made the recording's last */
static void part_abandon(const char *what)
{
    char prev[AW_MACRO_NAME];int part=macro.part;
    release();macro.rolling=0;macro.armed=0;
    if(part>1 && AW_MacroPartName(macro.base,part-1,prev,sizeof(prev))){
        unchain(prev);
        Con_Printf("Recorder: part %d of %s did not begin: %s; the recording ends with part %d, %s.\n",part,macro.base,
                   what,part-1,prev);
    }else Con_Printf("Recorder: macro %s not recorded: %s; nothing saved.\n",macro.name,what);
    say("Recording stopped",5);
}
/* why the game is not in play (ready() false) */
static const char *not_ready_why(void)
{
    if(sv.active && cls.state==ca_connected && cls.signon==SIGNONS && svs.clients && svs.clients[0].edict &&
       !AW_SaveLoadPending() && !AW_LoadingScreen())return "a window or the console stayed open over the game";
    return "its save's load did not reach play";
}
static void play_end(void)
{
    char text[96];long m,s;int k;
    if(mode==PLAY_START){Con_Printf("Recorder: playback stopped before it started.\n");}
    else if(diverged<0){
        Con_Printf("RECORDER RESULT match %d/%d checkpoints, %lu frames, file %s\n",matched,check_count,frames,name);
        snprintf(text,sizeof(text),"Playback: %d of %d checkpoints match",matched,check_count);say(text,30);
    }else{
        minutes(diverged_time,&m,&s);
        Con_Printf("RECORDER RESULT diverged at checkpoint %d (%ld:%02ld, in %s); %d/%d checkpoints match, file %s\n",
                   diverged+1,m,s,diverged_cell,matched,check_count,name);
        snprintf(text,sizeof(text),"Playback diverged at checkpoint %d, %ld:%02ld, in %s",diverged+1,m,s,diverged_cell);say(text,30);
    }
    if(mode!=PLAY_START){   /* each benchmark segment as this machine replayed it */
        char line[AW_SEG_LINE];
        for(k=0;k<seg.count;k++){AW_SegLine(&seg,k,line,sizeof(line));Con_Printf("%s; file %s\n",line,name);}
    }
    release();IN_AWClearButtons();Key_ClearStates();
}
static void compare(int i)
{
    aw_macro_status_t now,r;float d[3],distance;int ok;long m,s,tenths;
    check_at(i,&r);capture(&now,0);
    VectorSubtract(now.origin,r.origin,d);distance=(float)sqrt(DotProduct(d,d));
    ok=distance<=0.5f && fabs(now.health-r.health)<0.01 && !strcmp(now.cell,r.cell) && now.changes==r.changes;
    minutes(game_time,&m,&s);tenths=(long)(distance*10+0.5f);
    Con_Printf("Recorder checkpoint %d/%d at %ld:%02ld (frame %lu) in %s: %s; off by %ld.%ld units%s%s%s\n",i+1,check_count,m,s,frames,
               now.cell,ok?"match":"DIFFERS",tenths/10,tenths%10,fabs(now.health-r.health)<0.01?"":", health differs",
               strcmp(now.cell,r.cell)?", place differs":"",now.changes!=r.changes?", world changes differ":"");
    if(ok)matched++;
    else if(diverged<0){diverged=i;diverged_time=game_time;strcpy(diverged_cell,now.cell);}
}
/* the next recorded frame into CUR; 0 when the stream ends inside it */
static int read_frame(void)
{
    unsigned long n=AW_MacroRecordRead(stream+cursor,stream_bytes-cursor,&cur);
    if(!n || cur.step)return 0;
    cursor+=n;return 1;
}
static void play_start(const char *what)
{
    char path[MAX_OSPATH+64];FILE *f;unsigned long size=0,cap=65536,body;unsigned char *grown;size_t got;int r,k;
    uint32_t checks_in,save_in,stream_in;
    if(mode!=IDLE){Con_Printf("Recorder: busy; stop first (%s).\n",record_key_name());return;}
    for(k=0;what[k] && isdigit((unsigned char)what[k]);k++);
    if(!Q_strcasecmp((char *)what,"last")){   /* the recording saved last since the boot (a script's own, by no number) */
        if(!last_saved){Con_Printf("Recorder: no recording saved since the game started; play FILE names one.\n");return;}
        snprintf(name,sizeof(name),"%03d.awr",last_saved);
    }else if(!what[k] && k)snprintf(name,sizeof(name),"%03d.awr",atoi(what));
    else snprintf(name,sizeof(name),"%s%s",what,strstr(what,".awr")?"":".awr");
    snprintf(path,sizeof(path),"%s/recordings/%s",com_gamedir,name);
    if(!(f=fopen(path,"rb"))){Con_Printf("Recorder: no recording recordings/%s.\n",name);return;}
    /* one read in growing steps, no seek (aw_save.c read_whole: CHIM-SEYDA-BALMORA-LOAD-HANG-43) */
    if(!(file=(unsigned char *)AW_TryMalloc(cap))){fclose(f);Con_Printf("Recorder: not enough memory for the file.\n");return;}
    while((got=fread(file+size,1,cap-size,f))>0){
        size+=got;if(size<cap)break;
        if(cap*2>STREAM_MAX*3 || !(grown=(unsigned char *)AW_TryRealloc(file,cap*2))){fclose(f);release();Con_Printf("Recorder: the file is too large.\n");return;}
        file=grown;cap*=2;
    }
    fclose(f);
    if(size>=4 && !memcmp(file,"AWR2",4)){
        release();Con_Printf("Recorder: recordings/%s is a macro's recording: dbg script run NAME plays it.\n",name);return;}
    if(size<HEAD_BYTES || memcmp(file,"AWR1",4)){release();Con_Printf("Recorder: recordings/%s is not a recording.\n",name);return;}
    seed=get32(file+36);save_profile=get32(file+40);save_sequence=get32(file+44);frame_count=get32(file+48);
    checks_in=get32(file+52);save_in=get32(file+56);stream_in=get32(file+60);
    body=(unsigned long)HEAD_BYTES+save_in+stream_in+checks_in*CHECK_BYTES;
    /* after the checkpoints, its benchmark segments when it has any (aw_segment_rules.h) */
    if(checks_in>CHECKS_MAX || save_in>AW_SAVE_MAX_BYTES || stream_in>STREAM_MAX || body>size ||
       !AW_SegBlockGet(file+body,size-body,frame_count,&seg)){
        release();Con_Printf("Recorder: recordings/%s is damaged (its sizes do not add up).\n",name);return;
    }
    /* the checkpoints and the frames are read where they lie in the file buffer */
    checks=file+HEAD_BYTES+save_in+stream_in;checks_owned=0;check_size=CHECK_BYTES;
    check_count=check_capacity=(int)checks_in;
    stream=NULL;stream_bytes=stream_in;cursor=0;
    if(strncmp((char *)file+4,AMIWIND_VERSION,31))
        Con_Printf("Recorder: recorded with AmiWind v%.31s, replayed with v" AMIWIND_VERSION ".\n",(char *)file+4);
    r=AW_SaveLoadBytes(file+HEAD_BYTES,(int)save_in,save_profile,save_sequence);
    if(r!=1){release();Con_Printf("Recorder: the recording's save does not load here.\n");return;}
    stream=file+HEAD_BYTES+save_in;
    mode=PLAY_START;matched=0;diverged=-1;check_next=0;
    Con_Printf("Recorder: playing back recordings/%s (%lu frames, %d checkpoints%s): the game loads its save first.\n",name,
               frame_count,check_count,seg.count?", benchmark segments measured":"");
}

/* ---- A MACRO'S RUN AND ITS REPEAT ---- */
static int rep_total(void){return rep.until?rep.max:rep.passes;}
/* "pass P/N " in a repeat's lines ("" a single run) */
static const char *pass_tag(void)
{
    static char tag[32];
    if(!rep.on)return "";
    snprintf(tag,sizeof(tag),"pass %d/%d ",rep.pass,rep_total());return tag;
}
static void macro_free(void){free(mfile);mfile=NULL;mfile_name[0]=0;}
static void repeat_end(int how,const char *detail)
{
    char text[400];
    AW_MacroResultRepeat(text,sizeof(text),rep.name,how,rep.pass,rep_total(),rep.matched,detail);
    Con_Printf("%s\n",text);
    snprintf(message,sizeof(message),"Repeat %s: %d of %d passes match",rep.name,rep.matched,rep.pass);say(message,30);
    free(rep.until);rep.until=NULL;rep.on=0;
    if(mode>=RUN_WAIT)release();
    macro_free();
}
/* the macro's script (and its batch) stopped: the run is over (dbg script stop's own route; from one of its steps as
 * well, as dbg script stop typed while it runs) */
static void stop_script(void){if(AW_ScriptRunning() || AW_ExecActive())AW_ScriptStop();}
/* the run ends before its end step: its script stopped, and a repeat with it */
static void run_over(int how,const char *detail)
{
    if(mode>=RUN_WAIT)release();
    stop_script();
    if(rep.on)repeat_end(how,detail);
    else macro_free();
}
static int pass_of(void){return rep.on?rep.pass:0;}
/* checkpoint I against the player now; 0: a difference, the run over */
static int run_compare(int i)
{
    aw_macro_status_t now,r;aw_macro_diff_t d;char text[400],clock[16];
    check_at(i,&r);capture(&now,1);
    if(AW_MacroCompare(&now,&r,&run.start_now,&run.start_rec,run.here,&d)){
        matched++;
        Con_Printf("Recorder: %s checkpoint %d/%d at %s (frame %lu) in %s: match\n",run.name,i+1,check_count,
                   AW_MacroClock(clock,sizeof(clock),game_time),frames,now.cell);
        return 1;
    }
    AW_MacroResultDiff(text,sizeof(text),run.name,pass_of(),rep.on?rep_total():0,i+1,check_count,game_time,frames,now.cell,&d);
    Con_Printf("%s\n",text);
    snprintf(message,sizeof(message),"Macro %s differs at checkpoint %d: %.40s",run.name,i+1,d.text);say(message,30);
    run_over(AW_MACRO_REPEAT_DIFFERS,text+16);   /* (the line after "RECORDER RESULT ") */
    return 0;
}
/* the checkpoints at frame AT (ALL 0: at a stretch's end, only those taken before the commands at that frame) */
static int run_checks(unsigned long at,int all)
{
    while(check_next<check_count && check_frame(check_next)<at)check_next++;   /* (a run plays every frame: none) */
    while(check_next<check_count && check_frame(check_next)==at && (all || !check_phase(check_next)))
        if(!run_compare(check_next++))return 0;
    return 1;
}
/* the run's next recorded frame into CUR: a console command kept as a step is passed over (the macro's own step runs
 * it); 0 when the stream ends inside it */
static int run_read(void)
{
    unsigned long n;
    for(;;){
        if(!(n=AW_MacroRecordRead(stream+cursor,stream_bytes-cursor,&cur)))return 0;
        cursor+=n;
        if(!cur.step)return 1;
    }
}
/* a step of the macro refused: the line, the run (and its script) over */
static void run_refuse(const char *what,const char *step,const char *why)
{
    char text[400];
    snprintf(text,sizeof(text),"RECORDER RESULT %smacro %s: its %s step refused: %s",pass_tag(),what,step,why);
    Con_Printf("%s\n",text);
    run_over(AW_MACRO_REPEAT_ENDED,text+16);
}
/* the macro's recording, read once (its first begin; a repeat keeps it) and checked */
static int macro_read(const char *what,char *why,int wsize)
{
    char file_name[AW_MACRO_NAME+8],path[MAX_OSPATH+80];FILE *f;unsigned long size=0,cap=65536;unsigned char *grown;
    size_t got;uint32_t checks_in,save_in,stream_in;
    if(mfile && !strcmp(mfile_name,what))return 1;
    macro_free();
    snprintf(file_name,sizeof(file_name),"%s.awr",what);
    if(!AW_ScriptFindFile(file_name,path,sizeof(path))){
        snprintf(why,wsize,"no recording %s in the script folders (awdbg/)",file_name);return 0;}
    if(!(f=fopen(path,"rb"))){snprintf(why,wsize,"%s could not be read",file_name);return 0;}
    if(!(mfile=(unsigned char *)AW_TryMalloc(cap))){fclose(f);snprintf(why,wsize,"not enough memory for %s",file_name);return 0;}
    while((got=fread(mfile+size,1,cap-size,f))>0){
        size+=got;if(size<cap)break;
        if(cap*2>STREAM_MAX*4 || !(grown=(unsigned char *)AW_TryRealloc(mfile,cap*2))){
            fclose(f);macro_free();snprintf(why,wsize,"%s is too large",file_name);return 0;}
        mfile=grown;cap*=2;
    }
    fclose(f);
    {long n=AW_MacroTextRead(mfile,size);   /* the text decoded where it lies (aw_macro_rules.h) */
     if(n==-1){macro_free();snprintf(why,wsize,"%s is not a macro's recording",file_name);return 0;}
     if(n<0){macro_free();snprintf(why,wsize,"%s is damaged (not its text form: a line \"AWR2 BYTES\", then base64)",
                                   file_name);return 0;}
     size=(unsigned long)n;}
    if(size<HEAD_BYTES+AW_MACRO_PLACE_BYTES || memcmp(mfile,"AWR2",4)){
        macro_free();snprintf(why,wsize,"%s is not a macro's recording",file_name);return 0;}
    checks_in=get32(mfile+52);save_in=get32(mfile+56);stream_in=get32(mfile+60);
    if((unsigned long)checks_in*AW_MACRO_CHECK2_BYTES>CHECK_SPACE || save_in>AW_SAVE_MAX_BYTES || stream_in>STREAM_MAX ||
       (unsigned long)HEAD_BYTES+AW_MACRO_PLACE_BYTES+save_in+stream_in+checks_in*AW_MACRO_CHECK2_BYTES!=size ||
       !AW_MacroPlaceGet(mfile+HEAD_BYTES,&run.place)){
        macro_free();snprintf(why,wsize,"%s is damaged (its sizes do not add up)",file_name);return 0;}
    snprintf(mfile_name,sizeof(mfile_name),"%s",what);
    if(strncmp((char *)mfile+4,AMIWIND_VERSION,31))
        Con_Printf("Recorder: %s recorded with AmiWind v%.31s, run with v" AMIWIND_VERSION ".\n",what,(char *)mfile+4);
    return 1;
}
/* dbg recorder begin NAME: the macro's first step */
static void run_begin(const char *what)
{
    char why[200];float distance;edict_t *p;uint32_t save_in,stream_in;int r;
    if(mode!=IDLE && !(mode==RUN_WAIT && rep.on && !strcmp(rep.name,what))){
        if(mode>=RUN_WAIT){run_refuse(what,"begin","another macro runs");return;}
        Con_Printf("RECORDER RESULT macro %s: its begin step refused: the recorder is recording or playing back\n",what);
        stop_script();return;}
    if(!macro_read(what,why,sizeof(why))){run_refuse(what,"begin",why);return;}
    seed=get32(mfile+36);save_profile=get32(mfile+40);save_sequence=get32(mfile+44);frame_count=get32(mfile+48);
    check_count=check_capacity=(int)get32(mfile+52);save_in=get32(mfile+56);stream_in=get32(mfile+60);
    stream=mfile+HEAD_BYTES+AW_MACRO_PLACE_BYTES+save_in;stream_bytes=stream_in;cursor=0;
    checks=stream+stream_in;checks_owned=0;check_size=AW_MACRO_CHECK2_BYTES;
    AW_MacroPlaceGet(mfile+HEAD_BYTES,&run.place);
    snprintf(run.name,sizeof(run.name),"%s",what);
    run.here=rep.on && rep.here;run.travel=0;run.wait=0;
    run.scripted=AW_ScriptRunning() || AW_ExecActive();
    if(!run.here){
        if(!save_in){run_refuse(what,"begin","its recording holds no save (a format sample): it runs only with a repeat "
                                "here");return;}
        r=AW_SaveLoadBytes(mfile+HEAD_BYTES+AW_MACRO_PLACE_BYTES,(int)save_in,save_profile,save_sequence);
        if(r!=1){run_refuse(what,"begin","the recording's save does not load here");return;}
    }else{
        if(!sv.active || !svs.clients || !(p=svs.clients[0].edict)){run_refuse(what,"begin","no game runs");return;}
        if(!AW_MacroHereStart(sv.name,p->v.origin,run.place.map,run.place.local,AW_MACRO_HERE_REACH,&distance)){
            if(!AW_SceneDebugRecall(run.place.has_ground?run.place.ground:NULL,run.place.map,run.place.local,
                                    run.place.yaw,run.place.pitch,"dbg recorder repeat here")){
                run_refuse(what,"begin","the player is away from its start place and cannot travel there now (a load, "
                           "the story holds him, or the map is not on this disk)");return;}
            if(distance<0)Con_Printf("Recorder: %s starts on map %s, the player is on map %s: going to its start place first.\n",
                                     what,run.place.map,sv.name);
            else Con_Printf("Recorder: %s starts %ld units from where the player stands: going to its start place first.\n",
                            what,(long)distance);
            run.travel=1;
        }
    }
    if(key_dest==key_console)Con_ToggleConsole_f();   /* a run plays the game: the console closes */
    mode=RUN_START;
}
/* dbg recorder frames NAME A B */
static void run_frames(const char *what,const char *a,const char *b)
{
    char why[160];unsigned long from=0,to=0;const char *p;
    if(mode<RUN_START || strcmp(run.name,what)){run_refuse(what,"frames","no run of it (its begin step first)");return;}
    if(mode!=RUN_HOLD){run_refuse(what,"frames","its run is not between two stretches");return;}
    for(p=a;*p>='0' && *p<='9';p++)from=from*10+(unsigned long)(*p-'0');
    if(*p || !*a){run_refuse(what,"frames","A and B are frame numbers");return;}
    for(p=b;*p>='0' && *p<='9';p++)to=to*10+(unsigned long)(*p-'0');
    if(*p || !*b){run_refuse(what,"frames","A and B are frame numbers");return;}
    if(from!=frames || to<from || to>frame_count){
        snprintf(why,sizeof(why),"frames %lu-%lu: the run is at frame %lu of %lu (a macro's stretches follow one another)",
                 from,to,frames,frame_count);
        run_refuse(what,"frames",why);return;}
    run.play_from=from;run.play_to=to;mode=RUN_PLAY;
}
/* dbg recorder end NAME: the macro's last step */
static void run_end(const char *what)
{
    char text[400],why[160];aw_macro_diff_t d;
    if(mode<RUN_START || strcmp(run.name,what)){run_refuse(what,"end","no run of it (its begin step first)");return;}
    if(mode!=RUN_HOLD){run_refuse(what,"end","its run is still playing a stretch");return;}
    while(check_next<check_count && check_frame(check_next)<=frames)if(!run_compare(check_next++))return;
    if(check_next<check_count || frames<frame_count){
        memset(&d,0,sizeof(d));
        snprintf(d.text,sizeof(d.text),"the run ended at frame %lu of %lu: checkpoints %d to %d not reached",frames,frame_count,
                 check_next+1,check_count);
        AW_MacroResultDiff(text,sizeof(text),run.name,pass_of(),rep.on?rep_total():0,check_next+1,check_count,game_time,frames,
                           AW_SceneName(),&d);
        Con_Printf("%s\n",text);
        snprintf(why,sizeof(why),"%.159s",text+16);   /* (why[160]: the result line cut to fit, on purpose) */
        run_over(AW_MACRO_REPEAT_DIFFERS,why);return;
    }
    AW_MacroResultMatch(text,sizeof(text),run.name,pass_of(),rep.on?rep_total():0,matched,check_count,frames);
    Con_Printf("%s\n",text);
    Con_Printf("Recorder: %s end: match.\n",run.name);
    snprintf(message,sizeof(message),"Macro %s: %d of %d checkpoints match",run.name,matched,check_count);say(message,30);
    release();
    if(rep.on){rep.matched++;rep.ended_ok=1;mode=RUN_WAIT;}
    else macro_free();
}
/* dbg recorder next NAME NEXT: a part's last step (A LONG RECORDING IN PARTS), after its end matched: the script that
 * runs it goes on with NEXT's script once its own file ends (aw_script.h AW_ScriptGoOn). A repeat runs each part alone */
/* (a run goes through a file once and through at most AW_SCRIPT_FILES_MAX files: as many as a recording has parts) */
typedef char aw_recorder_parts_are_files[AW_SCRIPT_FILES_MAX==AW_MACRO_PARTS_MAX?1:-1];
static void run_next(const char *what,const char *next)
{
    char script_file[AW_MACRO_NAME+8],text[400];int r=AW_SCRIPT_GOON_NONE;
    if(strcmp(run.name,what) || (mode!=IDLE && !(mode==RUN_WAIT && rep.on))){
        run_refuse(what,"next","its run has not ended here (its end step first)");return;}
    if(rep.on){Con_Printf("Recorder: %s: a repeat runs this part alone; its next part %s does not run.\n",what,next);return;}
    if(!AW_MacroName(next,script_file,sizeof(script_file)) || strcmp(script_file,next) ||
       snprintf(script_file,sizeof(script_file),"%s.awdbg",next)>=(int)sizeof(script_file) ||
       (r=AW_ScriptGoOn(script_file))==AW_SCRIPT_GOON_NONE){
        snprintf(text,sizeof(text),"RECORDER RESULT macro %s: its next part %s is not in the script folders (awdbg/%s.awdbg) "
                 "or no script runs it",what,next,next);
        Con_Printf("%s\n",text);stop_script();return;}
    if(r!=AW_SCRIPT_GOON_TAKEN){   /* a part the run went through, one file too many, no memory: the run stops here */
        snprintf(text,sizeof(text),"RECORDER RESULT macro %s: its next part %s %s; the run stops here",what,next,
                 AW_ScriptGoOnWhy(r));
        Con_Printf("%s\n",text);stop_script();return;}
    Con_Printf("Recorder: %s goes on with its next part %s.\n",what,next);
}
/* the run stopped by the recorder's key or dbg recorder stop */
static void run_stop(const char *why)
{
    if(mode>=RUN_START)
        Con_Printf("RECORDER RESULT %sstopped by %s at frame %lu of %lu, %d of %d checkpoints matched; macro %s\n",
                   pass_tag(),why,frames,frame_count,matched,check_count,run.name);
    if(mode>=RUN_WAIT)release();
    stop_script();
    if(rep.on)repeat_end(AW_MACRO_REPEAT_STOPPED,why);
    else macro_free();
    IN_AWClearButtons();Key_ClearStates();
}
/* the repeat's pass ended with its script: the target, the count, or the next pass */
static void pass_done(void)
{
    char seen[160];int r;
    if(rep.until){
        if(!rep.reached){
            r=AW_ExecConditionLook(rep.until,0,seen,sizeof(seen));
            if(r==1){rep.reached=1;snprintf(rep.seen,sizeof(rep.seen),"%s",seen);}
            else if(r<0){repeat_end(AW_MACRO_REPEAT_UNREADABLE,seen);return;}
            else snprintf(rep.seen,sizeof(rep.seen),"%s",seen);
        }
        if(rep.reached){repeat_end(AW_MACRO_REPEAT_TARGET,rep.seen);return;}
        if(rep.pass>=rep.max){repeat_end(AW_MACRO_REPEAT_NO_TARGET,rep.seen);return;}
    }else if(rep.pass>=rep.passes){repeat_end(AW_MACRO_REPEAT_DONE,NULL);return;}
    rep.next=1;
}
/* a frame of a macro's run or repeat (AW_RecorderFrame) */
static void run_frame(void)
{
    char line[AW_MACRO_NAME+8],seen[160],why[160];edict_t *p;float distance;
    /* the target, looked at on every frame of a pass (a line is seen only on its frame) */
    if(rep.on && rep.until && !rep.reached && mode>=RUN_START && AW_ExecConditionLook(rep.until,0,seen,sizeof(seen))==1){
        rep.reached=1;snprintf(rep.seen,sizeof(rep.seen),"%s",seen);}
    if(mode==RUN_WAIT){
        if(rep.next){   /* the next pass: the macro's script again */
            rep.next=0;rep.pass++;rep.ended_ok=0;
            snprintf(line,sizeof(line),"run %s",rep.name);AW_ScriptCommand(line);
            if(!AW_ScriptRunning())repeat_end(AW_MACRO_REPEAT_ENDED,"its script did not start (the line above says why)");
            return;
        }
        if(AW_ScriptRunning() || AW_ExecActive())return;   /* the pass's script goes on */
        if(!rep.ended_ok){repeat_end(AW_MACRO_REPEAT_ENDED,"its script ended before its end step");return;}
        pass_done();
        return;
    }
    if(run.scripted && !AW_ScriptRunning() && !AW_ExecActive()){   /* its script ended (stopped, a wait ran out) */
        Con_Printf("RECORDER RESULT %sthe macro's script ended before its end step, at frame %lu of %lu; macro %s\n",
                   pass_tag(),frames,frame_count,run.name);
        run_over(AW_MACRO_REPEAT_ENDED,"its script ended before its end step");
        return;
    }
    if(mode==RUN_START){
        if(!ready())return;
        p=svs.clients[0].edict;
        if(run.travel && !AW_MacroHereStart(sv.name,p->v.origin,run.place.map,run.place.local,AW_MACRO_HERE_REACH,&distance)){
            /* the travel has not arrived: a few seconds in play for it, then the pass is refused */
            if(++run.wait<TRAVEL_FRAMES)return;
            if(distance<0)snprintf(why,sizeof(why),"the travel to its start place ended on map %s, not %s",sv.name,run.place.map);
            else snprintf(why,sizeof(why),"the travel to its start place ended %ld units from it (more than 32)",(long)distance);
            run_refuse(run.name,"begin",why);return;
        }
        /* frame 0: the same buttons, keys and random rolls as the recording's */
        IN_AWClearButtons();Key_ClearStates();seed_streams();
        frames=0;game_time=0;check_next=0;matched=0;cur_open=0;cur_clear(0);
        if(run.here)world_time=world_last=0;   /* here: the actors go on as they are */
        else start_world_clock();              /* from its save: as the recording's frame 0 */
        capture(&run.start_now,1);
        if(check_count)check_at(0,&run.start_rec);else run.start_rec=run.start_now;
        VectorCopy(cl.viewangles,run.angles);
        mode=RUN_HOLD;
        Con_Printf("Recorder: %s begins %s in %s (%lu frames, %d checkpoints%s).\n",run.name,
                   run.here?"here, from the player as he is":"from its save",AW_SceneName(),frame_count,check_count,
                   rep.on?", a repeat's pass":"");
        run_checks(0,0);
        return;
    }
    if(mode==RUN_HOLD){frame_seed(frames);return;}   /* held: the console commands run, the world stands */
    /* RUN_PLAY: this frame's checkpoints (at the stretch's end only those taken before the commands at its frame) */
    if(!run_checks(frames,frames<run.play_to))return;
    if(frames>=run.play_to){
        mode=RUN_HOLD;cur_clear(0);frame_seed(frames);
        world_time+=world_last;world_last=0;   /* held: the clock of the frame played last, as the console's hold had */
        Con_Printf("Recorder: %s frames %lu-%lu done.\n",run.name,run.play_from,run.play_to);
        return;
    }
    if(!run_read()){
        Con_Printf("RECORDER RESULT %sframe %lu of the recording is damaged; macro %s\n",pass_tag(),frames,run.name);
        run_over(AW_MACRO_REPEAT_ENDED,"its recording is damaged");return;}
    frame_seed(frames);           /* the same rolls as the recorded frame */
    host_frametime=cur.dt/FRAME_UNIT;game_time+=host_frametime;frames++;
    world_time+=world_last;world_last=host_frametime;   /* the clock: the frames played before this one */
}
/* the text after word number SKIP of the command's arguments, as typed */
static const char *args_after(int skip)
{
    const char *p=Cmd_Args();int i;
    for(i=0;i<skip;i++){
        while(*p==' ')p++;
        if(*p=='"'){p++;while(*p && *p!='"')p++;if(*p)p++;}
        else while(*p && *p!=' ')p++;
    }
    while(*p==' ')p++;
    return p;
}
/* dbg recorder repeat [TYPE/]NAME [N | until CONDITION] [here] [max N] */
static void repeat_command(void)
{
    char what[AW_MACRO_NAME],rest[240],step[260],why[200],path[MAX_OSPATH+80];int n,count=1,here=0,max=REPEAT_DEFAULT_MAX;
    aw_exec_batch_t *until=NULL;
    if(mode!=IDLE){Con_Printf("Recorder: busy; stop first (%s).\n",record_key_name());return;}
    if(AW_ScriptRunning() || AW_ExecActive()){Con_Printf("Recorder: a script or batch runs (one at a time); dbg script stop.\n");return;}
    if(Cmd_Argc()<3 || !AW_MacroName(Cmd_Argv(2),what,sizeof(what))){
        Con_Printf("Usage: dbg recorder repeat [TYPE/]NAME [N | until CONDITION] [here] [max N] (NAME as the macro library "
                   "names it; no folder: routes/NAME)\n");return;}
    snprintf(rest,sizeof(rest),"%s",args_after(2));
    for(;;){   /* the words at the end: here, max N */
        n=(int)strlen(rest);
        while(n>0 && rest[n-1]==' ')rest[--n]=0;
        if(n>=4 && !Q_strcasecmp(rest+n-4,"here") && (n==4 || rest[n-5]==' ')){here=1;rest[n-4]=0;continue;}
        {char *sp=strrchr(rest,' '),*word;const char *q;int v=0;
         if(sp && sp>rest){
            word=sp+1;for(q=word;*q>='0' && *q<='9';q++)v=v*10+(*q-'0');
            if(!*q && *word && sp-rest>=3 && !Q_strncasecmp(sp-3,"max",3) && (sp-3==rest || sp[-4]==' ')){
                if(v<1 || v>REPEAT_MAX){Con_Printf("Recorder: max takes 1 to %d passes.\n",REPEAT_MAX);return;}
                max=v;sp[-3]=0;continue;}
         }}
        break;
    }
    if(rest[0]>='0' && rest[0]<='9'){
        const char *q;count=0;
        for(q=rest;*q>='0' && *q<='9';q++)count=count*10+(*q-'0');
        if(*q || count<1 || count>REPEAT_MAX){Con_Printf("Recorder: a repeat takes 1 to %d passes.\n",REPEAT_MAX);return;}
    }else if(!Q_strncasecmp(rest,"until ",6)){
        if(!(until=(aw_exec_batch_t *)AW_TryMalloc(sizeof(*until)))){Con_Printf("Recorder: not enough memory.\n");return;}
        AW_ExecBatchInit(until,"recorderuntil","script");
        snprintf(step,sizeof(step),"assert %s",rest+6);
        if(!AW_ExecAddStep(until,step,why,sizeof(why))){
            free(until);Con_Printf("Recorder: until %s: %s (the conditions of dbg script's waitfor)\n",rest+6,why);return;}
        n=AW_ExecConditionLook(until,0,why,sizeof(why));
        if(n<0){free(until);Con_Printf("Recorder: until %s: %s\n",rest+6,why);return;}   /* a name the window lacks, ... */
        if(n==1 && until->steps[0].cond!=AW_EXEC_W_LINE){
            free(until);Con_Printf("Recorder: until %s: true already (%s); nothing to repeat.\n",rest+6,why);return;}
    }else if(rest[0]){
        Con_Printf("Recorder: repeat %s: not a count or an until: %s\n",what,rest);return;}
    snprintf(step,sizeof(step),"%s.awdbg",what);
    if(!AW_ScriptFindFile(step,path,sizeof(path))){
        free(until);Con_Printf("Recorder: no macro %s.awdbg in the script folders (awdbg/).\n",what);return;}
    if(!macro_read(what,why,sizeof(why))){free(until);Con_Printf("Recorder: repeat %s: %s.\n",what,why);return;}
    memset(&rep,0,sizeof(rep));
    rep.on=1;rep.passes=until?max:count;rep.max=max;rep.here=here;rep.until=until;rep.next=1;
    snprintf(rep.name,sizeof(rep.name),"%s",what);
    if(until)snprintf(rep.condition,sizeof(rep.condition),"%.199s",rest+6);   /* (condition[200]) */
    mode=RUN_WAIT;
    if(key_dest==key_console)Con_ToggleConsole_f();   /* a repeat plays the game: the console closes */
    if(until)Con_Printf("Recorder: repeat %s until %s (at most %d passes), each pass %s.\n",what,rep.condition,max,
                        here?"here: from the player as he is, his gains kept":"from its save");
    else Con_Printf("Recorder: repeat %s, %d pass%s, each %s.\n",what,count,count==1?"":"es",
                    here?"here: from the player as he is, his gains kept":"from its save");
}
/* dbg recorder macro [TYPE/]NAME [feature FEATURE] [what TEXT] */
static void macro_command(void)
{
    char what[AW_MACRO_NAME],feature[AW_MACRO_FEATURE];const char *text=NULL,*p;int i,n;
    if(mode!=IDLE){Con_Printf("Recorder: busy; stop first (%s).\n",record_key_name());return;}
    if(Cmd_Argc()<3 || !AW_MacroName(Cmd_Argv(2),what,sizeof(what))){
        Con_Printf("Usage: dbg recorder macro [TYPE/]NAME [feature FEATURE] [what TEXT] (TYPE: gym, mechanics, sweep, "
                   "quests, routes, regression, smoke; no TYPE: routes)\n");return;}
    feature[0]=0;
    for(i=3;i<Cmd_Argc();i++){
        if(!Q_strcasecmp(Cmd_Argv(i),"what")){text=args_after(i);break;}
        if(!Q_strcasecmp(Cmd_Argv(i),"feature") && i+1<Cmd_Argc()){
            p=Cmd_Argv(++i);n=(int)strlen(p);
            if(n<1 || n>=AW_MACRO_FEATURE || strspn(p,"abcdefghijklmnopqrstuvwxyz0123456789-")!=(size_t)n || p[0]=='-' ||
               p[n-1]=='-' || strstr(p,"--")){Con_Printf("Recorder: a feature is a row key of the game's feature list "
                                                          "(a-z, 0-9 and single '-').\n");return;}
            snprintf(feature,sizeof(feature),"%s",p);continue;
        }
        Con_Printf("Recorder: not a word of dbg recorder macro: %s (feature FEATURE, what TEXT)\n",Cmd_Argv(i));return;
    }
    if(text){
        n=(int)strlen(text);
        if(n>=2 && text[0]=='"' && text[n-1]=='"'){text++;n-=2;}
        for(i=0;i<n;i++)if((unsigned char)text[i]<32 || text[i]=='|')break;
        if(n<10 || n>=AW_MACRO_WHAT || i<n){Con_Printf("Recorder: what is one plain line of 10 to 200 characters.\n");return;}
        snprintf(macro.what,sizeof(macro.what),"%.*s",n,text);
    }else macro.what[0]=0;
    snprintf(macro.name,sizeof(macro.name),"%s",what);snprintf(macro.feature,sizeof(macro.feature),"%s",feature);
    snprintf(macro.base,sizeof(macro.base),"%s",what);macro.part=1;
    macro.armed=1;armed=1;
    Con_Printf("Recorder: macro %s armed: %s records it (a fresh save first, as every recording) and %s stops it; "
               "the stop writes awdbg/%s.awdbg and its .awr. A part full (150 console commands, 40 minutes) is saved and "
               "the recording goes on in %s-002 and on. Console commands %s.\n",what,record_key_name(),record_key_name(),
               what,what,macro.lines_off?"left out (dbg recorder lines off)":"kept as its steps");
}
/* the mark key or dbg recorder mark: a benchmark segment begins or ends at the frame being recorded (aw_segment_rules.h) */
static void mark(void)
{
    char text[48];int r;
    if(mode!=RECORDING || !cur_open){Con_Printf("Recorder: segments are marked while a recording runs (%s first).\n",
                                                record_key_name());return;}
    if(macro.on){Con_Printf("Recorder: a macro's recording keeps no segments yet; dbg recorder start records one that does.\n");
                 snprintf(text,sizeof(text),"%s: no segments in a macro",Key_KeynumToString(mark_key()));say(text,5);return;}
    r=AW_SegMark(&seg,(uint32_t)frames);
    if(r==1){Con_Printf("Recorder: segment %d begins at frame %lu.\n",seg.count,frames);
             snprintf(text,sizeof(text),"Segment %d begins",seg.count);}
    else if(r==2){Con_Printf("Recorder: segment %d ends at frame %lu (frames %lu-%lu).\n",seg.count,frames,
                             (unsigned long)seg.from[seg.count-1],frames);
                  snprintf(text,sizeof(text),"Segment %d ends",seg.count);}
    else if(seg.open){Con_Printf("Recorder: segment %d began at this frame; it ends at a later one.\n",seg.count);return;}
    else{Con_Printf("Recorder: %d segments marked, the most a recording keeps.\n",AW_SEG_MAX);
         snprintf(text,sizeof(text),"No more segments (%d)",AW_SEG_MAX);}
    say(text,3);
}
static void status(void)
{
    static const char *names[]={"off","starting","recording","playback starting","playing back","a repeat between passes",
                                "a macro beginning","a macro's run between stretches","a macro's run playing"};
    Con_Printf("Recorder: %s%s%s, %s; frame %lu, %d checkpoints, %lu bytes of frames.\n",armed?"armed (":"not armed",
               armed?record_key_name():"",armed?" records)":"",names[mode],frames,check_count,mode==RECORDING?used:stream_bytes);
    Con_Printf("Recorder: the keys: %s starts and stops (aw_recorder_key), %s marks a benchmark segment "
               "(aw_recorder_mark_key).\n",record_key_name(),Key_KeynumToString(mark_key()));
    if(macro.armed || macro.on)
        Con_Printf("Recorder: macro %s %s%s%s; console commands %s.\n",macro.name,macro.on?"being recorded":"armed (",
                   macro.on?"":record_key_name(),macro.on?"":" records it)",
                   macro.lines_off?"left out (dbg recorder lines off)":"kept as steps");
    if(macro.on && (macro.part>1 || macro.rolling))
        Con_Printf("Recorder: part %d of the recording %s%s; %d console commands in it.\n",macro.part,macro.base,
                   macro.rolling?", its save loading":"",macro.commands);
    if(mode>=RUN_START)Con_Printf("Recorder: macro %s %s: frame %lu of %lu, %d of %d checkpoints matched.\n",run.name,
                                  run.here?"here":"from its save",frames,frame_count,matched,check_count);
    if(seg.count)Con_Printf("Recorder: %d benchmark segment%s%s.\n",seg.count,seg.count==1?"":"s",
                            seg.open?", the last one open (the mark key ends it)":"");
    if(rep.on)Con_Printf("Recorder: repeat %s: pass %d of %d, %d matched%s%s.\n",rep.name,rep.pass,rep_total(),rep.matched,
                         rep.until?", until ":"",rep.until?rep.condition:"");
}
static void command(void)
{
    char *a=Cmd_Argc()>1?Cmd_Argv(1):"";
    if(!Q_strcasecmp(a,"status")){status();return;}
    /* a macro's own steps (its script runs them) */
    if(!Q_strcasecmp(a,"begin") && Cmd_Argc()==3){run_begin(Cmd_Argv(2));return;}
    if(!Q_strcasecmp(a,"frames") && Cmd_Argc()==5){run_frames(Cmd_Argv(2),Cmd_Argv(3),Cmd_Argv(4));return;}
    if(!Q_strcasecmp(a,"end") && Cmd_Argc()==3){run_end(Cmd_Argv(2));return;}
    if(!Q_strcasecmp(a,"next") && Cmd_Argc()==4){run_next(Cmd_Argv(2),Cmd_Argv(3));return;}
    if(mode>=RUN_WAIT){
        if(!Q_strcasecmp(a,"stop") || !Q_strcasecmp(a,"off"))run_stop("dbg recorder stop");
        else Con_Printf("Recorder: a macro runs; %s or dbg recorder stop ends it.\n",record_key_name());
        return;
    }
    if(mode==PLAY_START || mode==PLAYING){
        Con_Printf("Recorder: playing back; %s stops it.\n",record_key_name());
        return;
    }
    if(!*a || !Q_strcasecmp(a,"on") || !strcmp(a,"1")){
        armed=1;Con_Printf("Recorder armed: %s starts and stops a recording, %s marks a benchmark segment (the settings "
                           "aw_recorder_key and aw_recorder_mark_key; dbg recorder off disarms).\n",record_key_name(),
                           Key_KeynumToString(mark_key()));return;
    }
    if(!Q_strcasecmp(a,"off") || !strcmp(a,"0")){
        if(mode!=IDLE)record_stop("disarmed");
        armed=0;macro.armed=0;Con_Printf("Recorder off.\n");return;
    }
    if(!Q_strcasecmp(a,"start")){armed=1;if(mode==IDLE)record_start();return;}
    if(!Q_strcasecmp(a,"stop")){if(mode!=IDLE)record_stop("dbg recorder stop");else Con_Printf("Recorder: not recording.\n");return;}
    if(!Q_strcasecmp(a,"play") && Cmd_Argc()==3){play_start(Cmd_Argv(2));return;}
    if(!Q_strcasecmp(a,"mark")){mark();return;}
    if(!Q_strcasecmp(a,"macro")){macro_command();return;}
    if(!Q_strcasecmp(a,"repeat")){repeat_command();return;}
    if(!Q_strcasecmp(a,"lines") && Cmd_Argc()<=3){
        if(Cmd_Argc()==3 && (!Q_strcasecmp(Cmd_Argv(2),"off") || !strcmp(Cmd_Argv(2),"0")))macro.lines_off=1;
        else if(Cmd_Argc()==3 && (!Q_strcasecmp(Cmd_Argv(2),"on") || !strcmp(Cmd_Argv(2),"1")))macro.lines_off=0;
        else if(Cmd_Argc()==3){Con_Printf("Usage: dbg recorder lines on/off\n");return;}
        Con_Printf("Recorder: a macro's console commands are %s.\n",macro.lines_off?"left out (lines off)":"kept as its steps (lines on)");
        return;
    }
    Con_Printf("Usage: dbg recorder [on/off / start / stop / mark / play FILE / status / macro [TYPE/]NAME [feature F] [what TEXT] / "
               "lines on/off / repeat [TYPE/]NAME [N | until CONDITION] [here] [max N]] (FILE: 001 = recordings/001.awr, last = "
               "the one saved last; mark or %s: a benchmark segment begins or ends; %s starts and stops)\n",
               Key_KeynumToString(mark_key()),record_key_name());
}
/* THE GAME-STATE RESET (aw_reset.h): New Game and dbg restartgame put the macro settings back as a fresh boot has
 * them (no macro armed, console commands kept), but leave a recording, a run and a repeat going (a macro may start a
 * new game as one of its steps; its recording's save holds the start) */
static void macro_reset(int new_game)
{
    (void)new_game;
    if(mode!=IDLE || rep.on)return;
    macro.armed=0;macro.lines_off=0;macro.name[0]=macro.feature[0]=macro.what[0]=macro.base[0]=0;macro.part=1;
}
static unsigned long macro_digest(void)
{
    int s[2];s[0]=macro.armed;s[1]=macro.lines_off;
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
static const char *stat_name(int kind,int index){return kind?AW_StatsSkillName(index):AW_StatsAttributeName(index);}
void AW_RecorderInit(void)
{
    Cmd_AddCommand("aw_recorder",command);
    /* THE KEYS: settings of the player's, kept with the key bindings (config.cfg), never put back by a New Game */
    Cvar_RegisterVariable(&record_key_setting);Cvar_RegisterVariable(&mark_key_setting);
    AW_ResetRegister("the macro recorder's settings",macro_reset,macro_digest);
    aw_macro_stat_name=stat_name;
}
int AW_RecorderActive(void){return mode!=IDLE;}
/* the world held: a macro recorded with the console open, a macro's run between its stretches (aw_ui.c) */
int AW_RecorderHolds(void){return mode==RUN_HOLD || (mode==RECORDING && macro.on && key_dest==key_console);}
/* aw_remote.c: 1 while a long recording's next part loads (A LONG RECORDING IN PARTS): a command file waits there,
 * unread, until the part's frame 0, so it is in the part as it ran; at most AW_MACRO_ROLL_WAIT seconds of frames */
int AW_RecorderWaits(void){return mode==REC_START && macro.rolling;}
const char *AW_RecorderSuffix(void)
{
    static char pass[40];
    if((mode==REC_START || mode==RECORDING) && macro.on && macro.part>1){
        snprintf(pass,sizeof(pass)," (RECORDING, part %d)",macro.part);return pass;}
    if(mode==REC_START || mode==RECORDING)return " (RECORDING)";
    if(mode>=RUN_WAIT && rep.on){snprintf(pass,sizeof(pass)," (PLAYBACK, pass %d/%d)",rep.pass,rep_total());return pass;}
    return mode==PLAY_START || mode==PLAYING || mode>=RUN_WAIT?" (PLAYBACK)":"";
}
/* THE MOUSE IN WINDOWS (in_amiga.c IN_AWMouseEvent, the one way every move comes in): set while recording or playing
 * back, NULL otherwise (normal play: one pointer test a move). A recording keeps each move of a kept frame with the
 * number of the frame's key events before it, so a playback gives the moves and the keys in their order; the live
 * mouse's moves are not the playback's. In play the view is the recorded one either way (AW_RecorderMove). */
static int recorder_mouse(int dx,int dy)
{
    if(injecting)return 0;   /* a played move: through the game's own path */
    if(mode!=RECORDING)return 1;
    if(!cur_open || (macro.on && key_dest==key_console))return 0;   /* the console's pointer is not in a macro */
    if(cur.mice<AW_MACRO_MICE){
        cur.mouse[cur.mice][0]=(short)cur.keys;cur.mouse[cur.mice][1]=(short)dx;cur.mouse[cur.mice][2]=(short)dy;
        cur.mice++;cur.flags|=F_MOUSE;
    }else dropped_mice++;
    return 0;
}
void AW_RecorderFrame(void)
{
    unsigned dt;
    aw_recorder_mouse=mode==RECORDING || mode==PLAYING || mode>=RUN_HOLD?recorder_mouse:NULL;
    if(mode==IDLE)return;
    if(mode>=RUN_WAIT){run_frame();return;}
    if(mode==REC_START || mode==PLAY_START){
        if(!ready()){
            /* A PART THAT NEVER COMES INTO PLAY (aw_macro_rules.h AW_MACRO_ROLL_WAIT): given up, so the keys and a
             * waiting command file are the game's again */
            if(mode==REC_START && macro.rolling && (macro.waited+=host_frametime)>=AW_MACRO_ROLL_WAIT){
                char what[160];
                snprintf(what,sizeof(what),"it was not in play within %d s of frames of its save's load (%s)",
                         (int)AW_MACRO_ROLL_WAIT,not_ready_why());
                part_abandon(what);
            }
            return;
        }
        /* frame 0: the same buttons, keys and random rolls for the recording and its replay */
        IN_AWClearButtons();Key_ClearStates();seed_streams();
        frames=0;game_time=0;next_check=0;cur_open=0;
        start_world_clock();      /* the animation from the recorded frames, its picks afresh after the seed */
        mode=mode==REC_START?RECORDING:PLAYING;
        seg_last=Sys_FloatTime();seg_rec=0;
        if(mode==RECORDING && macro.on)macro_begins();
        Con_Printf("Recorder: %s from frame 0 in %s.\n",mode==RECORDING?"recording":"playing back",AW_SceneName());
        if(mode==RECORDING && macro.on && macro.part>1)
            Con_Printf("Recorder: part %d of the recording %s records as %s.\n",macro.part,macro.base,macro.name);
        macro.rolling=0;
    }
    if(mode==RECORDING){
        if(cur_open){
            if(macro.on && key_dest==key_console)leave_out();   /* the console held this frame: not in the macro */
            else if(!commit()){record_stop("the recording's memory is full");return;}
            else world_time+=cur.dt/FRAME_UNIT;   /* the frame kept: the world's clock goes on by its length */
        }
        /* A LONG RECORDING IN PARTS: a full part ends at the first frame in play (a load starts the next part, which a
         * window or the console open over the game would not survive); until then it keeps what comes */
        if(macro.on){
            const char *why=macro.full?"its memory is full":
                AW_MacroPartFull(macro.commands,macro.cost,game_time,(unsigned long)HEAD_BYTES+AW_MACRO_PLACE_BYTES+
                                 save_bytes+used+(unsigned long)check_count*check_size);
            if(*why){
                if(!frames && !macro.commands){   /* full before it kept anything: a roll would make no progress */
                    char what[160];
                    snprintf(what,sizeof(what),"it was full at its frame 0 (%s)",why);
                    part_abandon(what);return;}
                if(ready()){next_part(why);return;}
                if(!macro.said_full){
                    macro.said_full=1;
                    Con_Printf("Recorder: part %d, %s, is full (%s); it is saved, and the recording goes on in the next "
                               "part, once the game is in play (the console or the window closed).\n",macro.part,
                               macro.name,why);
                    say("Part full: close the window to go on",8);
                }
            }
        }
        if(game_time>=next_check){
            if(!add_check()){record_stop("no room for more checkpoints");return;}
            next_check+=CHECK_EVERY;
        }
        /* the length kept in the recording's unit, and used as kept, so the replay runs the same frame */
        dt=(unsigned)(host_frametime*FRAME_UNIT+0.5);if(dt<1)dt=1;if(dt>65535)dt=65535;
        host_frametime=dt/FRAME_UNIT;game_time+=host_frametime;
        cur_clear(dt);cur_open=1;
        if(macro.carry)carry_in();
        frame_seed(frames);       /* this frame's rolls: from the seed and its number */
        return;
    }
    if(seg.count){   /* the frame played last, as long as it took here (from its start to this one's) */
        double now=Sys_FloatTime();
        if(frames>0)AW_SegFrame(&seg,(uint32_t)(frames-1),seg_rec,(float)(now-seg_last),diverged>=0);
        seg_last=now;
    }
    while(check_next<check_count && check_frame(check_next)<frames)check_next++;
    if(check_next<check_count && check_frame(check_next)==frames)compare(check_next++);
    if(frames>=frame_count){play_end();return;}
    if(!read_frame()){Con_Printf("Recorder: frame %lu of the recording is damaged.\n",frames);play_end();return;}
    frame_seed(frames);           /* the same rolls as the recorded frame */
    host_frametime=cur.dt/FRAME_UNIT;game_time+=host_frametime;frames++;
    seg_rec=(float)host_frametime;
    world_time+=world_last;world_last=host_frametime;   /* the clock: the frames played before this one */
}
void AW_RecorderInput(void)
{
    int i,m=0;
    if(mode!=PLAYING && mode!=RUN_PLAY)return;
    injecting=1;
    for(i=0;i<=cur.keys;i++){   /* the mouse's moves before key event I, then the key */
        for(;m<cur.mice && cur.mouse[m][0]==i;m++)IN_AWMouseEvent(cur.mouse[m][1],cur.mouse[m][2]);
        if(i<cur.keys)Key_Event(cur.key[i][0],cur.key[i][1]?true:false);
    }
    injecting=0;
    if(cur.line)Cbuf_AddText(cur.text);
}
/* GAME-RECORDER-HOTKEY-DIALOGUE-61: while armed or running, the recorder's key (THE KEYS: F7, aw_recorder_key) is
 * the recorder's in every key destination (play, a window such as the dialogue with its Find field, the menu, the
 * console): it never reaches the window under it. A recording starts only in play (its starting save loads at once,
 * which a window open over the game would not survive); in a window the key says so and is still taken. Stopping
 * works everywhere. RECORDER-CTRL-R-TOGGLES-SNEAK-77: no modifier is looked at or taken, so Ctrl is the game's. */
int AW_RecorderKey(int key,int down)
{
    int state,act;char text[64];
    if(injecting)return 0;
    if(!armed && mode==IDLE){keys_taken=0;return 0;}
    state=mode==PLAY_START || mode==PLAYING || mode>=RUN_WAIT?AW_MACRO_KEYS_PLAYING:
          mode==REC_START || mode==RECORDING?AW_MACRO_KEYS_RECORDING:AW_MACRO_KEYS_ARMED;
    act=AW_MacroKeyAction(key,down,record_key(),mark_key(),state,&keys_taken);
    if(act==AW_MACRO_KEY_TOGGLE){
        const char *key_name=record_key_name();
        if(mode==IDLE){
            if(key_dest==key_game)record_start();
            else{Con_Printf("Recorder: close the window (or the console) first; %s records from play.\n",key_name);
                 snprintf(text,sizeof(text),"%s: close the window first",key_name);say(text,5);}
        }
        else if(mode==REC_START || mode==RECORDING)record_stop(key_name);
        else if(mode>=RUN_WAIT)run_stop(key_name);
        else{Con_Printf("Recorder: playback stopped with %s.\n",key_name);play_end();}
        return 1;
    }
    /* SLICE 2: while a recording runs the mark key marks a benchmark segment, in every key destination; never
     * recorded */
    if(act==AW_MACRO_KEY_MARK){mark();return 1;}
    if(act==AW_MACRO_KEY_TAKE)return 1;
    if(mode==REC_START && macro.rolling)return 1;   /* a long recording's next part loads: no key until its frame 0 */
    if(mode==RECORDING && cur_open){
        if(macro.on){   /* a macro: the console is not in the recording (its keys, the keys typed in it) */
            if(key=='`' || key=='~' || key==K_F10 || (down && key_dest==key_console))return 0;
            if(down)macro.down[(key&255)>>3]|=(unsigned char)(1<<(key&7));
            else if(!(macro.down[(key&255)>>3]&(1<<(key&7))))return 0;   /* its press was not kept */
            else macro.down[(key&255)>>3]&=(unsigned char)~(1<<(key&7));
        }
        if(cur.keys<EVENTS_MAX){cur.key[cur.keys][0]=(unsigned char)key;cur.key[cur.keys][1]=(unsigned char)(down?1:0);cur.keys++;cur.flags|=F_KEYS;}
        else dropped_keys++;
    }
    return 0;
}
void AW_RecorderLine(const char *text)
{
    const char *p=text,*e;int n;char one[LINE_MAX+1];
    if(mode!=RECORDING || !cur_open)return;
    if(macro.on){if(!AW_ExecActive())keep_step(text);return;}   /* a macro: a step (a script's lines are its own) */
    while(*p){
        e=strchr(p,'\n');n=e?(int)(e-p)+1:(int)strlen(p);
        if(n>LINE_MAX){dropped_lines++;p+=n;continue;}
        memcpy(one,p,n);one[n]=0;p+=n;
        if(strstr(one,"recorder"))continue;     /* the recorder's own commands are not replayed */
        if(cur.line+n+1>LINE_MAX){dropped_lines++;continue;}
        memcpy(cur.text+cur.line,one,n);cur.line+=n;
        if(cur.text[cur.line-1]!='\n')cur.text[cur.line++]='\n';
        cur.text[cur.line]=0;
        cur.flags|=F_LINE;
    }
}
/* the console's Enter (keys.c): a macro recording keeps the command as its step */
void AW_RecorderTyped(const char *text)
{
    if(mode==RECORDING && macro.on)keep_step(text);
}
void AW_RecorderMove(usercmd_t *cmd)
{
    int i;
    if(mode==RECORDING && cur_open){
        cur.move[0]=move_code(cmd->forwardmove);cur.move[1]=move_code(cmd->sidemove);cur.move[2]=move_code(cmd->upmove);
        for(i=0;i<3;i++)cur.angle[i]=angle_code(cl.viewangles[i]);
        cur.flags|=F_MOVE;
    }else if(mode==RUN_HOLD){   /* held: no move, the view where the last stretch left it */
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        for(i=0;i<3;i++)cl.viewangles[i]=run.angles[i];
        return;
    }else if((mode!=PLAYING && mode!=RUN_PLAY) || !(cur.flags&F_MOVE))return;
    /* the kept values, so the recording and its replay send the same */
    cmd->forwardmove=cur.move[0];cmd->sidemove=cur.move[1];cmd->upmove=cur.move[2];
    for(i=0;i<3;i++)cl.viewangles[i]=angle_value(cur.angle[i],i==YAW);
    if(mode==RUN_PLAY)for(i=0;i<3;i++)run.angles[i]=cl.viewangles[i];
}
/* the characters one line holds on this screen (8 pixels each, 4 of margin either side) */
static int line_chars(void){int n=((int)vid.width-8)/8;return n<1?1:n>95?95:n;}
/* the message's lines: a message wider than the screen goes on two (GAME-RECORDER-FIGHT-SEED-61 side finding: the
 * divergence line ran past the right edge and its end was drawn over its own start, one row lower) */
static int message_lines(void)
{
    if(!(realtime<message_until && message[0]))return 0;
    return (int)strlen(message)>line_chars()?2:1;
}
/* the version line while armed or running (10 pixels), and the saved file or the result for a few seconds (10 or 20 more) */
int AW_RecorderLineShown(void)
{
    if(key_dest==key_console)return 0;
    return (mode!=IDLE || armed?10:0)+10*message_lines();
}
/* one line of at most line_chars() characters, never past the screen's right edge */
static void draw_line(int y,const char *s)
{
    char text[96];int n=line_chars(),w;
    copy_text(text,s,sizeof(text));
    if((int)strlen(text)>n)text[n]=0;
    w=(int)strlen(text)*8+8;if(w>(int)vid.width)w=vid.width;
    Draw_Fill(0,y,w,10,255);Draw_String(4,y+1,text);
}
void AW_RecorderDraw(void)
{
    char text[128];int y=0,n,lines,cut;   /* (the version line and the recorder's longest suffix) */
    if(!vid.buffer || !AW_RecorderLineShown())return;
    if(mode!=IDLE)snprintf(text,sizeof(text),"AmiWind v" AMIWIND_VERSION "%s",AW_RecorderSuffix());
    else if(armed && macro.armed)snprintf(text,sizeof(text),"AmiWind v" AMIWIND_VERSION " - %s: record macro %s",
                                          record_key_name(),macro.name);
    else if(armed)snprintf(text,sizeof(text),"AmiWind v" AMIWIND_VERSION " - %s: record",record_key_name());
    else text[0]=0;
    if(text[0]){draw_line(0,text);y=10;}
    if((lines=message_lines())==1)draw_line(y,message);
    else if(lines==2){
        /* the break at the last space that fits */
        n=line_chars();
        for(cut=n;cut>0 && message[cut]!=' ';cut--);
        if(cut<=0)cut=n;
        memcpy(text,message,cut);text[cut]=0;draw_line(y,text);
        draw_line(y+10,message+cut+(message[cut]==' '));
    }
    scr_copyeverything=1;
}
