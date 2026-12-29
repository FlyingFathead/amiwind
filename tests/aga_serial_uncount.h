/* SPDX-License-Identifier: GPL-2.0-or-later
 * After the counted adapter (tests/aga_serial_count.h): every counting name given back, so the rest of aw_remote.c
 * (the remote console) is compiled as it is in the game; the allocation names as aw_tryalloc.h has them off the Amiga. */
#undef AW_TryMalloc
#undef AW_TryCalloc
#undef AW_TryRealloc
#undef malloc
#undef calloc
#undef realloc
#undef free
#undef fopen
#undef fread
#undef fwrite
#undef fseek
#undef ftell
#undef fgets
#undef fputs
#undef fprintf
#undef fclose
#undef remove
#undef rename
#undef open
#undef read
#undef write
#undef lseek
#undef close
#undef atexit
#undef AW_ExecStage
#undef AW_ExecParseBatch
#undef AW_ExecSubmit
#undef AW_ExecCancel
#undef AW_ScriptFromSerial
#undef Cbuf_AddText
#undef Cbuf_InsertText
#undef Cmd_ExecuteString
#undef AvailMem
#undef Con_Printf
#undef Cvar_Set
#undef Cvar_SetValue
#if !(defined(AMIGA) && defined(__m68k__))
#define AW_TryMalloc(size)	malloc (size)
#define AW_TryCalloc(count, size)	calloc (count, size)
#define AW_TryRealloc(old, size)	realloc (old, size)
#endif
