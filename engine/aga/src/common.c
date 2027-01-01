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
// common.c -- misc functions used in client and server

#include "quakedef.h"
#include "aw_spike.h"
#include "aw_blockfile.h"

#define NUM_SAFE_ARGVS  7

static char     *largv[MAX_NUM_ARGVS + NUM_SAFE_ARGVS + 1];
static char     *argvdummy = " ";

static char     *safeargvs[NUM_SAFE_ARGVS] =
	{"-stdvid", "-nolan", "-nosound", "-nocdaudio", "-nojoy", "-nomouse", "-dibonly"};

cvar_t  registered = {"registered","0"};
cvar_t  cmdline = {"cmdline","0", false, true};

qboolean        com_modified;   // set true if using non-id files

qboolean		proghack;

int             static_registered = 1;  // only for startup check, then set

qboolean		msg_suppress_1 = 0;

void COM_InitFilesystem (void);

// if a packfile directory differs from this, it is assumed to be hacked
#define PAK0_COUNT              339
#define PAK0_CRC                32981

char	com_token[1024];
int		com_argc;
char	**com_argv;

#define CMDLINE_LENGTH	256
char	com_cmdline[CMDLINE_LENGTH];

qboolean		standard_quake = true, rogue, hipnotic;

// this graphic needs to be in the pak file to use registered features
unsigned short pop[] =
{
 0x0000,0x0000,0x0000,0x0000,0x0000,0x0000,0x0000,0x0000
,0x0000,0x0000,0x6600,0x0000,0x0000,0x0000,0x6600,0x0000
,0x0000,0x0066,0x0000,0x0000,0x0000,0x0000,0x0067,0x0000
,0x0000,0x6665,0x0000,0x0000,0x0000,0x0000,0x0065,0x6600
,0x0063,0x6561,0x0000,0x0000,0x0000,0x0000,0x0061,0x6563
,0x0064,0x6561,0x0000,0x0000,0x0000,0x0000,0x0061,0x6564
,0x0064,0x6564,0x0000,0x6469,0x6969,0x6400,0x0064,0x6564
,0x0063,0x6568,0x6200,0x0064,0x6864,0x0000,0x6268,0x6563
,0x0000,0x6567,0x6963,0x0064,0x6764,0x0063,0x6967,0x6500
,0x0000,0x6266,0x6769,0x6a68,0x6768,0x6a69,0x6766,0x6200
,0x0000,0x0062,0x6566,0x6666,0x6666,0x6666,0x6562,0x0000
,0x0000,0x0000,0x0062,0x6364,0x6664,0x6362,0x0000,0x0000
,0x0000,0x0000,0x0000,0x0062,0x6662,0x0000,0x0000,0x0000
,0x0000,0x0000,0x0000,0x0061,0x6661,0x0000,0x0000,0x0000
,0x0000,0x0000,0x0000,0x0000,0x6500,0x0000,0x0000,0x0000
,0x0000,0x0000,0x0000,0x0000,0x6400,0x0000,0x0000,0x0000
};

/*


All of Quake's data access is through a hierchal file system, but the
contents of the file system can be transparently merged from several
sources.

The "base directory" is the path to the directory holding the
quake.exe and all game directories.  The sys_* files pass this to
host_init in quakeparms_t->basedir.  This can be overridden with the
"-basedir" command line parm to allow code debugging in a different
directory.  The base directory is only used during filesystem
initialization.

The "game directory" is the first tree on the search path and
directory that all generated files (savegames, screenshots, demos,
config files) will be saved to.  This can be overridden with the
"-game" command line parameter.  The game directory can never be
changed while quake is executing.  This is a precacution against
having a malicious server instruct clients to write files over areas
they shouldn't.

The "cache directory" is only used during development to save network
bandwidth, especially over ISDN / T1 lines.  If there is a cache
directory specified, when a file is found by the normal search path,
it will be mirrored into the cache directory, then opened there.



FIXME:
The file "parms.txt" will be read out of the game directory and
appended to the current command line arguments to allow different
games to initialize startup parms differently.  This could be used to
add a "-sspeed 22050" for the high quality sound edition.  Because
they are added at the end, they will not override an explicit setting
on the original command line.	 */

//============================================================================


// ClearLink is used for new headnodes
void ClearLink (link_t *l)
{
	l->prev = l->next = l;
}

void RemoveLink (link_t *l)
{
	l->next->prev = l->prev;
	l->prev->next = l->next;
}

void InsertLinkBefore (link_t *l, link_t *before)
{
	l->next = before;
	l->prev = before->prev;
	l->prev->next = l;
	l->next->prev = l;
}
void InsertLinkAfter (link_t *l, link_t *after)
{
	l->next = after->next;
	l->prev = after;
	l->prev->next = l;
	l->next->prev = l;
}

/*
============================================================================

					LIBRARY REPLACEMENT FUNCTIONS

============================================================================
*/

void Q_memset (void *dest, int fill, int count)
{
	int             i;

	if ( (((long)dest | count) & 3) == 0)
	{
		count >>= 2;
		fill = fill | (fill<<8) | (fill<<16) | (fill<<24);
		for (i=0 ; i<count ; i++)
			((int *)dest)[i] = fill;
	}
	else
		for (i=0 ; i<count ; i++)
			((byte *)dest)[i] = fill;
}

void Q_memcpy (void *dest, void *src, int count)
{
	int             i;

	if (( ( (long)dest | (long)src | count) & 3) == 0 )
	{
		count>>=2;
		for (i=0 ; i<count ; i++)
			((int *)dest)[i] = ((int *)src)[i];
	}
	else
		for (i=0 ; i<count ; i++)
			((byte *)dest)[i] = ((byte *)src)[i];
}

int Q_memcmp (void *m1, void *m2, int count)
{
	while(count)
	{
		count--;
		if (((byte *)m1)[count] != ((byte *)m2)[count])
			return -1;
	}
	return 0;
}

void Q_strcpy (char *dest, char *src)
{
	while (*src)
	{
		*dest++ = *src++;
	}
	*dest++ = 0;
}

void Q_strncpy (char *dest, char *src, int count)
{
	while (*src && count--)
	{
		*dest++ = *src++;
	}
	if (count)
		*dest++ = 0;
}

int Q_strlen (char *str)
{
	int             count;

	count = 0;
	while (str[count])
		count++;

	return count;
}

char *Q_strrchr(char *s, char c)
{
    int len = Q_strlen(s);
    s += len;
    while (len--)
	if (*--s == c) return s;
    return 0;
}

void Q_strcat (char *dest, char *src)
{
	dest += Q_strlen(dest);
	Q_strcpy (dest, src);
}

int Q_strcmp (char *s1, char *s2)
{
	while (1)
	{
		if (*s1 != *s2)
			return -1;              // strings not equal
		if (!*s1)
			return 0;               // strings are equal
		s1++;
		s2++;
	}

	return -1;
}

int Q_strncmp (char *s1, char *s2, int count)
{
	while (1)
	{
		if (!count--)
			return 0;
		if (*s1 != *s2)
			return -1;              // strings not equal
		if (!*s1)
			return 0;               // strings are equal
		s1++;
		s2++;
	}

	return -1;
}

int Q_strncasecmp (char *s1, char *s2, int n)
{
	int             c1, c2;

	while (1)
	{
		c1 = *s1++;
		c2 = *s2++;

		if (!n--)
			return 0;               // strings are equal until end point

		if (c1 != c2)
		{
			if (c1 >= 'a' && c1 <= 'z')
				c1 -= ('a' - 'A');
			if (c2 >= 'a' && c2 <= 'z')
				c2 -= ('a' - 'A');
			if (c1 != c2)
				return -1;              // strings not equal
		}
		if (!c1)
			return 0;               // strings are equal
//              s1++;
//              s2++;
	}

	return -1;
}

int Q_strcasecmp (char *s1, char *s2)
{
	return Q_strncasecmp (s1, s2, 99999);
}

