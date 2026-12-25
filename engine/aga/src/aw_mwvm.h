/* SPDX-License-Identifier: GPL-2.0-or-later
 * The interpreter of the compiled game scripts (docs/MWSCRIPT_BYTECODE.md, tools/mwscript/).
 *
 * Pure C: no engine headers; one allocation, its tables, at the load, none while running. Everything it
 * needs from the game goes through the host table
 * (aw_mwhost.c in the engine, stubs in the native tests). Four tables: instances (the placed objects and the
 * global scripts that run), their local values, a parking store that keeps an object's values while its map is
 * not loaded, and the parked values. */
#ifndef AW_MWVM_H
#define AW_MWVM_H
#include <stdint.h>

/* THE TABLES ARE SIZED BY THE BUILD (EXPANSION-SCRIPT-LIMITS-66; MWVM-INSTANCES-256-66, MWVM-PARKING-STORE-SMALL-66):
 * the file's CONF carries the counts the builder made from the whole game (tools/mwscript/plan.py: the busiest map's
 * scripted placements with the global scripts for the instances, every object whose script has values for the parking
 * store, both expansions included), and AW_MwvmLoad allocates exactly that. OpenMW keeps a reference's locals with the
 * reference and its local scripts in a list with no bound (apps/openmw/mwworld/refdata.hpp:48, localscripts.cpp:96-132);
 * here a count past the plan is reported to the host (full) and counted (stats), never a silent drop.
 * History: 256 instances, 4,096 values, 512 then 2,816 parked objects (CELL-CHANGES-59 slice 5: the base game's 2,115
 * references with locals and 7,388 values; SAVE-ITEM-SCRIPT-LOCALS-66: +512 held items), 9,216 parked values; the
 * Uvirith's Grave frame has 276 scripted placements and Raven Rock 350, so a map lost scripts past 256, and the whole
 * game's 3,496 objects with 10,499 values did not fit the store. An older file without the counts gets these: */
#define AW_MWVM_INSTANCES_DEFAULT 256
#define AW_MWVM_CELLS_DEFAULT 4096
#define AW_MWVM_PARKED_DEFAULT 2816
#define AW_MWVM_PARK_CELLS_DEFAULT 9216
/* the most a file may plan (the builder refuses more, tools/mwscript/plan.py ENGINE_MAX_*; the parked store's
 * offsets and the hash's indexes are 16 bits, an instance's memo on an object row is 16 bits) */
#define AW_MWVM_INSTANCES_MAX 4096
#define AW_MWVM_CELLS_MAX 65535
#define AW_MWVM_PARKED_MAX 32768
#define AW_MWVM_PARK_CELLS_MAX 65535
#define AW_MWVM_STACK 32
#define AW_MWVM_STRINGS 8192       /* NOTYET names logged once each */
#define AW_MWVM_SELF (-2)
#define AW_MWVM_PLAYER (-1)
#define AW_MWVM_CALL_READ 2      /* the host's call() answered a read: nothing changed */

typedef union {int32_t i;float f;} aw_mwcell_t;

/* How a sound is started (host sound()). */
enum {AW_MWSND_2D, AW_MWSND_3D, AW_MWSND_LOOP, AW_MWSND_STOP};

