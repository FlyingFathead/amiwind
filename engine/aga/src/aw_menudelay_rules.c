/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_menudelay_rules.c: the queue of scripted input at a set pace (aw_menudelay.h, DBG-MENUSPEED-75). No engine
 * dependencies: host-tested by tests/aga_menudelay_test.c. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_menudelay.h"

int AW_MdParse(const char *word,int *ms,char *why,int size)
{
    const char *p;long v;
    if(!word || !word[0])return 0;
    if(!strcmp(word,"off") || !strcmp(word,"OFF") || !strcmp(word,"Off")){*ms=0;return 1;}
    for(p=word;*p;p++)
        if(*p<'0' || *p>'9'){snprintf(why,size,"\"%s\" is no number of milliseconds",word);return -1;}
    if(p-word>6){snprintf(why,size,"%s ms is over the %d ms limit",word,AW_MD_MAX_MS);return -1;}
    v=atol(word);
    if(v>AW_MD_MAX_MS){snprintf(why,size,"%ld ms is over the %d ms limit",v,AW_MD_MAX_MS);return -1;}
    *ms=(int)v;
    return 1;
}

void AW_MdSetDelay(aw_md_t *m,int ms)
{
    if(ms<0)ms=0;
    if(ms>AW_MD_MAX_MS)ms=AW_MD_MAX_MS;
    m->ms=ms;
}

int AW_MdImmediate(const aw_md_t *m){return m->ms<=0 && !m->count;}

int AW_MdQueue(aw_md_t *m,const aw_md_event_t *e,double now)
{
    if(m->count>=AW_MD_QUEUE)return 0;
    if(!m->count){m->last=now;m->started=0;}   /* the held time counts from here: nothing was waiting before */
    m->q[(m->head+m->count)%AW_MD_QUEUE]=*e;
    m->count++;m->queued++;
    return 1;
}

static void pop(aw_md_t *m)
{
    m->head=(m->head+1)%AW_MD_QUEUE;m->count--;m->started=0;m->given++;
}

static int round_part(int whole,double f)
{
    double v=whole*f;
    return (int)(v<0?v-.5:v+.5);
}

int AW_MdFrame(aw_md_t *m,double now,aw_md_act_t *out,int capacity)
{
    int n=0;double wait=m->ms/1000.0;
    /* the frame's time with scripted input waiting; while a hold over frames is on, its clock counts that time already
     * (AW_MdHold: once) */
    if(m->count && now>m->last && !m->holders)m->held+=now-m->last;
    m->last=now;
    while(m->count && n<capacity){
        const aw_md_event_t *e=&m->q[m->head];aw_md_act_t *a=&out[n];
        if(!m->started){m->started=1;m->since=now;m->moved_x=m->moved_y=0;}
        memset(a,0,sizeof(*a));
        a->kind=e->kind;a->shift=e->shift;a->down=e->down;a->key=e->key;a->tag=e->tag;
        if(e->kind==AW_MD_MOVE){
            double f=wait>0?(now-m->since)/wait:1;int tx,ty;
            if(f>1-1e-6)f=1;   /* a frame's rounding never adds a frame */
            if(f<0)f=0;
            tx=round_part(e->dx,f);ty=round_part(e->dy,f);
            a->dx=tx-m->moved_x;a->dy=ty-m->moved_y;m->moved_x=tx;m->moved_y=ty;
            a->last=f>=1;
            if(a->dx || a->dy || a->last)n++;
            if(f<1)break;          /* the glide goes on in the next frame */
        }else{
            /* a key or a button press rests the delay first; a release and a check follow at once */
            double need=(e->kind==AW_MD_KEY || (e->kind==AW_MD_BUTTON && e->down))?wait:0;
            need+=e->rest/1000.0;   /* dbg watchpace's reading pause (0 without it) */
            if(now-m->since<need-1e-6)break;
            if(e->kind==AW_MD_BUTTON && !e->down && wait>0 && now<=m->since)break;   /* the press's frame: next frame */
            a->last=1;n++;
        }
        pop(m);
        if(wait>0 && m->count){
            /* the next event's wait starts now; a release and a check need none, the rest wait into a later frame */
            const aw_md_event_t *x=&m->q[m->head];
            m->started=1;m->since=now;m->moved_x=m->moved_y=0;
            if(x->kind==AW_MD_BUTTON && !x->down)break;   /* a release in the next frame, never the press's own */
            if(x->kind==AW_MD_KEY || x->kind==AW_MD_MOVE || (x->kind==AW_MD_BUTTON && x->down))break;
        }
    }
    return n;
}

/* PLAYTHROUGH-HEALTH-CHECK-REST-77 (aw_menudelay.h): the held clock of a hold over frames, counted as the time passes */
double AW_MdHeldNow(aw_md_t *m,double now)
{
    if(m->holders){
        double to=now,end=m->hold_seen+AW_MD_HOLD_STALE;
        if(to>end)to=end;                      /* not renewed: counted to its last renewal and the stale span at most */
        if(to>m->hold_last){m->held+=to-m->hold_last;m->hold_last=to;}
        if(now>end){m->holders=0;m->last=now;}   /* it ended there; the queue's own waiting counts again from now */
    }
    return m->held;
}
void AW_MdHold(aw_md_t *m,unsigned holder,int on,double now)
{
    if(!holder)return;
    AW_MdHeldNow(m,now);                       /* the time so far counted under the holds as they were */
    if(on){
        if(!m->holders)m->hold_last=now;       /* the first hold: its clock counts from now */
        m->holders|=holder;m->hold_seen=now;
    }else{
        m->holders&=~holder;
        if(!m->holders)m->last=now;            /* the queue's own waiting counts again from now, never over the hold */
    }
}
/* round 4 (aw_menudelay.h): a hold renewed in this frame or the one before is on whatever the clock jumped */
static void hold_framed(aw_md_t *m,double now,unsigned long frame)
{
    if(m->holders && m->framed && frame<=m->hold_frame+1 && now>m->hold_seen)m->hold_seen=now;
}
double AW_MdHeldNowAt(aw_md_t *m,double now,unsigned long frame)
{
    hold_framed(m,now,frame);
    return AW_MdHeldNow(m,now);
}
void AW_MdHoldAt(aw_md_t *m,unsigned holder,int on,double now,unsigned long frame)
{
    if(!holder)return;
    hold_framed(m,now,frame);
    AW_MdHold(m,holder,on,now);
    if(on){m->hold_frame=frame;m->framed=1;}
}
void AW_MdHeldAdd(aw_md_t *m,double seconds)
{
    if(seconds>0 && !m->holders)m->held+=seconds;   /* while a hold is on, these are its seconds: counted once */
}

void AW_MdClear(aw_md_t *m)
{
    m->head=m->count=0;m->started=0;m->moved_x=m->moved_y=0;
}

void AW_MdStatus(const aw_md_t *m,char *out,int size)
{
    if(m->ms<=0)
        snprintf(out,size,"Menu delay: off (scripted window keys and pointer moves at once; not saved: a load and New Game "
                 "set it off); %d scripted inputs waiting\n",m->count);
    else
        snprintf(out,size,"Menu delay: %d ms before each scripted window key press and over each scripted pointer move "
                 "(not saved: a load and New Game set it off); %d scripted inputs waiting\n",m->ms,m->count);
}