int Q_atoi (char *str)
{
	int             val;
	int             sign;
	int             c;

	if (*str == '-')
	{
		sign = -1;
		str++;
	}
	else
		sign = 1;

	val = 0;

//
// check for hex
//
	if (str[0] == '0' && (str[1] == 'x' || str[1] == 'X') )
	{
		str += 2;
		while (1)
		{
			c = *str++;
			if (c >= '0' && c <= '9')
				val = (val<<4) + c - '0';
			else if (c >= 'a' && c <= 'f')
				val = (val<<4) + c - 'a' + 10;
			else if (c >= 'A' && c <= 'F')
				val = (val<<4) + c - 'A' + 10;
			else
				return val*sign;
		}
	}

//
// check for character
//
	if (str[0] == '\'')
	{
		return sign * str[1];
	}

//
// assume decimal
//
	while (1)
	{
		c = *str++;
		if (c <'0' || c > '9')
			return val*sign;
		val = val*10 + c - '0';
	}

	return 0;
}


/*
Q_atof: Quake's text to float, also used for entity fields, scene text and
console arguments instead of the C library atof: its strtod code executes
68040-unimplemented FPU instructions (ENGINE-FPSP-MISSING-31). Leading
white space and a plus sign are accepted, hexadecimal and 'c' character
forms are Quake's; decimals (with an optional exponent) go through
Q_strtod (aw_format.c), which scales the integer digits once by an exact
power of ten instead of dividing by ten per digit.
*/
float Q_atof (char *str)
{
	double			val;
	int             sign;
	int             c;

	while (*str == ' ' || *str == '\t' || *str == '\n' || *str == '\r')
		str++;
	if (*str == '-')
	{
		sign = -1;
		str++;
	}
	else
	{
		sign = 1;
		if (*str == '+')
			str++;
	}

	val = 0;

//
// check for hex
//
	if (str[0] == '0' && (str[1] == 'x' || str[1] == 'X') )
	{
		str += 2;
		while (1)
		{
			c = *str++;
			if (c >= '0' && c <= '9')
				val = (val*16) + c - '0';
			else if (c >= 'a' && c <= 'f')
				val = (val*16) + c - 'a' + 10;
			else if (c >= 'A' && c <= 'F')
				val = (val*16) + c - 'A' + 10;
			else
				return val*sign;
		}
	}

//
// check for character
//
	if (str[0] == '\'')
	{
		return sign * str[1];
	}

//
// assume decimal
//
	if ((str[0] < '0' || str[0] > '9') && str[0] != '.')
		return 0;
	val = Q_strtod (str, NULL);

	return val*sign;
}

/*
============================================================================

					BYTE ORDER FUNCTIONS

============================================================================
*/

qboolean        bigendien;

short   (*BigShort) (short l);
short   (*LittleShort) (short l);
int     (*BigLong) (int l);
int     (*LittleLong) (int l);
float   (*BigFloat) (float l);
float   (*LittleFloat) (float l);

short   ShortSwap (short l)
{
	byte    b1,b2;

	b1 = l&255;
	b2 = (l>>8)&255;

	return (b1<<8) + b2;
}

short   ShortNoSwap (short l)
{
	return l;
}

int    LongSwap (int l)
{
	byte    b1,b2,b3,b4;

	b1 = l&255;
	b2 = (l>>8)&255;
	b3 = (l>>16)&255;
	b4 = (l>>24)&255;

	return ((int)b1<<24) + ((int)b2<<16) + ((int)b3<<8) + b4;
}

int     LongNoSwap (int l)
{
	return l;
}

float FloatSwap (float f)
{
	union
	{
		float   f;
		byte    b[4];
	} dat1, dat2;


	dat1.f = f;
	dat2.b[0] = dat1.b[3];
	dat2.b[1] = dat1.b[2];
	dat2.b[2] = dat1.b[1];
	dat2.b[3] = dat1.b[0];
	return dat2.f;
}

float FloatNoSwap (float f)
{
	return f;
}

/*
==============================================================================

			MESSAGE IO FUNCTIONS

Handles byte ordering and avoids alignment errors
==============================================================================
*/

//
// writing functions
//

void MSG_WriteChar (sizebuf_t *sb, int c)
{
	byte    *buf;

#ifdef PARANOID
	if (c < -128 || c > 127)
		Sys_Error ("MSG_WriteChar: range error");
#endif

	buf = SZ_GetSpace (sb, 1);
	buf[0] = c;
}

void MSG_WriteByte (sizebuf_t *sb, int c)
{
	byte    *buf;

#ifdef PARANOID
	if (c < 0 || c > 255)
		Sys_Error ("MSG_WriteByte: range error");
#endif

	buf = SZ_GetSpace (sb, 1);
	buf[0] = c;
}

void MSG_WriteShort (sizebuf_t *sb, int c)
{
	byte    *buf;

#ifdef PARANOID
	if (c < ((short)0x8000) || c > (short)0x7fff)
		Sys_Error ("MSG_WriteShort: range error");
#endif

	buf = SZ_GetSpace (sb, 2);
	buf[0] = c&0xff;
	buf[1] = c>>8;
}

void MSG_WriteLong (sizebuf_t *sb, int c)
{
	byte    *buf;

	buf = SZ_GetSpace (sb, 4);
	buf[0] = c&0xff;
	buf[1] = (c>>8)&0xff;
	buf[2] = (c>>16)&0xff;
	buf[3] = c>>24;
}

void MSG_WriteFloat (sizebuf_t *sb, float f)
{
	union
	{
		float   f;
		int     l;
	} dat;


	dat.f = f;
	dat.l = LittleLong (dat.l);

	SZ_Write (sb, &dat.l, 4);
}

void MSG_WriteString (sizebuf_t *sb, char *s)
{
	if (!s)
		SZ_Write (sb, "", 1);
	else
		SZ_Write (sb, s, Q_strlen(s)+1);
}

void MSG_WriteCoord (sizebuf_t *sb, float f)
{
#if AW_COORD_BYTES == 3
	/* 24 bits of 1/256 units (aw_coord.h, CHIM-FRAME-COORD-RANGE-33) */
	AW_Coord24Encode (f, (unsigned char *)SZ_GetSpace (sb, 3));
#else
	MSG_WriteShort (sb, (int)(f*8));
#endif
}

void MSG_WriteAngle (sizebuf_t *sb, float f)
{
	MSG_WriteByte (sb, ((int)f*256/360) & 255);
}

//
// reading functions
//
int                     msg_readcount;
qboolean        msg_badread;

void MSG_BeginReading (void)
{
	msg_readcount = 0;
	msg_badread = false;
}

// returns -1 and sets msg_badread if no more characters are available
int MSG_ReadChar (void)
{
	int     c;

	if (msg_readcount+1 > net_message.cursize)
	{
		msg_badread = true;
		return -1;
	}

	c = (signed char)net_message.data[msg_readcount];
	msg_readcount++;

	return c;
}

int MSG_ReadByte (void)
{
	int     c;

	if (msg_readcount+1 > net_message.cursize)
	{
		msg_badread = true;
		return -1;
	}

	c = (unsigned char)net_message.data[msg_readcount];
	msg_readcount++;

	return c;
}

int MSG_ReadShort (void)
{
	int     c;

	if (msg_readcount+2 > net_message.cursize)
	{
		msg_badread = true;
		return -1;
	}

	c = (short)(net_message.data[msg_readcount]
	+ (net_message.data[msg_readcount+1]<<8));

	msg_readcount += 2;

	return c;
}

int MSG_ReadLong (void)
{
	int     c;

	if (msg_readcount+4 > net_message.cursize)
	{
		msg_badread = true;
		return -1;
	}

	c = net_message.data[msg_readcount]
	+ (net_message.data[msg_readcount+1]<<8)
	+ (net_message.data[msg_readcount+2]<<16)
	+ (net_message.data[msg_readcount+3]<<24);

	msg_readcount += 4;

	return c;
}

float MSG_ReadFloat (void)
{
	union
	{
		byte    b[4];
		float   f;
		int     l;
	} dat;

	dat.b[0] =      net_message.data[msg_readcount];
	dat.b[1] =      net_message.data[msg_readcount+1];
	dat.b[2] =      net_message.data[msg_readcount+2];
	dat.b[3] =      net_message.data[msg_readcount+3];
	msg_readcount += 4;

	dat.l = LittleLong (dat.l);

	return dat.f;
}

char *MSG_ReadString (void)
{
	static char     string[2048];
	int             l,c;

	l = 0;
	do
	{
		c = MSG_ReadChar ();
		if (c == -1 || c == 0)
			break;
		string[l] = c;
		l++;
	} while (l < sizeof(string)-1);

	string[l] = 0;

	return string;
}

