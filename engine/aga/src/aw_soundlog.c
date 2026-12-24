/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_soundlog.c: dbg soundlog, the engine side (aw_soundlog.h, DBG-SOUND-PLAY-LOG-74). The rules are
 * aw_soundlog_rules.c; here:
 * - snd_dma.c S_StartSound and S_StaticSound call S_LogHook, NULL while the log is off (the default): off, it costs that
 *   one pointer test at each sound's start. On, each start is one console line, printed with the debug text off too
 *   (it was asked for), with the name of the entity that started it from the server's edicts when there is one.
 * - Read only: nothing here plays, stops or changes a sound. Not saved; off at every start. A line printed while a
 *   line is printed (a sound started from the console's own print) is not logged again. */
#include <string.h>
#include "quakedef.h"
#include "aw_soundlog.h"

extern int con_asked_reply;            /* console.c: printed with the debug text off too */
extern vec3_t listener_origin;         /* snd_dma.c: where the listener is */
extern void (*S_LogHook)(int entnum,int entchannel,const char *name,const float *origin,float fvol,
                         float attenuation,int fixed);

static struct {
    char filter[AW_SL_FILTER];          /* only the sounds whose name holds it ("" every one) */
    unsigned long logged,left_out;      /* since it was put on */
    int busy;                           /* a line is being printed */
    char last[200];                     /* the last line, short (the status line) */
} sl;

static void say(const char *text){con_asked_reply++;Con_Printf("%s\n",text);con_asked_reply--;}
static void logged(int entnum,int entchannel,const char *name,const float *origin,float fvol,float attenuation,
                   int fixed){
    aw_sl_sound_t s;char line[400];vec3_t d;edict_t *e;
    (void)entchannel;
    if(sl.busy)return;
    if(!AW_SoundLogWanted(name,sl.filter)){sl.left_out++;return;}
    memset(&s,0,sizeof(s));
    s.name=name;s.entnum=entnum;s.volume=fvol;s.attenuation=attenuation;s.who="";
    if(origin){s.origin[0]=origin[0];s.origin[1]=origin[1];s.origin[2]=origin[2];}
    s.source=AW_SoundLogSource(entnum,cl.viewentity,fixed,!s.origin[0] && !s.origin[1] && !s.origin[2]);
    VectorSubtract(s.origin,listener_origin,d);
    s.distance=(float)Length(d);
    if(s.source==AW_SL_ENTITY && sv.active && entnum>0 && entnum<sv.num_edicts){
        e=EDICT_NUM(entnum);
        if(!e->free)s.who=e->v.netname?pr_strings+e->v.netname:e->v.classname?pr_strings+e->v.classname:"";
    }
    AW_SoundLogLine(&s,line,sizeof(line));
    sl.logged++;
    Q_snprintf(sl.last,sizeof(sl.last),"%s",line);
    sl.busy=1;say(line);sl.busy=0;
}
static void status(void){
    char line[400];
    if(!S_LogHook)Q_snprintf(line,sizeof(line),"Sound log: off (the default): nothing is logged; %lu sound%s logged "
                             "the last time it was on%s%s",sl.logged,sl.logged==1?"":"s",sl.last[0]?"; the last: ":"",
                             sl.last);
    else Q_snprintf(line,sizeof(line),"Sound log: on, %s%s%s; %lu sound%s logged, %lu left out by the filter%s%s",
                    sl.filter[0]?"only the names holding \"":"every sound",sl.filter,sl.filter[0]?"\"":"",sl.logged,
                    sl.logged==1?"":"s",sl.left_out,sl.last[0]?"; the last: ":"",sl.last);
    say(line);
}
static void usage(void){
    Con_Printf("dbg soundlog [on [TEXT] / off / status]: one console line for every sound the game starts (its file, "
               "who started it, where, how far from the listener, its volume and falloff); TEXT: only the files whose "
               "name holds it. Off by default; no argument: the status\n");
}
static void command(void){
    char *argv[3],filter[AW_SL_FILTER];int argc=Cmd_Argc()-1,verb,i;
    for(i=0;i<argc && i<3;i++)argv[i]=Cmd_Argv(i+1);
    if(argc>2 || !AW_SoundLogArgs(argc,argv,&verb,filter,sizeof(filter))){usage();return;}
    if(verb==AW_SL_ON){
        strcpy(sl.filter,filter);sl.logged=sl.left_out=0;sl.last[0]=0;
        S_LogHook=logged;
    }else if(verb==AW_SL_OFF)S_LogHook=NULL;
    status();
}
void AW_SoundLogInit(void)
{
    Cmd_AddCommand("aw_soundlog",command);   /* dbg soundlog (DBG-SOUND-PLAY-LOG-74) */
    S_LogHook=NULL;                          /* off by default: no cost but the pointer test at each sound */
}
