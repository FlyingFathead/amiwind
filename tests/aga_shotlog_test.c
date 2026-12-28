/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg screenshot and dbg logtofile (aw_shotlog.c; MACRO-SHOT-AND-DONE-NOTIFY-74, DBG-LOGTOFILE-SEGMENTS-74), natively:
 * off by default; the shot's line carries every place field (exterior, interior, no scene, the clicked object);
 * automatic names never take an existing file; a given name is used as given and a bad one refused with its reason;
 * the folders made when missing; the log buffered (nothing on the disk before its half second), a segment switch writes
 * the old one's lines and its closing line and opens the next with its opening line; off, quit and a fatal error close
 * it; a log that cannot be written is refused. Runs in its own temp folder (compile_run's working folder).
 * DBG-SCREENSHOT-READING-PALETTE-76: a shot carries the palette the screen is shown in (AW_ScreenPalette): a reading
 * screen's (the window palette with the paper's entries 225 to 253 and its inks), a film's before it, the game's when
 * neither is shown. Fails on v0.0.76-dev2's aw_shotlog.c, which wrote the game's palette with every shot. */
#include "quakedef.h"
#include "aw_shotlog.h"
#include "aw_inspect.h"
#include <assert.h>
#include <sys/stat.h>

#ifdef AW_EXPORT_SWAP
#include <unistd.h>
#include <dirent.h>
/* In the fixture DF0: is part of the leaf name. Change just its two
 * bindings when export closes the scratch file after byte comparison.
 * AW_EXPORT_SWAP 1: the second disk holds another aw-export.tmp; 2: and the
 * destination's name; 3: an aw-export.tmp with the same bytes as the first
 * disk's (the same name and bytes, another file); 4: another aw-export.tmp put
 * in its place as the export closes the file it wrote, before anything checks it.
 * AW_EXPORT_RETRY 1: once the first disk is back, its left aw-export.tmp is
 * rewritten in place (the same file, other bytes) before the next export. */