float MSG_ReadCoord (void)
{
#if AW_COORD_BYTES == 3
	unsigned char b[3];
	int	i, c;
	for (i = 0; i < 3; i++)
	{
		c = MSG_ReadByte ();
		if (c < 0)
			return 0;	/* past the end: msg_badread is set */
		b[i] = (unsigned char)c;
	}
	return AW_Coord24Decode (b);
#else
	return MSG_ReadShort() * (1.0/8);
#endif
}

float MSG_ReadAngle (void)
{
	return MSG_ReadChar() * (360.0/256);
}



//===========================================================================

void SZ_Alloc (sizebuf_t *buf, int startsize)
{
	if (startsize < 256)
		startsize = 256;
	buf->data = Hunk_AllocName (startsize, "sizebuf");
	buf->maxsize = startsize;
	buf->cursize = 0;
}


void SZ_Free (sizebuf_t *buf)
{
//      Z_Free (buf->data);
//      buf->data = NULL;
//      buf->maxsize = 0;
	buf->cursize = 0;
}

void SZ_Clear (sizebuf_t *buf)
{
	buf->cursize = 0;
}

void *SZ_GetSpace (sizebuf_t *buf, int length)
{
	void    *data;

	if (buf->cursize + length > buf->maxsize)
	{
		if (!buf->allowoverflow)
			Sys_Error ("SZ_GetSpace: overflow without allowoverflow set");

		if (length > buf->maxsize)
			Sys_Error ("SZ_GetSpace: %i is > full buffer size", length);

		buf->overflowed = true;
		/* the buffer's owner catches the mark and says it once (NET-VIVEC-ENTITY-PACKET-OVERFLOW-66: the frame's
		 * message is dropped whole, never sent from its middle); here only with developer 1 */
		Con_DPrintf ("SZ_GetSpace: overflow\n");
		SZ_Clear (buf);
	}

	data = buf->data + buf->cursize;
	buf->cursize += length;

	return data;
}

void SZ_Write (sizebuf_t *buf, void *data, int length)
{
	Q_memcpy (SZ_GetSpace(buf,length),data,length);
}

void SZ_Print (sizebuf_t *buf, char *data)
{
	int             len;

	len = Q_strlen(data)+1;

// byte * cast to keep VC++ happy
	if (buf->data[buf->cursize-1])
		Q_memcpy ((byte *)SZ_GetSpace(buf, len),data,len); // no trailing 0
	else
		Q_memcpy ((byte *)SZ_GetSpace(buf, len-1)-1,data,len); // write over trailing 0
}


//============================================================================


/*
============
COM_SkipPath
============
*/
char *COM_SkipPath (char *pathname)
{
	char    *last;

	last = pathname;
	while (*pathname)
	{
		if (*pathname=='/')
			last = pathname+1;
		pathname++;
	}
	return last;
}

/*
============
COM_StripExtension
============
*/
void COM_StripExtension (char *in, char *out)
{
	while (*in && *in != '.')
		*out++ = *in++;
	*out = 0;
}

/*
============
COM_FileExtension
============
*/
char *COM_FileExtension (char *in)
{
	static char exten[8];
	int             i;

	while (*in && *in != '.')
		in++;
	if (!*in)
		return "";
	in++;
	for (i=0 ; i<7 && *in ; i++,in++)
		exten[i] = *in;
	exten[i] = 0;
	return exten;
}

/*
============
COM_FileBase
============
*/
/* ENGINE-FILEBASE-UNBOUNDED-35: out holds COM_FILEBASE_SIZE bytes (the hunk
 * tag buffers); longer names are cut. The old loop also walked before the
 * start of a name without a '/'. */
void COM_FileBase (char *in, char *out)
{
	char *start, *end, *p;
	int n;

	start = in;
	for (p = in; *p; p++)
		if (*p == '/')
			start = p + 1;
	end = NULL;
	for (p = start; *p; p++)
		if (*p == '.')
			end = p;
	if (!end)
		end = p;
	n = end - start;
	if (n < 1)
	{
		strcpy (out, "?model?");
		return;
	}
	if (n > COM_FILEBASE_SIZE - 1)
		n = COM_FILEBASE_SIZE - 1;
	memcpy (out, start, n);
	out[n] = 0;
}


/*
==================
COM_DefaultExtension
==================
*/
void COM_DefaultExtension (char *path, char *extension)
{
	char    *src;
//
// if path doesn't have a .EXT, append extension
// (extension should include the .)
//
	/* an empty path has no last character to walk back from
	   (ENGINE-MAP-NAME-OVERFLOW-35); callers leave room for the extension */
	if (!path[0])
	{
		strcat (path, extension);
		return;
	}
	src = path + strlen(path) - 1;

	while (*src != '/' && src != path)
	{
		if (*src == '.')
			return;                 // it has an extension
		src--;
	}

	strcat (path, extension);
}


/*
==============
COM_Parse

Parse a token out of a string
==============
*/
char *COM_Parse (char *data)
{
	int             c;
	int             len;

	len = 0;
	com_token[0] = 0;

	if (!data)
		return NULL;

// skip whitespace
skipwhite:
	while ( (c = *data) <= ' ')
	{
		if (c == 0)
			return NULL;                    // end of file;
		data++;
	}

// skip // comments
	if (c=='/' && data[1] == '/')
	{
		while (*data && *data != '\n')
			data++;
		goto skipwhite;
	}


// handle quoted strings specially
	if (c == '\"')
	{
		data++;
		while (1)
		{
			c = *data++;
			if (c=='\"' || !c)
			{
				com_token[len] = 0;
				return data;
			}
			/* a longer token is cut at the buffer, the input still consumed
			   (ENGINE-COM-TOKEN-UNBOUNDED-35) */
			if (len < (int)sizeof(com_token) - 1)
			{
				com_token[len] = c;
				len++;
			}
		}
	}

// parse single characters
	if (c=='{' || c=='}'|| c==')'|| c=='(' || c=='\'' || c==':')
	{
		com_token[len] = c;
		len++;
		com_token[len] = 0;
		return data+1;
	}

// parse a regular word
	do
	{
		if (len < (int)sizeof(com_token) - 1)
		{
			com_token[len] = c;
			len++;
		}
		data++;
		c = *data;
	if (c=='{' || c=='}'|| c==')'|| c=='(' || c=='\'' || c==':')
			break;
	} while (c>32);

	com_token[len] = 0;
	return data;
}


/*
================
COM_CheckParm

Returns the position (1 to argc-1) in the program's argument list
where the given parameter apears, or 0 if not present
================
*/
int COM_CheckParm (char *parm)
{
	int             i;

	for (i=1 ; i<com_argc ; i++)
	{
		if (!com_argv[i])
			continue;               // NEXTSTEP sometimes clears appkit vars.
		if (!Q_strcmp (parm,com_argv[i]))
			return i;
	}

	return 0;
}

/*
================
COM_CheckRegistered

Looks for the pop.txt file and verifies it.
Sets the "registered" cvar.
Immediately exits out if an alternate game was attempted to be started without
being registered.
================
*/
void COM_CheckRegistered (void)
{
	int             h;
	unsigned short  check[128];
	int                     i;

	COM_OpenFile("gfx/pop.lmp", &h);
	static_registered = 0;

	if (h == -1)
	{
#if WINDED
	Sys_Error ("This dedicated server requires a full registered copy of Quake");
#endif
		Con_Printf ("Playing shareware version.\n");
		if (com_modified)
			Sys_Error ("You must have the registered version to use modified games");
		return;
	}

	Sys_FileRead (h, check, sizeof(check));
	COM_CloseFile (h);

	for (i=0 ; i<128 ; i++)
		if (pop[i] != (unsigned short)BigShort (check[i]))
			Sys_Error ("Corrupted data file.");

	Cvar_Set ("cmdline", com_cmdline);
	Cvar_Set ("registered", "1");
	static_registered = 1;
	Con_Printf ("Playing registered version.\n");
}


void COM_Path_f (void);