typedef struct {
    /* TARGET: AW_MWVM_SELF (the instance's own object), AW_MWVM_PLAYER, or an object table index. */
    void (*sound)(int instance,int target,int sound,int how,float volume,float pitch);
    int (*sound_playing)(int instance,int target,int sound);
    void (*say)(int instance,int target,int voice,int text);
    int (*say_done)(int instance,int target);
    void (*music)(int music);
    float (*distance)(int instance,int target);            /* game units (the engine's units times 4) */
    int (*menu_mode)(void);
    int32_t (*query)(int instance,int query,int operand);
    int32_t (*journal_get)(int topic);
    void (*journal_set)(int topic,int32_t index,int advance);
    void (*notyet)(int name_string,int script_name_string); /* called once per function name */
    void (*warn)(const char *what,int script_name_string);   /* once per script and kind */
    /* object state (AWM_ENABLE .. AWM_GETLOCKED as OP): Enable/Disable/Unlock/Lock VALUE (-1: the level it had)
     * return 0; GetDisabled 1/0, GetLocked the level (0 unlocked) */
    int32_t (*object)(int instance,int target,int op,int32_t value);
    /* MessageBox: TEXT a string index, NUMBERS its NUMBER values in order, BUTTONS COUNT string indexes (big-endian
     * u16 each, as in the code); button() returns the button the player chose once, then -1 until the next choice */
    void (*message)(int instance,int text,const float *numbers,int number,const unsigned char *buttons,int count);
    int (*button)(int instance);
    /* the actor record (aw_actorstate.h; v0.0.54): VERB AWM_VERB_* on STAT AWA_* (GET and RATIO return the value,
     * a whole number for the whole stats, else a fraction; SET, MOD, MODCURRENT take VALUE); ITEM: verb 0 count,
     * 1 add, 2 remove COUNT of AITM row ITEM; SPELL: verb 0 has, 1 add, 2 remove ASPT row SPELL; COMBAT: verb 0
     * StartCombat against OTHER (an object, or AW_MWVM_PLAYER), 1 StopCombat; DEAD_COUNT: deaths of ACTB row ACTOR */
    aw_mwcell_t (*actor)(int instance,int target,int verb,int stat,aw_mwcell_t value);
    int32_t (*item)(int instance,int target,int verb,int item,int32_t count);
    int32_t (*spell)(int instance,int target,int verb,int spell);
    void (*combat)(int instance,int target,int verb,int other);
    int32_t (*dead_count)(int actor);
    /* AIWander: COUNT (3..13) whole numbers in the script's order: range, duration, time, then the rest */
    void (*wander)(int instance,int target,const int32_t *values,int count);
    /* The import route (v0.0.54): a function the compiler marks "not yet" (NOTYET), by its number
     * (tools/mwscript/functions.py FUNCTION_NUMBERS), with its numbers in the script's order and its strings (COUNT
     * big-endian u16 string indexes; a reference's id first when it had one). Return 1 with RESULT set when the
     * engine carries it out; AW_MWVM_CALL_READ when it only read state (an answer, nothing changed: the quiet rule
     * may let the script sleep); 0 leaves it "not yet" (logged once, 0 read). May be NULL. A function the compiler
     * marks carried by the host (tools/mwscript/functions.py HOST) comes with its reference as TARGET instead. */
    int (*call)(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                const unsigned char *strings,int nstrings,aw_mwcell_t *result);
    /* GetPCCell: the player's cell: 1 outdoors (X, Y the grid cell), 2 in a room (X its stable number), 0 none */
    int (*player_cell)(int *x,int *y);
    /* GetPos: axis AXIS (0 x, 1 y, 2 z) of the target's position, game units */
    float (*position)(int instance,int target,int axis);
    /* PositionCell of the player (a PMOV row): KIND AWM_MOVE_OUTDOORS (AT the original's coordinates) or
     * AWM_MOVE_ROOM (MAP the room map's name, a string index; AT its own units, as a door's arrival), YAW degrees.
     * Returns 1 when the move starts. */
    int (*player_move)(int instance,int kind,int map,const float *at,float yaw);
    /* GetCurrentAIPackage (VERB 0: OpenMW's package numbers, -1 none) and GetAIPackageDone (VERB 1: 1 or 0) of the
     * target actor */
    int32_t (*ai_package)(int instance,int target,int verb);
    /* EXPANSION-SCRIPT-LIMITS-66: a table the build planned is full (TABLE its name; PLANNED its size, USED what it
     * holds): the engine stops with a clear message at a map change (the plan was wrong) or refuses a console's start;
     * NULL (the tests): warn() once per table, the stats count every refusal. May be NULL. */
    void (*full)(const char *table,int planned,int used);
} aw_mwvm_host_t;

