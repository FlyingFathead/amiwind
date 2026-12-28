/*
Copyright (C) 1996-1997 Id Software, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.

*/
// console.c

#ifdef NeXT
#include <libc.h>
#endif
#if defined(__STORM__) || defined(__VBCC__)
#include <stdio.h>
#else
#ifndef _MSC_VER
#include <unistd.h>
#endif
#include <fcntl.h>
#endif
#include "quakedef.h"
#include "aw_links.h"
#include "aw_mwconsole.h"
#include "aw_remote.h"
#include "aw_testbox.h"
#include "aw_exec.h"

void Con_Linefeed (void);

int 		con_linewidth;
int con_fullscreen;

float		con_cursorspeed = 4;

#define		CON_TEXTSIZE	16384

qboolean 	con_forcedup;		// because no entities to refresh

int			con_totallines;		// total lines in console scrollback
int			con_backscroll;		// lines up from bottom to display
int			con_current;		// where next message will be printed
int			con_x;				// offset in current line for next print
char		*con_text=0;

cvar_t		con_notifytime = {"con_notifytime","3"};		//seconds
int con_asked_reply;	/* > 0: a reply a script asked for (dbg screen, the executor's lines) still prints with the debug text off (DEBUG-TEXT-STREAM-SWITCH-73) */
int (*aw_exec_step_running)(void);

#define	NUM_CON_TIMES 4
float		con_times[NUM_CON_TIMES];	// realtime time the line was generated
int		con_notify_quiet;	// lines printed while set never show as notify lines (aw_inspect.c pins)
								// for transparent notify lines

int			con_vislines;

qboolean	con_debuglog;
/* dbg logtofile (aw_shotlog.c, DBG-LOGTOFILE-SEGMENTS-74): every print also to the open segment's log; NULL while off,
 * the one test a print */
void	(*aw_logtofile_print)(const char *msg);

/* DEBUG-TEXT-STREAM-SWITCH-73: the console stream, dbg consolestream on|off|silent|status (dbg verbose, dbg consoleout
 * and dbg consolelog the same), one setting saved in config.cfg, aw_consolestream 2 on (the default), 1 off, 0 silent
 * (Options > Prefs > Console stream).
 * Off: the console text nobody asked for is not formatted, printed, logged or drawn over the view. Still printed: the
 * replies at the open console (what the player types), replies a script asked for (con_asked_reply), a remote command
 * file's lines (aw_remote.c's marks, aw_remote_asked), a batch step's lines (aw_exec_step_running, the step
 * executor's), the test mailbox's capture, and the lines a player must act on
 * (con_must_show: a load error's block, Host_Error's line, the start-up notice box, this switch's own replies).
 * Silent: the replies are not shown either: only the lines to act on reach the screen. A reply a script or the remote
 * console asked for still goes to its result file (the test mailbox) and to the remote log while that is on.
 * The original game's own messages are boxes (aw_msgbox.c), never console lines, so they show at every level. */
#define	CON_STREAM_ON		2
#define	CON_STREAM_OFF		1
#define	CON_STREAM_SILENT	0
cvar_t		aw_consolestream = {"aw_consolestream","2",true};
int			con_must_show;		// > 0: a line the player must act on prints at every level
static int	con_stream_ready;	// the setting is registered (before it every line prints)
static unsigned long	con_stream_prints[3];	// Con_Printf calls since start: [0] printed, [1] not formatted, [2] to the asker only
static double	con_stream_since;	// when the counting started (Sys_FloatTime)
static int	con_remote_asked;	// between the remote console's marks (aw_remote.c): a command file's lines run
int AW_TestBoxCapturing (void);		// aw_testbox.c: a mailbox command's reply is being collected
void Con_StreamInit (void);

#define		MAXCMDLINE	256
extern	char	key_lines[32][MAXCMDLINE];
extern	int		edit_line;
extern	int		history_line;
extern	int		key_linepos;


qboolean	con_initialized;

int			con_notifylines;		// scan lines to clear for notify lines

extern void M_Menu_Main_f (void);