/*
================
COM_InitArgv
================
*/
void COM_InitArgv (int argc, char **argv)
{
	qboolean        safe;
	int             i, j, n;

// reconstitute the command line for the cmdline externally visible cvar
	n = 0;

	for (j=0 ; (j<MAX_NUM_ARGVS) && (j< argc) ; j++)
	{
		i = 0;

		while ((n < (CMDLINE_LENGTH - 1)) && argv[j][i])
		{
			com_cmdline[n++] = argv[j][i++];
		}

		if (n < (CMDLINE_LENGTH - 1))
			com_cmdline[n++] = ' ';
		else
			break;
	}

	com_cmdline[n] = 0;

	safe = false;

	for (com_argc=0 ; (com_argc<MAX_NUM_ARGVS) && (com_argc < argc) ;
		 com_argc++)
	{
		largv[com_argc] = argv[com_argc];
		if (!Q_strcmp ("-safe", argv[com_argc]))
			safe = true;
	}

	if (safe)
	{
	// force all the safe-mode switches. Note that we reserved extra space in
	// case we need to add these, so we don't need an overflow check
		for (i=0 ; i<NUM_SAFE_ARGVS ; i++)
		{
			largv[com_argc] = safeargvs[i];
			com_argc++;
		}
	}

	largv[com_argc] = argvdummy;
	com_argv = largv;

	if (COM_CheckParm ("-rogue"))
	{
		rogue = true;
		standard_quake = false;
	}

	if (COM_CheckParm ("-hipnotic"))
	{
		hipnotic = true;
		standard_quake = false;
	}
}


/*
================
COM_Init
================
*/
void COM_Init (char *basedir)
{
	byte    swaptest[2] = {1,0};

// set the byte swapping variables in a portable manner
	if ( *(short *)swaptest == 1)
	{
		bigendien = false;
		BigShort = ShortSwap;
		LittleShort = ShortNoSwap;
		BigLong = LongSwap;
		LittleLong = LongNoSwap;
		BigFloat = FloatSwap;
		LittleFloat = FloatNoSwap;
	}
	else
	{
		bigendien = true;
		BigShort = ShortNoSwap;
		LittleShort = ShortSwap;
		BigLong = LongNoSwap;
		LittleLong = LongSwap;
		BigFloat = FloatNoSwap;
		LittleFloat = FloatSwap;
	}

	Cvar_RegisterVariable (&registered);
	Cvar_RegisterVariable (&cmdline);
	Cmd_AddCommand ("path", COM_Path_f);

	COM_InitFilesystem ();
	/* Standalone AmiWind content; no Quake game data is loaded. */
	static_registered = 1;
	Cvar_Set ("registered", "1");
}


/*
============
va

does a varargs printf into a temp buffer, so I don't need to have
varargs versions of all text functions.
Bounded to the buffer (ENGINE-VA-UNBOUNDED-35); longer text is cut.
============
*/
char    *va(char *format, ...)
{
	va_list         argptr;
	static char             string[1024];

	va_start (argptr, format);
	vsnprintf (string, sizeof(string), format, argptr);
	va_end (argptr);

	return string;
}


/// just for debugging
int     memsearch (byte *start, int count, int search)
{
	int             i;

	for (i=0 ; i<count ; i++)
		if (start[i] == search)
			return i;
	return -1;
}

/*
=============================================================================

QUAKE FILESYSTEM

=============================================================================
*/

int     com_filesize;


//
// in memory
//

typedef struct
{
	char    name[MAX_QPATH];
	int             filepos, filelen;
} packfile_t;

typedef struct pack_s
{
	char    filename[MAX_OSPATH];
	int             handle;
	int             numfiles;
	packfile_t      *files;
} pack_t;

//
// on disk
//
typedef struct
{
	char    name[56];
	int             filepos, filelen;
} dpackfile_t;

typedef struct
{
	char    id[4];
	int             dirofs;
	int             dirlen;
} dpackheader_t;

#define MAX_FILES_IN_PACK       2048

char    com_cachedir[MAX_OSPATH];
char    com_gamedir[MAX_OSPATH];

typedef struct searchpath_s
{
	char    filename[MAX_OSPATH];
	pack_t  *pack;          // only one of filename / pack will be used
	struct searchpath_s *next;
} searchpath_t;

searchpath_t    *com_searchpaths;

/*
============
COM_Path_f

============
*/
void COM_Path_f (void)
{
	searchpath_t    *s;

	Con_Printf ("Current search path:\n");
	for (s=com_searchpaths ; s ; s=s->next)
	{
		if (s->pack)
		{
			Con_Printf ("%s (%i files)\n", s->pack->filename, s->pack->numfiles);
		}
		else
			Con_Printf ("%s\n", s->filename);
	}
}

/*
============
COM_WriteFile

The filename will be prefixed by the current game directory
============
*/
/*
============
COM_FormatPath

Bounded path formatting. Returns false, leaving an empty string, when the
result does not fit, so callers report a too-long path instead of using a
cut-off one or writing past the buffer.
============
*/
qboolean COM_FormatPath (char *out, int size, const char *format, ...)
{
	va_list	argptr;
	int		n;

	va_start (argptr, format);
	n = vsnprintf (out, size, format, argptr);
	va_end (argptr);
	if (n < 0 || n >= size)
	{
		if (size > 0)
			out[0] = 0;
		return false;
	}
	return true;
}

void COM_WriteFile (char *filename, void *data, int len)
{
	int             handle;
	char    name[MAX_OSPATH];
	qboolean	fits;

#ifdef AMIGA
	if (strlen(com_gamedir) == 0 ||
	    com_gamedir[strlen(com_gamedir)-1] == ':')
		fits = COM_FormatPath (name, sizeof(name), "%s%s", com_gamedir, filename);
	else
		fits = COM_FormatPath (name, sizeof(name), "%s/%s", com_gamedir, filename);
#else
	fits = COM_FormatPath (name, sizeof(name), "%s/%s", com_gamedir, filename);
#endif
	if (!fits)
	{
		Sys_Printf ("COM_WriteFile: path too long for %s\n", filename);
		return;
	}

	handle = Sys_FileOpenWrite (name);
	if (handle == -1)
	{
		Sys_Printf ("COM_WriteFile: failed on %s\n", name);
		return;
	}

	Sys_Printf ("COM_WriteFile: %s\n", name);
	Sys_FileWrite (handle, data, len);
	Sys_FileClose (handle);
}


/*
============
COM_CreatePath

Only used for CopyFile
============
*/
void    COM_CreatePath (char *path)
{
	char    *ofs;

	for (ofs = path+1 ; *ofs ; ofs++)
	{
		if (*ofs == '/')
		{       // create the directory
			*ofs = 0;
			Sys_mkdir (path);
			*ofs = '/';
		}
	}
}


/*
===========
COM_CopyFile

Copies a file over from the net to the local cache, creating any directories
needed.  This is for the convenience of developers using ISDN from home.
===========
*/
void COM_CopyFile (char *netpath, char *cachepath)
{
	int             in, out;
	int             remaining, count;
	char    buf[4096];

	remaining = Sys_FileOpenRead (netpath, &in);
	COM_CreatePath (cachepath);     // create directories up to the cache file
	out = Sys_FileOpenWrite (cachepath);
	if (out == -1)
	{
		Sys_FileClose (in);
		return;
	}

	while (remaining)
	{
		if (remaining < sizeof(buf))
			count = remaining;
		else
			count = sizeof(buf);
		Sys_FileRead (in, buf, count);
		Sys_FileWrite (out, buf, count);
		remaining -= count;
	}

	Sys_FileClose (in);
	Sys_FileClose (out);
}

