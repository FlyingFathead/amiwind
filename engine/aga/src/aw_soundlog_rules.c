/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_soundlog_rules.c: dbg soundlog's rules (aw_soundlog.h, DBG-SOUND-PLAY-LOG-74): its words, its filter, who started
 * a sound and its one line. No engine state: tests/aga_soundlog_test.c runs it alone. Numbers are written with
 * integers (rounded), the attenuation with two places at most. */
#include <ctype.h>
#include <stdio.h>
#include <string.h>
#include "aw_soundlog.h"

static int same_word(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(tolower((unsigned char)*a)!=tolower((unsigned char)*b))return 0;
    return *a==*b;
}
int AW_SoundLogArgs(int argc,char **argv,int *verb,char *filter,int size){
    if(!verb || !filter || size<1)return 0;
    *verb=AW_SL_STATUS;filter[0]=0;
    if(argc<=0)return 1;
    if(!argv || !argv[0] || argc>2)return 0;
    if(same_word(argv[0],"status"))return argc==1;
    if(same_word(argv[0],"off")){*verb=AW_SL_OFF;return argc==1;}
    if(!same_word(argv[0],"on"))return 0;
    *verb=AW_SL_ON;
    if(argc==2){
        if(!argv[1] || !argv[1][0] || strlen(argv[1])>=AW_SL_FILTER || (int)strlen(argv[1])>=size){*verb=AW_SL_STATUS;return 0;}
        strcpy(filter,argv[1]);
    }
    return 1;
}
int AW_SoundLogWanted(const char *name,const char *filter){
    int i,j;
    if(!name)return 0;
    if(!filter || !filter[0])return 1;
    for(i=0;name[i];i++){
        for(j=0;filter[j] && name[i+j] && tolower((unsigned char)name[i+j])==tolower((unsigned char)filter[j]);j++);
        if(!filter[j])return 1;
    }
    return 0;
}
int AW_SoundLogSource(int entnum,int view,int fixed,int zero){
    if(fixed)return AW_SL_FIXED;
    if(entnum==view && entnum>0)return zero?AW_SL_LOCAL:AW_SL_PLAYER;
    if(entnum<=0)return AW_SL_WORLD;
    return AW_SL_ENTITY;
}
static long rounded(float v){return (long)(v<0?v-0.5f:v+0.5f);}
/* V with two places at most ("1", "0.5", "1.25") */
static void hundredths(float v,char *out,int size){
    long n=rounded(v*100.0f),a=n<0?-n:n;
    if(a%100==0)snprintf(out,(size_t)size,"%s%ld",n<0?"-":"",a/100);
    else if(a%10==0)snprintf(out,(size_t)size,"%s%ld.%ld",n<0?"-":"",a/100,(a%100)/10);
    else snprintf(out,(size_t)size,"%s%ld.%02ld",n<0?"-":"",a/100,a%100);
}
int AW_SoundLogLine(const aw_sl_sound_t *s,char *out,int size){
    char att[24],src[112],reach[64];long volume;int n;const char *name;
    if(!out || size<1)return 0;
    out[0]=0;
    if(!s)return 0;
    name=s->name && s->name[0]?s->name:"(no name)";
    volume=s->volume>0?rounded(s->volume*100.0f):0;
    hundredths(s->attenuation,att,sizeof(att));
    if(s->source==AW_SL_LOCAL){
        n=snprintf(out,(size_t)size,"Sound log: %s, local (the interface or the player's own, no place), volume %ld%%",
                   name,volume);
        return n<0?0:n<size?n:size-1;
    }
    switch(s->source){
    case AW_SL_PLAYER:snprintf(src,sizeof(src),"the player (entity %d)",s->entnum);break;
    case AW_SL_WORLD:snprintf(src,sizeof(src),"the world (entity 0)");break;
    case AW_SL_FIXED:snprintf(src,sizeof(src),"a fixed loop");break;
    default:
        if(s->who && s->who[0])snprintf(src,sizeof(src),"entity %d (%.80s)",s->entnum,s->who);
        else snprintf(src,sizeof(src),"entity %d",s->entnum);
    }
    if(!(s->attenuation>0))snprintf(reach,sizeof(reach),"heard everywhere: no falloff");
    else{
        long r=rounded(AW_SL_CLIP/s->attenuation);
        snprintf(reach,sizeof(reach),"%s its reach %ld: %s",s->distance<=AW_SL_CLIP/s->attenuation?"within":"past",r,
                 s->distance<=AW_SL_CLIP/s->attenuation?"heard":"not heard");
    }
    n=snprintf(out,(size_t)size,"Sound log: %s, %s, at %ld %ld %ld, %ld from the listener (%s), volume %ld%%, "
               "attenuation %s",name,src,rounded(s->origin[0]),rounded(s->origin[1]),rounded(s->origin[2]),
               rounded(s->distance),reach,volume,att);
    return n<0?0:n<size?n:size-1;
}
