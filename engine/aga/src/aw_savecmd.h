/* SPDX-License-Identifier: GPL-2.0-or-later
 * Saving and loading from the debug console, for a playthrough a script carries on and on (DBG-SAVE-LOAD-CONSOLE-75):
 *   dbg quicksave              the quick save key's save (slot 0), then one line naming the slot and its file
 *   dbg quickload [SLOT]       this character's slot (0 by default), no folder number needed
 *   dbg savegame [SLOT]        a manual slot (1-4): the one named, else the first free one; all four used and none
 *                              named: the four listed and nothing written (never over a save without its slot named)
 *   dbg loadgame [SLOT]        that save of this character; alone: a list box of the character's saves (the console
 *                              font box of dbg tp), Enter or a click loads the chosen one, and the same list on the
 *                              console
 *   dbg savegame file NAME     the same save into a named file of the game folder, saves/files/NAME.aws (NAME: 1 to 24
 *                              letters, digits, - and _), to fetch from the emulator's disk and inspect; written over
 *                              when it exists; its line ends with the file's full path
 *   dbg loadgame file NAME     that file's save, loaded as a slot's is (the character it holds)
 * The word "file" keeps a name apart from the slots: a bare name would read as a label ("manual2", "quicksave") and a
 * label would read as a name, so the slot forms stay exactly as they were.
 * SLOT is the slot's number (0 the quicksave, 1-4 the manual saves, 5-20 the autosaves) or its label as the save menu
 * writes it ("Quicksave", "Manual 2", "Autosave 3"; letter case and the space are free). Each command answers with ONE
 * line that starts with its fixed words, so a script waits for it:
 *   dbg quicksave: saved slot 0 (Quicksave) file saves/p0000abcd/m00b.aws; character ...; game ...; map ...; ...
 *   dbg savegame: saved slot 2 (Manual 2) file ...; ...; manual slots left 1
 *   dbg quickload: loading slot 0 (Quicksave) file ...      dbg loadgame: loading slot 5 (Autosave 1) file ...
 *   dbg savegame: saved file saves/files/NAME.aws; character ...; ...; path <the game folder>/saves/files/NAME.aws
 *   dbg loadgame: loading file saves/files/NAME.aws; ...; path ...
 *   dbg <command>: refused: <why>
 * A save keeps the game's own rule (aw_save.c save_not_allowed, the quick save key's: the registration done, a
 * character, alive, walking, no window that holds the game); the console it is typed in does not count, as for the quick
 * save key, and a fight or the air do not refuse a save the player asks for (only the autosave waits for those;
 * OpenMW's quickSave refuses during character creation and in a menu, never in a fight).
 * The rules below have no engine dependencies and are host-tested (tests/aga_savecmd_test.c); the commands are
 * aw_savecmd.c. Cost: nothing resident but the four commands; the list's rows are allocated while its box is open. */
#ifndef AW_SAVECMD_H
#define AW_SAVECMD_H
#include <stdint.h>
#include "aw_saveslot.h"

/* what a line says about one save */
typedef struct {
    int slot;                  /* 0..20; -1 a named file (FILE) */
    char file[48];             /* a named file's save: "saves/files/NAME.aws" (aw_saveslot.h AW_SaveFileName) */
    int generation;            /* the file: 0 the a file, 1 the b file; -1 not known (a save still queued) */
    uint32_t profile;          /* the character's folder number */
    char character[32];        /* the character's name ("" not known) */
    int level;                 /* 0 not known */
    int has_time;              /* 1: DAYS, HOUR and MINUTE hold the save's game time */
    long days;                 /* days since the game's start (0 = 16 Last Seed 3E 427) */
    int hour,minute;
    char date[48];             /* the date as the save line of the windows writes it ("18 Last Seed 9 a.m."), "" none */
    char map[16];              /* the map (scene) the save is in */
    char title[64];            /* the map's title ("Seyda Neen"; "" none) */
    char cell[96];             /* the cell as the debug HUD names it ("CELL -2,-9", "Balmora, Caius Cosades' House";
                                  "" not known: a save's cell is known once it is loaded) */
    char region[64];           /* the region outdoors ("" none) */
    float position[3];         /* the player's local XYZ in that map */
} aw_slot_info_t;

/* SLOT's words (WORDS[0..COUNT-1], joined by a space) as a slot: a number 0..20, or a label ("quicksave", "manual 2",
 * "Manual2", "autosave 16"); -1 when they name none */
