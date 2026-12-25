/* SPDX-License-Identifier: GPL-2.0-or-later
 * Character animation kit, engine side: layout parsing, group choice by
 * speed, frame stepping and footstep events (aw_anim.h, docs/ANIMATION.md).
 *
 * Group choice follows the original engine (OpenMW CharacterController):
 * swimming in water, else walk or run; the playback rate is the actor's
 * speed over the group's own speed (the root bone's motion the builder
 * removed), so feet do not slide. Walk or run is chosen by the nearer own
 * speed because the actors here have no run flag (an AmiWind adaptation).
 * The pure part below has no engine dependencies (host-tested).
 */
#include <string.h>
#include "aw_anim.h"
#include "aw_animkit.h"

/* dbg animkit (aw_animkit.c): 0 = movers play their idle frames (the previous method); a playback
 * rate multiplier. Defaults: the kit on, rate x1. */
int aw_anim_kit_enabled=1;
/* hooks the voice table sets (aw_glut.c AW_GlutInit): creature sound generator moments, the player's footsteps */
int (*aw_creature_sound)(struct edict_s *e,int moment,char *out,int size);
void (*aw_player_steps)(void);
float aw_anim_kit_speed=1;
const char *const aw_anim_group_names[AW_ANIM_GROUPS]={"idle","walk","run","swim","swimidle","hit","knock","death","attack","block","dodgel","dodger","jump","land",
    "ready","readywalk","readyrun","readyjump","readyland","cast"};
static const char *const event_names[AW_ANIM_EVENT_ALL]={"left","right","moan","roar","scream","land"};
static const char *const voice_topics[AW_VOICE_TOPICS]={"attack","hit","flee","idle"};
static int hexval(int c) {return c>='0' && c<='9'?c-'0':c>='a' && c<='f'?c-'a'+10:-1;}

/* The previous layouts: 8 idle frames; the 21-frame town actor (walk 13..20). */
void AW_AnimDefault(aw_anim_t *a,int numframes) {
    memset(a,0,sizeof(*a));
    a->g[AW_ANIM_IDLE].count=(unsigned char)(numframes>=8?8:1);a->g[AW_ANIM_IDLE].step=.15f;a->g[AW_ANIM_IDLE].present=1;
    if(numframes==21){
        a->g[AW_ANIM_WALK].base=13;a->g[AW_ANIM_WALK].count=8;a->g[AW_ANIM_WALK].step=.125f;a->g[AW_ANIM_WALK].present=1;
    }
}

static int number(const char **p,float *out) {
    const char *s=*p;long whole=0;float frac=0,scale=.1f;int digits=0,neg=0;
    if(*s=='-'){neg=1;s++;}
    while(*s>='0' && *s<='9'){if(whole<1000000)whole=whole*10+(*s-'0');s++;digits++;}
    if(*s=='.'){s++;while(*s>='0' && *s<='9'){frac+=(*s-'0')*scale;scale*=.1f;s++;digits++;}}
    if(!digits)return 0;
    *out=(float)whole+frac;if(neg)*out=-*out;*p=s;return 1;
}
static int name_of(const char **p,const char *const *names,int count) {
    int i;size_t n;
    for(i=0;i<count;i++){n=strlen(names[i]);if(!strncmp(*p,names[i],n) && (*p)[n]==':'){*p+=n+1;return i;}}
    return -1;
}
static int word_end(const char *p) {return !*p || *p==' ' || *p=='\n' || *p=='\r' || *p=='\t';}

/* 1 = parsed (unknown words are skipped, as the combat reader skips ours);
 * 0 = invalid: *a holds the default layout. */
