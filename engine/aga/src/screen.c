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
// screen.c -- master for refresh, status bar, console, chat, notify, etc

#include "quakedef.h"
#include "aw_inspect.h"
#include "aw_cycleitems.h"
#include "aw_facetrack.h"
#include "aw_arena_menu.h"
#include "r_local.h"
int (*aw_fx_strip_lines)(void);   /* aw_fxrow.c: the debug HUD's lines for the active effects' icons (HUD-ACTIVE-EFFECTS-ROW-64) */

// only the refresh window will be updated unless these variables are flagged
int			scr_copytop;
int			scr_copyeverything;

float		scr_con_current;
static cvar_t aw_transition_console={"aw_transition_console","0",true};
float		scr_conlines;		// lines of console to display

float		oldscreensize, oldfov;
cvar_t		scr_viewsize = {"viewsize","100", true};
cvar_t		scr_fov = {"fov","90"};	// 10 - 170
cvar_t		scr_conspeed = {"scr_conspeed","300"};
cvar_t		scr_centertime = {"scr_centertime","2"};
cvar_t		scr_showram = {"showram","0"};
cvar_t		scr_showturtle = {"showturtle","0"};
cvar_t		scr_showpause = {"showpause","1"};
cvar_t		scr_printspeed = {"scr_printspeed","8"};

qboolean	scr_initialized;		// ready to draw

qpic_t		*scr_ram;
qpic_t		*scr_net;
qpic_t		*scr_turtle;

int			scr_fullupdate;

int			clearconsole;
int			clearnotify;

viddef_t	vid;				// global video state

vrect_t		*pconupdate;
vrect_t		scr_vrect;

qboolean	scr_disabled_for_loading;
qboolean	scr_drawloading;
float		scr_disabled_time;
qboolean	scr_skipupdate;

qboolean	block_drawing;

void SCR_ScreenShot_f (void);

/*
===============================================================================

CENTER PRINTING

===============================================================================
*/

char		scr_centerstring[1024];
float		scr_centertime_start;	// for slow victory printing
float		scr_centertime_off;
int			scr_center_lines;
int			scr_erase_lines;
int			scr_erase_center;

/*
==============
SCR_CenterPrint

Called for important messages that should stay in the center of the screen
for a few moments
==============
*/
void SCR_CenterPrint (char *str)
{
    AW_UICenterMessage(str);
    return;
    strncpy (scr_centerstring, str, sizeof(scr_centerstring)-1);
    scr_centertime_off = scr_centertime.value;
    scr_centertime_start = cl.time;

// count the number of lines for centering
    scr_center_lines = 1;
    while (*str)
    {
        if (*str == '\n')
            scr_center_lines++;
        str++;
    }
}

void SCR_EraseCenterString (void)
{
    int		y;

    if (scr_erase_center++ > vid.numpages)
    {
        scr_erase_lines = 0;
        return;
    }

    if (scr_center_lines <= 4)
        y = vid.height*0.35;
    else
        y = 48;

    scr_copytop = 1;
    Draw_TileClear (0, y,vid.width, 8*scr_erase_lines);
}

void SCR_DrawCenterString (void)
{
    char	*start;
    int		l;
    int		j;
    int		x, y;
    int		remaining;

// the finale prints the characters one at a time
    if (cl.intermission)
        remaining = scr_printspeed.value * (cl.time - scr_centertime_start);
    else
        remaining = 9999;

    scr_erase_center = 0;
    start = scr_centerstring;

    if (scr_center_lines <= 4)
        y = vid.height*0.35;
    else
        y = 48;

    do
    {
    // scan the width of the line
        for (l=0 ; l<40 ; l++)
            if (start[l] == '\n' || !start[l])
                break;
        x = (vid.width - l*8)/2;
        for (j=0 ; j<l ; j++, x+=8)
        {
            Draw_Character (x, y, start[j]);
            if (!remaining--)
                return;
        }

        y += 8;

        while (*start && *start != '\n')
            start++;

        if (!*start)
            break;
        start++;		// skip the \n
    } while (1);
}

void SCR_CheckDrawCenterString (void)
{
    scr_copytop = 1;
    if (scr_center_lines > scr_erase_lines)
        scr_erase_lines = scr_center_lines;

    scr_centertime_off -= host_frametime;

    if (scr_centertime_off <= 0 && !cl.intermission)
        return;
    if (key_dest != key_game)
        return;

    SCR_DrawCenterString ();
}

//=============================================================================

/*
====================
CalcFov
====================
*/
float CalcFov (float fov_x, float width, float height)
{
        float   a;
        float   x;

        if (fov_x < 1 || fov_x > 179)
                Sys_Error ("Bad fov: %f", fov_x);

        x = width/Q_TanRad(fov_x/360*M_PI);

        a = Q_atan2(height/x,1);

        a = a*360/M_PI;

        return a;
}