static int swap_pending;
static char second_disk[4096];   /* every DF0: file of the second disk as the change left it */
static void other_file(const char *path,const char *value){
    FILE *out=fopen(path,"wb");
    assert(out && fputs(value,out)>=0 && fclose(out)==0);
}
static int by_name(const void *a,const void *b){return strcmp(*(char *const *)a,*(char *const *)b);}
/* the whole disk as the fixture has it: every DF0: file, in name order, with its bytes */
static void disk_text(char *out,size_t size){
    DIR *d=opendir(".");struct dirent *e;struct stat st;char *names[64];int n=0,i,c;size_t k;FILE *f;
    assert(d);
    while((e=readdir(d))!=NULL)
        if(!strncmp(e->d_name,"DF0:",4) && !stat(e->d_name,&st) && S_ISREG(st.st_mode)){
            assert(n<64);names[n++]=strdup(e->d_name);
        }
    closedir(d);qsort(names,n,sizeof(*names),by_name);
    out[0]=0;k=0;
    for(i=0;i<n;i++){
        k+=(size_t)snprintf(out+k,size-k,"%s=",names[i]);assert(k<size);
        f=fopen(names[i],"rb");assert(f);
        while((c=fgetc(f))!=EOF){assert(k+2<size);out[k++]=(char)c;}
        out[k++]=';';out[k]=0;fclose(f);free(names[i]);
    }
}
int __real_fclose(FILE *);
int __wrap_fclose(FILE *stream){
    struct stat opened,named;
    int change=swap_pending && !fstat(fileno(stream),&opened) &&
        !stat("DF0:aw-export.tmp",&named) &&
        opened.st_dev==named.st_dev && opened.st_ino==named.st_ino;
    int result=__real_fclose(stream);
    if(change){
        swap_pending=0;
        assert(!result && !rename("DF0:aw-export.tmp","original.tmp"));
#if AW_EXPORT_SWAP == 3
        {
            FILE *a=fopen("original.tmp","rb"),*b=fopen("DF0:aw-export.tmp","wb");int c;
            assert(a && b);
            while((c=fgetc(a))!=EOF)assert(fputc(c,b)!=EOF);
            assert(!fclose(a) && !fclose(b));
        }
#else
        other_file("DF0:aw-export.tmp","unrelated recovery");
#endif
#if AW_EXPORT_SWAP == 2
        other_file("DF0:swap.log","unrelated log");
#endif
        disk_text(second_disk,sizeof(second_disk));
    }
    return result;
}
#if AW_EXPORT_SWAP == 4
int __real_close(int);
int __wrap_close(int fd){
    struct stat opened,named;
    int change=swap_pending && !fstat(fd,&opened) && !stat("DF0:aw-export.tmp",&named) &&
        opened.st_dev==named.st_dev && opened.st_ino==named.st_ino;
    int result=__real_close(fd);
    if(change){   /* the export's file put aside under another name, another file in its place */
        swap_pending=0;
        assert(!result && !rename("DF0:aw-export.tmp","original.tmp"));
        other_file("DF0:aw-export.tmp","unrelated recovery");
        disk_text(second_disk,sizeof(second_disk));
    }
    return result;
}
#endif
#endif
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;viddef_t vid;double realtime;
char com_gamedir[MAX_OSPATH];byte *host_basepal;int con_asked_reply;
void (*aw_logtofile_print)(const char *msg);   /* console.c's hook */
void (*aw_combat_table)(const char *fields);   /* aw_combat.c's hook (the combat table) */
int Hunk_LowMark(void){return 1000;}
int Hunk_HighMark(void){return 24;}
static char printed[65536];static int pcx_writes,have_global,cell_kind,map_game,clock_ready;static long room;
static const char *pinned_text;static char cell_id[96];
static edict_t player_edict;static client_t client;
typedef void (*command_t)(void);
static struct {const char *name;command_t fn;} commands[4];static int command_count;
static const char *argv_now[5];static int argc_now;
void Cmd_AddCommand(char *name,xcommand_t fn){commands[command_count].name=name;commands[command_count++].fn=fn;}
int Cmd_Argc(void){return argc_now;}
char *Cmd_Argv(int i){return (char *)(i<argc_now?argv_now[i]:"");}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
float anglemod(float a){while(a>=360)a-=360;while(a<0)a+=360;return a;}
int Sys_FileTime(char *path){FILE *f=fopen(path,"rb");if(!f)return -1;fclose(f);return 1;}
/* the console as console.c prints: the text, then the log's hook */
void Con_Printf(char *fmt,...){
    char msg[4096];va_list ap;
    va_start(ap,fmt);vsnprintf(msg,sizeof msg,fmt,ap);va_end(ap);
    strncat(printed,msg,sizeof(printed)-strlen(printed)-1);
    if(aw_logtofile_print)aw_logtofile_print(msg);
}
/* the palettes: the game's (its entries 225 to 253 the status bar's colours), a reading screen's window palette (the
 * paper's cream there, the inks at 236, 240 and 253), a film's; the PCX keeps the palette it was given, as screen.c's
 * writer appends it to the file */
