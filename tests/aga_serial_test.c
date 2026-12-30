/* SPDX-License-Identifier: GPL-2.0-or-later
 * Real parser, fake game. Count submissions so repeats are observable.
 * AW_SERIAL_FIXTURE_PREVIOUS, _RECEIPT and _INTERVALS replace the batch line
 * before the run, the batch line after the first poll and the intervals line
 * after the run request; _FREE replaces the two free_bytes readings after the
 * run request; AW_SERIAL_FIXTURE_TELL prints the submissions on exit.
 * AW_SERIAL_FIXTURE_DELAY (milliseconds) holds every reply that long: a slow
 * or loaded guest. The mode "logstall" completes the batch and then never
 * answers the log request after the run (the runner's final collection).
 */
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <stdio.h>
#include <string.h>
#include "aw_exec.h"
#include <stdlib.h>
#include "aw_serial_meter.h"
static int submits,frames;
static const char *mode,*previous,*receipt,*intervals,*free_text;
static aw_serial_meter_t meter;
static void link_started(const char *id){serial_meter_start(&meter,id,1.0);}
static aw_exec_batch_t staged;
static int link_busy(void){return mode && !strcmp(mode,"exec-busy");}
static int AW_RecorderActive(void){return mode && !strcmp(mode,"macro-busy");}
static int COM_CheckParm(char *parm)
{
    const char *allow=getenv("AW_SERIAL_FIXTURE_EXPORT");
    return allow && !strcmp(allow,parm);
}
static void link_owned(int script){(void)script;}
static void link_state(char *out,int n)
{
    char batch[96]="",stats[400],memory[96];
    if(!mode){snprintf(out,n,"submits %d\n",submits);return;}
    if(!strcmp(mode,"legacy")){
        snprintf(out,n,"ticks 0\nscreen game\nscene fixture\nbatch \nend\n");
        return;
    }
    if(submits){
        int first=(frames++==0);
        int active=first || !strcmp(mode,"stall");
        const char *status=active?"running":!strcmp(mode,"fail")?"failed":"completed";
        const char *id=!strcmp(mode,"wrong")?"other":meter.id;
        serial_meter_sample(&meter,1.0+frames*0.025,active);
        snprintf(batch,sizeof(batch),"%s %s %d %d",id,status,
            active || !strcmp(mode,"short")?0:staged.count,staged.count);
        if(receipt && !first)snprintf(batch,sizeof(batch),"%s",receipt);
    }else if(!strcmp(mode,"busy"))strcpy(batch,"other running 0 1");
    else if(previous)snprintf(batch,sizeof(batch),"%s",previous);
    serial_meter_text(&meter,stats,sizeof(stats));
    if(!strcmp(mode,"missing"))stats[0]=0;
    if(intervals && submits)snprintf(stats,sizeof(stats),"%s\n",intervals);
    snprintf(memory,sizeof(memory),"%d 200000",900000-frames*10);
    if(free_text && submits)snprintf(memory,sizeof(memory),"%s",free_text);
    snprintf(out,n,"ticks %d\nscreen game\nscene fixture\nbatch %s\nfree_bytes %s\n%send\n",
        frames,batch,memory,stats);
}
static char com_gamedir[]=".";
static int aw_trail_on,aw_logtofile_open;
#define AW_TryCalloc calloc
static int AW_ScriptFromSerial(char *s,long n,unsigned long token,char *why,int size)
{
    int ok=n>0 && token && !strncmp(s,"# script",8);
    free(s);
    if(!ok)snprintf(why,size,"preflight refused");
    if(ok)submits++;
    return ok;
}
#include "aw_serial_wire.h"

aw_exec_batch_t *AW_ExecStage(const char *id,const char *source)
{
    AW_ExecBatchInit(&staged,id,source);
    return &staged;
}
int AW_ExecSubmit(aw_exec_batch_t *b)
{
    if(!strcmp(b->id,"refused"))return 0;
    submits++;
    return 1;
}
/* Model a stalled SendIO and a subsequent short write. */
#include <assert.h>
#define CMD_WRITE 3
#define CMD_READ 2
#define SDCMD_QUERY 9
#define Con_Printf(x) ((void)0)
struct IORequest {unsigned long io_Actual;};
struct device {struct IORequest IOSer;};
typedef struct {
    aw_link_t wire;
    struct device *io;
    int pending,at,n;
    char bytes[256];
} aw_serial_t;
static struct {int value;} aw_remote;
static aw_serial_t *serial_link;
static int serial_poll_active=1;
static int ready,sent,waited,feed;
static int CheckIO(struct IORequest *req){(void)req;return ready;}
static int WaitIO(struct IORequest *req){(void)req;assert(ready);waited++;return 0;}
static void serial_close(void){serial_link=NULL;}
static void serial_stop(const char *why){(void)why;serial_close();}
static void serial_start(aw_serial_t *s,int cmd,char *data,unsigned long len)
{
    (void)data;(void)len;
    assert(!s->pending);
    s->pending=cmd;sent++;
    if(feed){
        if(cmd==CMD_READ)memset(data,'x',len);
        s->io->IOSer.io_Actual=cmd==SDCMD_QUERY?(unsigned long)feed:len;
    }
}
#include "aw_serial_poll.h"

