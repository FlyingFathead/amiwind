/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-SLOT-TITLES-SHOWN-77: the save list's rules (aw_savelist.h): a save file's head read from its first bytes, the
 * title kept in the label, the default title and the row's facts, the title field's keys. No engine dependencies. */
#include <string.h>
#include <stdio.h>
#include <math.h>
#include "aw_savelist.h"
#include "aw_saveslot.h"

/* where aw_save_codec.c fields() puts each field, in every format from AWS1 to AWS4: "AWSn", the length and the
 * checksum (12 bytes), then the generation, the profile, the content's fingerprint, the place, the label and the name;
 * the position and the view angles in turns (position[i], angles[i]); the race, class, birthsign, head and hair IDs
 * (64 bytes each); the sex and the level; 8 attributes of 3 values; 27 skills; 3 pairs of the maximum and the current
 * (health first); the opening's 8 whole numbers and 3 timers; then the named values' count and its rows */
#define AT_LENGTH 4
#define AT_CHECKSUM 8
#define AT_SEQUENCE 12
#define AT_PROFILE 16
#define AT_CONTENT 20
#define AT_SCENE 52
#define AT_LABEL 68
#define AT_NAME 100
#define AT_POSITION 132   /* position[i] at 132 + 8 i, angles[i] 4 bytes after it */
#define AT_ANGLE 136
#define AT_LEVEL 480
#define AT_HEALTH_MAX 688
#define AT_HEALTH 692
#define AT_VALUES 756
#define DAY_MS 86400000L