/*
================
Con_ToggleConsole_f
================
*/
void Con_ToggleConsole_f (void)
{
	if (key_dest == key_console)
	{
		if (cls.state == ca_connected)
		{
			key_dest = key_game;
			key_lines[edit_line][1] = 0;	// clear any typing
			key_linepos = 1;
		}
		else
		{
			M_Menu_Main_f ();
		}
	}
	else {
		con_fullscreen=0;key_dest = key_console;
		AW_PhotoConsoleReminder();	// F10 in photo mode says how to leave it
	}
	// AmiWind (CONSOLE-HISTORY-EMPTY-32): Up starts from the newest command
	// each time the console opens or closes, not from where the last
	// history walk stopped
	history_line = edit_line;

	SCR_EndLoadingPlaque ();
	memset (con_times, 0, sizeof(con_times));
}

/* F10: half, full, closed. Escape still uses the direct close toggle. */
void Con_CycleConsole_f(void) {
    if(key_dest==key_console && !con_fullscreen){
        con_fullscreen=1;SCR_EndLoadingPlaque();Con_ClearNotify();
    }else Con_ToggleConsole_f();
}
void Con_ToggleFullscreen_f(void) {
    con_fullscreen=(key_dest==key_console)?!con_fullscreen:1;
    key_dest=key_console;SCR_EndLoadingPlaque();Con_ClearNotify();
}
int Con_ScrollPage(void) {
    int n=con_vislines/AW_ConsoleCharHeight()-3;return n>1?n:1;
}
int Con_ScrollMax(void) {
    int n=con_totallines-con_vislines/AW_ConsoleCharHeight()-1;
    return n>0?n:0;
}

/*
================
Con_Clear_f
================
*/
void Con_Clear_f (void)
{
	if (con_text)
		Q_memset (con_text, ' ', CON_TEXTSIZE);
}


/*
================
Con_ClearNotify
================
*/
void Con_ClearNotify (void)
{
	int		i;

	for (i=0 ; i<NUM_CON_TIMES ; i++)
		con_times[i] = 0;
}


/*
================
Con_MessageMode_f
================
*/
extern qboolean team_message;

void Con_MessageMode_f (void)
{
	key_dest = key_message;
	team_message = false;
}


/*
================
Con_MessageMode2_f
================
*/
void Con_MessageMode2_f (void)
{
	key_dest = key_message;
	team_message = true;
}


/*
================
Con_CheckResize

If the line width has changed, reformat the buffer.
================
*/
void Con_CheckResize (void)
{
    int width,oldwidth,oldlines,i,j,length,row,oldcurrent,oldx,lastx=0;
    char tbuf[CON_TEXTSIZE];
    width=vid.width/AW_ConsoleCharWidth()-2;
    if(width<1)width=38;
    if(width>MAXCMDLINE-2)width=MAXCMDLINE-2;
    if(width==con_linewidth)return;
    oldwidth=con_linewidth;oldlines=con_totallines;oldcurrent=con_current;oldx=con_x;
    memcpy(tbuf,con_text,CON_TEXTSIZE);
    con_linewidth=width;con_totallines=CON_TEXTSIZE/width;
    memset(con_text,' ',CON_TEXTSIZE);con_current=con_totallines-1;con_x=0;
    /* Rewrap whole old rows, keeping their right-hand text and newest history.
     * Blank padding is discarded; original soft wraps remain line boundaries. */
    if(oldwidth>0 && oldlines>0)for(i=0;i<oldlines;i++) {
        row=(oldcurrent+1+i)%oldlines;
        length=oldwidth;while(length>0 && tbuf[row*oldwidth+length-1]==' ')length--;
        if(!length)continue;
        con_x=0;Con_Linefeed();
        for(j=0;j<length;j++) {
            if(con_x==width){con_x=0;Con_Linefeed();}
            con_text[(con_current%con_totallines)*width+con_x++]=tbuf[row*oldwidth+j];
        }
        lastx=con_x;con_x=0;
    }
    if(oldx>0)con_x=lastx<width?lastx:0;
    Con_ClearNotify();con_backscroll=0;
}