/*
===========
AmiWind file aliases (IMAGE-DUPLICATE-FILES-46; written by tools/payload_share.py, builder option
--file-aliases on): byte-identical payload files are stored once and their other names listed in
id1/file-aliases.txt (Amiga FFS has no links). A name that no search path has is looked up here and the
stored copy is opened instead, so a payload without the table behaves exactly as before. Format (ASCII,
LF): "AWALIAS1 <stored> <aliases>", one stored name per line, then one "<alias>TAB<stored index>" line per
alias, sorted by COM_AliasCompare. Memory: the table text plus 8 bytes per alias and 4 per stored name.
===========
*/
#define COM_ALIAS_FILE "file-aliases.txt"
#define COM_ALIAS_NAME 63
typedef struct {char *name,*target;} com_alias_t;
static com_alias_t *com_aliases;
static int com_alias_count;
/* Case-insensitive ASCII order (a-z read as A-Z, as Quake's Q_strncasecmp folds case). */
static int COM_AliasCompare (const char *a, const char *b)
{
	int c1, c2;
	do {
		c1 = (unsigned char)*a++;
		c2 = (unsigned char)*b++;
		if (c1 >= 'a' && c1 <= 'z')
			c1 -= 'a' - 'A';
		if (c2 >= 'a' && c2 <= 'z')
			c2 -= 'a' - 'A';
	} while (c1 == c2 && c1);
	return c1 - c2;
}
/* One line of the table at *at, its newline replaced by a NUL; NULL for a malformed line. */
static char *COM_AliasLine (char **at, char *end)
{
	char *line = *at, *p;
	for (p = line ; p < end && *p != '\n' ; p++)
		if ((unsigned char)*p < 32 && *p != '\t')
			return NULL;
	if (p >= end || p == line || p - line > COM_ALIAS_NAME + 6)
		return NULL;
	*p = 0;
	*at = p + 1;
	return line;
}
static int COM_AliasNumber (const char *text, int limit)
{
	int value = 0;
	if (!*text)
		return -1;
	for ( ; *text ; text++) {
		if (*text < '0' || *text > '9' || value > limit / 10)
			return -1;
		value = value * 10 + (*text - '0');
	}
	return value <= limit ? value : -1;
}
/* Read the table TEXT (BYTES long, NUL after it) in place; returns the alias count, 0 for a bad table. */
int COM_ParseFileAliases (char *text, int bytes)
{
	char *at, *end, *line, *tab, *previous = NULL, **stored;
	int targets, aliases, i, index;
	com_aliases = NULL;
	com_alias_count = 0;
	end = text + bytes;
	at = text;
	/* The whole table is checked before any of it is used: a bad table gives no aliases. */
	if (!(line = COM_AliasLine (&at, end)) || strncmp (line, "AWALIAS1 ", 9))
		goto bad;
	if (!(tab = strchr (line + 9, ' ')))
		goto bad;
	*tab = 0;
	targets = COM_AliasNumber (line + 9, 8192);
	aliases = COM_AliasNumber (tab + 1, 16384);
	if (targets < 1 || aliases < 1)
		goto bad;
	stored = Hunk_AllocName (targets * (int)sizeof(char *), "aliases");
	for (i = 0 ; i < targets ; i++)
		if (!(stored[i] = COM_AliasLine (&at, end)) || strchr (stored[i], '\t') || strlen (stored[i]) > COM_ALIAS_NAME)
			goto bad;
	com_aliases = Hunk_AllocName (aliases * (int)sizeof(com_alias_t), "aliases");
	for (i = 0 ; i < aliases ; i++) {
		if (!(line = COM_AliasLine (&at, end)) || !(tab = strchr (line, '\t')) || tab == line)
			goto bad;
		*tab = 0;
		if (strlen (line) > COM_ALIAS_NAME || (index = COM_AliasNumber (tab + 1, targets - 1)) < 0)
			goto bad;
		if (previous && COM_AliasCompare (previous, line) >= 0)
			goto bad;
		com_aliases[i].name = previous = line;
		com_aliases[i].target = stored[index];
	}
	if (at != end)
		goto bad;
	com_alias_count = aliases;
	Con_Printf ("File aliases: %d names for %d stored files\n", aliases, targets);
	return aliases;
bad:
	com_aliases = NULL;
	com_alias_count = 0;
	Con_Printf ("Ignoring an invalid %s: no file aliases\n", COM_ALIAS_FILE);
	return 0;
}
static int com_find_quiet;   /* set while probing an optional file: a miss is not reported */
/* the stdio buffer of a file COM_FOpenFile opens from a directory (0: 16 KiB); a caller that only binary-searches the
 * file sets a small one around its open (TRADEHOUSE-LONG-FRAME-59: each search step refilled the whole buffer).
 * Defined in aw_fopenbuf.c. */
extern int com_fopen_buffer;
static void COM_InitFileAliases (void)
{
	char *text;
	com_aliases = NULL;
	com_alias_count = 0;
	com_find_quiet = 1;          /* default builds have no table: no "can't find" line at startup */
	text = (char *)COM_LoadHunkFile (COM_ALIAS_FILE);
	com_find_quiet = 0;
	if (text)
		COM_ParseFileAliases (text, com_filesize);
}
/* The stored name of FILENAME, or NULL when it is no alias. */
char *COM_FileAliasTarget (char *filename)
{
	int low = 0, high = com_alias_count - 1, middle, order;
	while (low <= high) {
		middle = (low + high) / 2;
		order = COM_AliasCompare (filename, com_aliases[middle].name);
		if (!order)
			return com_aliases[middle].target;
		if (order < 0)
			high = middle - 1;
		else
			low = middle + 1;
	}
	return NULL;
}

/*
===========
AmiWind crowded folders (FILE-LOOKUPS-FEWER-SHORTER-79; written by tools/disk_folders.py): the disk image spreads the files
that lie directly in a crowded folder over 72 subfolders, one per hash chain of a folder on FFS, and lists those folders in
id1/file-folders.txt: "AWFOLDERS1 72", then one prefix a line ("progs/", or "doors-" for the loose files doors-*). A file
a row names is looked for in its subfolder, then at its plain path; without the list every file is at its plain path.
===========
*/
#define COM_FOLDER_FILE "file-folders.txt"
#define COM_FOLDER_ROWS 24
#define COM_FOLDER_PREFIX 31
static char *com_folders[COM_FOLDER_ROWS];
static int com_folder_count;
/* Read the list TEXT (BYTES long, NUL after it) in place; returns its rows, 0 for a bad list (then none is used). */
int COM_ParseFileFolders (char *text, int bytes)
{
	char *at = text, *line;
	int n = 0;
	com_folder_count = 0;
	if (!(line = COM_AliasLine (&at, text + bytes)) || strcmp (line, "AWFOLDERS1 72"))
		n = -1;
	while (n >= 0 && at != text + bytes)
		if (n == COM_FOLDER_ROWS || !(line = COM_AliasLine (&at, text + bytes)) || strlen (line) > COM_FOLDER_PREFIX)
			n = -1;
		else
			com_folders[n++] = line;
	if (n <= 0)
	{
		Con_Printf ("Ignoring an invalid %s: files are looked for at their plain paths\n", COM_FOLDER_FILE);
		return 0;
	}
	Con_Printf ("File folders: %d crowded folders in subfolders\n", n);
	return com_folder_count = n;
}
/* FILENAME as it lies in its subfolder into OUT (SIZE bytes); 0 when no row names it or it has no room. */
int COM_FolderPath (const char *filename, char *out, int size)
{
	const char *base, *p, *row;
	unsigned long hash = 2166136261UL;
	int i, c, length = 0;
	for (i = 0 ; i < com_folder_count ; i++)
	{
		for (row = com_folders[i], p = filename ; *row && (*p >= 'A' && *p <= 'Z' ? *p + 32 : *p) == *row ; row++, p++)
			;
		if (!*row && *p && !strchr (p, '/') && !strchr (p, '\\'))
			break;
	}
	if (i == com_folder_count)
		return 0;
	for (base = p = filename ; *p ; p++, length++)
		if (*p == '/')
			base = p + 1;
	if (length + 4 > size)
		return 0;
	for (p = base ; *p ; p++)	/* FNV-1a of the name as the file system compares it */
	{
		c = (unsigned char)*p;
		if (c >= 'a' && c <= 'z')
			c -= 32;
		hash = ((hash ^ (unsigned long)c) * 16777619UL) & 0xffffffffUL;
	}
	i = (int)((hash >> 16) % 72);
	memcpy (out, filename, (size_t)(base - filename));
	out += base - filename;
	*out++ = (char)('a' + i / 13);
	*out++ = (char)('a' + i % 13);
	*out++ = '/';
	strcpy (out, base);
	return 1;
}
static void COM_InitFileFolders (void)
{
	char *text;
	com_folder_count = 0;
	com_find_quiet = 1;	/* an image of an earlier version has no list */
	text = (char *)COM_LoadHunkFile (COM_FOLDER_FILE);
	com_find_quiet = 0;
	if (text)
		COM_ParseFileFolders (text, com_filesize);
}

