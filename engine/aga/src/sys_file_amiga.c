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

#include "quakedef.h"
#include "errno.h"
#include "aw_spike.h"
#include <proto/dos.h>


#define MAX_HANDLES             10


/*
===============================================================================

FILE IO

===============================================================================
*/


FILE    *sys_handles[MAX_HANDLES];

int             findhandle (void)
{
	int             i;

	for (i=1 ; i<MAX_HANDLES ; i++)
		if (!sys_handles[i])
			return i;
	Sys_Error ("out of handles");
	return -1;
}

/*
================
filelength
================
*/
int filelength (FILE *f)
{
	int             pos;
	int             end;

	pos = ftell (f);
	fseek (f, 0, SEEK_END);
	end = ftell (f);
	fseek (f, pos, SEEK_SET);

	return end;
}

/*
================
Sys_FileSize

ROOM-FIRST-LOAD-SLOW-67: a file's length from its header block (Lock, Examine), without the walk of its extension
chain that filelength's seek to the end makes on FFS (one block per 36 KiB). -1 when the file system does not say.
================
*/
long Sys_FileSize (char *path)
{
	static struct FileInfoBlock	info __attribute__ ((aligned (4)));	/* Examine needs a longword-aligned block */
	BPTR	lock;
	long	bytes = -1;

	lock = Lock (path, ACCESS_READ);
	if (!lock)
		return -1;
	if (Examine (lock, &info) && info.fib_DirEntryType < 0)
		bytes = info.fib_Size;
	UnLock (lock);
	return bytes;
}

int Sys_FileOpenRead (char *path, int *hndl)
{
	FILE    *f;
	int             i;

	i = findhandle ();

	/* Binary data (paks, maps): "rb" (ENGINE-FOPEN-TEXT-MODE-35). */
	f = fopen(path, "rb");
	if (!f)
	{
		*hndl = -1;
		return -1;
	}
	sys_handles[i] = f;
	*hndl = i;

	return filelength(f);
}

int Sys_FileOpenWrite (char *path)
{
	FILE    *f;
	int             i;

	i = findhandle ();

	f = fopen(path, "wb");
	/* A full or write-protected volume is a refused write (screenshot,
	   COM_WriteFile), not a stopped program (ENGINE-WRITE-OPEN-SYSERROR-35). */
	if (!f)
	{
		Con_Printf ("Error opening %s: %s\n", path, strerror(errno));
		return -1;
	}
	sys_handles[i] = f;

	return i;
}

void Sys_FileClose (int handle)
{
	fclose (sys_handles[handle]);
	sys_handles[handle] = NULL;
}

void Sys_FileSeek (int handle, int position)
{

    if (fseek (sys_handles[handle], position, SEEK_SET)) {
        Sys_Error ("Error Sys_FileSeek");
    }
}

int Sys_FileRead (int handle, void *dest, int count)
{
	int got = fread (dest, 1, count, sys_handles[handle]);
	AW_SpikeFileRead (got);		/* ARRIVAL-LONG-FRAME-DEV6-59 */
	return got;
}

int Sys_FileWrite (int handle, void *data, int count)
{
	return fwrite (data, 1, count, sys_handles[handle]);
}

int     Sys_FileTime (char *path)
{
	FILE    *f;

	f = fopen(path, "rb");
	if (f)
	{
		fclose(f);
		return 1;
	}

	return -1;
}

void Sys_mkdir (char *path)
{
}