int AW_AnimParse(aw_anim_t *a,const char *p,int numframes) {
    float v[5];int g,k,i,n;
    AW_AnimDefault(a,numframes);
    if(!p)return 0;
    {aw_anim_t t;memset(&t,0,sizeof(t));
    while(*p){
        while(*p==' ' || *p=='\n' || *p=='\r' || *p=='\t')p++;
        if(!*p)break;
        if(*p=='@'){
            p++;
            if((g=name_of(&p,aw_anim_group_names,AW_ANIM_GROUPS))<0 || !number(&p,v) || *p++!=':')goto skip;
            for(k=0;k<AW_ANIM_EVENT_ALL;k++){size_t n2=strlen(event_names[k]);if(!strncmp(p,event_names[k],n2) && word_end(p+n2)){p+=n2;break;}}
            if(k==AW_ANIM_EVENT_ALL)goto skip;
            if(t.events<AW_ANIM_EVENTS && v[0]>=0 && v[0]<256){
                t.ev_group[t.events]=(unsigned char)g;t.ev_offset[t.events]=(unsigned char)v[0];t.ev_kind[t.events]=(unsigned char)k;t.events++;
            }
            continue;
        }
        if(*p=='!'){
            aw_voice_line_t line;int k2,h;
            p++;memset(&line,0,sizeof(line));
            if((k=name_of(&p,voice_topics,AW_VOICE_TOPICS))<0)goto skip;
            for(i=0;i<16;i++){if((h=hexval(p[i]))<0)break;if(i&1)line.hash[i>>1]|=(unsigned char)h;else line.hash[i>>1]=(unsigned char)(h<<4);}
            if(i<16)goto skip;
            p+=16;
            for(k2=0;k2<2 && *p==':';k2++){
                p++;
                if((p[0]!='h' && p[0]!='p' && p[0]!='r') || !strchr("=!>g<l",p[1]) || !p[1])goto skip;
                line.kind[k2]=p[0];line.op[k2]=p[1];p+=2;
                if(!number(&p,v))goto skip;
                {int iv=(int)v[0];line.value[k2]=(short)iv;}
            }
            if(!word_end(p))goto skip;
            if(t.voices[k]<AW_VOICE_LINES)t.voice[k][t.voices[k]++]=line;
            continue;
        }
        if(*p=='>'){
            for(p++,n=0;!word_end(p);p++)if(n<AW_ANIM_MOVER_NAME-1)t.mover[n++]=*p;
            t.mover[n]=0;
            if(n<5 || n>=AW_ANIM_MOVER_NAME-1 || strcmp(t.mover+n-4,".mdl"))t.mover[0]=0;
            continue;
        }
        if(*p=='~'){
            p++;
            if((k=name_of(&p,event_names,AW_ANIM_EVENT_KINDS))<0)goto skip;
            for(i=0;i<AW_ANIM_MEDIA;i++){
                for(n=0;*p && *p!=':' && !word_end(p);p++)if(n<AW_ANIM_SOUND_NAME-1)t.sound[k][i][n++]=*p;
                t.sound[k][i][n]=0;
                if(n>=AW_ANIM_SOUND_NAME-1)return 0;
                if(*p==':')p++;else break;
            }
            for(i++;i<AW_ANIM_MEDIA;i++)strcpy(t.sound[k][i],t.sound[k][i-1]);
            continue;
        }
        if((g=name_of(&p,aw_anim_group_names,AW_ANIM_GROUPS))<0)goto skip;
        for(n=0;n<4;n++){
            if(!number(&p,&v[n]))return 0;
            if(*p!=':')break;
            p++;
        }
        n++;
        if(n<3 || !word_end(p))return 0;
        if(v[0]<0 || v[1]<1 || v[0]+v[1]>numframes || !(v[2]>0 && v[2]<5) || v[1]>AW_ANIM_GROUP_FRAMES)return 0;
        /* Integers first, then one store per field through a pointer: the 68040 build (gcc -O1, FPU)
         * stored every (short) float conversion into group 0 (measured in FS-UAE: idle base 11, hit 0,
         * death 0 for "idle:0 hit:8 death:11"; host builds were right). */
        {aw_anim_group_t *q=&t.g[g];int ib=(int)v[0],ic=(int)v[1];
         q->base=(short)ib;q->count=(unsigned char)ic;q->step=v[2];q->x=n>3?v[3]:0;q->present=1;}
        continue;
    skip:
        while(!word_end(p))p++;
    }
    if(!t.g[AW_ANIM_IDLE].present)return 0;
    for(i=0;i<t.events;i++)
        if(!t.g[t.ev_group[i]].present || t.ev_offset[i]>=t.g[t.ev_group[i]].count)return 0;
    t.from_layout=1;*a=t;}
    return 1;
}

static int move_group(const aw_anim_t *a,float speed,int swimming,int idle,int walk,int run,float *rate) {
    int g;const aw_anim_group_t *w=&a->g[walk],*r=&a->g[run];
    *rate=1;
    if(!AW_ANIMKIT || !aw_anim_kit_enabled)return AW_ANIM_IDLE;
    if(swimming){
        if(speed<1)return a->g[AW_ANIM_SWIMIDLE].present?AW_ANIM_SWIMIDLE:AW_ANIM_IDLE;
        g=a->g[AW_ANIM_SWIM].present?AW_ANIM_SWIM:w->present?walk:AW_ANIM_IDLE;
    }else{
        if(speed<1 || !w->present)return idle;
        g=walk;
        /* nearer own speed (OpenMW falls back from run to walk when run is missing) */
        if(r->present && r->x>0 && w->x>0 && speed>(w->x+r->x)*.5f)g=run;
    }
    if(g!=AW_ANIM_IDLE && a->g[g].x>0){
        *rate=speed/a->g[g].x;
        if(*rate<.25f)*rate=.25f;
        /* the original caps the played speed at 10 times the group's own (OpenMW 0.51 mwmechanics/character.cpp
         * maxSpeedMult; was 4 here, a slide past it: WALK-CYCLES-57) */
        if(*rate>10)*rate=10;
    }
    *rate*=aw_anim_kit_speed;
    return g;
}

int AW_AnimSwims(const aw_anim_t *a) {
    return a && a->g[AW_ANIM_SWIM].present && a->g[AW_ANIM_SWIMIDLE].present;
}
int AW_AnimMoveGroup(const aw_anim_t *a,float speed,int swimming,float *rate) {
    return move_group(a,speed,swimming,AW_ANIM_IDLE,AW_ANIM_WALK,AW_ANIM_RUN,rate);
}
int AW_AnimPlayerMoveGroup(const aw_anim_t *a,float speed,int swimming,int ready,float *rate) {
    if(ready && !swimming && a->g[AW_ANIM_READY].present &&
       a->g[AW_ANIM_READYWALK].present && a->g[AW_ANIM_READYRUN].present)
        return move_group(a,speed,0,AW_ANIM_READY,AW_ANIM_READYWALK,AW_ANIM_READYRUN,rate);
    return AW_AnimMoveGroup(a,speed,swimming,rate);
}