static void stalled(void)
{
    aw_serial_t s={0};
    struct device dev={{0}};
    int i;
    serial_link=&s;s.io=&dev;
    s.wire.next=1;
    link_reply(&s.wire,1,'A',"ready",5);
    serial_poll();
    assert(s.pending==CMD_WRITE);
    for(i=0;i<10000;i++)serial_poll();
    assert(!waited && sent==1 && s.wire.send==30);
    ready=1;dev.IOSer.io_Actual=30;serial_poll();
    assert(waited==1 && sent==2 && s.pending==SDCMD_QUERY && !s.wire.send);
    dev.IOSer.io_Actual=1024;serial_poll();
    assert(s.pending==CMD_READ);
    dev.IOSer.io_Actual=1;s.bytes[0]='@';serial_poll();
    assert(s.wire.receiving && s.pending==SDCMD_QUERY);
    link_reply(&s.wire,1,'A',"ready",5);
    dev.IOSer.io_Actual=0;serial_poll();
    assert(s.pending==CMD_WRITE);
    dev.IOSer.io_Actual=29;serial_poll();
    assert(!serial_link);
}

/* An immediately completing device, then one that stops consuming writes. */
static void budgets(void)
{
    aw_serial_t s={0};
    struct device dev={{0}};
    int i;
    const int limit[]={1,1,3,6,12};
    s.io=&dev;serial_link=&s;ready=1;
    for(i=0;i<=4;i++){
        serial_poll_active=i;
        feed=1;sent=waited=0;
        s.pending=SDCMD_QUERY;dev.IOSer.io_Actual=1;
        serial_poll();
        assert(waited==limit[i] && sent==limit[i]);
    }
    /* 512 bytes in two reads. Do not consume a third block. */
    feed=256;sent=waited=0;
    s.pending=SDCMD_QUERY;dev.IOSer.io_Actual=256;
    serial_poll();
    assert(waited==4 && s.pending==SDCMD_QUERY && s.at==256);
    /* Stop mid-buffer and resume before asking for more. */
    feed=200;sent=waited=0;dev.IOSer.io_Actual=200;
    serial_poll();
    assert(waited==6 && !s.pending && s.at==112 && s.n==200);
    feed=0;dev.IOSer.io_Actual=0;
    serial_poll();
    assert(s.at==200 && s.pending==SDCMD_QUERY);
    sent=waited=0;serial_poll();
    assert(waited==2 && sent==2 && s.pending==SDCMD_QUERY);
    link_reply(&s.wire,1,'A',"ready",5);
    s.pending=0;ready=0;serial_poll();
    assert(s.pending==CMD_WRITE);
    ready=0;sent=waited=0;
    for(i=0;i<10000;i++)serial_poll();
    assert(!waited && !sent && s.wire.send==30);
    ready=1;dev.IOSer.io_Actual=29;serial_poll();
    assert(!serial_link);
}

int main(void)
{
    aw_link_t w={0};
    int c,i;
    const char *delay_text=getenv("AW_SERIAL_FIXTURE_DELAY");
    long delay=delay_text?atol(delay_text):0;
    struct timespec hold={delay/1000,(delay%1000)*1000000L};
    mode=getenv("AW_SERIAL_FIXTURE");
    previous=getenv("AW_SERIAL_FIXTURE_PREVIOUS");
    receipt=getenv("AW_SERIAL_FIXTURE_RECEIPT");
    intervals=getenv("AW_SERIAL_FIXTURE_INTERVALS");
    free_text=getenv("AW_SERIAL_FIXTURE_FREE");
    stalled();budgets();
    w.next=1;
    for(i=0;i<512;i++)link_log(&w,"x");
    link_log(&w,"end");
    if(mode && !strcmp(mode,"readonly"))w.readonly=1;
    if(mode && !strcmp(mode,"overflow"))for(i=0;i<5000;i++)link_log(&w,"line\n");
    if(mode && !strcmp(mode,"lines"))link_log(&w,"\na\nb\n");
    while((c=getchar())!=EOF){
        link_byte(&w,(char)c);
        if(w.send){
            if(mode && w.in[8]=='R'){
                if(!strcmp(mode,"drop"))return 0;
                if(!strcmp(mode,"logwrap"))for(i=0;i<100;i++)link_log(&w,"0123456789");
                link_log(&w,"test log\n");
            }
            if(mode && !strcmp(mode,"badcopy") && w.in[8]=='G')
                link_reply(&w,w.next-1,'A',"different",9);
            if(mode && !strcmp(mode,"logstall") && w.in[8]=='L' && submits){w.send=0;continue;}   /* no answer */
            if(delay>0)nanosleep(&hold,NULL);
            if(fwrite(w.out,1,w.send,stdout)!=(size_t)w.send || fflush(stdout))return 1;
            w.send=0;
        }
    }
    link_file_close(&w);link_discard(&w);
    if(getenv("AW_SERIAL_FIXTURE_TELL"))fprintf(stderr,"submits %d\n",submits);
    return 0;
}