typedef struct {
    uint16_t script,flags;          /* flags: AWI_* */
    uint32_t reference;             /* 0 for a global script */
    int entity;                     /* the object's edict number, -1 none */
    float origin[3];                /* engine units, for the activation range */
    int locals;                     /* first cell in the pool */
    uint32_t generation;            /* the state generation of its last run */
    float last_run;                 /* the interpreter clock of its last run (GetSecondsPassed) */
    float say_until;                /* (host use) */
    int actor_row;uint32_t actor_row_ref;   /* (host use: the actor record row of its object, found once by reference) */
} aw_mwvm_instance_t;

#define AWI_USED 1
#define AWI_GLOBAL 2       /* a global script (StartScript or a start script) */
#define AWI_RUNNING 4      /* a global script that runs (StopScript clears it, its values stay) */
#define AWI_QUIET 8        /* its last run changed nothing and called nothing */
#define AWI_CELLCHANGED 16 /* CellChanged is true on its next run */
#define AWI_INTERIOR 32    /* in a room: active while the room is loaded */
#define AWI_ACTIVE 64      /* within the activation range this frame */
#define AWI_ACTIVATED 128  /* the player used its object and the script took the use: OnActivate reads 1 once */
/* CAPTAIN-EXIT-DOOR-DEAD-AFTER-REENTRY-66: the script read OnActivate since its own Activate (OpenMW 0.51
 * mwworld/refdata.cpp Flag_SuppressActivate: OnActivate sets it, the script's Activate clears it): only then is the
 * player's use the script's. A script that returns before its OnActivate line (the census doors' "done" check) gives
 * the object its own use back. */
#define AWI_TAKES_USE 256

typedef struct {
    unsigned long frames,runs,skipped_quiet,skipped_far,deferred,ops,max_ops_frame,aborted,notyet_calls,host_calls;
    unsigned long dialogue_runs;    /* dialogue result scripts run (AW_MwvmRunDialogue) */
    /* MWSCRIPT-TICK-SHARE-66: seconds in AW_MwvmTick (the interpreter with its calls) and in the host's function
     * calls (the import route); 0 without a clock */
    double tick_time,host_time;
    /* EXPANSION-SCRIPT-LIMITS-66: refusals of each table the build planned (every one is also told to the host) */
    unsigned long full_instances,full_cells,full_parked,full_park_cells;
    unsigned long forced_rolls;     /* DBG-DBATTACK-67: Random calls a debug command made sure (AW_MwvmForceRandom) */
    unsigned long main_rolls;       /* MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69: Main's rolls of Random100 (AW_MwvmMainRoll) */
    unsigned long cell_steps;       /* MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: outdoor grid steps that raised CellChanged */
} aw_mwvm_stats_t;
/* DBG-DBATTACK-67: SCRIPT's Random gives its lowest number (0) while set, so its roll succeeds; -1 ends it. A debug
 * command's guarantee (dbg dbattack: Tribunal's dbAttackScript attacks on that one rest), never set by the game. */
void AW_MwvmForceRandom(int script);
int AW_MwvmForcedRandom(void);
/* the clock the two times use (seconds; the host sets it, NULL: not timed) */
extern double (*aw_mwvm_clock)(void);
/* DBG-GAME-EVENT-LINES-73 (aw_events.h): a script's set changed GLOBAL from BEFORE to AFTER (the cell's bits: a float
 * global's float), SCRIPT_NAME the setting script's name string; NULL while dbg events is off (the native tests). The
 * host's own sets (AW_MwvmGlobalSetBits: the clock, a load) are not script sets and are not told. */