/*
=================
SCR_CalcRefdef

Must be called whenever vid changes
Internal use only
=================
*/
/* aw_view.c: the vanity orbit draws the full-screen view with nothing over it (aw_vanity_fullview); the death camera
 * too (DEATH-VIEW-FULL-SCREEN-79). */
int (*aw_view_fullscreen)(void);
static int scr_aw_full_view;
extern int r_full_view;		/* r_main.c R_SetVrect: the whole screen at every viewsize */
/* Photo mode, the vanity orbit or the death camera: the intermission's full-screen view (view size 120, no status
 * lines). */
static int SCR_AWFullView (void)
{
    /* LIGHTTEST-MAP-67: the light test corridor too (nothing over its world but the held items' line) */
    if (AW_LightTestActive ())
        return 1;
    return AW_PhotoModeActive () || (aw_view_fullscreen && aw_view_fullscreen ()) || aw_hud_hidden;
}
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (aw_view.c, NULL in fixtures without it): the field of view the view is drawn
 * with, from the setting's (the werewolf's in its first person), and the werewolf's overlay over the view just drawn */
float (*aw_view_fov)(float fov);
void (*aw_view_overlay)(void);
static float SCR_ViewFov (void)
{
    return aw_view_fov ? aw_view_fov (scr_fov.value) : scr_fov.value;
}

static void SCR_CalcRefdef (void)
{
    vrect_t		vrect;
    float		size;

    scr_fullupdate = 0;		// force a background redraw
    vid.recalc_refdef = 0;

// force the status bar to redraw
    Sbar_Changed ();

//========================================

// bound viewsize
    if (scr_viewsize.value < 30)
        Cvar_Set ("viewsize","30");
    if (scr_viewsize.value > 120)
        Cvar_Set ("viewsize","120");

// bound field of view
    if (scr_fov.value < 10)
        Cvar_Set ("fov","10");
    if (scr_fov.value > 170)
        Cvar_Set ("fov","170");

    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf's field of view in its first person (aw_view.c); the setting
     * itself is never changed, so the arms (R_DrawViewModel, r_fov_greater_than_90) and the saved config keep it */
    r_refdef.fov_x = SCR_ViewFov ();
    r_refdef.fov_y = CalcFov (r_refdef.fov_x, r_refdef.vrect.width, r_refdef.vrect.height);

// intermission is always full screen; so are photo mode (dbg photomode) and the vanity orbit (aw_vanity_fullview)
    if (cl.intermission || SCR_AWFullView ())
        size = 120;
    else
        size = scr_viewsize.value;

    if (size >= 120)
        sb_lines = 0;		// no status bar at all
    else if (size >= 110)
        sb_lines = 24;		// no inventory
    else
        sb_lines = 24+16+8;

    /* Keep normal HUD/dialogue entirely below the 3D view. */
    if (!cl.intermission && !SCR_AWFullView () && sb_lines < 48) sb_lines = 48;
    /* Keep the optional diagnostic strip outside the rendered world
     * (in photo mode Ctrl+H draws it over the full-screen view). */
    if (AW_DebugCoordsEnabled() && !SCR_AWFullView () && sb_lines < 12) sb_lines = 12;
    /* dbg hud inspect: the hint and the pinned snapshot go underneath the stat bars, never over
     * the view (INSPECT-OVER-VIEWPORT-42): four more lines of strip while inspect is on. */
    if (AW_InspectEnabled() && !cl.intermission && !SCR_AWFullView () && sb_lines < AW_INSPECT_SB_LINES) sb_lines = AW_INSPECT_SB_LINES;
    /* HUD-ACTIVE-EFFECTS-ROW-64: with the debug HUD on, the active effects' icon rows get lines of their own under the
     * name line (aw_fxrow.c; 0 without the debug HUD, where the icons fit beside the bars) */
    if (aw_fx_strip_lines && !cl.intermission && !SCR_AWFullView () && sb_lines > 0) sb_lines += aw_fx_strip_lines ();

// these calculations mirror those in R_Init() for r_refdef, but take no
// account of water warping
    vrect.x = 0;
    vrect.y = 0;
    vrect.width = vid.width;
    vrect.height = vid.height;

    r_full_view = SCR_AWFullView ();		/* before both rectangles: R_ViewChanged below sets the second one */
    R_SetVrect (&vrect, &scr_vrect, sb_lines);

// guard against going from one mode to another that's less than half the
// vertical resolution
    if (scr_con_current > vid.height)
        scr_con_current = vid.height;

// notify the refresh of the change
    R_ViewChanged (&vrect, sb_lines, vid.aspect);
}