int AW_SaveCmdSlot(const char *const *words,int count);
/* 1 when WORD is "file" (any letter case): dbg savegame file NAME and dbg loadgame file NAME name a save file
 * (aw_saveslot.h AW_SaveFileName), never a slot; no slot label is "file" */
int AW_SaveCmdFileWord(const char *word);
/* the slot dbg savegame writes: ASKED (1..4) when it is a manual slot, else the first manual slot whose USED[slot] is 0
 * (USED has AW_SAVE_SLOTS entries; only 1..4 are read); -1 with ASKED -1 and all four used; -2 ASKED is not a manual
 * slot */
int AW_SaveCmdManualSlot(int asked,const unsigned char *used);
/* the manual slots (1..4) whose USED[slot] is 0 */
int AW_SaveCmdManualLeft(const unsigned char *used);
/* "slot 2 (Manual 2) file saves/p0000abcd/m02a.aws; character Hors, level 3; game 18 Last Seed 9 a.m. (09:12, day 3);
 * map seyda (Seyda Neen); cell CELL -2,-9; region Bitter Coast Region; local XYZ 10 -20 30" into OUT (a part not known
 * is left out, the game time says "game time unknown"); a named file's save (slot -1) starts "file saves/files/NAME.aws"
 * instead; the length, 0 when it does not fit */
int AW_SaveCmdDescribe(char *out,int size,const aw_slot_info_t *info);
/* a command's line: "dbg COMMAND: WHAT " + the description (WHAT "saved", "loading", "queued"; NULL: the description
 * alone after the command's name), then TAIL when not NULL ("; manual slots left 1"); the length, 0 when it does not fit */
int AW_SaveCmdLine(char *out,int size,const char *command,const char *what,const aw_slot_info_t *info,const char *tail);

/* ---- dbg savecheck: what a save and its load must keep, part by part (the maintainer's addition to
 * DBG-SAVE-LOAD-CONSOLE-75). The command prints one line per part, "dbg savecheck: PART HASH (what it holds)", HASH
 * eight hex digits over the part's values, then one verdict line against the mark it compares with:
 *   dbg savecheck: all 14 parts equal to the save of slot 1 (Manual 1); the clock 3 game minutes on
 *   dbg savecheck: 2 of 14 parts differ from the save of slot 1 (Manual 1): inventory, journal; the clock ...
 *   dbg savecheck: no mark to compare with (a console save marks its slot or file, its load compares with it; dbg
 *                  savecheck mark marks now)
 * The mark: every console save (dbg quicksave, dbg savegame, dbg savegame file NAME) takes the digest right after it
 * is written, for its slot or file; a console load of that slot or file then compares with it; dbg savecheck mark takes
 * one now. Kept in memory for the session only (a save from the menu or a restart marks nothing).
 * The parts (fixed order; what each hashes; the save's block it comes back from):
 *   place      the map, the player's position rounded to 4 units and facing to the degree (the save's position)
 *   bars       health, magicka, fatigue now and their maxima, whole points (the character block)
 *   character  race, sex, head, hair, class, birthsign, level, the attributes, skills and their changes, the level-up
 *              progress and raises, the skill books read (the character block)
 *   inventory  every kind carried (count, condition, charge, marks; any order), each instance, what each slot wears and
 *              the selected magic item (the state block)
 *   journal    the quest stages, the journal's entries in order, the dated journal's count, the scripts' quest indices
 *              (the state block, the dated journal, the world change list)
 *   globals    the global variables (the clock's own left out), the scripts' named facts (the clock's left out), the
 *              known topics, the dispositions changed and the ranks (the state block, the world change list)
 *   objects    every changed object the world change list keeps (where, its fields, lock, its moved place to the unit),
 *              the stolen marks, the containers' changes, the scripts' locals, the objects' poses (the world change list),
 *              the plants harvested (the state block)
 *   actors     every changed actor the list keeps: dead, moved, fighting, following, its pick, cleared, its room, its
 *              place to 4 units, its health to the point, its time of death (the world change list); and the saved
 *              actor rows of every place: position, facing, health, greetings (the actor block, aw_save.c
 *              AW_SaveActorRows; taken when a save is written or a place left, read back by a load)
 *   levelled   the levelled creature points that give a creature at the place now, each its reference and the
 *              creature's record, whether it stands there, waits for its spawn or is kept disabled (aw_actors.c
 *              AW_ActorsLevelledHere; the picks themselves are in the actors part, this is what the place has of them:
 *              a load whose cells rolled their empty points again showed more, LOAD-JOINS-READ-OLD-LIST-REROLL-75)
 *   packages   the actors' AI packages a save keeps (travel, follow, escort, a script's Wander), each its reference,
 *              kind and the actor it follows or escorts, in the window or waiting for their actor (aw_ambient.c
 *              AW_AmbientPackagesHere: a travel that arrived or a follow that started is the same package); its line
 *              also says how many the last save left out (SAVE-PACKAGES-LOAD-READS-64-75)
 *   spells    the player's spells now and the changes to them (the player's spells block)
 *   effects    the player's active effects: effect, argument, source, magnitude, kind; never the time left (the effects
 *              block)
 *   standing   the bounty, the reputation, the factions' ranks and expulsions (the standing block)
 *   clock      the game time in minutes; never part of the hash comparison: it moves on after a load, and the verdict
 *              checks it is not earlier than the mark nor more than AW_SAVECHECK_CLOCK_MINUTES later
 * What a part does not hash is not checked by it (the time left on effects, the facing and hours of the list's actors,
 * the live actors of the place between captures, the camera's tilt, the dropped-item list); bars that move on by
 * themselves after a load (fatigue coming back, an effect over time) show as a difference, so a check runs right after
 * the load. The parts' rules and the verdict are host-tested (tests/aga_savecmd_test.c). */
