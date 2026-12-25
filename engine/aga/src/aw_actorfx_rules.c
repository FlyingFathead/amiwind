/* SPDX-License-Identifier: GPL-2.0-or-later
 * The actor effect record's rules (aw_actorfx.h): pure functions, host-tested (tests/aga_actorfx_rules_test.c). */
#include <math.h>
#include <string.h>
#include "aw_actorfx.h"

static unsigned u16(const unsigned char *p) {return (unsigned)p[0]|((unsigned)p[1]<<8);}
static int s16(const unsigned char *p) {unsigned v=u16(p);return v&0x8000u?(int)v-65536:(int)v;}
static long u32(const unsigned char *p) {
    return (long)((unsigned long)p[0]|((unsigned long)p[1]<<8)|((unsigned long)p[2]<<16)|((unsigned long)p[3]<<24));
}
static void reason(char *why,int size,const char *text) {
    int n;
    if(!why || size<=0)return;
    n=(int)strlen(text);if(n>size-1)n=size-1;
    memcpy(why,text,(size_t)n);why[n]=0;
}

int AW_AfxRead(aw_afx_t *out,const unsigned char *raw,long size,char *why,int why_size) {
    int k,i,parts,frames;const unsigned char *h;
    if(!out || !raw || size<AW_AFX_HEAD || memcmp(raw,AW_AFX_MAGIC,4)){reason(why,why_size,"not an effects record");return 0;}
    memset(out,0,sizeof(*out));
    if(raw[4]!=AW_AFX_VERSION){reason(why,why_size,"another record version");return 0;}
    parts=raw[5];frames=(int)u16(raw+6);
    out->sprite_frames=(int)u16(raw+8);out->side=(int)u16(raw+10);
    if(parts<1 || parts>AW_AFX_PARTS){reason(why,why_size,"part count");return 0;}
    if(frames<1){reason(why,why_size,"no table frames");return 0;}
    if(size!=AW_AFX_HEAD+(long)parts*(AW_AFX_PART+(long)frames)){reason(why,why_size,"record size");return 0;}
    if(out->sprite_frames>AW_AFX_SPRITE_FRAMES || out->side>AW_AFX_SIDE ||
       (out->sprite_frames>0 && out->side<1)){reason(why,why_size,"sprite size");return 0;}
    memcpy(out->sprite,raw+16,AW_AFX_PATH);
    if(out->sprite[AW_AFX_PATH-1]){reason(why,why_size,"sprite path");return 0;}
    out->parts=parts;out->frames=frames;out->rows=raw+AW_AFX_HEAD+(long)parts*AW_AFX_PART;
    for(k=0;k<parts;k++){
        aw_afx_part_t *p=&out->part[k];
        h=raw+AW_AFX_HEAD+(long)k*AW_AFX_PART;
        p->kind=h[0];p->flags=h[1];p->count=(int)u16(h+2);
        for(i=0;i<3;i++)p->offset[i]=(float)s16(h+4+2*i)/AW_AFX_UNITS;
        memcpy(p->name,h+AW_AFX_PART-AW_AFX_NAME,AW_AFX_NAME);p->name[AW_AFX_NAME-1]=0;
        if(p->kind==AW_AFX_KIND_SPRITE){
            p->width=(float)u16(h+10)/AW_AFX_UNITS;p->push=(float)u16(h+12)/AW_AFX_UNITS;
            if(!out->sprite[0] || !(p->width>0)){reason(why,why_size,"sprite part without its sprite");return 0;}
            for(i=0;i<frames;i++){
                int b=out->rows[(long)k*frames+i];
                if(b!=AW_AFX_HIDDEN && b>=out->sprite_frames){reason(why,why_size,"sprite frame past the sprite");return 0;}
            }
        }else if(p->kind==AW_AFX_KIND_BURST){
            p->speed=(float)u16(h+10)/AW_AFX_UNITS;p->speed_rand=(float)u16(h+12)/AW_AFX_UNITS;
            p->life=(float)u16(h+14)/1000.0f;p->life_rand=(float)u16(h+16)/1000.0f;
            for(i=0;i<3;i++)p->jitter[i]=(float)u16(h+18+2*i)/AW_AFX_UNITS;
            memcpy(p->ramp,h+24,sizeof(p->ramp));
            if(!(p->life>0)){reason(why,why_size,"burst without a life");return 0;}
        }else{reason(why,why_size,"part kind");return 0;}
    }
    return 1;
}

int AW_AfxSpriteCheck(const unsigned char *raw,long size,int frames,int side) {
    long at;int k;
    if(!raw || frames<1 || side<1 || side>AW_AFX_SIDE)return 0;
    if(size!=AW_AFX_SPRITE_HEAD+(long)frames*(AW_AFX_SPRITE_FRAME+(long)side*side))return 0;
    if(memcmp(raw,"IDSP",4) || u32(raw+4)!=1 || u32(raw+8)!=2 || u32(raw+16)!=side || u32(raw+20)!=side ||
       u32(raw+24)!=frames)return 0;
    for(k=0,at=AW_AFX_SPRITE_HEAD;k<frames;k++,at+=AW_AFX_SPRITE_FRAME+(long)side*side)
        if(u32(raw+at)!=0 || u32(raw+at+12)!=side || u32(raw+at+16)!=side)return 0;
    return 1;
}

int AW_AfxLayoutWord(const char *text,char *out,int size) {
    const char *p=text;int n;
    if(!text || !out || size<2)return 0;
    while(*p){
        while(*p==' ' || *p=='\t' || *p=='\n' || *p=='\r')p++;
        if(!*p)break;
        for(n=0;p[n] && p[n]!=' ' && p[n]!='\t' && p[n]!='\n' && p[n]!='\r';n++);
        if(*p=='*' && n>5 && n-1<size && !memcmp(p+n-4,".afx",4)){memcpy(out,p+1,(size_t)(n-1));out[n-1]=0;return 1;}
        p+=n;
    }
    return 0;
}

int AW_AfxByte(const aw_afx_t *a,int part,int frame) {
    if(!a || !a->rows || part<0 || part>=a->parts)return AW_AFX_HIDDEN;
    if(frame<0)frame=0;
    if(frame>=a->frames)frame=a->frames-1;
    return a->rows[(long)part*a->frames+frame];
}

int AW_AfxBurst(int count,int prev,int share) {
    if(count<=0)return 0;
    if(share<0)share=0;
    if(share>AW_AFX_OUT)share=AW_AFX_OUT;
    if(prev<0 || prev>share)prev=0;
    return (int)((long)count*share/AW_AFX_OUT-(long)count*prev/AW_AFX_OUT);
}

float AW_AfxCardWidth(float width,float push,float len,float *step) {
    float h=width*0.5f,d=len,q;
    if(step)*step=0;
    if(!(width>0) || !(len>0) || !(push>0))return width;
    q=len*len-h*h;
    if(!(len>h*1.0625f) || !(q>0))return width;
    if(len>push*1.25f){d=len-push;if(step)*step=push;}
    return width*d/(float)sqrt(q);        /* half of it over D: h over sqrt(len*len-h*h), the tangent of asin(h/len) */
}

long AW_AfxSpriteBytes(int n,int side,int bpp,int sprite_head,int frame_desc,int frame_head) {
    long head,frame;
    if(n<1 || n>AW_AFX_SPRITE_FRAMES || side<1 || side>AW_AFX_SIDE || bpp<1 || bpp>2)return -1;
    head=(long)sprite_head+(long)(n-1)*frame_desc;
    frame=(long)frame_head+(long)side*side*bpp;
    return ((head+7)&~7L)+(long)n*((frame+7)&~7L)+8;
}