static int one_shot(int g) {return g==AW_ANIM_HIT || g==AW_ANIM_KNOCK || g==AW_ANIM_DEATH || g==AW_ANIM_ATTACK ||
    g==AW_ANIM_BLOCK || g==AW_ANIM_DODGEL || g==AW_ANIM_DODGER || g==AW_ANIM_JUMP || g==AW_ANIM_LAND ||
    g==AW_ANIM_READYJUMP || g==AW_ANIM_READYLAND;}

int AW_AnimAdvance(const aw_anim_t *a,aw_anim_play_t *p,int group,float dt,float rate,unsigned long *crossed) {
    const aw_anim_group_t *g;int before,after,count,steps;
    if(group<0 || group>=AW_ANIM_GROUPS || !a->g[group].present)group=AW_ANIM_IDLE;
    g=&a->g[group];count=g->count;
    if(crossed)*crossed=0;
    if(p->group!=group){p->group=(unsigned char)group;p->phase=0;p->index=0;if(crossed)*crossed=1;}
    else{
        before=(int)p->phase;
        if(dt>0 && rate>0)p->phase+=dt*rate/g->step;
        if(one_shot(group) && p->phase>count-1)p->phase=(float)(count-1);
        steps=(int)p->phase-before;          /* frames entered, wraps included */
        while(p->phase>=count)p->phase-=count;
        after=(int)p->phase;
        if(crossed){
            /* the mask has 32 bits (the 68k's unsigned long): a group past 32 frames enters no bit for frames 32 and
             * on, never a shift by 32 or more (undefined; HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72) */
            if(steps>=count)*crossed=count>=32?0xffffffffUL:(1UL<<count)-1;
            else while(steps-->0){before=(before+1)%count;if(before<32)*crossed|=1UL<<before;}
        }
        p->index=(unsigned char)after;
    }
    return g->base+p->index;
}

int AW_AnimPlayerAdvance(const aw_anim_t *a,aw_anim_play_t *p,int group,float dt,float rate) {
    int other=-1;
    switch(group){
    case AW_ANIM_IDLE:other=AW_ANIM_READY;break;
    case AW_ANIM_READY:other=AW_ANIM_IDLE;break;
    case AW_ANIM_WALK:other=AW_ANIM_READYWALK;break;
    case AW_ANIM_READYWALK:other=AW_ANIM_WALK;break;
    case AW_ANIM_RUN:other=AW_ANIM_READYRUN;break;
    case AW_ANIM_READYRUN:other=AW_ANIM_RUN;break;
    }
    if(other>=0 && p->group==other && a->g[other].present && a->g[group].present &&
       a->g[other].count && a->g[group].count){
        p->phase=p->phase/a->g[other].count*a->g[group].count;
        p->group=(unsigned char)group;p->index=(unsigned char)p->phase;
    }
    return AW_AnimAdvance(a,p,group,dt,rate,NULL);
}
int AW_AnimDone(const aw_anim_t *a,const aw_anim_play_t *p) {
    return one_shot(p->group) && p->index+1>=a->g[p->group].count;
}

/* PLAYER-JUMP-THIRDPERSON-38. OpenMW refreshJumpAnims: start -> loop start
 * in air, loop stop -> stop on landing. The owned human/beast jump loop
 * markers coincide, so an alias frame holds that pose. Quake still owns
 * ground contact and vertical velocity; these fields only select frames. */
static void air_variant(const aw_anim_t *a,aw_anim_play_t *p,int group,int normal,int ready) {
    float progress;
    if(p->group==group || (p->group!=normal && p->group!=ready))return;
    progress=a->g[p->group].count>1?p->phase/(a->g[p->group].count-1):1;
    if(progress<0)progress=0;
    if(progress>1)progress=1;
    p->group=(unsigned char)group;p->phase=progress*(a->g[group].count-1);
    p->index=(unsigned char)p->phase;
}
int AW_AnimAirFrame(const aw_anim_t *a,aw_anim_air_t *s,int enabled,int airborne,int rising,int ready,float dt) {
    int frame,jump=AW_ANIM_JUMP,land=AW_ANIM_LAND;
    if(ready && a->g[AW_ANIM_READYJUMP].present && a->g[AW_ANIM_READYLAND].present){
        jump=AW_ANIM_READYJUMP;land=AW_ANIM_READYLAND;
    }
    if(!enabled || !AW_ANIMKIT || !aw_anim_kit_enabled ||
       !a->g[jump].present || !a->g[land].present){
        memset(s,0,sizeof(*s));return -1;
    }
    if(airborne){
        if(!s->airborne){
            s->play.group=255;s->landing=0;
            AW_AnimAdvance(a,&s->play,jump,0,1,NULL);
            /* Falling off an edge must not replay a push-off that never happened. */
            if(!rising){
                s->play.index=a->g[jump].count-1;
                s->play.phase=(float)s->play.index;
            }
            dt=0;
        }
        s->airborne=1;
        air_variant(a,&s->play,jump,AW_ANIM_JUMP,AW_ANIM_READYJUMP);
        return AW_AnimAdvance(a,&s->play,jump,dt,aw_anim_kit_speed,NULL);
    }
    if(s->airborne){
        s->airborne=0;s->landing=1;s->play.group=255;
    }else if(s->landing && AW_AnimDone(a,&s->play))s->landing=0;
    if(!s->landing)return -1;
    air_variant(a,&s->play,land,AW_ANIM_LAND,AW_ANIM_READYLAND);
    frame=AW_AnimAdvance(a,&s->play,land,dt,aw_anim_kit_speed,NULL);
    return frame;
}