enum {AW_SAVECHECK_PLACE,AW_SAVECHECK_BARS,AW_SAVECHECK_CHARACTER,AW_SAVECHECK_INVENTORY,AW_SAVECHECK_JOURNAL,
      AW_SAVECHECK_GLOBALS,AW_SAVECHECK_OBJECTS,AW_SAVECHECK_ACTORS,AW_SAVECHECK_LEVELLED,AW_SAVECHECK_PACKAGES,
      AW_SAVECHECK_SPELLS,AW_SAVECHECK_EFFECTS,AW_SAVECHECK_STANDING,AW_SAVECHECK_CLOCK,AW_SAVECHECK_PARTS};
#define AW_SAVECHECK_CLOCK_MINUTES 120   /* the most game minutes a check may run after the mark (a load and a few steps) */
typedef struct {
    int valid;
    uint32_t hash[AW_SAVECHECK_PARTS];   /* CLOCK's entry unused: the minutes below */
    long minutes;                        /* the game time in minutes since the start; -1 not known */
    char what[64];                       /* "the save of slot 1 (Manual 1)", "the save file saves/files/run.aws", "now" */
} aw_savecheck_t;
/* a part's name ("place" ... "clock"); "" out of range */
const char *AW_SaveCheckPartName(int part);
/* FNV-1a over N bytes of DATA, on from H (start: AW_SAVECHECK_START) */
#define AW_SAVECHECK_START 2166136261U
uint32_t AW_SaveCheckBytes(uint32_t h,const void *data,unsigned long n);
uint32_t AW_SaveCheckInt(uint32_t h,long value);
/* a 0-terminated TEXT and its end (so "ab","c" and "a","bc" differ); NULL as "" */
uint32_t AW_SaveCheckText(uint32_t h,const char *text);
/* VALUE rounded to the nearest multiple of STEP, as that multiple's count (a NaN or an infinity: LONG_MIN) */
long AW_SaveCheckRound(float value,float step);
/* the verdict line of NOW against MARK into OUT: "all N parts equal to WHAT; the clock M game minutes on", "K of N
 * parts differ from WHAT: a, b; ..." (the clock a differing part when it went back or past AW_SAVECHECK_CLOCK_MINUTES,
 * or unknown on one side and known on the other), or "no mark to compare with ..." (MARK NULL or not valid); the count
 * of differing parts (0 all equal, -1 no mark); OUT holds the text (cut at SIZE) */
int AW_SaveCheckVerdict(char *out,int size,const aw_savecheck_t *mark,const aw_savecheck_t *now);

