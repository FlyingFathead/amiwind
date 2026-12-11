/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SCRIPT_H
#define AW_SCRIPT_H
/* dbgscript, also "dbg script" (aw_script.c; DBG-SCRIPT-LOADFILE-73): debug steps run by the step executor */
void AW_ScriptInit(void);
/* the command's words after "dbgscript" (or after "dbg script") */
void AW_ScriptCommand(const char *args);
/* the console's Enter key (keys.c): 1 when the script entry took LINE as a step (or run / cancel) */
int AW_ScriptEntryLine(const char *line);
/* a script file's name is relative to the script folders: no device, no absolute path, no "..". 1 when it is one */
int AW_ScriptNameOk(const char *name);
/* one line of a script file: 0 left out (blank, '#', "//"), 1 a step (LINE trimmed in place) */
int AW_ScriptStepLine(char *line);
#endif