static int holds(const aw_voice_line_t *l,int speaker,int player,int r) {
    int k,x,v;
    for(k=0;k<2 && l->kind[k];k++){
        x=l->kind[k]=='h'?speaker:l->kind[k]=='p'?player:r;v=l->value[k];
        switch(l->op[k]){
        case '=':if(!(x==v))return 0;break;
        case '!':if(!(x!=v))return 0;break;
        case '>':if(!(x>v))return 0;break;
        case 'g':if(!(x>=v))return 0;break;
        case '<':if(!(x<v))return 0;break;
        default:if(!(x<=v))return 0;break;
        }
    }
    return 1;
}
int AW_VoicePick(const aw_anim_t *a,int topic,int speaker_health,int player_health,int random100,int pick_random,int roll) {
    int i,n=0,ok[AW_VOICE_LINES];
    if(topic<0 || topic>=AW_VOICE_TOPICS)return -1;
    for(i=0;i<a->voices[topic];i++)
        if(holds(&a->voice[topic][i],speaker_health,player_health,random100)){
            if(!pick_random)return i;
            ok[n++]=i;
        }
    if(!n)return -1;
    if(roll<0)roll=-roll;
    return ok[roll%n];
}

void AW_AnimEvents(const aw_anim_t *a,int group,unsigned long crossed,void (*emit)(void *,int),void *context) {
    int i;
    for(i=0;i<a->events;i++)
        if(a->ev_group[i]==group && a->ev_offset[i]<32 && (crossed>>a->ev_offset[i]&1))emit(context,a->ev_kind[i]);
}

#ifndef AW_ANIM_HOST_TEST
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74 */
#include "aw_glut.h"      /* AW_GLUT_* topics only: the table is reached through the hooks below */
#include "aw_roll.h"      /* the voice odds and pick rolls (REST-CUT-TOO-OFTEN-67) */

/* One parsed layout per model in use (by model index), reset per level. */
#define TABLE 64
static struct {model_t *model;aw_anim_t anim;int needed;} table[TABLE];   /* needed: frames the layout uses */
static int used;
static model_t *level_world;
static char names[TABLE*2][AW_ANIM_SOUND_NAME];    /* precache needs names that live through the level */
static int named;

static const char *precached(const char *name);
/* Mover models: registered by name at spawn (no load), loaded while worn. MOVERS: worn at once; LAZIES: names
 * registered in one level (a CHIM session is one level for the whole island and its joined rooms, and the masters
 * have 39 movers: 16 names ran out, so every creature met later had no mover and glided on its standing idle,
 * CREATURE-BIPED-ANIMS-62). 64 names x 64 bytes. */
#define MOVERS 16
#define LAZIES 64
static char lazy[LAZIES][AW_ANIM_MOVER_NAME];
static int lazies;
static struct {edict_t *e;short base,mover;string_t model;} worn[MOVERS];
static cvar_t movers_on={"aw_npc_movers","1",true};
void AW_AnimSceneReset(void) {
    /* SV_SpawnServer has cleared its precache bank. Mod_FindName may retain
     * the same world/base-model pointers on a same-map reload; they are not a
     * scene identity. No old edict or precache name is retained in our tables. */
    level_world=NULL;used=0;named=0;lazies=0;
    memset(table,0,sizeof(table));memset(worn,0,sizeof(worn));
    memset(names,0,sizeof(names));memset(lazy,0,sizeof(lazy));
}
/* aw_actorfx.c: a model's layout text (its effects record's word) and the level change; NULL: nobody listens */
void (*aw_anim_layout_hook)(model_t *m,const char *text);
void (*aw_anim_level_hook)(void);
static void level_check(void) {
    if(level_world!=sv.worldmodel){
        if(aw_anim_level_hook)aw_anim_level_hook();
        level_world=sv.worldmodel;used=0;named=0;lazies=0;memset(table,0,sizeof(table));memset(worn,0,sizeof(worn));
    }
}
int AW_AnimLazy(const char *name) {
    int i;
    for(i=0;i<lazies;i++)if(!strcmp(lazy[i],name))return 1;
    return 0;
}
static int lazy_index(const char *name) {
    int i;
    for(i=1;i<MAX_MODELS && sv.model_precache[i];i++)if(!strcmp(sv.model_precache[i],name))return i;
    if(i>=MAX_MODELS || sv.state!=ss_loading)return 0;
    if(lazies>=LAZIES){Con_Printf("Mover %s: %ld mover names registered already\n",name,(long)LAZIES);return 0;}
    strcpy(lazy[lazies],name);
    sv.model_precache[i]=lazy[lazies++];
    sv.models[i]=Mod_FindName(sv.model_precache[i]);   /* the name only: nothing is loaded */
    return i;
}
#define AW_ANIM_UNLOADED_FRAMES 1000000   /* a skeletal table's frames at most (aw_skel.c parse) */
static model_t *model_of(edict_t *e);
/* A table entry no live actor uses (by its model, a worn mover's standing model too), for a new model: -1 none.
 * The table was filled once per level and never freed: a CHIM session is one level (the island and every room
 * it joins), so after 64 actor models every later actor got no layout and glided on the default idle frames
 * (CREATURE-BIPED-ANIMS-62). Runs only when the table is full, at a spawn. */