/*
=================
SCR_SizeUp_f

Keybinding command
=================
*/
void SCR_SizeUp_f (void)
{
    Cvar_SetValue ("viewsize",scr_viewsize.value+10);
    vid.recalc_refdef = 1;
}


/*
=================
SCR_SizeDown_f

Keybinding command
=================
*/
void SCR_SizeDown_f (void)
{
    Cvar_SetValue ("viewsize",scr_viewsize.value-10);
    vid.recalc_refdef = 1;
}

//============================================================================

/*
==================
SCR_Init
==================
*/
void SCR_Init (void)
{
    Cvar_RegisterVariable (&aw_transition_console);
    Cvar_RegisterVariable (&scr_fov);
    Cvar_RegisterVariable (&scr_viewsize);
    Cvar_RegisterVariable (&scr_conspeed);
    Cvar_RegisterVariable (&scr_showram);
    Cvar_RegisterVariable (&scr_showturtle);
    Cvar_RegisterVariable (&scr_showpause);
    Cvar_RegisterVariable (&scr_centertime);
    Cvar_RegisterVariable (&scr_printspeed);

//
// register our commands
//
    Cmd_AddCommand ("screenshot",SCR_ScreenShot_f);
    Cmd_AddCommand ("sizeup",SCR_SizeUp_f);
    Cmd_AddCommand ("sizedown",SCR_SizeDown_f);

    scr_ram = Draw_PicFromWad ("ram");
    scr_net = Draw_PicFromWad ("net");
    scr_turtle = Draw_PicFromWad ("turtle");

    {   /* LOADING-PROGRESS-BAR-73: the load's steps and ticks (snd_dma.c) and a room's models (chim/chim_room.c) move
         * the loading screen's bar (aw_ui.c). Declared here, not in a header a CHIM stage keys */
        extern void (*aw_load_bar)(const char *phase,int work);
        extern void (*chim_room_progress)(long done,long total);
        void AW_LoadBarWork(const char *phase,int work);
        void AW_LoadBarCount(long done,long total);
        aw_load_bar = AW_LoadBarWork;
        chim_room_progress = AW_LoadBarCount;
    }

    scr_initialized = true;
}



/*
==============
SCR_DrawRam
==============
*/
void SCR_DrawRam (void)
{
    if (!scr_showram.value)
        return;

    if (!r_cache_thrash)
        return;

    Draw_Pic (scr_vrect.x+32, scr_vrect.y, scr_ram);
}

/*
==============
SCR_DrawTurtle
==============
*/
void SCR_DrawTurtle (void)
{
    static int	count;

    if (!scr_showturtle.value)
        return;

    if (host_frametime < 0.1)
    {
        count = 0;
        return;
    }

    count++;
    if (count < 3)
        return;

    Draw_Pic (scr_vrect.x, scr_vrect.y, scr_turtle);
}

/*
==============
SCR_DrawNet
==============
*/
void SCR_DrawNet (void)
{
    if (realtime - cl.last_received_message < 0.3)
        return;
    if (cls.demoplayback)
        return;

    Draw_Pic (scr_vrect.x+64, scr_vrect.y, scr_net);
}

/*
==============
DrawPause
==============
*/
void SCR_DrawPause (void)
{
    qpic_t	*pic;

    if (!scr_showpause.value)		// turn off for screenshots
        return;

    if (!cl.paused)
        return;

    pic = Draw_CachePic ("gfx/pause.lmp");
    Draw_Pic ( (vid.width - pic->width)/2,
        (vid.height - 48 - pic->height)/2, pic);
}



/*
==============
SCR_DrawLoading
==============
*/
void SCR_DrawLoading (void)
{
    if(scr_drawloading)AW_UILoading();
}



//=============================================================================