static byte game_palette[768],paper_palette[768],film_palette[768],shot_palette[768];
static int window_shown,film_shown;static const byte *shot_given;
byte *AW_UIMenuPalette(void){return window_shown?paper_palette:NULL;}
byte *AW_MoviePalette(void){return film_shown?film_palette:NULL;}
void WritePCXfile(char *filename,byte *data,int width,int height,int rowbytes,byte *palette){
    char path[256];FILE *f;(void)data;(void)width;(void)height;(void)rowbytes;
    sprintf(path,"%s/%s",com_gamedir,filename);f=fopen(path,"wb");assert(f);fputs("PCX",f);fclose(f);pcx_writes++;
    shot_given=palette;assert(palette);memcpy(shot_palette,palette,768);
}
static void palettes(void){
    int i;
    for(i=0;i<768;i++){game_palette[i]=(byte)(i/3);paper_palette[i]=game_palette[i];film_palette[i]=(byte)(255-i/3);}
    for(i=225;i<=253;i++){paper_palette[3*i]=232;paper_palette[3*i+1]=(byte)(200+i-225);paper_palette[3*i+2]=160;}
    paper_palette[3*236]=202;paper_palette[3*236+1]=165;paper_palette[3*236+2]=96;    /* the scroll's buttons' inks */
    paper_palette[3*240]=243;paper_palette[3*240+1]=237;paper_palette[3*240+2]=221;
    paper_palette[3*253]=200;paper_palette[3*253+1]=60;paper_palette[3*253+2]=30;
    host_basepal=game_palette;
}
static int shot_in(const byte *pal){return shot_given==pal && !memcmp(shot_palette,pal,768);}
void D_EnableBackBufferAccess(void){}
void D_DisableBackBufferAccess(void){}
int AW_HudViewSource(const float *local,float *world){
    if(!have_global)return 0;
    world[0]=local[0]-13000;world[1]=local[1]-71000;world[2]=local[2]+5;return 1;
}
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    *region=NULL;if(size>0)id[0]=0;
    if(cell_kind==1){*x=-2;*y=-9;*region="Bitter Coast Region";}
    if(cell_kind==2){strncpy(id,cell_id,size-1);id[size-1]=0;}
    return cell_kind;
}
long AW_HudRoomNumber(void){return room;}
int AW_SaveMapGame(const char *map){(void)map;return map_game;}
int AW_ClockReady(void){return clock_ready;}
void AW_ClockDate(int *year,int *month,int *day,int *hour,int *minute){*year=427;*month=8;*day=16;*hour=9;*minute=5;}
int AW_InspectPinnedLines(char *out,int size){
    if(!pinned_text){if(size>0)out[0]=0;return 0;}
    strncpy(out,pinned_text,size-1);out[size-1]=0;return 2;
}

static void run(const char *a0,const char *a1){
    int i;argv_now[0]=a0;argv_now[1]=a1;argc_now=a1?2:1;printed[0]=0;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i].name,a0)){commands[i].fn();return;}
    assert(!"command registered");
}
static void shot(const char *name){run("aw_screenshot",name);}
static void export_to_disk(const char *name,const char *kind,const char *dest){
    int i;
    argv_now[0]="aw_logtofile";argv_now[1]="export";argv_now[2]=name;argv_now[3]=kind;argv_now[4]=dest;
    argc_now=dest?5:kind?4:3;printed[0]=0;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i].name,argv_now[0])){
        commands[i].fn();
        assert(printed[0] && printed[strlen(printed)-1]=='\n');
        return;
    }
    assert(!"log command registered");
}
static void logto(const char *name){run("aw_logtofile",name);}
static int has(const char *text,const char *part){return strstr(text,part)!=NULL;}
static char file_text[65536];
static const char *read_file(const char *path){
    FILE *f=fopen(path,"rb");size_t n;
    file_text[0]=0;if(!f)return NULL;
    n=fread(file_text,1,sizeof(file_text)-1,f);fclose(f);file_text[n]=0;return file_text;
}
static int is_dir(const char *path){struct stat st;return !stat(path,&st) && S_ISDIR(st.st_mode);}
static const char *const fields[]={"map ","; cell ","; region ","; global XYZ ","; local XYZ ","; facing ",
                                   "; tilt ","; clicked: ",NULL};
