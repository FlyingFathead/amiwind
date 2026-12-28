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
 * THE SEGMENT'S TABLES (PLAYTHROUGH-REPORT-FILES-73): beside its log each segment writes two CSV files in its own
 * folder, logs/NAME/ (the name with .log is all the 30 characters allow): frames.csv, a row a second of real time
 * (the second since the segment opened, the game time, the place as the HUD shows it: map, cell, local XYZ, facing and
 * tilt; the frames drawn, the FPS, the mean and the worst frame time; the Hunk in use and exec's free Fast RAM), and
 * combat.csv, a row a blow as the combat readout resolves it (aw_combat.c print_swing_at, with the readout's lines
 * on or off: the time, the game time, the map and local XYZ, the attacker, the target, the attack, the outcome, critical
 * and knockdown, the damage and what it took, chance and roll, and what the target had left when the readout knows it).
 * A header row starts a file that was not there. tools/playthrough_report.py reads both into its summary.
 * NAMES: letters, digits, - and _, at most 26 (AW_SHOTLOG_NAME), so NAME.pcx and NAME.log keep to the 30 characters a
 * name may have on the Amiga's own file system. Folders are made when missing (dos.library CreateDir on the Amiga, as
 * aw_cam.c and aw_save.c make theirs: the engine's Sys_mkdir is empty there; mkdir on the host).
 * COST: off (the default; not saved, a session's tool like the remote console: a load or New Game leaves it as it is):
 * one pointer test a console print (console.c aw_logtofile_print) and one flag test a frame (host.c); nothing allocated.
 * On: an 8 KiB buffer allocated at the open and freed at the close; each print copied into it and its line ends counted;
 * the buffer written in ONE append (open, seek to the end, write, close: the Amiga C library does not honour O_APPEND,
 * REMOTE-CONSOLE-APPEND-31) at most twice a second while lines wait, when it is full, at a segment's close, at quit
 * (Host_Shutdown) and at a fatal error (Sys_Error), so no print waits on the disk (as aw_remote.c's console.log). The
 * tables: two 2 KiB buffers allocated with the segment and written with its lines; a frame adds its time to the second's
 * sums, a second one row; a blow one row (one pointer test a blow while off, aw_combat.c aw_combat_table). A shot:
 * the frame packed into the hunk's temporary space (width x height x 2 + 1000 bytes, as the screenshot command) and
 * written in one file, an existence look per number tried for an automatic name. */
#include <stdarg.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include "quakedef.h"
#ifdef AMIGA
#include <proto/dos.h>
#include <proto/exec.h>
#include <exec/memory.h>
#else
#include <sys/stat.h>
#endif
#include "amiwind_version.h"
#include "aw_shotlog.h"
#include "aw_editdisk.h"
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
/* DBG-SCREENSHOT-READING-PALETTE-76: the palette the screen is shown in now, as view.c V_UpdatePalette picks it before
 * the colour shifts and the gamma: a film's (aw_movie.c), else a window's own (aw_ui.c AW_UIMenuPalette: the reading
 * paper's bank and inks while a book, a scroll or the journal is open, the dialogue's golds, a menu's, the loading
 * screen's), else the game's. Up to v0.0.76-dev2 every shot was written with the game's palette (host_basepal), so a
 * reading screen's PCX showed its paper entries (225 to 253) in the status bar's colours, not as it was seen. */
byte *AW_ScreenPalette(void)
{
    byte *p=AW_MoviePalette();
    if(!p)p=AW_UIMenuPalette();
    return p?p:host_basepal;
}
extern int con_asked_reply;            /* console.c: > 0 while a reply prints (it shows with the console stream off) */
extern void (*aw_combat_table)(const char *fields);   /* aw_combat.c: a blow's fields, NULL while no segment is open */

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
/* the segment's tables: logs/NAME/frames.csv and logs/NAME/combat.csv */
typedef struct {char path[MAX_OSPATH];char *buf;int used;long rows;int failures;} table_t;
static table_t frames_table,combat_table;
static double seg_start,sec_start,last_frame,frame_sum,frame_worst;static long sec_frames;
#define FRAMES_HEADER "second,game_time,map,cell,local_x,local_y,local_z,facing,tilt,frames,fps,mean_frame_ms," \
                      "worst_frame_ms,heap_used_bytes,free_fast_bytes\n"
#define COMBAT_HEADER "second,game_time,map,local_x,local_y,local_z,attacker,target,attack,outcome,critical,knockdown," \
                      "damage,damage_to,chance,roll,target_fatigue,target_fatigue_max,target_health,target_health_max," \
                      "target_state\n"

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
/* DBG-WRITEMAP-ROUTE-77: the folder, the look and the append for dbg writemap's trail (aw_shotlog.h) */
int AW_ShotLogFolder(const char *rel){return make_folder(rel);}
int AW_ShotLogExists(const char *rel){return game_file_exists(rel);}
int AW_ShotLogAppend(const char *rel,const char *data,int len)
{
    char path[MAX_OSPATH];
    return game_path(path,sizeof path,rel) && append_file(path,data,len);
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

/* ---- the segment's tables (PLAYTHROUGH-REPORT-FILES-73) */
/* TEXT as one CSV field: as it is, or in double quotes (its own doubled) when it holds a comma, a quote or a line end */
static void csv_field(char *out,int size,const char *text)
{
    const char *c;int n=0;
    if(size<1)return;
    if(!text)text="";
    if(!strpbrk(text,",\"\r\n")){snprintf(out,size,"%s",text);return;}
    if(n<size-1)out[n++]='"';
    for(c=text;*c && n<size-3;c++){
        if(*c=='\r' || *c=='\n'){out[n++]=' ';continue;}
        if(*c=='"')out[n++]='"';
        out[n++]=*c;
    }
    out[n++]='"';out[n]=0;
}
void AW_ShotLogCsv(char *out,int size,const char *text){csv_field(out,size,text);}
/* the row's start: the second since the segment opened, the game time, the map, (CELL: the cell,) local XYZ, (VIEW:
 * facing and tilt) */
static void row_place(char *out,int size,int cell,int view)
{
    edict_t *p=shot_player();char id[96],field[200];const char *region=NULL;long x=0,y=0,room;int kind,year,month,day,hour,minute;
    out[0]=0;
    place_add(out,size,"%.2f,",realtime-seg_start);
    if(AW_ClockReady()){AW_ClockDate(&year,&month,&day,&hour,&minute);place_add(out,size,"%d.%d.%d %02d:%02d,",day,month,year,hour,minute);}
    else place_add(out,size,",");
    csv_field(field,sizeof field,sv.active && sv.name[0]?sv.name:"none");place_add(out,size,"%s,",field);
    if(cell){
        field[0]=0;
        if(p){
            kind=AW_HudPlayerCell(&x,&y,id,sizeof id,&region);
            if(kind==1)snprintf(field,sizeof field,"CELL %ld %ld",x,y);
            else if(kind==2){
                char text[140];room=AW_HudRoomNumber();
                if(room>0)snprintf(text,sizeof text,"INT %ld %s",room,id);else snprintf(text,sizeof text,"%s",id);
                csv_field(field,sizeof field,text);
            }
        }
        place_add(out,size,"%s,",field);
    }
    if(p)place_add(out,size,"%ld,%ld,%ld,",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
    else place_add(out,size,",,,");
    if(view){
        if(p)place_add(out,size,"%03d,%ld,",(int)anglemod(90-cl.viewangles[YAW]+360),(long)cl.viewangles[PITCH]);
        else place_add(out,size,",,");
    }
}
static void table_write(table_t *t)
{
    if(!t->buf || t->used<=0)return;
    if(!append_file(t->path,t->buf,t->used))t->failures++;
    t->used=0;
}
/* ROW into the table's buffer (written first when it would not fit); ROWS counts the rows after the header */
static void table_add(table_t *t,const char *row,int counted)
{
    int n;
    if(!t->buf)return;
    n=(int)strlen(row);
    if(t->used+n>AW_SHOTLOG_TABLE)table_write(t);
    if(n>AW_SHOTLOG_TABLE)return;
    memcpy(t->buf+t->used,row,n);t->used+=n;
    if(counted)t->rows++;
}
/* REL (under the game folder) opened for the segment: its header row when the file is new; 0 when it cannot be */
static int table_open(table_t *t,const char *rel,const char *header)
{
    int fresh=!game_file_exists(rel);
    t->used=0;t->rows=0;t->failures=0;
    if(!game_path(t->path,sizeof t->path,rel))return 0;
    if(!t->buf && !(t->buf=(char *)AW_TryMalloc(AW_SHOTLOG_TABLE)))return 0;
    if(fresh)table_add(t,header,0);
    table_write(t);
    if(t->failures){free(t->buf);t->buf=NULL;return 0;}
    return 1;
}
static void table_close(table_t *t){table_write(t);free(t->buf);t->buf=NULL;t->used=0;}
/* the second's row: its frames, FPS, mean and worst frame time, the memory */
static void frames_row(void)
{
    char row[AW_SHOTLOG_PLACE/4];double span=realtime-sec_start;long fast=-1;
    if(!frames_table.buf || sec_frames<=0)return;
#if defined(AMIGA) && defined(__m68k__)
    fast=(long)AvailMem(MEMF_FAST);
#endif
    row_place(row,sizeof row,1,1);
    place_add(row,sizeof row,"%ld,%.1f,%.1f,%.1f,%d,",sec_frames,span>0?sec_frames/span:0.0,frame_sum*1000/sec_frames,
              frame_worst*1000,Hunk_LowMark()+Hunk_HighMark());
    if(fast>=0)place_add(row,sizeof row,"%ld",fast);
    place_add(row,sizeof row,"\n");
    table_add(&frames_table,row,1);
    sec_start=realtime;sec_frames=0;frame_sum=frame_worst=0;
}
/* a blow's FIELDS (aw_combat.c print_swing_at): its row */
static void combat_row(const char *fields)
{
    char row[AW_SHOTLOG_PLACE/4];
    row_place(row,sizeof row,0,0);
    place_add(row,sizeof row,"%s\n",fields?fields:"");
    table_add(&combat_table,row,1);
}
static void tables_write(void){table_write(&frames_table);table_write(&combat_table);}
static void tables_close(void)
{
    aw_combat_table=NULL;
    frames_row();   /* the last part second */
    table_close(&frames_table);table_close(&combat_table);
}
/* the segment NAME's folder logs/NAME/ and its two tables; 0 (and none open) when they cannot be */
static int tables_open(const char *name)
{
    char folder[AW_SHOTLOG_NAME+8],rel[AW_SHOTLOG_NAME+24];
    snprintf(folder,sizeof folder,"logs/%s",name);
    if(!make_folder(folder))return 0;
    snprintf(rel,sizeof rel,"%s/frames.csv",folder);
    if(!table_open(&frames_table,rel,FRAMES_HEADER))return 0;
    snprintf(rel,sizeof rel,"%s/combat.csv",folder);
    if(!table_open(&combat_table,rel,COMBAT_HEADER)){table_close(&frames_table);return 0;}
    seg_start=sec_start=last_frame=realtime;sec_frames=0;frame_sum=frame_worst=0;
    aw_combat_table=combat_row;
    return 1;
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
static void flush_at_exit(void){write_out();tables_write();}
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
    tables_close();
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
    tables_close();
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
    if(!tables_open(name))
        Con_Printf("dbg logtofile: logs/%s/frames.csv and combat.csv cannot be written: the log goes on without them.\n",name);
    return 1;
}
static void log_status(void)
{
    if(!aw_logtofile_open){Con_Printf("Console log: off (dbg logtofile NAME writes logs/NAME.log and the tables logs/NAME/frames.csv "
                                      "and combat.csv, shots into shots/NAME/).\n");return;}
    Con_Printf("Console log: logs/%s.log, %ld lines, %ld bytes written%s; ",seg_name,log_lines,log_bytes,
               log_failures?" (an append FAILED)":"");
    if(frames_table.buf)Con_Printf("tables logs/%s/frames.csv %ld rows, combat.csv %ld rows%s; ",seg_name,frames_table.rows,
                                   combat_table.rows,frames_table.failures || combat_table.failures?" (an append FAILED)":"");
    else Con_Printf("no tables; ");
    Con_Printf("shots into shots/%s/; dbg logtofile off closes it.\n",seg_name);
}
/* EDITOR-DISK-SWAP-WRONG-DISK-77: the scratch file stays with the volume it was
 * made on (aw_editdisk.h) and is pinned through the handle that writes it. It is
 * published or removed only when that volume is in the drive, the name still
 * points at that very file and it holds the bytes the export wrote. Otherwise
 * nothing is moved or removed: the player is told which disk to put back (or which
 * file to check), and the next export removes the scratch file once its disk is
 * back and the file there is still that file with those bytes. */
#define EXPORT_SCRATCH "aw-export.tmp"
#define EXPORT_HALF 4096   /* bytes compared at a time: the 8192-byte buffer's halves */
static struct {char vol[32];long id[3];edit_pin_t pin;long len;unsigned long sum;int set;} export_left;
/* the scratch file on DISK is the one this export wrote (MADE) and holds the log's first N bytes, no more */
static int scratch_ours(edit_vol_t *disk,const edit_pin_t *made,FILE *in,char *buf,long n)
{
    edit_rh copy;long k,checked=0;int ok=1;char *back=buf+EXPORT_HALF;
    if(n<0 || !edit_here(disk) || !edit_owns(disk,EXPORT_SCRATCH,made))return 0;
    if(fseek(in,0,SEEK_SET) || !edit_open_in(disk,EXPORT_SCRATCH,&copy))return 0;
    while(ok && checked<n){
        k=n-checked>EXPORT_HALF?EXPORT_HALF:n-checked;
        if((long)fread(buf,1,(size_t)k,in)!=k || edit_read(copy,back,k)!=k || memcmp(buf,back,(size_t)k))ok=0;
        else checked+=k;
    }
    if(ok && edit_read(copy,back,1)!=0)ok=0;
    if(!edit_close_in(copy))ok=0;
    /* the bytes read were that file's: the same volume and the same file after the last read */
    return ok && edit_here(disk) && edit_owns(disk,EXPORT_SCRATCH,made);
}
/* the byte sum of the log's first N bytes (what a scratch file of N bytes holds) */
static int log_sum(FILE *in,char *buf,long n,unsigned long *sum)
{
    long k;
    *sum=EDIT_SUM_START;
    if(n<0 || fseek(in,0,SEEK_SET))return 0;
    for(;n>0;n-=k){
        k=n>EXPORT_HALF?EXPORT_HALF:n;
        if((long)fread(buf,1,(size_t)k,in)!=k)return 0;
        *sum=edit_sum(buf,k,*sum);
    }
    return 1;
}
/* The scratch file an earlier export left on this disk: removed when it is still that file with those bytes.
 * 0: something else has that name, which is left as it is (the player told). */
static int clear_left(edit_vol_t *disk,const char *scratch)
{
    long len;unsigned long sum;
    if(!export_left.set || !edit_same_volume(disk,export_left.vol,export_left.id) || !edit_here(disk))return 1;
    if(edit_missing_in(disk,EXPORT_SCRATCH)){export_left.set=0;return 1;}
    if(export_left.len<0 && edit_owns(disk,EXPORT_SCRATCH,&export_left.pin)){
        Con_Printf("Export: %s on %s was left by an export that failed while writing it. Check it and remove it "
                   "by hand before retrying.\n",scratch,disk->vol);
        return 0;
    }
    if(!edit_owns(disk,EXPORT_SCRATCH,&export_left.pin) || !edit_sum_in(disk,EXPORT_SCRATCH,&len,&sum) ||
       len!=export_left.len || sum!=export_left.sum){
        Con_Printf("Export: %s on %s is not the copy an earlier export left there, so it was not removed. "
                   "Check it before retrying.\n",scratch,disk->vol);
        return 0;
    }
    if(!edit_drop_in(disk,EXPORT_SCRATCH)){Con_Printf("Export: check %s before retrying.\n",scratch);return 0;}
    export_left.set=0;
    return 1;
}
/* Explicit snapshot of a closed segment. No floppy access at all while recording.
 * Read the destination back against the source before publishing the new name. */
static void export_log(void)
{
    const char *name=Cmd_Argv(2),*kind=Cmd_Argc()>3?Cmd_Argv(3):"log";
    const char *stem=Cmd_Argc()>4?Cmd_Argv(4):name,*suffix,*leaf,*scratch="DF0:" EXPORT_SCRATCH;
    char rel[64],path[MAX_OSPATH],dest[40],*buf;FILE *in;
    edit_vol_t disk;edit_pin_t made;edit_fh fd;
    int ok=1,took,wrote=1,closed;size_t n,failed=0;long total=0,have,want;unsigned long sum;
    if(Cmd_Argc()>5 || !AW_ShotNameOk(name) || !AW_ShotNameOk(stem))goto usage;
    if(!Q_strcasecmp((char *)kind,"log")){
        snprintf(rel,sizeof(rel),"logs/%s.log",name);suffix=".log";
    }else{
        if(!Q_strcasecmp((char *)kind,"frames"))suffix="-f.csv";
        else if(!Q_strcasecmp((char *)kind,"combat"))suffix="-c.csv";
        else goto usage;
        snprintf(rel,sizeof(rel),"logs/%s/%s.csv",name,suffix[1]=='f'?"frames":"combat");
    }
    if(strlen(stem)+strlen(suffix)>30){Con_Printf("Export: use a shorter output name (24 for a table).\n");return;}
    if(aw_logtofile_open){Con_Printf("Export: close the log first with dbg logtofile off.\n");return;}
    if(!game_path(path,sizeof(path),rel) || !(in=fopen(path,"rb"))){
        Con_Printf("Export: cannot read %s.\n",rel);return;}
    snprintf(dest,sizeof(dest),"DF0:%s%s",stem,suffix);
    if(!edit_bind(&disk,dest,&leaf)){fclose(in);Con_Printf("Export: %s exists or disk unavailable.\n",dest);return;}
    if(!clear_left(&disk,scratch)){edit_unbind(&disk);fclose(in);return;}
    if(!edit_missing_in(&disk,leaf)){
        edit_unbind(&disk);fclose(in);Con_Printf("Export: %s exists or disk unavailable.\n",dest);return;}
    if(!(buf=AW_TryMalloc(8192))){edit_unbind(&disk);fclose(in);Con_Printf("Export: no memory for copy.\n");return;}
    if(!edit_create_in(&disk,EXPORT_SCRATCH,&fd)){
        free(buf);edit_unbind(&disk);fclose(in);
        Con_Printf("Export: cannot create %s. Check disk and write protection.\n",scratch);return;
    }
    while((n=fread(buf,1,4096,in))!=0){
        if(!edit_write(fd,buf,(long)n)){wrote=0;failed=n;break;}
        total+=(long)n;
    }
    /* the scratch file is the one this handle wrote, wherever its name points after the close */
    took=edit_pin_fh(fd,&made);
    have=took?made.k[2]:-1;
    closed=edit_close(fd);
    if(!wrote || !closed || ferror(in) || !total)ok=0;
    /* the bytes it holds: every byte written, when each write and the close worked; after a failure what its
     * handle said, when that is within what was sent; else not known, and nothing is removed */
    want=wrote && closed?total:have>=total && have<=total+(long)failed?have:-1;
    if(ok && took && scratch_ours(&disk,&made,in,buf,total) && edit_move_in(&disk,EXPORT_SCRATCH,leaf))
        Con_Printf("Export: verified %ld bytes from %s to %s.\n",total,rel,dest);
    else if(took && scratch_ours(&disk,&made,in,buf,want)){
        Con_Printf("Export failed: %s kept. Check disk space and destination.\n",rel);
        if(!edit_drop_in(&disk,EXPORT_SCRATCH))Con_Printf("Export: check %s before retrying.\n",scratch);
    }else{
        if(took){   /* the file this export left, for when its disk is back (its bytes unknown: never removed) */
            strcpy(export_left.vol,disk.vol);memcpy(export_left.id,disk.id,sizeof(export_left.id));
            export_left.pin=made;export_left.len=want>=0 && log_sum(in,buf,want,&sum)?want:-1;
            export_left.sum=export_left.len>=0?sum:0;export_left.set=1;
        }
        Con_Printf("Export failed: nothing on the disk in DF0: was moved or removed (%s is kept). ",rel);
        if(!edit_here(&disk))Con_Printf("Put back the disk named %s; %s was left on it.\n",disk.vol,EXPORT_SCRATCH);
        else Con_Printf("%s there is not the file this export wrote. If the disk was changed, put back the disk named "
                        "%s; otherwise check that file before retrying.\n",scratch,disk.vol);
    }
    free(buf);
    fclose(in);
    edit_unbind(&disk);
    return;
usage:
    Con_Printf("Usage: dbg logtofile export NAME [log / frames / combat] [OUTPUTNAME] to DF0:\n");
}
static void logtofile_command(void)
{
    const char *a=Cmd_Argc()>1?Cmd_Argv(1):"";char old[AW_SHOTLOG_NAME+1];
    con_asked_reply++;   /* replies: shown, logged and in a script's result with the console stream off too */
    if(Cmd_Argc()>=3 && !Q_strcasecmp((char *)a,"export")){
        void *old_window=edit_quiet();
        export_log();
        edit_restore(old_window);
    }
    else if(Cmd_Argc()>2)Con_Printf(USAGE_LOG);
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
        if(open_segment(a,old)){
            if(frames_table.buf)Con_Printf("Console log: logs/%s.log open (appended), shots into shots/%s/, tables into "
                                           "logs/%s/ (frames.csv, combat.csv); dbg logtofile off closes it.\n",a,a,a);
            else Con_Printf("Console log: logs/%s.log open (appended), shots into shots/%s/; dbg logtofile off closes it.\n",a,a);
        }
        else if(aw_logtofile_open)log_off();   /* the next one refused: the closed one stays closed */
    }
    con_asked_reply--;
}
void AW_LogToFileFrame(void)
{
    if(!aw_logtofile_open)return;
    if(frames_table.buf){   /* the frame's time into the second's sums; a second, its row */
        double dt=realtime-last_frame;
        last_frame=realtime;
        if(dt<0 || dt>60)dt=0;   /* the clock went back or stood (a load, a pause of the emulator) */
        sec_frames++;frame_sum+=dt;if(dt>frame_worst)frame_worst=dt;
        if(realtime<sec_start)sec_start=realtime;
        if(realtime-sec_start>=1.0)frames_row();
    }
    if(next_append>realtime+AW_SHOTLOG_PERIOD)next_append=realtime;   /* the clock went back */
    if(realtime<next_append)return;
    next_append=realtime+AW_SHOTLOG_PERIOD;
    write_out();
    tables_write();
}
void AW_LogToFileQuit(void){close_segment("quit",0);}
void AW_LogToFileFatal(const char *text)
{
    char line[320];
    if(!aw_logtofile_open)return;
    snprintf(line,sizeof line,"=== Console log %s ended by a fatal error: %s\n",seg_name,text?text:"");
    collect(line);
    write_out();
    aw_combat_table=NULL;tables_write();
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
    WritePCXfile(rel,vid.buffer,vid.width,vid.height,vid.rowbytes,AW_ScreenPalette());   /* the colours as seen */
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