/*
================
Con_Init
================
*/
void Con_Init (void)
{
#define MAXGAMEDIRLEN	1000
	char	temp[MAXGAMEDIRLEN+1];
	char	*t2 = "/qconsole.log";

	con_debuglog = COM_CheckParm("-condebug");

	if (con_debuglog)
	{
		if (strlen (com_gamedir) < (MAXGAMEDIRLEN - strlen (t2)))
		{
			sprintf (temp, "%s%s", com_gamedir, t2);
#if defined(__STORM__) || defined(__VBCC__)
			remove (temp);
#else
			unlink (temp);
#endif
		}
	}

	con_text = Hunk_AllocName (CON_TEXTSIZE, "context");
	Q_memset (con_text, ' ', CON_TEXTSIZE);
	con_linewidth = -1;
	Con_CheckResize ();

	Con_Printf ("Console initialized.\n");

//
// register our commands
//
	Cvar_RegisterVariable (&con_notifytime);
	Con_StreamInit ();	// aw_consolestream and dbg consolestream (DEBUG-TEXT-STREAM-SWITCH-73)

	Cmd_AddCommand ("toggleconsole", Con_ToggleConsole_f);
    Cmd_AddCommand ("aw_console_cycle", Con_CycleConsole_f);
	Cmd_AddCommand ("aw_console_fullscreen", Con_ToggleFullscreen_f);
	Cmd_AddCommand ("messagemode", Con_MessageMode_f);
	Cmd_AddCommand ("messagemode2", Con_MessageMode2_f);
	Cmd_AddCommand ("clear", Con_Clear_f);
	con_initialized = true;
}


/*
===============
Con_Linefeed
===============
*/
void Con_Linefeed (void)
{
	if(con_backscroll>0 && con_backscroll<Con_ScrollMax())con_backscroll++;
	con_x = 0;
	con_current++;
	Q_memset (&con_text[(con_current%con_totallines)*con_linewidth]
	, ' ', con_linewidth);
}

/*
================
Con_Print

Handles cursor positioning, line wrapping, etc
All console printing must go through this in order to be logged to disk
If no console is visible, the notify window will pop up.
================
*/
void Con_Print (char *txt)
{
	int		y;
	int		c, l;
	static int	cr;
	int		mask;

	/* REGRESSION CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73: broke in v0.0.67-dev3 by bb3c97a04; fixed in v0.0.73-dev5 (e60ee9a7d); guarded by tests/test_aga_native_source.py::NativeSourceTests.test_console_reflow_and_scrolled_log_anchor; a change here must keep that test passing */
	/* CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73: Quake's \1 and \2 prefixes set the high bit of each character (its
	 * coloured font half), but the console draws a character past 127 as the Windows-1252 letter of that code
	 * (UI-CONSOLE-FONT-SPECIAL-LETTERS-67, aw_console_glyphs.c), so a map title printed with \2 read "Aiexeia" for
	 * "AmiWind". The prefixes keep their meaning (\1 still plays the talk sound) and the text is stored as printed. */
	mask = 0;
	if (txt[0] == 1)
	{
		S_LocalSound ("misc/talk.wav");
	// play talk wav
		txt++;
	}
	else if (txt[0] == 2)
		txt++;
	/* REGRESSION CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73 end */


	while ( (c = *txt) )
	{
	// count word length
		for (l=0 ; l< con_linewidth ; l++)
			if ( txt[l] <= ' ')
				break;

	// word wrap
		if (l != con_linewidth && (con_x + l > con_linewidth) )
			con_x = 0;

		txt++;

		if (cr)
		{
			con_current--;
			cr = false;
		}


		if (!con_x)
		{
			Con_Linefeed ();
		// mark time for transparent overlay
			if (con_current >= 0)
				con_times[con_current % NUM_CON_TIMES] = con_notify_quiet ? 0 : realtime;
		}

		switch (c)
		{
		case '\n':
			con_x = 0;
			break;

		case '\r':
			con_x = 0;
			cr = 1;
			break;

		default:	// display character and advance
			y = con_current % con_totallines;
			con_text[y*con_linewidth+con_x] = c | mask;
			con_x++;
			if (con_x >= con_linewidth)
				con_x = 0;
			break;
		}

	}
}


/*
================
Con_DebugLog
================
*/
void Con_DebugLog(char *file, char *fmt, ...)
{
    va_list argptr;
    static char data[1024];
#if defined(__STORM__) || defined(__VBCC__)
    FILE *fd;
#else
    int fd;
#endif

    va_start(argptr, fmt);
    vsnprintf (data, sizeof(data), fmt, argptr);
    va_end(argptr);
#if defined(__STORM__) || defined(__VBCC__)
    fd = fopen (file, "a");
    fwrite (data, 1, strlen(data), fd);
    fclose (fd);
#else
    fd = open(file, O_WRONLY | O_CREAT | O_APPEND, 0666);
    if (fd < 0)
        return;
    /* The Amiga C library does not honour O_APPEND: without this seek every
     * message overwrote the start of the file (REMOTE-CONSOLE-APPEND-31). */
    lseek(fd, 0, SEEK_END);
    write(fd, data, strlen(data));
    close(fd);
#endif
}