extern void (*aw_mwvm_global_changed)(int global,int32_t before,int32_t after,int script_name);
/* The import route's counters: NOTYET calls run per function number (AWM_FUNCTIONS of them), and the string index
 * of each function's name (-1: no script calls it). */
unsigned long AW_MwvmFunctionCalls(int function);
int AW_MwvmFunctionName(int function);

/* Load the resident part of an AWMS1 file (DATA, BYTES: at least its resident bytes; the whole file works too).
 * Returns 1, or 0 with nothing loaded (bad magic, version, sizes). The buffer must outlive the interpreter. */
int AW_MwvmLoad(const unsigned char *data,unsigned long bytes,const aw_mwvm_host_t *host);
void AW_MwvmReset(void);
void AW_MwvmSeed(unsigned long seed);   /* Random's generator (the gameplay recorder's frame 0; 0 = the load's value) */
/* Random's starting value at every load (REST-CUT-TOO-OFTEN-67): the boot seed once at boot (sys_amiga.c), a
 * recording's while the recorder runs (0 gives the boot's back); neither set: the fixed 0x2545F491 */
void AW_MwvmBootSeed(unsigned long seed);
void AW_MwvmStartSeed(unsigned long seed);
int AW_MwvmLoaded(void);
/* REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70: the load generation, counted up at every load of a file (whatever its outcome:
 * the first one at a game's first script tick, a New Game's load again) and every reset. A reader that keeps what it
 * read from the resident tables (a region's sound list) reads again when it moves: one compare, never a table walk.
 * Kept outside the tables' block, so it never goes back to a value seen before. */
unsigned long AW_MwvmLoadGeneration(void);
/* Table access for the host. */
int AW_MwvmScriptCount(void);
int AW_MwvmScriptFlags(int script);
int AW_MwvmScriptName(int script);                       /* string index */
int AW_MwvmRunTopic(void);                               /* the running run's last journal topic, -1 none */
int AW_MwvmScriptFarTrigger(int script);                 /* game units of a far event's distance check, 0 none */
/* 1 mapped; NEAR/FAR: hearing distances in game units */
int AW_MwvmSound(int sound,unsigned char hash[8],int *centis,int *volume,int *near_units,int *far_units);
int AW_MwvmSoundAmbience(int sound);                     /* 1: a mapped dungeon ambience (flags 1|2) */
/* WEATHER-SOUNDS-MISSING-68: the SNDS row of a weather's sound (WSND, resident; tools/mwscript/weathersound.py): COLUMN 0
 * its ambient loop, 1 its rain loop, 2..5 its four thunders (aw_weather.h AW_WEATHER_SOUND_*); -1 none (no such sound,
 * no converted file, an older file without the section) */
int AW_MwvmWeatherSound(int weather,int column);
/* REGION-AMBIENT-SOUNDS-SILENT-70: the rows of a region's random sound list (RSND, resident; tools/mwscript/
 * regionsound.py): the count of REGION's rows (the region catalogue's index) and the first one in FIRST, 0 none; a
 * row's SNDS row (-1 none: no converted file, an older file) and its CHANCE (0..100), in the record's order */
int AW_MwvmRegionSounds(int region,int *first);
int AW_MwvmRegionSound(int row,int *chance);
int AW_MwvmVoice(int voice,unsigned char hash[8],int *centis);                               /* 1 mapped */
int AW_MwvmMusic(int music);                             /* track number, -1 none */
/* v0.0.68 (MW-CONSOLE-COMMANDS-62): the rows the console finds a typed sound or music file in, and each row's name
 * (a string index, -1 past the rows) */