/* ---- dbg savecheck list LABEL [PART ...] (SAVE-LOAD-EQUIVALENCE-REGRESSION-76): the same parts entry by entry, so a
 * difference names its part AND its entry (the quest, the item, the actor's reference, the variable). It prints
 *   dbg savecheck list LABEL: begin
 *   sc|PART|KEY|FIELD=VALUE FIELD=VALUE ...      one line per entry
 *   dbg savecheck list LABEL: end, N entries
 * LABEL names the snapshot (1 to AW_SAVECHECK_LABEL_MAX letters, digits, - and _); the PARTs after it list only those
 * (the 14 of dbg savecheck and "locals"; none: all 15). tools/save_equivalence.py reads two runs' logs by these lines
 * and compares them (tests/macros/README.md, "Save and load equivalence"). Nothing is kept or changed: each line is
 * printed as it is read. An entry that is at its start value is not printed (a global at its start, a local at 0, a
 * quest index 0), so a missing entry is that start value. The entries, by part (the keys; the fields in the line):
 *   place      player (map, x y z to the unit, yaw to the degree)
 *   bars       health, magicka, fatigue (cur, max, whole points)
 *   character  body, level, attribute:0-7, skill:0-26 (the original's order), special:0-2, books (a digest)
 *   inventory  item:ID (count, condition and charge to 0.01), inst:SERIAL, slot:N (what it wears), selected
 *   journal    stage:QUEST (the state block), entry:N (the journal's entries in order), dated:QUESTHASH:STAGE (the
 *              dated journal), index:QUEST (the scripts' quest index, live)
 *   globals    state:ID (the state block's globals, the clock's own left out), global:NAME (the scripts' globals, live:
 *              v= a short or long, f= a float to 0.001), topic:NAME (known), fact:ID, disposition:REF, rank:REF
 *   objects    ref:REF (the world change list's row: its fields, lock, where, a moved or dropped thing's place to the
 *              unit), stolen:ITEM:OWNER:FACTION, content:REF:ITEM, pose:REF, harvest (a digest)
 *   locals     REF:SCRIPT:SLOT (an object's script's value, live: b= its bits, var= its variable's name hash, 0 when the
 *              compiled file names none), global:SCRIPT:SLOT (a global script's), running:SCRIPT (a global script
 *              running against its start); the world change list's copies of these are filled only by a save, so
 *              between saves only the live values tell
 *   actors     row:REF (the change list's row, as the part's hash), saved:SCENE:REF (the actor block's saved rows),
 *              here:REF (each actor of the place as it stands now: x y z to the unit, yaw, its health as a share of its
 *              maximum, -1 unchanged; dead, fighting, following), record:REF (a changed live record: flags, level,
 *              health/magicka/fatigue current/base, the four behaviour ratings, disposition, whom it fights, a digest of its
 *              attributes and skills), recitem:REF:ITEM and recspell:REF:SPELL (its items and spells changed)
 *   levelled   point:REF (the creature's record)          packages  package:REF:KIND (the actor it follows)
 *   spells     spell:ID, changes (bytes and a digest)
 *   effects    fx:OWNER:EFFECT:ARG:SOURCE (every owner's active effects: magnitude and the time LEFT in tenths, kind)
 *   standing   bounty, reputation, faction:ID (rank, expelled, reputation), crime (the last paid crime's number)
 *   clock      now (minutes since the start, -1 not started)
 * The cost: nothing while not typed (no memory of its own); typed, one console line an entry (a late game prints some
 * thousands) and, for the scripts' parts, the names read from the compiled file as the console's other reads do. */
#define AW_SAVECHECK_LIST_LOCALS AW_SAVECHECK_PARTS   /* the list's fifteenth part, after the 14 */
#define AW_SAVECHECK_LIST_PARTS (AW_SAVECHECK_PARTS+1)
#define AW_SAVECHECK_LABEL_MAX 24
#define AW_SAVECHECK_LIST_LINE 320                     /* one entry's line, cut there */
/* a list part's name (the 14 parts' names, then "locals"); "" out of range */
const char *AW_SaveCheckListPartName(int part);
/* the part a WORD names (any case), -1 none */
int AW_SaveCheckListPart(const char *word);
/* 1 when LABEL is a list's label: 1 to AW_SAVECHECK_LABEL_MAX letters, digits, - and _ */
int AW_SaveCheckListLabel(const char *label);
/* an entry's line "sc|PART|KEY|FIELDS" into OUT (SIZE bytes): a '|', a line end or another control character in KEY or
 * FIELDS becomes '_'; 1 whole, 0 cut at SIZE (always ended) */
int AW_SaveCheckListLine(char *out,int size,const char *part,const char *key,const char *fields);

/* the engine's side (aw_savecmd.c) */
void AW_SaveCmdInit(void);
#endif