static int reclaim(void) {
    unsigned char busy[TABLE];int i,k;model_t *m;
    memset(busy,0,sizeof(busy));
    for(i=1;i<sv.num_edicts;i++){
        edict_t *e=EDICT_NUM(i);
        if(e->free || !(m=model_of(e)))continue;
        for(k=0;k<used;k++)if(table[k].model==m)busy[k]=1;
    }
    for(i=0;i<MOVERS;i++)if(worn[i].e && worn[i].base>0 && worn[i].base<MAX_MODELS)
        for(k=0;k<used;k++)if(table[k].model==sv.models[worn[i].base])busy[k]=1;
    for(k=0;k<used;k++)if(!busy[k])return k;
    return -1;
}
static void prep_layout(model_t *m,const char *path,int numframes) {
    char anm[MAX_QPATH+4];byte *text;int mark,k,i,at;size_t n=strlen(path);aw_anim_t *a;
    if(used<TABLE)at=used++;
    else if((at=reclaim())<0){Con_Printf("Animation layout %s: %ld models in use, idle only\n",path,(long)TABLE);return;}
    memset(&table[at],0,sizeof(table[at]));
    a=&table[at].anim;table[at].model=m;
    if(n<5 || n>=sizeof(anm) || strcmp(path+n-4,".mdl")){AW_AnimDefault(a,numframes);return;}
    memcpy(anm,path,n-4);strcpy(anm+n-4,".anm");
    mark=Hunk_LowMark();
    text=COM_LoadHunkFile(anm);
    if(!text){AW_AnimDefault(a,numframes);Hunk_FreeToLowMark(mark);return;}
    if(!AW_AnimParse(a,(const char *)text,numframes))
        Con_Printf("Animation layout %s: invalid against %d model frames, idle only\n",anm,numframes);
    if(aw_anim_layout_hook)aw_anim_layout_hook(m,(const char *)text);   /* its effects record, if it names one */
    Hunk_FreeToLowMark(mark);
    {int g,need,last=at;table[last].needed=0;
     for(g=0;g<AW_ANIM_GROUPS;g++)if(a->g[g].present){need=(int)a->g[g].base+(int)a->g[g].count;if(need>table[last].needed)table[last].needed=need;}}
    for(k=0;k<AW_ANIM_EVENT_KINDS;k++)for(i=0;i<AW_ANIM_MEDIA;i++)
        if(a->sound[k][i][0] && !precached(a->sound[k][i]))a->sound[k][i][0]=0;
}
static const char *precached(const char *name) {
    int i;
    for(i=0;i<MAX_SOUNDS && sv.sound_precache[i];i++)if(!strcmp(sv.sound_precache[i],name))return sv.sound_precache[i];
    if(i>=MAX_SOUNDS || sv.state!=ss_loading || named>=TABLE*2)return NULL;   /* only spawn functions may precache */
    strcpy(names[named],name);sv.sound_precache[i]=names[named++];
    return sv.sound_precache[i];
}
static model_t *model_of(edict_t *e) {
    int i=(int)e->v.modelindex;
    return i>0 && i<MAX_MODELS?sv.models[i]:NULL;
}
static aw_anim_t *slot(model_t *m) {
    int i;
    for(i=0;i<used;i++)if(table[i].model==m)return &table[i].anim;
    return NULL;
}

void AW_AnimPrep(edict_t *e) {
    model_t *m,*mover;aw_anim_t *a;int i;
    level_check();
    if(!(m=model_of(e)) || slot(m))return;      /* a full table frees an unused entry (reclaim) */
    /* a model known by name only (not loaded yet: numframes 0) has its layout checked against its frames when it
     * loads (AW_AnimOf, as a mover's); parsed against 0 frames every group failed and the actor kept only its idle,
     * dragged through a walk or a fight (ANIMKIT-COVERAGE-35, WALK-CYCLES-57 sweep of v0.0.57-dev2) */
    prep_layout(m,m->name,m->numframes>0?m->numframes:AW_ANIM_UNLOADED_FRAMES);
    if(!(a=slot(m)) || !a->mover[0])return;
    /* the mover's layout now (spawn time: its sounds are precached); its frames are checked when it loads (AW_AnimOf).
     * Parsed against a fixed 256 before, which only the creature movers (38 frames) met: the opening's people wear a
     * skeletal full kit (attack at frame 2340 of 2587), so all eight layouts were refused and they fought standing in
     * their idle (CENSUS-NPC-NO-ATTACK-ANIM-65, seen on v0.0.65-rc3: "invalid against 256 model frames, idle only").
     * Never its numframes here: a mover is registered by name only (lazy_index, Mod_FindName), and a reused model slot
     * still holds the frame count of the model it held before (Sellus Gravius' kit was refused against "2 model frames"
     * on the rc4 test engine); its real frames are checked when it loads */
    if(!(i=lazy_index(a->mover))){a->mover[0]=0;return;}
    mover=sv.models[i];
    if(mover && !slot(mover))prep_layout(mover,a->mover,AW_ANIM_UNLOADED_FRAMES);
}