static int COM_FindFileIn (char *filename, int *handle, FILE **file);
static long com_file_start;	/* where the file opened last begins (a pack's member; 0: a file of its own) */
/*
===========
COM_FindFile

Finds the file in the search path.
Sets com_filesize and one of handle or file
AmiWind: a name no search path has is tried once more as its stored copy (file aliases above).
===========
*/
int COM_FindFile (char *filename, int *handle, FILE **file)
{
	char *stored;
	double disk_t0;
	int found;
	AW_DISK_BEGIN (disk_t0);	/* FRAME-WAIT-COUNTERS-59: the lookups' Locks and opens are disk wait */
#ifdef AMIGA
	/* FILE-LOOKUPS-FEWER-SHORTER-79: the name asked last, its file closed a moment ago and nothing opened since: the same
	 * file back at its first byte (aw_fopenbuf.c), no search and no length; not counted as a lookup */
	if (file && (*file = AW_KeptAgain (filename, &found, &com_file_start)) != NULL)
	{
		if (!fseek (*file, com_file_start, SEEK_SET))
		{
			com_filesize = found;
			AW_DISK_END (disk_t0);
			if (aw_load_disk_tick)
				aw_load_disk_tick ();
			return found;
		}
		fclose (*file);
		*file = NULL;
	}
#endif
	found = COM_FindFileIn (filename, handle, file);
	if (found < 0 && (stored = COM_FileAliasTarget (filename)) != NULL)
		found = COM_FindFileIn (stored, handle, file);
#ifdef AMIGA
	if (file && found >= 0 && *file)
		AW_KeptOpened (*file, filename, found, com_file_start);
#endif
	AW_DISK_END (disk_t0);
	AW_SpikeFile (filename, found >= 0);	/* ARRIVAL-LONG-FRAME-DEV6-59: file work per frame */
#ifdef AMIGA
	/* ARRIVAL-LONG-FRAME-DEV6-59: a long run of file lookups inside one frame keeps the remote state's heartbeat
	 * (ticks) going, at most twice a second (aw_remote.c AW_RemoteBusy), so a test session tells it from a stall */
	{
		extern void (*S_ExtraUpdateHook)(void);
		if (S_ExtraUpdateHook)
			S_ExtraUpdateHook ();
	}
	/* LOADING-PROGRESS-BAR-73: under the loading plaque a lookup (a Lock on each search path) is a tick of the load,
	 * as its opens, reads and seeks are (aw_spike.h aw_load_disk_tick) */
	if (aw_load_disk_tick)
		aw_load_disk_tick ();
#endif
	if (found < 0 && !com_find_quiet) {
		Sys_Printf ("FindFile: can't find %s\n", filename);
		fflush(stdout);
	}
	return found;
}

/* NAME in the search directory FOLDER; false when the path is too long */
static qboolean COM_NetPath (char *netpath, int size, char *folder, char *name)
{
#ifdef AMIGA
	if (strlen(folder) == 0 || folder[strlen(folder)-1] == ':')
		return COM_FormatPath (netpath, size, "%s%s", folder, name);
#endif
	return COM_FormatPath (netpath, size, "%s/%s", folder, name);
}

static int COM_FindFileIn (char *filename, int *handle, FILE **file)
{
	char            inner[MAX_OSPATH];	/* the name in the subfolder of its crowded folder */
	qboolean        split;
	searchpath_t    *search;
	char            netpath[MAX_OSPATH];
	char            cachepath[MAX_OSPATH];
	pack_t          *pak;
	int                     i;
	int                     findtime, cachetime;

	if (file && handle)
		Sys_Error ("COM_FindFile: both handle and file set");
	if (!file && !handle)
		Sys_Error ("COM_FindFile: neither handle or file set");

//
// search through the path, one element at a time
//
	com_file_start = 0;
	split = COM_FolderPath (filename, inner, sizeof(inner));
	search = com_searchpaths;
	if (proghack)
	{	// gross hack to use quake 1 progs with quake 2 maps
		if (!strcmp(filename, "progs.dat"))
			search = search->next;
	}

	for ( ; search ; search = search->next)
	{
	// is the element a pak file?
		if (search->pack)
		{
		// look through all the pak file elements
			pak = search->pack;
			for (i=0 ; i<pak->numfiles ; i++)
				if (!strcmp (pak->files[i].name, filename))
				{       // found it!
					Sys_Printf ("PackFile: %s : %s\n",pak->filename, filename);
					if (handle)
					{
						*handle = pak->handle;
						Sys_FileSeek (pak->handle, pak->files[i].filepos);
					}
					else
					{       // open a new file on the pakfile
						*file = fopen (pak->filename, "rb");
						if (*file)
							fseek (*file, pak->files[i].filepos, SEEK_SET);
						com_file_start = pak->files[i].filepos;
					}
					com_filesize = pak->files[i].filelen;
					return com_filesize;
				}
		}
		else
		{
	// check a file in the directory tree
			if (!static_registered)
			{       // if not a registered version, don't ever go beyond base
				if ( strchr (filename, '/') || strchr (filename,'\\'))
					continue;
			}

			/* ARRIVAL-LONG-FRAME-DEV6-59: a FILE asked for without a cache folder is opened once: the open is the
			 * existence check, the length from the open file (it was a test open, an open for the length and this
			 * open: three AmigaDOS opens per file, about 70 ms in the emulator) */
#ifdef AMIGA
			if (file && !com_cachedir[0])
			{
				extern int filelength (FILE *f);	/* sys_file_amiga.c */
				extern long Sys_FileSize (char *path);	/* sys_file_amiga.c */
				extern long com_fopen_expect;		/* chim/chim_world.c */
				*file = split && COM_NetPath (netpath, sizeof(netpath), search->filename, inner) ? fopen (netpath, "rb") : NULL;
				if (!*file && COM_NetPath (netpath, sizeof(netpath), search->filename, filename))
					*file = fopen (netpath, "rb");
				if (!*file)
					continue;
				/* SEYDA-READ-SLOW-31, as below; before any read. A caller that reads small rows at random places
				 * (a binary search on disk) asks for a small buffer: com_fopen_buffer (every refill reads it whole);
				 * one that keeps the file open and reads only whole pieces asks for none (-1, aw_fopenbuf.c) */
				if (com_fopen_buffer < 0)
					setvbuf (*file, NULL, _IONBF, 0);
				else
					setvbuf (*file, NULL, _IOFBF, com_fopen_buffer > 0 ? com_fopen_buffer : 16384);
				/* The length from the file system (the file's header block, in the disk buffers since the open;
				 * ROOM-FIRST-LOAD-SLOW-67 for the large CHIM packs, FILE-LOOKUPS-FEWER-SHORTER-79 for every file);
				 * the seek to the end, which walks the file's whole extension chain on FFS (a block per 36 KiB:
				 * about 600 for areas.awa), only when the file system does not say, or says more than a
				 * caller that knows the size expects (chim_world.c Chim_File: its index row). Less is a packed
				 * file's (aw_blockfile.h), which the caller checks against its own rows */
				com_filesize = (int)Sys_FileSize (netpath);
				if (com_filesize == 0 || (com_fopen_expect >= 0 && com_filesize > com_fopen_expect))
					com_filesize = -1;
				if (com_filesize < 0)
					com_filesize = filelength (*file);
				return com_filesize;
			}
#endif
			findtime = split && COM_NetPath (netpath, sizeof(netpath), search->filename, inner) ? Sys_FileTime (netpath) : -1;
			if (findtime == -1 && COM_NetPath (netpath, sizeof(netpath), search->filename, filename))
				findtime = Sys_FileTime (netpath);
			if (findtime == -1)
				continue;

		// see if the file needs to be updated in the cache
			if (!com_cachedir[0])
				strcpy (cachepath, netpath);
			else
			{
#if defined(_WIN32)
				if ((strlen(netpath) < 2) || (netpath[1] != ':'))
					sprintf (cachepath,"%s%s", com_cachedir, netpath);
				else
					sprintf (cachepath,"%s%s", com_cachedir, netpath+2);
#else
				if (!COM_FormatPath (cachepath, sizeof(cachepath), "%s%s", com_cachedir, netpath))
					strcpy (cachepath, netpath);	// too long to cache: use in place
#endif

				cachetime = Sys_FileTime (cachepath);

				if (cachetime < findtime)
					COM_CopyFile (netpath, cachepath);
				strcpy (netpath, cachepath);
			}

			Sys_Printf ("FindFile: %s\n",netpath);
			com_filesize = Sys_FileOpenRead (netpath, &i);
			if (handle)
				*handle = i;
			else
			{
				Sys_FileClose (i);
				*file = fopen (netpath, "rb");
				/* AmiWind: the C library reads through 1 KiB by default, one
				 * AmigaDOS call per KiB. 16 KiB halves map read time
				 * (SEYDA-READ-SLOW-31); larger buffers gained nothing overall. None asked (-1, aw_fopenbuf.c):
				 * unbuffered. */
				if (*file && com_fopen_buffer < 0)
					setvbuf (*file, NULL, _IONBF, 0);
				else if (*file)
					setvbuf (*file, NULL, _IOFBF, com_fopen_buffer > 0 ? com_fopen_buffer : 16384);
			}
			return com_filesize;
		}

	}

	if (handle)
		*handle = -1;
	else
		*file = NULL;
	com_filesize = -1;
	return -1;
}


