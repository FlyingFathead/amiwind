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
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
#include "aw_remote.h"
#endif

void CL_FinishTimeDemo (void);

/*
==============================================================================

DEMO CODE

When a demo is playing back, all NET_SendMessages are skipped, and
NET_GetMessages are read from the demo file.

Whenever cl.time gets past the last received message, another message is
read from the demo file.
==============================================================================
*/

/*
==============
CL_StopPlayback

Called when a demo file runs out, or the user starts a game
==============
*/
void CL_StopPlayback (void)
{
	if (!cls.demoplayback)
		return;

	fclose (cls.demofile);
	cls.demoplayback = false;
	cls.demofile = NULL;
	cls.state = ca_disconnected;

	if (cls.timedemo)
		CL_FinishTimeDemo ();
}

/*
====================
CL_WriteDemoMessage

Dumps the current net message, prefixed by the length and view angles
====================
*/
void CL_WriteDemoMessage (void)
{
	int		len;
	int		i;
	float	f;

	len = LittleLong (net_message.cursize);
	fwrite (&len, 4, 1, cls.demofile);
	for (i=0 ; i<3 ; i++)
	{
		f = LittleFloat (cl.viewangles[i]);
		fwrite (&f, 4, 1, cls.demofile);
	}
	fwrite (net_message.data, net_message.cursize, 1, cls.demofile);
	fflush (cls.demofile);
}

/*
====================
CL_GetMessage

Handles recording and playback of demos, on top of NET_ code
====================
*/
extern int Loop_Grow (int receive, int message);	/* net_loop.c */
int CL_GetMessage (void)
{
    int r, i, size;
    float angles[3];

	if	(cls.demoplayback)
	{
	// decide if it is time to grab the next message
		if (cls.signon == SIGNONS)	// allways grab until fully connected
		{
			if (cls.timedemo)
			{
				if (host_framecount == cls.td_lastframe)
					return 0;		// allready read this frame's message
				cls.td_lastframe = host_framecount;
			// if this is the second frame, grab the real td_starttime
			// so the bogus time on the first frame doesn't count
				if (host_framecount == cls.td_startframe + 1)
					cls.td_starttime = realtime;
			}
			else if ( /* cl.time > 0 && */ cl.time <= cl.mtime[0])
			{
					return 0;		// don't need another message yet
			}
		}

    /* Never byte-swap a stale host-order length after EOF. In particular,
     * on a big-endian target a previous size of 1 becomes 0x01000000. */
        if (fread (&size, sizeof(size), 1, cls.demofile) != 1) {
            CL_StopPlayback ();
            return 0;
        }
        size = LittleLong (size);
        /* a frame message can be larger than MAX_MSGLEN on the game's own connection (NET-VIVEC-ENTITY-PACKET-
         * OVERFLOW-66): net_message grows to it (net_loop.c), up to the frame message's own bound */
        if (size <= 0 || size > 4194304 || (size > net_message.maxsize && !Loop_Grow (0, size))) {
            Con_Printf ("Invalid demo message size\n");
            CL_StopPlayback ();
            return 0;
        }
        if (fread (angles, sizeof(angles), 1, cls.demofile) != 1 ||
            fread (net_message.data, size, 1, cls.demofile) != 1) {
            Con_Printf ("Truncated demo message\n");
            CL_StopPlayback ();
            return 0;
        }
        net_message.cursize = size;
        VectorCopy (cl.mviewangles[0], cl.mviewangles[1]);
        for (i=0 ; i<3 ; i++)
            cl.mviewangles[0][i] = LittleFloat (angles[i]);

		return 1;
	}

	while (1)
	{
		r = NET_GetMessage (cls.netcon);

		if (r != 1 && r != 2)
			return r;

	// discard nop keepalive message
		if (net_message.cursize == 1 && net_message.data[0] == svc_nop)
			Con_Printf ("<-- server to client keepalive\n");
		else
			break;
	}

	if (cls.demorecording)
		CL_WriteDemoMessage ();

	return r;
}


/*
====================
CL_Stop_f

stop recording a demo
====================
*/
void CL_Stop_f (void)
{
	if (cmd_source != src_command)
		return;

	if (!cls.demorecording)
	{
		Con_Printf ("Not recording a demo.\n");
		return;
	}

// write a disconnect message to the demo file
	SZ_Clear (&net_message);
	MSG_WriteByte (&net_message, svc_disconnect);
	CL_WriteDemoMessage ();

// finish up
	fclose (cls.demofile);
	cls.demofile = NULL;
	cls.demorecording = false;
	Con_Printf ("Completed demo\n");
}

