/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg screenshot and dbg logtofile (MACRO-SHOT-AND-DONE-NOTIFY-74, DBG-LOGTOFILE-SEGMENTS-74): the pictures and the
 * console logs a run takes by itself, each with the place it was taken. Both are console commands, so a dbgscript step
 * or a macro line runs them as typed ("take it here when you get to this point": a dbg screenshot NAME line after the
 * waitfor that marks the point).
 *   dbg screenshot [NAME]   the last frame drawn, as a PCX (the screenshot command's writer, screen.c WritePCXfile),
 *                           into shots/ of the game folder, or shots/SEGMENT/ while dbg logtofile SEGMENT is open:
 *                           NAME.pcx as given (replacing one of that name, said so), or shotNNNN.pcx, the first number
 *                           free in that folder (never over an existing file). One console line names the file and
 *                           where it was taken (AW_ShotPlace): map id, interior or exterior, base game / Tribunal /
 *                           Bloodmoon, the cell, the region, global and local XYZ, the facing and tilt as the debug HUD
 *                           shows them (aw_hud.c), the game time, and the clicked object's pinned lines (dbg hud on,
 *                           dbg ent; aw_inspect.c) when one is pinned. Typed at the open console the picture shows the
 *                           console, as the screenshot command's does; a script's step shows the view.
 *   dbg logtofile NAME      the console's lines (what it prints at its level, dbg consolestream) also into
 *                           logs/NAME.log of the game folder, appended; a second NAME closes the first (its lines
 *                           written) and opens the next, so one run gives one log and one shot folder a segment. Each
 *                           segment starts and ends with a line naming it, its place and the game time.
 *   dbg logtofile off       closes it; bare: which segment is open.
 * NAMES: letters, digits, - and _, at most 26 (AW_SHOTLOG_NAME), so NAME.pcx and NAME.log keep to the 30 characters a
 * name may have on the Amiga's own file system. Folders are made when missing (dos.library CreateDir on the Amiga, as
 * aw_cam.c and aw_save.c make theirs: the engine's Sys_mkdir is empty there; mkdir on the host).
 * COST: off (the default; not saved, a session's tool like the remote console: a load or New Game leaves it as it is):
 * one pointer test a console print (console.c aw_logtofile_print) and one flag test a frame (host.c); nothing allocated.
 * On: an 8 KiB buffer allocated at the open and freed at the close; each print copied into it and its line ends counted;
 * the buffer written in ONE append (open, seek to the end, write, close: the Amiga C library does not honour O_APPEND,
 * REMOTE-CONSOLE-APPEND-31) at most twice a second while lines wait, when it is full, at a segment's close, at quit
 * (Host_Shutdown) and at a fatal error (Sys_Error), so no print waits on the disk (as aw_remote.c's console.log). A shot:
 * the frame packed into the hunk's temporary space (width x height x 2 + 1000 bytes, as the screenshot command) and
 * written in one file, an existence look per number tried for an automatic name. */
#include <stdarg.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include "quakedef.h"
#ifdef AMIGA
#include <proto/dos.h>
#else
#include <sys/stat.h>
#endif
#include "amiwind_version.h"
#include "aw_shotlog.h"
#include "aw_clock.h"
#include "aw_world.h"
#include "aw_inspect.h"
#include "aw_tryalloc.h"

void WritePCXfile(char *filename,byte *data,int width,int height,int rowbytes,byte *palette);   /* screen.c */
void D_EnableBackBufferAccess(void);
void D_DisableBackBufferAccess(void);
int AW_SaveMapGame(const char *map);   /* aw_save_codec.c: 1 base game, 2 Tribunal, 3 Bloodmoon, 0 not a map of the game */
long AW_HudRoomNumber(void);           /* aw_hud.c: the room's stable number (INT N), 0 when none */
int AW_HudViewSource(const float *local,float *world);   /* aw_hud.c: the GLOBAL the debug HUD shows, 0 in a room */
extern void (*aw_logtofile_print)(const char *msg);              /* console.c: every print, NULL while off */
extern int con_asked_reply;            /* console.c: > 0 while a reply prints (it shows with the console stream off) */

#define USAGE_SHOT "Usage: dbg screenshot [NAME] (NAME: letters, digits, - and _, at most 26)\n"
#define USAGE_LOG "Usage: dbg logtofile NAME / off (NAME: letters, digits, - and _, at most 26); bare: which is open\n"
#define CLICKED_TEXT (AW_SHOTLOG_PLACE-640)   /* the pinned lines: 10 rows of at most 127 characters and their joins */

int aw_logtofile_open;
static char seg_name[AW_SHOTLOG_NAME+1];     /* the open segment's name */
static char log_path[MAX_OSPATH];            /* its file, the game folder's logs/NAME.log */
static char *log_buf;static int log_used;    /* the lines waiting for the next append */
static long log_lines,log_bytes;static int log_failures,log_exit_hook;
static double next_append;
static char hint_folder[AW_SHOTLOG_NAME+8];static int hint_next;   /* where the automatic names go on looking */

static int name_char(char c){return (c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='-' || c=='_';}
int AW_ShotNameOk(const char *name)
{
    int n;
    if(!name || !*name)return 0;
    for(n=0;name[n];n++)if(!name_char(name[n]) || n>=AW_SHOTLOG_NAME)return 0;
    return 1;
}
/* why NAME is refused, for the console line */
static void name_refusal(const char *command,const char *name)
{
    int n=0;
    while(name[n] && name_char(name[n]))n++;
    if(name[n])Con_Printf("%s: refused: \"%s\" has the character '%c': a name has letters, digits, - and _ only.\n",
                          command,name,name[n]);
    else Con_Printf("%s: refused: \"%s\" has %d characters, at most %d (with .pcx or .log a name keeps to the 30 "
                    "characters of the Amiga's file system).\n",command,name,n,AW_SHOTLOG_NAME);
}
const char *AW_LogToFileSegment(void){return seg_name;}

/* ---- the game folder: REL under it, as COM_WriteFile (common.c) joins them */
static int game_path(char *out,int size,const char *rel)
{
    int n;
#ifdef AMIGA
    size_t g=strlen(com_gamedir);
    if(!g || com_gamedir[g-1]==':')n=snprintf(out,size,"%s%s",com_gamedir,rel);
    else
#endif
    n=snprintf(out,size,"%s/%s",com_gamedir,rel);
    return n>0 && n<size;
}
static int game_file_exists(const char *rel)
{
    char path[MAX_OSPATH];
    return game_path(path,sizeof path,rel) && Sys_FileTime(path)!=-1;
}
/* REL under the game folder made when missing; 1 when it is there */
static int make_folder(const char *rel)
{
    char path[MAX_OSPATH];
    if(!game_path(path,sizeof path,rel))return 0;
#ifdef AMIGA
    {
        BPTR lock=CreateDir((STRPTR)path);
        if(lock){UnLock(lock);return 1;}
        return IoErr()==ERROR_OBJECT_EXISTS;
    }
#else
    return mkdir(path,0777)==0 || errno==EEXIST;
#endif
}
/* one append: open, seek to the end, write, close (the Amiga C library does not honour O_APPEND,
 * REMOTE-CONSOLE-APPEND-31); 1 when every byte went */
static int append_file(const char *path,const char *data,int len)
{
    int fd,ok;
    fd=open(path,O_WRONLY|O_CREAT|O_APPEND,0666);
    if(fd<0)return 0;
    ok=lseek(fd,0,SEEK_END)>=0;
    ok=write(fd,data,len)==len && ok;
    if(close(fd))ok=0;
    return ok;
}

/* ---- the place, as the debug HUD shows it (aw_hud.c Sbar_Draw and its cell rows) */
static void place_add(char *out,int size,const char *fmt,...)
{
    va_list ap;int n=(int)strlen(out);
    if(n>=size-1)return;
    va_start(ap,fmt);vsnprintf(out+n,size-n,fmt,ap);va_end(ap);
}
static edict_t *shot_player(void)
{
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static const char *const compass_words[8]={"N","NE","E","SE","S","SW","W","NW"};
void AW_ShotPlace(char *out,int size)
{
    edict_t *p=shot_player();vec3_t global;char id[96],clicked[CLICKED_TEXT];const char *region=NULL;
    long x=0,y=0,room;int kind,game,have_global,heading,year,month,day,hour,minute;
    if(size<1)return;
    out[0]=0;
    if(!p)place_add(out,size,"map %s; no scene; game unknown; cell unknown; region unknown; global XYZ unknown; "
                    "local XYZ unknown; facing unknown; tilt unknown",sv.active && sv.name[0]?sv.name:"none");
    else{
        have_global=AW_HudViewSource(p->v.origin,global);
        game=AW_SaveMapGame(sv.name);
        place_add(out,size,"map %s; %s; %s",sv.name,have_global?"exterior":"interior",
                  game==1?"base game":game==2?"Tribunal":game==3?"Bloodmoon":"game unknown");
        kind=AW_HudPlayerCell(&x,&y,id,sizeof id,&region);
        if(kind==1)place_add(out,size,"; cell CELL %ld,%ld; region %s",x,y,region && *region?region:"unknown");
        else if(kind==2){
            room=AW_HudRoomNumber();
            if(room>0)place_add(out,size,"; cell INT %ld %s; region none (interior)",room,id);
            else place_add(out,size,"; cell %s; region none (interior)",id[0]?id:"unknown");
        }
        else place_add(out,size,"; cell unknown; region unknown");
        if(have_global)place_add(out,size,"; global XYZ %ld %ld %ld",(long)global[0],(long)global[1],(long)global[2]);
        else place_add(out,size,"; global XYZ none (interior)");
        place_add(out,size,"; local XYZ %ld %ld %ld",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
        /* the compass heading the HUD shows (aw_hud.c compass_heading): runtime +Y is the original's north, engine yaw
         * zero points east; the tilt is its P: */
        heading=(int)anglemod(90-cl.viewangles[YAW]+360);
        place_add(out,size,"; facing %s %03d; tilt %ld",compass_words[((heading+22)/45)&7],heading,(long)cl.viewangles[PITCH]);
    }
    if(AW_ClockReady()){
        AW_ClockDate(&year,&month,&day,&hour,&minute);
        place_add(out,size,"; game day %d.%d.%d %02d:%02d",day,month,year,hour,minute);
    }else place_add(out,size,"; game time unknown");
    if(AW_InspectPinnedLines(clicked,sizeof clicked)>0)place_add(out,size,"; clicked: %s",clicked);
    else place_add(out,size,"; clicked: none");
}

/* ---- the console log */
static void write_out(void)
{
    if(!log_buf || log_used<=0)return;
    if(append_file(log_path,log_buf,log_used))log_bytes+=log_used;else log_failures++;
    log_used=0;
}
/* a print, or a segment's own line: into the buffer (written first when it would not fit; a print larger than the
 * buffer is appended on its own) */
static void collect(const char *msg)
{
    int n;const char *c;
    if(!log_buf || !msg || !*msg)return;
    for(c=msg;*c;c++)if(*c=='\n')log_lines++;
    n=(int)(c-msg);
    if(log_used+n>AW_SHOTLOG_BUFFER)write_out();
    if(n>AW_SHOTLOG_BUFFER){if(append_file(log_path,msg,n))log_bytes+=n;else log_failures++;return;}
    memcpy(log_buf+log_used,msg,n);log_used+=n;
}
static void log_print(const char *msg){collect(msg);}
static void flush_at_exit(void){write_out();}
/* the segment's first or last line: its name, what happened, and the place with the game time */
static void segment_line(const char *what)
{
    char line[AW_SHOTLOG_PLACE+160];int n;
    n=snprintf(line,sizeof line,"=== Console log %s %s: ",seg_name,what);
    if(n<0 || n>=(int)sizeof line-2)return;
    AW_ShotPlace(line+n,(int)sizeof line-n-1);
    strcat(line,"\n");
    collect(line);
}
static void log_off(void)
{
    aw_logtofile_print=NULL;aw_logtofile_open=0;
    free(log_buf);log_buf=NULL;log_used=0;seg_name[0]=0;
}
/* the open segment's last line and its text written; KEEP: the buffer and the print hook stay for the next segment */
static void close_segment(const char *why,int keep)
{
    char what[96];
    if(!aw_logtofile_open)return;
    snprintf(what,sizeof what,"closed (%s; %ld lines)",why,log_lines);
    segment_line(what);
    write_out();
    if(keep)seg_name[0]=0;else log_off();
}
/* NAME opened: the folder made, its first line written at once (a folder or a disk that refuses is said now) */
static int open_segment(const char *name,const char *after)
{
    char rel[AW_SHOTLOG_NAME+16],what[AW_SHOTLOG_NAME+48];
    if(!make_folder("logs")){Con_Printf("dbg logtofile: refused: the folder logs/ cannot be made in the game folder.\n");return 0;}
    snprintf(rel,sizeof rel,"logs/%s.log",name);
    if(!game_path(log_path,sizeof log_path,rel)){Con_Printf("dbg logtofile: refused: the game folder's path is too long.\n");return 0;}
    if(!log_buf && !(log_buf=(char *)AW_TryMalloc(AW_SHOTLOG_BUFFER))){Con_Printf("dbg logtofile: refused: no memory for its 8 KiB buffer.\n");return 0;}
    strcpy(seg_name,name);log_used=0;log_lines=0;log_bytes=0;log_failures=0;
    aw_logtofile_print=log_print;aw_logtofile_open=1;
    next_append=realtime+AW_SHOTLOG_PERIOD;
    if(!log_exit_hook){log_exit_hook=1;atexit(flush_at_exit);}
    if(after && *after)snprintf(what,sizeof what,"opened (AmiWind v" AMIWIND_VERSION "; after %s)",after);
    else snprintf(what,sizeof what,"opened (AmiWind v" AMIWIND_VERSION ")");
    segment_line(what);
    write_out();
    if(log_failures){log_off();Con_Printf("dbg logtofile: refused: %s cannot be written.\n",rel);return 0;}
    return 1;
}
static void log_status(void)
{
    if(!aw_logtofile_open){Con_Printf("Console log: off (dbg logtofile NAME writes logs/NAME.log, shots into shots/NAME/).\n");return;}
    Con_Printf("Console log: logs/%s.log, %ld lines, %ld bytes written%s; shots into shots/%s/; dbg logtofile off closes it.\n",
               seg_name,log_lines,log_bytes,log_failures?" (an append FAILED)":"",seg_name);
}
static void logtofile_command(void)
{
    const char *a=Cmd_Argc()>1?Cmd_Argv(1):"";char old[AW_SHOTLOG_NAME+1];
    con_asked_reply++;   /* replies: shown, logged and in a script's result with the console stream off too */
    if(Cmd_Argc()>2)Con_Printf(USAGE_LOG);
    else if(Cmd_Argc()==1 || !Q_strcasecmp((char *)a,"status"))log_status();
    else if(!Q_strcasecmp((char *)a,"off")){
        if(!aw_logtofile_open)Con_Printf("Console log: already off.\n");
        else{Con_Printf("Console log: logs/%s.log closed.\n",seg_name);close_segment("dbg logtofile off",0);}
    }
    else if(!AW_ShotNameOk(a))name_refusal("dbg logtofile",a);
    else if(aw_logtofile_open && !strcmp(a,seg_name))Con_Printf("Console log: logs/%s.log is already open.\n",seg_name);
    else{
        old[0]=0;
        if(aw_logtofile_open){
            Con_Printf("Console log: logs/%s.log closed, logs/%s.log next.\n",seg_name,a);
            strcpy(old,seg_name);close_segment("the next segment opened",1);
        }
        if(open_segment(a,old))
            Con_Printf("Console log: logs/%s.log open (appended), shots into shots/%s/; dbg logtofile off closes it.\n",a,a);
        else if(aw_logtofile_open)log_off();   /* the next one refused: the closed one stays closed */
    }
    con_asked_reply--;
}
void AW_LogToFileFrame(void)
{
    if(!aw_logtofile_open)return;
    if(next_append>realtime+AW_SHOTLOG_PERIOD)next_append=realtime;   /* the clock went back */
    if(realtime<next_append)return;
    next_append=realtime+AW_SHOTLOG_PERIOD;
    write_out();
}
void AW_LogToFileQuit(void){close_segment("quit",0);}
void AW_LogToFileFatal(const char *text)
{
    char line[320];
    if(!aw_logtofile_open)return;
    snprintf(line,sizeof line,"=== Console log %s ended by a fatal error: %s\n",seg_name,text?text:"");
    collect(line);
    write_out();
    /* ended here: Sys_Error's Host_Shutdown then finds it closed and reads no place; the buffer is left to the exit */
    aw_logtofile_print=NULL;aw_logtofile_open=0;
}

/* ---- the shot */
static void screenshot_command(void)
{
    char folder[AW_SHOTLOG_NAME+8],rel[2*AW_SHOTLOG_NAME+24],place[AW_SHOTLOG_PLACE];const char *name=NULL;int n,existed=0;
    if(Cmd_Argc()>2){Con_Printf(USAGE_SHOT);return;}
    if(Cmd_Argc()==2){name=Cmd_Argv(1);if(!AW_ShotNameOk(name)){name_refusal("dbg screenshot",name);return;}}
    if(!vid.buffer){Con_Printf("dbg screenshot: refused: no frame has been drawn yet.\n");return;}
    if(seg_name[0])snprintf(folder,sizeof folder,"shots/%s",seg_name);else strcpy(folder,"shots");
    if(!make_folder("shots") || !make_folder(folder)){
        Con_Printf("dbg screenshot: refused: the folder %s/ cannot be made in the game folder.\n",folder);return;
    }
    if(name){snprintf(rel,sizeof rel,"%s/%s.pcx",folder,name);existed=game_file_exists(rel);}
    else{
        if(strcmp(hint_folder,folder)){strcpy(hint_folder,folder);hint_next=1;}
        for(n=hint_next<1?1:hint_next;n<=AW_SHOTLOG_LAST;n++){
            snprintf(rel,sizeof rel,"%s/shot%04d.pcx",folder,n);
            if(!game_file_exists(rel))break;
        }
        if(n>AW_SHOTLOG_LAST){
            Con_Printf("dbg screenshot: refused: %s/ holds shot0001.pcx to shot%d.pcx; give a NAME or open another "
                       "segment (dbg logtofile NAME).\n",folder,AW_SHOTLOG_LAST);return;
        }
        hint_next=n+1;
    }
    D_EnableBackBufferAccess();
    WritePCXfile(rel,vid.buffer,vid.width,vid.height,vid.rowbytes,host_basepal);
    D_DisableBackBufferAccess();
    if(!game_file_exists(rel)){
        Con_Printf("dbg screenshot: FAILED: %s was not written (no memory for the picture, or the disk).\n",rel);return;
    }
    AW_ShotPlace(place,sizeof place);
    con_asked_reply++;   /* a reply: shown, logged and in a script's result with the console stream off too */
    Con_Printf("Shot: %s%s; %s\n",rel,existed?" (replaced)":"",place);
    con_asked_reply--;
}
void AW_ShotLogInit(void)
{
    Cmd_AddCommand("aw_screenshot",screenshot_command);   /* dbg screenshot */
    Cmd_AddCommand("aw_logtofile",logtofile_command);     /* dbg logtofile */
}
