/* SPDX-License-Identifier: GPL-2.0-or-later
 * The duel's state as acts, frames and events (aw_pit_show.h).
 *
 * What the state tells (aw_duel_host.c, 20 ticks a second): "attacking" is up
 * from the first tick of a wind-up to the tick of the blow, that one included,
 * and falls one tick later. The health lost to a blow is in the blow's own
 * tick. So the wind-up starts on the flag, the blow lands on the other's lost
 * health, and only a swing that hurt nobody is known by the flag's fall. The
 * last blow of a duel never drops its flag: the state stops there.
 * A blow that met a shield and one that missed look the same here, so both are
 * a swing that hurt nobody.
 *
 * What was already told is kept by the duel's own tick, not by the clock: the
 * duel stands still while a player's cable is silent, and a state read again
 * must not swing again. The clock only moves the frames. */
#include <string.h>
#include "aw_pit_show.h"
int Q_sscanf(const char *text,const char *format,...);

#define WIND_SECONDS .65        /* aw_duel_host.c WIND: a full draw, 13 ticks */
#define BLOW_SECONDS .25        /* its shortest pause after a full draw, 5 ticks */
#define RISE_SECONDS .67
#define STILL_SECONDS .15       /* three ticks without a step: it stands */
#define PAUSE_TICKS 5           /* no swing begins sooner after a blow */