const aw_anim_t *AW_AnimOf(edict_t *e) {
    static aw_anim_t fallback;model_t *m=model_of(e);aw_anim_t *a;int g;
    level_check();
    if(m && (a=slot(m))){
        /* a mover layout was parsed before its model loaded: check it against the frames now */
        for(g=0;g<used;g++)
            if(table[g].model==m && m->numframes>0 && table[g].needed>m->numframes)
                {AW_AnimDefault(&fallback,m->numframes);return &fallback;}
        return a;
    }
    AW_AnimDefault(&fallback,m?m->numframes:1);
    return &fallback;
}

int AW_AnimMedium(edict_t *e) {
    vec3_t p;
    VectorCopy(e->v.origin,p);p[2]+=e->v.maxs[2]>0?e->v.maxs[2]*.6f:20;
    if(SV_PointContents(p)<=CONTENTS_WATER)return AW_ANIM_SWIMMING;
    VectorCopy(e->v.origin,p);p[2]+=2;
    return SV_PointContents(p)<=CONTENTS_WATER?AW_ANIM_WADE:AW_ANIM_DRY;
}

static cvar_t footsteps={"aw_npc_footsteps","1",true};
static cvar_t footstep_volume={"aw_npc_footstep_volume","0.6",true};
static struct {edict_t *e;const aw_anim_t *a;int medium;} emitting;
static void emit(void *context,int kind) {
    const char *name=kind<AW_ANIM_EVENT_KINDS?emitting.a->sound[kind][emitting.medium]:"";char gen[40];(void)context;
    if(kind<AW_ANIM_EVENT_KINDS && !footsteps.value)return;
    /* the steps on their own channel (aw_anim.h AW_ANIM_FEET_CHANNEL, STEP-CUTS-BODY-CHANNEL-SOUNDS-70: on the body
     * channel 4 a step cut the actor's landing and drowning); the voice keeps channel 2 (aw_greet) */
    if(name[0]){SV_StartSound(emitting.e,AW_ANIM_FEET_CHANNEL,(char *)name,(int)(footstep_volume.value*255),2);return;}
    /* a creature: its sound generator moment from the voice table (CREATURE-ANIM-SOUND-54; OpenMW getSoundIdFromSndGen).
     * Steps on the feet channel at the footstep volume, swimming as swim left and right; moan, roar and scream on the
     * voice channel, land on the body. */
    if(aw_creature_sound){
        static const int moment[AW_ANIM_EVENT_ALL]={AW_SNDG_LEFT_FOOT,AW_SNDG_RIGHT_FOOT,AW_SNDG_MOAN,AW_SNDG_ROAR,AW_SNDG_SCREAM,AW_SNDG_LAND};
        int m=moment[kind],voice=kind==AW_ANIM_EV_MOAN || kind==AW_ANIM_EV_ROAR || kind==AW_ANIM_EV_SCREAM;
        if(emitting.medium==AW_ANIM_SWIMMING && kind<AW_ANIM_EVENT_KINDS)m=kind==AW_ANIM_LEFT?AW_SNDG_SWIM_LEFT:AW_SNDG_SWIM_RIGHT;
        /* straight to the client mixer, as the voices are (AW_VoicePlay): no server precache for these */
        if(cls.state==ca_connected && aw_creature_sound(emitting.e,m,gen,sizeof(gen))){
            sfx_t *sfx=S_PrecacheSound(gen);
            if(sfx)S_StartSound(NUM_FOR_EDICT(emitting.e),voice?2:kind<AW_ANIM_EVENT_KINDS?AW_ANIM_FEET_CHANNEL:4,sfx,
                                emitting.e->v.origin,voice?1:footstep_volume.value,voice?1:2);
        }
    }
}
/* ---- voice barks ---- */
static cvar_t voices_on={"aw_npc_voices","1",true};
static cvar_t voice_pick={"aw_npc_voice_pick","0",true};     /* 0 first match (OpenMW), 1 random among matches (AmiWind option) */
#define SPEAKERS 32
static struct {edict_t *e;double until;} speaking[SPEAKERS];
static int health_percent(edict_t *e) {
    int h=AW_ActorHealthPercent(e);                           /* -1: no values (an unchanged actor), so whole */
    return h<0?100:h;
}
static int pool_has(const char *name) {
    FILE *f=NULL;int bytes=COM_FOpenFile((char *)name,&f);
    if(f)fclose(f);
    return bytes>=44;
}
/* AMBIENT-SOUND-READ-IN-FRAME-68: a line found in the pool once is not looked up again (the look was one file open
 * at every bark, 7 to 70 ms in a fight frame, although the line itself was in memory): the last 16 found, 128 bytes */
#define POOL_KNOWN 16
static unsigned char pool_known[POOL_KNOWN][8];
static int pool_known_next;
static unsigned long pool_looks,pool_looks_saved;
static int pool_has_line(const unsigned char hash[8],const char *path) {
    int k;
    for(k=0;k<POOL_KNOWN;k++)if(!memcmp(pool_known[k],hash,8) && (hash[0]|hash[1]|hash[2]|hash[3]|hash[4]|hash[5]|hash[6]|hash[7])){
        pool_looks_saved++;return 1;}
    pool_looks++;
    if(!pool_has(path))return 0;
    memcpy(pool_known[pool_known_next],hash,8);pool_known_next=(pool_known_next+1)%POOL_KNOWN;
    return 1;
}
/* aw_combat.c's hook (its declaration is there: aw_combat.h is keyed by the CHIM world stage): one of the fight's own
 * sounds into the sound cache, before the blows; 1 in memory */
