/* SPDX-License-Identifier: GPL-2.0-or-later
 * The counted serial debug link (tests/aga_serial_quiet_test.c, SERIAL-LINK-IN-DEFAULT-BUILD-77). The test compiles a
 * copy of aw_remote.c whose include of "aw_serial_amiga.h" finds a wrapper first: this file, the adapter, then
 * tests/aga_serial_uncount.h. So every call below written in the link's own code (the adapter and the headers it
 * includes: wire, poll, files, meter) reaches the fixture's counter before it is made, with the file it is written in,
 * and no call written anywhere else does (the remote console in aw_remote.c, the executor, the fixture itself). The
 * headers the adapter includes from elsewhere are included first, so their declarations stay as they are. Counted:
 * memory, the exit list, files, the command buffer and the executor, the free memory query, console prints and the
 * variables it sets. The counter reads none of the link's state: it is told where a call is written, and the memory it
 * hands out is the fixture's to watch. serial.device's calls are counted by the fixture's device
 * (tests/aga_serial_cancel_test.c), the console's calls of the link by the fixture's model of console.c. */
#ifndef AGA_SERIAL_COUNT_H
#define AGA_SERIAL_COUNT_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <devices/serial.h>
#include <exec/memory.h>
#include <proto/exec.h>
#include "aw_character.h"
#include "aw_route.h"
#include "aw_shotlog.h"
#include "aw_script.h"
#include "aw_exec.h"
#include "aw_tryalloc.h"
void *aga_link_block(const char *file,const char *name,void *p,size_t n);
void aga_link_free(const char *file,void *p);
int aga_link_call(const char *file,const char *kind,const char *name);
void aga_link_given(const char *file,const char *name,void *p);
/* memory: a block handed out is recorded with its size; a parenthesised name is the C library's own function */
#undef AW_TryMalloc
#undef AW_TryCalloc
#undef AW_TryRealloc
#define AW_TryMalloc(s) aga_link_block(__FILE__,"AW_TryMalloc",(malloc)(s),(size_t)(s))
#define AW_TryCalloc(n,s) aga_link_block(__FILE__,"AW_TryCalloc",(calloc)(n,s),(size_t)(n)*(size_t)(s))
#define AW_TryRealloc(p,s) (aga_link_call(__FILE__,"alloc","AW_TryRealloc"),(realloc)(p,s))
#define malloc(s) aga_link_block(__FILE__,"malloc",(malloc)(s),(size_t)(s))
#define calloc(n,s) aga_link_block(__FILE__,"calloc",(calloc)(n,s),(size_t)(n)*(size_t)(s))
#define realloc(p,s) (aga_link_call(__FILE__,"alloc","realloc"),(realloc)(p,s))
#define free(p) (aga_link_free(__FILE__,(void *)(p)),(free)(p))
/* files */
#define fopen(p,m) (aga_link_call(__FILE__,"file","fopen"),(fopen)(p,m))
#define fread(b,s,n,f) (aga_link_call(__FILE__,"file","fread"),(fread)(b,s,n,f))
#define fwrite(b,s,n,f) (aga_link_call(__FILE__,"file","fwrite"),(fwrite)(b,s,n,f))
#define fseek(f,o,w) (aga_link_call(__FILE__,"file","fseek"),(fseek)(f,o,w))
#define ftell(f) (aga_link_call(__FILE__,"file","ftell"),(ftell)(f))
#define fgets(b,n,f) (aga_link_call(__FILE__,"file","fgets"),(fgets)(b,n,f))
#define fputs(s,f) (aga_link_call(__FILE__,"file","fputs"),(fputs)(s,f))
#define fprintf(...) (aga_link_call(__FILE__,"file","fprintf"),(fprintf)(__VA_ARGS__))
#define fclose(f) (aga_link_call(__FILE__,"file","fclose"),(fclose)(f))
#define remove(p) (aga_link_call(__FILE__,"file","remove"),(remove)(p))
#define rename(a,b) (aga_link_call(__FILE__,"file","rename"),(rename)(a,b))
#define open(...) (aga_link_call(__FILE__,"file","open"),(open)(__VA_ARGS__))
#define read(f,b,n) (aga_link_call(__FILE__,"file","read"),(read)(f,b,n))
#define write(f,b,n) (aga_link_call(__FILE__,"file","write"),(write)(f,b,n))
#define lseek(f,o,w) (aga_link_call(__FILE__,"file","lseek"),(lseek)(f,o,w))
#define close(f) (aga_link_call(__FILE__,"file","close"),(close)(f))
/* the exit list */
#define atexit(f) (aga_link_call(__FILE__,"exit","atexit"),(atexit)(f))
/* commands: the executor, the script reader, the command buffer */
#define AW_ExecStage(...) (aga_link_call(__FILE__,"command","AW_ExecStage"),(AW_ExecStage)(__VA_ARGS__))
#define AW_ExecParseBatch(...) (aga_link_call(__FILE__,"command","AW_ExecParseBatch"),(AW_ExecParseBatch)(__VA_ARGS__))
#define AW_ExecSubmit(...) (aga_link_call(__FILE__,"command","AW_ExecSubmit"),(AW_ExecSubmit)(__VA_ARGS__))
#define AW_ExecCancel(...) (aga_link_call(__FILE__,"command","AW_ExecCancel"),(AW_ExecCancel)(__VA_ARGS__))
/* the script reader takes the uploaded text's block over (its own free, outside the link) */
#define AW_ScriptFromSerial(b,...) (aga_link_given(__FILE__,"AW_ScriptFromSerial",b),(AW_ScriptFromSerial)(b,__VA_ARGS__))
#define Cbuf_AddText(t) (aga_link_call(__FILE__,"command","Cbuf_AddText"),(Cbuf_AddText)(t))
#define Cbuf_InsertText(t) (aga_link_call(__FILE__,"command","Cbuf_InsertText"),(Cbuf_InsertText)(t))
#define Cmd_ExecuteString(...) (aga_link_call(__FILE__,"command","Cmd_ExecuteString"),(Cmd_ExecuteString)(__VA_ARGS__))
/* exec's memory query (the state reply's free Fast and Chip bytes) */
#define AvailMem(r) (aga_link_call(__FILE__,"query","AvailMem"),(AvailMem)(r))
/* the console lines it prints and the variables it sets */
#define Con_Printf(...) (aga_link_call(__FILE__,"print","Con_Printf"),(Con_Printf)(__VA_ARGS__))
#define Cvar_Set(n,v) (aga_link_call(__FILE__,"cvar","Cvar_Set"),(Cvar_Set)(n,v))
#define Cvar_SetValue(n,v) (aga_link_call(__FILE__,"cvar","Cvar_SetValue"),(Cvar_SetValue)(n,v))
#endif