/*
==================
SCR_SetUpToDrawConsole
==================
*/
int AW_LoadingScreen(void) {
    return scr_drawloading || (!aw_transition_console.value && key_dest==key_game &&
        !AW_MovieActive() && (!cl.worldmodel || cls.signon!=SIGNONS));
}
void SCR_SetUpToDrawConsole (void)
{
    Con_CheckResize ();

    if (scr_drawloading)
        return;		// never a console with loading plaque

// decide on the height of the console
    con_forcedup = !cl.worldmodel || cls.signon != SIGNONS;

    if (con_forcedup && key_dest != key_console && !aw_transition_console.value)
    {
        scr_conlines = scr_con_current = 0;
    }
    else if (con_forcedup)
    {
        scr_conlines = vid.height;		// full screen
        scr_con_current = scr_conlines;
    }
    else if (key_dest == key_console)
        scr_conlines = con_fullscreen?vid.height:vid.height/2;	// half screen
    else
        scr_conlines = 0;				// none visible

    if (scr_conlines < scr_con_current)
    {
        scr_con_current -= scr_conspeed.value*host_frametime;
        if (scr_conlines > scr_con_current)
            scr_con_current = scr_conlines;

    }
    else if (scr_conlines > scr_con_current)
    {
        scr_con_current += scr_conspeed.value*host_frametime;
        if (scr_conlines < scr_con_current)
            scr_con_current = scr_conlines;
    }

    if (clearconsole++ < vid.numpages)
    {
        scr_copytop = 1;
        Draw_TileClear (0,(int)scr_con_current,vid.width, vid.height - (int)scr_con_current);
        Sbar_Changed ();
    }
    else if (clearnotify++ < vid.numpages)
    {
        scr_copytop = 1;
        Draw_TileClear (0,0,vid.width, con_notifylines);
    }
    else
        con_notifylines = 0;
}

/*
==================
SCR_DrawConsole
==================
*/
void SCR_DrawConsole (void)
{
    if (scr_con_current)
    {
        scr_copyeverything = 1;
        Con_DrawConsole (scr_con_current, true);
        clearconsole = 0;
    }
    else
    {
        if ((key_dest == key_game && AW_DebugOverlaysEnabled() && !AW_LightTestActive()) || key_dest == key_message)
            Con_DrawNotify ();	// only draw notify in game (never over the light test corridor: LIGHTTEST-MAP-67)
    }
}


/*
==============================================================================

                        SCREEN SHOTS

==============================================================================
*/


typedef struct
{
    char	manufacturer;
    char	version;
    char	encoding;
    char	bits_per_pixel;
    unsigned short	xmin,ymin,xmax,ymax;
    unsigned short	hres,vres;
    unsigned char	palette[48];
    char	reserved;
    char	color_planes;
    unsigned short	bytes_per_line;
    unsigned short	palette_type;
    char	filler[58];
    unsigned char	data;			// unbounded
} pcx_t;

/*
==============
WritePCXfile
==============
*/
void WritePCXfile (char *filename, byte *data, int width, int height,
    int rowbytes, byte *palette)
{
    int		i, j, length;
    pcx_t	*pcx;
    byte		*pack;

    pcx = Hunk_TempAlloc (width*height*2+1000);
    if (pcx == NULL)
    {
        Con_Printf("SCR_ScreenShot_f: not enough memory\n");
        return;
    }

    pcx->manufacturer = 0x0a;	// PCX id
    pcx->version = 5;			// 256 color
    pcx->encoding = 1;		// uncompressed
    pcx->bits_per_pixel = 8;		// 256 color
    pcx->xmin = 0;
    pcx->ymin = 0;
    pcx->xmax = LittleShort((short)(width-1));
    pcx->ymax = LittleShort((short)(height-1));
    pcx->hres = LittleShort((short)width);
    pcx->vres = LittleShort((short)height);
    Q_memset (pcx->palette,0,sizeof(pcx->palette));
    pcx->color_planes = 1;		// chunky image
    pcx->bytes_per_line = LittleShort((short)width);
    pcx->palette_type = LittleShort(2);		// not a grey scale
    Q_memset (pcx->filler,0,sizeof(pcx->filler));

// pack the image
    pack = &pcx->data;

    for (i=0 ; i<height ; i++)
    {
        for (j=0 ; j<width ; j++)
        {
            if ( (*data & 0xc0) != 0xc0)
                *pack++ = *data++;
            else
            {
                *pack++ = 0xc1;
                *pack++ = *data++;
            }
        }

        data += rowbytes - width;
    }

// write the palette
    *pack++ = 0x0c;	// palette ID byte
    for (i=0 ; i<768 ; i++)
        *pack++ = *palette++;

// write output file
    length = pack - (byte *)pcx;
    COM_WriteFile (filename, pcx, length);
}



/*
==================
SCR_ScreenShot_f
==================
*/
void SCR_ScreenShot_f (void)
{
    int     i;
    char		pcxname[80];
    char		checkname[MAX_OSPATH];

//
// find a file name to save it to
//
    strcpy(pcxname,"quake00.pcx");

    for (i=0 ; i<=99 ; i++)
    {
        pcxname[5] = i/10 + '0';
        pcxname[6] = i%10 + '0';
        if (!COM_FormatPath (checkname, sizeof(checkname), "%s/%s", com_gamedir, pcxname))
        {
            Con_Printf ("SCR_ScreenShot_f: path too long\n");
            return;
        }
        if (Sys_FileTime(checkname) == -1)
            break;	// file doesn't exist
    }
    if (i==100)
    {
        Con_Printf ("SCR_ScreenShot_f: Couldn't create a PCX file\n");
        return;
    }

//
// save the pcx file
//
    D_EnableBackBufferAccess ();	// enable direct drawing of console to back
                                    //  buffer

    WritePCXfile (pcxname, vid.buffer, vid.width, vid.height, vid.rowbytes,
                  host_basepal);

    D_DisableBackBufferAccess ();	// for adapters that can't stay mapped in
                                    //  for linear writes all the time

    Con_Printf ("Wrote %s\n", pcxname);
}