int AW_MwvmSoundCount(void);
int AW_MwvmSoundName(int sound);
int AW_MwvmMusicCount(void);
int AW_MwvmMusicName(int music);
uint32_t AW_MwvmObjectReference(int object);             /* 0: not placed once */
int AW_MwvmObjectCount(void);
int AW_MwvmObjectId(int object);                         /* string index of its id, -1 none */
int AW_MwvmObjectScript(int object);                     /* its own script, AWM_NONE (0xFFFF) none */
int AW_MwvmTopicName(int topic);                         /* string index */
int AW_MwvmTopicCount(void);
/* The actor table row (ACTB) an object names (the resident OACT section), 0xFFFF none. */
int AW_MwvmObjectActor(int object);
/* The engine changed state the scripts read (an actor was hit or died): quiet scripts run again. */
void AW_MwvmStateChanged(void);
/* One instance's own state changed (a sound it started ended): it runs again on the next frame. */
void AW_MwvmWake(int instance);
void AW_MwvmConfig(uint32_t *range_units,int *ops_frame,int *ops_run);
/* Section offsets in the file (BIND and STRS stay on disk): offset, rows; 0 if absent. */
int AW_MwvmSection(const char tag[4],uint32_t *offset,uint32_t *rows,uint32_t *bytes);

/* Map changes: every attached object is parked (its values kept), then the host attaches the new map's objects. */
void AW_MwvmBeginMap(void);
/* MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: the player's outdoor grid step, the original's rule as OpenMW 0.51 keeps it
 * (mwworld/scene.cpp getNewGridCenter and playerMoved: outdoors the loaded grid follows the player with a margin, and
 * its change raises the cell change in changeCellGrid; engine.cpp clears it after that frame's scripts). The host
 * passes the player's position in the original's game units (x, y) once a frame before AW_MwvmTick, or NULL in a room
 * or with no outdoor position. The grid's centre is the cell the player stood in when it was set; it stays while the
 * player is at most AW_MWVM_GRID_KEEP game units from that cell's middle on both axes (half a cell plus OpenMW's
 * mCellLoadingThreshold, 1,024), else it becomes the cell under the player and CellChanged is raised (1 returned). A
 * room (NULL), a load's reset (AW_MwvmLocalsReset) and a new game (AW_MwvmNewGame) drop the centre: the next outdoor
 * position sets it without raising, since a door, a travel, a teleport and a new game raise it through the map's
 * attach and a load raises none. CellStep raises CellChanged for one run on every attached object's instance and every
 * running global script (a carried item's included), as every script running in the original's next frame reads it;
 * the count raised. */
#define AW_MWVM_CELL_UNITS 8192        /* an outdoor cell's side in game units */
#define AW_MWVM_GRID_KEEP 5120.0f      /* 8192 / 2 + 1024: the centre's margin in game units (1,280 engine units) */
int AW_MwvmPlayerGrid(const float at[2]);
int AW_MwvmCellStep(void);
int AW_MwvmAttach(uint32_t reference,int script,int bind_flags,int entity,const float origin[3]);
/* A script the host holds is neither attached nor started (CENSUS-INTRO-SCRIPTS-62: the census office's scripts while
 * aw_census_legacy chooses the old hand-written path); at most AW_MWVM_HELD_SCRIPTS. */
#define AW_MWVM_HELD_SCRIPTS 16
int AW_MwvmScriptHold(int script,int hold);
/* OnPCAdd (CENSUS-INTRO-SCRIPTS-62): the PADD row of a carried item (the FNV-1a of its folded id), and the item's
 * arrival in the player's inventory (the taken placement REFERENCE's instance, else the carried instance). */
int AW_MwvmPcAddRow(uint32_t hash,int *script,int *slot);
int AW_MwvmPcAdd(uint32_t reference,int script,int slot);
/* MWSCRIPT-UNPLACED-ATTACH-62 (OpenMW 0.51: the scripts of the items in the player's inventory run; the actor a
 * levelled list gives runs its record's script). Every carried item that names a script has a PADD row; its slot is
 * AW_MWVM_NO_SLOT when the script has no OnPCAdd local (PcAdd then only starts the carried instance). CarriedStop: the
 * last one left the inventory (1 stopped). ScriptAttached: 1 when an object of the loaded map runs SCRIPT. Levelled-
 * Script: the LACT row of an actor record (the FNV-1a of its folded id), 1 found. */
