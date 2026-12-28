/* SPDX-License-Identifier: GPL-2.0-or-later
 * One sample per remote frame poll from submission through the first
 * post-batch frame. Includes time blocked inside the game, unlike the
 * simulation's clamped host_frametime. No timing while the link is idle.
 */
#ifndef AW_SERIAL_METER_H
#define AW_SERIAL_METER_H
#include <stdio.h>
#include <string.h>
#include "aw_exec.h"
typedef struct {
    char id[AW_EXEC_ID];
    int running;
    double last,elapsed,worst;
    unsigned long frames;
} aw_serial_meter_t;

static void serial_meter_start(aw_serial_meter_t *m,const char *id,double now)
{
    memset(m,0,sizeof(*m));
    snprintf(m->id,sizeof(m->id),"%s",id);
    m->running=1;m->last=now;
}

static void serial_meter_sample(aw_serial_meter_t *m,double now,int active)
{
    double diff;
    if(!m->running)return;
    diff=now-m->last;
    if(!(diff>=0 && m->elapsed+diff<4000000.0)){
        memset(m,0,sizeof(*m));return;
    }
    m->last=now;m->elapsed+=diff;m->frames++;
    if(diff>m->worst)m->worst=diff;
    m->running=active;
}

static void serial_meter_text(const aw_serial_meter_t *m,char *out,int size)
{
    if(!m->frames){out[0]=0;return;}
    snprintf(out,size,"intervals %s %lu %lu %lu\n",m->id,m->frames,
        (unsigned long)(1000.0*m->elapsed+0.5),(unsigned long)(1000.0*m->worst+0.5));
}
#endif