/* a reply somebody asked for: a script's (con_asked_reply), a remote command file's, a batch step's (the step
 * executor), the test mailbox's */
static int Con_Asked (void)
{
	if (con_asked_reply > 0 || con_remote_asked)
		return 1;
	if (aw_exec_step_running && aw_exec_step_running ())
		return 1;
	return AW_TestBoxCapturing ();
}

/*
================
Con_StreamWanted

DEBUG-TEXT-STREAM-SWITCH-73: where a print goes. 2: everywhere, as always (the console, DEBUG.TXT, the remote log, the
test mailbox, the notify lines); 1: silent, a reply somebody asked for: to the test mailbox and the remote log only;
0: nowhere (not even formatted). With the stream on (the default) this is one test.
================
*/
static int Con_StreamWanted (void)
{
	if (aw_consolestream.value >= CON_STREAM_ON || !con_stream_ready || con_must_show > 0)
		return 2;
	if (aw_consolestream.value >= CON_STREAM_OFF)
		return key_dest == key_console || Con_Asked () ? 2 : 0;
	return Con_Asked () ? 1 : 0;	// silent
}


/*
================
Con_Printf

Handles cursor positioning, line wrapping, etc
================
*/
#define	MAXPRINTMSG	4096
// FIXME: make a buffer size safe vsprintf?
void Con_Printf (char *fmt, ...)
{
	va_list		argptr;
	char		msg[MAXPRINTMSG];
	static qboolean	inupdate;
	int			quiet, want = Con_StreamWanted ();

	if (!want)
	{
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
		if (AW_SerialFull ())
		{
			va_start (argptr,fmt);
			vsnprintf (msg, sizeof(msg),fmt,argptr);
			va_end (argptr);
			AW_SerialLog (msg);
		}
#endif
		con_stream_prints[1]++;
		return;		// the stream is off and nobody asked: not formatted, printed, logged or drawn
	}

	va_start (argptr,fmt);
	vsnprintf (msg, sizeof(msg),fmt,argptr);
	va_end (argptr);

	if (want == 1)
	{	// silent: a reply asked for goes to its result file and the remote log, never to the screen
		con_stream_prints[2]++;
		AW_TestBoxPrint (msg);
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
		AW_SerialLog (msg);
#endif
		AW_ExecConsole (msg);	// and a batch's line conditions, as with the stream on (aw_exec.c)
		if (AW_RemoteLogging ())
			AW_RemoteLog (msg);
		if (aw_logtofile_print)
			aw_logtofile_print (msg);	// dbg logtofile: a reply goes into the open segment's log too
		return;
	}
	con_stream_prints[0]++;

// also echo to debugging console
	Sys_Printf ("%s", msg);
	AW_TestBoxPrint (msg);	// the test mailbox's result (aw_testbox.c), while a command runs
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
	AW_SerialLog (msg);
#endif
	AW_ExecConsole (msg);	// a batch's "waitfor line" (aw_exec.c)
	if (aw_logtofile_print)
		aw_logtofile_print (msg);	// dbg logtofile: collected, one append twice a second (aw_shotlog.c)

// log all messages to file
	if (con_debuglog)
		Con_DebugLog(va("%s/qconsole.log",com_gamedir), "%s", msg);
	else if (AW_RemoteLogging ())
		AW_RemoteLog (msg);	// collected, one append twice a second (SESSION-STALL-AFTER-LONG-FRAME-62)

	if (!con_initialized)
		return;

	if (cls.state == ca_dedicated)
		return;		// no graphics mode

// write it to the scrollable buffer
	quiet = con_notify_quiet;
	if (con_stream_ready && aw_consolestream.value < CON_STREAM_ON && con_must_show <= 0)
		con_notify_quiet = 1;	// with the stream off nothing but a line to act on goes over the view
	Con_Print (msg);
	con_notify_quiet = quiet;

// update the screen if the console is displayed
	if (cls.signon != SIGNONS && !scr_disabled_for_loading )
	{
	// protect against infinite loop if something in SCR_UpdateScreen calls
	// Con_Printd
		if (!inupdate)
		{
			inupdate = true;
			SCR_UpdateScreen ();
			inupdate = false;
		}
	}
}