#define AW_MWVM_NO_SLOT 0xFF
int AW_MwvmCarriedStop(int script);
/* SCRIPTED-ITEMS-IN-PLAY-70: the local SLOT of SCRIPT's carried run (the instance PcAdd starts for a carried item with no
 * placement of its own, a book that was given or bought): read into *OUT (when not NULL), then, with SET, written with
 * BITS. 1 when that instance exists (it is not made here); 0 otherwise, nothing read or written. */
int AW_MwvmCarriedLocal(int script,int slot,aw_mwcell_t *out,int set,uint32_t bits);
int AW_MwvmScriptAttached(int script);
int AW_MwvmLevelledScript(uint32_t hash,int *script);
int AW_MwvmScriptHeld(int script);
void AW_MwvmSetOrigin(int instance,const float origin[3]);
/* An attached object left the loaded map (PositionCell elsewhere): its values parked, it runs no more here (1 found). */
int AW_MwvmDetach(uint32_t reference);
/* The entity block of reference REF (its "aw_ref" key) in a map's entity TEXT of LENGTH bytes: its '{', *BLOCK the
 * bytes up to and with its '}'; NULL when none. */
const char *AW_MwvmEntityBlock(const char *text,unsigned long length,uint32_t ref,unsigned long *block);
aw_mwvm_instance_t *AW_MwvmInstance(int instance);
int AW_MwvmInstanceCount(void);
/* The player uses the object REFERENCE (CAPTAIN-EXIT-DOOR-DEAD-AFTER-REENTRY-66, the original's rule as OpenMW 0.51
 * keeps it, mwworld/refdata.cpp activate): 1 when its attached script takes the use (it read OnActivate since its
 * own Activate): OnActivate reads 1 on its next run and the object does nothing by itself; 0: the object's own use. */
int AW_MwvmUse(uint32_t reference);
/* MW-CONSOLE-COMMANDS-62 (v0.0.68, family 7): the interpreter's own opcodes typed on the console, read by the rules a
 * script line follows (aw_mwvm.c AWM_RANDOM, AWM_SECONDS, AWM_CELLCHANGED, AWM_ONACTIVATE). Random: a whole number below
 * N from the game's one generator (0 when N < 1), the next roll of the same sequence the scripts take; the seconds of
 * the interpreter's last frame (OpenMW 0.51 OpGetSecondsPassed reads the frame's time); CellChanged and OnActivate of
 * REFERENCE's own attached script, never the console's scratch instance (-1: it has none here). OnActivate as the
 * opcode reads it: 1 once after the player's use, and the object's next use goes to that script (OpenMW 0.51
 * mwworld/refdata.cpp onActivate sets Flag_SuppressActivate on any reference it is read on); its Activate gives it back. */
float AW_MwvmRandom(int32_t n);
/* MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69: the first step of the game's global script Main, "if ( MenuMode == 0 ) Set
 * Random100 to Random, 101" (Morrowind.esm), for the global GLOBAL (the host finds Random100 by its name): unless the
 * host's MenuMode reads 1, GLOBAL takes the next roll below LIMIT of the scripts' own generator (the Random a script line
 * takes), stored by the global's type as a script's Set stores it. The write moves no state generation: a frame's roll
 * wakes no quiet script (a reader runs every frame only when it is VOLATILE). The roll, or -1 when nothing was rolled (a
 * menu open, no such global, no file loaded). */
int AW_MwvmMainRoll(int global,int32_t limit);
float AW_MwvmFrameSeconds(void);
int AW_MwvmCellChanged(uint32_t reference);
int AW_MwvmOnActivate(uint32_t reference);
/* Start scripts and StartScript. A stopped or new global script starts running; its first run reads CellChanged 1
 * only when the player's cell changed in this frame (a map's attach, an outdoor grid step, a new game, before the end of
 * this frame's AW_MwvmTick), as the original's one flag for the frame reads (MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76;
 * the StartScript line of a script or a dialogue answer and AW_MwvmGlobalScriptSet follow the same rule). */