/*
===========
COM_OpenFile

filename never has a leading slash, but may contain directory walks
returns a handle and a length
it may actually be inside a pak file
===========
*/
int COM_OpenFile (char *filename, int *handle)
{
	return COM_FindFile (filename, handle, NULL);
}

/*
===========
COM_FOpenFile

If the requested file is inside a packfile, a new FILE * will be opened
into the file.
===========
*/
int COM_FOpenFile (char *filename, FILE **file)
{
	return COM_FindFile (filename, NULL, file);
}

/*
============
COM_CloseFile

If it is a pak file handle, don't really close it
============
*/
void COM_CloseFile (int h)
{
	searchpath_t    *s;

	for (s = com_searchpaths ; s ; s=s->next)
		if (s->pack && s->pack->handle == h)
			return;

	Sys_FileClose (h);
}


/*
============
COM_LoadFile

Filename are reletive to the quake directory.
Allways appends a 0 byte.
============
*/
cache_user_t *loadcache;
byte    *loadbuf;
int             loadsize;
/* A file kept packed as a whole (aw_packed_whole, aw_blockfile.h; the sounds) comes out as its true bytes. The file is opened once and read unbuffered, straight to its place: the handle it was read through before cost a test
 * open, the open and a KiB a disk call, in folders of thousands of files */
byte *COM_LoadFile (char *path, int usehunk)
{
	FILE            *f;
	int             done,take,limit,packed;
	byte    *buf,head[4]={0,0,0,0};
	char    base[COM_FILEBASE_SIZE];
	int             len;

	buf = NULL;     // quiet compiler warning

// look for it in the filesystem or pack files
	com_fopen_buffer = -1;
	len = COM_FOpenFile (path, &f);
	com_fopen_buffer = 0;
	if (!f)
		return NULL;
	if (len < 0)
	{	/* open, but its length cannot be told (sys_file_amiga.c filelength) */
		fclose (f);
		return NULL;
	}
	done = packed = 0;
	if (aw_packed_whole && len > (int)sizeof(head))
	{
		long at = ftell (f), whole;
		if (at < 0 || fread (head, 1, sizeof(head), f) != sizeof(head))
			Sys_Error ("COM_LoadFile: short read for %s", path);
		done = sizeof(head);
		if (AW_MODELPACK_IS(head))
		{
			whole = aw_packed_whole->open (f, at, len);
			if (!whole)
			{
				Con_Printf ("%s cannot be unpacked: %s\n", path, aw_packed_whole->why ());
				fclose (f);
				return NULL;
			}
			packed = 1; done = 0; len = (int)whole;
		}
	}

// extract the filename base name for hunk tag
	COM_FileBase (path, base);

	if (usehunk == 1)
		buf = Hunk_AllocName (len+1, base);
	else if (usehunk == 2)
		buf = Hunk_TempAlloc (len+1);
	else if (usehunk == 0)
		buf = Z_Malloc (len+1);
	else if (usehunk == 3)
		buf = Cache_Alloc (loadcache, len+1, base);
	else if (usehunk == 4)
	{
		if (len+1 > loadsize)
			buf = Hunk_TempAlloc (len+1);
		else
			buf = loadbuf;
	}
	else
		Sys_Error ("COM_LoadFile: bad usehunk");

	if (!buf)
		Sys_Error ("COM_LoadFile: not enough space for %s", path);

	((byte *)buf)[len] = 0;

	Draw_BeginDisc ();
	if (packed)
	{
		if (!aw_packed_whole->read (0, buf, len))
			Sys_Error ("COM_LoadFile: %s cannot be unpacked: %s", path, aw_packed_whole->why ());
		aw_packed_whole->close ();
		done = len;
	}
	else
		memcpy (buf, head, done);
	for(;done<len;done+=take) {
		if(aw_load_audio_tick)aw_load_audio_tick();
		/* Match the loading music refill so slow asset reads cannot consume
		 * most of the queued DMA time before the next service opportunity. */
		limit=aw_loading_music?4096:16384;
		take=len-done;if(take>limit)take=limit;
		if((int)fread(buf+done,1,take,f)!=take)
			Sys_Error("COM_LoadFile: short read for %s",path);
#ifdef AMIGA
		AW_SpikeFileRead(take);
#endif
	}
	if(aw_load_audio_tick)aw_load_audio_tick();
	fclose (f);
	com_filesize = len;	/* the true length, a packed file's too */
	Draw_EndDisc ();

	return buf;
}

byte *COM_LoadHunkFile (char *path)
{
	return COM_LoadFile (path, 1);
}

byte *COM_LoadTempFile (char *path)
{
	return COM_LoadFile (path, 2);
}

void COM_LoadCacheFile (char *path, struct cache_user_s *cu)
{
	loadcache = cu;
	COM_LoadFile (path, 3);
}

// uses temp hunk if larger than bufsize
byte *COM_LoadStackFile (char *path, void *buffer, int bufsize)
{
	byte    *buf;

	loadbuf = (byte *)buffer;
	loadsize = bufsize;
	buf = COM_LoadFile (path, 4);

	return buf;
}

/*
=================
COM_LoadPackFile

Takes an explicit (not game tree related) path to a pak file.

Loads the header and directory, adding the files at the beginning
of the list so they override previous pack files.
=================
*/
pack_t *COM_LoadPackFile (char *packfile)
{
	dpackheader_t   header;
	int                             i;
	packfile_t              *newfiles;
	int                             numpackfiles;
	pack_t                  *pack;
	int                             packhandle;
	int                             packlen;
	dpackfile_t             info[MAX_FILES_IN_PACK];
	unsigned short          crc;

	packlen = Sys_FileOpenRead (packfile, &packhandle);
	if (packlen == -1)
	{
//              Con_Printf ("Couldn't open %s\n", packfile);
		return NULL;
	}
	/* ENGINE-PAK-HEADER-TRUST-35: the header and directory come from the disk;
	 * check every length before it sizes a read into the stack array. */
	if (Sys_FileRead (packhandle, (void *)&header, sizeof(header)) != (int)sizeof(header))
		Sys_Error ("%s is too short to be a packfile", packfile);
	if (header.id[0] != 'P' || header.id[1] != 'A'
	|| header.id[2] != 'C' || header.id[3] != 'K')
		Sys_Error ("%s is not a packfile", packfile);
	header.dirofs = LittleLong (header.dirofs);
	header.dirlen = LittleLong (header.dirlen);

	if (header.dirlen < 0 || header.dirlen % (int)sizeof(dpackfile_t))
		Sys_Error ("%s has a bad directory length %i", packfile, header.dirlen);
	numpackfiles = header.dirlen / sizeof(dpackfile_t);

	if (numpackfiles > MAX_FILES_IN_PACK)
		Sys_Error ("%s has %i files", packfile, numpackfiles);
	if (header.dirofs < (int)sizeof(header) || header.dirofs > packlen
	|| header.dirlen > packlen - header.dirofs)
		Sys_Error ("%s has its directory outside the file", packfile);

	if (numpackfiles != PAK0_COUNT)
		com_modified = true;    // not the original file

	newfiles = Hunk_AllocName (numpackfiles * sizeof(packfile_t), "packfile");

	Sys_FileSeek (packhandle, header.dirofs);
	if (Sys_FileRead (packhandle, (void *)info, header.dirlen) != header.dirlen)
		Sys_Error ("%s: short directory read", packfile);

// crc the directory to check for modifications
	// NOTE: CRC check disabled - different shareware versions have different CRCs
	// File count check is sufficient for detecting modified PAK files
	CRC_Init (&crc);
	for (i=0 ; i<header.dirlen ; i++)
		CRC_ProcessByte (&crc, ((byte *)info)[i]);
	crc = CRC_Value(crc);
	// CRC check disabled: if (crc != PAK0_CRC) com_modified = true;

// parse the directory
	for (i=0 ; i<numpackfiles ; i++)
	{
		memcpy (newfiles[i].name, info[i].name, sizeof(info[i].name));
		newfiles[i].name[sizeof(info[i].name) - 1] = 0;
		newfiles[i].filepos = LittleLong(info[i].filepos);
		newfiles[i].filelen = LittleLong(info[i].filelen);
		if (newfiles[i].filepos < 0 || newfiles[i].filelen < 0
		|| newfiles[i].filepos > packlen
		|| newfiles[i].filelen > packlen - newfiles[i].filepos)
			Sys_Error ("%s: entry %s lies outside the file", packfile, newfiles[i].name);
	}

	pack = Hunk_Alloc (sizeof (pack_t));
	strcpy (pack->filename, packfile);
	pack->handle = packhandle;
	pack->numfiles = numpackfiles;
	pack->files = newfiles;

	Con_Printf ("Added packfile %s (%i files)\n", packfile, numpackfiles);
	return pack;
}