static uint32_t u32(const unsigned char *p)
{
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
static float f32(const unsigned char *p){uint32_t n=u32(p);float f;memcpy(&f,&n,4);return f;}
/* a string field of SIZE bytes into OUT (SIZE bytes): 1 when it ends within them with no control character before */
static int text(const unsigned char *p,int size,char *out)
{
    int i;
    for(i=0;i<size && p[i];i++)if(p[i]<32)return 0;
    if(i==size)return 0;
    memset(out,0,(size_t)size);memcpy(out,p,(size_t)i);   /* past the end nothing (a label's debug-use mark) */
    return 1;
}
int AW_SaveHeadRead(const unsigned char *data,int bytes,int ended,aw_save_head_t *h)
{
    int i,count;uint32_t length;int32_t ready=0,days=-1,ms=-1;int have_days=0,have_ms=0;
    if(!h)return 0;
    memset(h,0,sizeof(*h));
    if(!data || bytes<AT_VALUES+4)return 0;
    if(bytes>AW_SAVE_HEAD_BYTES){bytes=AW_SAVE_HEAD_BYTES;ended=0;}
    if(memcmp(data,"AWS",3) || data[3]<'1' || data[3]>'4')return 0;
    length=u32(data+AT_LENGTH);
    if(length>AW_SAVE_HEAD_FILE_MAX || (ended?length!=(uint32_t)bytes:length<=(uint32_t)bytes))return 0;
    h->bytes=(long)length;h->checksum=u32(data+AT_CHECKSUM);
    h->sequence=u32(data+AT_SEQUENCE);h->profile=u32(data+AT_PROFILE);
    if(!h->sequence || !h->profile)return 0;
    memcpy(h->content,data+AT_CONTENT,32);
    if(!text(data+AT_SCENE,16,h->scene) || !text(data+AT_LABEL,32,h->label) || !text(data+AT_NAME,32,h->name) ||
       !h->scene[0] || !h->name[0])return 0;
    /* the codec's own ranges (aw_save_codec.c fields(): the place within AW_SAVE_PLACE_MAX, the view angles within
     * -360..360): a value it refuses is never drawn; a NaN fails every comparison */
    for(i=0;i<3;i++){
        float angle=f32(data+AT_ANGLE+8*i);
        h->position[i]=f32(data+AT_POSITION+8*i);
        if(!(h->position[i]>=-AW_SAVE_HEAD_PLACE_MAX && h->position[i]<=AW_SAVE_HEAD_PLACE_MAX) ||
           !(angle>=-360 && angle<=360))return 0;
    }
    h->level=(int)(int32_t)u32(data+AT_LEVEL);
    if(h->level<1)return 0;
    /* any finite health, a current above its maximum included (the codec's AW_SAVE_FLOAT_ANY); never a NaN or an
     * infinity, which the row would turn into a whole number */
    h->health_max=f32(data+AT_HEALTH_MAX);h->health=f32(data+AT_HEALTH);
    if(!isfinite(h->health) || !isfinite(h->health_max))return 0;
    count=(int)(int32_t)u32(data+AT_VALUES);
    if(count<0 || count>AW_SAVE_HEAD_VALUES || AT_VALUES+4+count*68>bytes)return 0;
    for(i=0;i<count;i++){
        const unsigned char *row=data+AT_VALUES+4+i*68;char id[64];int32_t value;
        if(!text(row,64,id))return 0;
        value=(int32_t)u32(row+64);
        if(!strcmp(id,"amiwind:clock:ready"))ready=value;
        else if(!strcmp(id,"amiwind:clock:days")){days=value;have_days=1;}
        else if(!strcmp(id,"amiwind:clock:ms")){ms=value;have_ms=1;}
    }
    AW_SaveHeadClock(h,ready,have_days,days,have_ms,ms);
    return 1;
}
int AW_SaveHeadClock(aw_save_head_t *h,int32_t ready,int have_days,int32_t days,int have_ms,int32_t ms)
{
    /* the clock's time when it has started (aw_clock.c), as the console's save lines read it (aw_savecmd.c), on a day
     * the clock itself keeps (AW_ClockEnsure takes no other: a day past it is a damaged head, and the date's sums
     * would overflow near the largest number) */
    h->has_time=0;h->days=h->ms=0;
    if(ready!=1 || !have_days || !have_ms || days<0 || days>AW_SAVE_HEAD_DAYS_MAX || ms<0 || ms>=DAY_MS)return 0;
    h->has_time=1;h->days=days;h->ms=ms;
    return 1;
}
int AW_SaveTitleIsDefault(const char *label,int slot)
{
    char slot_label[16];
    if(!label || !label[0])return 1;
    /* the slot's own name only: another slot's ("Quicksave" typed as Manual 2's title) is a title like any other */
    AW_SaveSlotLabel(slot,slot_label,sizeof(slot_label));
    return slot_label[0] && !strcmp(label,slot_label);
}
int AW_SaveTitleReserved(const char *title,int slot)
{
    char clean[AW_SAVE_TITLE_BYTES];
    return AW_SaveTitleClean(title,clean,sizeof(clean)) && AW_SaveTitleIsDefault(clean,slot);
}
int AW_SaveTitleClean(const char *in,char *out,int size)
{
    int n=0;const unsigned char *p=(const unsigned char *)in;
    if(!out || size<1)return 0;
    out[0]=0;
    if(!in)return 0;
    while(*p==' ')p++;
    for(;*p && n<size-1 && n<AW_SAVE_TITLE_MAX;p++)if(*p>=32 && *p!=127)out[n++]=(char)*p;
    while(n && out[n-1]==' ')n--;
    out[n]=0;
    return n;
}
/* PARTS (COUNT of them) that are not empty, joined by ", ", into OUT: its length, 0 when it does not fit or is empty */
static int join(char *out,int size,const char *const *parts,int count)
{
    int i,n=0,k;
    if(!out || size<1)return 0;
    out[0]=0;
    for(i=0;i<count;i++){
        if(!parts[i] || !parts[i][0])continue;
        k=snprintf(out+n,(size_t)(size-n),"%s%s",n?", ":"",parts[i]);
        if(k<0 || k>=size-n){out[0]=0;return 0;}
        n+=k;
    }
    return n;
}
int AW_SaveTitleDefault(char *out,int size,const char *name,const char *place,const char *date)
{
    const char *parts[3];
    parts[0]=name;parts[1]=place;parts[2]=date;
    return join(out,size,parts,3);
}
int AW_SaveNamePick(char *out,int size,const char *title,const char *name,const char *place,const char *date,
                    int (*fits)(const char *name))
{
    int i,n;
    for(i=title && title[0]?0:1;i<4;i++){
        const char *parts[3];
        parts[0]=i?name:title;parts[1]=i==1 || i==2?place:NULL;parts[2]=i==1?date:NULL;
        if((n=join(out,size,parts,3))>0 && (!fits || fits(out)))return n;
    }
    if(out && size>0)out[0]=0;
    return 0;
}
int AW_SaveFactsLine(char *out,int size,const char *name,int level,const char *place,const char *date)
{
    char who[64];const char *parts[3];
    who[0]=0;
    if(name && name[0] && level>0)snprintf(who,sizeof(who),"%.31s, level %d",name,level);
    else if(name && name[0])snprintf(who,sizeof(who),"%.31s",name);
    else if(level>0)snprintf(who,sizeof(who),"level %d",level);
    parts[0]=who;parts[1]=place;parts[2]=date;
    return join(out,size,parts,3);
}
int AW_SaveTitleType(char title[AW_SAVE_TITLE_BYTES],int *fresh,int c,int erase)
{
    int n=(int)strlen(title),was=fresh && *fresh;
    if(fresh)*fresh=0;
    if(erase){
        if(!n)return 0;
        if(was)title[0]=0;else title[n-1]=0;
        return 1;
    }
    if(c<32 || c>126)return 0;
    if(was){title[0]=0;n=0;}
    if(n>=AW_SAVE_TITLE_MAX)return was;
    title[n]=(char)c;title[n+1]=0;
    return 1;
}
