/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SCRIPTEDITOR_H
#define AW_SCRIPTEDITOR_H
#include "aw_screen.h"
void AW_ScriptEditorInit(void);
unsigned long AW_ScriptEditorMark(void);
void AW_ScriptEditorScreen(const aw_screen_sink_t *sink,int x,int y);
#endif
