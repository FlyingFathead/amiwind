/* SPDX-License-Identifier: GPL-2.0-or-later
 * The recorder's benchmark segments, the rules alone (aw_segment_rules.h; GAME-RECORDER-61 slice 2). */
#include <stdio.h>
#include <string.h>
#include "aw_segment_rules.h"

void AW_SegClear(aw_seg_t *s){memset(s,0,sizeof(*s));}

int AW_SegMark(aw_seg_t *s,uint32_t frame)
{
    if(s->open){
        if(frame<=s->from[s->count-1])return 0;
        s->to[s->count-1]=frame;s->open=0;
        return 2;
    }
    if(s->count>=AW_SEG_MAX)return 0;
    s->from[s->count]=frame;s->to[s->count]=frame;s->count++;s->open=1;
    return 1;
}
void AW_SegClose(aw_seg_t *s,uint32_t frames)
{
    if(!s->open)return;
    s->open=0;
    if(frames>s->from[s->count-1])s->to[s->count-1]=frames;
    else s->count--;
}
static void put32(unsigned char *p,uint32_t v){p[0]=(unsigned char)v;p[1]=(unsigned char)(v>>8);p[2]=(unsigned char)(v>>16);
                                               p[3]=(unsigned char)(v>>24);}
static uint32_t get32(const unsigned char *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
int AW_SegBlockPut(unsigned char *out,int size,const aw_seg_t *s)
{
    int i,n=s->count-(s->open?1:0);   /* an open one is not a segment yet (AW_SegClose first) */
    if(n<=0)return 0;
    if(size<AW_SEG_BLOCK_BYTES(n))return -1;
    memcpy(out,AW_SEG_TAG,4);put32(out+4,(uint32_t)n);
    for(i=0;i<n;i++){put32(out+8+8*i,s->from[i]);put32(out+12+8*i,s->to[i]);}
    return AW_SEG_BLOCK_BYTES(n);
}
int AW_SegBlockGet(const unsigned char *p,unsigned long n,uint32_t frames,aw_seg_t *s)
{
    uint32_t count,i,from,to,last=0;
    AW_SegClear(s);
    if(!n)return 1;
    if(n<8 || memcmp(p,AW_SEG_TAG,4))return 0;
    count=get32(p+4);
    if(!count || count>AW_SEG_MAX || n!=(unsigned long)AW_SEG_BLOCK_BYTES(count))return 0;
    for(i=0;i<count;i++){
        from=get32(p+8+8*i);to=get32(p+12+8*i);
        if(from<last || to<=from || to>frames){AW_SegClear(s);return 0;}
        s->from[i]=from;s->to[i]=to;last=to;
    }
    s->count=(int)count;
    return 1;
}
void AW_SegFrame(aw_seg_t *s,uint32_t frame,float recorded,float real,int diverged)
{
    int i;
    for(i=0;i<s->count;i++){
        if(frame<s->from[i] || frame>=s->to[i])continue;
        if(frame==s->from[i] && diverged)s->diverged[i]=1;
        s->played[i]++;s->real[i]+=real;s->recorded[i]+=recorded;
        if(real>s->worst[i])s->worst[i]=real;
    }
}
/* V with one decimal ("51.1", "0.0"), by hand */
static const char *dec1(char *out,int size,double v)
{
    long t;
    if(v>1e8)v=1e8;else if(v<-1e8)v=-1e8;   /* (a frame of no measurable length: no overflow) */
    t=(long)(v*10+(v<0?-0.5:0.5));
    if(t<0){snprintf(out,size,"-%ld.%ld",-t/10,-t%10);return out;}
    snprintf(out,size,"%ld.%ld",t/10,t%10);
    return out;
}
int AW_SegLine(const aw_seg_t *s,int i,char *out,int size)
{
    char real[16],mean[16],fps[16],worst[16],rec[16],rmean[16],tail[112];uint32_t want;unsigned long n;
    if(i<0 || i>=s->count || size<1)return 0;
    want=s->to[i]-s->from[i];
    tail[0]=0;
    if(s->played[i]<want)snprintf(tail,sizeof(tail),"; cut: %lu of %lu frames played",(unsigned long)s->played[i],
                                  (unsigned long)want);
    if(s->diverged[i])snprintf(tail+strlen(tail),sizeof(tail)-strlen(tail),
                               "; after the playback differed: not comparable");
    if(!s->played[i])
        n=(unsigned long)snprintf(out,size,"RECORDER SEGMENT %d/%d frames %lu-%lu: not played%s",i+1,s->count,
                                  (unsigned long)s->from[i],(unsigned long)s->to[i],tail);
    else
        n=(unsigned long)snprintf(out,size,"RECORDER SEGMENT %d/%d frames %lu-%lu: replayed %lu frames in %s s, mean %s ms "
                                  "(%s fps), worst %s ms; recorded %s s, mean %s ms%s",i+1,s->count,
                                  (unsigned long)s->from[i],(unsigned long)s->to[i],(unsigned long)s->played[i],
                                  dec1(real,sizeof(real),s->real[i]),
                                  dec1(mean,sizeof(mean),s->real[i]*1000.0/s->played[i]),
                                  dec1(fps,sizeof(fps),s->real[i]>0?s->played[i]/s->real[i]:0),
                                  dec1(worst,sizeof(worst),s->worst[i]*1000.0),
                                  dec1(rec,sizeof(rec),s->recorded[i]),
                                  dec1(rmean,sizeof(rmean),s->recorded[i]*1000.0/s->played[i]),tail);
    return n>=(unsigned long)size?size-1:(int)n;
}