extern int (*aw_combat_sound_warm)(const char *path);
static int combat_sound_warm(const char *path) {
    sfx_t *sfx;
    if(!path || !*path || cls.state!=ca_connected || !(sfx=S_PrecacheSound((char *)path)))return 0;
    return S_LoadSound(sfx)!=NULL;
}
static int voice_file(const unsigned char hash[8],char *out) {
    static const char hex[]="0123456789abcdef";int i;
    strcpy(out,"pool/a");
    for(i=0;i<8;i++){out[6+2*i]=hex[hash[i]>>4];out[7+2*i]=hex[hash[i]&15];}
    strcpy(out+22,".wav");
    return 1;
}
static int speaker_slot(edict_t *e) {
    int k,free_slot=-1;double now=realtime;
    for(k=0;k<SPEAKERS;k++)if(speaking[k].e==e){
        if(speaking[k].until>now)return -1;                                  /* already speaking */
        free_slot=k;
    }
    for(k=0;free_slot<0 && k<SPEAKERS;k++)if(!speaking[k].e || speaking[k].until<=now)free_slot=k;
    return free_slot;
}
/* The voice table's hooks (aw_glut.c AW_GlutInit sets them; without it, the per-model lines below). */
int (*aw_voice_table_row)(edict_t *e);
int (*aw_voice_table_bark)(edict_t *e,int row,int topic,int pick_random,unsigned char hash[8]);
int AW_VoicePlay(edict_t *e,const unsigned char hash[8]) {
    char name[32],path[40];sfx_t *sfx;sfxcache_t *sc;int slot_k;
    if(!e || e->free || !voices_on.value || cls.state!=ca_connected || (slot_k=speaker_slot(e))<0)return 0;
    voice_file(hash,name);
    strcpy(path,"sound/");strcat(path,name);
    if(!pool_has_line(hash,path))return 0;              /* left out of this build's voice pool: silent */
    if(!(sfx=S_PrecacheSound(name)) || !(sc=S_LoadSound(sfx)))return 0;
    S_StartSound(NUM_FOR_EDICT(e),2,sfx,e->v.origin,1,1);    /* the voice channel (aw_greet uses 2 too) */
    speaking[slot_k].e=e;speaking[slot_k].until=realtime+(sc->speed>0?(double)sc->length/sc->speed:2);
    return 1;
}
int AW_VoiceSay(edict_t *e,int topic,int odds) {
    static const int lut_topic[AW_VOICE_TOPICS]={AW_GLUT_ATTACK,AW_GLUT_HIT,AW_GLUT_FLEE,AW_GLUT_IDLE};
    const aw_anim_t *a;int line,player,row;unsigned char hash[8];
    edict_t *p=svs.maxclients>0?EDICT_NUM(1):NULL;
    if(!e || e->free || !voices_on.value || cls.state!=ca_connected)return 0;
    /* Dead: nobody talks to the player any more (OpenMW Actors greets only a living player; no idle or fight
     * lines either: an AmiWind rule, PLAYER-DEATH-LIMBO-35). */
    if(AW_PlayerDead() && e!=p)return 0;      /* the player's own death line still plays (COMBAT-VOICES-SILENT-33) */
    if(odds<10000 && AW_Roll(10000)>=odds)return 0;
    if(topic==AW_VOICE_IDLE_LINE){                             /* OpenMW Actors::playIdleDialogue */
        vec3_t from,to,d;trace_t tr;
        if(!p || p->free)return 0;
        VectorSubtract(p->v.origin,e->v.origin,d);
        if(DotProduct(d,d)>750.0f*750.0f)return 0;
        VectorCopy(e->v.origin,from);from[2]+=27;VectorAdd(p->v.origin,p->v.view_ofs,to);
        tr=SV_Move(from,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,e);
        if(tr.fraction<1)return 0;
    }
    if(speaker_slot(e)<0)return 0;
    if(topic<0 || topic>=AW_VOICE_TOPICS)return 0;
    /* the NPC's whole vocabulary from the voice table (aw_glut.c, NPC-GREETINGS-LIBRARY-MUTE-48): every NPC record,
     * town residents too; its picks follow the original's filter. aw_npc_voice_lut 0, or an actor whose record is
     * not in the table (creatures), keeps the previous method: the lines its model's layout names. */
    if(aw_voice_table_row && (row=aw_voice_table_row(e))>=0){
        int got;
        /* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: no idle line from an actor whose Hello is 0 as it is now (OpenMW 0.53
         * actors.cpp playIdleDialogue 432: getAiSetting(Hello).getModified() == 0, no line). Its greeting distance is
         * that Hello in Quake units (aw_glut.c AW_GlutPrep, AW_GlutHelloSet after a SetHello), 0 exactly when it is 0. */
        if(topic==AW_VOICE_IDLE_LINE){eval_t *h=GetEdictFieldValue(e,"aw_hello_distance");if(h && h->_float<=0)return 0;}
        got=aw_voice_table_bark(e,row,lut_topic[topic],voice_pick.value!=0,hash);
        return got>0?AW_VoicePlay(e,hash):0;
    }
    {model_t *m=model_of(e);if(m && !slot(m))AW_AnimPrep(e);}   /* spawned after the load (Arena fighters) */
    a=AW_AnimOf(e);
    player=p && !p->free && p->v.max_health>0?(int)(p->v.health*100/p->v.max_health):100;
    if((line=AW_VoicePick(a,topic,health_percent(e),player,AW_Roll(101),voice_pick.value!=0,rand()))<0)return 0;
    return AW_VoicePlay(e,a->voice[topic][line].hash);
}
/* aw_combat.c's hook: the original's rules (OpenMW): the fight starts = Attack, always
 * (MechanicsManager::startCombat); every new swing 10 % (iVoiceAttackOdds, AiCombat startAttackIfReady);
 * a health hit 30 % (iVoiceHitOdds, Npc::onHit); flight = Flee, always (AiCombat); death = Hit, always
 * (Actors::killDeadActors). */
