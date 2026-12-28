/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-SCREEN-REPORT-73: the screen report's engine side (aw_screen.h; docs/DEBUG_SCREEN_REPORT.md, schema "aw-screen 1"):
 * dbg screen (the console command aw_screen), the capture of one drawn frame through the layout recorder's tap
 * (aw_layout.h: every box, button and text the frame's UI routines draw, the text whole), the windows' own parts
 * (aw_dialwin.c, aw_worldui.c, aw_msgbox.c give theirs through a sink), the push, and the console lines.
 * DEBUG COSTS NOTHING BY DEFAULT (DEBUG-ZERO-COST-DEFAULT-73): nothing here runs in a frame until a report is asked or
 * push is on. The frame loop tests one pointer (host.c, aw_screen_after_frame), NULL until then; the recorder's calls
 * test AW_LayoutRecording, NULL until then. A capture's memory is taken for its frame and given back after it.
 * No game state: nothing here is saved or reset with a new game (push stays as the console left it).
 */
#include "quakedef.h"
#include "aw_tryalloc.h"
#include "aw_layout.h"
#include "aw_screen.h"
#include "aw_scripteditor.h"

extern int con_notify_quiet;      /* console.c: printed lines never show as notice lines over the picture */
extern int con_asked_reply;       /* console.c: > 0 while a reply a script asked for prints (DEBUG-TEXT-STREAM-SWITCH-73) */
int AW_DialWindowActive(void);int AW_LevelupBoxActive(void);int AW_MsgBoxActive(void);int AW_ListBoxActive(void);
int AW_QuickCharActive(void);int AW_CharacterActive(void);int AW_SaveMenuActive(void);
void AW_WorldUIPointer(int *x,int *y);

#define WAIT_FRAMES 50            /* frames a capture waits for a frame that is drawn (a load, a skipped update) */
#define CHUNK 3600                /* the lines go to the console in prints under one message's size (MAXPRINTMSG) */
#define NOTICE 4200               /* the notice's speaker and text, for which drawn lines are the notice's */

/* one capture: the report, what the frame drew, and the print buffers (one block, taken for one frame) */
typedef struct {
    aw_screen_t s;
    int drawn,lost;                                   /* records taken; records past the table (counted in cut) */
    aw_screen_drawn_t draw[AW_LAYOUT_RECORDS];
    char line[AW_SCREEN_LINE],chunk[CHUNK+AW_SCREEN_LINE],notice[NOTICE];
    aw_layout_record_t gate;   /* AW_LayoutRecording while the frame is taken: never written (the tap takes every record) */
} capture_t;

void (*aw_screen_after_frame)(void);
void (*aw_screen_logged)(const char *summary);   /* the run log's hook (aw_screen.h): NULL until a batch sets it */
static capture_t *cap;           /* a capture set for the next frame drawn, NULL none */
static int want_ask,want_force,waited,push;
static unsigned long reports,last_gen,last_mark;
static long last_cost,last_made,last_printed;   /* the last report: cost_us; its putting together and its printing */
static double idle_s;             /* push on: the time of the frames' mark comparisons without a report, since push on */
static unsigned long idle_frames;
static int last_windows,last_texts,last_targets,last_lines;
static aw_screen_seen_t seen;     /* what the last report held, for the generations */

/* the recorder's tap: every record of the frame, its text whole */
static int tap(int kind,int x,int y,int w,int h,const char *label){
    aw_screen_drawn_t *d;int n=0;
    if(!cap)return 0;
    if(cap->drawn>=AW_LAYOUT_RECORDS){cap->lost++;return 1;}
    d=&cap->draw[cap->drawn++];
    d->kind=kind;d->x=x;d->y=y;d->w=w;d->h=h;
    if(label)for(;label[n] && n<AW_SCREEN_TEXT-1;n++)d->text[n]=label[n];
    d->text[n]=0;
    return 1;
}
static void after_frame(void);
/* a capture of the next frame drawn; ASK: asked (printed whatever its generation) */
static int capture(int ask){
    if(!cap){
        if(!(cap=(capture_t *)AW_TryMalloc(sizeof(capture_t)))){
            con_asked_reply++;Con_Printf("Screen: no memory for a report (%lu bytes)\n",(unsigned long)sizeof(capture_t));con_asked_reply--;
            return 0;
        }
        cap->drawn=cap->lost=0;waited=0;
    }
    if(ask)want_ask=1;
    AW_LayoutRecording=&cap->gate;AW_LayoutTap=tap;
    aw_screen_after_frame=after_frame;
    return 1;
}
static void capture_end(void){
    AW_LayoutTap=NULL;AW_LayoutRecording=NULL;
    if(cap){free(cap);cap=NULL;}
    want_ask=want_force=0;waited=0;
}

/* the windows, top first, each with its own part where it gives one */
static void windows(capture_t *c){
    aw_screen_t *s=&c->s;aw_screen_sink_t k;int full[4],r[4],px,py,base;const char *name,*text,*who;
    AW_ScreenSink(&k,s);
    full[0]=full[1]=0;full[2]=(int)vid.width;full[3]=(int)vid.height;
    if(key_dest==key_console || scr_con_current>0){
        r[0]=r[1]=0;r[2]=(int)vid.width;r[3]=(int)scr_con_current;
        AW_ScreenWindow(s,"console",NULL,key_dest==key_console,r[3]>0?r:NULL);
    }
    AW_MsgBoxScreen(&k);                 /* over play or a window: the top layer (DIALOGUE-MSGBOX-BEHIND-60) */
    AW_DeathBoxScreen(&k);               /* the death box over play, under a message box (DBG-SCREEN-NO-DEATH-BOX-74) */
    base=s->windows;
    AW_WorldUIPointer(&px,&py);          /* the world windows' pointer: the one their clicks are given */
    if(AW_WorldUIActive()){
        /* the level-up box and the list box are a world window's panel (AW_WorldUIOpenPanel): named for what they are,
         * each with its own targets (DBG-SCREEN-REPORT-73) */
        if(AW_ScriptEditorMark())AW_ScriptEditorScreen(&k,px,py);
        else if(AW_LevelupBoxActive())AW_LevelupScreen(&k,px,py);
        else if(AW_ListBoxActive())AW_ListBoxScreen(&k,px,py);
        else if(AW_DialWindowActive())AW_DialScreen(&k);
        else if(AW_InventoryActive())AW_InventoryScreen(&k);
        else AW_ScreenWindow(s,AW_WorldUIName(),NULL,1,full);
        if(!s->pointer)AW_ScreenPointer(s,s->windows?s->window[s->windows-1].name:"game",px,py,0);
    }
    AW_LevelupScreen(&k,px,py);          /* (each gives itself once: a second call finds its window there) */
    name=AW_WaitWindowName();if(name && *name)AW_ScreenWindow(s,name,NULL,1,NULL);
    if(AW_SaveMenuActive())AW_ScreenWindow(s,"save",NULL,1,NULL);
    if(AW_CharacterActive() || AW_QuickCharActive())AW_ScreenWindow(s,"character",NULL,1,NULL);
    AW_ReaderScreen(&k);
    AW_ListBoxScreen(&k,px,py);
    if(AW_GalleryModal())AW_ScreenWindow(s,"gallery",NULL,1,NULL);
    /* the container window over the game (the keys stay on the game, aw_remote.c's screen line; the strip takes them) */
    if(key_dest==key_game && aw_cstrip_open_now && aw_cstrip_open_now())AW_CStripScreen(&k);
    if(key_dest==key_menu && s->windows==base)AW_ScreenWindow(s,"menu",NULL,1,NULL);   /* the game's menus: no other window */
    c->notice[0]=0;
    if((text=AW_UINoticeText(&who))!=NULL){
        int n=0;
        for(;who && *who && n<NOTICE-2;who++)c->notice[n++]=*who;
        if(n)c->notice[n++]=' ';
        for(;*text && n<NOTICE-1;text++)c->notice[n++]=*text;
        c->notice[n]=0;
        AW_ScreenWindow(s,"notices",NULL,0,NULL);
    }
    AW_ScreenWindow(s,"game",NULL,0,NULL);
}
/* the console lines of the report, in prints of whole lines; the end line carries what the report cost up to it */
static void print_report(capture_t *c,double start){
    aw_screen_t *s=&c->s;int i,n=AW_ScreenLines(s),len,used=0,quiet=con_notify_quiet;
    con_notify_quiet=1;con_asked_reply++;
    for(i=0;i<n;i++){
        if(i==n-1){
            if(used){c->chunk[used]=0;Con_Printf("%s",c->chunk);used=0;}
            s->cost_us=(long)((Sys_FloatTime()-start)*1000000.0);
        }
        len=AW_ScreenLine(s,i,c->line,sizeof(c->line));
        if(used+len>CHUNK){c->chunk[used]=0;Con_Printf("%s",c->chunk);used=0;}
        memcpy(c->chunk+used,c->line,(size_t)len);used+=len;
    }
    if(used){c->chunk[used]=0;Con_Printf("%s",c->chunk);}
    con_asked_reply--;con_notify_quiet=quiet;
    last_cost=s->cost_us;last_lines=n;
}
static void report_now(double start){
    capture_t *c=cap;aw_screen_t *s=&c->s;int moved,lost=c->lost;
    AW_ScreenReset(s);
    windows(c);
    AW_ScreenAttribute(s,c->draw,c->drawn,c->notice[0]?c->notice:NULL,AW_SceneTargetName());
    AW_ScreenOrder(s);
    s->cut+=lost;
    moved=AW_ScreenGenerations(s,&seen);
    s->ask=want_ask;s->frame=(unsigned long)host_framecount;s->ms=(long)(realtime*1000.0);
    s->width=(int)vid.width;s->height=(int)vid.height;
    last_gen=s->gen;last_windows=s->windows;last_texts=s->texts;last_targets=s->targets;
    if(want_ask || want_force || moved){
        double made=Sys_FloatTime();
        s->seq=++reports;print_report(c,start);
        /* status's split of the report's time: putting it together (the windows, the texts' attribution, the order,
         * the generations) and printing its lines (the console and its log) */
        last_made=(long)((made-start)*1000000.0);last_printed=(long)((Sys_FloatTime()-made)*1000000.0);
        /* the run log: the same report as one line, to the running batch's log (aw_screen.h AW_ScreenSummary) */
        if(aw_screen_logged){AW_ScreenSummary(s,c->line,sizeof(c->line));aw_screen_logged(c->line);}
    }
}

/* what moves when a window opens, closes or changes what it shows: read once a frame while push is on (no text is
 * read or formatted); a change sets a capture of the next frame */
static unsigned long screen_mark(void){
    unsigned long m=2166136261UL;const char *w=AW_WaitWindowName();
#define MIX(v) (m=(m^(unsigned long)(v))*16777619UL)
    MIX(key_dest);MIX(scr_con_current>0);MIX(AW_WorldUIActive());MIX(AW_WorldUIActive()?AW_WorldUIName()[0]:0);
    MIX(AW_MsgBoxScreenMark());MIX(AW_DialScreenMark());MIX(AW_InventoryScreenMark());MIX(AW_UINoticeMark());
    MIX(AW_LevelupScreenMark());MIX(w && *w?w[0]:0);MIX(AW_SaveMenuActive());MIX(AW_CharacterActive());
    MIX(AW_QuickCharActive());MIX(AW_ReaderScreenMark());MIX(AW_ListBoxScreenMark());MIX(AW_ScriptEditorMark());MIX(AW_GalleryModal());
    MIX(aw_cstrip_open_now && aw_cstrip_open_now()?AW_CStripScreenMark():0);MIX(AW_DeathBoxScreenMark());
#undef MIX
    return m;
}
/* host.c, after the frame's screen: a capture set before the frame is reported (a frame not drawn waits, up to
 * WAIT_FRAMES); with push on, the mark is compared */
static void after_frame(void){
    double start=Sys_FloatTime();
    if(cap){
        if((scr_skipupdate || block_drawing || scr_disabled_for_loading) && ++waited<WAIT_FRAMES){
            cap->drawn=cap->lost=0;return;}
        AW_LayoutTap=NULL;AW_LayoutRecording=NULL;   /* the prints may draw a frame of their own: never recorded */
        report_now(start);
        capture_end();
        last_mark=push?screen_mark():0;
    }else if(push){
        unsigned long m=screen_mark();
        if(m!=last_mark){last_mark=m;capture(0);}
        idle_s+=Sys_FloatTime()-start;idle_frames++;   /* what push costs a frame without a report (status) */
    }
    if(!push && !cap)aw_screen_after_frame=NULL;
}

static void status(void){
    con_asked_reply++;
    Con_Printf("Screen: push %s, %lu reports printed, last screen generation %lu, last report %d windows %d texts "
               "%d targets in %d lines, made in %ld us; a report takes %lu bytes for its frame\n",push?"on":"off",
               reports,last_gen,last_windows,last_texts,last_targets,last_lines,last_cost,(unsigned long)sizeof(capture_t));
    if(reports)
        Con_Printf("Screen: the last report put together in %ld us, its lines printed in %ld us\n",last_made,last_printed);
    if(idle_frames)
        Con_Printf("Screen: push's mark over %lu frames without a report: %ld us in all, %ld.%ld us a frame\n",idle_frames,
                   (long)(idle_s*1000000.0),(long)(idle_s*1000000.0/idle_frames),(long)(idle_s*10000000.0/idle_frames)%10);
    con_asked_reply--;
}
static void screen_command(void){
    char *w=Cmd_Argc()>1?Cmd_Argv(1):"";
    if(!*w){capture(1);return;}
    if(!Q_strcasecmp(w,"status")){status();return;}
    if(!Q_strcasecmp(w,"push") && Cmd_Argc()>2){
        char *v=Cmd_Argv(2);
        if(!Q_strcasecmp(v,"on") || !strcmp(v,"1")){
            push=1;idle_s=0;idle_frames=0;
            if(capture(0))want_force=1;   /* the screen as it is now, then each change */
        }else if(!Q_strcasecmp(v,"off") || !strcmp(v,"0")){
            push=0;last_mark=0;
            if(!cap)aw_screen_after_frame=NULL;
        }else{con_asked_reply++;Con_Printf("usage: aw_screen [push on|off | status]\n");con_asked_reply--;return;}
        status();
        return;
    }
    con_asked_reply++;Con_Printf("usage: aw_screen [push on|off | status]\n");con_asked_reply--;
}
void AW_ScreenInit(void){
    Cmd_AddCommand("aw_screen",screen_command);
}