/*
================
Con_DPrintf

A Con_Printf that only shows up if the "developer" cvar is set
================
*/
void Con_DPrintf (char *fmt, ...)
{
	va_list		argptr;
	char		msg[MAXPRINTMSG];

	if (!developer.value)
		return;			// don't confuse non-developers with techie stuff...
	if (!Con_StreamWanted ())
	{
		con_stream_prints[1]++;
		return;		// the console stream is off (DEBUG-TEXT-STREAM-SWITCH-73)
	}

	va_start (argptr,fmt);
	vsnprintf (msg, sizeof(msg),fmt,argptr);
	va_end (argptr);

	Con_Printf ("%s", msg);
}


/*
==================
Con_SafePrintf

Okay to call even when the screen can't be updated
==================
*/
void Con_SafePrintf (char *fmt, ...)
{
	va_list		argptr;
	char		msg[1024];
	int			temp;

	if (!Con_StreamWanted ())
	{
		con_stream_prints[1]++;
		return;		// the console stream is off (DEBUG-TEXT-STREAM-SWITCH-73)
	}
	va_start (argptr,fmt);
	vsnprintf (msg, sizeof(msg),fmt,argptr);
	va_end (argptr);

	temp = scr_disabled_for_loading;
	scr_disabled_for_loading = true;
	Con_Printf ("%s", msg);
	scr_disabled_for_loading = temp;
}


/*
==============================================================================

DRAWING

==============================================================================
*/


/*
================
Con_DrawInput

The input line scrolls horizontally if typing goes beyond the right edge
================
*/
/* MW-CONSOLE-COMMANDS-62: the console target (dbg mw target) at the right end of the input line, while the typing
 * leaves room for it */
static void Con_DrawTarget (int y)
{
	const char	*id = AW_MwConsoleTarget ();
	char		label[40];
	int			i, n, x;
	if (!id || !id[0])
		return;
	n = snprintf (label, sizeof(label), "[%.32s->]", id);
	if (n < 0 || n >= (int)sizeof(label))
		n = (int)sizeof(label) - 1;
	x = con_linewidth - n;
	if (x <= key_linepos + 2)
		return;
	for (i=0 ; i<n ; i++)
		AW_ConsoleCharacter ((x+i+1)*AW_ConsoleCharWidth(), y, label[i]);
}

void Con_DrawInput (void)
{
	int		y;
	int		i;
	char	*text;

	if (key_dest != key_console && !con_forcedup)
		return;		// don't draw anything

	// AmiWind terminal line editor: the cursor sits inside the line, so draw
	// from a copy and leave the text after the cursor in place; the cursor
	// blinks over the character under it
	if (Key_ConsoleTerminal ())
	{
		char	line[MAXCMDLINE+1];
		int		len, start;
		Q_strcpy (line, key_lines[edit_line]);
		len = Q_strlen (line);
		for (i=len ; i<MAXCMDLINE ; i++)
			line[i] = ' ';
		line[MAXCMDLINE] = 0;
		if ((int)(realtime*con_cursorspeed)&1)
			line[key_linepos] = 11;
		else if (key_linepos >= len)
			line[key_linepos] = 10;
		start = key_linepos >= con_linewidth ? 1 + key_linepos - con_linewidth : 0;
		y = con_vislines-2*AW_ConsoleCharHeight();
		for (i=0 ; i<con_linewidth && start+i<MAXCMDLINE ; i++)
			AW_ConsoleCharacter ((i+1)*AW_ConsoleCharWidth(), y, line[start+i]);
		Con_DrawTarget (y);
		return;
	}

	text = key_lines[edit_line];

// add the cursor frame
	text[key_linepos] = 10+((int)(realtime*con_cursorspeed)&1);

// fill out remainder with spaces
	for (i=key_linepos+1 ; i< con_linewidth ; i++)
		text[i] = ' ';

//	prestep if horizontally scrolling
	if (key_linepos >= con_linewidth)
		text += 1 + key_linepos - con_linewidth;

// draw it
	y = con_vislines-2*AW_ConsoleCharHeight();

	for (i=0 ; i<con_linewidth ; i++)
		AW_ConsoleCharacter ((i+1)*AW_ConsoleCharWidth(), y, text[i]);
	Con_DrawTarget (y);

// remove cursor
	key_lines[edit_line][key_linepos] = 0;
}