static void every_field(const char *line){
    int i;
    for(i=0;fields[i];i++)if(!has(line,fields[i]))printf("missing field \"%s\" in: %s",fields[i],line);
    for(i=0;fields[i];i++)assert(has(line,fields[i]));
    assert(has(line,"; game day ") || has(line,"; game time unknown"));
    assert(has(line,"; exterior; ") || has(line,"; interior; ") || has(line,"; no scene; "));
    assert(has(line,"; base game; ") || has(line,"; Tribunal; ") || has(line,"; Bloodmoon; ") || has(line,"; game unknown; "));
}
int main(void){
    const char *t;char long_name[40];int writes;FILE *f;
    assert(!mkdir("game",0777));strcpy(com_gamedir,"game");
    vid.buffer=(pixel_t *)"x";vid.width=320;vid.height=200;vid.rowbytes=320;
    palettes();
    AW_ShotLogInit();
    /* off by default: no hook in the console, the frame's flag clear, nothing on the disk */
    assert(!aw_logtofile_open && !aw_logtofile_print && !AW_LogToFileSegment()[0] && !aw_combat_table);
    logto(NULL);assert(has(printed,"Console log: off"));
    assert(!is_dir("game/logs") && !is_dir("game/shots"));

    /* names: letters, digits, - and _, 1 to 26 */
    assert(AW_ShotNameOk("arrival-1") && AW_ShotNameOk("A_b-9") && AW_ShotNameOk("abcdefghijklmnopqrstuvwxyz"));
    assert(!AW_ShotNameOk("") && !AW_ShotNameOk("abcdefghijklmnopqrstuvwxyz1") && !AW_ShotNameOk("../x") &&
           !AW_ShotNameOk("a b") && !AW_ShotNameOk("a.pcx") && !AW_ShotNameOk("AWTEST:x"));

    /* no scene: the shot is written, its line says so with every field */
    shot(NULL);
    assert(pcx_writes==1 && is_dir("game/shots") && read_file("game/shots/shot0001.pcx"));
    assert(has(printed,"Shot: shots/shot0001.pcx; map none; no scene; "));every_field(printed);
    assert(has(printed,"; game time unknown; clicked: none\n"));
    assert(shot_in(game_palette));   /* nothing over the game: its own palette */

    /* outdoors: every place field as the debug HUD shows it, the clicked object's pinned lines on the same line */
    sv.active=true;strcpy(sv.name,"bitter");svs.maxclients=1;svs.clients=&client;client.edict=&player_edict;
    player_edict.v.origin[0]=1234;player_edict.v.origin[1]=-567;player_edict.v.origin[2]=89;
    cl.viewangles[YAW]=0;cl.viewangles[PITCH]=-12;
    have_global=1;cell_kind=1;map_game=1;clock_ready=1;pinned_text="Entity: 42 npc fargoth | Model: progs/b_n_wood_elf_m.mdl";
    shot("arrival-1");
    assert(pcx_writes==2 && read_file("game/shots/arrival-1.pcx"));
    every_field(printed);
    assert(has(printed,"Shot: shots/arrival-1.pcx; map bitter; exterior; base game; cell CELL -2,-9; region Bitter Coast "
                       "Region; global XYZ -11766 -71567 94; local XYZ 1234 -567 89; facing E 090; tilt -12; game day "
                       "16.8.427 09:05; clicked: Entity: 42 npc fargoth | Model: progs/b_n_wood_elf_m.mdl\n"));
    cl.viewangles[YAW]=90;shot("arrival-1");   /* yaw 90 = the original's north; the same name again: replaced */
    assert(pcx_writes==3 && has(printed,"Shot: shots/arrival-1.pcx (replaced); ") && has(printed,"; facing N 000; "));
    cl.viewangles[YAW]=180;shot("west");assert(has(printed,"; facing W 270; "));

    /* DBG-SCREENSHOT-READING-PALETTE-76: a reading screen open (here the notice in Arrille's Tradehouse): the shot in
     * the window palette shown, the paper's entries 225 to 253 and the inks as seen; a film over it wins, as in
     * view.c; with both gone the game's palette again */
    window_shown=1;shot("notice");
    assert(read_file("game/shots/notice.pcx") && shot_in(paper_palette));
    {int i;for(i=225;i<=253;i++)if(i!=236 && i!=240 && i!=253)
        assert(shot_palette[3*i]==232 && shot_palette[3*i+1]==200+i-225 && shot_palette[3*i+2]==160);}
    assert(shot_palette[3*236]==202 && shot_palette[3*240+1]==237 && shot_palette[3*253]==200);
    assert(memcmp(shot_palette+3*225,game_palette+3*225,3*29));   /* not the status bar's colours */
    film_shown=1;shot("film");assert(shot_in(film_palette));
    window_shown=0;film_shown=0;shot("after");assert(shot_in(game_palette));

    /* indoors: interior, the room's number and cell id, no global position; Tribunal; nothing pinned */
    have_global=0;cell_kind=2;room=412;strcpy(cell_id,"Mournhold, Royal Palace: Reception Area");map_game=2;
    pinned_text=NULL;strcpy(sv.name,"ri71c3339d8b");
    shot("indoors");
    every_field(printed);
    assert(has(printed,"; map ri71c3339d8b; interior; Tribunal; cell INT 412 Mournhold, Royal Palace: Reception Area; "
                       "region none (interior); global XYZ none (interior); local XYZ 1234 -567 89; "));
    assert(has(printed,"; clicked: none\n"));
    map_game=3;room=0;shot("indoors2");assert(has(printed,"; interior; Bloodmoon; cell Mournhold, Royal Palace"));
    map_game=0;cell_kind=0;shot("unknown");assert(has(printed,"; game unknown; cell unknown; region unknown; "));
    have_global=1;cell_kind=1;map_game=1;strcpy(sv.name,"bitter");

    /* bad names: refused with the reason, nothing written */
    writes=pcx_writes;
    shot("../x");assert(has(printed,"refused") && has(printed,"'.'") && pcx_writes==writes);
    memset(long_name,'a',27);long_name[27]=0;
    shot(long_name);assert(has(printed,"refused") && has(printed,"27 characters, at most 26") && pcx_writes==writes);

    /* automatic names never take an existing file: shot0002 is someone else's */
    f=fopen("game/shots/shot0002.pcx","wb");assert(f);fputs("MINE",f);fclose(f);
    shot(NULL);assert(has(printed,"Shot: shots/shot0003.pcx; "));
    t=read_file("game/shots/shot0002.pcx");assert(t && !strcmp(t,"MINE"));
    shot(NULL);assert(has(printed,"Shot: shots/shot0004.pcx; "));

    /* the log: logs/ made, the opening line on the disk at once; then lines wait for the half second */
    realtime=10;
    logto("run1");
    assert(aw_logtofile_open && aw_logtofile_print && !strcmp(AW_LogToFileSegment(),"run1") && is_dir("game/logs"));
    assert(has(printed,"Console log: logs/run1.log open (appended), shots into shots/run1/"));
    t=read_file("game/logs/run1.log");
    assert(t && has(t,"=== Console log run1 opened (AmiWind v") && has(t,"): map bitter; exterior; base game; ") &&
           has(t,"; game day 16.8.427 09:05; clicked: none\n"));
    assert(!has(t,"Console log: logs/run1.log open"));   /* the reply waits in the buffer */
    Con_Printf("step 1 done\n");
    realtime=10.2;AW_LogToFileFrame();
    assert(!has(read_file("game/logs/run1.log"),"step 1 done"));   /* not before its half second */
    realtime=10.6;AW_LogToFileFrame();
    t=read_file("game/logs/run1.log");
    assert(has(t,"Console log: logs/run1.log open (appended)") && has(t,"step 1 done\n"));

    /* PLAYTHROUGH-REPORT-FILES-73: the segment's tables in logs/run1/, each with its header row at the open */
    assert(is_dir("game/logs/run1") && aw_combat_table);
    assert(has(printed,", tables into logs/run1/ (frames.csv, combat.csv)"));
    t=read_file("game/logs/run1/frames.csv");
    assert(t && !strcmp(t,"second,game_time,map,cell,local_x,local_y,local_z,facing,tilt,frames,fps,mean_frame_ms,"
                          "worst_frame_ms,heap_used_bytes,free_fast_bytes\n"));
    t=read_file("game/logs/run1/combat.csv");
    assert(t && has(t,"second,game_time,map,local_x,local_y,local_z,attacker,target,attack,outcome,") && !has(t,"You"));
    /* a second of frames: 10.2 10.6 10.75 10.875 11.0 since the open at 10: 5 frames, the worst 0.4 s, the mean 0.2 s;
     * its row waits for the next append (11.1) */
    realtime=10.75;AW_LogToFileFrame();realtime=10.875;AW_LogToFileFrame();
    realtime=11.0;AW_LogToFileFrame();
    assert(!has(read_file("game/logs/run1/frames.csv"),"\n1.00,"));
    aw_combat_table("You,Fargoth,chop,hit,0,1,7.5,health,70,12,30,60,23,40,down");
    realtime=11.125;AW_LogToFileFrame();
    t=read_file("game/logs/run1/frames.csv");
    if(!has(t,"\n1.00,16.8.427 09:05,bitter,CELL -2 -9,1234,-567,89,270,-12,5,5.0,200.0,400.0,1024,\n"))printf("%s",t);
    assert(has(t,"\n1.00,16.8.427 09:05,bitter,CELL -2 -9,1234,-567,89,270,-12,5,5.0,200.0,400.0,1024,\n"));
    t=read_file("game/logs/run1/combat.csv");
    assert(has(t,"\n1.00,16.8.427 09:05,bitter,1234,-567,89,You,Fargoth,chop,hit,0,1,7.5,health,70,12,30,60,23,40,down\n"));
    logto(NULL);assert(has(printed,"tables logs/run1/frames.csv 1 rows, combat.csv 1 rows; "));

    /* a shot in the segment: its own folder, made when missing; numbering starts again there */
    shot(NULL);
    assert(is_dir("game/shots/run1") && read_file("game/shots/run1/shot0001.pcx"));
    assert(has(printed,"Shot: shots/run1/shot0001.pcx; map bitter; exterior; "));
    shot("at-the-door");assert(read_file("game/shots/run1/at-the-door.pcx"));

    /* the next segment: run1 gets its waiting lines and its closing line at once, run2 its opening line */
    Con_Printf("step 2 done\n");
    logto("run2");
    t=read_file("game/logs/run1.log");
    assert(has(t,"Shot: shots/run1/shot0001.pcx; ") && has(t,"Shot: shots/run1/at-the-door.pcx; ") &&
           has(t,"step 2 done\n") && has(t,"Console log: logs/run1.log closed, logs/run2.log next.\n"));
    assert(has(t,"=== Console log run1 closed (the next segment opened; ") && has(t," lines): map bitter; exterior; "));
    assert(!has(t,"step 3"));
    t=read_file("game/logs/run2.log");
    assert(t && has(t,"=== Console log run2 opened (AmiWind v") && has(t,"; after run1): map bitter; "));
    assert(aw_logtofile_open && !strcmp(AW_LogToFileSegment(),"run2"));
    /* run1's tables closed with the segment (its last part second's row written), run2's opened with their headers */
    t=read_file("game/logs/run1/frames.csv");assert(has(t,"\n1.00,") && has(t,",1024,\n"));
    assert(read_file("game/logs/run2/frames.csv") && read_file("game/logs/run2/combat.csv") && aw_combat_table);
    logto("run2");assert(has(printed,"logs/run2.log is already open"));
    shot(NULL);assert(has(printed,"Shot: shots/run2/shot0001.pcx; "));
    logto(NULL);assert(has(printed,"Console log: logs/run2.log, ") && has(printed,"shots into shots/run2/"));
    logto("bad.name");assert(has(printed,"refused") && !strcmp(AW_LogToFileSegment(),"run2"));
    Con_Printf("step 3 done\n");

    /* off (any case): closed with its line, the hook gone; later prints stay out of the file */
    export_to_disk("run2",NULL,NULL);assert(has(printed,"close the log first"));
    logto("OFF");
    assert(!aw_logtofile_open && !aw_logtofile_print && !AW_LogToFileSegment()[0] && !aw_combat_table);
    t=read_file("game/logs/run2.log");
    assert(has(t,"step 3 done\n") && has(t,"=== Console log run2 closed (dbg logtofile off; "));
    Con_Printf("after the log\n");
    assert(!has(read_file("game/logs/run2.log"),"after the log"));
    logto("off");assert(has(printed,"already off"));
    /* The native fixture uses ordinary files named DF0:... in its temporary folder. */
    export_to_disk("../run2",NULL,NULL);assert(has(printed,"Usage:"));
    export_to_disk("run2","log","bad:dest");assert(has(printed,"Usage:"));
    export_to_disk("run2",NULL,NULL);assert(has(printed,"verified") && has(read_file("DF0:run2.log"),"step 3 done"));
    export_to_disk("run2",NULL,NULL);assert(has(printed,"exists") && has(read_file("DF0:run2.log"),"step 3 done"));
    export_to_disk("run2","frames",NULL);assert(has(printed,"verified") && read_file("DF0:run2-f.csv"));
    export_to_disk("run2","combat","battle");assert(has(printed,"verified") && read_file("DF0:battle-c.csv"));
    assert(read_file("game/logs/run2.log") && !read_file("DF0:aw-export.tmp"));
#ifdef AW_EXPORT_SWAP
    /* A verified copy on the first disk gives no authority to publish
     * or clean up an unrelated scratch file on the second disk. */
    swap_pending=1;
    export_to_disk("run2","log","swap");
    assert(!swap_pending);
    assert(!has(printed,"Export: verified") && has(printed,"Export failed"));
#if AW_EXPORT_SWAP == 3
    {static char first[65536];strcpy(first,read_file("original.tmp"));
     t=read_file("DF0:aw-export.tmp");assert(t && !strcmp(t,first));}
#else
    t=read_file("DF0:aw-export.tmp");assert(t && !strcmp(t,"unrelated recovery"));
#endif
#if AW_EXPORT_SWAP == 2
    t=read_file("DF0:swap.log");assert(t && !strcmp(t,"unrelated log"));
#else
    assert(access("DF0:swap.log",F_OK)!=0);
#endif
    t=read_file("original.tmp");assert(t && has(t,"step 3 done\n"));
    t=read_file("game/logs/run2.log");assert(t && has(t,"step 3 done\n"));
    assert(printed[0] && printed[strlen(printed)-1]=='\n');
    /* EDITOR-DISK-SWAP-WRONG-DISK-77: the player is told which disk to put back, and the whole second disk is as the
     * change left it (every DF0: file the same, none added or removed) */
    {
        static char now[4096],log_bytes[65536];
        disk_text(now,sizeof(now));assert(!strcmp(now,second_disk));
        assert(has(printed,"moved or removed") && has(printed,"back the disk named DF0"));
        /* another export with the second disk in: its aw-export.tmp is not the one left, so it stays */
        printed[0]=0;
        export_to_disk("run2","log","swap2");
        disk_text(now,sizeof(now));assert(!strcmp(now,second_disk));
        assert(access("DF0:swap2.log",F_OK)!=0);
        assert(has(printed,"cannot create") || has(printed,"not the copy an earlier export left"));
        /* the first disk back (the second one's files put aside): the next export removes the scratch file the first
         * disk was left with, then works */
        assert(!rename("DF0:aw-export.tmp","second-export.tmp"));
#if AW_EXPORT_SWAP == 2
        assert(!rename("DF0:swap.log","second-swap.log"));
#endif
        assert(!rename("original.tmp","DF0:aw-export.tmp"));
        strcpy(log_bytes,read_file("game/logs/run2.log"));
#if defined(AW_EXPORT_RETRY) && AW_EXPORT_RETRY == 1
        {   /* the left file rewritten in place before the retry: the same file, other bytes, so it is not removed */
            struct stat was,is_now;static char before[4096];
            assert(!stat("DF0:aw-export.tmp",&was));other_file("DF0:aw-export.tmp","rewritten in place");
            assert(!stat("DF0:aw-export.tmp",&is_now) && is_now.st_ino==was.st_ino);
            disk_text(before,sizeof(before));
            printed[0]=0;
            export_to_disk("run2","log","swap");
            t=read_file("DF0:aw-export.tmp");assert(t && !strcmp(t,"rewritten in place"));
            assert(access("DF0:swap.log",F_OK)!=0);
            disk_text(now,sizeof(now));assert(!strcmp(now,before));
            assert(!has(printed,"Export: verified") && has(printed,"not the copy an earlier export left"));
        }
#else
        export_to_disk("run2","log","swap");
        assert(has(printed,"Export: verified") && access("DF0:aw-export.tmp",F_OK)!=0);
        t=read_file("DF0:swap.log");assert(t && !strcmp(t,log_bytes));
#endif
        /* the second disk's files, put aside, are as they were */
        t=read_file("second-export.tmp");assert(t && (AW_EXPORT_SWAP==3?!strcmp(t,log_bytes):!strcmp(t,"unrelated recovery")));
#if AW_EXPORT_SWAP == 2
        t=read_file("second-swap.log");assert(t && !strcmp(t,"unrelated log"));
#endif
    }
#endif
    /* without a segment the shots go to shots/ again, still never over a file there */
    shot(NULL);assert(has(printed,"Shot: shots/shot0005.pcx; "));

    /* the buffer full: written without waiting for the frame */
    logto("big");
    {int i;for(i=0;i<300;i++)Con_Printf("a line of about forty characters %03d\n",i);}
    t=read_file("game/logs/big.log");assert(has(t,"characters 150\n"));
    /* quit: the closing line with the place, everything written */
    AW_LogToFileQuit();
    t=read_file("game/logs/big.log");
    assert(has(t,"characters 299\n") && has(t,"=== Console log big closed (quit; ") && !aw_logtofile_open);

    /* a fatal error: the lines and the error, then closed (Sys_Error's Host_Shutdown finds nothing open) */
    logto("crash");Con_Printf("before the error\n");
    AW_LogToFileFatal("Hunk_Alloc: failed on 1024 bytes");
    t=read_file("game/logs/crash.log");
    assert(has(t,"before the error\n") && has(t,"=== Console log crash ended by a fatal error: Hunk_Alloc: failed"));
    assert(!aw_logtofile_open && !aw_logtofile_print);
    AW_LogToFileQuit();assert(!has(read_file("game/logs/crash.log"),"closed (quit"));

    /* run1 again: its tables appended, the header not written a second time */
    realtime=20;logto("run1");
    realtime=21.5;AW_LogToFileFrame();
    logto("off");
    t=read_file("game/logs/run1/frames.csv");
    {const char *h=strstr(t,"second,game_time");assert(h && !strstr(h+1,"second,game_time"));}
    assert(has(t,"\n1.50,"));
    /* tables that cannot be written (logs/tbad is a file): the log goes on without them, no combat hook */
    f=fopen("game/logs/tbad","wb");assert(f);fclose(f);
    logto("tbad");
    assert(aw_logtofile_open && !aw_combat_table && has(printed,"cannot be written: the log goes on without them"));
    logto(NULL);assert(has(printed,"no tables; "));
    logto("off");

    /* a log that cannot be written: refused, nothing left on */
    assert(!mkdir("game2",0777));f=fopen("game2/logs","wb");assert(f);fclose(f);   /* logs is a file there */
    strcpy(com_gamedir,"game2");
    logto("nowhere");
    assert(has(printed,"refused") && !aw_logtofile_open && !aw_logtofile_print);
    strcpy(com_gamedir,"game");
    puts("dbg screenshot and dbg logtofile: place line, names, folders, buffered segments, off, quit, fatal error");
    return 0;
}