/*
====================
CL_Record_f

record <demoname> <map> [cd track]
====================
*/
void CL_Record_f (void)
{
	int		c;
	char	name[MAX_OSPATH];
	int		track;

	if (cmd_source != src_command)
		return;

	c = Cmd_Argc();
	if (c != 2 && c != 3 && c != 4)
	{
		Con_Printf ("record <demoname> [<map> [cd track]]\n");
		return;
	}

	if (strstr(Cmd_Argv(1), ".."))
	{
		Con_Printf ("Relative pathnames are not allowed.\n");
		return;
	}

	if (c == 2 && cls.state == ca_connected)
	{
		Con_Printf("Can not record - already connected to server\nClient demo recording must be started before connecting\n");
		return;
	}

// write the forced cd track number, or -1
	if (c == 4)
	{
		track = atoi(Cmd_Argv(3));
		Con_Printf ("Forcing CD track to %i\n", cls.forcetrack);
	}
	else
		track = -1;

	if (!COM_FormatPath (name, sizeof(name) - 4, "%s/%s", com_gamedir, Cmd_Argv(1)))
	{
		Con_Printf ("Demo path too long.\n");
		return;
	}

//
// start the map up
//
	if (c > 2)
		Cmd_ExecuteString ( va("map %s", Cmd_Argv(2)), src_command);

//
// open the demo file
//
	COM_DefaultExtension (name, ".dem");

	Con_Printf ("recording to %s.\n", name);
	cls.demofile = fopen (name, "wb");
	if (!cls.demofile)
	{
		Con_Printf ("ERROR: couldn't open.\n");
		return;
	}

	cls.forcetrack = track;
	fprintf (cls.demofile, "%i\n", cls.forcetrack);

	cls.demorecording = true;
}


/*
====================
CL_PlayDemo_f

play [demoname]
====================
*/
/* The text track header is bounded independently of binary messages. */
static int CL_ReadDemoTrack(FILE *file, int *track)
{
    int c, negative=0, digits=0;
    unsigned long value=0, limit;
    c=getc(file);
    if(c=='-'){negative=1;c=getc(file);}
    limit=negative?2147483648UL:2147483647UL;
    while(c!='\n') {
        if(c<'0' || c>'9' || ++digits>10 || value>(limit-(c-'0'))/10)
            return 0;
        value=value*10+(c-'0');c=getc(file);
    }
    if(!digits)return 0;
    *track=negative && value?-(int)(value-1)-1:(int)value;
    return 1;
}

void CL_PlayDemo_f (void)
{
	char	name[256];

	if (cmd_source != src_command)
		return;

	if (Cmd_Argc() != 2)
	{
		Con_Printf ("play <demoname> : plays a demo\n");
		return;
	}

//
// disconnect from server
//
	CL_Disconnect ();

//
// open the demo file
//
	if (!COM_FormatPath (name, sizeof(name) - 4, "%s", Cmd_Argv(1)))
	{
		Con_Printf ("Demo name too long.\n");
		return;
	}
	COM_DefaultExtension (name, ".dem");

	Con_Printf ("Playing demo from %s.\n", name);
	COM_FOpenFile (name, &cls.demofile);
	if (!cls.demofile)
	{
		Con_Printf ("ERROR: couldn't open.\n");
		cls.demonum = -1;		// stop demo loop
		return;
	}

#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
	/* before playback and before any of the demo is read: the serial debug link is closed for the rest of the run */
	AW_SerialDemoStarted ();
#endif
	cls.demoplayback = true;
	cls.state = ca_connected;
    if (!CL_ReadDemoTrack(cls.demofile, &cls.forcetrack)) {
        Con_Printf ("Invalid demo track header\n");
        CL_StopPlayback ();
    }
}

/*
====================
CL_FinishTimeDemo

====================
*/
/* AmiWind (aw_rcount.c): the renderer counters of the whole timedemo, printed and
 * appended to saves/timedemo-results.txt. NULL in fixtures without it. */
void (*aw_timedemo_done)(const char *demo, int frames, double seconds);
static char timedemo_name[64];

void CL_FinishTimeDemo (void)
{
	int		frames;
	float	time;

	cls.timedemo = false;

// the first frame didn't count
	frames = (host_framecount - cls.td_startframe) - 1;
	time = realtime - cls.td_starttime;
	if (!time)
		time = 1;
	Con_Printf ("%i frames %5.1f seconds %5.1f fps\n", frames, time, frames/time);
	if (aw_timedemo_done)
		aw_timedemo_done (timedemo_name, frames, time);
}

/*
====================
CL_TimeDemo_f

timedemo [demoname]
====================
*/
void CL_TimeDemo_f (void)
{
	if (cmd_source != src_command)
		return;

	if (Cmd_Argc() != 2)
	{
		Con_Printf ("timedemo <demoname> : gets demo speeds\n");
		return;
	}

    /* A manual timing run must not re-enter the startup demo loop when its
     * final disconnect arrives, even before any live connection was made. */
    cls.demonum = -1;
    Q_strcpy_bounded (timedemo_name, Cmd_Argv(1), sizeof(timedemo_name));
    CL_PlayDemo_f ();
    if (!cls.demoplayback)
        return;

// cls.td_starttime will be grabbed at the second frame of the demo, so
// all the loading time doesn't get counted

	cls.timedemo = true;
	cls.td_startframe = host_framecount;
	cls.td_lastframe = -1;		// get a new message this frame
}