//=============================================================================


/*
===============
SCR_BeginLoadingPlaque

================
*/
/* Progress callbacks can run inside model/hunk loading. Draw only the
 * retained pixels/UI here: never reenter SCR_UpdateScreen or the 3D renderer.
 * A short crossing's delayed screen draws once its delay has passed; while the
 * plaque is up the loading bar has the screen drawn again when it has moved
 * (aw_ui.c AW_LoadBarDue, at most twice a second; LOADING-PROGRESS-BAR-73), and
 * the redraw's cost goes into the load's "Loading bar" line. Declared here, not
 * in a header a CHIM stage keys. */
int AW_LoadBarDue(void);
void AW_LoadBarDrawn(double seconds);
void SCR_LoadingUpdate (void)
{
    vrect_t vrect;
    qboolean was_loading;
    double started;
    if(scr_skipupdate || block_drawing ||
       cls.state==ca_dedicated || !scr_initialized || !con_initialized)return;
    if(AW_LoadingDelayed()){if(!AW_LoadingDelayExpired())return;}
    else if(!scr_disabled_for_loading || !AW_LoadBarDue())return;
    started=Sys_FloatTime();
    was_loading=scr_drawloading;scr_drawloading=true;
    D_EnableBackBufferAccess();AW_UILoading();D_DisableBackBufferAccess();
    V_UpdatePalette();
    vrect.x=vrect.y=0;vrect.width=vid.width;vrect.height=vid.height;vrect.pnext=NULL;
    VID_Update(&vrect);scr_fullupdate=0;
    scr_drawloading=was_loading;
    AW_LoadBarDrawn(Sys_FloatTime()-started);
}

void SCR_BeginLoadingPlaque (void)
{
    /* MULTIPLAYER-ARENA-DUEL-76: every accepted load begins here, before the old map is dropped and
     * before anything of the new one is allocated; no menu frame is drawn until it stands. The menu's picture page gives
     * its memory back now (aw_menu.c). */
    AW_MenuArenaLeave(1);
    S_LoadingBegin();
    aw_loading_music = true;
    D_EnableBackBufferAccess();
    AW_BeginLoadingStyle();
    D_DisableBackBufferAccess();
    S_StopAllSounds (true);
    S_LoadingUpdate();
    if (cls.state == ca_dedicated || !scr_initialized || !con_initialized)
        return;
    scr_disabled_for_loading = false;

// redraw with no console and the loading plaque
    Con_ClearNotify ();
    scr_centertime_off = 0;
    scr_con_current = 0;

    scr_drawloading = true;
    scr_fullupdate = 0;
    Sbar_Changed ();
    if(!AW_LoadingDelayed())SCR_UpdateScreen ();
    scr_drawloading = false;

    scr_disabled_for_loading = true;
    scr_disabled_time = realtime;
    scr_fullupdate = 0;
}

/*
===============
SCR_EndLoadingPlaque

================
*/
void SCR_EndLoadingPlaque (void)
{
    S_LoadingReport();
    aw_loading_music = false;
    AW_EndLoadingStyle();
    scr_disabled_for_loading = false;
    scr_fullupdate = 0;
    Con_ClearNotify ();
}

//=============================================================================

char	*scr_notifystring;
qboolean	scr_drawdialog;

void SCR_DrawNotifyString (void)
{
    char	*start;
    int		l;
    int		j;
    int		x, y;

    start = scr_notifystring;

    y = vid.height*0.35;

    do
    {
    // scan the width of the line
        for (l=0 ; l<40 ; l++)
            if (start[l] == '\n' || !start[l])
                break;
        x = (vid.width - l*8)/2;
        for (j=0 ; j<l ; j++, x+=8)
            Draw_Character (x, y, start[j]);

        y += 8;

        while (*start && *start != '\n')
            start++;

        if (!*start)
            break;
        start++;		// skip the \n
    } while (1);
}