void AW_MwvmStartScript(int script);
/* a dialogue result script (_dlg_N) once on the speaker (its reference and script; -1 none); 1 ran */
int AW_MwvmRunDialogue(int script,uint32_t reference,int speaker);
/* a console line's target as an instance (no script run; see aw_mwvm.c), -1 none; given back at once */
int AW_MwvmScratch(uint32_t reference,int entity);
void AW_MwvmScratchEnd(int instance);
/* the DRSC key of a result text (32-bit FNV-1a) and its row (on disk, read through READ): see aw_mwvm.c */
uint32_t AW_MwvmTextHash(const char *text,int length);
int AW_MwvmFindDialogue(int (*read)(void *user,uint32_t offset,void *out,uint32_t bytes),void *user,uint32_t hash,
                        int length,int speaker,int *row_speaker,int *broken);
/* MWSCRIPT-RESULT-LONG-FRAME-62: the sparse index of the DRSC rows (every AW_DRSC_BLOCK-th row's key), built once
 * from disk when a talk opens; the search then reads only one block of rows. The rows of a section at OFFSET with
 * ROWS rows (the search the two above use; INDEX NULL: the whole section binary-searched on disk). */
#define AW_DRSC_BLOCK 64
#define AW_DRSC_INDEX 512
typedef struct {uint32_t hash[AW_DRSC_INDEX];uint16_t length[AW_DRSC_INDEX];int count;} aw_drsc_index_t;
int AW_MwvmDialogueIndex(int (*read)(void *user,uint32_t offset,void *out,uint32_t bytes),void *user);
int AW_MwvmDialogueIndexBuild(int (*read)(void *user,uint32_t offset,void *out,uint32_t bytes),void *user,
                              uint32_t offset,uint32_t rows,aw_drsc_index_t *index);
int AW_MwvmFindDialogueRows(int (*read)(void *user,uint32_t offset,void *out,uint32_t bytes),void *user,
                            uint32_t offset,uint32_t rows,const aw_drsc_index_t *index,uint32_t hash,int length,
                            int speaker,int *row_speaker,int *broken);
