/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SCRIPT_H
#define AW_SCRIPT_H
/* dbgscript, also "dbg script" (aw_script.c; DBG-SCRIPT-LOADFILE-73): debug steps run by the step executor */
void AW_ScriptInit(void);
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
int AW_ScriptFromSerial(char *bytes,long length,unsigned long token,char *why,int size);
#endif
extern void (*aw_script_editor)(int argc,char **argv);
int AW_ScriptImageName(const char *name,char *out,int size);
/* Run only the file preflight, with an additional check on expanded console commands. */
int AW_ScriptCheckDraft(const char *name,const char *path,int (*allowed)(const char *),char *why,int size);
/* the command's words after "dbgscript" (or after "dbg script") */
void AW_ScriptCommand(const char *args);
/* the console's Enter key (keys.c): 1 when the script entry took LINE as a step (or run / cancel) */
int AW_ScriptEntryLine(const char *line);
/* a script file's name is relative to the script folders: no device, no absolute path, no "..". 1 when it is one */
int AW_ScriptNameOk(const char *name);
/* one line of a script file: 0 left out (blank, '#', "//"), 1 a step (LINE trimmed in place) */
int AW_ScriptStepLine(char *line);
/* the macro recorder (aw_recorder.c, GAME-RECORDER-61): 1 while a script file runs; a file NAME (a macro's recording,
 * "routes/x.awr") in the script folders, as a script is looked for: 1 found (PATH set); the running script (or batch)
 * stopped as dbgscript stop stops it */
int AW_ScriptRunning(void);
int AW_ScriptFindFile(const char *name,char *path,int size);
void AW_ScriptStop(void);
/* RECORDER-150-COMMAND-PARTS-77: the running script goes on with the script file NAME ("routes/walk-002.awdbg", in
 * the script folders) once its own file ends: NAME checked whole first, as a script is, its steps added to the run's,
 * its parts after the file's own; one run, one result file and one done line, under the first file's name (a
 * recorded macro's next part: aw_recorder.c, dbg recorder next). 1 taken; 0 no script runs, or NAME is not there.
 * A RUN GOES THROUGH A FILE ONCE (RECORDER-150-COMMAND-PARTS-77, round 2: parts that named each other ran for ever, a
 * fresh timeout for every batch): -1 the run went through NAME's file already (its first file included: a chain that
 * goes round, refused, the file never runs twice); -2 the run went through AW_SCRIPT_FILES_MAX files (the most parts
 * of one recording, aw_macro_rules.h AW_MACRO_PARTS_MAX: aw_recorder.c holds the two equal); -3 no memory to keep the
 * files the run went through (held from its first go-on to its end, a name each). Nothing is taken on a refusal: the
 * caller stops the script with the reason (AW_ScriptGoOnWhy). */
#define AW_SCRIPT_FILES_MAX 999
#define AW_SCRIPT_GOON_TAKEN 1
#define AW_SCRIPT_GOON_NONE 0
#define AW_SCRIPT_GOON_AGAIN (-1)
#define AW_SCRIPT_GOON_MANY (-2)
#define AW_SCRIPT_GOON_MEMORY (-3)
int AW_ScriptGoOn(const char *name);
/* the reason of a refusal CODE of AW_ScriptGoOn, a phrase after "its next part NAME " (a code of none: "") */
const char *AW_ScriptGoOnWhy(int code);
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76: the script files of the script folders' top level (the remote folder's awdbg/ while
 * the remote console is on, then the game's): EACH with 1 for the remote folder and the file's name; their count. A
 * script's title row ("#% title: ..." in its header) into TITLE: 1 when it has one. */
int AW_ScriptFolderWalk(void (*each)(void *ctx,int remote,const char *file),void *ctx);
int AW_ScriptTitleOf(const char *name,char *title,int size);
/* the script browser (aw_scriptmenu.c): its command's words (dbg scriptmenu, dbg script menu, dbg scripts), the
 * library's scripts dbg script list WORDS finds (NULL: their count; the lines printed), its command registered and
 * the two hooks below set (aw_debug.c, after AW_ScriptInit); without it dbg script menu and the library rows are none */
void AW_ScriptMenuCommand(const char *words);
int AW_ScriptMenuList(const char *words);
void AW_ScriptMenuInit(void);
extern void (*aw_script_menu)(const char *words);
extern int (*aw_script_menu_list)(const char *words);
/* the browser's chain (dbg scripts chain): a script file's end, after its end line, with its name (as run, with its
 * suffix) and its end state (aw_exec.h AW_EXEC_*); NULL without the browser */
extern void (*aw_script_ended)(const char *name,int state);
#endif