int AW_PitShowStart(aw_pit_show_t *s,const char *layout,int frames){
    static const char *const name[AW_PIT_GROUPS]={"idle","run","attack","hit","knock","death"};
    const char *p=layout;char word[64];int g,n,base,count,got=0;float step,hit;
    memset(s,0,sizeof(*s));
    while(p && *p){
        while(*p==' ')p++;
        for(n=0;*p && *p!=' ';p++)if(n<63)word[n++]=*p;
        word[n]=0;
        for(g=0;g<AW_PIT_GROUPS;g++){
            n=(int)strlen(name[g]);
            if(strncmp(word,name[g],(size_t)n) || word[n]!=':')continue;
            hit=.5f;
            if(Q_sscanf(word+n+1,"%d:%d:%f:%f",&base,&count,&step,&hit)<3 || base<0 || count<1 || count>255 ||
               base+count>frames || !(step>0 && step<5)){got=-1;break;}
            s->base[g]=(short)base;s->count[g]=(unsigned char)count;s->step[g]=step;
            if(g==AW_PIT_ATTACK){
                n=hit>0 && hit<1?(int)(hit*count):count/2;
                s->hit=(unsigned char)(n<1?1:n);
            }
            got|=1<<g;
        }
        if(got<0)break;
    }
    if(got!=(1<<AW_PIT_GROUPS)-1 || s->hit>=s->count[AW_PIT_ATTACK]){
        memset(s->count,0,sizeof(s->count));return 0;
    }
    return 1;
}
static void act(aw_pit_actor_t *x,int what,double now){x->act=(unsigned char)what;x->since=now;}
void AW_PitShowStep(aw_pit_show_t *s,const aw_duel_state_t *duel,double now,int event[2]){
    int i,hurt[2];
    event[0]=event[1]=0;
    if(!duel->phase)return;
    if(!s->seen)for(i=0;i<2;i++){
        aw_pit_actor_t *x=&s->actor[i];
        x->health=duel->player[i].health;
        x->pos[0]=duel->player[i].pos[0];x->pos[1]=duel->player[i].pos[1];
        x->moved=now-STILL_SECONDS;act(x,AW_PIT_STANDS,now);
    }
    s->seen=1;
    for(i=0;i<2;i++)hurt[i]=duel->player[i].health<s->actor[i].health-.01f;
    for(i=0;i<2;i++){
        aw_pit_actor_t *x=&s->actor[i];const aw_duel_player_t *f=&duel->player[i];
        int down=f->knocked || f->dead,late=x->struck && duel->tick-x->swung>PAUSE_TICKS;
        double t;
        if(f->pos[0]!=x->pos[0] || f->pos[1]!=x->pos[1]){
            x->pos[0]=f->pos[0];x->pos[1]=f->pos[1];x->moved=now;
        }
        /* the wind-up; LATE: the pause after the last blow was never read (several ticks in one frame) */
        if(f->attacking && !down && (!x->held || late)){
            act(x,AW_PIT_WINDS,now);x->struck=0;late=0;event[i]|=AW_PIT_DRAWS;
        }
        if((hurt[1-i] && (!x->struck || late)) || (x->held && !f->attacking && !x->struck && !down)){
            event[i]|=AW_PIT_SWUNG;x->struck=1;x->swung=duel->tick;
            if(!down)act(x,AW_PIT_BLOW,now);
        }
        if(hurt[i]){
            event[i]|=AW_PIT_HURT;
            /* its own swing goes on under the hit, as in the other fights (ACTOR-HIT-CANCELS-OWN-ATTACK-69) */
            if(!down && x->act!=AW_PIT_WINDS && x->act!=AW_PIT_BLOW)act(x,AW_PIT_REELS,now);
        }
        if(f->dead){if(!x->dead){event[i]|=AW_PIT_DIED;act(x,AW_PIT_LIES,now);}}
        else if(f->knocked){if(!x->knocked){event[i]|=AW_PIT_FELL;act(x,AW_PIT_DOWN,now);}}
        else if(x->act==AW_PIT_DOWN)act(x,AW_PIT_RISES,now);
        t=now-x->since;
        if((x->act==AW_PIT_BLOW && t>=BLOW_SECONDS) || (x->act==AW_PIT_RISES && t>=RISE_SECONDS) ||
           (x->act==AW_PIT_REELS && t>=s->count[AW_PIT_HIT]*s->step[AW_PIT_HIT]))act(x,AW_PIT_STANDS,now);
        x->held=f->attacking;x->knocked=f->knocked;x->dead=f->dead;
    }
    for(i=0;i<2;i++)s->actor[i].health=duel->player[i].health;
}
/* frame FROM..TO-1 of a group over SECONDS; past its end the last one stays */
static int part(double t,double seconds,int from,int to){
    int k=from+(int)(t/seconds*(to-from));
    return k<from?from:k>=to?to-1:k;
}
int AW_PitShowFrame(const aw_pit_show_t *s,int i,double now){
    const aw_pit_actor_t *x=&s->actor[i];double t=now-x->since;int g,k,n;
    if(!s->count[AW_PIT_IDLE])return 0;
    if(t<0)t=0;
    switch(x->act){
    case AW_PIT_WINDS:g=AW_PIT_ATTACK;k=part(t,WIND_SECONDS,0,s->hit);break;      /* a longer draw holds here */
    case AW_PIT_BLOW:g=AW_PIT_ATTACK;k=part(t,BLOW_SECONDS,s->hit,s->count[g]);break;
    case AW_PIT_REELS:g=AW_PIT_HIT;k=part(t,s->count[g]*s->step[g],0,s->count[g]);break;
    /* the knock group falls and gets up again: it lies at the middle for as long as the duel keeps it down */
    case AW_PIT_DOWN:g=AW_PIT_KNOCK;n=s->count[g]/2+1;k=part(t,n*s->step[g],0,n);break;
    case AW_PIT_RISES:g=AW_PIT_KNOCK;k=part(t,RISE_SECONDS,s->count[g]/2,s->count[g]);break;
    case AW_PIT_LIES:g=AW_PIT_DEATH;k=part(t,s->count[g]*s->step[g],0,s->count[g]);break;
    default:g=now-x->moved<STILL_SECONDS?AW_PIT_RUN:AW_PIT_IDLE;k=(int)(t/s->step[g])%s->count[g];
    }
    return s->base[g]+k;
}