/* One frame: DT seconds of game time, PLAYER the player's position (engine units). */
void AW_MwvmTick(float dt,const float player[3]);
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: a bounded trace of REFERENCE's script runs, for the console (aw_ambient.c
 * "chim actors ambient trace"): per run, what MenuMode, GetCurrentAIPackage ("package"), GetAIPackageDone
 * ("packagedone"), GetPos, GetJournalIndex and the engine queries returned to the script, the locals it set by slot,
 * its other calls and how it ended; or why the tick skipped it (not active, quiet, the frame's budget spent). A line
 * equal to the last one is counted, not printed. LINES lines at most, each given to OUT; REFERENCE 0 or LINES 0 stops
 * it. A readout only: nothing a script reads or does changes. */
void AW_MwvmTrace(uint32_t reference,int lines,void (*out)(const char *line));
const aw_mwvm_stats_t *AW_MwvmStats(void);
/* Values for tests and the debug command. */
int32_t AW_MwvmGlobalInt(int global);
float AW_MwvmGlobalFloat(int global);
int AW_MwvmGlobalCount(void);
/* A global's 32 bits now, its start in the game data, and setting them (a loaded save, CELL-CHANGES-59 slice 4). */
uint32_t AW_MwvmGlobalBits(int global);
uint32_t AW_MwvmGlobalStart(int global);
void AW_MwvmGlobalSetBits(int global,uint32_t bits);
/* A global's name (a string index, -1 for a bad number) and its TYPE (0 short, 1 long, 2 float) when TYPE is set. */
int AW_MwvmGlobalName(int global,int *type);
aw_mwcell_t AW_MwvmLocal(int instance,int slot);
/* The scripts' own state for a save (CELL-CHANGES-59 slice 5; OpenMW 0.51 keeps a reference's locals with the reference
 * and a global script with its running state and locals). EACH calls FN for every object's locals (attached to the
 * loaded map, then the parked ones not attached; GLOBAL 0, REFERENCE its reference) and every global script that has an
 * instance (GLOBAL 1, REFERENCE 0, RUNNING 1/0); CELLS its COUNT values. RESET puts them back at a new game's start:
 * no parked values, the attached objects' and the global scripts' values 0, only the start scripts running. SET puts one
 * value (BITS) into REFERENCE's locals of SCRIPT (attached, else parked: made when needed); GLOBALSET a global script's
 * running state (its instance made when needed), GLOBALLOCAL one of its values. 1 done, 0 refused (a bad script or
 * slot, an object attached with another script, the instance table or the parking store full). RESET also marks a load:
 * the next AW_MwvmTick raises no CellChanged on any instance, unless AW_MwvmNewGame follows it before that tick
 * (MWSCRIPT-CELLCHANGED-ON-LOAD-75; OpenMW clears the flag after a load, a new game raises it); it also drops the
 * outdoor grid centre (AW_MwvmPlayerGrid), so the loaded position sets it again without a step. */
void AW_MwvmLocalsEach(void (*fn)(void *user,uint32_t reference,int script,int global,int running,
                                  const aw_mwcell_t *cells,int count),void *user);
void AW_MwvmLocalsReset(void);
int AW_MwvmLocalSet(uint32_t reference,int script,int slot,uint32_t bits);
int AW_MwvmGlobalScriptSet(int script,int running);
int AW_MwvmGlobalScriptLocal(int script,int slot,uint32_t bits);
/* 1: SCRIPT starts with a new game (the file's STRT list); its local count; 1 when running now */
int AW_MwvmStartsAtLoad(int script);
/* a new game begins: start each script of the NEWG section once (Main's CharGenState block in the original:
 * Startup's disables, VampireCheck); returns how many started (NPC-STORY-DISABLED-AT-START-42, v0.0.62) */
int AW_MwvmNewGame(void);
/* the HELD section (v0.0.62, SCRIPTED-EVENT-FALLING-MAGE-61): the actors standing on an object some script disables,
 * each with that object and its placed position (game units); a file without it holds none. AW_MwvmHeld: 1 when row
 * I exists; AW_MwvmHeldFind: the row of ACTOR's reference, -1 none (rows sorted by actor) */
int AW_MwvmHeldCount(void);
int AW_MwvmHeld(int i,uint32_t *actor,uint32_t *support,float position[3]);
int AW_MwvmHeldFind(uint32_t actor);
int AW_MwvmLocalCount(int script);
int AW_MwvmScriptRunning(int script);
/* REFERENCE's local SLOT now (attached, else parked): 1 found, *SCRIPT its script, *OUT the value */
int AW_MwvmLocalGet(uint32_t reference,int slot,int *script,aw_mwcell_t *out);
/* EXPANSION-SCRIPT-LIMITS-66: the tables as the file planned them (CONF; an older file: the defaults), their use now
 * (instances and parked objects in use, local values of attached instances, parked values taken), the one block's
 * bytes, and a forgotten reference: a script-made copy whose key is free again (aw_actors.c AW_ActorsPlacedForget):
 * its instance ends without parking and its parked row is given back, so a new copy under the key starts clean
 * (1 when anything was held). */
void AW_MwvmPlan(int *instances,int *cells,int *parked,int *park_cells);
void AW_MwvmUsage(int *instances,int *cells,int *parked,int *park_cells);
unsigned long AW_MwvmTableBytes(void);
int AW_MwvmForget(uint32_t reference);
#endif