/*
================
COM_AddGameDirectory

Sets com_gamedir, adds the directory to the head of the path,
then loads and adds pak1.pak pak2.pak ...
================
*/
void COM_AddGameDirectory (char *dir)
{
	int                             i;
	searchpath_t    *search;
	pack_t                  *pak;
	char                    pakfile[MAX_OSPATH];

	strcpy (com_gamedir, dir);

//
// add the directory to the search path
//
	search = Hunk_Alloc (sizeof(searchpath_t));
	strcpy (search->filename, dir);
	search->next = com_searchpaths;
	com_searchpaths = search;

//
// add any pak files in the format pak0.pak pak1.pak, ...
//
	for (i=0 ; ; i++)
	{
		searchpath_t *s;
		qboolean already_loaded = false;

#ifdef AMIGA
		if (strlen(dir) == 0 ||
		    dir[strlen(dir)-1] == ':')
			sprintf (pakfile, "%spak%ld.pak", dir, (long)i);
		else
			sprintf (pakfile, "%s/pak%ld.pak", dir, (long)i);
#else
		sprintf (pakfile, "%s/pak%d.pak", dir, i);
#endif

		// Check if this PAK file is already loaded
		for (s = com_searchpaths; s; s = s->next)
		{
			if (s->pack && !strcmp(s->pack->filename, pakfile))
			{
				already_loaded = true;
				break;
			}
		}

		if (already_loaded)
			break;  // PAKs already loaded from this directory, stop trying

		pak = COM_LoadPackFile (pakfile);
		if (!pak)
			break;
		search = Hunk_Alloc (sizeof(searchpath_t));
		search->pack = pak;
		search->next = com_searchpaths;
		com_searchpaths = search;
	}

//
// add the contents of the parms.txt file to the end of the command line
//

}

/*
================
COM_InitFilesystem
================
*/
void COM_InitFilesystem (void)
{
	int             i, j;
	char    basedir[MAX_OSPATH];
	searchpath_t    *search;

//
// -basedir <path>
// Overrides the system supplied base directory (under GAMENAME)
//
	i = COM_CheckParm ("-basedir");
	if (i && i < com_argc-1)
		strcpy (basedir, com_argv[i+1]);
	else
		strcpy (basedir, host_parms.basedir);

	j = strlen (basedir);

	if (j > 0)
	{
		if ((basedir[j-1] == '\\') || (basedir[j-1] == '/'))
			basedir[j-1] = 0;
	}

//
// -cachedir <path>
// Overrides the system supplied cache directory (NULL or /qcache)
// -cachedir - will disable caching.
//
	i = COM_CheckParm ("-cachedir");
	if (i && i < com_argc-1)
	{
		if (com_argv[i+1][0] == '-')
			com_cachedir[0] = 0;
		else
			strcpy (com_cachedir, com_argv[i+1]);
	}
	else if (host_parms.cachedir)
		strcpy (com_cachedir, host_parms.cachedir);
	else
		com_cachedir[0] = 0;

//
// start up with GAMENAME by default (id1)
//
#ifdef AMIGA
	if (strlen(basedir) == 0 ||
	    basedir[strlen(basedir)-1] == ':') {
		COM_AddGameDirectory (va("%sid1", basedir) );
		if (COM_CheckParm ("-rogue"))
			COM_AddGameDirectory (va("%srogue", basedir) );
		if (COM_CheckParm ("-hipnotic"))
			COM_AddGameDirectory (va("%shipnotic", basedir) );
	} else {
		COM_AddGameDirectory (va("%s/id1", basedir) );
		if (COM_CheckParm ("-rogue"))
			COM_AddGameDirectory (va("%s/rogue", basedir) );
		if (COM_CheckParm ("-hipnotic"))
			COM_AddGameDirectory (va("%s/hipnotic", basedir) );
	}
#else
	COM_AddGameDirectory (va("%s/id1", basedir) );

	if (COM_CheckParm ("-rogue"))
		COM_AddGameDirectory (va("%s/rogue", basedir) );
	if (COM_CheckParm ("-hipnotic"))
		COM_AddGameDirectory (va("%s/hipnotic", basedir) );
#endif

//
// -game <gamedir>
// Adds basedir/gamedir as an override game
//
	i = COM_CheckParm ("-game");
	if (i && i < com_argc-1)
	{
		printf("DEBUG: -game parameter found, setting com_modified = true\n");
		fflush(stdout);
		com_modified = true;
#ifdef AMIGA
		if (strlen(basedir) == 0 ||
		    basedir[strlen(basedir)-1] == ':')
			COM_AddGameDirectory (va("%s%s", basedir, com_argv[i+1]));
		else
			COM_AddGameDirectory (va("%s/%s", basedir, com_argv[i+1]));
#else
		COM_AddGameDirectory (va("%s/%s", basedir, com_argv[i+1]));
#endif
	}

//
// -path <dir or packfile> [<dir or packfile>] ...
// Fully specifies the exact serach path, overriding the generated one
//
	i = COM_CheckParm ("-path");
	if (i)
	{
		printf("DEBUG: -path parameter found, setting com_modified = true\n");
		fflush(stdout);
		com_modified = true;
		com_searchpaths = NULL;
		while (++i < com_argc)
		{
			if (!com_argv[i] || com_argv[i][0] == '+' || com_argv[i][0] == '-')
				break;

			search = Hunk_Alloc (sizeof(searchpath_t));
			if ( !strcmp(COM_FileExtension(com_argv[i]), "pak") )
			{
				search->pack = COM_LoadPackFile (com_argv[i]);
				if (!search->pack)
					Sys_Error ("Couldn't load packfile: %s", com_argv[i]);
			}
			else
				strcpy (search->filename, com_argv[i]);
			search->next = com_searchpaths;
			com_searchpaths = search;
		}
	}

	if (COM_CheckParm ("-proghack"))
		proghack = true;

#ifdef AMIGA
    /* Optional terrain volumes are additional partitions in the same HDF.
     * Append loose-file paths without changing the writable game directory. */
    {
        FILE *world_file=NULL;unsigned char header[5];int n;
        searchpath_t **tail=&com_searchpaths;
        n=COM_FOpenFile("world/volumes.awv",&world_file);
        if(world_file){
            if(n!=5 || fread(header,1,5,world_file)!=5 || memcmp(header,"AWV1",4) || header[4]<1 || header[4]>8){
                fclose(world_file);Sys_Error("Invalid world volume manifest");
            }
            fclose(world_file);
            while(*tail)tail=&(*tail)->next;
            for(n=0;n<header[4];n++){
                search=Hunk_Alloc(sizeof(searchpath_t));
                sprintf(search->filename,"AW_WORLD%ld:id1",(long)n);
                search->next=NULL;*tail=search;tail=&search->next;
            }
        }
    }
#endif
	COM_InitFileFolders ();
	COM_InitFileAliases ();
}