/*
==================
SCR_ModalMessage

Displays a text string in the center of the screen and waits for a Y or N
keypress.
==================
*/
int SCR_ModalMessage (char *text)
{
    if (cls.state == ca_dedicated)
        return true;

    scr_notifystring = text;

// draw a fresh screen
    scr_fullupdate = 0;
    scr_drawdialog = true;
    SCR_UpdateScreen ();
    scr_drawdialog = false;

    S_ClearBuffer ();		// so dma doesn't loop current sound

    do
    {
        key_count = -1;		// wait for a key down and up
        Sys_SendKeyEvents ();
        if (S_ExtraUpdateHook) S_ExtraUpdateHook ();	// the remote state file (LOAD-STALL-SESSIONS-59)
    } while (key_lastpress != 'y' && key_lastpress != 'n' && key_lastpress != K_ESCAPE);

    scr_fullupdate = 0;
    SCR_UpdateScreen ();

    return key_lastpress == 'y';
}


//=============================================================================

/*
===============
SCR_BringDownConsole

Brings the console down and fades the palettes back to normal
================
*/
void SCR_BringDownConsole (void)
{
    int		i;

    scr_centertime_off = 0;

    for (i=0 ; i<20 && scr_conlines != scr_con_current ; i++)
        SCR_UpdateScreen ();

    cl.cshifts[0].percent = 0;		// no area contents palette on next frame
    VID_SetPalette (host_basepal);
}


/*
==================
SCR_UpdateScreen

This is called every frame, and can also be called explicitly to flush
text to the screen.

WARNING: be very careful calling this from elsewhere, because the refresh
needs almost the entire 256k of stack space!
==================
*/
/* aw_view.c: the death prompt (docs/THIRD_PERSON.md); NULL in fixtures without it. */
void (*aw_view_draw)(void);
void (*aw_msgbox_draw)(void);
/* aw_listbox.c: puts back the view kept behind an open list box (1) instead of the modal's black. */
int (*aw_listbox_restore)(void);
/* aw_ui.c, NAME-ENTRY-KEYS-SLOW-LOW-FPS-79: the view behind the ship's two windows, rendered once and put back */
void AW_StillViewKeep (void);
int AW_StillViewRestore (void);