/*
================
Con_DrawNotify

Draws the last few lines of output transparently over the game top
================
*/
void Con_DrawNotify (void)
{
	int		x, v;
	char	*text;
	int		i;
	float	time;
	extern char chat_buffer[];

	v = AW_RecorderLineShown ();	// below the recorder's version line (GAME-RECORDER-61)
	for (i= con_current-NUM_CON_TIMES+1 ; i<=con_current ; i++)
	{
		if (i < 0)
			continue;
		time = con_times[i % NUM_CON_TIMES];
		if (time == 0)
			continue;
		time = realtime - time;
		if (time > con_notifytime.value)
			continue;
		text = con_text + (i % con_totallines)*con_linewidth;

		clearnotify = 0;
		scr_copytop = 1;

		for (x = 0 ; x < con_linewidth ; x++)
			AW_ConsoleCharacter ((x+1)*AW_ConsoleCharWidth(), v, text[x]);

		v += AW_ConsoleCharHeight();
	}


	if (key_dest == key_message)
	{
		clearnotify = 0;
		scr_copytop = 1;

		x = 0;

		Draw_String (8, v, "say:");
		while(chat_buffer[x])
		{
			Draw_Character ( (x+5)<<3, v, chat_buffer[x]);
			x++;
		}
		Draw_Character ( (x+5)<<3, v, 10+((int)(realtime*con_cursorspeed)&1));
		v += 8;
	}

	if (v > con_notifylines)
		con_notifylines = v;
}

/*
================
Con_DrawConsole

Draws the console with the solid background
The typing input line at the bottom should only be drawn if typing is allowed
================
*/
/* the console help window (DBG-HELP-WINDOW-73, aw_helpwin.c; aw_console.c sets it): while it is open it is drawn in the
 * console's place and returns 1; NULL in fixtures without it */
int (*aw_console_help_draw)(void);
void Con_DrawConsole (int lines, qboolean drawinput)
{
	int				i, x, y;
	int				rows;
	char			*text;
	int				j;

	if (lines <= 0)
		return;
	if (aw_console_help_draw && aw_console_help_draw ())
		return;

// draw the background
	Draw_ConsoleBackground (lines);

// draw the text
	con_vislines = lines;

	rows = lines/AW_ConsoleCharHeight()-2;		// rows of text to draw
	y = lines - (rows+2)*AW_ConsoleCharHeight();	// may start slightly negative

	for (i= con_current - rows + 1 ; i<=con_current ; i++, y+=AW_ConsoleCharHeight() )
	{
		j = i - con_backscroll;
		if (j<0)
			j = 0;
		text = con_text + (j % con_totallines)*con_linewidth;

		for (x=0 ; x<con_linewidth ; x++)
			AW_ConsoleCharacter ((x+1)*AW_ConsoleCharWidth(), y, text[x]);
	}

// draw the input prompt, user text, and cursor if desired
	if (drawinput)
		Con_DrawInput ();
}


/*
==================
Con_NotifyBox
==================
*/
void Con_NotifyBox (char *text)
{
	double		t1, t2;

// during startup for sound / cd warnings
	con_must_show++;	// a box the player must answer: printed with the console stream off too
	Con_Printf("\n\n\35\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\37\n");

	Con_Printf ("%s", text);

	Con_Printf ("Press a key.\n");
	Con_Printf("\35\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\36\37\n");
	con_must_show--;

	key_count = -2;		// wait for a key down and up
	key_dest = key_console;

	do
	{
		t1 = Sys_FloatTime ();
		SCR_UpdateScreen ();
		Sys_SendKeyEvents ();
		t2 = Sys_FloatTime ();
		realtime += t2-t1;		// make the cursor blink
	} while (key_count < 0);

	Con_Printf ("\n");
	key_dest = key_game;
	realtime = 0;				// put the cursor back to invisible
}


/*
==============================================================================

THE CONSOLE STREAM (DEBUG-TEXT-STREAM-SWITCH-73)

==============================================================================
*/

/* the level for the Options menu (aw_menu.c) and dbg all (aw_hud.c): 2 on, 1 off, 0 silent; the setting's name stays here */
int Con_StreamLevel (void);
int Con_StreamLevel (void)
{
	return aw_consolestream.value >= CON_STREAM_ON ? CON_STREAM_ON :
		aw_consolestream.value >= CON_STREAM_OFF ? CON_STREAM_OFF : CON_STREAM_SILENT;
}
void Con_StreamSet (int level);
void Con_StreamSet (int level)
{
	Cvar_SetValue (aw_consolestream.name, level >= CON_STREAM_ON ? CON_STREAM_ON :
		level >= CON_STREAM_OFF ? CON_STREAM_OFF : CON_STREAM_SILENT);
}
static const char *Con_StreamName (int level)
{
	return level >= CON_STREAM_ON ? "on" : level >= CON_STREAM_OFF ? "off" : "silent";
}