static void combat_voice(edict_t *e,int event) {
    switch(event){
    case AW_VOICE_START:AW_VoiceSay(e,AW_VOICE_ATTACK_LINE,10000);break;
    case AW_VOICE_SWING:AW_VoiceSay(e,AW_VOICE_ATTACK_LINE,1000);break;
    case AW_VOICE_HIT:AW_VoiceSay(e,AW_VOICE_HIT_LINE,3000);break;
    case AW_VOICE_FLEE:AW_VoiceSay(e,AW_VOICE_FLEE_LINE,10000);break;
    case AW_VOICE_DEATH:{int k;for(k=0;k<SPEAKERS;k++)if(speaking[k].e==e)speaking[k].until=0;}
        AW_VoiceSay(e,AW_VOICE_HIT_LINE,10000);break;
    }
}
void AW_AnimInit(void) {
    Cvar_RegisterVariable(&footsteps);Cvar_RegisterVariable(&footstep_volume);Cvar_RegisterVariable(&movers_on);
    Cvar_RegisterVariable(&voices_on);Cvar_RegisterVariable(&voice_pick);
    aw_combat_voice=combat_voice;
    aw_combat_sound_warm=combat_sound_warm;
}

static int worn_slot(edict_t *e) {int i;for(i=0;i<MOVERS;i++)if(worn[i].e==e)return i;return -1;}
int AW_AnimMoving(edict_t *e) {level_check();return e && worn_slot(e)>=0;}
/* HELD-ITEM-TABLE-FULL-69: the model index an actor stands on under the mover it wears now (0: it wears none), so the
 * item tables keep the entry of that model while nobody is drawn with it (aw_items.c table_slot), as reclaim() here. */
int AW_AnimWornBase(edict_t *e) {int k;level_check();k=e?worn_slot(e):-1;return k<0?0:(int)worn[k].base;}
int AW_AnimMover(edict_t *e,int on) {
    int i,k,index;const aw_anim_t *a;model_t *m;
    if(!e)return 0;
    level_check();
    k=worn_slot(e);
    if(on){
        if(k>=0 || !movers_on.value || e->free)return 0;
        a=AW_AnimOf(e);
        if(!a->mover[0])return 0;
        for(index=1;index<MAX_MODELS && sv.model_precache[index];index++)if(!strcmp(sv.model_precache[index],a->mover))break;
        if(index>=MAX_MODELS || !sv.model_precache[index]){Con_Printf("Mover %s: not registered\n",a->mover);return 0;}
        for(k=0;k<MOVERS && worn[k].e;k++);
        if(k==MOVERS){Con_Printf("Mover %s: %ld movers worn already\n",a->mover,(long)MOVERS);return 0;}
        m=Mod_ForName(sv.model_precache[index],false);       /* loads into the Cache (Mod_Extradata reloads it later if evicted) */
        if(!m || m->type!=mod_alias){Con_Printf("Mover %s: not loaded\n",a->mover);return 0;}
        sv.models[index]=m;
        worn[k].e=e;worn[k].base=(short)e->v.modelindex;worn[k].mover=(short)index;worn[k].model=e->v.model;
        e->v.modelindex=index;e->v.model=sv.model_precache[index]-pr_strings;
        /* its layout again when a full table gave its entry to another model while nobody wore it (reclaim) */
        if(!slot(m)){char name[AW_ANIM_MOVER_NAME];strncpy(name,a->mover,sizeof(name)-1);name[sizeof(name)-1]=0;prep_layout(m,name,m->numframes);}
        return 1;
    }
    if(k<0)return 0;
    index=worn[k].mover;
    if(!e->free){e->v.modelindex=worn[k].base;e->v.model=worn[k].model;}
    memset(&worn[k],0,sizeof(worn[k]));
    for(i=0;i<MOVERS;i++)if(worn[i].e && worn[i].mover==index)return 1;
    m=sv.models[index];
    if(m && m->type==mod_alias && Cache_Check(&m->cache))Cache_Free(&m->cache);   /* the memory comes back at once */
    return 1;
}
void AW_AnimSaveSwap(int begin) {
    int k;short x;string_t s;
    for(k=0;k<MOVERS;k++){
        edict_t *e=worn[k].e;
        if(!e || e->free)continue;
        x=(short)e->v.modelindex;e->v.modelindex=worn[k].base;worn[k].base=x;
        s=e->v.model;e->v.model=worn[k].model;worn[k].model=s;
    }
    (void)begin;
}
void AW_AnimSounds(edict_t *e,const aw_anim_t *a,int group,unsigned long crossed,int medium) {
    if(!crossed || !a->events)return;          /* aw_npc_footsteps 0 silences the steps only (emit) */
    emitting.e=e;emitting.a=a;emitting.medium=medium;
    AW_AnimEvents(a,group,crossed,emit,NULL);
}
#endif