void SCR_UpdateScreen (void)
{
    static float	oldscr_viewsize;
    static float	oldlcd_x;
    vrect_t		vrect;
    int			vanity;
    int			bare;		/* the full view with nothing to read over it: the orbit, not a death */
    int			over_window = 0;	/* a world window is open: the messages go over it */
    int			world_drawn = 0;	/* this frame rendered the world */

    if (scr_skipupdate || block_drawing)
        return;

    scr_copytop = 0;
    scr_copyeverything = 0;

    if (scr_disabled_for_loading)
    {
        if (realtime - scr_disabled_time > 60)
        {
            SCR_EndLoadingPlaque();
            Con_Printf ("load failed.\n");
        }
        else
        {
            SCR_LoadingUpdate();
            return;
        }
    }

    if (cls.state == ca_dedicated)
        return;				// stdout only

    if (!scr_initialized || !con_initialized)
        return;				// not initialized yet

    if(AW_MovieActive()) {
        D_EnableBackBufferAccess();AW_MovieDraw();D_DisableBackBufferAccess();
        V_UpdatePalette();
        vrect.x=vrect.y=0;vrect.width=vid.width;vrect.height=vid.height;vrect.pnext=NULL;
        VID_Update(&vrect);scr_fullupdate=0;return;
    }

    /* A map signs on over several frames. Quake's forced console used to
     * appear here, then slide away over the new world. Keep F10 available. */
    if(scr_drawloading || (!aw_transition_console.value && key_dest==key_game && (!cl.worldmodel || cls.signon!=SIGNONS))) {
        SCR_LoadingUpdate();
        if(AW_LoadingDelayed())return;
        con_forcedup=true;scr_conlines=scr_con_current=0;Con_ClearNotify();
        D_EnableBackBufferAccess();
        AW_UILoading();
        D_DisableBackBufferAccess();V_UpdatePalette();
        vrect.x=vrect.y=0;vrect.width=vid.width;vrect.height=vid.height;vrect.pnext=NULL;
        VID_Update(&vrect);scr_fullupdate=0;return;
    }

    /* The vanity orbit's and the death camera's full view start and end without a cvar change. */
    if (SCR_AWFullView () != scr_aw_full_view)
    {
        scr_aw_full_view = SCR_AWFullView ();
        vid.recalc_refdef = 1;
        scr_copyeverything = 1;
    }

    if (scr_viewsize.value != oldscr_viewsize)
    {
        oldscr_viewsize = scr_viewsize.value;
        vid.recalc_refdef = 1;
    }

//
// check for vid changes
//
    /* the field of view drawn: the setting's, or the werewolf's in its first person (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69) */
    if (oldfov != SCR_ViewFov ())
    {
        oldfov = SCR_ViewFov ();
        vid.recalc_refdef = true;
    }

    if (oldlcd_x != lcd_x.value)
    {
        oldlcd_x = lcd_x.value;
        vid.recalc_refdef = true;
    }

    if (oldscreensize != scr_viewsize.value)
    {
        oldscreensize = scr_viewsize.value;
        vid.recalc_refdef = true;
    }

    if (vid.recalc_refdef)
    {
    // something changed, so reorder the screen
        SCR_CalcRefdef ();
    }

//
// do 3D refresh drawing, and then update the screen
//
    D_EnableBackBufferAccess ();	// of all overlay stuff if drawing directly

    if (scr_fullupdate++ < vid.numpages)
    {	// clear the entire screen
        scr_copyeverything = 1;
        Draw_TileClear (0,0,vid.width,vid.height);
        Sbar_Changed ();
    }

    pconupdate = NULL;


    SCR_SetUpToDrawConsole ();
    SCR_EraseCenterString ();

    D_DisableBackBufferAccess ();	// for adapters that can't stay mapped in
                                    //  for linear writes all the time

    /* dbg demowind: no world, the effect is the whole screen (aw_demowind.c, drawn below) */
    if(AW_DemoWindActive()) {}
    else if(!AW_ModalWorldHidden()) {
        VID_LockBuffer ();
        V_RenderView ();
        VID_UnlockBuffer ();
        world_drawn = 1;
    }

    D_EnableBackBufferAccess ();	// of all overlay stuff if drawing directly
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf's overlay over the world just drawn, under every line and box
     * drawn after it (aw_view.c; it darkens a frame only once, the frame the world was drawn) */
    if (aw_view_overlay && !AW_DemoWindActive () && !AW_ModalWorldHidden ())
        aw_view_overlay ();
    AW_DemoWindDraw ();
    if(AW_ModalWorldHidden()) {
        if(!(aw_listbox_restore && aw_listbox_restore ()) && !AW_StillViewRestore ())
            AW_UIFill(0,0,vid.width,vid.height,AW_UIColor(0,0,0));
        scr_copyeverything=true;
    }
    else if (world_drawn)
        AW_StillViewKeep ();

    if (scr_drawdialog)
    {
        Sbar_Draw ();
        Draw_FadeScreen ();
        SCR_DrawNotifyString ();
        scr_copyeverything = true;
    }
    else if (scr_drawloading)
    {
        SCR_DrawLoading ();
        scr_copyeverything=true;
    }
    else if (cl.intermission == 1 && key_dest == key_game)
    {
        Sbar_IntermissionOverlay ();
    }
    else if (cl.intermission == 2 && key_dest == key_game)
    {
        Sbar_FinaleOverlay ();
        SCR_CheckDrawCenterString ();
    }
    else if (cl.intermission == 3 && key_dest == key_game)
    {
        SCR_CheckDrawCenterString ();
    }
    else
    {
        /* LIGHTTEST-MAP-67: the light test corridor: no HUD, crosshair, notice, message box, subtitle, debug text or
         * counter over the world; only the held items' line (AW_CycleItemsDraw), and what the player opens (the
         * console, the menu, a world window) */
        int clean = AW_LightTestActive ();
        if (AW_DebugOverlaysEnabled() && !clean) {
            SCR_DrawRam ();
            SCR_DrawNet ();
            SCR_DrawTurtle ();
        }
        if (!clean) {
            /* Photo mode: no pause plaque, prompts, names or subtitles. */
            if (!AW_PhotoModeActive())
                SCR_DrawPause ();
        }
        AW_PhotoDraw ();
        if (!clean)
            SCR_CheckDrawCenterString ();
        /* The vanity orbit's full view: nothing over the world, as the original hides its HUD
         * (aw_vanity_fullview 1, the default; photo mode keeps its own rules below). */
        vanity = SCR_AWFullView () && !AW_PhotoModeActive ();
        /* DEATH-VIEW-FULL-SCREEN-79: a death hides the bars, the names and the frame as the orbit does, but not what
         * the player still reads: the Arena's result and rematch screen (AW_GalleryDraw) and its taunt line
         * (AW_UIDraw; an ordinary line needs the strip below the view and stays away). The death box is
         * aw_view_draw's. */
        bare = vanity && !AW_PlayerDead ();
        if (!vanity)
            Sbar_Draw ();
        if (!AW_PhotoModeActive() && !vanity)
            AW_SceneDraw();
        if (!clean) {
            AW_IntroDraw();
            AW_HalloweenDraw();		/* dbg halloween: its FPS counter and greeting box, photo mode or not */
            if (aw_view_draw)
                aw_view_draw ();
        }
        /* DIALOGUE-MSGBOX-BEHIND-60: the messages (a notice such as an item added, a script's message box) are the
         * top layer, as in the original: over the container strip (drawn by AW_IntroDraw) here, and over the world
         * windows (the dialogue window, the inventory, the map: drawn by M_Draw) after them, below. */
        over_window = AW_WorldUIActive ();
        aw_ui_over_window = over_window || (aw_cstrip_open_now && aw_cstrip_open_now ());
        if (!over_window && !clean) {
            /* In photo mode the message box shows only photo mode's own notice. With the HUD hidden
             * (Ctrl+Alt+H) messages, dialogue and menus stay: only the HUD goes. */
            if ((!AW_PhotoModeActive() && (!bare || aw_hud_hidden)) || AW_PhotoNoticeShowing())
                AW_UIDraw();
            if (aw_msgbox_draw)
                aw_msgbox_draw ();
        }
        /* Test-room and gallery instruction text is not part of a photo
         * (PHOTO-GALLERY-TEXT-33); the light gallery strip stays, it is a tool.
         * The gallery's turntable turns whether its text is drawn or not
         * (NPCGALLERY-ORBIT-HOTKEY-70: H hides the HUD and the text). */
        AW_GalleryFrame ();
        /* dbg facetrack (DBG-FACETRACK-73): its camera on the drawn head and its hint line; one flag test while off */
        if (aw_facetrack_on)
            AW_FaceTrackFrame ();
        /* The Arena's setup, title, result and rematch steps run in its drawing: with the HUD hidden (Ctrl+Alt+H) it is
         * still called and leaves out only the lines of the fight (aw_arena.c). */
        if (!AW_PhotoModeActive() && (!bare || (aw_hud_hidden && AW_ArenaActive ())))
            AW_GalleryDraw();
        if (!vanity)
            AW_UIOuterFrame();
        if (!clean)
            AW_FpsDraw();		/* dbg fps: the bottom-left corner of the screen, the vanity orbit too */
        /* dbg lighttest, dbg cycleitems (LIGHTTEST-MAP-67, DBG-CYCLEITEMS-67): the held items (the tester's item, its
         * number and step) at the top left, in photo mode too, so every still and clip of them says what it shows;
         * nothing outside the corridor while the tester does not run */
        AW_CycleItemsDraw();
        SCR_DrawConsole ();
        M_Draw ();
        /* the version line with (RECORDING) / (PLAYBACK) at the top (GAME-RECORDER-61), over the windows (the
         * dialogue, the inventory, the menu), so its state and the saved file's name show while one is open
         * (GAME-RECORDER-HOTKEY-DIALOGUE-61); not over the console (AW_RecorderLineShown), and not over the Vivec
         * Arena's picture in a frame that shows it (MULTIPLAYER-ARENA-DUEL-76): it is back on any other page */
        if (!AW_ArenaPageDrawn ())
            AW_RecorderDraw();
        if (over_window && key_dest != key_console) {   /* the messages over the world window (above) */
            /* not hidden by the idle camera's full view: the window is open over it (its HUD is not drawn anyway) */
            if (!AW_PhotoModeActive() || AW_PhotoNoticeShowing())
                AW_UIDraw ();
            if (aw_msgbox_draw)
                aw_msgbox_draw ();
        }
        aw_ui_over_window = 0;
    }

    D_DisableBackBufferAccess ();	// for adapters that can't stay mapped in
                                    //  for linear writes all the time
    if (pconupdate)
    {
        D_UpdateRects (pconupdate);
    }

    V_UpdatePalette ();

//
// update one of three areas
//

    if (scr_copyeverything)
    {
        vrect.x = 0;
        vrect.y = 0;
        vrect.width = vid.width;
        vrect.height = vid.height;
        vrect.pnext = 0;

        VID_Update (&vrect);
    }
    else if (scr_copytop)
    {
        vrect.x = 0;
        vrect.y = 0;
        vrect.width = vid.width;
        vrect.height = vid.height - sb_lines;
        vrect.pnext = 0;

        VID_Update (&vrect);
    }
    else
    {
        vrect.x = scr_vrect.x;
        vrect.y = scr_vrect.y;
        vrect.width = scr_vrect.width;
        vrect.height = scr_vrect.height;
        vrect.pnext = 0;

        VID_Update (&vrect);
    }
}


/*
==================
SCR_UpdateWholeScreen
==================
*/
void SCR_UpdateWholeScreen (void)
{
    scr_fullupdate = 0;
    SCR_UpdateScreen ();
}