/* the bench's line, timed N times at a level; asked > 0: as a reply a script asked for */
static double Con_StreamTime (int n, float level, int asked)
{
	double	t;
	int		i;

	aw_consolestream.value = level;
	con_asked_reply += asked;
	t = Sys_FloatTime ();
	for (i=0 ; i<n ; i++)
		Con_Printf ("Console bench %d: entity %d at %.1f %.1f %.1f\n", i, i*7, i*1.5, i*2.25, i*0.5);
	t = Sys_FloatTime () - t;
	con_asked_reply -= asked;
	return t*1000000.0/n;
}

/* dbg consolestream bench [N]: one line timed N times at each level: on (formatted, DEBUG.TXT, the remote log, the
 * scrollback; no notify line), off and silent (not formatted), and a reply a script asked for at silent (formatted, to
 * its result file and the remote log only); then Con_DrawNotify N times with four notify lines shown and with none:
 * the cost of a line and of the lines over the view, a frame. The bench's own lines stay in the scrollback and the
 * logs (and in the test mailbox's result when it runs from there); the counts of dbg consolestream status leave them
 * out. The results print at every level. */
static void Con_StreamBench (int n)
{
	keydest_t	dest = key_dest;
	int			(*step) (void) = aw_exec_step_running;
	unsigned long	kept[3];
	float		value = aw_consolestream.value, times[NUM_CON_TIMES];
	double		t, on, off, silent, reply, shown, none;
	int			i, quiet = con_notify_quiet, asked = con_asked_reply, remote = con_remote_asked, measurable;

	if (n < 10)
		n = 10;
	if (n > 1000)
		n = 1000;
	memcpy (kept, con_stream_prints, sizeof(kept));
	memcpy (times, con_times, sizeof(times));
	con_notify_quiet = 1;
	on = Con_StreamTime (n, CON_STREAM_ON, 0);
	key_dest = key_game;
	aw_exec_step_running = NULL;
	con_asked_reply = 0;
	con_remote_asked = 0;	// from the remote console too: its log only gets what the level lets through
	aw_consolestream.value = CON_STREAM_OFF;
	measurable = !Con_StreamWanted ();	// not from the test mailbox: it collects every line of its command
	off = Con_StreamTime (n, CON_STREAM_OFF, 0);
	silent = Con_StreamTime (n, CON_STREAM_SILENT, 0);
	reply = Con_StreamTime (n, CON_STREAM_SILENT, 1);
	key_dest = dest;
	aw_exec_step_running = step;
	con_asked_reply = asked;
	con_remote_asked = remote;
	aw_consolestream.value = value;
	con_notify_quiet = quiet;
	for (i=0 ; i<NUM_CON_TIMES ; i++)
		con_times[i] = realtime > 0 ? realtime : 1;
	t = Sys_FloatTime ();
	for (i=0 ; i<n ; i++)
		Con_DrawNotify ();
	shown = Sys_FloatTime () - t;
	memset (con_times, 0, sizeof(con_times));
	t = Sys_FloatTime ();
	for (i=0 ; i<n ; i++)
		Con_DrawNotify ();
	none = Sys_FloatTime () - t;
	memcpy (con_times, times, sizeof(times));
	memcpy (con_stream_prints, kept, sizeof(kept));
	con_must_show++;
	Con_Printf ("Console stream bench, %d each: a line %.1f us on; ", n, on);
	if (measurable)
		Con_Printf ("%.2f us off, %.2f us silent (not formatted); ", off, silent);
	else
		Con_Printf ("off and silent not measured here (the test mailbox collects this command's lines); ");
	Con_Printf ("a reply at silent %.1f us (its result file and the remote log only)\n", reply);
	Con_Printf ("Notify lines over the view: %.1f us a frame with 4 shown, %.1f us with none\n",
		shown*1000000.0/n, none*1000000.0/n);
	con_must_show--;
}

/* aw_consolestream_set on|off|silent|status|bench [N] (dbg consolestream, dbg verbose, dbg consoleout, dbg consolelog);
 * its own replies show at every level (a player who made it silent sees what he switched) */
static void Con_ConsoleStream_f (void)
{
	char	*a = Cmd_Argc () > 1 ? Cmd_Argv (1) : "status";
	double	minutes;
	int		level = -1;

	if (Cmd_Argc () <= 3 && !Q_strcasecmp (a, "bench"))
	{
		Con_StreamBench (Cmd_Argc () > 2 ? Q_atoi (Cmd_Argv (2)) : 200);
		return;
	}
	if (Cmd_Argc () > 2)
		a = "";
	if (!Q_strcasecmp (a, "on") || !Q_strcasecmp (a, "true"))
		level = CON_STREAM_ON;
	else if (!Q_strcasecmp (a, "off") || !Q_strcasecmp (a, "false"))
		level = CON_STREAM_OFF;
	else if (!Q_strcasecmp (a, "silent"))
		level = CON_STREAM_SILENT;
	con_must_show++;
	if (level >= 0)
	{
		Con_StreamSet (level);
		if (level == CON_STREAM_ON)
			Con_Printf ("Console stream on (saved).\n");
		else if (level == CON_STREAM_OFF)
			Con_Printf ("Console stream off (saved): only what you type here, what a script asks for, the game's own"
				" messages and errors to act on. dbg consolestream on or dbg all on brings it back; turn it on before"
				" reproducing a bug for a report. Results printed later with the console closed (dbg bench) are in"
				" their files, not on screen.\n");
		else
			Con_Printf ("Console stream silent (saved): only errors to act on and the game's own messages; replies"
				" a script asks for go to its result file and the remote log only. dbg consolestream on or dbg all on"
				" brings it back; turn it on before reproducing a bug for a report.\n");
	}
	else if (Q_strcasecmp (a, "status"))
		Con_Printf ("Usage: dbg consolestream on/off/silent/status/bench [N]\n");
	else
	{
		minutes = (Sys_FloatTime () - con_stream_since) / 60;
		Con_Printf ("Console stream: %s (aw_consolestream %d; saved; Options > Prefs > Console stream)\n",
			Con_StreamName (Con_StreamLevel ()), Con_StreamLevel ());
		Con_Printf ("Off, you still get the replies here at the console, replies a script asked for, the game's own"
			" messages and errors to act on. Silent, only the errors and the game's messages: a script's replies go"
			" to its result file and the remote log only\n");
		Con_Printf ("For a bug report: dbg consolestream on before reproducing (off or silent, the other lines are not"
			" in DEBUG.TXT or the remote log either); dbg all on brings it back too. Results printed later with the"
			" console closed (dbg bench) are in their files, not on screen.\n");
		Con_Printf ("Since start: %lu prints shown, %lu not formatted, %lu to the asker only, %.1f a minute\n",
			con_stream_prints[0], con_stream_prints[1], con_stream_prints[2], minutes > 0 ?
			(con_stream_prints[0] + con_stream_prints[1] + con_stream_prints[2]) / minutes : 0.0);
	}
	con_must_show--;
}

/* aw_remote_asked 1|0: the marks aw_remote.c puts around a command file's lines in the command buffer */
static void Con_RemoteAsked_f (void)
{
	con_remote_asked = Cmd_Argc () > 1 && Q_atoi (Cmd_Argv (1)) != 0;
}

/* a line the player must act on (aw_scene.c: a load error's block), printed at every level */
static void Con_PrintMust (const char *text)
{
	con_must_show++;
	Con_Printf ("%s", text);
	con_must_show--;
}

/* Host_Error's own line (host.c prints it plainly before aw_scene.c's AW_SceneHostError): when the level dropped it,
 * printed again as a line to act on, so it shows once at every level */
static void Con_HostErrorLine (const char *why)
{
	if (Con_StreamWanted () == 2)
		return;		// host.c's line went out
	con_must_show++;
	Con_Printf ("Host_Error: %s\n", why);
	con_must_show--;
}

void Con_StreamInit (void)
{
	extern void (*aw_scene_error_console) (const char *block);
	extern void (*aw_scene_host_error_line) (const char *why);

	Cvar_RegisterVariable (&aw_consolestream);
	con_stream_ready = 1;
	con_stream_since = Sys_FloatTime ();
	Cmd_AddCommand ("aw_consolestream_set", Con_ConsoleStream_f);
	Cmd_AddCommand ("aw_remote_asked", Con_RemoteAsked_f);
	aw_scene_error_console = Con_PrintMust;
	aw_scene_host_error_line = Con_HostErrorLine;
}
